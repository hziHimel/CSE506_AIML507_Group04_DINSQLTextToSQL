"""Reproduce the reported run from the included files. Never contacts the API."""
import csv
import json
from pathlib import Path
import tempfile
from sample import BASE, audit, load
from evaluate import score, export
from tables import latex


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def verify():
    folder = BASE / "results"
    rows = score(folder, audit(), load("schemas.json"))
    with tempfile.TemporaryDirectory() as temp:
        check = Path(temp)
        export(check, rows)
        old = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
        new = json.loads((check / "summary.json").read_text(encoding="utf-8"))
        print("SQLite in the submitted run:", old.pop("sqlite"))
        print("SQLite on this computer:", new.pop("sqlite"))
        if new != old or read_csv(folder / "predictions.csv") != read_csv(check / "predictions.csv"):
            raise SystemExit("Scores differ from the submitted files. Check your SQLite version and data.")
        if latex(new) != (folder / "results.tex").read_text(encoding="utf-8"):
            raise SystemExit("The report numbers differ from the saved run.")
    print("Verified all 800 stages, 200 draft queries, 200 final queries and report tables.")


if __name__ == "__main__":
    verify()
