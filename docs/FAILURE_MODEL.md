# Extended failure and side-effect model

The simulator now includes additional controlled fault classes:

- **Rate limit:** retryable response; recovery remains bounded and idempotency-aware.
- **Partial success:** the tool applies its mutation but returns a failure response. The controller must inspect final state before deciding whether another attempt is safe.
- **Schema drift:** injected tool-contract mismatch; the recovery policy may repair arguments.
- **Ambiguous request:** the controller must ask for clarification rather than guess or mutate state.
- **Stale read/version conflict:** a concurrent writer advances the CRM record version after the agent reads it. The agent refreshes the returned version token before retrying the idempotent update.

The partial-success cases deliberately contrast an idempotent email operation (stable idempotency key)
with a non-idempotent ticket creation. The deterministic REPAIR-AGENT controller retries the former
only when protected by the key and aborts the latter, then verifies the already-applied side effect.
The reflection baseline is intentionally less conservative and can create a duplicate ticket.

These are simulator abstractions, not measurements from production APIs. Stale-read/version-conflict
workflows and irreversible multi-step transactions remain future extensions; they are not claimed
as implemented by this release.


## Transaction ledger and compensation boundary

Every successful mutation receives a per-run operation ID and a ledger entry with its
tool, applied status, reversibility classification, and compensation status. CRM updates
retain a before-image; simulated ticket creation can be compensated by cancelling the
ticket. Email delivery is explicitly irreversible: the simulator refuses to label a sent
email as undone. Compensation is a new business action, not time travel or proof that
an external recipient did not receive a message.

Run-level results and benchmark summaries expose ledger-entry counts, irreversible
effects, and successful compensations. These are simulator measurements; real APIs
must supply durable idempotency keys, transaction identifiers, and authoritative
postcondition reads before equivalent guarantees can be claimed.
