# 0003. Minimal, schema-validated tool surface

Status: Accepted (reasoning to be confirmed by the author)

## Context
Tools are the agent's only way to act. Each extra tool is extra attack surface when the input is untrusted.

## Decision
Five model-callable tools only: classify, extract customer info, search the knowledge base, draft a reply, escalate. There are no refund, send or delete tools. Arguments are validated against a schema and unexpected keys are dropped. `log_to_sheet` is called by the loop, not the model.

## Consequences
- Injected instructions cannot trigger actions that no tool exists for.
- Adding a capability means adding a tool deliberately, with tests.
