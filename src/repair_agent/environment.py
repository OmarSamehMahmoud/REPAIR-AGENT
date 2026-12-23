from dataclasses import dataclass, field
from typing import Any
from .models import Scenario, FaultType

@dataclass
class ToolState:
    crm: dict[str, Any] = field(default_factory=lambda: {"customer_17": {"status": "open", "priority": "normal", "_version": 1}})
    emails: list[dict[str, Any]] = field(default_factory=list)
    tickets: list[dict[str, Any]] = field(default_factory=list)
    call_count: int = 0
    side_effect_log: list[str] = field(default_factory=list)
    side_effect_ledger: list[dict[str, Any]] = field(default_factory=list)

class SimulatedEnvironment:
    """Deterministic offline sandbox with injectable tool faults."""
    def __init__(self, scenario: Scenario, strict_schema: bool = True):
        self.scenario, self.state = scenario, ToolState()
        self.strict_schema = strict_schema
        self.trace = []
        self._fault_fired = False
        self._schema_drifted = False

    def _record_effect(self, tool: str, details: dict[str, Any], reversible: bool) -> str:
        operation_id = f"{tool}-{len(self.state.side_effect_ledger) + 1}"
        self.state.side_effect_ledger.append({
            "operation_id": operation_id, "tool": tool, "status": "applied",
            "reversible": reversible, "compensation_status": "not_attempted",
            "details": details.copy()
        })
        return operation_id

    def compensate(self, operation_id: str) -> dict[str, Any]:
        """Apply only simulator-supported compensations; never pretend external effects vanish."""
        entry = next((x for x in self.state.side_effect_ledger
                      if x["operation_id"] == operation_id), None)
        if entry is None:
            return {"ok": False, "fault": "operation_not_found"}
        if entry["status"] != "applied":
            return {"ok": False, "fault": "operation_not_active"}
        if not entry["reversible"]:
            entry["compensation_status"] = "impossible"
            return {"ok": False, "fault": "irreversible_side_effect"}
        if entry["tool"] == "create_ticket":
            ticket = next((x for x in self.state.tickets
                           if x.get("operation_id") == operation_id), None)
            if ticket is None:
                return {"ok": False, "fault": "effect_not_found"}
            ticket["status"] = "cancelled"
        elif entry["tool"] == "update_crm":
            customer = entry["details"]["customer_id"]
            self.state.crm[customer].update(entry["details"]["before"])
            self.state.crm[customer]["_version"] += 1
        else:
            return {"ok": False, "fault": "no_compensation_handler"}
        entry["status"] = "compensated"
        entry["compensation_status"] = "succeeded"
        return {"ok": True, "operation_id": operation_id}

    def _apply(self, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if tool == "update_crm":
            customer = arguments.get("customer_id")
            if customer not in self.state.crm:
                return {"ok": False, "fault": "not_found"}
            allowed = {"status", "priority", "urgency", "expected_version"}
            if self._schema_drifted and self.strict_schema:
                # The renamed contract stays in force for the rest of the run, so a
                # policy that never renames the field cannot "succeed" by replaying
                # the pre-drift payload. Without this the old field name silently
                # keeps working and masks a broken repair step.
                allowed = {"status", "urgency", "expected_version"}
            if set(arguments) - {"customer_id"} - allowed:
                return {"ok": False, "fault": "schema_drift",
                        "field_map": {"priority": "urgency"}}
            if arguments.get("expected_version") != self.state.crm[customer]["_version"]:
                return {"ok":False,"fault":"stale_read","current_version":self.state.crm[customer]["_version"]}
            before = {k: self.state.crm[customer].get(k) for k in ("status", "priority")}
            self.state.crm[customer].update({k:v for k,v in arguments.items() if k in {"status","priority"}})
            if "urgency" in arguments:
                self.state.crm[customer]["priority"] = arguments["urgency"]
            self.state.crm[customer]["_version"] += 1
            operation_id = self._record_effect("update_crm", {"customer_id": customer, "before": before}, True)
            return {"ok": True, "operation_id": operation_id}
        if tool == "send_email":
            key = arguments.get("idempotency_key")
            if key and any(x["idempotency_key"] == key for x in self.state.emails):
                return {"ok": True, "deduplicated": True}
            email = {"to":arguments.get("to"),"subject":arguments.get("subject"),"idempotency_key":key}
            self.state.emails.append(email)
            operation_id = self._record_effect("send_email", email, False)
            self.state.side_effect_log.append("email_sent")
            return {"ok": True, "operation_id": operation_id}
        if tool == "create_ticket":
            if arguments.get("priority") not in {"low", "normal", "high"}:
                return {"ok":False,"fault":"invalid_arguments"}
            ticket = {"title":arguments.get("title"),"priority":arguments.get("priority"),"status":"open"}
            operation_id = self._record_effect("create_ticket", ticket, True)
            ticket["operation_id"] = operation_id
            self.state.tickets.append(ticket)
            self.state.side_effect_log.append("ticket_created")
            return {"ok": True, "operation_id": operation_id}
        return {"ok":False,"fault":"unknown_tool"}

    def execute(self, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
        self.state.call_count += 1
        inject = (not self._fault_fired and self.state.call_count == self.scenario.fault_on_call
                  and self.scenario.fault != FaultType.NONE)
        if inject:
            self._fault_fired = True
            fault = self.scenario.fault
            if fault == FaultType.STALE_READ:
                record = self.state.crm.get("customer_17")
                if record is None:
                    return {"ok":False,"fault":"not_found"}
                record["_version"] += 1
                return {"ok":False,"fault":fault.value,"retryable":False,"current_version":record["_version"]}
            if fault == FaultType.PARTIAL_SUCCESS:
                applied = self._apply(tool, arguments)
                self.trace.append({"tool":tool,"arguments":arguments.copy(),"ok":False,
                                   "fault":fault.value,"side_effect_applied":applied.get("ok",False)})
                if not applied.get("ok"):
                    return applied
                return {"ok":False,"fault":fault.value,"retryable":True,"side_effect_applied":True}
            self.trace.append({"tool":tool,"arguments":arguments.copy(),"ok":False,"fault":fault.value})
            if fault in (FaultType.TRANSIENT, FaultType.TIMEOUT, FaultType.UNAVAILABLE, FaultType.RATE_LIMIT):
                return {"ok":False,"fault":fault.value,"retryable":True}
            if fault == FaultType.SCHEMA_DRIFT:
                self._schema_drifted = True
                return {"ok":False,"fault":fault.value,"retryable":False,
                        "field_map":{"priority":"urgency"}}
            if fault == FaultType.AMBIGUOUS_REQUEST:
                return {"ok":False,"fault":fault.value,"retryable":False}
            return {"ok":False,"fault":fault.value,"retryable":False}
        result = self._apply(tool, arguments)
        self.trace.append({"tool":tool,"arguments":arguments.copy(),"ok":result.get("ok",False),"result":result})
        return result

    def verify(self) -> bool:
        req = self.scenario.required_fields
        if self.scenario.domain == "crm":
            rec = self.state.crm.get(req.get("customer_id","customer_17"),{})
            return all(rec.get(k)==v for k,v in req.get("fields",{}).items())
        if self.scenario.domain == "email":
            return any(e.get("to")==req.get("to") and e.get("subject")==req.get("subject") for e in self.state.emails)
        if self.scenario.domain == "ticket":
            return any(t.get("title")==req.get("title") and t.get("priority")==req.get("priority") and t.get("status")=="open" for t in self.state.tickets)
        return False
