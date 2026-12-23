"""Regenerate every LaTeX table fragment from committed benchmark artifacts.

Usage:
    python scripts/make_tables.py --results results --out paper/tables

Each emitted file is a complete ``table`` float (``\\begin{table}...\\end{table}``
with caption and label), so a paper can pull it in with a single ``\\input``.
The fragments need ``\\usepackage{booktabs, rotating}`` in the preamble — see
``paper/README.md``.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", default="results",
                        help="directory holding pilot/, research/, workflows/, llm-research/")
    parser.add_argument("--out", default="results/tables")
    args = parser.parse_args()

    from repair_agent.reporting import write_tables

    for path in write_tables(args.results, args.out):
        print(path)


if __name__ == "__main__":
    main()
