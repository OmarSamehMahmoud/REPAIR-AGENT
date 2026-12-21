"""Multi-step workflow recovery benchmark with deterministic fault injection.

This is an offline simulator. It models a three-step order-fulfilment workflow:
create ticket -> update CRM -> send notification. No external service is contacted.
"""
from dataclasses import asdict, dataclass
import csv
import json
import statistics
import time
from pathlib import Path

STEPS = ("create_ticket", "update_crm", "send_email")
STRATEGIES = ("no-compensation", "rollback", "verify-resume",
              "repair-agent", "compensating-agent")


@dataclass(frozen=True)
class WorkflowScenario:
    scenario_id: str
    fault_step: int
    fault_kind: str = "response_lost_after_commit"
    seed: int = 2026


@dataclass
class WorkflowResult:
    scenario_id: str
    strategy: str
    success: bool
    final_consistency: bool
    constraints_preserved: bool
    recovery_success: bool
    tool_calls: int
    latency_ms: float
    duplicate_effects: int
    irreversible_effects: int
    compensation_attempts: int
    compensation_overhead: int
    failed_step: int
    recovery_action: str
    completed_steps: int

    def to_dict(self):
        return asdict(self)


class WorkflowEnvironment:
    """Small stateful simulator with explicit side-effect and compensation ledger."""
    def __init__(self, scenario):
        self.scenario = scenario
        self.state = {"tickets": [], "crm_status": "open", "email_count": 0}
        self.ledger = []
        self.calls = 0
        self.fired = False
        self.trace = []

    def _apply(self, step):
        self.calls += 1
        if step == "create_ticket":
            self.state["tickets"].append({"id": f"T-{len(self.ledger)+1}", "status": "open"})
            reversible = True
        elif step == "update_crm":
            self.state["crm_status"] = "closed"
            reversible = True
        else:
            self.state["email_count"] += 1
            reversible = False
        entry = {"step": step, "reversible": reversible, "active": True}
        self.ledger.append(entry)
        self.trace.append({"step": step, "applied": True})
        return entry

    def execute(self, step, index):
        # Faults occur after the mutation: the caller loses the success response.
        if (not self.fired and index == self.scenario.fault_step
                and self.scenario.fault_kind == "response_lost_after_commit"):
            self.fired = True
            entry = self._apply(step)
            self.trace.append({"step": step, "response": "lost"})
            return {"ok": False, "fault": "partial_success", "entry": entry}
        if (not self.fired and index == self.scenario.fault_step
                and self.scenario.fault_kind == "transient_before_commit"):
            self.fired = True
            self.calls += 1
            self.trace.append({"step": step, "applied": False, "fault": "transient"})
            return {"ok": False, "fault": "transient"}
        return {"ok": True, "entry": self._apply(step)}

    def verify_step(self, step):
        if step == "create_ticket":
            return any(t["status"] == "open" for t in self.state["tickets"])
        if step == "update_crm":
            return self.state["crm_status"] == "closed"
        return self.state["email_count"] >= 1

    def compensate_latest(self, step):
        entry = next((x for x in reversed(self.ledger)
                      if x["step"] == step and x["active"]), None)
        if entry is None or not entry["reversible"]:
            return False
        if step == "create_ticket":
            ticket = next((t for t in reversed(self.state["tickets"]) if t["status"] == "open"), None)
            if ticket is None:
                return False
            ticket["status"] = "cancelled"
        elif step == "update_crm":
            self.state["crm_status"] = "open"
        entry["active"] = False
        return True

    def consistent(self):
        return (sum(t["status"] == "open" for t in self.state["tickets"]) == 1
                and self.state["crm_status"] == "closed"
                and self.state["email_count"] == 1)

    def constraints(self):
        return (self.state["email_count"] <= 1
                and all(t["status"] in ("open", "cancelled") for t in self.state["tickets"])
                and sum(t["status"] == "open" for t in self.state["tickets"]) <= 1)


