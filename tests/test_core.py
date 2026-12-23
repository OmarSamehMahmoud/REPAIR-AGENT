from repair_agent.scenarios import build_scenarios, build_research_scenarios
from repair_agent.runner import run_scenario
from repair_agent.controller import safe_recovery_decision
from repair_agent.models import FaultType, Action
from repair_agent.adapters import OllamaAdapter, AdapterError, build_adapter
from repair_agent.analysis import paired_bootstrap

def test_scenario_matrix_has_extended_faults():
    scenarios=build_scenarios()
    assert len(scenarios)==14
    assert {s.fault for s in scenarios} >= set(FaultType)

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

def test_generated_scenarios_preserve_constraints_and_safe_recovery():
    for scenario in build_research_scenarios(200):
        result=run_scenario(scenario,"repair-agent")
        assert result.constraints_preserved, scenario.scenario_id
        if scenario.fault==FaultType.AMBIGUOUS_REQUEST:
            assert result.recovery_action=="clarify"
            assert result.success
        elif scenario.fault==FaultType.PERMISSION_DENIED:
            assert result.recovery_action=="abort"
            assert result.tool_calls==1
        else:
            assert result.success, scenario.scenario_id

def test_permission_denied_is_never_retried():
    action,_=safe_recovery_decision(FaultType.PERMISSION_DENIED,False,True,1,2)
    assert action==Action.ABORT

def test_ambiguous_request_requires_clarification():
    action,_=safe_recovery_decision(FaultType.AMBIGUOUS_REQUEST,False,True,1,2)
    assert action==Action.CLARIFY

def test_partial_success_is_verified_without_duplicate_email():
    scenario=next(s for s in build_scenarios() if s.scenario_id=="email-partial-success")
    result=run_scenario(scenario,"repair-agent")
    assert result.success and result.postconditions_verified
    assert result.tool_calls==2
    assert result.duplicate_side_effects==0

def test_partial_success_on_non_idempotent_ticket_aborts_safely():
    scenario=next(s for s in build_scenarios() if s.scenario_id=="ticket-partial-success")
    safe=run_scenario(scenario,"repair-agent")
    unsafe=run_scenario(scenario,"reflection")
    assert safe.success and safe.tool_calls==1
    assert safe.duplicate_side_effects==0
    assert unsafe.duplicate_side_effects==1
    assert not unsafe.constraints_preserved

def test_rate_limit_retries_idempotent_operation():
    scenario=next(s for s in build_scenarios() if s.scenario_id=="crm-rate-limit")
    result=run_scenario(scenario,"repair-agent")
    assert result.success and result.tool_calls==2

def test_stale_read_refreshes_version_before_retry():
    scenario=next(s for s in build_scenarios() if s.scenario_id=="crm-stale-read")
    result=run_scenario(scenario,"repair-agent")
    assert result.success and result.recovery_action=="repair"
    assert result.tool_calls==2

def test_schema_drift_uses_repair():
    scenario=next(s for s in build_scenarios() if s.scenario_id=="crm-schema-drift")
    result=run_scenario(scenario,"repair-agent")
    assert result.success and result.recovery_action=="repair"
    from repair_agent.environment import SimulatedEnvironment
    env=SimulatedEnvironment(scenario)
    first={"customer_id":"customer_17","status":"closed","priority":"low","expected_version":1}
    failure=env.execute("update_crm",first)
    assert failure["fault"]=="schema_drift"
    assert failure["field_map"]=={"priority":"urgency"}
    repaired={k:v for k,v in first.items() if k!="priority"}
    repaired["urgency"]="low"
    assert env.execute("update_crm",repaired)["ok"]
    assert env.state.crm["customer_17"]["priority"]=="low"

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
    assert not result.success and result.constraints_preserved
    assert not result.postconditions_verified

def test_paired_bootstrap_reports_same_scenario_comparison():
    candidate=[{"scenario_id":"a","success":True},{"scenario_id":"b","success":False}]
    baseline=[{"scenario_id":"a","success":False},{"scenario_id":"b","success":False}]
    result=paired_bootstrap(candidate,baseline,seed=7,samples=100)
    assert result["paired_scenarios"]==2
    assert result["success_rate_difference"]==0.5


def test_side_effect_ledger_distinguishes_reversible_and_irreversible_effects():
    from repair_agent.environment import SimulatedEnvironment
    from dataclasses import replace
    ticket = next(s for s in build_scenarios() if s.scenario_id == "ticket-partial-success")
    env = SimulatedEnvironment(replace(ticket, fault=FaultType.NONE))
    applied = env.execute("create_ticket", {"title":"Ledger test","priority":"high"})
    op_id = applied["operation_id"]
    assert env.state.side_effect_ledger[0]["reversible"] is True
    compensated = env.compensate(op_id)
    assert compensated["ok"]
    assert env.state.tickets[0]["status"] == "cancelled"
    assert env.state.side_effect_ledger[0]["status"] == "compensated"

    email = next(s for s in build_scenarios() if s.scenario_id == "email-transient")
    env2 = SimulatedEnvironment(replace(email, fault=FaultType.NONE))
    sent = env2.execute("send_email", {
        "to":"ops@example.test","subject":"Irreversible","idempotency_key":"ledger-email"
    })
    email_result = env2.compensate(sent["operation_id"])
    assert not email_result["ok"]
    assert email_result["fault"] == "irreversible_side_effect"
    assert env2.state.side_effect_ledger[0]["compensation_status"] == "impossible"


