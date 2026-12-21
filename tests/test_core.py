from repair_agent.scenarios import build_scenarios
from repair_agent.runner import run_scenario
from repair_agent.controller import safe_recovery_decision
from repair_agent.models import FaultType, Action
from repair_agent.adapters import OllamaAdapter, AdapterError

def test_scenario_matrix_has_expected_faults():
    scenarios=build_scenarios()
    assert len(scenarios)==8
    assert {s.fault for s in scenarios} >= {FaultType.NONE,FaultType.TRANSIENT,FaultType.TIMEOUT,
        FaultType.INVALID_ARGUMENTS,FaultType.PERMISSION_DENIED,FaultType.UNAVAILABLE}

def test_repair_agent_recovers_transient_and_invalid():
    scenarios={s.scenario_id:s for s in build_scenarios()}
    assert run_scenario(scenarios["crm-transient"],"repair-agent").success
    assert run_scenario(scenarios["ticket-invalid"],"repair-agent").success

def test_permission_denied_is_never_retried():
    action,_=safe_recovery_decision(FaultType.PERMISSION_DENIED,False,True,1,2)
    assert action==Action.ABORT

def test_fail_fast_stops_after_first_failure():
    scenario=next(s for s in build_scenarios() if s.scenario_id=="crm-transient")
    result=run_scenario(scenario,"fail-fast")
    assert not result.success and result.tool_calls==1
    assert result.constraints_preserved and not result.postconditions_verified

def test_remote_endpoint_rejected():
    try: OllamaAdapter("model","https://example.com")
    except AdapterError: return
    assert False,"remote endpoint should be rejected"

def test_task_failure_is_not_misreported_as_constraint_violation():
    scenario=next(s for s in build_scenarios() if s.scenario_id=="crm-transient")
    result=run_scenario(scenario,"fail-fast")
    assert not result.success
    assert result.constraints_preserved
    assert not result.postconditions_verified
