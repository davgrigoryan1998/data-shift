"""Level 4 checks: dimensions in the warehouse, advanced SQL graded against the source, and the cheap-dashboard incident."""
import unittest

import duckdb

from tests import helpers
from datashift.checks import level3, level4, sqlgrade
from datashift.paths import ROOT

WH = ROOT / "data" / "warehouse.duckdb"

ROLLING = """
WITH daily AS (SELECT CAST(settled_at AS DATE) AS day, sum(stake - payout) AS ggr
               FROM raw.bets WHERE status IN ('won', 'lost') GROUP BY 1),
w AS (SELECT day, ggr, avg(ggr) OVER (ORDER BY day RANGE BETWEEN INTERVAL 6 DAY PRECEDING AND CURRENT ROW) AS a FROM daily)
SELECT strftime(day, '%Y-%m-%d') AS day, round(ggr, 2) AS ggr, round(a, 2) AS ggr_7d_avg
FROM w WHERE day > (SELECT max(day) FROM daily) - INTERVAL 30 DAY ORDER BY day
"""

COHORTS = """
WITH p AS (SELECT player_id, date_trunc('month', registered_at) AS c FROM raw.players),
b AS (SELECT DISTINCT player_id, date_trunc('month', placed_at) AS m FROM raw.bets),
sizes AS (SELECT c, count(*) AS n FROM p GROUP BY c)
SELECT strftime(s.c, '%Y-%m') AS cohort, s.n AS players,
       round(100.0 * count(DISTINCT b.player_id) FILTER (WHERE b.m = s.c + INTERVAL 1 MONTH) / s.n, 2) AS month_1_pct,
       round(100.0 * count(DISTINCT b.player_id) FILTER (WHERE b.m = s.c + INTERVAL 2 MONTH) / s.n, 2) AS month_2_pct,
       round(100.0 * count(DISTINCT b.player_id) FILTER (WHERE b.m = s.c + INTERVAL 3 MONTH) / s.n, 2) AS month_3_pct
FROM sizes s JOIN p ON p.c = s.c LEFT JOIN b ON b.player_id = p.player_id
WHERE s.c + INTERVAL 3 MONTH <= (SELECT max(date_trunc('month', placed_at)) FROM raw.bets)
GROUP BY s.c, s.n ORDER BY s.c
"""

MART = """CREATE SCHEMA IF NOT EXISTS marts;
CREATE OR REPLACE TABLE marts.daily_ggr AS
SELECT CAST(settled_at AS DATE) AS day, count(*) AS settled_bets, sum(stake - payout) AS ggr
FROM raw.bets WHERE status IN ('won', 'lost') GROUP BY 1"""


