"""Publication-grade figures for the REPAIR-AGENT benchmark.

matplotlib is an optional dependency: import this module only when figures are
requested (``repair-agent figures``) so the core benchmark stays dependency-free.
Outputs are written as PDF (for LaTeX) and PNG (for quick inspection).
"""
from collections import Counter, defaultdict
from pathlib import Path

from .analysis import bootstrap_samples, mcnemar_paired, template_id_of
from .reporting import (FAULT_LABELS, POLICY_LABELS, STRATEGY_LABELS, load_runs,
                        load_summary)

VERMILION = "#D55E00"
BLUE = "#0072B2"
GREEN = "#009E73"
ORANGE = "#E69F00"
SKY = "#56B4E9"
PURPLE = "#CC79A7"
GREY = "#7F7F7F"

POLICY_COLORS = {
    "fail-fast": GREY,
    "bounded-retry": SKY,
    "reflection": ORANGE,
    "repair-agent": BLUE,
    "compensating-agent": GREEN,
    "local-llm": PURPLE,
}
POLICY_ORDER = ["fail-fast", "bounded-retry", "reflection", "repair-agent",
                "compensating-agent", "local-llm"]


def _pyplot():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "font.family": "serif",
        "font.size": 9,
        "axes.labelsize": 9,
        "axes.titlesize": 9,
        "legend.fontsize": 8,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "mathtext.fontset": "cm",
        "axes.grid": True,
        "grid.alpha": 0.25,
        "grid.linewidth": 0.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "legend.frameon": False,
        "savefig.bbox": "tight",
        "figure.dpi": 120,
        "savefig.dpi": 300,
    })
    return plt


def _save(fig, stem, out_dir, formats=("pdf", "png")):
    paths = []
    for suffix in formats:
        target = Path(out_dir) / f"{stem}.{suffix}"
        fig.savefig(target)
        paths.append(target)
    return paths


def _wilson_bars(summary, ax, policies):
    rates, lows, highs, labels, colors = [], [], [], [], []
    for policy in policies:
        entry = summary["results"].get(policy)
        if not entry:
            continue
        rate = entry["task_success_rate"]
        low, high = entry["task_success_wilson95"]
        rates.append(100 * rate)
        lows.append(100 * (rate - low))
        highs.append(100 * (high - rate))
        labels.append(POLICY_LABELS.get(policy, policy))
        colors.append(POLICY_COLORS.get(policy, GREY))
    positions = range(len(rates))
    ax.bar(positions, rates, color=colors, width=0.68,
           yerr=[lows, highs], capsize=3,
           error_kw={"elinewidth": 0.9, "ecolor": "#333333"})
    ax.set_xticks(list(positions))
    ax.set_xticklabels(labels, rotation=18, ha="right")
    ax.set_ylim(0, 108)
    ax.set_ylabel("Task success (%)")
    for position, rate, high in zip(positions, rates, highs):
        ax.annotate(f"{rate:.0f}", (position, rate + high + 4), ha="center", fontsize=7)
    return ax


def fig_success_bars(panels, out_dir):
    """Grouped task-success bars with Wilson intervals, one panel per suite."""
    plt = _pyplot()
    fig, axes = plt.subplots(1, len(panels), figsize=(4.2 * len(panels), 2.9),
                             squeeze=False)
    for ax, (title, summary) in zip(axes[0], panels):
        policies = [p for p in POLICY_ORDER if p in summary["results"]]
        _wilson_bars(summary, ax, policies)
        ax.set_title(title)
    fig.tight_layout()
    paths = _save(fig, "fig_success_bars", out_dir)
    plt.close(fig)
    return paths