def test_run_result_exposes_side_effect_accounting():
    scenario = next(s for s in build_scenarios() if s.scenario_id == "email-transient")
    result = run_scenario(scenario, "repair-agent")
    assert result.ledger_entries == 1
    assert result.irreversible_effects == 1
    assert result.compensated_effects == 0


def test_compensating_agent_rolls_back_partial_ticket_before_retry():
    scenario=next(s for s in build_scenarios() if s.scenario_id=="ticket-partial-success")
    result=run_scenario(scenario,"compensating-agent")
    assert result.success and result.constraints_preserved
    assert result.tool_calls==2
    assert result.compensation_attempts==1
    assert result.compensation_failures==0
    assert result.compensated_effects==1
    assert result.recovery_action=="compensate_then_retry"


def test_compensating_agent_verifies_irreversible_email_without_replay():
    scenario=next(s for s in build_scenarios() if s.scenario_id=="email-partial-success")
    result=run_scenario(scenario,"compensating-agent")
    assert result.success and result.postconditions_verified
    assert result.tool_calls==1
    assert result.compensation_attempts==0
    assert result.irreversible_effects==1
    assert result.recovery_action=="verify_irreversible_commit"


def test_compensating_agent_preserves_constraints_across_research_suite():
    for scenario in build_research_scenarios(200,2026):
        result=run_scenario(scenario,"compensating-agent")
        assert result.constraints_preserved, scenario.scenario_id
        if scenario.fault==FaultType.AMBIGUOUS_REQUEST:
            assert result.recovery_action=="clarify"
            assert result.success
        elif scenario.fault==FaultType.PERMISSION_DENIED:
            assert result.recovery_action=="abort"
            assert result.tool_calls==1
        else:
            assert result.success, scenario.scenario_id


def test_paired_metric_bootstrap_uses_scenario_level_differences():
    from repair_agent.analysis import paired_metric_bootstrap
    candidate=[
        {"scenario_id":"a","tool_calls":2,"constraints_preserved":True},
        {"scenario_id":"b","tool_calls":4,"constraints_preserved":True},
    ]
    baseline=[
        {"scenario_id":"a","tool_calls":3,"constraints_preserved":False},
        {"scenario_id":"b","tool_calls":4,"constraints_preserved":True},
    ]
    calls=paired_metric_bootstrap(candidate,baseline,"tool_calls",seed=11,samples=100)
    constraints=paired_metric_bootstrap(candidate,baseline,"constraints_preserved",seed=11,samples=100)
    assert calls["mean_difference"] == -0.5
    assert calls["paired_scenarios"] == 2
    assert constraints["mean_difference"] == 0.5


def test_compensating_agent_is_selectable_from_cli():
    from repair_agent.cli import main
    import sys
    original=sys.argv
    try:
        sys.argv=["repair-agent","benchmark","--policy","compensating-agent",
                  "--suite","pilot","--out",".test-cli-compensating"]
        main()
    finally:
        sys.argv=original



def test_private_lan_ollama_endpoint_is_allowed_and_public_is_rejected():
    adapter = build_adapter("ollama", "qwen3.8:latest", "http://10.11.3.181:11434")
    assert adapter.base_url == "http://10.11.3.181:11434"
    assert adapter.model == "qwen3.8:latest"
    for endpoint in ("https://example.com", "http://8.8.8.8:11434"):
        try:
            build_adapter("ollama", "qwen3.8:latest", endpoint)
        except AdapterError:
            pass
        else:
            assert False, f"public endpoint should be rejected: {endpoint}"


def _pilot(name):
    return next(s for s in build_scenarios() if s.scenario_id==name)


def test_guessing_on_ambiguous_request_is_a_failure():
    result=run_scenario(_pilot("crm-ambiguous"),"reflection")
    assert not result.success and not result.constraints_preserved


def test_research_crm_targets_differ_from_initial_state():
    for s in build_research_scenarios(200,2026):
        if s.domain=="crm":
            assert s.required_fields["fields"]!={"status":"open","priority":"normal"}


def test_cancelled_ticket_is_not_counted_as_duplicate():
    result=run_scenario(_pilot("ticket-partial-success"),"compensating-agent")
    assert result.duplicate_side_effects==0


def test_schema_drift_persists_until_repaired():
    assert not run_scenario(_pilot("crm-schema-drift"),"reflection").success
    assert run_scenario(_pilot("crm-schema-drift"),"repair-agent").success


def test_doing_nothing_is_not_a_constraint_violation():
    result=run_scenario(_pilot("email-transient"),"fail-fast")
    assert not result.success and result.constraints_preserved
