"""Turn benchmark artifacts into publication-ready LaTeX fragments.

The functions in this module only read the files the CLI writes
(``runs.csv``/``summary.json``) so the report can be rebuilt from committed
artifacts without re-running the simulator.
"""
import csv
import json
from pathlib import Path

POLICY_LABELS = {
    "fail-fast": "Fail-fast",
    "bounded-retry": "Bounded retry",
    "reflection": "Reflection",
    "repair-agent": "REPAIR-AGENT",
    "compensating-agent": "Compensating agent",
    "local-llm": "Local LLM",
}

STRATEGY_LABELS = {
    "no-compensation": "No compensation",
    "rollback": "Rollback",
    "verify-resume": "Verify-resume",
    "repair-agent": "REPAIR-AGENT",
    "compensating-agent": "Compensating agent",
}

FAULT_LABELS = {
    "none": "none",
    "transient": "transient",
    "timeout": "timeout",
    "unavailable": "unavailable",
    "rate_limit": "rate limit",
    "invalid_arguments": "invalid args",
    "permission_denied": "permission denied",
    "schema_drift": "schema drift",
    "ambiguous_request": "ambiguous",
    "stale_read": "stale read",
    "partial_success": "partial success",
    "response_lost_after_commit": "response lost",
    "transient_before_commit": "transient (pre-commit)",
}

def _coerce(value):
    if value in ("True", "true"):
        return True
    if value in ("False", "false"):
        return False
    if value in ("", None):
        return ""
    try:
        return int(value)
    except ValueError:
        pass
    try:
        return float(value)
    except ValueError:
        return value

def load_runs(path):
    """Read a runs CSV and restore Python types (CSV stores every value as text)."""
    with Path(path).open(encoding="utf-8", newline="") as handle:
        return [{key: _coerce(value) for key, value in row.items()}
                for row in csv.DictReader(handle)]

