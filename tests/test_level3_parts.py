"""Task 3.P: a table made of months. The SQL is taken from the guide, so a guide that doesn't work fails here.

Without Docker: the months, the sentences of the picture, and the errors in plain words. With DATASHIFT_DOCKER=1: the whole guide on a real Postgres,
the check, and the mistakes that people really make.
"""
import contextlib
import io
import os
import re
import unittest
from unittest import mock

import psycopg

from tests import helpers
from tests.test_server import request
from datashift import game, parts, pasted, sees
from datashift.checks import base, level3_parts as check
from datashift.checks.level3_locks import statements
from datashift.content import MISSIONS
from datashift.paths import ROOT
from datashift.tools import page_views

TASK = MISSIONS["3.P"]
GUIDE = TASK["body"]
SQL = [code.strip() for code in re.findall(r"^```sql\n(.*?)^```", GUIDE, re.S | re.M)]
DECEMBER = "CREATE TABLE IF NOT EXISTS log.views_2026_12 PARTITION OF log.views FOR VALUES FROM ('2026-12-01 00:00:00+00') TO ('2027-01-01 00:00:00+00');"
NIGHT = DECEMBER + "\nDROP TABLE IF EXISTS log.views_2026_06;\n"


def the(start: str, n: int = 0) -> str:
    found = [s for s in SQL if s.startswith(start)]
    if n >= len(found):
        raise AssertionError(f"{len(found)} queries of the guide start with: {start}")
    return found[n]


class PartsTest(unittest.TestCase):
    def found(self, *bounds):
        with mock.patch.object(parts, "rows", return_value=[(name, text, 8192, 0) for name, text in bounds]):
            return parts.found(None)

    def test_the_months(self):
        self.assertEqual([page_views.after(m) for m in ("2026-01", "2026-02", "2026-11", "2026-12")], ["2026-02", "2026-03", "2026-12", "2027-01"])
        self.assertEqual(f"{sum(page_views.MONTHS.values()):,}", "1,046,000")
        self.assertIn(f"{sum(page_views.MONTHS.values()) - page_views.MONTHS['2026-01']:,} rows, and **the same size", GUIDE)
        self.assertEqual(max(page_views.MONTHS), check.KEEP[-2])

    def test_a_part_is_a_month_in_utc(self):
        got = self.found(("b", "FOR VALUES FROM ('2026-12-01 00:00:00+00') TO ('2027-01-01 00:00:00+00')"), ("a", "FOR VALUES FROM ('2026-11-01 04:00:00+04') TO ('2026-12-01 04:00:00+04')"),
                         ("india", "FOR VALUES FROM ('2026-10-01 05:30:00+05:30') TO ('2026-11-01 05:30:00+05:30')"), ("rest", "DEFAULT"))
        self.assertEqual([(p["name"], p["month"], p["default"]) for p in got], [("india", "2026-10", False), ("a", "2026-11", False), ("b", "2026-12", False), ("rest", None, True)])
        for bounds, said in (("FOR VALUES FROM ('2026-11-01 00:00:00+04') TO ('2026-12-01 00:00:00+04')", "It starts on 31.10.2026, 20:00 UTC. Is the `+00` missing"),
                             ("FOR VALUES FROM ('2026-11-01 00:00:00+00') TO ('2026-11-30 00:00:00+00')", "It goes from 2026-11-01 to 2026-11-30."),
                             ("FOR VALUES FROM (MINVALUE) TO ('2026-11-01 00:00:00+00')", "One of its ends is open.")):
            p, = self.found(("x", bounds))
            self.assertIsNone(p["month"], bounds)
            self.assertIn(said, parts._strange(p))

    def test_the_tables_of_a_plan(self):
        plan = [{"Plan": {"Node Type": "Aggregate", "Plans": [{"Node Type": "Append", "Plans": [{"Relation Name": "views_2026_10"}, {"Relation Name": "views_2026_11"}]}]}}]
        self.assertEqual(parts.opened(plan), {"views_2026_10", "views_2026_11"})
        self.assertEqual(parts.opened([]), set())

    def test_the_endpoint(self):
        helpers.fresh_root()
        game.save(game.load())
        self.assertNotEqual(request("GET", "/api/missions/3.P/parts")[0], 200)
        with mock.patch.object(game, "_require_open"), mock.patch.object(parts, "picture", return_value={"parts": []}):
            self.assertEqual(request("GET", "/api/missions/3.P/parts"), (200, {"parts": []}))
            self.assertEqual(request("GET", "/api/missions/3.T/parts")[0], 400)
        with mock.patch.object(parts, "_counts", side_effect=sees.Off("Your database is off.")):
            self.assertEqual(parts.picture(), {"error": "Your database is off."})
        self.assertEqual(re.findall(r"^```parts\n(\w+)\n```$", GUIDE, re.M), ["map", "ask", "map"])

    def test_the_errors(self):
        for text, what, fix in (
            (re.search(r"^ERROR: no partition.*?\n.*?$", GUIDE, re.M)[0], "there's no part for `viewed_at` = `2026-12-01 00:00:03+00`", "PARTITION OF views"),
            ('SQL Error [23514]: ERROR: no partition of relation "views" found for row', "none of them takes this row.", "Make the missing part first"),
            ('ERROR:  partition "views_x" would overlap partition "views_2026_11"', "already belong to `views_2026_11`", "another name"),
            ('ERROR:  empty range bound specified for partition "views_2026_12"\nDETAIL:  Specified lower bound (\'2026-12-01 00:00:00+00\') is greater than or equal to upper bound (\'2026-01-01 00:00:00+00\').', "ends before it starts", "**next** year"),
            ('ERROR:  unique constraint on partitioned table must include all partitioning columns\nDETAIL:  PRIMARY KEY constraint on table "views" lacks column "viewed_at" which is part of the partition key.', "`viewed_at` must be in the key", "PRIMARY KEY (…, viewed_at)"),
            ('ERROR:  updated partition constraint for default partition "rest" would be violated by some row', "already in `rest`", "DETACH PARTITION"),
            ('ERROR:  "views" is not partitioned', "ordinary table", "PARTITION BY RANGE"),
        ):
            with self.subTest(text[:60]):
                got = pasted.read(text)
                self.assertIn(what, got["why"]["what"])
                self.assertIn(fix, got["why"]["fix"])


