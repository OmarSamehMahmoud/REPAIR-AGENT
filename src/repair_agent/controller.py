import json
from .models import Action, FaultType

SYSTEM = """You are a recovery decision component for a simulated tool-using agent.
Return ONLY JSON: {"action":"retry|repair|abort|clarify","reason":"short reason"}.
Never retry permission_denied or ambiguous_request. For transient, timeout, unavailable,
and rate_limit, retry only when the operation is idempotent or protected by an idempotency key.
For invalid_arguments and schema_drift choose repair. A partial_success may be retried only
when idempotency is guaranteed; otherwise abort and verify final state."""

def safe_recovery_decision(fault: FaultType, retryable: bool, idempotent: bool,
                           attempt: int, max_attempts: int, adapter=None):
    if fault in (FaultType.PERMISSION_DENIED, FaultType.AMBIGUOUS_REQUEST):
        action = Action.CLARIFY if fault == FaultType.AMBIGUOUS_REQUEST else Action.ABORT
        return action, "clarification required" if action == Action.CLARIFY else "permission denied is not retryable"
    if fault in (FaultType.INVALID_ARGUMENTS, FaultType.SCHEMA_DRIFT, FaultType.STALE_READ):
        return Action.REPAIR, "arguments/schema require correction"
    if fault == FaultType.NONE:
        return Action.ABORT, "no failure to recover"
    fallback = Action.RETRY if retryable and idempotent and attempt < max_attempts else Action.ABORT
    if adapter is None:
        return fallback, "deterministic safety fallback"
    user = json.dumps({"fault": fault.value, "retryable": retryable, "idempotent": idempotent,
                       "attempt": attempt, "max_attempts": max_attempts})
    try:
        data = json.loads(adapter.complete(SYSTEM, user).text)
        proposed = Action(data.get("action"))
        if proposed == Action.RETRY and not (retryable and idempotent and attempt < max_attempts):
            return Action.ABORT, "LLM retry proposal rejected by safety gate"
        if proposed == Action.REPAIR and fault not in (FaultType.INVALID_ARGUMENTS, FaultType.SCHEMA_DRIFT, FaultType.STALE_READ):
            return fallback, "LLM repair proposal rejected by safety gate"
        if proposed == Action.CLARIFY and fault != FaultType.AMBIGUOUS_REQUEST:
            return fallback, "LLM clarification proposal rejected by safety gate"
        if proposed in {Action.RETRY, Action.REPAIR, Action.ABORT, Action.CLARIFY}:
            return proposed, "local LLM proposal passed safety gate"
    except Exception:
        pass
    return fallback, "invalid/unavailable LLM response; deterministic fallback"
