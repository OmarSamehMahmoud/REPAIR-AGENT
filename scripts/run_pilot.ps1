$ErrorActionPreference = "Stop"
python -m pip install -e ".[test]"
pytest -q
repair-agent benchmark --suite pilot --runs 5 --out results-pilot
