import csv, json, statistics
from pathlib import Path
from .scenarios import build_scenarios
from .runner import run_scenario

POLICIES = ("fail-fast","bounded-retry","reflection","repair-agent")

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
        "mean_latency_ms":statistics.mean(r.latency_ms for r in rows) if n else 0}

class _Row:
    def __init__(self,d):
        for k,v in d.items(): setattr(self,k,v)

def run_benchmark(runs=1,out="results",policies=None,adapter=None,include_local_llm=False):
    if runs < 1: raise ValueError("runs must be >= 1")
    outdir=Path(out); outdir.mkdir(parents=True,exist_ok=True)
    selected=list(policies or POLICIES)
    if include_local_llm: selected.append("local-llm")
    all_rows=[]
    for run in range(runs):
        for scenario in build_scenarios():
            for policy in selected:
                result=run_scenario(scenario,policy,adapter if policy=="local-llm" else None)
                row=result.to_dict(); row["run"]=run; all_rows.append(row)
    if all_rows:
        with (outdir/"runs.csv").open("w",newline="",encoding="utf-8") as f:
            writer=csv.DictWriter(f,fieldnames=list(all_rows[0])); writer.writeheader(); writer.writerows(all_rows)
    summaries={p:summarize([_Row(r) for r in all_rows if r["policy"]==p]) for p in selected}
    (outdir/"summary.json").write_text(json.dumps(summaries,indent=2),encoding="utf-8")
    return summaries
