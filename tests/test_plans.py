"""Query plans of Postgres in plain words. The plans in tests/plans.txt are real, and nobody changed them."""
import re
import unittest
from pathlib import Path

from tests import helpers  # noqa: F401  (its folder is the one that the game works in)
from datashift import pasted, plans
from datashift.content import MISSIONS

PLANS = {part.partition("\n")[0]: part.partition("\n")[2].rstrip() for part in (Path(__file__).parent / "plans.txt").read_text(encoding="utf-8").split("\n## ")[1:]}

# Which plan, how many pages, the tone of the first sentence, a part of it, and a part of the advice.
SAYS = [
    ("limit5", 8, "good", "it reads 8 pages for 5 rows", ""),
    ("pk", 3, "good", "`bets_pkey` takes Postgres straight to the rows", ""),
    ("range", 1056, "bad", "(1,056 pages, 100,600 rows) and keeps 525 rows", "An index that starts with a column of this filter"),
    ("date()", 1056, "bad", "keeps 525 rows", "calculates something from the column first: `date(placed_at)`"),
    ("cast", 1056, "bad", "keeps 525 rows", "calculates something from the column first: `(placed_at)::date`"),
    ("calc", 1056, "bad", "keeps 30 rows", "`player_id + 0`"),
    ("like", 65, "bad", "keeps 72 rows", "A normal index can't help"),
    ("or", 1056, "bad", "keeps 35 rows", "each side needs an index of its own"),
    ("open", 1056, "tip", "keeps 7,757 rows", "Try it, and measure"),
    ("lost", 1056, "good", "needs 58% of the table `bets`", ""),
    ("join", 1124, "good", "needs 98% of the table `bets`", ""),
    ("small", 1, "good", "`games` is small", ""),
    ("max", 1056, "tip", "there's no filter on it", "at its end"),
    ("newest no filter", 1093, "bad", "needs only the first rows, but it has to sort the whole table `bets`", "An index is already sorted"),
    ("disk", 1092, "bad", "Step 2 had too little memory for the sort, so it wrote 3 MB", "work_mem"),
    ("exists", 17676, "tip", "step 2 runs 5,000 times and reads 17,611 pages", ""),
    ("only filter", 313, "bad", "takes 309 rows from `bets`, and then throws 308 rows away", "`stake = 7`"),
    ("parallel", 1056, "bad", "keeps 36 rows", ""),
    ("cte", 1056, "bad", "keeps 141 rows", ""),
    ("no analyze", None, "tip", "It hasn't run the query", "Write `EXPLAIN (ANALYZE, BUFFERS)`"),
    ("delete", None, "tip", "It hasn't run the query", "change your data, so leave it out here"),
]


def read(name: str) -> dict:
    return plans.read(PLANS[name].splitlines())


class PlansTest(unittest.TestCase):
    def test_what_it_says(self):
        self.assertEqual(len(PLANS), 28)
        for name, pages, tone, what, fix in SAYS:
            with self.subTest(name):
                out = read(name)
                self.assertEqual((out["pages"], out["say"][0]["tone"], out["real"]), (pages, tone, pages is not None))
                self.assertIn(what, out["say"][0]["what"])
                self.assertIn(fix, out["say"][0]["fix"])

    def test_the_order_of_the_steps(self):
        """The hash table of a join comes first, although it stands below the other table."""
        steps = read("join")["steps"]
        self.assertEqual([(s["name"], s["on"]) for s in steps], [("Seq Scan", "players"), ("Hash", ""), ("Seq Scan", "bets"), ("Hash Join", ""), ("HashAggregate", ""), ("Sort", "")])
        self.assertEqual([(s["of"], s["rows"]) for s in steps], [(5000, 5000), (5000, 5000), (100600, 98610), (None, 98610), (98610, 8), (8, 8)])
        self.assertEqual([s["pages"] for s in steps], [65, None, 1056, None, None, None])
        self.assertIn("the rows of step 3 and step 2, where `b.player_id = p.player_id`", steps[3]["text"])
        self.assertIn("`count(*) DESC`", steps[5]["text"])
        self.assertIn("for each row of step 1, step 3 runs once", read("nested")["steps"][-1]["text"])

    def test_every_plan_is_complete(self):
        for name, text in PLANS.items():
            with self.subTest(name):
                out = read(name)
                self.assertEqual(len(out["steps"]), text.count("(cost="))
                self.assertTrue(all(s["text"] for s in out["steps"]), [s["name"] for s in out["steps"] if not s["text"]])
                self.assertLessEqual(len(out["say"]), 3)
                own = sum(s["pages"] or 0 for s in out["steps"])
                self.assertTrue(out["pages"] is None or own <= out["pages"], (own, out["pages"]))      # no page counts twice
                for s in out["steps"]:
                    self.assertTrue(s["of"] is None or s["of"] >= s["rows"], s)
                words = " ".join([s["text"] for s in out["steps"]] + [s["what"] + s["fix"] for s in out["say"]])
                self.assertNotRegex(words, r"\bNone\b|::numeric|::text|``|\b1 (?:rows|pages)\b")

    def test_other_ways_to_copy_it(self):
        """psql has a line above and below, DBeaver can put quotes around a line, and Postgres 18 writes rows=5.00."""
        for name in ("limit5", "join", "newest no filter"):
            lines, want = PLANS[name].splitlines(), read(name)
            for way, text in {
                "psql": ["                QUERY PLAN", "-" * 60, *(" " + x for x in lines), f"({len(lines)} rows)"],
                "quotes": ["QUERY PLAN", *(f'"{x}"' for x in lines)],
                "Postgres 18": [re.sub(r"(actual .* rows=\d+)", r"\1.00", x) for x in lines],
                "with the query": ["EXPLAIN (ANALYZE, BUFFERS)", "SELECT 1;", *lines],
                "Windows": [x + "\r" for x in lines],
            }.items():
                with self.subTest(f"{name}, {way}"):
                    self.assertEqual(pasted.read("\n".join(text))["plan"], want)

    def test_without_the_spaces(self):
        """One step after the other is still clear. With a join, nobody can know what belongs together, so the game doesn't guess."""
        flat = lambda name: plans.read([line.strip() for line in PLANS[name].splitlines()])
        self.assertEqual(flat("limit5"), read("limit5"))
        for name in ("join", "nested", "union", "cte"):
            self.assertEqual((flat(name)["steps"], flat(name)["say"][0]["fix"]), ([], "Copy the plan again, straight from the result."))

    def test_it_is_a_plan_and_not_an_error(self):
        out = pasted.read(PLANS["limit5"])
        self.assertEqual((out["kind"], out["rows"], out["why"]), ("plan", [], None))
        for text in ("", "rows=5", "EXPLAIN SELECT 1", 'ERROR: relation "bet" does not exist', "Seq Scan on bets", "Cost: (cost=high)"):
            self.assertIsNone(plans.read(text.splitlines()), text)
        self.assertNotIn("plan", pasted.read('ERROR:  relation "bet" does not exist\nLINE 1: SELECT * FROM bet;\n                      ^'))

    def test_the_guide_does_not_get_the_answer_from_it(self):
        """In step 4 of Task 3.E, the player finds the column on their own."""
        out = read("range")
        self.assertNotRegex(str(out), r"(?i)create index")
        self.assertIn("(#error)", MISSIONS["3.E"]["body"])
