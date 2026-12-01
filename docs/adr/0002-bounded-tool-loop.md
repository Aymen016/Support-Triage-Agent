# 0002. Bounded tool loop with forced escalation

Status: Accepted (reasoning to be confirmed by the author)

## Context
An agent that chooses its own next tool can loop, wander, or run up cost.

## Decision
`agent/loop.py` caps a run at 8 steps (`MAX_STEPS_DEFAULT`). Hitting the cap, a classification confidence below 0.6, an unknown tool, or a tool error forces escalation to a human.

## Consequences
- Worst-case cost and latency per email are bounded.
- Some answerable emails get escalated. The 0.6 threshold is a tunable setting, not a measured optimum.

## Alternatives considered
Unbounded loop with a token budget. A step cap is simpler to reason about and to test.
