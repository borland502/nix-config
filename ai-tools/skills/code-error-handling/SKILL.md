---
name: code-error-handling
description: Use when implementing or reviewing error codes, exception handling, failure messages, retry guidance or diagnostic logs across application boundaries such as workers, APIs and CLIs.
---

# Readable errors and traceable failures

Trace one failure from the failing operation through every catch, retry and
cleanup step to the caller and the operator log. Identify the existing wire
contract, logging conventions and sensitive data before choosing what to emit.

## Give each code a meaning

- Keep stable identifiers, exit behavior and retry semantics that callers
  depend on. Give each code a concise, plain-language description of what
  failed. State what the operator can safely do next when recovery is known.
- Use one authoritative mapping for the code and its safe description. Reuse
  the project's catalog or localization system. In typed code, derive the code
  type from the mapping or check that it covers every supported code.
- Use the mapping in human-facing output and structured logs. Preserve any
  contractually fixed output byte for byte, including messages parsed by
  scripts. Put the explanation in a separate human view or the operator log
  when the caller requires an exact format.
- Treat unknown codes and remote messages as untrusted. Use a safe fallback
  and a correlation ID that lets support find the specific invocation.
- Distinguish an uncertain outcome from a confirmed failure. Check the
  operation's idempotency rules before advising a retry. A second attempt
  with a fresh identifier can duplicate a completed operation.

## Preserve the cause

Keep the original exception when adding context. Rethrow it or wrap it using
the language's cause mechanism. A new exception built from the code or the
old message alone loses the original stack and nested causes. If cleanup or
recovery also fails, record that failure separately under the same correlation
ID. Keep the primary failure available. Surface cleanup failure on its own
when the main operation succeeded and cleanup matters to the result.

At the boundary that owns reporting, record the failing operation, code,
description and safe correlation fields. Walk the cause chain with cycle and
depth limits. Retain useful exception types, underlying service or database
codes, sanitized messages and source frames from the original failure.
A category and a request ID alone can still leave the operator guessing.

Use known-safe message templates or fixed fragments. Redact unknown free text.
Strip stack headers, arguments and private paths. Keep useful function names
and source coordinates. Exclude raw payloads, row values, SQL, credentials
and secrets. Check what the runtime prints automatically when an exception
escapes, including nested causes. Keep diagnostic details inside the trusted
boundary.

## Example

A receipt write times out and the subsequent status check also fails. The
caller already handles `SAVE_UNCONFIRMED`. The CLI displays
“[SAVE_UNCONFIRMED] Could not confirm that the receipt was saved. Check the
receipt status before submitting again.” The worker records the same code
and description, operation `save-receipt`, request ID and original timeout
location. It records the failed status check separately. The caller can still
recognize the code and support can distinguish both failures.

## Verify the two views

Trigger a representative nested failure with synthetic sensitive data. Check
the caller's actual output and the captured log. Confirm that support can
locate the cause, that secrets are absent and that the original contract
survives. Exercise an unknown error and a secondary failure where applicable.
Apply the `flow-test-driven-development` retention rule. Keep a new check only
if it catches a distinct, observable failure the remaining checks would miss.
If the project maintains an error reference, keep its meaning and recovery
steps consistent within the authorized scope.
