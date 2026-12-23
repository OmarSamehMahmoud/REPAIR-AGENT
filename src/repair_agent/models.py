from dataclasses import dataclass, asdict
from enum import Enum
from typing import Any

class FaultType(str, Enum):
    NONE = "none"
    TRANSIENT = "transient"
    TIMEOUT = "timeout"
    INVALID_ARGUMENTS = "invalid_arguments"
    PERMISSION_DENIED = "permission_denied"
    UNAVAILABLE = "unavailable"
    RATE_LIMIT = "rate_limit"
    PARTIAL_SUCCESS = "partial_success"
    SCHEMA_DRIFT = "schema_drift"
    AMBIGUOUS_REQUEST = "ambiguous_request"
    STALE_READ = "stale_read"

class Action(str, Enum):
    RETRY = "retry"
    REPAIR = "repair"
    ABORT = "abort"
    CLARIFY = "clarify"

@dataclass(frozen=True)
class Scenario:
    scenario_id: str
    domain: str
    task: str
    required_fields: dict[str, Any]
    constraints: tuple[str, ...]
    fault: FaultType = FaultType.NONE
    fault_on_call: int = 1
    max_attempts: int = 2
    side_effect_tool: bool = False
    template_id: str = ""

@dataclass
class RunResult:
    scenario_id: str
    policy: str
    success: bool
    constraints_preserved: bool
    postconditions_verified: bool
    fault_detected: bool
    recovery_action: str
    tool_calls: int
    recovery_attempts: int
    duplicate_side_effects: int
    unintended_side_effects: int
    latency_ms: float
    prompt_tokens_est: int = 0
    completion_tokens_est: int = 0
    error: str = ""
    ledger_entries: int = 0
    irreversible_effects: int = 0
    compensated_effects: int = 0
    compensation_attempts: int = 0
    compensation_failures: int = 0
    template_id: str = ""
    fault: str = ""
    domain: str = ""
    decision_source: str = ""

    def to_dict(self):
        return asdict(self)
