"""Score all saved queries offline on the packaged read-only SQLite databases."""
import argparse
import csv
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3
import time

from sample import BASE, DATA, SIZES, audit, load
from pipeline import EFFORTS, MODEL, replay

# Keep quoted values intact. Separate tokens even when whitespace differs.
TOKEN = re.compile(
    r"""'(?:''|[^'])*'|"(?:""|[^"])*"|`(?:``|[^`])*`|\[[^\]]*\]|--[^\n]*|/\*.*?\*/|\w+|>=|<=|!=|==|<>|\|\||\S""",
    re.DOTALL,
)


def normalized(sql):
    seq = [t if t[0] in "'\"[`" else t.lower() for t in TOKEN.findall(sql)
           if not t.startswith(("--", "/*"))]
    return seq[:-1] if seq and seq[-1] == ";" else seq


def authorize(action, a, b, database, source):
    if action in (sqlite3.SQLITE_READ, sqlite3.SQLITE_SELECT, sqlite3.SQLITE_RECURSIVE):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and (b or "").lower() not in {
            "load_extension", "writefile", "readfile", "edit", "fts3_tokenizer"}:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def execute(path, sql):
    tokens = normalized(sql)
    if not tokens or tokens[0] not in ("select", "with"):
        raise ValueError("Expected a SELECT query")
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        db.set_authorizer(authorize)
        stop = time.monotonic() + 12
        db.set_progress_handler(lambda: int(time.monotonic() > stop), 10000)
        if hasattr(db, "setlimit"):
            db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 4_000_000)
        cursor = db.execute(sql)
        rows = cursor.fetchmany(50001)
        if len(rows) > 50000:
            raise ValueError("Result exceeds row limit")
        return len(cursor.description), rows


def same(gold, pred, ordered):
    # Column order and duplicate counts always matter. Aliases do not.
    if gold[0] != pred[0]:
        return False
    if ordered:
        return gold[1] == pred[1]
    return Counter(gold[1]) == Counter(pred[1])


def compare(path, gold, sql, ordered):
    try:
        predicted = execute(path, sql)
    except (sqlite3.Error, ValueError, OverflowError) as exc:
        return 0, None, "SQL error: " + str(exc)
    if same(gold, predicted, ordered):
        reason = "match"
    elif gold[0] != predicted[0]:
        reason = "column count"
    elif len(gold[1]) != len(predicted[1]):
        reason = "row count"
    elif ordered and same(gold, predicted, False):
        reason = "row order"
    else:
        reason = "values or column order"
    return int(reason == "match"), len(predicted[1]), reason


def score(directory, items, schemas):
    rows, ids = [], set()
    for item in items:
        path = DATA / "db" / (item["db"] + ".sqlite")
        gold = execute(path, item["gold"])  # Any reference error aborts evaluation.
        for effort in EFFORTS:
            log = directory / effort / f"{item['id']:04}.json"
            if not log.is_file():
                raise ValueError(f"Missing prediction file: {log}")
            stages = json.loads(log.read_text(encoding="utf-8"))
            outputs = replay(item, schemas[item["db"]], effort, stages)
            for s in stages:
                if s["response_sha256"] in ids:
                    raise ValueError("Duplicate response ID")
                ids.add(s["response_sha256"])
            draft, final = outputs["draft"]["sql"], outputs["correct"]["sql"]
            d, _, d_reason = compare(path, gold, draft, item["ordered"])
            ex, count, reason = compare(path, gold, final, item["ordered"])
            row = dict(item, effort=effort, route=outputs["classify"]["label"],
                       draft_sql=draft, sql=final, draft_ex=d, draft_status=d_reason,
                       ex=ex, em=int(normalized(item["gold"]) == normalized(final)),
                       gold_rows=len(gold[1]), predicted_rows=count, status=reason,
                       changed=int(normalized(draft) != normalized(final)))
            for key in ("input_tokens", "output_tokens", "reasoning_tokens", "seconds", "attempts"):
                row[key] = round(sum(s[key] for s in stages), 3)
            rows.append(row)
    return rows


def totals(rows):
    out = {key: sum(r[key] for r in rows) for key in
           ("ex", "em", "draft_ex", "changed", "input_tokens", "output_tokens",
            "reasoning_tokens", "attempts")}
    out["n"] = len(rows)
    out["ex_percent"] = round(100 * out["ex"] / len(rows), 1)
    out["em_percent"] = round(100 * out["em"] / len(rows), 1)
    out["gained"] = sum(r["ex"] > r["draft_ex"] for r in rows)
    out["lost"] = sum(r["ex"] < r["draft_ex"] for r in rows)
    out["both_empty"] = sum(r["ex"] and r["gold_rows"] == 0 for r in rows)
    out["outcomes"] = dict(Counter(r["status"] for r in rows))
    return out


def summarize(rows):
    result = {"model": MODEL, "sqlite": sqlite3.sqlite_version,
              "databases": len({r["db"] for r in rows}), "groups": {}}
    for group in (*SIZES, "Overall"):
        block = [r for r in rows if group == "Overall" or r["group"] == group]
        result["groups"][group] = metrics = {}
        for effort in EFFORTS:
            metrics[effort] = totals([r for r in block if r["effort"] == effort])
        pairs = {(r["id"], r["effort"]): r["ex"] for r in block}
        names = {(1, 1): "both", (1, 0): "low_only", (0, 1): "medium_only", (0, 0): "neither"}
        counts = Counter(names[(pairs[i, "low"], pairs[i, "medium"])] for i in {r["id"] for r in block})
        metrics["paired"] = {label: counts[label] for label in names.values()}
    return result


def export(directory, rows):
    result = summarize(rows)
    with (directory / "predictions.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (directory / "summary.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("\nGroup           N    Low EX    Medium EX    Low EM    Medium EM")
    for group, stats in result["groups"].items():
        low, med = stats["low"], stats["medium"]
        print(f"{group:<13} {low['n']:3} {low['ex_percent']:8.1f}% {med['ex_percent']:11.1f}%"
              f" {low['em_percent']:8.1f}% {med['em_percent']:11.1f}%")
    print("Paired results:", result["groups"]["Overall"]["paired"])
    print("Wrote predictions.csv and summary.json in", directory)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=BASE / "results")
    args = parser.parse_args()
    export(args.run, score(args.run, audit(), load("schemas.json")))
