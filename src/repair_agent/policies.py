from .models import Action, FaultType
from .controller import Decision, safe_recovery_decision

def choose(policy, fault, retryable, idempotent, attempt, max_attempts, adapter=None):
    if policy == "fail-fast":
        return Decision(Action.ABORT, "fail-fast baseline", "baseline")
    if policy == "bounded-retry":
        if retryable and idempotent and attempt < max_attempts:
            return Decision(Action.RETRY, "bounded retry baseline", "baseline")
        return Decision(Action.ABORT, "retry unsafe or budget exhausted", "baseline")
    if policy == "reflection":
        if attempt < max_attempts and fault != FaultType.PERMISSION_DENIED:
            action = Action.REPAIR if fault == FaultType.INVALID_ARGUMENTS else Action.RETRY
            return Decision(action, "reflection-style baseline", "baseline")
        return Decision(Action.ABORT, "reflection budget exhausted", "baseline")
    if policy in ("repair-agent", "compensating-agent", "local-llm"):
        return safe_recovery_decision(fault, retryable, idempotent, attempt, max_attempts,
                                      adapter if policy == "local-llm" else None)
    raise ValueError(f"Unknown policy: {policy}")