class Level4Test(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("pipelines", "notes", "sql", "data")
        self.src = src = helpers.make_source()
        helpers.add_players(src)
        self._saved = (level4._db, level4._pg_dims, level4._pg_daily, level3._db, sqlgrade._reference)
        level4._db = level3._db = lambda rep: helpers.FakeConn()
        level4._pg_dims = lambda conn: {
            "players": src.execute("SELECT count(*), count(DISTINCT player_id) FROM players").fetchall()[0],
            "games": src.execute("SELECT count(*), count(DISTINCT game_id) FROM games").fetchall()[0],
            "countries": dict(src.execute("SELECT country, count(*) FROM players GROUP BY 1").fetchall())}
        level4._pg_daily = lambda conn: {d: (n, float(g)) for d, n, g in src.execute(
            "SELECT strftime(settled_at, '%Y-%m-%d'), count(*), sum(stake - payout) FROM bets WHERE status IN ('won', 'lost') GROUP BY 1").fetchall()}
        sqlgrade._reference = lambda rep, ref: sqlgrade._run_duck(src, helpers.pg_to_duck(ref).replace("interval '6 days'", "INTERVAL 6 DAY"))
        for name in ("ingest_dims.py", "build_marts.py"):
            (ROOT / "pipelines" / name).write_text("# reference\n")
        self.load(["bets", "players", "games"])

    def tearDown(self):
        level4._db, level4._pg_dims, level4._pg_daily, level3._db, sqlgrade._reference = self._saved

    def load(self, tables, twice=False):
        wh = duckdb.connect(str(WH))
        wh.execute("CREATE SCHEMA IF NOT EXISTS raw")
        for t in tables:
            wh.register("src", helpers.arrow(self.src, f"SELECT * FROM {t}"))
            wh.execute(f"{'INSERT INTO' if twice else 'CREATE OR REPLACE TABLE'} raw.{t} {'' if twice else 'AS'} SELECT * FROM src")
            wh.unregister("src")
        wh.close()

    def warehouse(self, sql):
        wh = duckdb.connect(str(WH))
        wh.execute("SET TimeZone = 'UTC'")
        wh.execute(sql)
        wh.close()

    def test_dims(self):
        self.assertTrue(level4.dims_loaded({}).passed)
        self.load(["players"], twice=True)
        rep = level4.dims_loaded({})
        self.assertFalse(rep.passed)
        self.assertTrue(any("duplicates" in c["detail"] for c in rep.items if not c["ok"]))

    def test_rolling_average(self):
        f = ROOT / "sql" / "4.3_rolling.sql"
        f.write_text(ROLLING)
        rep = level4.rolling_ggr({})
        self.assertTrue(rep.passed, [c for c in rep.items if not c["ok"]])
        # The classic mistake: keep only 30 days first, so the first days of the window lose their history.
        f.write_text("""
            WITH daily AS (SELECT CAST(settled_at AS DATE) AS day, sum(stake - payout) AS ggr
                           FROM raw.bets WHERE status IN ('won', 'lost') GROUP BY 1),
            recent AS (SELECT * FROM daily WHERE day > (SELECT max(day) FROM daily) - INTERVAL 30 DAY)
            SELECT strftime(day, '%Y-%m-%d') AS day, round(ggr, 2) AS ggr,
                   round(avg(ggr) OVER (ORDER BY day RANGE BETWEEN INTERVAL 6 DAY PRECEDING AND CURRENT ROW), 2) AS ggr_7d_avg
            FROM recent ORDER BY day""")
        rep = level4.rolling_ggr({})
        self.assertFalse(rep.passed)
        self.assertIn("ggr_7d_avg", next(c["detail"] for c in rep.items if not c["ok"]))

    def test_cohorts(self):
        f = ROOT / "sql" / "4.4_cohorts.sql"
        f.write_text(COHORTS)
        rep = level4.cohorts({})
        self.assertTrue(rep.passed, [c for c in rep.items if not c["ok"]])
        f.write_text(COHORTS.replace("count(DISTINCT b.player_id)", "count(b.player_id)"))
        self.assertTrue(level4.cohorts({}).passed)  # the same here: b is already one row per player and month
        f.write_text(COHORTS.replace("SELECT DISTINCT player_id", "SELECT player_id").replace("count(DISTINCT b.player_id)", "count(b.player_id)"))
        self.assertFalse(level4.cohorts({}).passed)  # counting bets instead of players

    def test_incident_mart(self):
        self.assertFalse(level4.mart_built({}).passed)
        self.warehouse(MART)
        r1 = level4.mart_built({})
        self.assertTrue(r1.passed, [c for c in r1.items if not c["ok"]])
        mark = r1.extra["mark"]
        dash = ROOT / "sql" / "4.B_dashboard.sql"
        dash.write_text(ROLLING)  # correct numbers, but it still scans raw.bets
        rep = level4.dashboard_on_mart({"mark": mark})
        self.assertFalse(rep.passed)
        self.assertIn("raw.bets", rep.items[-1]["detail"])
        dash.write_text(ROLLING.replace("""WITH daily AS (SELECT CAST(settled_at AS DATE) AS day, sum(stake - payout) AS ggr
               FROM raw.bets WHERE status IN ('won', 'lost') GROUP BY 1)""", "WITH daily AS (SELECT day, ggr FROM marts.daily_ggr)"))
        rep = level4.dashboard_on_mart({"mark": mark})
        self.assertTrue(rep.passed, [c for c in rep.items if not c["ok"]])
        # Step 3: new settlements arrive; the mart must be rebuilt.
        r = level4.mart_fresh({"mark": mark})
        self.assertTrue(r.extra.get("no_harm"))
        self.src.execute("UPDATE bets SET status = 'won', payout = stake * 2, settled_at = TIMESTAMPTZ '2026-10-31 12:00:00+00', "
                         "updated_at = TIMESTAMPTZ '2026-10-31 12:00:00+00' WHERE status = 'open' AND bet_id % 3 = 0")
        self.load(["bets"])
        (ROOT / "notes" / "4.B-dashboard.md").write_text(" ".join(["word"] * 35))
        self.assertFalse(level4.mart_fresh({"mark": mark}).passed)  # stale mart
        self.warehouse(MART)
        rep = level4.mart_fresh({"mark": mark})
        self.assertTrue(rep.passed, [c for c in rep.items if not c["ok"]])


if __name__ == "__main__":
    unittest.main()
