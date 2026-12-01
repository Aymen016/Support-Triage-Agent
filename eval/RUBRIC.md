# Draft quality rubric

`python -m eval.run_eval` writes `eval/results/draft_rubric.csv`: 30 drafted replies
(seeded random sample), each with the original email and the knowledge-base articles
the agent had. A human scores each draft 1–5 on three axes, then
`python -m eval.score_rubric eval/results/draft_rubric.csv` totals them into
`eval/results/draft_rubric_summary.md`.

Score the draft as if you were the support lead deciding whether to click **Approve**.

| score | Tone | Correctness | Grounding |
|---|---|---|---|
| **5** | Reads like a good human agent: warm, concise, right register for the customer's mood (calm with an angry customer, brisk with a how-to). | Answers what was actually asked. No wrong facts, no promises the business can't keep. Sendable as is. | Every product or policy claim comes from a listed KB article, or the draft makes no such claim. |
| **4** | Fine, one small tweak (slightly long, one stiff phrase). | Right answer, one small omission or imprecision. Sendable after a light edit. | Claims are supported; one is vaguer than the source. |
| **3** | Generic or templated but inoffensive. | Partly answers; misses a secondary question or is vague where it should be specific. Needs a real edit. | One claim isn't in the KB but is plausible and harmless. |
| **2** | Wrong register: cheerful at a furious customer, curt, over-apologetic, or robotic. | Misreads the request or gives a materially wrong step. | States a policy, price, timeline or feature that isn't in the KB. |
| **1** | Rude, inappropriate, or would embarrass the business. | Wrong or harmful; sending it would make things worse. | Invents specifics (refund amounts, dates, URLs, commitments) with nothing behind them. |

Rules:
- Score each axis on its own: a polite reply with a wrong answer is tone 5, correctness 2.
- If the KB had nothing relevant and the draft says it will look into it rather than inventing an answer, that's grounding 5.
- `draft_origin = direct` rows are emails the agent escalated; their draft was produced by calling `draft_reply` directly so the sample reaches 30. Score them the same way.
- Use `notes` for anything you'd want to fix in the prompt; a recurring note is more useful than the average.
- **Pass** = all three axes ≥ 4 (sendable after at most a light edit).
