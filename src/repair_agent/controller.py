import json
from dataclasses import dataclass
from .models import Action, FaultType

@dataclass
class Decision:
    """A recovery decision plus the provenance of who actually made it.

    ``source`` is ``deterministic`` for the rule-based controller, ``baseline``
    for the comparison policies, ``llm`` when a local model proposal passed the
    safety gate, ``safety-gate`` when the gate overrode a proposal, and
    ``llm-fallback`` when the model reply was unusable. Unpacking as
    ``action, reason = decision`` is supported to keep call sites simple.
    """
    action: Action
    reason: str
    source: str = "deterministic"

    def __iter__(self):
        yield self.action
        yield self.reason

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
        return Decision(action, "clarification required" if action == Action.CLARIFY
                        else "permission denied is not retryable")
    if fault in (FaultType.INVALID_ARGUMENTS, FaultType.SCHEMA_DRIFT, FaultType.STALE_READ):
        return Decision(Action.REPAIR, "arguments/schema require correction")
    if fault == FaultType.NONE:
        return Decision(Action.ABORT, "no failure to recover")
    fallback = Action.RETRY if retryable and idempotent and attempt < max_attempts else Action.ABORT
    if adapter is None:
        return Decision(fallback, "deterministic safety fallback")
    user = json.dumps({"fault": fault.value, "retryable": retryable, "idempotent": idempotent,
                       "attempt": attempt, "max_attempts": max_attempts})
    try:
        data = json.loads(adapter.complete(SYSTEM, user).text)
        proposed = Action(data.get("action"))
        if proposed == Action.RETRY and not (retryable and idempotent and attempt < max_attempts):
            return Decision(Action.ABORT, "LLM retry proposal rejected by safety gate",
                            "safety-gate")
        if proposed == Action.REPAIR and fault not in (FaultType.INVALID_ARGUMENTS,
                                                       FaultType.SCHEMA_DRIFT,
                                                       FaultType.STALE_READ):
            return Decision(fallback, "LLM repair proposal rejected by safety gate",
                            "safety-gate")
        if proposed == Action.CLARIFY and fault != FaultType.AMBIGUOUS_REQUEST:
            return Decision(fallback, "LLM clarification proposal rejected by safety gate",
                            "safety-gate")
        if proposed in {Action.RETRY, Action.REPAIR, Action.ABORT, Action.CLARIFY}:
            return Decision(proposed, "local LLM proposal passed safety gate", "llm")
    except Exception:
        pass
    return Decision(fallback, "invalid/unavailable LLM response; deterministic fallback",
                    "llm-fallback")
