"""Offline tests. Run with python3 -m unittest -v from this folder."""
import sqlite3
import unittest
from evaluate import execute, normalized, same, compare
from pipeline import request, STAGES
from sample import DATA, choose, group, load


class TestProject(unittest.TestCase):
    def test_deterministic_sample(self):
        chosen = choose(load("pool.json"))
        self.assertEqual(100, len(chosen))
        self.assertEqual(chosen, choose(list(reversed(load("pool.json")))))
        self.assertEqual([r["id"] for r in chosen], [r["id"] for r in load("sample.json")])

    def test_group_priority(self):
        self.assertEqual(group("select count(*) from a".split()), "EASY")
        self.assertEqual(group("select v from a order by v".split()), "NON-NESTED")
        self.assertEqual(group("select a.id from a join b except select id from c".split()), "NESTED")

    def test_only_effort_differs_on_same_inputs(self):
        previous = {"link": {"columns": ["s.Age"], "joins": [], "values": []},
                    "classify": {"label": "EASY", "subquestion": ""},
                    "draft": {"sql": "SELECT Age FROM s"}}
        for stage in STAGES:
            a, b = [request(stage, "List the ages.", "s(Age)", previous, effort)
                    for effort in ("low", "medium")]
            self.assertEqual(a.pop("reasoning"), {"effort": "low"})
            self.assertEqual(b.pop("reasoning"), {"effort": "medium"})
            self.assertEqual(a, b)
            self.assertNotIn("temperature", b)
            self.assertFalse(b["store"])

    def test_text_match(self):
        self.assertEqual(normalized("SELECT COUNT (*) FROM T;"), normalized("select count(*) from t"))
        self.assertNotEqual(normalized("SELECT 'USA'"), normalized("select 'usa'"))
        self.assertNotEqual(normalized("select a from t"), normalized("select x.a from t x"))
        self.assertNotEqual(normalized("SELECT 'a  b'"), normalized("SELECT 'a b'"))

    def test_order_and_multiplicity(self):
        a = (1, [(1,), (2,), (1,)])
        b = (1, [(1,), (1,), (2,)])
        self.assertTrue(same(a, b, False))
        self.assertFalse(same(a, b, True))
        self.assertFalse(same(a, (1, [(1,), (2,)]), False))
        self.assertFalse(same((2, []), (1, []), False))
        self.assertFalse(same((2, [(2, 1)]), (2, [(1, 2)]), False))

    def test_read_only(self):
        db = DATA / "db" / "concert_singer.sqlite"
        for sql in ("DELETE FROM singer", "PRAGMA user_version", "SELECT 1; SELECT 2",
                    "WITH x AS (SELECT 1) DELETE FROM singer", "SELECT load_extension('bad')"):
            with self.assertRaises((ValueError, sqlite3.Error)):
                execute(db, sql)
        self.assertTrue(compare(db, (1, [(1,)]), "select 1", False)[0])
        self.assertEqual(compare(db, (1, []), "select zzz from singer", False)[0], 0)

    def test_worked_example(self):
        item = next(r for r in load("sample.json") if r["id"] == 12)
        columns, rows = execute(DATA / "db" / "concert_singer.sqlite", item["gold"])
        self.assertEqual(columns, 1)
        self.assertCountEqual(rows, [("You",), ("Sun",), ("Gentleman",)])


if __name__ == "__main__":
    unittest.main()
