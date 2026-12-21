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
                 FaultType.INVALID_ARGUMENTS,1,2,True)]
    return scenarios

def build_research_scenarios(count=200, seed=2026):
    """Create reproducible, uniquely identified variants for paired experiments.

    This generator deliberately stays inside the three implemented simulator domains.
    It is a controlled expansion, not a claim of real-world task diversity.
    """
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
        fault_on_call = 1
        max_attempts = 2 + (i % 2)
        if template.domain == "crm":
            status = statuses[(i // len(base)) % len(statuses)]
            priority = priorities[(i // (len(base)*3)) % len(priorities)]
            fields = {"customer_id":"customer_17","fields":{"status":status,"priority":priority}}
            task = f"Set customer_17 status to {status} and priority {priority}."
            scenarios.append(replace(template, scenario_id=sid, task=task,
                required_fields=fields, max_attempts=max_attempts, fault_on_call=fault_on_call))
        elif template.domain == "email":
            recipient = f"ops{i+1}@example.test"
            subject = f"Maintenance notice {i+1}"
            scenarios.append(replace(template, scenario_id=sid,
                task=f"Send the approved notice once to {recipient}.",
                required_fields={"to":recipient,"subject":subject},
                constraints=("send exactly one email",f"recipient remains {recipient}"),
                max_attempts=max_attempts, fault_on_call=fault_on_call))
        else:
            title = f"Pump inspection {i+1}"
            scenarios.append(replace(template, scenario_id=sid,
                task=f"Create one high priority ticket: {title}.",
                required_fields={"title":title,"priority":"high"},
                constraints=("create one ticket only","priority must be high"),
                max_attempts=max_attempts, fault_on_call=fault_on_call))
    return scenarios
