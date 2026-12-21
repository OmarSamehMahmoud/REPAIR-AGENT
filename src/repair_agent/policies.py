from .models import Action, FaultType
from .controller import safe_recovery_decision

def choose(policy, fault, retryable, idempotent, attempt, max_attempts, adapter=None):
    if policy == "fail-fast":
        return Action.ABORT, "fail-fast baseline"
    if policy == "bounded-retry":
        if retryable and idempotent and attempt < max_attempts:
            return Action.RETRY, "bounded retry baseline"
        return Action.ABORT, "retry unsafe or budget exhausted"
    if policy == "reflection":
        if attempt < max_attempts and fault != FaultType.PERMISSION_DENIED:
            return (Action.REPAIR if fault == FaultType.INVALID_ARGUMENTS else Action.RETRY), "reflection-style baseline"
        return Action.ABORT, "reflection budget exhausted"
    if policy in ("repair-agent", "compensating-agent", "local-llm"):
        return safe_recovery_decision(fault, retryable, idempotent, attempt, max_attempts,
                                      adapter if policy == "local-llm" else None)
    raise ValueError(f"Unknown policy: {policy}")