def load_summary(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def latex_escape(text):
    replacements = {"&": r"\&", "%": r"\%", "_": r"\_", "#": r"\#",
                    "$": r"\$", "{": r"\{", "}": r"\}", "~": r"\~{}"}
    return "".join(replacements.get(char, char) for char in str(text))

def pct(value, digits=1):
    return f"{100 * value:.{digits}f}"

def _p_value(value):
    if value < 0.001:
        return r"$<$0.001"
    return f"{value:.3f}"

def _wilson(cell):
    low, high = cell
    return f"[{pct(low, 1)}, {pct(high, 1)}]"

def main_results_table(summary, caption, label, policies=None):
    """Per-policy aggregate metrics with Wilson intervals on task success."""
    rows = summary["results"]
    selected = [name for name in (policies or rows) if name in rows]
    lines = [
        r"\begin{table}[t]",
        r"\centering",
        r"\small",
        rf"\caption{{{caption}}}",
        rf"\label{{{label}}}",
        r"\begin{tabular}{lcccccc}",
        r"\toprule",
        r"Policy & Task success (\%) & 95\% CI & Constraint viol. (\%) & "
        r"Postcond.\ verified (\%) & Tool calls & Dup.\ effects \\",
        r"\midrule",
    ]
    for name in selected:
        entry = rows[name]
        lines.append(" & ".join([
            latex_escape(POLICY_LABELS.get(name, name)),
            pct(entry["task_success_rate"]),
            _wilson(entry["task_success_wilson95"]),
            pct(entry["constraint_violation_rate"]),
            pct(entry["postcondition_verification_rate"]),
            f"{entry['mean_tool_calls']:.2f}",
            f"{entry['duplicate_side_effects']:d}",
        ]) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return "\n".join(lines) + "\n"

def _template_units(summary):
    """Number of independent units left after clustering variants onto templates."""
    units = [entry.get("mcnemar_template", {}).get("paired_units")
             for entry in (summary.get("paired_comparisons") or {}).values()]
    units = [value for value in units if isinstance(value, int)]
    return max(units) if units else None

def significance_table(summary, candidate="repair-agent", caption=None,
                       label="tab:significance"):
    """Pairwise exact McNemar tests against every baseline of the suite."""
    block = summary.get("significance", {}).get(candidate, {})
    comparisons = summary.get("paired_comparisons", {})
    if not block:
        return ""
    units = _template_units(summary)
    unit_text = f"{units} source templates" if units else "their source templates"
    caption = caption or (
        r"Paired comparisons of " + latex_escape(POLICY_LABELS.get(candidate, candidate))
        + r" against each baseline. $p$ is an exact two-sided McNemar (binomial) test on "
          r"discordant scenarios; $p_{\mathrm{Holm}}$ controls the family-wise error over "
          r"the baselines. $p_{\mathrm{template}}$ re-runs the test after collapsing "
          r"variants onto " + unit_text + r", and the bracketed counts are the "
          r"template-level win/tie/loss; it is the only column free of pseudo-replication.")
    lines = [
        r"\begin{table}[t]",
        r"\centering",
        r"\small",
        rf"\caption{{{caption}}}",
        rf"\label{{{label}}}",
        r"\begin{tabular}{lcccccc}",
        r"\toprule",
        r"Baseline & W/T/L & $\Delta$ success & 95\% CI & $p$ & $p_{\mathrm{Holm}}$ & "
        r"$p_{\mathrm{template}}$ \\",
        r"\midrule",
    ]
    for key in sorted(block):
        baseline = key.split("_vs_", 1)[1]
        entry = block[key]
        paired = comparisons.get(key, {}).get("task_success", {})
        low, high = paired.get("ci95", [0.0, 0.0])
        template = comparisons.get(key, {}).get("mcnemar_template", {})
        template_cell = "--"
        if template.get("p_value") is not None:
            template_cell = _p_value(template["p_value"]) + f" ({template.get('win', 0)}/" \
                f"{template.get('tie', 0)}/{template.get('loss', 0)})"
        lines.append(" & ".join([
            latex_escape(POLICY_LABELS.get(baseline, baseline)),
            f"{entry['win']}/{entry['tie']}/{entry['loss']}",
            f"{100 * (paired.get('success_rate_difference') or 0.0):+.1f}",
            f"[{100 * low:+.1f}, {100 * high:+.1f}]",
            _p_value(entry["p_value"]),
            _p_value(entry["p_holm"]),
            template_cell,
        ]) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return "\n".join(lines) + "\n"
def fault_table(summary, caption=None, label="tab:faults"):
    """Policy x fault-type success matrix on the research suite."""
    breakdown = summary.get("by_fault", {})
    if not breakdown:
        return ""
    faults = sorted({fault for entry in breakdown.values() for fault in entry})
    policies = [name for name in POLICY_LABELS if name in breakdown]
    counts = {fault: breakdown[policies[0]][fault]["n"] for fault in faults}
    caption = caption or (
        r"Task success rate (\%) by injected fault type. Column headers show the number "
        r"of scenario variants per fault type. Every cell is deterministic, so the "
        r"variation inside a column comes from the generated field values only.")
    lines = [
        r"\begin{table}[t]",
        r"\centering",
        r"\scriptsize",
        r"\setlength{\tabcolsep}{3pt}",
        rf"\caption{{{caption}}}",
        rf"\label{{{label}}}",
        r"\begin{tabular}{l" + "c" * len(faults) + "}",
        r"\toprule",
        r"Policy & " + " & ".join(
            r"\rotatebox{90}{" + latex_escape(FAULT_LABELS.get(fault, fault))
            + f" ({counts[fault]})" + "}" for fault in faults) + r" \\",
        r"\midrule",
    ]
    for policy in policies:
        cells = [latex_escape(POLICY_LABELS.get(policy, policy))]
        for fault in faults:
            cells.append(pct(breakdown[policy][fault]["task_success_rate"], 0))
        lines.append(" & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return "\n".join(lines) + "\n"


def workflow_table(summary, caption=None, label="tab:workflow"):
    """Multi-step workflow strategies: reliability against side-effect cost."""
    results = summary.get("results", {})
    if not results:
        return ""
    caption = caption or (
        r"Multi-step workflow recovery: task success against side-effect cost. "
        r"``Duplicate'' counts repeated writes caused by blind replay and "
        r"``overhead'' counts compensation actions issued by the strategy.")
    lines = [
        r"\begin{table}[t]",
        r"\centering",
        r"\small",
        rf"\caption{{{caption}}}",
        rf"\label{{{label}}}",
        r"\begin{tabular}{lccccc}",
        r"\toprule",
        r"Strategy & Success (\%) & Consistency (\%) & Tool calls & Dup.\ effects & "
        r"Comp.\ overhead \\",
        r"\midrule",
    ]
    for strategy, entry in results.items():
        lines.append(" & ".join([
            latex_escape(STRATEGY_LABELS.get(strategy, strategy)),
            pct(entry["success_rate"]),
            pct(entry["final_consistency_rate"]),
            f"{entry['mean_tool_calls']:.2f}",
            f"{entry['duplicate_effects']:d}",
            f"{entry['compensation_overhead']:d}",
        ]) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return "\n".join(lines) + "\n"



def write_tables(results_root, out_dir):
    """Emit every LaTeX table fragment that the artifacts in ``results_root`` support."""
    root, out = Path(results_root), Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written = []

    pilot = root / "pilot" / "summary.json"
    if pilot.exists():
        (out / "main_pilot.tex").write_text(main_results_table(
            load_summary(pilot),
            caption=r"Pilot suite: 14 fixed scenarios replayed five times per policy. "
                    r"Replays are identical, so the interval is a scenario-level "
                    r"Wilson interval, not a run-to-run variance estimate.",
            label="tab:main-pilot"), encoding="utf-8")
        written.append(out / "main_pilot.tex")

    research = root / "research" / "summary.json"
    if research.exists():
        summary = load_summary(research)
        scenarios = summary["metadata"]["scenario_count"]
        units = _template_units(summary)
        design = (f"{scenarios} generated variants of {units} simulator templates"
                  if units else f"{scenarios} generated scenarios")
        (out / "main_research.tex").write_text(main_results_table(
            summary,
            caption=r"Research suite: " + design + r" (seed "
                    + f"{summary['metadata'].get('seed', '')}"
                    + r"). Reported success is the fraction of scenarios that "
                      r"end verified and constraint-preserving.",
            label="tab:main-research"), encoding="utf-8")
        written.append(out / "main_research.tex")
        table = significance_table(summary)
        if table:
            (out / "significance_research.tex").write_text(table, encoding="utf-8")
            written.append(out / "significance_research.tex")
        table = fault_table(summary)
        if table:
            (out / "faults_research.tex").write_text(table, encoding="utf-8")
            written.append(out / "faults_research.tex")

    local = root / "llm-research" / "summary.json"
    if local.exists():
        summary = load_summary(local)
        model = summary.get("metadata", {}).get("local_model") or "local model"
        (out / "main_local_llm.tex").write_text(main_results_table(
            summary,
            caption=r"Local-model arm on the research suite. The local policy is "
                    r"\texttt{" + latex_escape(model) + r"} answering the controller "
                    r"prompt under the same deterministic safety gate as REPAIR-AGENT.",
            label="tab:main-local-llm"), encoding="utf-8")
        written.append(out / "main_local_llm.tex")
        table = significance_table(summary, candidate="local-llm",
                                   label="tab:significance-local-llm")
        if table:
            (out / "significance_local_llm.tex").write_text(table, encoding="utf-8")
            written.append(out / "significance_local_llm.tex")

    workflows = root / "workflows" / "workflow-summary.json"
    if workflows.exists():
        (out / "workflow.tex").write_text(workflow_table(load_summary(workflows)),
                                          encoding="utf-8")
        written.append(out / "workflow.tex")

    return written

