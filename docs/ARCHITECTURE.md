# Architecture

Support-Triage-Agent reads support emails, classifies them, searches a knowledge base, and either drafts a reply or escalates to a human. Nothing is sent without a human clicking approve.

```mermaid
flowchart LR
    subgraph Ingest
        G[Gmail API] --> S[Email source]
        F[Fixtures, 50 emails] --> S
    end
    S --> P[api/pipeline.py]
    P --> L[Agent loop<br/>agent/loop.py<br/>max 8 steps]
    L <--> O[Orchestrator<br/>picks the next tool]
    L --> T[Tools<br/>classify, extract, search KB,<br/>draft reply, escalate]
    T --> M[(LLM)]
    O --> M
    L -->|drafted or escalated| DB[(SQLite / SQL DB)]
    DB --> API[FastAPI<br/>api/main.py]
    API <--> UI[React review UI]
    UI -->|approve| GATE{approve_email gate}
    GATE -->|only send path| GM[Gmail send]
    GATE --> SH[Sheets log]
```

## Components

| Component | File | Responsibility |
|---|---|---|
| Agent loop | `agent/loop.py` | Runs the tool-calling loop. Caps steps at 8, forces escalation on low confidence (below 0.6), unknown tools, tool failures, or hitting the step cap. |
| Orchestrator | `agent/orchestrator.py` | Decides which tool to call next. `AnthropicOrchestrator` uses the model; `ScriptedOrchestrator` is deterministic for tests and offline demos. |
| Tools | `agent/tool_specs.py`, `agent/tools/` | The five model-callable tools. `log_to_sheet` is not model-callable. Arguments are schema-validated and unknown keys dropped. |
| LLM client | `agent/llm_client.py` | Real client and `FakeLLMClient`. Bounded timeout and retries. |
| Observability | `agent/observability.py` | JSON logs, request IDs, token metering, optional cost estimate. |
| API | `api/main.py` | Routes for the queue, approve/reject/escalate, settings, `/run`, and the `/run/stream` SSE feed. |
| Persistence | `api/db.py` | Stores runs, steps and email state. `approve_email` is the only code path that can send. |
| Eval | `eval/` | Full-loop evaluation over labelled emails. |

## Request flow

1. `/run` or `/run/stream` loads emails (Gmail if connected, else fixtures) and skips ones already seen.
2. Each email goes through the agent loop. Every tool call becomes a recorded step with latency and tokens.
3. The result is saved as `drafted` or `escalated` and appears in the review queue.
4. A human approves, edits, rejects or escalates. Approval is the only way a message is sent.

## Failure behaviour

- Model API down or slow: the SDK retries, then the email is escalated with the reason.
- One email raising an error does not stop the batch.
- Anything the agent is unsure about becomes an escalation, never a guess.

See `docs/THREAT_MODEL.md` for the security view and `docs/adr/` for why the main choices were made.
