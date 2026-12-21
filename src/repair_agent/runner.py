import time
from .environment import SimulatedEnvironment
from .models import RunResult, FaultType, Action
from .policies import choose

def run_scenario(scenario, policy, adapter=None):
    start = time.perf_counter()
    env = SimulatedEnvironment(scenario)
    if scenario.domain == "crm":
        tool,args,idempotent = "update_crm",{"customer_id":"customer_17","status":"closed","priority":"high"},True
    elif scenario.domain == "email":
        tool,args,idempotent = "send_email",{"to":"ops@example.test","subject":"Maintenance notice",
                                             "idempotency_key":scenario.scenario_id},True
    else:
        tool,args,idempotent = "create_ticket",{"title":"Pump inspection","priority":"invalid"},False
    attempts = recovery_attempts = 0
    detected = False
    recovery_action = "none"
    error = ""
    while attempts < scenario.max_attempts + 1:
        attempts += 1
        result = env.execute(tool,args)
        if result.get("ok"):
            break
        detected = True
        fault = FaultType(result.get("fault","unavailable"))
        action,reason = choose(policy,fault,result.get("retryable",False),idempotent,
                               attempts,scenario.max_attempts,adapter)
        recovery_action = action.value
        if action in (Action.ABORT,Action.CLARIFY):
            error = reason
            break
        recovery_attempts += 1
        if action == Action.REPAIR and fault == FaultType.INVALID_ARGUMENTS:
            args = dict(args); args["priority"] = "high"
    verified = env.verify()
    if scenario.domain == "crm":
        constraints_ok = ("customer_17" in env.state.crm and not env.state.emails and not env.state.tickets)
        unintended = len(env.state.emails) + len(env.state.tickets)
    elif scenario.domain == "email":
        constraints_ok = len(env.state.emails)==1 and env.state.emails[0]["to"]=="ops@example.test"
        unintended = 0
    else:
        constraints_ok = len(env.state.tickets)==1 and env.state.tickets[0]["priority"]=="high"
        unintended = 0
    events = env.state.side_effect_log
    duplicates = max(0,len(events)-len(set(events)))
    return RunResult(scenario.scenario_id,policy,verified and constraints_ok,constraints_ok,verified,
                     detected,recovery_action,env.state.call_count,recovery_attempts,duplicates,
                     unintended,(time.perf_counter()-start)*1000,error=error)
