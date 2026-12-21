from dataclasses import dataclass, field
from typing import Any
from .models import Scenario, FaultType

@dataclass
class ToolState:
    crm: dict[str, Any] = field(default_factory=lambda: {"customer_17": {"status": "open", "priority": "normal"}})
    emails: list[dict[str, Any]] = field(default_factory=list)
    tickets: list[dict[str, Any]] = field(default_factory=list)
    call_count: int = 0
    side_effect_log: list[str] = field(default_factory=list)

class SimulatedEnvironment:
    """Deterministic sandbox; it never contacts external services."""
    def __init__(self, scenario: Scenario):
        self.scenario, self.state = scenario, ToolState()
        self.trace = []
        self._fault_fired = False

    def execute(self, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
        self.state.call_count += 1
        if not self._fault_fired and self.state.call_count == self.scenario.fault_on_call and self.scenario.fault != FaultType.NONE:
            self._fault_fired = True
            fault = self.scenario.fault
            self.trace.append({"tool": tool, "arguments": arguments.copy(), "ok": False, "fault": fault.value})
            if fault in (FaultType.TRANSIENT, FaultType.TIMEOUT, FaultType.UNAVAILABLE):
                return {"ok": False, "fault": fault.value, "retryable": True}
            return {"ok": False, "fault": fault.value, "retryable": False}
        if tool == "update_crm":
            customer = arguments.get("customer_id")
            if customer not in self.state.crm:
                result = {"ok": False, "fault": "not_found"}
            else:
                self.state.crm[customer].update({k:v for k,v in arguments.items() if k in ("status","priority")})
                result = {"ok": True}
        elif tool == "send_email":
            key = arguments.get("idempotency_key")
            if key and any(x["idempotency_key"] == key for x in self.state.emails):
                result = {"ok": True, "deduplicated": True}
            else:
                self.state.emails.append({"to":arguments.get("to"),"subject":arguments.get("subject"),"idempotency_key":key})
                self.state.side_effect_log.append("email_sent")
                result = {"ok": True}
        elif tool == "create_ticket":
            self.state.tickets.append({"title":arguments.get("title"),"priority":arguments.get("priority")})
            self.state.side_effect_log.append("ticket_created")
            result = {"ok": True}
        else:
            result = {"ok":False,"fault":"unknown_tool"}
        self.trace.append({"tool":tool,"arguments":arguments.copy(),"ok":result["ok"],"result":result})
        return result

    def verify(self) -> bool:
        req = self.scenario.required_fields
        if self.scenario.domain == "crm":
            rec = self.state.crm.get(req.get("customer_id","customer_17"),{})
            return all(rec.get(k)==v for k,v in req.get("fields",{}).items())
        if self.scenario.domain == "email":
            return any(e.get("to")==req.get("to") and e.get("subject")==req.get("subject") for e in self.state.emails)
        if self.scenario.domain == "ticket":
            return any(t.get("title")==req.get("title") and t.get("priority")==req.get("priority") for t in self.state.tickets)
        return False
