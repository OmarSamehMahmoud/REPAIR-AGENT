import csv
import json
import statistics
from pathlib import Path

from .analysis import (holm_adjust, mcnemar_paired, paired_bootstrap,
                       paired_metric_bootstrap, wilson_interval)
from .runner import run_scenario
from .scenarios import build_research_scenarios, build_scenarios

POLICIES = ("fail-fast","bounded-retry","reflection","repair-agent","compensating-agent")
COMPARISON_METRICS = ("success","constraints_preserved","tool_calls",
                      "unintended_side_effects","duplicate_side_effects")

def summarize(rows):
    n=len(rows)
    successes=sum(r.success for r in rows)
    low,high=wilson_interval(successes,n)
    return {
        "n":n,
        "task_success_rate":successes/n if n else 0,
        "task_success_wilson95":[low,high],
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
        "mean_latency_ms":statistics.mean(r.latency_ms for r in rows) if n else 0,
        "decision_sources":_decision_sources(rows)}

def _decision_sources(rows):
    """Count who actually produced each decision (LLM vs gate override vs rules)."""
    counts={}
    for row in rows:
        source=getattr(row,"decision_source","") or "unspecified"
        counts[source]=counts.get(source,0)+1
    return dict(sorted(counts.items()))

def by_fault(rows):
    """Per-fault-type success rates, so aggregate wins cannot hide a regression."""
    breakdown={}
    for fault in sorted({r.get("fault","") for r in rows}):
        subset=[r for r in rows if r.get("fault","")==fault]
        successes=sum(r["success"] for r in subset)
        low,high=wilson_interval(successes,len(subset))
        breakdown[fault]={"n":len(subset),"task_success_rate":successes/len(subset),
                          "task_success_wilson95":[low,high]}
    return breakdown

class _Row:
    def __init__(self,d):
        for k,v in d.items(): setattr(self,k,v)

def _comparison(candidate_rows,baseline_rows,seed):
    entry={metric:paired_metric_bootstrap(candidate_rows,baseline_rows,metric,seed=seed)
           for metric in COMPARISON_METRICS}
    entry["task_success"]=paired_bootstrap(candidate_rows,baseline_rows,seed=seed)
    entry["mcnemar_scenario"]=mcnemar_paired(candidate_rows,baseline_rows,cluster="scenario")
    entry["mcnemar_template"]=mcnemar_paired(candidate_rows,baseline_rows,cluster="template")
    return entry

def run_benchmark(runs=1,out="results",policies=None,adapter=None,include_local_llm=False,
                  suite="pilot",templates=200,seed=2026,model=None):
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
    baseline_rows={p:[r for r in all_rows if r["policy"]==p] for p in selected}
    comparisons={}
    for candidate in ("repair-agent","compensating-agent","local-llm"):
        if candidate not in selected: continue
        for baseline in POLICIES:
            if baseline not in selected or baseline==candidate: continue
            comparisons[f"{candidate}_vs_{baseline}"]=_comparison(
                baseline_rows[candidate],baseline_rows[baseline],seed)
    significance={}
    for candidate in ("repair-agent","compensating-agent","local-llm"):
        keys=sorted(k for k in comparisons if k.startswith(f"{candidate}_vs_"))
        if not keys: continue
        raw={k:comparisons[k]["mcnemar_scenario"]["p_value"] for k in keys}
        adjusted=holm_adjust(raw)
        significance[candidate]={k:{"p_value":raw[k],"p_holm":adjusted[k],
                                    "win":comparisons[k]["mcnemar_scenario"]["win"],
                                    "tie":comparisons[k]["mcnemar_scenario"]["tie"],
                                    "loss":comparisons[k]["mcnemar_scenario"]["loss"]}
                                 for k in keys}
    payload={"metadata":{"suite":suite,"scenario_count":len(scenarios),"runs_per_scenario":runs,
              "rows_per_policy":len(scenarios)*runs,"seed":seed,"policies":selected,
              "strict_schema":True,"local_model":model if include_local_llm else None,
              "warning":"Repeated runs of the same deterministic scenario are not independent samples."},
             "results":summaries,
             "by_fault":{p:by_fault(baseline_rows[p]) for p in selected},
             "paired_comparisons":comparisons,
             "significance":significance}
    (outdir/"summary.json").write_text(json.dumps(payload,indent=2),encoding="utf-8")
    return payload
