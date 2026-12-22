"""Level 7 checks: the volume query graded against the source, and the dbt tasks with real dbt.

The dbt part needs dbt-duckdb (DATASHIFT_DBT or `dbt` on PATH), like the Level 5 test; otherwise it's skipped.
"""
import subprocess
import unittest

import duckdb

from tests import helpers
from tests.test_level5 import (DBT_EXE, DIM_GAMES, DIM_PLAYERS, FCT_BETS, MODELS_YML, PROFILES, PROJECT, SOURCES,
                               STG_BETS, STG_GAMES, STG_PLAYERS)
from datashift.checks import level7, sqlgrade
from datashift.paths import ROOT

WH = ROOT / "data" / "warehouse.duckdb"

VOLUME = """
WITH daily AS (SELECT CAST(placed_at AS DATE) AS d, count(*) AS bets FROM raw.bets GROUP BY 1),
w AS (SELECT d, bets, avg(bets) OVER (ORDER BY d RANGE BETWEEN INTERVAL 7 DAY PRECEDING AND INTERVAL 1 DAY PRECEDING) AS prev
      FROM daily)
SELECT strftime(d, '%Y-%m-%d') AS day, bets, round(prev, 2) AS avg_prev_7, coalesce(bets < 0.5 * prev, false) AS is_drop
FROM w WHERE d > (SELECT max(d) FROM daily) - 30 ORDER BY d
"""

SOURCES_FRESH = SOURCES + """      - name: _loads
        loaded_at_field: loaded_at
        freshness:
          warn_after: {count: 2, period: hour}
          error_after: {count: 6, period: hour}
"""
PROJECT_STORE = PROJECT + """data_tests:
  +store_failures: true
"""
SUSPICIOUS = """{{ config(severity='warn') }}
select bet_id, player_id, stake, payout, settled_at
from {{ ref('stg_bets') }}
where status = 'won' and payout > 20 * stake"""
SETTLED_AFTER = "select bet_id, placed_at, settled_at from {{ ref('MODEL') }} where settled_at < placed_at"
QUARANTINE = "select *, 'settled before placed' as reason from {{ ref('stg_bets') }} where settled_at < placed_at"
QUARANTINE_WARN = "{{ config(severity='warn') }}\nselect * from {{ ref('bets_quarantine') }}"
FCT_CLEAN = FCT_BETS + "\nwhere settled_at is null or settled_at >= placed_at"


def load_wh(src, tables, loads_age_hours=0):
    wh = duckdb.connect(str(WH))
    wh.execute("SET TimeZone = 'UTC'")
    wh.execute("CREATE SCHEMA IF NOT EXISTS raw")
    for t in tables:
        wh.register("src", helpers.arrow(src, f"SELECT * FROM {t}"))
        wh.execute(f"CREATE OR REPLACE TABLE raw.{t} AS SELECT * FROM src")
        wh.unregister("src")
    wh.execute("CREATE OR REPLACE TABLE raw._loads AS SELECT 'b1' AS batch_id, 'incremental' AS mode, 10 AS rows_loaded, "
               f"now() AS watermark, now() - INTERVAL {int(loads_age_hours)} HOUR AS loaded_at")
    wh.close()


class VolumeTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("sql", "data")
        self.src = src = helpers.make_source()
        last = src.execute("SELECT max(CAST(placed_at AS DATE)) FROM bets").fetchall()[0][0]
        # The fake source has the same number of bets every day. Real days differ, so thin some out.
        src.execute("DELETE FROM bets WHERE bet_id % 11 < extract(day FROM placed_at) % 4")
        # An outage: one day with no bets at all, and a day with a big drop, both in the last 30 days.
        src.execute(f"DELETE FROM bets WHERE CAST(placed_at AS DATE) = DATE '{last}' - 12")
        src.execute(f"DELETE FROM bets WHERE CAST(placed_at AS DATE) = DATE '{last}' - 5 AND bet_id % 5 <> 0")
        self._saved = sqlgrade._reference
        sqlgrade._reference = lambda rep, ref: sqlgrade._run_duck(src, helpers.pg_to_duck(ref))
        load_wh(src, ["bets"])

    def tearDown(self):
        sqlgrade._reference = self._saved

    def test_volume_query(self):
        f = ROOT / "sql" / "7.3_volume.sql"
        f.write_text(VOLUME)
        rep = level7.volume({})
        self.assertTrue(rep.passed, [c for c in rep.items if not c["ok"]])
        con = sqlgrade.open_warehouse()
        flagged = [r[0] for r in con.execute(VOLUME).fetchall() if r[3]]
        con.close()
        self.assertTrue(flagged)  # the drop day is caught
        # ROWS reaches past the missing day, and CURRENT ROW counts the day in its own baseline: both are wrong.
        f.write_text(VOLUME.replace("RANGE BETWEEN INTERVAL 7 DAY PRECEDING AND INTERVAL 1 DAY PRECEDING",
                                    "ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING"))
        self.assertFalse(level7.volume({}).passed)
        f.write_text(VOLUME.replace("INTERVAL 1 DAY PRECEDING", "CURRENT ROW"))
        self.assertFalse(level7.volume({}).passed)


