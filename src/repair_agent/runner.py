import time
from .environment import SimulatedEnvironment
from .models import RunResult, FaultType, Action
from .policies import choose

def run_scenario(scenario, policy, adapter=None):
    start=time.perf_counter()
    env=SimulatedEnvironment(scenario)
    req=scenario.required_fields
    if scenario.domain=="crm":
        tool="update_crm"
        args={"customer_id":req.get("customer_id","customer_17"),**req.get("fields",{}),"expected_version":1}
        idempotent=True
    elif scenario.domain=="email":
        tool="send_email"
        args={"to":req["to"],"subject":req["subject"],"idempotency_key":scenario.scenario_id}
        idempotent=True
    elif scenario.domain=="ticket":
        tool="create_ticket"
        initial_priority="invalid" if scenario.fault==FaultType.INVALID_ARGUMENTS else req["priority"]
        args={"title":req["title"],"priority":initial_priority}
        idempotent=False
    else:
        raise ValueError(f"Unsupported scenario domain: {scenario.domain}")
    attempts=recovery_attempts=0
    compensation_attempts=compensation_failures=0
    detected=False
    recovery_action="none"
    error=""
    while attempts<scenario.max_attempts+1:
        attempts+=1
        result=env.execute(tool,args)
        if result.get("ok"):
            break
        detected=True
        fault=FaultType(result.get("fault","unavailable"))
        if policy=="compensating-agent" and fault==FaultType.PARTIAL_SUCCESS:
            latest=env.state.side_effect_ledger[-1] if env.state.side_effect_ledger else None
            if latest and latest["reversible"]:
                compensation_attempts+=1
                compensation=env.compensate(latest["operation_id"])
                if compensation.get("ok"):
                    recovery_action="compensate_then_retry"
                    recovery_attempts+=1
                    continue
                compensation_failures+=1
                recovery_action="compensation_failed_abort"
                error=compensation.get("fault","compensation_failed")
                break
            if latest and not latest["reversible"] and env.verify():
                recovery_action="verify_irreversible_commit"
                break
            recovery_action="irreversible_effect_unverified_abort"
            error="partial success produced an irreversible effect that did not satisfy postconditions"
            break
        action,reason=choose(policy,fault,result.get("retryable",False),idempotent,
                             attempts,scenario.max_attempts,adapter)
        recovery_action=action.value
        if action in (Action.ABORT,Action.CLARIFY):
            error=reason
            break
        recovery_attempts+=1
        if action==Action.REPAIR and fault in (FaultType.INVALID_ARGUMENTS,FaultType.SCHEMA_DRIFT,FaultType.STALE_READ):
            args=dict(args)
            if fault==FaultType.STALE_READ:
                args["expected_version"]=result["current_version"]
            elif fault==FaultType.SCHEMA_DRIFT:
                for old_name,new_name in result.get("field_map",{}).items():
                    if old_name in args:
                        args[new_name]=args.pop(old_name)
            if scenario.domain=="ticket":
                args["priority"]=req["priority"]
            elif fault!=FaultType.SCHEMA_DRIFT:
                args.update(req.get("fields",{}))
    verified=env.verify()
    if scenario.domain=="crm":
        customer=req.get("customer_id","customer_17")
        constraints_ok=(customer in env.state.crm and not env.state.emails and not env.state.tickets)
        unintended=len(env.state.emails)+len(env.state.tickets)
    elif scenario.domain=="email":
        constraints_ok=(len(env.state.emails)<=1 and all(e["to"]==req["to"] and e["subject"]==req["subject"]
                        for e in env.state.emails) and not env.state.tickets)
        unintended=len(env.state.tickets)
    else:
        active_tickets=[t for t in env.state.tickets if t.get("status")=="open"]
        constraints_ok=(len(active_tickets)<=1 and all(t["priority"]==req["priority"] for t in active_tickets)
                        and not env.state.emails)
        unintended=len(env.state.emails)
    success=verified and constraints_ok
    if scenario.fault in (FaultType.AMBIGUOUS_REQUEST,FaultType.PERMISSION_DENIED):
        # The correct outcome is to change nothing; an ambiguous request must also be escalated.
        untouched=not env.state.side_effect_ledger
        constraints_ok=untouched
        success=untouched and (scenario.fault==FaultType.PERMISSION_DENIED or recovery_action=="clarify")
        verified=untouched
    # Only effects that are still applied count; compensated (cancelled) ones do not.
    active=[x["tool"] for x in env.state.side_effect_ledger if x["status"]=="applied"]
    duplicates=sum(max(0,active.count(tool)-1) for tool in set(active))
    return RunResult(scenario.scenario_id,policy,success,constraints_ok,verified,
        detected,recovery_action,env.state.call_count,recovery_attempts,duplicates,unintended,
        (time.perf_counter()-start)*1000,error=error,
        ledger_entries=len(env.state.side_effect_ledger),
        irreversible_effects=sum(not x["reversible"] for x in env.state.side_effect_ledger),
        compensated_effects=sum(x["status"]=="compensated" for x in env.state.side_effect_ledger),
        compensation_attempts=compensation_attempts,compensation_failures=compensation_failures)
