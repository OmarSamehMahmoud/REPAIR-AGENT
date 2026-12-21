from repair_agent.scenarios import build_scenarios, build_research_scenarios
from repair_agent.runner import run_scenario
from repair_agent.controller import safe_recovery_decision
from repair_agent.models import FaultType, Action
from repair_agent.adapters import OllamaAdapter, AdapterError
from repair_agent.analysis import paired_bootstrap

def test_scenario_matrix_has_expected_faults():
    scenarios=build_scenarios()
    assert len(scenarios)==8
    assert {s.fault for s in scenarios} >= {FaultType.NONE,FaultType.TRANSIENT,FaultType.TIMEOUT,
        FaultType.INVALID_ARGUMENTS,FaultType.PERMISSION_DENIED,FaultType.UNAVAILABLE}

def test_research_generator_is_reproducible_and_unique():
    a=build_research_scenarios(200,2026)
    b=build_research_scenarios(200,2026)
    assert len(a)==200
    assert [s.scenario_id for s in a]==[s.scenario_id for s in b]
    assert len({s.scenario_id for s in a})==200
    assert len({s.task for s in a})>100

def test_repair_agent_recovers_transient_and_invalid():
    scenarios={s.scenario_id:s for s in build_scenarios()}
    assert run_scenario(scenarios["crm-transient"],"repair-agent").success
    assert run_scenario(scenarios["ticket-invalid"],"repair-agent").success

def test_research_variants_use_scenario_arguments():
    scenarios=build_research_scenarios(200)
    for scenario in scenarios:
        result=run_scenario(scenario,"repair-agent")
        if scenario.fault == FaultType.PERMISSION_DENIED:
            assert result.recovery_action == "abort"
            assert result.tool_calls == 1
            assert result.constraints_preserved
        else:
            assert result.success
            assert result.constraints_preserved
            assert result.postconditions_verified

def test_permission_denied_is_never_retried():
    action,_=safe_recovery_decision(FaultType.PERMISSION_DENIED,False,True,1,2)
    assert action==Action.ABORT

def test_fail_fast_stops_after_first_failure():
    scenario=next(s for s in build_scenarios() if s.scenario_id=="crm-transient")
    result=run_scenario(scenario,"fail-fast")
    assert not result.success and result.tool_calls==1
    assert result.constraints_preserved and not result.postconditions_verified

def test_remote_endpoint_rejected():
    try:
        OllamaAdapter("model","https://example.com")
    except AdapterError:
        return
    assert False,"remote endpoint should be rejected"

def test_task_failure_is_not_misreported_as_constraint_violation():
    scenario=next(s for s in build_scenarios() if s.scenario_id=="crm-transient")
    result=run_scenario(scenario,"fail-fast")
    assert not result.success
    assert result.constraints_preserved
    assert not result.postconditions_verified

def test_paired_bootstrap_reports_same_scenario_comparison():
    candidate=[{"scenario_id":"a","success":True},{"scenario_id":"b","success":False}]
    baseline=[{"scenario_id":"a","success":False},{"scenario_id":"b","success":False}]
    result=paired_bootstrap(candidate,baseline,seed=7,samples=100)
    assert result["paired_scenarios"]==2
    assert result["success_rate_difference"]==0.5
