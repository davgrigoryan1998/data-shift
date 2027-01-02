"""The game sees your work in 4.2, 4.3 and 4.4 (sees_warehouse.py): the queries from the guides, what stands in the file on the way, and the usual mistakes."""
import os
import time
import unittest
from unittest import mock

from tests.helpers import blocks
from tests.test_level4 import COHORTS, ROLLING
from tests.test_sees import Looks, put
from datashift import sees_warehouse as small
from datashift.checks import level4, sqlgrade
from datashift.content import MISSIONS
from datashift.paths import ROOT

LOAD = '''
con = connect(WAREHOUSE)
con.execute("CREATE SCHEMA IF NOT EXISTS raw")
for table in ("players", "games"):
    con.execute(f"CREATE OR REPLACE TABLE raw.{table} AS SELECT * FROM pg.public.{table}")
    print(table, con.execute(f"SELECT count(*) FROM raw.{table}").fetchone()[0])
con.close()
'''


class DimsTest(Looks):
    def test_the_way(self):
        connect = blocks("3.2", "python")[0]
        self.assertIn("The file of this step is `pipelines/ingest_dims.py`", self.text("4.2", 1, odd=False))
        for code, said in (("import duckdb\n", "no `connect()` yet"), (connect, "doesn't write `raw.players` yet"),
                           (connect + 'connect("x").execute("CREATE OR REPLACE TABLE raw.players AS SELECT * FROM pg.public.players")\n', "`raw.games` is still missing"),
                           (connect + LOAD.replace("CREATE OR REPLACE", "CREATE"), "Nothing replaces the old rows"),
                           (connect + "def main():\n" + LOAD.strip().replace("\n", "\n    ").replace("con = ", "    con = ", 1), "nothing starts it"),
                           (connect + LOAD.replace("    print(", "    str("), "`print` is missing")):
            with self.subTest(said):
                put("pipelines/ingest_dims.py", code)
                self.assertIn(said, self.text("4.2", 1))
        put("pipelines/ingest_dims.py", connect + LOAD)
        self.assertEqual(self.done("4.2"), [1])
        self.assertIn("Run it.", self.text("4.2", 2, odd=False))
        put("data/warehouse.duckdb", "x")                       # it's never opened, so it can be anything
        os.utime(ROOT / "data/warehouse.duckdb", (time.time() + 5,) * 2)
        self.assertIn("Did you run it twice", self.text("4.2", 2, odd=False))
        put("pipelines/ingest_dims.py", "from ingest_bets import connect, WAREHOUSE\n" + LOAD)
        self.assertIn(1, self.done("4.2"))


class RollingTest(Looks):
    FILE = "sql/4.3_rolling.sql"

    def says(self, n: int, sql: str, part: str, odd: bool | None = None) -> None:
        put(self.FILE, sql)
        self.assertIn(part, self.text("4.3", n, odd=odd))

    def test_the_way(self):
        _zone, daily, window = blocks("4.3", "sql")
        per_day = f"WITH daily AS ({daily[:daily.index('ORDER BY')]})"
        third = f"{per_day}\nSELECT day, ggr, {window.strip()} AS average FROM daily"
        self.assertIn("The file of this step is", self.text("4.3", 3, odd=False))
        self.says(3, per_day, "DuckDB can't run `sql/4.3_rolling.sql` yet", odd=True)
        self.says(3, per_day + " SELECT day, ggr FROM daily", "needs a third column", odd=False)
        put(self.FILE, third)
        self.assertEqual(self.done("4.3"), [3])
        self.says(4, third, "has 43 days, and your query still shows 43", odd=False)
        last = f"{per_day}, averages AS (SELECT day, ggr, {window.strip()} AS a FROM daily)\n"
        keep = "FROM averages WHERE day > (SELECT max(day) FROM daily) - 30"
        self.says(4, f"{last} SELECT day, ggr, a {keep} ORDER BY day", "The columns should be called `day`, `ggr`, `ggr_7d_avg`", odd=False)
        self.says(4, f"{last} SELECT day, ggr, a AS ggr_7d_avg {keep} ORDER BY day", "Round both", odd=False)
        rounded = f"{last} SELECT {{}} AS day, round(ggr, 2) AS ggr, round(a, 2) AS ggr_7d_avg {keep}"
        self.says(4, rounded.format("day") + " ORDER BY day", "Turn it into text", odd=False)
        text = rounded.format("strftime(day, '%Y-%m-%d')")
        self.says(4, text + " ORDER BY day DESC", "The oldest one comes first", odd=True)
        self.says(4, text.replace("day > (", "day >= (") + " ORDER BY day", "comes **after** the newest day", odd=True)
        for good in (text + " ORDER BY day", "SET TimeZone = 'UTC';\n" + text + " ORDER BY day;\n", ROLLING):
            put(self.FILE, good)
            self.assertEqual(self.done("4.3"), [3, 4])

    def test_mistakes(self):
        everything = ROLLING.replace("WHERE day > (SELECT max(day) FROM daily) - INTERVAL 30 DAY", "")
        self.says(3, everything.replace("RANGE BETWEEN INTERVAL 6 DAY PRECEDING", "ROWS BETWEEN 6 PRECEDING"), "7 calendar days, and not 7 rows", odd=True)
        self.says(3, everything.replace("INTERVAL 6 DAY", "INTERVAL 7 DAY"), "the 6 days before", odd=True)
        self.says(3, everything.replace("WHERE status IN ('won', 'lost')", ""), "a row without a day", odd=True)
        self.says(3, everything.replace("status IN ('won', 'lost')", "status <> 'open'").replace("sum(stake - payout)", "sum(stake)"), "only for bets that were won or lost", odd=True)
        self.says(3, everything.replace("AS a FROM daily)", "AS a FROM daily WHERE day > (SELECT max(day) FROM daily) - 30)"), "First calculate, and then filter", odd=True)
        self.says(3, "CREATE TABLE x AS SELECT 1 AS a", "no `SELECT`", odd=True)
        self.says(3, "SELECT * FROM read_csv('C:/secret.csv')", "can't run", odd=True)

    def test_the_game_tries_a_file_only_once(self):
        put(self.FILE, ROLLING)
        with mock.patch.object(small, "_run", wraps=small._run) as run:
            for _ in range(3):
                self.look("4.3")
        self.assertEqual(run.call_count, 1)

    def test_a_query_without_an_end(self):
        began = time.perf_counter()
        self.says(3, "WITH RECURSIVE t(n) AS (SELECT 1 UNION ALL SELECT n % 7 + 1 FROM t) SELECT count(*), 1, 1 FROM t", "can't run", odd=True)
        self.assertLess(time.perf_counter() - began, 15)


