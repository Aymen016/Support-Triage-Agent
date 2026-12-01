# Architecture decision records

Short records of why the main design choices were made.

**Status of the "Why" sections:** these were drafted from the code. The Context and Decision sections describe what the code does. The reasoning is my best reading of the design and should be confirmed or corrected by the author before this is treated as the authoritative record.

| ADR | Decision |
|---|---|
| [0001](0001-human-approval-gate.md) | Humans approve every outgoing message |
| [0002](0002-bounded-tool-loop.md) | Bounded tool loop with forced escalation |
| [0003](0003-minimal-tool-surface.md) | Minimal, schema-validated tool surface |
| [0004](0004-orchestrator-and-fake-llm.md) | Swappable orchestrator and fake LLM |
| [0005](0005-escalate-on-failure.md) | Escalate on failure instead of retrying forever |
