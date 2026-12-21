# Benchmark artifacts

- `summary.json` and `PILOT_NOTES.md` document the initial deterministic pilot.
- Run the expanded generated suite with `repair-agent benchmark --suite research --templates 200 --runs 1 --seed 2026 --out results-research`.
- The CLI writes `runs.csv` and `summary.json` to the chosen output directory.
- Do not commit local-model results without recording the exact model tag, quantization, runtime, hardware, prompt version, and benchmark commit.
- Generated templates share simulator logic and are not independent real-world tasks.
