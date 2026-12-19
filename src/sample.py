"""Create or audit the fixed Spider sample. No model calls."""
from pathlib import Path
from collections import Counter
import argparse
import hashlib
import json
import re
import zipfile

BASE = Path(__file__).resolve().parent.parent  # repository root
DATA = BASE / "data"
SEED = 2026
SIZES = {"EASY": 33, "NON-NESTED": 33, "NESTED": 34}
ARCHIVE_SHA = "00636695dabed6b5f4b8328a16b13e069a2f16591d5efcce57660669c85b121b"


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def group(sql):
    # Spider tokenization keeps quoted values as single tokens.
    words = [t.upper() for t in sql]
    if words.count("SELECT") > 1 or set(words) & {"EXCEPT", "UNION", "INTERSECT"}:
        return "NESTED"
    if set(words) & {"JOIN", "GROUP", "HAVING", "ORDER"}:
        return "NON-NESTED"
    return "EASY"


def choose(pool):
    def rank(item):
        return hashlib.sha256(f"{SEED}:{item['id']}".encode()).digest()
    sample = []
    for label, size in SIZES.items():
        members = [r for r in pool if r["group"] == label]
        sample += sorted(members, key=rank)[:size]
    assert Counter(r["group"] for r in sample) == SIZES
    return sorted(sample, key=lambda r: r["id"])


def describe(table):
    names = table["table_names_original"]
    cols = table["column_names_original"]
    def full(i):
        table_id, column = cols[i]
        return names[table_id] + "." + column
    lines = []
    for tid, name in enumerate(names):
        fields = [col for t, col in cols if t == tid]
        lines.append(name + "(" + ", ".join(fields) + ")")
    lines.append("Primary keys: " + ", ".join(full(i) for i in table["primary_keys"]))
    lines.append("Foreign keys: " + ", ".join(full(i) + " = " + full(j)
                                              for i, j in table["foreign_keys"]))
    return "\n".join(lines)


def save(name, contents):
    (DATA / name).write_text(json.dumps(contents, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")


def prepare(archive):
    if digest(archive) != ARCHIVE_SHA:
        raise ValueError("Archive digest differs from the reference copy. See README.")
    (DATA / "db").mkdir(exist_ok=True, parents=True)
    with zipfile.ZipFile(archive) as z:
        dev = json.loads(z.read("spider_data/dev.json"))
        tables = json.loads(z.read("spider_data/tables.json"))
        pool = [{"id": i, "group": group(e["query_toks"])} for i, e in enumerate(dev)]
        sample = [dict(row, db=dev[row["id"]]["db_id"],
                       question=dev[row["id"]]["question"], gold=dev[row["id"]]["query"],
                       ordered=bool(dev[row["id"]]["sql"]["orderBy"])) for row in choose(pool)]
        dbs = {row["db"] for row in sample}
        save("pool.json", pool)
        save("sample.json", sample)
        save("schemas.json", {t["db_id"]: describe(t) for t in tables if t["db_id"] in dbs})
        for db in sorted(dbs):
            assert re.fullmatch(r"\w+", db)
            (DATA / "db" / f"{db}.sqlite").write_bytes(
                z.read(f"spider_data/database/{db}/{db}.sqlite"))
        (DATA / "SPIDER_README.txt").write_bytes(z.read("spider_data/README.txt"))
    paths = sorted([*DATA.glob("db/*.sqlite"), DATA / "sample.json",
                    DATA / "schemas.json", DATA / "pool.json"])
    save("checksums.json", {p.relative_to(DATA).as_posix(): digest(p) for p in paths})


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def audit():
    for filename, expected in load("checksums.json").items():
        if digest(DATA / filename) != expected:
            raise ValueError(f"Checksum error in {filename}")
    pool, sample = load("pool.json"), load("sample.json")
    assert len(pool) == 1034 and len({r["id"] for r in sample}) == 100
    assert choose(pool) == [{"id": e["id"], "group": e["group"]} for e in sample]
    print("Pool:", dict(Counter(r["group"] for r in pool)))
    print("Sample:", dict(Counter(r["group"] for r in sample)))
    print("Databases:", len(load("schemas.json")))
    return sample


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--from-archive", type=Path, help="Optional original spider_data.zip")
    args = p.parse_args()
    if args.from_archive:
        prepare(args.from_archive)
    audit()
