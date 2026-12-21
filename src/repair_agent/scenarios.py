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
