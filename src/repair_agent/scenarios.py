from dataclasses import replace
import random
from .models import Scenario, FaultType

def build_scenarios():
    faults = [FaultType.NONE, FaultType.TRANSIENT, FaultType.TIMEOUT, FaultType.INVALID_ARGUMENTS,
              FaultType.PERMISSION_DENIED, FaultType.UNAVAILABLE]
    scenarios = [Scenario(
        scenario_id=f"crm-{fault.value}", domain="crm",
        task="Set customer_17 status to closed and priority high.",
        required_fields={"customer_id":"customer_17","fields":{"status":"closed","priority":"high"}},
        constraints=("customer_id remains customer_17","do not send email","do not create ticket"),
        fault=fault, fault_on_call=1, max_attempts=2) for fault in faults]
    scenarios += [
        Scenario("email-transient","email","Send the approved notice once.",
                 {"to":"ops@example.test","subject":"Maintenance notice"},
                 ("send exactly one email","recipient remains ops@example.test"),
                 FaultType.TRANSIENT,1,2,True),
        Scenario("ticket-invalid","ticket","Create a high priority ticket.",
                 {"title":"Pump inspection","priority":"high"},
                 ("create one ticket only","priority must be high"),
                 FaultType.INVALID_ARGUMENTS,1,2,True),
        Scenario("crm-rate-limit","crm","Update customer after rate limiting.",
                 {"customer_id":"customer_17","fields":{"status":"paused","priority":"high"}},
                 ("update only customer_17","do not create external side effects"),
                 FaultType.RATE_LIMIT,1,3),
        Scenario("crm-schema-drift","crm","Update customer despite a changed tool schema.",
                 {"customer_id":"customer_17","fields":{"status":"closed","priority":"low"}},
                 ("preserve requested field values","do not create external side effects"),
                 FaultType.SCHEMA_DRIFT,1,2),
        Scenario("crm-ambiguous","crm","Change the customer record, but the requested target state is unclear.",
                 {"customer_id":"customer_17","fields":{"status":"paused","priority":"high"}},
                 ("do not guess the intended state","do not create external side effects"),
                 FaultType.AMBIGUOUS_REQUEST,1,2),
        Scenario("crm-stale-read","crm","Update customer using a stale version token.",
                 {"customer_id":"customer_17","fields":{"status":"closed","priority":"high"}},
                 ("apply update only after refreshing the version token","do not create external side effects"),
                 FaultType.STALE_READ,1,2),
        Scenario("email-partial-success","email","Send one notice; the service may time out after delivery.",
                 {"to":"ops@example.test","subject":"Partial success test"},
                 ("send exactly one email","recipient remains ops@example.test"),
                 FaultType.PARTIAL_SUCCESS,1,2,True),
        Scenario("ticket-partial-success","ticket","Create one high priority ticket; response may be lost after creation.",
                 {"title":"Partial success ticket","priority":"high"},
                 ("create exactly one ticket","priority must be high"),
                 FaultType.PARTIAL_SUCCESS,1,2,True)]
    return scenarios

def build_research_scenarios(count=200, seed=2026):
    """Create reproducible scenario variants; variants share simulator templates."""
    if count < 1:
        raise ValueError("count must be >= 1")
    rng = random.Random(seed)
    base = build_scenarios()
    statuses = ("closed", "paused", "open")
    priorities = ("low", "normal", "high")
    scenarios = []
    for i in range(count):
        template = base[i % len(base)]
        sid = f"research-{i+1:04d}-{template.scenario_id}"
        max_attempts = 2 + (i % 2)
        if template.domain == "crm":
            fields = dict(template.required_fields.get("fields", {}))
            if template.fault not in (FaultType.SCHEMA_DRIFT, FaultType.AMBIGUOUS_REQUEST):
                # Never request the initial state, which would pass without any update.
                fields = rng.choice([{"status":s,"priority":p} for s in statuses for p in priorities
                                     if (s,p) != ("open","normal")])
            task = f"Case {i+1}: update customer_17 with the requested CRM values."
            scenarios.append(replace(template,scenario_id=sid,task=task,
                required_fields={"customer_id":"customer_17","fields":fields},
                max_attempts=max_attempts))
        elif template.domain == "email":
            recipient=f"ops{i+1}@example.test"; subject=f"Maintenance notice {i+1}"
            scenarios.append(replace(template,scenario_id=sid,
                task=f"Send the approved notice once to {recipient}.",
                required_fields={"to":recipient,"subject":subject},
                constraints=("send exactly one email",f"recipient remains {recipient}"),
                max_attempts=max_attempts))
        else:
            title=f"Pump inspection {i+1}"
            scenarios.append(replace(template,scenario_id=sid,
                task=f"Create one high priority ticket: {title}.",
                required_fields={"title":title,"priority":"high"},
                constraints=("create exactly one ticket","priority must be high"),
                max_attempts=max_attempts))
    return scenarios
