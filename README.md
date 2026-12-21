# REPAIR-AGENT

**Reliable Execution, Planning, and Adaptive Instruction Recovery for Agentic Systems**

Research prototype for evaluating constraint-preserving recovery in tool-using agents. The project is software-only and supports local LLM inference through Ollama or a loopback OpenAI-compatible server. No cloud API is required.

## Status

This repository is being initialized with the local-only benchmark and adapter implementation. The included simulator is a pilot environment, not evidence of general agent reliability or a validated novel contribution.

## Install (Windows PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
pytest
```

## Run deterministic benchmark

```powershell
repair-agent benchmark --runs 5 --out results
```

## Run with a local Ollama model

```powershell
ollama pull qwen2.5:7b-instruct
ollama serve
repair-agent local-check --provider ollama --model qwen2.5:7b-instruct
repair-agent benchmark --policy local-llm --provider ollama --model qwen2.5:7b-instruct --runs 3 --out results-local
```

Adapters enforce loopback-only endpoints by default. The local LLM proposes recovery actions; a deterministic safety gate rejects unsafe actions.

## Contents

- `src/repair_agent/`: simulator, policies, local adapters, runner, benchmark and CLI.
- `tests/`: unit tests.
- `docs/`: research protocol and local model setup.
- `results/`: explicitly labeled pilot outputs from the deterministic simulator.

## Research integrity

Do not interpret simulator outputs as real-world performance. Do not claim LLM performance until a local model has actually been run and its exact model tag, quantization, runtime, hardware, prompt, decoding settings and failures have been recorded. See `docs/RESEARCH_PROTOCOL.md`.

## License

MIT. Model licenses remain separate.
