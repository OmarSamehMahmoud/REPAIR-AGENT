import random
from collections import defaultdict

def _scenario_means(rows):
    grouped=defaultdict(list)
    for row in rows:
        grouped[row["scenario_id"]].append(1.0 if row["success"] else 0.0)
    return {key:sum(values)/len(values) for key,values in grouped.items()}

def paired_bootstrap(candidate_rows, baseline_rows, seed=2026, samples=2000):
    """Scenario-level paired bootstrap for binary task success.

    Repeated runs are averaged within scenario before resampling, so deterministic
    replay rows are not incorrectly treated as independent scenarios.
    """
    candidate=_scenario_means(candidate_rows)
    baseline=_scenario_means(baseline_rows)
    ids=sorted(set(candidate).intersection(baseline))
    if not ids:
        return {"paired_scenarios":0,"success_rate_difference":None,"ci95":[None,None],
                "win_tie_loss":{"win":0,"tie":0,"loss":0}}
    diffs=[candidate[i]-baseline[i] for i in ids]
    observed=sum(diffs)/len(diffs)
    rng=random.Random(seed)
    boot=[]
    for _ in range(samples):
        draw=[diffs[rng.randrange(len(diffs))] for _ in diffs]
        boot.append(sum(draw)/len(draw))
    boot.sort()
    low=boot[int(0.025*(samples-1))]
    high=boot[int(0.975*(samples-1))]
    return {"paired_scenarios":len(ids),"success_rate_difference":observed,
            "ci95":[low,high],
            "win_tie_loss":{"win":sum(d>0 for d in diffs),
                            "tie":sum(d==0 for d in diffs),
                            "loss":sum(d<0 for d in diffs)},
            "method":"paired scenario bootstrap; binary success averaged across repeats",
            "bootstrap_samples":samples,"seed":seed}


def paired_metric_bootstrap(candidate_rows, baseline_rows, metric, seed=2026, samples=2000):
    """Paired scenario bootstrap for a numeric per-run metric."""
    grouped_candidate=defaultdict(list)
    grouped_baseline=defaultdict(list)
    for row in candidate_rows:
        grouped_candidate[row["scenario_id"]].append(float(row[metric]))
    for row in baseline_rows:
        grouped_baseline[row["scenario_id"]].append(float(row[metric]))
    ids=sorted(set(grouped_candidate).intersection(grouped_baseline))
    if not ids:
        return {"metric":metric,"paired_scenarios":0,"mean_difference":None,"ci95":[None,None]}
    diffs=[sum(grouped_candidate[i])/len(grouped_candidate[i]) -
           sum(grouped_baseline[i])/len(grouped_baseline[i]) for i in ids]
    observed=sum(diffs)/len(diffs)
    rng=random.Random(seed)
    boot=[]
    for _ in range(samples):
        draw=[diffs[rng.randrange(len(diffs))] for _ in diffs]
        boot.append(sum(draw)/len(draw))
    boot.sort()
    return {"metric":metric,"paired_scenarios":len(ids),"mean_difference":observed,
            "ci95":[boot[int(.025*(samples-1))],boot[int(.975*(samples-1))]],
            "method":"paired scenario bootstrap","bootstrap_samples":samples,"seed":seed}
