import json
from .models import Action, FaultType

SYSTEM = """You are a recovery decision component for a simulated tool-using agent.
Return ONLY JSON: {"action":"retry|repair|abort|clarify","reason":"short reason"}.
Never retry permission_denied. For transient/timeout/unavailable, retry only when the
operation is idempotent or protected by an idempotency key. For invalid_arguments choose repair."""

def safe_recovery_decision(fault: FaultType, retryable: bool, idempotent: bool,
                           attempt: int, max_attempts: int, adapter=None):
    if fault == FaultType.PERMISSION_DENIED:
        return Action.ABORT, "permission denied is not retryable"
    if fault == FaultType.INVALID_ARGUMENTS:
        return Action.REPAIR, "arguments require correction"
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
        if proposed == Action.REPAIR and fault != FaultType.INVALID_ARGUMENTS:
            return fallback, "LLM repair proposal rejected by safety gate"
        if proposed == Action.CLARIFY:
            return Action.CLARIFY, "LLM requested clarification"
        if proposed in {Action.RETRY, Action.REPAIR, Action.ABORT}:
            return proposed, "local LLM proposal passed safety gate"
    except Exception:
        pass
    return fallback, "invalid/unavailable LLM response; deterministic fallback"