def fig_fault_heatmap(summary, out_dir, candidate="repair-agent"):
    """Policy x fault-type success matrix; exposes where an aggregate win comes from."""
    plt = _pyplot()
    breakdown = summary.get("by_fault") or {}
    if not breakdown:
        return []
    policies = [p for p in POLICY_ORDER if p in breakdown]
    faults = sorted({fault for entry in breakdown.values() for fault in entry})
    matrix = [[100 * breakdown[p][fault]["task_success_rate"] for fault in faults]
              for p in policies]
    counts = [breakdown[policies[0]][fault]["n"] for fault in faults]
    fig, ax = plt.subplots(figsize=(6.4, 2.7))
    image = ax.imshow(matrix, cmap="cividis", vmin=0, vmax=100, aspect="auto")
    ax.set_xticks(range(len(faults)))
    ax.set_xticklabels([f"{FAULT_LABELS.get(f, f)}\n({n})" for f, n in zip(faults, counts)],
                       rotation=32, ha="right", fontsize=7)
    ax.set_yticks(range(len(policies)))
    ax.set_yticklabels([POLICY_LABELS.get(p, p) for p in policies])
    for label, policy in zip(ax.get_yticklabels(), policies):
        if policy == candidate:
            label.set_fontweight("bold")
    ax.grid(False)
    for row, values in enumerate(matrix):
        for column, value in enumerate(values):
            ax.text(column, row, f"{value:.0f}", ha="center", va="center", fontsize=7,
                    color="white" if value < 45 else "black")
    bar = fig.colorbar(image, ax=ax, fraction=0.03, pad=0.02)
    bar.set_label("Task success (%)")
    bar.outline.set_visible(False)
    fig.tight_layout()
    paths = _save(fig, "fig_fault_heatmap", out_dir)
    plt.close(fig)
    return paths


def fig_win_tie_loss(summary, out_dir, candidate="repair-agent", label="research",
                     stem="fig_win_tie_loss"):
    """Divergent win/tie/loss bars per baseline with exact McNemar annotations."""
    plt = _pyplot()
    block = (summary.get("significance") or {}).get(candidate) or {}
    if not block:
        return []
    rows = []
    for key, entry in sorted(block.items()):
        baseline = key.split("_vs_", 1)[1]
        rows.append((baseline, entry["win"], entry["tie"], entry["loss"],
                     entry["p_value"], entry["p_holm"]))
    rows.sort(key=lambda item: item[1] - item[3])
    fig, ax = plt.subplots(figsize=(5.2, 0.62 * len(rows) + 1.5))
    for position, (baseline, win, tie, loss, p_value, p_holm) in enumerate(rows):
        ax.barh(position, loss, left=-loss - tie / 2, color=VERMILION, height=0.66,
                label="loss (left)" if position == 0 else None)
        ax.barh(position, tie / 2, left=-tie / 2, color="#D9D9D9", height=0.66,
                label="tie (centre)" if position == 0 else None)
        ax.barh(position, tie / 2, left=0, color="#D9D9D9", height=0.66)
        ax.barh(position, win, left=tie / 2, color=BLUE, height=0.66,
                label="win (right)" if position == 0 else None)
        right = win + tie / 2
        text = f"p={p_value:.4f}" if p_value >= 0.0001 else "p<0.0001"
        ax.annotate(f"{text}\n({win}/{tie}/{loss})", (right + 4, position),
                    va="center", ha="left", fontsize=7, linespacing=1.1)
    ax.axvline(0, color="#333333", linewidth=0.8)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([POLICY_LABELS.get(item[0], item[0]) for item in rows])
    reach = max(item[1] + item[2] / 2 for item in rows)
    ax.set_xlim(-reach - 4, reach + 46)
    ax.set_ylim(-0.7, len(rows) - 0.3)
    ax.set_xlabel(f"Scenarios ({label} suite)")
    ax.legend(loc="lower left", bbox_to_anchor=(0.0, 1.0), ncols=3,
              handlelength=1.2, columnspacing=1.4)
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    paths = _save(fig, stem, out_dir)
    plt.close(fig)
    return paths



def _cluster_means(rows, cluster):
    grouped = defaultdict(list)
    for row in rows:
        key = row["scenario_id"]
        if cluster == "template":
            key = row.get("template_id") or template_id_of(key)
        grouped[key].append(1.0 if row["success"] else 0.0)
    return {key: sum(values) / len(values) for key, values in grouped.items()}


def _paired_differences(candidate_rows, baseline_rows, cluster, key_filter=None):
    candidate = _cluster_means(candidate_rows, cluster)
    baseline = _cluster_means(baseline_rows, cluster)
    ids = sorted(set(candidate).intersection(baseline))
    if key_filter is not None:
        ids = [i for i in ids if key_filter(i)]
    return [candidate[i] - baseline[i] for i in ids]


