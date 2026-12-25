"""Level 7 checks: the volume query graded against the source, and the dbt tasks with real dbt.

The dbt part needs dbt-duckdb (DATASHIFT_DBT or `dbt` on PATH), like the Level 5 test; otherwise it's skipped.
"""
import re
import unittest

import duckdb

from tests import helpers, test_level5 as l5
from tests.helpers import DBT_EXE, blocks, failed
from datashift.checks import level7, sqlgrade
from datashift.content import MISSIONS
from datashift.paths import ROOT

WH = ROOT / "data" / "warehouse.duckdb"

# The guide gives the window. The rest of the query is the player's part.
VOLUME = f"""
WITH daily AS (SELECT CAST(placed_at AS DATE) AS day, count(*) AS bets FROM raw.bets GROUP BY day),
averages AS (SELECT day, bets, {blocks("7.3", "sql")[1].strip()} AS prev FROM daily)
SELECT strftime(day, '%Y-%m-%d') AS day, bets, round(prev, 2) AS avg_prev_7, coalesce(bets < 0.5 * prev, false) AS is_drop
FROM averages WHERE day > (SELECT max(day) FROM daily) - 30 ORDER BY day
"""

# The dbt project as Level 5 leaves it, and then what the guides of Level 7 add.
PROJECT = {
    "dbt_project.yml": l5.PROJECT_MARTS, "profiles.yml": l5.PROFILES, "seeds/country_codes.csv": l5.SEED,
    "models/staging/_sources.yml": l5.SOURCES, "models/staging/_models.yml": l5.MODELS_YML_CONTRACT.replace("integer", "bigint"),
    "models/staging/stg_bets.sql": l5.STG_BETS, **l5.HISTORY_FILES, "models/staging/stg_players.sql": l5.STG_PLAYERS_MAPPED,
    "models/staging/stg_games.sql": l5.STG_GAMES, "tests/won_bets_pay_more.sql": l5.SINGULAR,
    "models/marts/_models.yml": l5.MARTS_TESTS, "models/marts/dim_players.sql": l5.DIM_PLAYERS,
    "models/marts/dim_games.sql": l5.DIM_GAMES, "models/marts/fct_bets.sql": l5.FCT_BETS}
SOURCES_FRESH = blocks("7.2", "yaml")[0]
PROJECT_STORE = l5.PROJECT_MARTS + "\n" + blocks("7.4", "yaml")[0]
SUSPICIOUS, STORED_ROWS = blocks("7.4", "sql")
SETTLED_AFTER = blocks("7.B", "sql", phase=1)[0]
ONLY_VALID, QUARANTINE_WARN, COUNT_ALL = blocks("7.B", "sql", phase=2)
QUARANTINE = re.search(r"```sql\n(.*?)```", MISSIONS["7.B"]["hints"][0]["text"], re.S).group(1)
FCT_CLEAN = l5.FCT_BETS + "\n" + ONLY_VALID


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
class Level7DbtTest(helpers.DbtProject, unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("data")
        self.src = src = helpers.make_source(3000)
        helpers.add_players(src, 900)
        load_wh(src, ["bets", "players", "games"])
        for rel, text in PROJECT.items():
            self.write(rel, text)

    def test_freshness(self):
        self.build()
        self.assertFalse(level7.freshness({}).passed)  # no _loads source yet
        self.write("models/staging/_sources.yml", SOURCES_FRESH)
        out = self.dbt("source", "freshness")
        self.assertEqual(out.returncode, 0, out.stdout[-2000:])
        self.shows(blocks("7.2")[2], out)
        self.passes(level7.freshness({}))
        # Step 4: a limit of one minute, and a load that's two minutes old.
        two_hours = "warn_after: {count: 2, period: hour}"
        self.assertIn(two_hours, SOURCES_FRESH)
        self.write("models/staging/_sources.yml", SOURCES_FRESH.replace(two_hours, "warn_after: {count: 1, period: minute}"))
        with duckdb.connect(str(WH)) as con:
            con.execute("UPDATE raw._loads SET loaded_at = now() - INTERVAL 2 MINUTE")
        self.assertIn("WARN freshness of raw._loads", self.dbt("source", "freshness").stdout)
        self.write("models/staging/_sources.yml", SOURCES_FRESH)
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
        self.shows(next(b for b in blocks("7.4") if "WARN 3" in b), self.build())
        self.passes(level7.severity({}))
        self.assertEqual(len(self.ask(STORED_ROWS)), 3)

        # 7.B step 1: the clock bug. The error test on stg_bets fails, and dbt skips fct_bets.
        self.src.execute("UPDATE bets SET status = 'lost', settled_at = placed_at - INTERVAL 3 HOUR "
                         "WHERE bet_id IN (SELECT bet_id FROM bets WHERE status = 'open' ORDER BY bet_id LIMIT 25)")
        load_wh(self.src, ["bets"])
        self.assertFalse(level7.incident_stopped({}).passed)  # no test catches it yet
        self.write("tests/settled_after_placed.sql", SETTLED_AFTER)
        out = self.dbt("build").stdout
        for shown in ("FAIL 25 settled_after_placed", "SKIP relation main.fct_bets"):
            self.assertIn(shown, out)
        rep = level7.incident_stopped({})
        self.passes(rep)
        mark = rep.extra["mark"]
        self.assertEqual(mark["invalid"], 25)

        # Step 2: quarantine. A filter that also drops open bets is caught ("nothing was lost").
        self.write("models/marts/bets_quarantine.sql", QUARANTINE)
        self.write("models/marts/fct_bets.sql", l5.FCT_BETS + "\nwhere settled_at >= placed_at")
        self.write("tests/settled_after_placed.sql", SETTLED_AFTER.replace("ref('stg_bets')", "ref('fct_bets')"))
        self.write("tests/quarantine_is_empty.sql", QUARANTINE_WARN)
        self.build()
        everything, good, bad = self.ask(COUNT_ALL)[0]   # the guide's query shows the mistake
        self.assertLess(good + bad, everything)
        rep = level7.incident_quarantined({"mark": mark})
        self.assertIn("Nothing was lost: fct_bets + quarantine = stg_bets", [label for label, _ in failed(rep)])
        self.write("models/marts/fct_bets.sql", FCT_CLEAN)
        self.assertIn("WARN 25 quarantine_is_empty", self.build().stdout)
        everything, good, bad = self.ask(COUNT_ALL)[0]
        self.assertEqual((good + bad, bad), (everything, 25))
        self.passes(level7.incident_quarantined({"mark": mark}))


if __name__ == "__main__":
    unittest.main()