@unittest.skipUnless(DBT_EXE, "dbt-duckdb is not installed (set DATASHIFT_DBT to the dbt executable)")
class Level7DbtTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("data")
        self.src = src = helpers.make_source(3000)
        helpers.add_players(src, 900)
        load_wh(src, ["bets", "players", "games"])
        for rel, text in {"dbt_project.yml": PROJECT, "profiles.yml": PROFILES, "models/staging/_sources.yml": SOURCES,
                          "models/staging/stg_bets.sql": STG_BETS, "models/staging/stg_players.sql": STG_PLAYERS,
                          "models/staging/stg_games.sql": STG_GAMES, "models/staging/_models.yml": MODELS_YML,
                          "models/marts/fct_bets.sql": FCT_BETS, "models/marts/dim_players.sql": DIM_PLAYERS,
                          "models/marts/dim_games.sql": DIM_GAMES}.items():
            self.write(rel, text)

    def write(self, rel, text):
        p = ROOT / "dbt" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def dbt(self, *args) -> subprocess.CompletedProcess:
        return subprocess.run([DBT_EXE, *args, "--no-use-colors"], cwd=ROOT / "dbt", capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=300)

    def failed(self, rep):
        return [(c["label"], c["detail"]) for c in rep.items if not c["ok"]]

    def test_freshness(self):
        self.dbt("build")
        self.assertFalse(level7.freshness({}).passed)  # no _loads source yet
        self.write("models/staging/_sources.yml", SOURCES_FRESH)
        out = self.dbt("source", "freshness")
        self.assertEqual(out.returncode, 0, out.stdout[-2000:])
        rep = level7.freshness({})
        self.assertTrue(rep.passed, self.failed(rep))
        load_wh(self.src, [], loads_age_hours=8)  # the pipeline stopped 8 hours ago
        self.dbt("source", "freshness")
        rep = level7.freshness({})
        self.assertFalse(rep.passed)
        self.assertIn("ERROR", rep.items[-1]["detail"])

    def test_severity_then_the_incident(self):
        # 7.4: three jackpots; a warn test reports them, the build goes on, and the rows are stored.
        self.write("dbt_project.yml", PROJECT_STORE)
        self.write("tests/suspicious_payouts.sql", SUSPICIOUS)
        self.src.execute("UPDATE bets SET status = 'won', payout = stake * 60, settled_at = placed_at + INTERVAL 1 HOUR "
                         "WHERE bet_id IN (SELECT bet_id FROM bets WHERE status = 'open' ORDER BY bet_id LIMIT 3)")
        load_wh(self.src, ["bets"])
        out = self.dbt("build")
        self.assertEqual(out.returncode, 0, out.stdout[-3000:])
        rep = level7.severity({})
        self.assertTrue(rep.passed, self.failed(rep))

        # 7.B step 1: the clock bug. The error test on stg_bets fails, and dbt skips fct_bets.
        self.src.execute("UPDATE bets SET status = 'lost', settled_at = placed_at - INTERVAL 3 HOUR "
                         "WHERE bet_id IN (SELECT bet_id FROM bets WHERE status = 'open' ORDER BY bet_id LIMIT 25)")
        load_wh(self.src, ["bets"])
        self.assertFalse(level7.incident_stopped({}).passed)  # no test catches it yet
        self.write("tests/settled_after_placed.sql", SETTLED_AFTER.replace("MODEL", "stg_bets"))
        out = self.dbt("build")
        self.assertNotEqual(out.returncode, 0)
        rep = level7.incident_stopped({})
        self.assertTrue(rep.passed, self.failed(rep))
        mark = rep.extra["mark"]
        self.assertEqual(mark["invalid"], 25)

        # Step 2: quarantine. A filter that also drops open bets is caught ("nothing was lost").
        self.write("models/marts/bets_quarantine.sql", QUARANTINE)
        self.write("models/marts/fct_bets.sql", FCT_BETS + "\nwhere settled_at >= placed_at")
        self.write("tests/settled_after_placed.sql", SETTLED_AFTER.replace("MODEL", "fct_bets"))
        self.write("tests/quarantine_is_empty.sql", QUARANTINE_WARN)
        out = self.dbt("build")
        self.assertEqual(out.returncode, 0, out.stdout[-3000:])
        rep = level7.incident_quarantined({"mark": mark})
        self.assertIn("Nothing was lost: fct_bets + quarantine = stg_bets", [label for label, _ in self.failed(rep)])
        self.write("models/marts/fct_bets.sql", FCT_CLEAN)
        out = self.dbt("build")
        self.assertEqual(out.returncode, 0, out.stdout[-3000:])
        rep = level7.incident_quarantined({"mark": mark})
        self.assertTrue(rep.passed, self.failed(rep))


if __name__ == "__main__":
    unittest.main()
