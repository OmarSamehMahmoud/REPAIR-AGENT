# Contributing

Thank you for helping improve REPAIR-AGENT.

## Development setup

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
pytest -q
```

## Research-quality changes

- Keep simulator execution offline and deterministic unless a stochastic experiment is explicitly introduced.
- Give every generated scenario a stable unique ID.
- Preserve paired scenario IDs across policies.
- Add tests for success, failure, constraint preservation, and side-effect behavior.
- Keep raw run-level outputs; do not overwrite or silently discard failed runs.
- Document assumptions and threats to validity.
- Never describe pilot or synthetic-template results as production evidence.
- Do not introduce remote model endpoints; local-only inference is a project requirement.

## Pull requests

Include the research motivation, changed assumptions, test output, and any effect on benchmark comparability. If results change, include the exact command, seed, and commit SHA.
