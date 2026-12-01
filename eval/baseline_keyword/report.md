# Eval results

> ⚠️ **FAKE RUN — keyword baseline, not the agent's accuracy.** No model was called: categories and urgency come from `FakeLLMClient`'s keyword rules (e.g. "refund" → billing) and the tool order from `ScriptedOrchestrator`. Use these numbers only as a floor the real agent should beat.

Generated 2026-12-01 18:51 UTC by `python -m eval.run_eval --fake` over the 50 labelled fixtures in `ingest/fixtures/`.
Every email goes through the full agent loop (`agent/loop.py`), so these numbers include the
orchestrator's tool choices and the forced low-confidence escalation, not just the raw classifier.

## Summary

| metric | result |
|---|---:|
| Category accuracy | 38/50 (76%) |
| Urgency accuracy | 27/50 (54%) |
| High-urgency recall | 72% |
| Escalation accuracy | 37/50 (74%) |
| Escalation precision | 81% |
| Escalation recall | 57% |
| Escalation F1 | 67% |

## Category

Rows are the labelled category, columns what the agent predicted. The diagonal (bold) is correct.

| expected \ predicted | bug_report | billing | how_to | sales | spam | other |
|---|---:|---:|---:|---:|---:|---:|
| bug_report | **6** | 1 | 1 | 0 | 0 | 4 |
| billing | 1 | **13** | 0 | 0 | 0 | 0 |
| how_to | 0 | 2 | **8** | 0 | 0 | 1 |
| sales | 0 | 0 | 0 | **4** | 0 | 1 |
| spam | 0 | 0 | 0 | 0 | **5** | 0 |
| other | 1 | 0 | 0 | 0 | 0 | **2** |

| class | precision | recall | F1 | support |
|---|---:|---:|---:|---:|
| bug_report | 75% | 50% | 60% | 12 |
| billing | 81% | 93% | 87% | 14 |
| how_to | 89% | 73% | 80% | 11 |
| sales | 100% | 80% | 89% | 5 |
| spam | 100% | 100% | 100% | 5 |
| other | 25% | 67% | 36% | 3 |

## Urgency

| expected \ predicted | high | medium | low |
|---|---:|---:|---:|
| high | **13** | 5 | 0 |
| medium | 0 | **5** | 4 |
| low | 3 | 11 | **9** |

| class | precision | recall | F1 | support |
|---|---:|---:|---:|---:|
| high | 81% | 72% | 76% | 18 |
| medium | 24% | 56% | 33% | 9 |
| low | 69% | 39% | 50% | 23 |

## Escalation

Positive class = escalated to a human (by the model or by the loop's forced escalation).

| | predicted escalate | predicted draft |
|---|---:|---:|
| **should escalate** | 13 (TP) | 10 (FN) |
| **should draft** | 3 (FP) | 24 (TN) |

Precision 81% · Recall 57% · F1 67%.
A false negative (an email that needed a human but got an auto-draft) is the costlier error here.

## Every miss (38 of 50 emails wrong on at least one label)

| email | category (exp → pred) | urgency (exp → pred) | escalate (exp → pred) | escalation reason |
|---|---|---|---|---|
| em_002 | **bug_report → other** | high | True | classification confidence 0.55 below threshold 0.6 |
| em_003 | **bug_report → other** | high | True | classification confidence 0.55 below threshold 0.6 |
| em_005 | bug_report | **high → medium** | True | classification confidence 0.55 below threshold 0.6 |
| em_006 | billing | high | **True → False** |  |
| em_007 | billing | high | **True → False** |  |
| em_008 | billing | high | **True → False** |  |
| em_009 | billing | high | **True → False** |  |
| em_010 | billing | high | **True → False** |  |
| em_011 | **bug_report → billing** | high | **True → False** |  |
| em_012 | bug_report | **high → medium** | True | classification confidence 0.55 below threshold 0.6 |
| em_013 | billing | high | **True → False** |  |
| em_014 | **bug_report → other** | **high → medium** | True | classification confidence 0.55 below threshold 0.6 |
| em_015 | bug_report | **high → medium** | True | classification confidence 0.55 below threshold 0.6 |
| em_019 | billing | **low → medium** | False |  |
| em_020 | how_to | **low → high** | False |  |
| em_021 | billing | **low → medium** | False |  |
| em_022 | **how_to → billing** | medium | False |  |
| em_023 | how_to | **medium → low** | False |  |
| em_025 | billing | **low → medium** | False |  |
| em_026 | how_to | **medium → low** | False |  |
| em_027 | billing | **low → medium** | False |  |
| em_028 | billing | **low → high** | False |  |
| em_029 | **how_to → other** | medium | **False → True** | classification confidence 0.55 below threshold 0.6 |
| em_030 | **how_to → billing** | **low → medium** | False |  |
| em_031 | sales | **low → medium** | False |  |
| em_032 | sales | **low → medium** | False |  |
| em_033 | sales | **low → medium** | False |  |
| em_034 | sales | **low → medium** | False |  |
| em_035 | **sales → other** | **low → medium** | **False → True** | classification confidence 0.55 below threshold 0.6 |
| em_041 | billing | **high → medium** | **True → False** |  |
| em_042 | how_to | **medium → low** | False |  |
| em_043 | billing | medium | **True → False** |  |
| em_045 | **other → bug_report** | medium | True | classification confidence 0.55 below threshold 0.6 |
| em_046 | other | **low → medium** | True | classification confidence 0.55 below threshold 0.6 |
| em_047 | **bug_report → other** | medium | True | classification confidence 0.55 below threshold 0.6 |
| em_048 | **bug_report → how_to** | **medium → low** | **True → False** |  |
| em_049 | **billing → bug_report** | high | True | classification confidence 0.55 below threshold 0.6 |
| em_050 | other | **low → high** | **False → True** | classification confidence 0.55 below threshold 0.6 |
