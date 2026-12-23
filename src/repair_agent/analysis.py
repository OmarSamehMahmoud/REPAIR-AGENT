import math
import random
from collections import defaultdict


def _scenario_means(rows, group_key="scenario_id"):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row[group_key] if row.get(group_key) else row["scenario_id"]].append(
            1.0 if row["success"] else 0.0)
    return {key: sum(values) / len(values) for key, values in grouped.items()}


def wilson_interval(successes, total, z=1.959963984540054):
    """Wilson score interval for a binomial proportion; returns (low, high)."""
    if total <= 0:
        return 0.0, 0.0
    if successes <= 0:
        return 0.0, (z * z) / (total + z * z)
    if successes >= total:
        return total / (total + z * z), 1.0
    phat = successes / total
    denom = 1 + z * z / total
    centre = (phat + z * z / (2 * total)) / denom
    margin = (z * math.sqrt(phat * (1 - phat) / total + z * z / (4 * total * total))) / denom
    return max(0.0, centre - margin), min(1.0, centre + margin)


def bootstrap_samples(differences, seed=2026, samples=4000):
    """Paired bootstrap draws of the mean of pre-computed cluster differences."""
    if not differences:
        return []
    rng = random.Random(seed)
    n = len(differences)
    draws = []
    for _ in range(samples):
        total = 0.0
        for _ in range(n):
            total += differences[rng.randrange(n)]
        draws.append(total / n)
    draws.sort()
    return draws


def _bootstrap_ci(boot, samples=4000):
    return boot[int(0.025 * (samples - 1))], boot[int(0.975 * (samples - 1))]


def paired_bootstrap(candidate_rows, baseline_rows, seed=2026, samples=2000):
    """Scenario-level paired bootstrap for binary task success.

    Repeated runs are averaged within scenario before resampling, so deterministic
    replay rows are not incorrectly treated as independent scenarios.
    """
    candidate = _scenario_means(candidate_rows)
    baseline = _scenario_means(baseline_rows)
    ids = sorted(set(candidate).intersection(baseline))
    if not ids:
        return {"paired_scenarios": 0, "success_rate_difference": None, "ci95": [None, None],
                "win_tie_loss": {"win": 0, "tie": 0, "loss": 0}}
    diffs = [candidate[i] - baseline[i] for i in ids]
    observed = sum(diffs) / len(diffs)
    boot = bootstrap_samples(diffs, seed=seed, samples=samples)
    low, high = _bootstrap_ci(boot, samples)
    return {"paired_scenarios": len(ids), "success_rate_difference": observed,
            "ci95": [low, high],
            "win_tie_loss": {"win": sum(d > 0 for d in diffs),
                             "tie": sum(d == 0 for d in diffs),
                             "loss": sum(d < 0 for d in diffs)},
            "method": "paired scenario bootstrap; binary success averaged across repeats",
            "bootstrap_samples": samples, "seed": seed}


def exact_mcnemar(win, loss):
    """Two-sided exact McNemar p-value from discordant counts.

    Uses the binomial(win+loss, 0.5) null; no normal approximation, so it stays
    exact for the very small discordant counts produced by 14 templates.
    """
    discordant = win + loss
    if discordant == 0:
        return 1.0
    tail = sum(math.comb(discordant, k) for k in range(0, min(win, loss) + 1))
    return min(1.0, 2.0 * tail / (2 ** discordant))


def template_id_of(scenario_id):
    """Map a generated scenario ID back to the template it was derived from."""
    prefix, separator, remainder = scenario_id.partition("-")
    if prefix == "research" and separator:
        parts = remainder.split("-")
        if len(parts) > 1 and parts[0].isdigit():
            return "-".join(parts[1:])
    return scenario_id


def _group_means(rows, cluster):
    grouped = defaultdict(list)
    for row in rows:
        if cluster == "template":
            key = row.get("template_id") or template_id_of(row["scenario_id"])
        else:
            key = row["scenario_id"]
        grouped[key].append(1.0 if row["success"] else 0.0)
    return {key: sum(values) / len(values) for key, values in grouped.items()}


def mcnemar_paired(candidate_rows, baseline_rows, cluster="scenario"):
    """Exact McNemar comparison of paired binary task success.

    ``cluster='scenario'`` treats every distinct scenario ID as one paired unit.
    ``cluster='template'`` collapses generated variants back onto the template they
    were derived from, removing the pseudo-replication created by re-running one
    template with different parameter values.
    """
    candidate = _group_means(candidate_rows, cluster)
    baseline = _group_means(baseline_rows, cluster)
    ids = sorted(set(candidate).intersection(baseline))
    if not ids:
        return {"cluster": cluster, "paired_units": 0, "win": 0, "tie": 0, "loss": 0,
                "success_rate_difference": 0.0, "p_value": 1.0,
                "method": f"exact two-sided McNemar ({cluster}-clustered)"}
    diffs = [candidate[i] - baseline[i] for i in ids]
    win = sum(d > 0 for d in diffs)
    loss = sum(d < 0 for d in diffs)
    return {"cluster": cluster, "paired_units": len(ids), "win": win,
            "tie": sum(d == 0 for d in diffs), "loss": loss,
            "success_rate_difference": sum(diffs) / len(diffs),
            "p_value": exact_mcnemar(win, loss),
            "method": f"exact two-sided McNemar ({cluster}-clustered)"}


def holm_adjust(p_values):
    """Holm-Bonferroni step-down adjustment for a mapping of name -> raw p-value."""
    items = sorted(p_values.items(), key=lambda kv: (kv[1], kv[0]))
    total = len(items)
    adjusted = {}
    running = 0.0
    for index, (name, p_value) in enumerate(items):
        running = max(running, min(1.0, (total - index) * p_value))
        adjusted[name] = running
    return adjusted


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
