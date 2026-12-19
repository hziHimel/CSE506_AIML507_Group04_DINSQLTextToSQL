"""Recreate the paper's paired comparisons and Question 239 diagnostic offline."""
from collections import Counter
from contextlib import closing
from statistics import median
import json
import sqlite3

from evaluate import score
from pipeline import EFFORTS, STAGES
from sample import BASE, DATA, SIZES, audit, load

RUN = BASE / "results"


def by_effort(rows, effort):
    """Return the token totals behind Fig. 2 and print Tables II and IV."""
    totals = Counter()
    for row in rows:
        path = RUN / effort / f"{row['id']:04}.json"
        for stage in json.loads(path.read_text(encoding="utf-8")):
            totals[stage["stage"]] += stage["reasoning_tokens"]
    print(f"\n{effort.upper()}   N   Draft EX   Repairs   Losses   Final EX   EM")
    for group in (*SIZES, "All"):
        subset = [r for r in rows if group == "All" or r["group"] == group]
        print(f"{group:11} {len(subset):3} {sum(r['draft_ex'] for r in subset):5}"
              f" {sum(r['ex'] > r['draft_ex'] for r in subset):10}"
              f" {sum(r['ex'] < r['draft_ex'] for r in subset):8}"
              f" {sum(r['ex'] for r in subset):10} {sum(r['em'] for r in subset):5}")
    different = [r for r in rows if r["group"] != r["route"]]
    print("Edited drafts:", sum(r["changed"] for r in rows))
    print("Prompt group agrees with reference:", len(rows) - len(different))
    print("Execution matches among other prompts:", sum(r["ex"] for r in different))
    print("Nested prompt for nested reference:",
          sum(r["route"] == r["group"] == "NESTED" for r in rows))
    print("Median reasoning tokens:", median(r["reasoning_tokens"] for r in rows))
    print("All reasoning tokens:", totals.total())
    return totals


def compare_pairs(pairs):
    print("\nPaired execution outcomes")
    print("Version      Group         Both     Low only   Medium only    Neither")
    for key in ("draft_ex", "ex"):
        for group in (*SIZES, "All"):
            counts = Counter((a[key], b[key]) for a, b in pairs
                             if group == "All" or a["group"] == group)
            print(f"{key:12} {group:11} {counts[1, 1]:6} {counts[1, 0]:12}"
                  f" {counts[0, 1]:13} {counts[0, 0]:10}")
    print("Distinct (database, reference SQL) pairs:", len({(a['db'], a['gold']) for a, _ in pairs}))
    print("Ordered references:", sum(a["ordered"] for a, _ in pairs))
    print("Different prompts:", sum(a["route"] != b["route"] for a, b in pairs))
    print("Higher token use at medium:", sum(a["reasoning_tokens"] < b["reasoning_tokens"]
                                               for a, b in pairs))
    shared = Counter((a['status'], b['status']) for a, b in pairs if not (a['ex'] or b['ex']))
    print("Shared errors by (low, medium) mismatch category:", dict(shared))
    print("\nDifferent final outcomes, with draft and final EX flags (low, medium)")
    for a, b in pairs:
        if a["ex"] != b["ex"]:
            print(a["id"], a["db"], (a["draft_ex"], b["draft_ex"]), "->",
                  (a["ex"], b["ex"]), a["question"])
    print("\nOmitted database          Remaining N    Medium minus low (points)")
    for db in sorted({a["db"] for a, _ in pairs}):
        keep = [(a, b) for a, b in pairs if a["db"] != db]
        gap = 100 * sum(b["ex"] - a["ex"] for a, b in keep) / len(keep)
        print(f"{db:27} {len(keep):7} {gap:18.3f}")


def check_flights(low, medium):
    """Repeat Table VI on an in-memory copy. Only the saved Q239 SQL is used."""
    path = DATA / "db" / "flight_2.sqlite"
    statements = [low["gold"], low["sql"], medium["sql"]]

    def run_queries(name, queries):
        results = [Counter(db.execute(sql).fetchall()) for sql in queries]
        print(f"{name:33}", *(r.total() for r in results))
        return results

    def fixed_join(sql):
        # Preserve the selected airline name, changing only the two comparisons.
        return (sql.replace("= airlines.Airline", "= airlines.uid")
                   .replace("airlines.Airline = flights.Airline", "airlines.uid = flights.Airline"))

    print("\nQuestion 239 (reference, low, medium)")
    with closing(sqlite3.connect(":memory:")) as db:
        uri = path.resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as source:
            source.backup(db)
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        run_queries("Original", statements)
        db.execute("PRAGMA query_only=OFF")
        db.execute("UPDATE flights SET SourceAirport=TRIM(SourceAirport)")
        db.execute("PRAGMA query_only=ON")
        counts = dict(db.execute("SELECT SourceAirport, COUNT(*) FROM flights "
                                 "WHERE SourceAirport IN ('CVO','APG') GROUP BY SourceAirport"))
        print("Flights after trimming:", counts)
        run_queries("Trimmed departure codes", statements)
        corrected = [statements[0]] + [fixed_join(s) for s in statements[1:]]
        gold, a, b = run_queries("Trimmed codes and corrected joins", corrected)
        if not gold == a == b or gold.total() != 4:
            raise ValueError("The corrected queries did not recover the four reference airlines.")
        print("Recovered airlines:", sorted(row[0] for row in gold))


def main():
    rows = score(RUN, audit(), load("schemas.json"))
    index = {(r["id"], r["effort"]): r for r in rows}
    pairs = [(index[i, "low"], index[i, "medium"]) for i in sorted({r["id"] for r in rows})]
    low, med = [by_effort([r for r in rows if r["effort"] == e], e) for e in EFFORTS]
    print("\nReasoning tokens       Low    Medium   Difference")
    for stage in STAGES:
        print(f"{stage:18} {low[stage]:7} {med[stage]:9} {med[stage] - low[stage]:10}")
    extra = med.total() - low.total()
    portion = sum(med[s] - low[s] for s in ("classify", "draft"))
    print(f"Extra tokens: {extra:,} ({extra / low.total():.1%})")
    print(f"Share of increase from classification and generation: {portion / extra:.1%}")
    compare_pairs(pairs)
    check_flights(index[239, "low"], index[239, "medium"])


if __name__ == "__main__":
    main()
