"""Score the saved (or a new) run against the reference answers, offline.

Usage, from the repository root:
    python3 evaluation/run_evaluation.py            # re-score results/ and verify it
    python3 evaluation/run_evaluation.py --run rerun # score a fresh run made with src/run.py

The test questions and reference SQL are listed in evaluation/test_questions.csv
(generated from data/sample.json, which the scorer actually reads).
"""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from sample import BASE, audit, load  # noqa: E402
from evaluate import score, export  # noqa: E402
from verify import verify  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--run", type=Path, help="Run folder to score. Default: verify the submitted results/")
    args = p.parse_args()
    if args.run is None:
        verify()
    else:
        export(args.run, score(args.run, audit(), load("schemas.json")))


if __name__ == "__main__":
    main()