@unittest.skipUnless(os.environ.get("DATASHIFT_DOCKER"), "needs Docker: set DATASHIFT_DOCKER=1 to run it")
class RealPostgresTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        helpers.fresh_root("sql")
        helpers.start_postgres(cls)
        sees.BEFORE.clear()
        cls.conn = psycopg.connect(**base.conn_params(), autocommit=True, options="-c TimeZone=Asia/Tbilisi")        # DBeaver takes the time zone of the computer
        cls.addClassCleanup(cls.conn.close)

    def setUp(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            page_views.main()
        self.assertIn(out.getvalue().strip(), GUIDE)
        for name in (check.BUILD, check.NIGHT):
            (ROOT / name).unlink(missing_ok=True)

    def ask(self, sql: str):
        got = self.conn.execute(sql)
        return got.fetchall() if got.description else got.rowcount

    def lines(self) -> list[str]:
        return [line for line, in self.ask(the("SELECT format("))]

    def build(self) -> str:
        """The first file, like the guide says."""
        return "\n\n".join([the("CREATE TABLE log.views ("), the("CREATE TABLE log.views_2026_02"), "\n".join(self.lines())]) + "\n"

    def play(self, build: str = "", night: str = NIGHT) -> None:
        """Everything until the end, fast."""
        build = build or self.build()
        for s in statements(build):
            self.ask(s)
        self.ask(the("DELETE FROM"))
        self.ask(the("INSERT INTO log.views\n"))
        for m in ("02", "03", "04", "05"):
            self.ask(f"DROP TABLE log.views_2026_{m}")
        for s in statements(night) * 2:
            self.ask(s)
        self.ask(the("INSERT INTO log.views ("))
        self.write(build, night)

    def write(self, build: str = "", night: str = "") -> None:
        for name, text in ((check.BUILD, build), (check.NIGHT, night)):
            if text:
                (ROOT / name).write_text(text, encoding="utf-8")

    def report(self) -> dict[str, str]:
        """The checks that fail, with what they say."""
        return {i["label"]: i["detail"] for i in check.parts({}).items if not i["ok"]}

    def fails(self, part: str) -> None:
        got = self.report()
        self.assertIn(part, " | ".join(got.values()), got)

    def test_the_guide(self):
        size = the("SELECT count(*) AS rows")
        (n, big), = self.ask(size)
        self.assertEqual((n, big), (1_046_000, "83 MB"))
        self.assertIn("about 83 MB", GUIDE)
        self.assertEqual(self.ask(the("DELETE FROM")), 61_000)
        self.assertEqual(self.ask(size), [(985_000, big)])
        self.assertIsNone(parts.picture()["parts"] or None)

        with self.assertRaisesRegex(psycopg.Error, "must include all partitioning columns"):
            self.ask(the("CREATE TABLE log.views (").replace("PRIMARY KEY (view_id, viewed_at)", "PRIMARY KEY (view_id)"))
        self.ask(the("CREATE TABLE log.views ("))
        self.ask(the("CREATE TABLE log.views_2026_02"))
        got = parts.picture()
        self.assertEqual((got["old"]["rows"], [(p["month"], p["rows"]) for p in got["parts"]], got["next"]), (985_000, [("2026-02", 0)], "2026-03"))

        lines = self.lines()
        self.assertEqual(len(lines), 9)
        self.assertIn("```\n" + lines[0] + "\n```", GUIDE)
        for line in lines:
            self.ask(line)
        self.assertEqual(self.ask(the("INSERT INTO log.views\n")), 985_000)
        where = self.ask(the("SELECT tableoid"))
        self.assertEqual((len(where), where[0], where[-1]), (10, ("log.views_2026_02", 64_000), ("log.views_2026_11", 139_000)))

        plan = [line for line, in self.ask(the("EXPLAIN (COSTS OFF)"))]
        self.assertEqual([line.split(":")[0] for line in plan], ["Aggregate", "  ->  Seq Scan on views_2026_11 views", "        Filter"])
        got = parts.picture()
        self.assertEqual([len(a["opens"]) for a in got["asks"]], [1, 10, 10])
        self.assertEqual(got["asks"][0]["opens"], ["views_2026_11"])
        for a in got["asks"]:
            self.ask(a["query"])

        before = sum(p["bytes"] for p in got["parts"])
        self.ask(the("DROP TABLE log.views_2026_02"))
        got = parts.picture()
        self.assertLess(sum(p["bytes"] for p in got["parts"]), before - 5_000_000)
        self.ask(re.search(r"`(ALTER TABLE log.views DETACH[^`]*)`", GUIDE)[1])
        self.assertEqual(self.ask("SELECT count(*) FROM log.views_2026_03"), [(74_000,)])
        for m in ("03", "04", "05"):
            self.ask(f"DROP TABLE log.views_2026_{m}")

        with self.assertRaises(psycopg.Error) as caught:
            self.ask(the("INSERT INTO log.views ("))
        self.assertIn(str(caught.exception).splitlines()[0], GUIDE)
        self.assertIn("2026-12-01 04:00:03+04", str(caught.exception))
        for s in statements(NIGHT) * 2:
            self.ask(s)
        self.assertEqual(self.ask(the("INSERT INTO log.views (")), 1)
        got = parts.picture()
        self.assertEqual([(p["month"], p["rows"]) for p in got["parts"]][-1], ("2026-12", 1))
        self.assertEqual((len(got["parts"]), got["next"], got["note"]), (6, "2027-01", ""))
        self.write(self.build(), NIGHT)
        self.assertEqual(self.report(), {})
        self.ask(the("DROP TABLE log.page_views"))
        self.assertEqual(self.report(), {})
        self.assertIsNone(parts.picture()["old"])
        self.ask("DROP TABLE log.views")            # with all its parts, like step 4 says
        self.assertEqual(self.ask("SELECT count(*) FROM pg_class WHERE relname LIKE 'views\\_2026%'"), [(0,)])
        self.assertEqual(self.ask("SELECT count(*) FROM pg_database WHERE datname LIKE 'datashift_check%'"), [(0,)])

    def test_the_question_about_a_default_part(self):
        self.play()
        self.ask("CREATE TABLE log.rest PARTITION OF log.views DEFAULT")
        self.ask("INSERT INTO log.views VALUES (9000002, 42, 'home', '2027-01-03 12:00+00')")
        self.assertEqual(self.report(), {})
        with self.assertRaisesRegex(psycopg.Error, "default partition"):
            self.ask("CREATE TABLE log.views_2027_01 PARTITION OF log.views FOR VALUES FROM ('2027-01-01 00:00+00') TO ('2027-02-01 00:00+00')")

    def test_the_edge_and_the_other_queries(self):
        self.play()
        self.ask("INSERT INTO log.views VALUES (9000003, 1, 'home', '2026-10-01 00:00:00+00')")
        self.assertEqual(self.ask("SELECT tableoid::regclass::text FROM log.views WHERE view_id = 9000003"), [("log.views_2026_10",)])
        opens = [len(parts._ask(self.conn, "SELECT count(*) FROM log.views WHERE " + o.replace("`", ""))) for o in next(q for q in TASK["questions"] if q["id"] == "opens")["options"]]
        self.assertEqual(opens, [1, 6, 6, 6])

    def test_what_goes_wrong_in_the_database(self):
        self.fails("There's no table `log.views`")
        self.fails("Create `sql/3.P_views.sql`")
        self.ask(the("CREATE TABLE log.views (").replace(") PARTITION BY RANGE (viewed_at)", ")"))
        self.fails("is an ordinary table")
        self.assertIn("ordinary table", parts.picture()["note"])
        self.ask("DROP TABLE log.views")
        self.ask(the("CREATE TABLE log.views ("))
        self.fails("has no parts yet")
        build = self.build()
        for s in statements(build)[1:]:
            self.ask(s)
        self.fails("`log.views_2026_12` isn't there yet")
        for s in statements(NIGHT):
            self.ask(s)
        self.fails("`log.views_2026_02` is too old")
        self.fails("The parts are still empty")
        self.ask(the("INSERT INTO log.views\n").rstrip(";") + " WHERE viewed_at >= '2026-07-01 00:00+00' AND viewed_at < '2026-11-20 00:00+00'")
        self.fails("`log.views_2026_11` has 8")
        self.ask("DELETE FROM log.views")
        self.ask(the("INSERT INTO log.views\n").rstrip(";") + " WHERE viewed_at >= '2026-07-01 00:00+00'")
        self.fails("The view of player 42 from 1 December is missing")
        self.ask("DROP TABLE log.views")
        for s in statements(build.replace("+00'", "'")):            # without the +00, the months are the ones of Tbilisi
            self.ask(s)
        self.fails("`log.views_2026_02`: It starts on 31.01.2026, 20:00 UTC. Is the `+00` missing")

    def test_what_goes_wrong_in_the_files(self):
        self.play()
        build = self.build()
        for text, said in ((build.replace("PRIMARY KEY (view_id, viewed_at)", "PRIMARY KEY (view_id)"), "In `sql/3.P_views.sql`, this stops with an error: `CREATE TABLE log.views ("),
                           (build.replace(self.lines()[-1], ""), "The part for 2026-11 isn't in the file"),
                           ("BEGIN;\n" + build, "without a `COMMIT`"), ("-- nothing\n", "is still empty"), ("SELECT 1;", "doesn't build `log.views`")):
            self.write(text, NIGHT)
            self.fails(said)
        for text, said in ((DECEMBER, "`log.views_2026_06` is still there"), ("DROP TABLE IF EXISTS log.views_2026_06;", "no part for December"),
                           (NIGHT.replace("2027-01-01", "2026-01-01"), "empty range bound"), (NIGHT.replace("2027-01-01", "2026-12-31"), "`log.views_2026_12` isn't December in UTC. It goes from 2026-12-01 to 2026-12-31"),
                           (NIGHT + "DROP TABLE log.views_2026_07;", "It also drops `log.views_2026_07`"), (NIGHT.replace("IF NOT EXISTS ", ""), "Did you write `IF NOT EXISTS` and `IF EXISTS`"),
                           (NIGHT.replace("IF EXISTS ", ""), "Did you write"), (NIGHT + "DELETE FROM log.views;", "Some views of the other months are gone")):
            self.write(build, text)
            self.fails(said)
        # Files that do a little more are fine
        for more, night in ((the("INSERT INTO log.views\n"), NIGHT), (DECEMBER, NIGHT), ("DROP TABLE log.views_2026_02;", "BEGIN;\n" + NIGHT + "COMMIT;")):
            self.write(build + more, night)
            self.assertEqual(self.report(), {})


if __name__ == "__main__":
    unittest.main()
