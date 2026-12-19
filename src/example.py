"""Show one Spider question, its four intermediate outputs and the SQLite results."""
import argparse
from pathlib import Path
import json
from evaluate import execute, same
from sample import BASE, DATA, load
from pipeline import EFFORTS, replay


def display(result):
    print("Result:", len(result[1]), "row(s),", result[0], "column(s)")
    for row in result[1][:5]:
        print("  ", row)
    if len(result[1]) > 5:
        print("  ...")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("id", nargs="?", type=int, default=12, help="Zero-based Spider dev ID")
    p.add_argument("--run", type=Path, default=BASE / "results")
    args = p.parse_args()
    by_id = {i["id"]: i for i in load("sample.json")}
    if args.id not in by_id:
        p.error("Choose a sampled ID from data/sample.json, such as 12, 114, 125, 439 or 882.")
    item = by_id[args.id]
    schema = load("schemas.json")[item["db"]]
    path = DATA / "db" / (item["db"] + ".sqlite")
    print(f"Spider #{args.id} | {item['db']} | {item['group']}")
    print(item["question"])
    print("\nReference:", item["gold"])
    gold = execute(path, item["gold"])
    display(gold)
    for effort in EFFORTS:
        log = args.run / effort / f"{args.id:04}.json"
        out = replay(item, schema, effort, json.loads(log.read_text(encoding="utf-8")))
        print("\nGPT-6 Luna /", effort)
        print("1. Schema links:", json.dumps(out["link"], ensure_ascii=False))
        print("2. Route:", out["classify"]["label"], out["classify"]["subquestion"])
        print("3. Draft:", out["draft"]["sql"])
        print("4. Final:", out["correct"]["sql"])
        final = execute(path, out["correct"]["sql"])
        display(final)
        print("Matches the reference result:", "yes" if same(gold, final, item["ordered"]) else "no")


if __name__ == "__main__":
    main()
