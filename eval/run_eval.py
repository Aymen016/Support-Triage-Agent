"""
Phase 7 eval: runs the FULL agent loop (orchestrator + tools + confidence-threshold
escalation) over the 50 labelled fixtures and reports:

  1. Category confusion matrix + per-class precision/recall/F1
  2. Urgency confusion matrix + per-class precision/recall/F1
  3. Escalation precision/recall/F1 (positive class = "escalated")
  4. A draft-quality scoring sheet (default 30 samples) for a HUMAN to score
     on tone / correctness / grounding — see eval/RUBRIC.md and
     `python -m eval.score_rubric`.

Usage:
    python -m eval.run_eval                 # real Claude (needs ANTHROPIC_API_KEY) -> eval/results/
    python -m eval.run_eval --fake          # offline FakeLLMClient -> eval/results_fake/ (gitignored)

The eval never touches data/sheet_log.csv or a real Google Sheet: log_to_sheet
is stubbed out for the duration of the run.

Fake-mode numbers measure the keyword heuristic in FakeLLMClient, not the agent.
The report says so in its first line; never publish them as accuracy.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import get_args
from unittest import mock

from dotenv import load_dotenv

from agent import loop as loop_module
from agent.llm_client import AnthropicLLMClient, FakeLLMClient, LLMClient
from agent.orchestrator import AnthropicOrchestrator, ScriptedOrchestrator
from agent.schemas import (
    Category, DraftReplyInput, KBSearchInput, LogToSheetOutput, ToolError, Urgency,
)
from agent.tools.draft import draft_reply
from agent.tools.knowledge_base import search_knowledge_base
from eval.metrics import (
    accuracy, binary_report, confusion_matrix, matrix_markdown, per_class_report,
)
from ingest.fixture_loader import load_fixtures_with_labels

EVAL_DIR = Path(__file__).resolve().parent
CATEGORIES = list(get_args(Category))
URGENCIES = ["high", "medium", "low"]
assert set(URGENCIES) == set(get_args(Urgency))

RUBRIC_COLUMNS = [
    "email_id", "draft_origin", "category", "subject", "body", "kb_sources", "draft_text",
    "tone_1to5", "correctness_1to5", "grounding_1to5", "notes",
]


def _stub_log_to_sheet(_input):
    return LogToSheetOutput(success=True, sheet_row_id="eval", destination="local_csv")


def run_loop_over_fixtures(llm: LLMClient, used_fake: bool, confidence_threshold: float) -> list[dict]:
    """One fresh orchestrator per email (see api/pipeline.py for why)."""
    records = []
    pairs = load_fixtures_with_labels()
    with mock.patch.object(loop_module, "log_to_sheet", _stub_log_to_sheet):
        for i, (email, expected) in enumerate(pairs, 1):
            orchestrator = ScriptedOrchestrator() if used_fake else AnthropicOrchestrator()
            result = loop_module.run_agent_loop(
                email, orchestrator=orchestrator, llm=llm, confidence_threshold=confidence_threshold,
            )
            print(f"  [{i:>2}/{len(pairs)}] {email.id} -> {result.status}")
            records.append({
                "email": email,
                "expected": expected,
                "result": result,
            })
    return records


def build_rubric_rows(records: list[dict], llm: LLMClient, n: int, seed: int) -> list[dict]:
    """Up to n drafts for human scoring. Prefer drafts the loop actually produced;
    if there are fewer than n (escalated emails don't get a draft), top up by
    calling draft_reply directly on escalated emails, marked draft_origin=direct."""
    rng = random.Random(seed)
    loop_drafted = [r for r in records if r["result"].draft is not None]
    rng.shuffle(loop_drafted)
    chosen = [(r, "loop", r["result"].draft, r["result"].kb_hits) for r in loop_drafted[:n]]

    if len(chosen) < n:
        others = [r for r in records if r["result"].draft is None]
        rng.shuffle(others)
        for r in others[: n - len(chosen)]:
            email = r["email"]
            category = r["result"].classify.category if r["result"].classify else "other"
            kb = search_knowledge_base(KBSearchInput(query=f"{email.subject} {email.body}", top_k=3))
            hits = [] if isinstance(kb, ToolError) else kb.hits
            draft = draft_reply(
                DraftReplyInput(subject=email.subject, body=email.body, category=category, kb_context=hits),
                llm=llm,
            )
            if isinstance(draft, ToolError):
                continue
            chosen.append((r, "direct", draft, hits))

    rows = []
    for r, origin, draft, hits in sorted(chosen, key=lambda c: c[0]["email"].id):
        email = r["email"]
        rows.append({
            "email_id": email.id,
            "draft_origin": origin,
            "category": r["result"].classify.category if r["result"].classify else "",
            "subject": email.subject,
            "body": email.body,
            "kb_sources": "; ".join(f"{h.article_id}: {h.title}" for h in hits),
            "draft_text": draft.draft_text,
            "tone_1to5": "", "correctness_1to5": "", "grounding_1to5": "", "notes": "",
        })
    return rows


def _pct(x: float) -> str:
    return f"{x:.0%}"


def _class_table(report: dict) -> str:
    lines = ["| class | precision | recall | F1 | support |", "|---|---:|---:|---:|---:|"]
    for lab, m in report.items():
        lines.append(f"| {lab} | {_pct(m['precision'])} | {_pct(m['recall'])} | {_pct(m['f1'])} | {m['support']} |")
    return "\n".join(lines)


def build_report(records: list[dict], used_fake: bool, model: str, confidence_threshold: float) -> tuple[str, dict]:
    cat_pairs, urg_pairs, esc_pairs, rows = [], [], [], []
    for r in records:
        exp, res = r["expected"], r["result"]
        pred_cat = res.classify.category if res.classify else None
        pred_urg = res.classify.urgency if res.classify else None
        pred_esc = res.status == "escalated"
        cat_pairs.append((exp["category"], pred_cat))
        urg_pairs.append((exp["urgency"], pred_urg))
        esc_pairs.append((bool(exp["should_escalate"]), pred_esc))
        rows.append({
            "email_id": r["email"].id,
            "expected": exp,
            "predicted": {
                "category": pred_cat, "urgency": pred_urg, "escalated": pred_esc,
                "confidence": res.classify.confidence if res.classify else None,
                "escalation_reason": res.escalate.reason if res.escalate else None,
            },
            "steps": len(res.steps),
            "tokens": res.total_tokens,
        })

    cat_m = confusion_matrix(cat_pairs, CATEGORIES)
    urg_m = confusion_matrix(urg_pairs, URGENCIES)
    cat_correct, n = accuracy(cat_m)
    urg_correct, _ = accuracy(urg_m)
    esc = binary_report(esc_pairs)
    esc_correct = esc["tp"] + esc["tn"]

    when = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    banner = (
        "> ⚠️ **FAKE RUN — keyword baseline, not the agent's accuracy.** No model was called: categories and "
        "urgency come from `FakeLLMClient`'s keyword rules (e.g. \"refund\" → billing) and the tool order from "
        "`ScriptedOrchestrator`. Use these numbers only as a floor the real agent should beat.\n"
        if used_fake else
        f"> Real run: `{model}` as both orchestrator and tool model, full agent loop, "
        f"confidence threshold {confidence_threshold}.\n"
    )

    misses = [x for x in rows if (
        x["predicted"]["category"] != x["expected"]["category"]
        or x["predicted"]["urgency"] != x["expected"]["urgency"]
        or x["predicted"]["escalated"] != bool(x["expected"]["should_escalate"])
    )]
    miss_lines = ["| email | category (exp → pred) | urgency (exp → pred) | escalate (exp → pred) | escalation reason |",
                  "|---|---|---|---|---|"]
    for x in misses:
        e, p = x["expected"], x["predicted"]
        def cell(a, b):
            return f"{a}" if a == b else f"**{a} → {b}**"
        reason = (p["escalation_reason"] or "").replace("|", "\\|")
        miss_lines.append(
            f"| {x['email_id']} | {cell(e['category'], p['category'])} | {cell(e['urgency'], p['urgency'])} "
            f"| {cell(bool(e['should_escalate']), p['escalated'])} | {reason} |"
        )

    md = f"""# Eval results

{banner}
Generated {when} by `python -m eval.run_eval{' --fake' if used_fake else ''}` over the {n} labelled fixtures in `ingest/fixtures/`.
Every email goes through the full agent loop (`agent/loop.py`), so these numbers include the
orchestrator's tool choices and the forced low-confidence escalation, not just the raw classifier.

## Summary

| metric | result |
|---|---:|
| Category accuracy | {cat_correct}/{n} ({_pct(cat_correct / n)}) |
| Urgency accuracy | {urg_correct}/{n} ({_pct(urg_correct / n)}) |
| High-urgency recall | {_pct(per_class_report(urg_m)['high']['recall'])} |
| Escalation accuracy | {esc_correct}/{n} ({_pct(esc_correct / n)}) |
| Escalation precision | {_pct(esc['precision'])} |
| Escalation recall | {_pct(esc['recall'])} |
| Escalation F1 | {_pct(esc['f1'])} |

## Category

Rows are the labelled category, columns what the agent predicted. The diagonal (bold) is correct.

{matrix_markdown(cat_m)}

{_class_table(per_class_report(cat_m))}

## Urgency

{matrix_markdown(urg_m)}

{_class_table(per_class_report(urg_m))}

## Escalation

Positive class = escalated to a human (by the model or by the loop's forced escalation).

| | predicted escalate | predicted draft |
|---|---:|---:|
| **should escalate** | {esc['tp']} (TP) | {esc['fn']} (FN) |
| **should draft** | {esc['fp']} (FP) | {esc['tn']} (TN) |

Precision {_pct(esc['precision'])} · Recall {_pct(esc['recall'])} · F1 {_pct(esc['f1'])}.
A false negative (an email that needed a human but got an auto-draft) is the costlier error here.

## Every miss ({len(misses)} of {n} emails wrong on at least one label)

{chr(10).join(miss_lines) if misses else "None."}
"""
    data = {
        "generated_at": when, "used_fake_llm": used_fake, "model": None if used_fake else model,
        "confidence_threshold": confidence_threshold, "n": n,
        "category": {"accuracy": cat_correct / n, "confusion_matrix": cat_m, "per_class": per_class_report(cat_m)},
        "urgency": {"accuracy": urg_correct / n, "confusion_matrix": urg_m, "per_class": per_class_report(urg_m)},
        "escalation": esc,
        "per_email": rows,
    }
    return md, data


def write_rubric_csv(rows: list[dict], path: Path) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=RUBRIC_COLUMNS)
        w.writeheader()
        w.writerows(rows)


def main(argv: list[str] | None = None) -> Path:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fake", action="store_true", help="offline FakeLLMClient + ScriptedOrchestrator")
    parser.add_argument("--out", type=Path, help="output dir (default eval/results or eval/results_fake)")
    parser.add_argument("--rubric-n", type=int, default=30, help="drafts to sample for human scoring")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--confidence-threshold", type=float, default=loop_module.CONFIDENCE_THRESHOLD_DEFAULT)
    args = parser.parse_args(argv)

    load_dotenv()

    used_fake = args.fake
    llm: LLMClient
    if used_fake:
        llm = FakeLLMClient()
    else:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            parser.error("ANTHROPIC_API_KEY is not set. Put it in .env, or pass --fake for an offline harness check.")
        llm = AnthropicLLMClient()
    model = "fake" if used_fake else getattr(llm, "model", "unknown")

    out = args.out or (EVAL_DIR / ("results_fake" if used_fake else "results"))
    out.mkdir(parents=True, exist_ok=True)

    print(f"Running full agent loop over fixtures ({'FAKE' if used_fake else model})...")
    records = run_loop_over_fixtures(llm, used_fake, args.confidence_threshold)

    md, data = build_report(records, used_fake, model, args.confidence_threshold)
    (out / "report.md").write_text(md, encoding="utf-8")
    (out / "results.json").write_text(json.dumps(data, indent=2), encoding="utf-8")

    rubric_rows = build_rubric_rows(records, llm, args.rubric_n, args.seed)
    rubric_path = out / "draft_rubric.csv"
    write_rubric_csv(rubric_rows, rubric_path)

    print(f"\nCategory accuracy {data['category']['accuracy']:.0%} | "
          f"urgency {data['urgency']['accuracy']:.0%} | "
          f"escalation P {data['escalation']['precision']:.0%} / R {data['escalation']['recall']:.0%}")
    print(f"Wrote {out / 'report.md'}, {out / 'results.json'}")
    print(f"Wrote {len(rubric_rows)} drafts to score: {rubric_path}  (see eval/RUBRIC.md)")
    return out


if __name__ == "__main__":
    main()
