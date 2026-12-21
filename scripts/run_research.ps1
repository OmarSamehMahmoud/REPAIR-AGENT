param(
    [int]$Templates = 200,
    [int]$Runs = 1,
    [int]$Seed = 2026
)
$ErrorActionPreference = "Stop"
python -m pip install -e ".[test]"
pytest -q
repair-agent benchmark --suite research --templates $Templates --runs $Runs --seed $Seed --out results-research