def fig_paired_bootstrap(rows, candidate, baseline, out_dir, seed=2026, samples=4000):
    """Sampling distribution of the paired difference, scenario- and template-clustered."""
    plt = _pyplot()
    policy_rows = defaultdict(list)
    for row in rows:
        policy_rows[row["policy"]].append(row)
    if candidate not in policy_rows or baseline not in policy_rows:
        return []
    fig, axes = plt.subplots(1, 2, figsize=(6.4, 2.4))
    for ax, cluster in zip(axes, ("scenario", "template")):
        diffs = _paired_differences(policy_rows[candidate], policy_rows[baseline], cluster)
        draws = bootstrap_samples(diffs, seed=seed, samples=samples)
        observed = sum(diffs) / len(diffs)
        low = draws[int(0.025 * (samples - 1))]
        high = draws[int(0.975 * (samples - 1))]
        ax.hist([100 * value for value in draws], bins=41, color=SKY, edgecolor="none")
        ax.axvline(0, color=VERMILION, linewidth=1.0)
        ax.axvline(100 * observed, color=BLUE, linewidth=1.2)
        ax.axvspan(100 * low, 100 * high, color=BLUE, alpha=0.12, linewidth=0)
        ax.set_title(f"{cluster}-clustered (n={len(diffs)} units)")
        ax.set_xlabel("Success-rate difference (pp)")
        ax.margins(y=0.28)
        ax.annotate(f"observed {100 * observed:+.1f} pp\n95% CI [{100 * low:+.1f}, "
                    f"{100 * high:+.1f}]", (0.03, 0.96), xycoords="axes fraction",
                    va="top", fontsize=7, linespacing=1.15)
    axes[0].set_ylabel("Bootstrap draws")
    fig.suptitle(f"{POLICY_LABELS.get(candidate, candidate)} $-$ "
                 f"{POLICY_LABELS.get(baseline, baseline)}", fontsize=9)
    fig.tight_layout()
    paths = _save(fig, f"fig_bootstrap_{candidate}_vs_{baseline}", out_dir)
    plt.close(fig)
    return paths


def fig_pseudo_replication(rows, out_dir, candidate="repair-agent",
                           baselines=("reflection", "bounded-retry"),
                           steps=(50, 100, 150, 200), samples=600, seed=2026):
    """Confidence width is an artefact of how many variants each template gets."""
    plt = _pyplot()
    policy_rows = defaultdict(list)
    for row in rows:
        policy_rows[row["policy"]].append(row)

    def variant_index(scenario_id):
        parts = scenario_id.split("-")
        return int(parts[1]) if len(parts) > 2 and parts[1].isdigit() else 0

    fig, axes = plt.subplots(1, len(baselines), figsize=(3.3 * len(baselines), 2.6),
                             squeeze=False, sharey=True)
    for ax, baseline in zip(axes[0], baselines):
        scenario_widths, template_widths = [], []
        for step in steps:
            scenario_diffs = _paired_differences(
                policy_rows[candidate], policy_rows[baseline], "scenario",
                key_filter=lambda sid, limit=step: variant_index(sid) <= limit)
            template_diffs = _paired_differences(
                [row for row in policy_rows[candidate]
                 if variant_index(row["scenario_id"]) <= step],
                [row for row in policy_rows[baseline]
                 if variant_index(row["scenario_id"]) <= step],
                "template")
            scenario_widths.append(_ci_half_width(scenario_diffs, samples, seed))
            template_widths.append(_ci_half_width(template_diffs, samples, seed))
        ax.plot(steps, [100 * w for w in scenario_widths], marker="o", color=BLUE,
                label="scenario-clustered")
        ax.plot(steps, [100 * w for w in template_widths], marker="s", color=ORANGE,
                label="template-clustered")
        ax.set_title(f"vs {POLICY_LABELS.get(baseline, baseline)}")
        ax.set_xlabel("Generated scenarios (step of 50)")
        ax.set_xticks(list(steps))
        ax.legend(loc="best")
    axes[0][0].set_ylabel("95% CI half-width (pp)")
    fig.tight_layout()
    paths = _save(fig, "fig_pseudo_replication", out_dir)
    plt.close(fig)
    return paths


def _ci_half_width(diffs, samples, seed):
    if not diffs:
        return 0.0
    draws = bootstrap_samples(diffs, seed=seed, samples=samples)
    low = draws[int(0.025 * (samples - 1))]
    high = draws[int(0.975 * (samples - 1))]
    return (high - low) / 2



