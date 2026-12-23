"""Regenerate every figure from committed benchmark artifacts.

Usage:
    python scripts/make_figures.py --results results --out results/figures

``repair-agent figures`` does the same thing; this wrapper exists so CI can call
it without installing the console script, and so the headless Agg backend is
selected before matplotlib is imported anywhere.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", default="results",
                        help="directory holding pilot/, research/, workflows/, llm-research/")
    parser.add_argument("--out", default="results/figures")
    parser.add_argument("--candidate", default="repair-agent")
    args = parser.parse_args()

    import matplotlib

    matplotlib.use("Agg")
    from repair_agent.figures import make_all

    for path in make_all(args.results, args.out, candidate=args.candidate):
        print(path)


if __name__ == "__main__":
    main()
