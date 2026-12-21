# REPAIR-AGENT

**Reliable Execution, Planning, and Adaptive Instruction Recovery for Agentic Systems**

A software-only research framework for evaluating whether tool-using agents can recover from execution failures while preserving user constraints, controlling side effects, and verifying final state. All model inference is local: Ollama or a loopback OpenAI-compatible runtime. The simulator never contacts real CRM, email, or ticket services.

## Research status

This repository contains:
- A deterministic pilot suite (14 scenarios) for smoke testing.
- A reproducible research-suite generator (200+ uniquely identified scenario variants).
- Four baselines plus an optional local-LLM proposal policy guarded by deterministic safety rules.
- Raw CSV logs, JSON summaries, paired scenario-level bootstrap confidence intervals, and unit tests.

**Important:** The pilot is engineering validation, not evidence of general reliability or novelty. Generated variants increase controlled coverage but do not substitute for held-out real-world workflows. No local-model result should be claimed until the exact model/runtime has been executed and recorded.

## Quick start (Windows PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
pytest -q
```

## Run the pilot suite

```powershell
repair-agent benchmark --suite pilot --runs 5 --out results-pilot
```

## Run the expanded research suite

```powershell
repair-agent benchmark --suite research --templates 200 --runs 1 --seed 2026 --out results-research
```

The expanded suite creates stable scenario IDs and compares each policy on the same scenarios. It now covers rate limits, partial-success responses, schema drift, stale-version conflicts, and ambiguous requests. See [the failure model](docs/FAILURE_MODEL.md). The summary includes scenario-paired bootstrap intervals for REPAIR-AGENT versus each baseline. Repeated deterministic runs are averaged within scenario and are not treated as independent samples.

## Multi-step workflow recovery benchmark

Run the offline three-step workflow experiment (ticket creation → CRM update → notification):

```powershell
repair-agent workflow-benchmark --count 30 --seed 2026 --out results-workflows
```

The benchmark injects response-loss-after-commit and transient-before-commit faults at each step. It compares no compensation, rollback, verify-and-resume, REPAIR-AGENT diagnosis, and transaction-aware compensation. It writes `workflow-runs.csv` and `workflow-summary.json`. The simulator is deterministic and shares one workflow template; its variants are controlled coverage, not independent real-world workflows.

## Run a local model

Install Ollama, then pull a model suitable for your hardware:

```powershell
ollama pull qwen2.5:3b-instruct
repair-agent local-check --provider ollama --model qwen2.5:3b-instruct
repair-agent benchmark --suite research --templates 200 --policy local-llm --provider ollama --model qwen2.5:3b-instruct --runs 1 --out results-local
```

The local-LLM policy runs alongside the baselines. Endpoints are restricted to loopback addresses by default. The model proposes an action; deterministic gates still reject unsafe retries and invalid recovery actions. On CPU-only systems, begin with a small quantized model and record actual latency.

## Policies

- `fail-fast`: abort after the first tool failure.
- `bounded-retry`: retry only retryable, idempotent operations within budget.
- `reflection`: reflection-style retry/repair baseline.
- `repair-agent`: typed-fault recovery with idempotency-aware safety gate.
- `local-llm`: local model proposes an action; deterministic gate retains final authority.\n\nWorkflow recovery strategies additionally include `no-compensation`, `rollback`, and `verify-resume` in the dedicated workflow benchmark.

## Outputs

Each run writes:
- `runs.csv`: one row per scenario, run, and policy.
- `summary.json`: aggregate metrics, suite metadata, and paired bootstrap comparisons.

Metrics include task success, constraint preservation, verified postconditions, fault detection, tool calls, recovery attempts, duplicate/unintended side effects, and latency.

## Research protocol

See [docs/RESEARCH_PROTOCOL.md](docs/RESEARCH_PROTOCOL.md) for hypotheses, metrics, statistical plan, threats to validity, and confirmatory-study requirements. See [docs/LOCAL_MODEL_SETUP.md](docs/LOCAL_MODEL_SETUP.md) for local inference setup.

## License

MIT. Model licenses remain separate.