class CohortTest(Looks):
    FILE = "sql/4.4_cohorts.sql"

    def says(self, n: int, sql: str, part: str, odd: bool | None = None) -> None:
        put(self.FILE, sql)
        self.assertIn(part, self.text("4.4", n, odd=odd))

    def test_the_way(self):
        first = blocks("4.4", "sql")[3]
        put(self.FILE, first)
        self.assertEqual(self.done("4.4"), [4])
        self.says(5, first, "Months 2 and 3 are still missing", odd=False)
        line = "       count(DISTINCT c.player_id) FILTER (WHERE a.active_month = c.cohort_month + INTERVAL 1 MONTH) AS back_in_month_1\n"
        self.assertIn(line, first)
        three = lambda how: first.replace(line, ",\n".join(how.format(line.split(" AS ")[0].strip().replace("INTERVAL 1", f"INTERVAL {n}")) + f" AS month_{n}_pct" for n in (1, 2, 3)) + "\n")     # noqa: E731
        self.says(5, three("{}"), "Now turn all three into percentages", odd=False)
        self.says(5, three("100 * {} / count(DISTINCT c.player_id)"), "Now round them", odd=False)
        done = three("round(100 * {} / count(DISTINCT c.player_id), 2)")
        self.says(5, done, "should be called `cohort`, `players`", odd=False)
        done = done.replace("SELECT c.cohort_month,", "SELECT c.cohort_month AS cohort,")
        self.says(5, done, "Turn it into text, like `2026-05`", odd=False)
        done = done.replace("SELECT c.cohort_month AS", "SELECT strftime(c.cohort_month, '%Y-%m') AS")
        self.says(5, done, "2 cohorts are still too young", odd=False)
        rule = "WHERE c.cohort_month + INTERVAL 3 MONTH <= (SELECT max(active_month) FROM activity)\n"
        self.says(5, done.replace("GROUP BY", rule.replace("<=", "<") + "GROUP BY"), "leaves out too much", odd=True)
        for good in (done.replace("GROUP BY", rule + "GROUP BY"), COHORTS):
            put(self.FILE, good)
            self.assertEqual(self.done("4.4"), [4, 5])

    def test_mistakes(self):
        first = blocks("4.4", "sql")[3]
        self.says(4, first.replace("LEFT JOIN", "JOIN"), "that's the job of `LEFT JOIN`", odd=True)
        self.says(4, first.replace("count(DISTINCT c.player_id) AS players", "count(c.player_id) AS players"), "Each player counts once", odd=True)
        self.says(4, first.replace("INTERVAL 1 MONTH", "INTERVAL 2 MONTH"), "were back one month later", odd=True)
        self.says(5, COHORTS.replace("INTERVAL 2 MONTH", "INTERVAL 1 MONTH"), "The numbers of month 2 aren't right", odd=True)


class SmallTableTest(unittest.TestCase):
    def test_the_small_tables_know_the_same_answers_as_the_checks(self):
        """The game's own answers are calculated in Python. The good solutions must agree, and nothing on the way may be right by chance."""
        players, bets = small._people()
        sizes = small._cohorts(players, bets)
        columns, rows, problem = small._run("x.sql", COHORTS, {"players": players, "bets": bets})
        self.assertIsNone(problem)
        self.assertEqual({r[0]: [float(x) for x in r[1:]] for r in rows}, {m: [n, *(round(100 * c / n, 2) for c in back)] for m, (n, back) in sizes.items() if m <= "2026-05"})
        self.assertTrue(any(back[0] != back[1] for _, back in sizes.values()))
        days = small._days()
        self.assertTrue(any(abs(week - seven) > 1 for _, week, seven in days.values()))

    def test_the_names_are_the_ones_of_the_checks(self):
        for mid, check in (("4.3", level4.rolling_ggr), ("4.4", level4.cohorts)):
            with mock.patch.object(sqlgrade, "grade_warehouse") as grade:
                check({})
            path, _, names = grade.call_args[0]
            self.assertIn(path, (small.ROLLING, small.COHORTS))
            for name in names:
                self.assertIn(f"| {name} |", MISSIONS[mid]["body"])


if __name__ == "__main__":
    unittest.main()
