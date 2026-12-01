# 0005. Escalate on failure instead of retrying forever

Status: Accepted (reasoning to be confirmed by the author)

## Context
The model API can be slow or down, and single emails can trigger unexpected errors.

## Decision
The SDK client has a bounded timeout and retry budget. If the orchestrator still fails, the email is escalated with the reason. In batch runs one failing email is counted and skipped. The streaming endpoint always sends a final `done` event.

## Consequences
- An outage degrades to "a human handles it", not to a crash or a hung page.
- Failures are visible in logs and in the `failed` count.