def fig_cost_reliability(summary, out_dir, candidate="repair-agent"):
    """Reliability against side-effect cost: what each policy pays for its success."""
    plt = _pyplot()
    results = summary.get("results") or {}
    if not results:
        return []
    policies = [p for p in POLICY_ORDER if p in results]
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.7))
    for ax, metric, label in (
            (axes[0], "mean_tool_calls", "Mean tool calls per scenario"),
            (axes[1], "duplicate_side_effects", "Duplicate side effects per scenario")):
        points = []
        for policy in policies:
            entry = results[policy]
            x = entry[metric]
            if metric != "mean_tool_calls":
                x = x / entry["n"]
            y = 100 * entry["task_success_rate"]
            points.append([x, y, POLICY_LABELS.get(policy, policy),
                           POLICY_COLORS.get(policy, GREY),
                           entry.get("irreversible_effects", 0)])
        # Exact ties would hide one marker behind the other: spread them slightly.
        span = (max(point[0] for point in points) - min(point[0] for point in points)) or 1.0
        groups = defaultdict(list)
        for point in points:
            groups[(round(point[0], 9), round(point[1], 9))].append(point)
        for group in groups.values():
            for rank, point in enumerate(group):
                point[0] += (rank - (len(group) - 1) / 2) * 0.02 * span
        seen = {}
        for x, y, name, color, irreversible in points:
            ax.scatter([x], [y], s=18 + 6 * irreversible / 4, color=color, zorder=3,
                       edgecolor="white", linewidth=0.6)
            key = round(y, 9)
            rank = seen.get(key, 0)
            seen[key] = rank + 1
            ax.annotate(name, (x, y), textcoords="offset points",
                        xytext=(5, 4 - 9 * rank), fontsize=7)
        ax.set_xlabel(label)
        ax.set_ylim(0, 108)
    axes[0].set_ylabel("Task success (%)")
    fig.tight_layout()
    paths = _save(fig, "fig_cost_reliability", out_dir)
    plt.close(fig)
    return paths


def fig_workflow(summary, rows, out_dir):
    """Multi-step workflow strategies: overall success, by failing step, and side effects."""
    plt = _pyplot()
    results = summary.get("results") or {}
    if not results:
        return []
    strategies = [name for name in ("no-compensation", "rollback", "verify-resume",
                                    "repair-agent", "compensating-agent")
                  if name in results]
    strategies += sorted(name for name in results if name not in strategies)
    fig, axes = plt.subplots(1, 3, figsize=(8.8, 2.9))
    colors = {"no-compensation": GREY, "rollback": SKY, "verify-resume": ORANGE,
              "repair-agent": BLUE, "compensating-agent": GREEN}

    ax = axes[0]
    rates = [100 * results[name]["success_rate"] for name in strategies]
    ax.bar(range(len(strategies)), rates, width=0.66,
           color=[colors.get(name, GREY) for name in strategies])
    for position, rate in enumerate(rates):
        ax.annotate(f"{rate:.0f}", (position, rate + 2), ha="center", fontsize=7)
    ax.set_xticks(range(len(strategies)))
    ax.set_xticklabels([STRATEGY_LABELS.get(name, name) for name in strategies],
                       rotation=20, ha="right")
    ax.set_ylabel("Task success (%)")
    ax.set_title("(a) Overall")
    ax.set_ylim(0, 112)

    ax = axes[1]
    if rows:
        steps = sorted({row["failed_step"] for row in rows
                        if row.get("failed_step") not in (None, "")})
        width = 0.8 / max(1, len(strategies))
        for offset, strategy in enumerate(strategies):
            heights, positions = [], []
            for position, step in enumerate(steps):
                subset = [row for row in rows
                          if row["strategy"] == strategy and row["failed_step"] == step]
                if not subset:
                    continue
                positions.append(position - 0.4 + width * (offset + 0.5))
                heights.append(100 * sum(bool(row["success"]) for row in subset) / len(subset))
            ax.bar(positions, heights, width=width, color=colors.get(strategy, GREY),
                   label=STRATEGY_LABELS.get(strategy, strategy))
        ax.set_xticks(range(len(steps)))
        ax.set_xticklabels([f"step {step}" for step in steps])
        ax.set_title("(b) By failing step (colours as in (a))")
        ax.set_ylim(0, 112)

    ax = axes[2]
    duplicates = [results[name]["duplicate_effects"] for name in strategies]
    overhead = [results[name]["compensation_overhead"] for name in strategies]
    width = 0.36
    positions = range(len(strategies))
    ax.bar([p - width / 2 for p in positions], duplicates, width=width, color=VERMILION,
           label="duplicate effects")
    ax.bar([p + width / 2 for p in positions], overhead, width=width, color=BLUE,
           label="compensation overhead")
    ax.set_xticks(list(positions))
    ax.set_xticklabels([STRATEGY_LABELS.get(name, name) for name in strategies],
                       rotation=20, ha="right")
    ax.set_ylabel(f"Side-effect events (of {results[strategies[0]]['n']} runs)")
    ax.set_title("(c) Cost of recovery")
    ax.set_ylim(0, max(duplicates + overhead + [1]) * 1.35)
    ax.legend(fontsize=6, loc="upper right", ncols=1,
              handlelength=1.0, borderpad=0.2)
    fig.tight_layout()
    paths = _save(fig, "fig_workflow", out_dir)
    plt.close(fig)
    return paths


