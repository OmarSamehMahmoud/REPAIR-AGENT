from repair_agent.workflow import (
    STRATEGIES, WorkflowScenario, run_workflow, run_workflow_benchmark,
)


def test_all_workflow_strategies_preserve_final_state_on_each_fault_position():
    for step in (1, 2, 3):
        for kind in ("response_lost_after_commit", "transient_before_commit"):
            scenario = WorkflowScenario(f"s-{step}-{kind}", step, kind)
            for strategy in STRATEGIES:
                result = run_workflow(scenario, strategy)
                if kind == "response_lost_after_commit" and strategy == "no-compensation" and step in (1, 3):
                    assert not result.success, (step, kind, strategy, result)
                    assert not result.final_consistency
                else:
                    assert result.success, (step, kind, strategy, result)
                    assert result.final_consistency
                assert result.constraints_preserved == (result.success or not (step in (1, 3) and kind == "response_lost_after_commit" and strategy == "no-compensation"))


def test_blind_retry_exposes_duplicate_irreversible_email():
    scenario = WorkflowScenario("email-lost-response", 3, "response_lost_after_commit")
    unsafe = run_workflow(scenario, "no-compensation")
    safe = run_workflow(scenario, "repair-agent")
    assert unsafe.duplicate_effects == 1
    assert not unsafe.final_consistency
    assert safe.success
    assert safe.duplicate_effects == 0


def test_compensating_agent_rolls_back_reversible_partial_ticket():
    scenario = WorkflowScenario("ticket-lost-response", 1, "response_lost_after_commit")
    result = run_workflow(scenario, "compensating-agent")
    assert result.success
    assert result.compensation_attempts == 1
    assert result.compensation_overhead == 1
    assert result.recovery_action == "compensate_then_retry"


def test_workflow_benchmark_writes_raw_and_summary_outputs(tmp_path):
    result = run_workflow_benchmark(count=2, seed=17, out=tmp_path)
    assert result["metadata"]["scenario_count"] == 12
    assert set(result["results"]) == set(STRATEGIES)
    assert (tmp_path / "workflow-runs.csv").exists()
    assert (tmp_path / "workflow-summary.json").exists()
