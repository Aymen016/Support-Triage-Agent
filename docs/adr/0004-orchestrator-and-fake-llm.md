# 0004. Swappable orchestrator and fake LLM

Status: Accepted (reasoning to be confirmed by the author)

## Context
Tests and demos should not need an API key, cost money, or vary run to run.

## Decision
The loop depends on an `Orchestrator` interface and an LLM client interface. `ScriptedOrchestrator` and `FakeLLMClient` provide deterministic behaviour. The API falls back to them when `ANTHROPIC_API_KEY` is unset.

## Consequences
- CI runs the full loop offline and fast.
- Fake behaviour can drift from the real model, so the eval harness exists to measure the real one.