def fig_decision_sources(summary, out_dir, policy="local-llm", model="local model"):
    """Who made the call: accepted LLM proposals against safety-gate overrides."""
    plt = _pyplot()
    entry = (summary.get("results") or {}).get(policy)
    if not entry:
        return []
    counts = {k: v for k, v in (entry.get("decision_sources") or {}).items()
              if k not in ("none", "baseline")}
    if not counts:
        return []
    labels = {"llm": "LLM proposal\naccepted", "safety-gate": "proposal overruled\nby safety gate",
              "llm-fallback": "unusable reply,\nrule fallback",
              "deterministic": "decided by\nrules"}
    order = [key for key in ("llm", "safety-gate", "llm-fallback", "deterministic") if key in counts]
    fig, ax = plt.subplots(figsize=(3.4, 2.5))
    ax.bar(range(len(order)), [counts[key] for key in order],
           color=[BLUE if key == "llm" else (VERMILION if key == "safety-gate" else GREY)
                  for key in order], width=0.62)
    ax.set_xticks(range(len(order)))
    ax.set_xticklabels([labels.get(key, key) for key in order])
    ax.set_ylabel("Scenarios")
    ax.set_title(f"Decision provenance ({model})")
    for position, key in enumerate(order):
        ax.annotate(str(counts[key]), (position, counts[key] + 1), ha="center", fontsize=7)
    fig.tight_layout()
    paths = _save(fig, "fig_decision_sources", out_dir)
    plt.close(fig)
    return paths



def make_all(results_root, out_dir, candidate="repair-agent"):
    """Regenerate every figure supported by the artifacts under ``results_root``."""
    root, out = Path(results_root), Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written = []

    research_dir = root / "research"
    research_summary = research_rows = None
    if (research_dir / "summary.json").exists():
        research_summary = load_summary(research_dir / "summary.json")
        if (research_dir / "runs.csv").exists():
            research_rows = load_runs(research_dir / "runs.csv")

    local_dir = root / "llm-research"
    local_summary = local_rows = None
    if (local_dir / "summary.json").exists():
        local_summary = load_summary(local_dir / "summary.json")
        if (local_dir / "runs.csv").exists():
            local_rows = load_runs(local_dir / "runs.csv")

    panels = []
    if research_summary:
        panels.append((f"Deterministic policies (n={research_summary['metadata']['scenario_count']})",
                       research_summary))
    if local_summary:
        panels.append((f"With local model arm (n={local_summary['metadata']['scenario_count']})",
                       local_summary))
    if panels:
        written += fig_success_bars(panels, out)

    if research_summary:
        written += fig_fault_heatmap(research_summary, out, candidate=candidate)
        written += fig_win_tie_loss(research_summary, out, candidate=candidate)
        written += fig_cost_reliability(research_summary, out)
    if research_rows:
        written += fig_paired_bootstrap(research_rows, candidate, "reflection", out)
        written += fig_paired_bootstrap(research_rows, candidate, "bounded-retry", out)
        written += fig_pseudo_replication(research_rows, out, candidate=candidate)

    if local_summary:
        model = local_summary.get("metadata", {}).get("local_model") or "local model"
        written += fig_win_tie_loss(local_summary, out, candidate="local-llm",
                                    label="local LLM arm",
                                    stem="fig_win_tie_loss_local_llm")
        written += fig_decision_sources(local_summary, out, policy="local-llm", model=model)
    if local_rows:
        written += fig_paired_bootstrap(local_rows, "local-llm", "reflection", out)

    workflows_dir = root / "workflows"
    if (workflows_dir / "workflow-summary.json").exists():
        workflow_summary = load_summary(workflows_dir / "workflow-summary.json")
        workflow_rows = (load_runs(workflows_dir / "workflow-runs.csv")
                         if (workflows_dir / "workflow-runs.csv").exists() else [])
        written += fig_workflow(workflow_summary, workflow_rows, out)

    return written

