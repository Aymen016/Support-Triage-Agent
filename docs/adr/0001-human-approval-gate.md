# 0001. Humans approve every outgoing message

Status: Accepted (reasoning to be confirmed by the author)

## Context
The agent drafts customer replies from untrusted email text. A wrong or manipulated reply sent automatically cannot be recalled.

## Decision
`approve_email()` in `api/db.py` is the only code path that sends mail. The agent can draft but has no send tool. An `auto_send_enabled` setting exists in the schema but is inert.

## Consequences
- A prompt injection can at worst produce a bad draft that a person must still approve.
- Throughput is limited by reviewer time.
- Reviewer fatigue is a residual risk (see the threat model).

## Alternatives considered
Auto-send above a confidence threshold. Rejected for now because confidence from the model is not calibrated.
