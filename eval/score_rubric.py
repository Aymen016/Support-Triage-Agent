"""
Totals a human-scored draft_rubric.csv (see eval/RUBRIC.md) into a markdown summary.

Usage:
    python -m eval.score_rubric eval/results/draft_rubric.csv
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

AXES = ["tone_1to5", "correctness_1to5", "grounding_1to5"]
PASS_THRESHOLD = 4


def load_scores(path: Path) -> tuple[list[dict], list[str]]:
    """Returns (scored_rows, unscored_ids). Raises ValueError on a score outside 1-5."""
    scored, unscored = [], []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            raw = [row.get(a, "").strip() for a in AXES]
            if not all(raw):
                unscored.append(row["email_id"])
                continue
            vals = {}
            for axis, v in zip(AXES, raw):
                n = int(v)
                if not 1 <= n <= 5:
                    raise ValueError(f"{row['email_id']}: {axis}={v} is outside 1-5")
                vals[axis] = n
            scored.append({**row, **vals})
    return scored, unscored


def summarize(scored: list[dict]) -> dict:
    n = len(scored)
    out = {"n": n, "axes": {}}
    for a in AXES:
        vals = [r[a] for r in scored]
        out["axes"][a] = {
            "mean": sum(vals) / n if n else 0.0,
            "dist": {s: vals.count(s) for s in range(1, 6)},
        }
    passes = [r for r in scored if all(r[a] >= PASS_THRESHOLD for a in AXES)]
    out["pass"] = len(passes)
    out["by_category"] = {}
    for r in scored:
        c = out["by_category"].setdefault(r.get("category") or "?", {"n": 0, "pass": 0})
        c["n"] += 1
        c["pass"] += all(r[a] >= PASS_THRESHOLD for a in AXES)
    return out


def to_markdown(s: dict, scored: list[dict], unscored: list[str], source: Path) -> str:
    n = s["n"]
    names = {"tone_1to5": "Tone", "correctness_1to5": "Correctness", "grounding_1to5": "Grounding"}
    lines = [
        "# Draft quality: human rubric scores", "",
        f"{n} drafts scored by hand against `eval/RUBRIC.md` (source: `{source.as_posix()}`).",
    ]
    if unscored:
        lines.append(f"{len(unscored)} rows not yet scored and left out: {', '.join(unscored)}.")
    lines += [
        "",
        f"**Pass rate (all three axes ≥ {PASS_THRESHOLD}): {s['pass']}/{n} ({s['pass'] / n:.0%})**" if n else "No rows scored yet.",
        "", "| axis | mean | 1 | 2 | 3 | 4 | 5 |", "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for a in AXES:
        d = s["axes"][a]
        lines.append(f"| {names[a]} | {d['mean']:.2f} | " + " | ".join(str(d["dist"][k]) for k in range(1, 6)) + " |")
    lines += ["", "| category | scored | pass |", "|---|---:|---:|"]
    for cat, c in sorted(s["by_category"].items()):
        lines.append(f"| {cat} | {c['n']} | {c['pass']} |")
    low = [r for r in scored if any(r[a] <= 2 for a in AXES)]
    if low:
        lines += ["", "## Drafts scoring 2 or below on any axis", "",
                  "| email | tone | correctness | grounding | notes |", "|---|---:|---:|---:|---|"]
        for r in low:
            notes = (r.get("notes") or "").replace("|", "\\|").replace("\n", " ")
            lines.append(f"| {r['email_id']} | {r['tone_1to5']} | {r['correctness_1to5']} | {r['grounding_1to5']} | {notes} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> Path:
    p = argparse.ArgumentParser()
    p.add_argument("csv_path", type=Path)
    args = p.parse_args(argv)
    scored, unscored = load_scores(args.csv_path)
    md = to_markdown(summarize(scored), scored, unscored, args.csv_path)
    out = args.csv_path.with_name("draft_rubric_summary.md")
    out.write_text(md, encoding="utf-8")
    print(md)
    print(f"Wrote {out}")
    return out


if __name__ == "__main__":
    main()
