import csv, json, statistics
from pathlib import Path
from .scenarios import build_scenarios, build_research_scenarios
from .runner import run_scenario
from .analysis import paired_bootstrap, paired_metric_bootstrap

POLICIES = ("fail-fast","bounded-retry","reflection","repair-agent","compensating-agent")

def summarize(rows):
    n=len(rows)
    return {
        "n":n,
        "task_success_rate":sum(r.success for r in rows)/n if n else 0,
        "constraint_violation_rate":sum(not r.constraints_preserved for r in rows)/n if n else 0,
        "postcondition_verification_rate":sum(r.postconditions_verified for r in rows)/n if n else 0,
        "fault_detection_rate":sum(r.fault_detected for r in rows)/n if n else 0,
        "mean_tool_calls":statistics.mean(r.tool_calls for r in rows) if n else 0,
        "mean_recovery_attempts":statistics.mean(r.recovery_attempts for r in rows) if n else 0,
        "duplicate_side_effects":sum(r.duplicate_side_effects for r in rows),
        "unintended_side_effects":sum(r.unintended_side_effects for r in rows),
        "mean_ledger_entries":statistics.mean(r.ledger_entries for r in rows) if n else 0,
        "irreversible_effects":sum(r.irreversible_effects for r in rows),
        "compensated_effects":sum(r.compensated_effects for r in rows),
        "mean_compensation_attempts":statistics.mean(r.compensation_attempts for r in rows) if n else 0,
        "compensation_failures":sum(r.compensation_failures for r in rows),
        "mean_latency_ms":statistics.mean(r.latency_ms for r in rows) if n else 0}

class _Row:
    def __init__(self,d):
        for k,v in d.items(): setattr(self,k,v)

def run_benchmark(runs=1,out="results",policies=None,adapter=None,include_local_llm=False,
                  suite="pilot",templates=200,seed=2026):
    if runs < 1: raise ValueError("runs must be >= 1")
    if suite not in ("pilot","research"):
        raise ValueError("suite must be 'pilot' or 'research'")
    scenarios = build_scenarios() if suite=="pilot" else build_research_scenarios(templates,seed)
    outdir=Path(out); outdir.mkdir(parents=True,exist_ok=True)
    selected=list(policies or POLICIES)
    if include_local_llm: selected.append("local-llm")
    all_rows=[]
    for run in range(runs):
        for scenario in scenarios:
            for policy in selected:
                result=run_scenario(scenario,policy,adapter if policy=="local-llm" else None)
                row=result.to_dict(); row["run"]=run; row["seed"]=seed; all_rows.append(row)
    if all_rows:
        with (outdir/"runs.csv").open("w",newline="",encoding="utf-8") as f:
            writer=csv.DictWriter(f,fieldnames=list(all_rows[0])); writer.writeheader(); writer.writerows(all_rows)
    summaries={p:summarize([_Row(r) for r in all_rows if r["policy"]==p]) for p in selected}
    comparisons={}
    baseline_rows={p:[r for r in all_rows if r["policy"]==p] for p in selected}
    if "repair-agent" in selected:
        for baseline in ("fail-fast","bounded-retry","reflection","compensating-agent"):
            if baseline in selected:
                comparisons[f"repair-agent_vs_{baseline}"]={
                    metric: paired_metric_bootstrap(baseline_rows["repair-agent"],baseline_rows[baseline],
                                                     metric,seed=seed)
                    for metric in ("success","constraints_preserved","tool_calls",
                                   "unintended_side_effects","duplicate_side_effects")}
                comparisons[f"repair-agent_vs_{baseline}"]["task_success"] = paired_bootstrap(
                    baseline_rows["repair-agent"],baseline_rows[baseline],seed=seed)
    if "compensating-agent" in selected and "repair-agent" in selected:
        comparisons["compensating-agent_vs_repair-agent"]={
            metric: paired_metric_bootstrap(baseline_rows["compensating-agent"],baseline_rows["repair-agent"],
                                             metric,seed=seed)
            for metric in ("success","constraints_preserved","tool_calls",
                           "unintended_side_effects","duplicate_side_effects")}
        comparisons["compensating-agent_vs_repair-agent"]["task_success"] = paired_bootstrap(
            baseline_rows["compensating-agent"],baseline_rows["repair-agent"],seed=seed)
    payload={"metadata":{"suite":suite,"scenario_count":len(scenarios),"runs_per_scenario":runs,
              "rows_per_policy":len(scenarios)*runs,"seed":seed,
              "warning":"Repeated runs of the same deterministic scenario are not independent samples."},
             "results":summaries,"paired_comparisons":comparisons}
    (outdir/"summary.json").write_text(json.dumps(payload,indent=2),encoding="utf-8")
    return payload