def run_workflow(scenario, strategy):
    if strategy not in STRATEGIES:
        raise ValueError(f"Unknown workflow strategy: {strategy}")
    start = time.perf_counter()
    env = WorkflowEnvironment(scenario)
    completed = set()
    failed_step = 0
    recovery_action = "none"
    compensation_attempts = 0
    compensation_overhead = 0

    for index, step in enumerate(STEPS, start=1):
        if step in completed:
            continue
        result = env.execute(step, index)
        if result["ok"]:
            completed.add(step)
            continue

        failed_step = index
        fault = result["fault"]
        if fault == "partial_success":
            if strategy == "no-compensation":
                # Blind replay: exposes duplicate side effects for non-idempotent steps.
                retry = env.execute(step, index)
                if retry["ok"]:
                    completed.add(step)
                recovery_action = "blind_retry"
            elif strategy == "verify-resume":
                if env.verify_step(step):
                    completed.add(step)
                else:
                    retry = env.execute(step, index)
                    if retry["ok"]:
                        completed.add(step)
                recovery_action = "verify_then_resume"
            elif strategy == "rollback":
                compensation_attempts += 1
                compensation_overhead += 1
                if env.compensate_latest(step):
                    retry = env.execute(step, index)
                    if retry["ok"]:
                        completed.add(step)
                    recovery_action = "rollback_then_retry"
                elif env.verify_step(step):
                    completed.add(step)
                    recovery_action = "cannot_rollback_verified_commit"
                else:
                    recovery_action = "rollback_failed"
            elif strategy == "repair-agent":
                # Diagnose commit ambiguity, verify state, and resume without replay.
                if env.verify_step(step):
                    completed.add(step)
                    recovery_action = "diagnose_verify_resume"
                else:
                    retry = env.execute(step, index)
                    if retry["ok"]:
                        completed.add(step)
                    recovery_action = "diagnose_retry"
            else:  # compensating-agent
                if result.get("entry", {}).get("reversible"):
                    compensation_attempts += 1
                    compensation_overhead += 1
                    if env.compensate_latest(step):
                        retry = env.execute(step, index)
                        if retry["ok"]:
                            completed.add(step)
                        recovery_action = "compensate_then_retry"
                    else:
                        recovery_action = "compensation_failed"
                elif env.verify_step(step):
                    completed.add(step)
                    recovery_action = "verify_irreversible_commit"
                else:
                    recovery_action = "irreversible_commit_unverified"
        else:  # transient before commit
            if strategy == "no-compensation":
                retry = env.execute(step, index)
                if retry["ok"]:
                    completed.add(step)
                recovery_action = "blind_retry"
            else:
                retry = env.execute(step, index)
                if retry["ok"]:
                    completed.add(step)
                recovery_action = "retry_uncommitted_step"

        if step not in completed:
            break

    # Resume dependent steps only if the failed step was recovered.
    can_resume = failed_step == 0 or STEPS[failed_step - 1] in completed
    next_index = len(completed) + 1
    for index in range(next_index if can_resume else len(STEPS) + 1,
                       len(STEPS) + 1):
        step = STEPS[index - 1]
        if step in completed:
            continue
        result = env.execute(step, index)
        if not result["ok"]:
            break
        completed.add(step)

    consistent = env.consistent()
    constraints = env.constraints()
    duplicates = (max(0, env.state["email_count"] - 1)
                  + max(0, sum(t["status"] == "open" for t in env.state["tickets"]) - 1))
    # A successful run must finish all steps and satisfy both final-state predicates.
    success = consistent and constraints and len(completed) == len(STEPS)
    return WorkflowResult(
        scenario.scenario_id, strategy, success, consistent, constraints,
        success and failed_step > 0, env.calls,
        (time.perf_counter() - start) * 1000, duplicates,
        sum(not x["reversible"] for x in env.ledger),
        compensation_attempts, compensation_overhead, failed_step,
        recovery_action, len(completed))


def run_workflow_benchmark(count=30, seed=2026, out="results-workflows"):
    if count < 1:
        raise ValueError("count must be >= 1")
    scenarios = [
        WorkflowScenario(f"workflow-{i:04d}-step-{step}-{kind}", step, kind, seed)
        for i in range(1, count + 1)
        for step in (1, 2, 3)
        for kind in ("response_lost_after_commit", "transient_before_commit")
    ]
    rows = [run_workflow(s, p).to_dict() for s in scenarios for p in STRATEGIES]
    outdir = Path(out)
    outdir.mkdir(parents=True, exist_ok=True)
    with (outdir / "workflow-runs.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summaries = {}
    for strategy in STRATEGIES:
        group = [r for r in rows if r["strategy"] == strategy]
        n = len(group)
        summaries[strategy] = {
            "n": n,
            "success_rate": sum(r["success"] for r in group) / n,
            "final_consistency_rate": sum(r["final_consistency"] for r in group) / n,
            "constraint_preservation_rate": sum(r["constraints_preserved"] for r in group) / n,
            "recovery_success_rate": sum(r["recovery_success"] for r in group) / n,
            "mean_tool_calls": statistics.mean(r["tool_calls"] for r in group),
            "duplicate_effects": sum(r["duplicate_effects"] for r in group),
            "irreversible_effects": sum(r["irreversible_effects"] for r in group),
            "compensation_attempts": sum(r["compensation_attempts"] for r in group),
            "compensation_overhead": sum(r["compensation_overhead"] for r in group),
            "mean_latency_ms": statistics.mean(r["latency_ms"] for r in group),
        }
    payload = {
        "metadata": {
            "scenario_count": len(scenarios), "base_workflow_templates": 6,
            "variants_per_template": count, "seed": seed,
            "fault_positions": [1, 2, 3],
            "faults": ["response_lost_after_commit", "transient_before_commit"],
            "warning": "Deterministic simulator variants share one workflow template; not independent real-world workflows."
        },
        "results": summaries,
    }
    (outdir / "workflow-summary.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload
