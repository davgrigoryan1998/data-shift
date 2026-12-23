"""Level 5 checks against a real dbt project, built exactly as the tasks describe and run with real dbt.

Needs dbt-duckdb. Set DATASHIFT_DBT to the dbt executable, or have `dbt` on PATH; otherwise these tests are skipped.
"""
import re
import unittest

import duckdb

from tests import helpers
from tests.helpers import DBT_EXE, blocks, failed
from datashift.checks import level3, level5
from datashift.content import MISSIONS
from datashift.paths import ROOT

WH = ROOT / "data" / "warehouse.duckdb"

# The guides' own files, word for word. What they leave to the player ("Your turn") is filled in here.
PROJECT, PROFILES, SOURCES = blocks("5.2", "yaml")
STG_BETS = blocks("5.2", "sql")[0]
STG_PLAYERS = "select player_id, username, country, signup_channel, registered_at from {{ source('raw', 'players') }}"
STG_GAMES = "select game_id, name, category, min_stake from {{ source('raw', 'games') }}"
STG_TESTS = "".join(blocks("5.3", "yaml")) + """
  - name: stg_players
    columns:
      - name: player_id
        data_tests:
          - unique
"""
SETTLED_SINGULAR = blocks("5.3", "sql")[0]
SINGULAR = "select * from {{ ref('stg_bets') }} where status = 'won' and payout <= stake"
MARTS_CONFIG, MARTS_TESTS = blocks("5.4", "yaml")
PROJECT_MARTS = PROJECT.replace(PROJECT[PROJECT.index("models:\n"):], MARTS_CONFIG)
DIM_PLAYERS, GGR, STAR = blocks("5.4", "sql")
DIM_GAMES = "select game_id, name, category, min_stake from {{ ref('stg_games') }}"
FCT_BETS = f"select bet_id, player_id, game_id, stake, payout, status, placed_at, settled_at,\n{GGR}from {{{{ ref('stg_bets') }}}}"
MARTS_TESTS += """      - name: game_id
        data_tests:
          - relationships:
              arguments:
                to: ref('dim_games')
                field: game_id

  - name: dim_games
    columns:
      - name: game_id
        data_tests:
          - unique
"""
COUNTRY_TEST = """      - name: country
        data_tests:
          - accepted_values:
              arguments:
                values: ['Malta', 'Estonia', 'Finland', 'Ireland', 'Germany', 'Sweden', 'Spain', 'Brazil']
"""
MODELS_YML = STG_TESTS + COUNTRY_TEST   # after 5.B step 1
SEED = blocks("5.B", phase=2)[0]
STG_PLAYERS_MAPPED = re.search(r"```sql\n(.*?)```", MISSIONS["5.B"]["hints"][0]["text"], re.S).group(1)
CONTRACT = blocks("5.B", "yaml", phase=3)[0]
MODELS_YML_CONTRACT = STG_TESTS[:STG_TESTS.index("  - name: stg_players")] + CONTRACT


@unittest.skipUnless(DBT_EXE, "dbt-duckdb is not installed (set DATASHIFT_DBT to the dbt executable)")
class Level5Test(helpers.DbtProject, unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("data")
        self.src = src = helpers.make_source(5000)
        helpers.add_players(src, 900)
        src.execute("UPDATE players SET country = CASE player_id % 3 WHEN 0 THEN 'Malta' WHEN 1 THEN 'Estonia' ELSE 'Brazil' END")
        self._saved = (level3._db, level5._db, level5._pg_countries)
        level3._db = level5._db = lambda rep: helpers.FakeConn()
        level5._pg_countries = lambda conn: dict(src.execute("SELECT country, count(*) FROM players GROUP BY 1").fetchall())
        self.load()
        self.write("dbt_project.yml", PROJECT)
        self.write("profiles.yml", PROFILES)
        self.write("models/staging/_sources.yml", SOURCES)
        self.write("models/staging/stg_bets.sql", STG_BETS)
        self.write("models/staging/stg_players.sql", STG_PLAYERS)
        self.write("models/staging/stg_games.sql", STG_GAMES)

    def tearDown(self):
        level3._db, level5._db, level5._pg_countries = self._saved

    def load(self):
        wh = duckdb.connect(str(WH))
        wh.execute("CREATE SCHEMA IF NOT EXISTS raw")
        for t in ("bets", "players", "games"):
            wh.register("src", helpers.arrow(self.src, f"SELECT * FROM {t}"))
            wh.execute(f"CREATE OR REPLACE TABLE raw.{t} AS SELECT * FROM src")
            wh.unregister("src")
        wh.close()

    def test_the_whole_level(self):
        # 5.2: staging, as the task's files describe
        self.assertFalse(level5.first_project({}).passed)  # dbt hasn't run yet
        out = self.build()
        self.assertNotIn("[WARNING]", out.stdout)   # nothing that would worry a beginner
        self.shows(blocks("5.2")[-2], out)
        rep = level5.first_project({})
        self.passes(rep)
        self.assertTrue(self.ask(blocks("5.2", "sql")[1]))

        # 5.3: tests (and a broken one is caught)
        self.write("models/staging/_models.yml", STG_TESTS)
        self.write("tests/settled_bets_have_a_time.sql", SETTLED_SINGULAR)   # the guide's example works too
        self.assertEqual(self.dbt("build").returncode, 0)
        (ROOT / "dbt/tests/settled_bets_have_a_time.sql").unlink()
        self.write("tests/won_bets_pay_more.sql", SINGULAR)
        out = self.build()
        good, broken = [b for b in blocks("5.3") if "Done. PASS" in b]
        self.shows(good, out)
        rep = level5.tests_added({})
        self.passes(rep)
        self.write("models/staging/_models.yml", STG_TESTS.replace("'cancelled'", "'canceled'"))
        self.shows(broken, self.dbt("test"))
        rep = level5.tests_added({})
        self.assertFalse(rep.passed)
        self.assertIn("accepted_values", rep.items[-1]["detail"])
        self.write("models/staging/_models.yml", STG_TESTS)

        # 5.4: the star (and a fan-out is caught)
        self.write("dbt_project.yml", PROJECT_MARTS)
        self.write("models/marts/_models.yml", MARTS_TESTS)
        self.write("models/marts/dim_players.sql", DIM_PLAYERS)
        self.write("models/marts/dim_games.sql", DIM_GAMES)
        self.write("models/marts/fct_bets.sql", FCT_BETS)
        out = self.build()
        for table in ("dim_players", "dim_games", "fct_bets"):
            self.assertIn(f"OK created sql table model main.{table} ", out.stdout)
        self.assertTrue(self.ask(STAR))
        docs = next(b for b in blocks("5.4") if "docs" in b).splitlines()[1]
        self.assertEqual(self.dbt(*docs.split()[1:]).returncode, 0)
        self.assertIn("fct_bets", (ROOT / "dbt/target/static_index.html").read_text(encoding="utf-8"))
        rep = level5.star_schema({})   # also after `dbt docs generate`, which writes its own results
        self.passes(rep)
        self.write("models/marts/fct_bets.sql", FCT_BETS + "\ncross join (select 1 union all select 2) dup")
        self.dbt("build")
        self.assertTrue(any("grain" in label for label, _ in failed(level5.star_schema({}))))
        self.write("models/marts/fct_bets.sql", FCT_BETS)
        self.dbt("build")

        # 5.B: the app saves country codes; the test catches it; a seed fixes it in staging
        self.src.execute("INSERT INTO players SELECT 900 + i, 'new' || i, 'new' || i || '@x.com', CASE WHEN i % 2 = 0 THEN 'MT' ELSE 'DE' END, "
                         "'organic', TIMESTAMPTZ '2026-11-01 00:00:00+00', TIMESTAMPTZ '2026-11-01 00:00:00+00' FROM range(1, 41) t(i)")
        self.load()
        self.write("models/staging/_models.yml", MODELS_YML)
        out = self.dbt("build").stdout
        for shown in ("FAIL 2 accepted_values_stg_players_country__", "SKIP relation main.dim_players"):   # MT and DE
            self.assertIn(shown, out)
        r1 = level5.incident_alarm({})
        self.passes(r1)
        mark = r1.extra["mark"]
        r = level5.incident_mapping({"mark": mark})
        self.assertFalse(r.passed)
        self.write("seeds/country_codes.csv", SEED)
        self.write("models/staging/stg_players.sql", STG_PLAYERS_MAPPED)
        out = self.build()
        self.assertEqual({r[0] for r in self.ask(blocks("5.B", "sql", phase=2)[0])}, {"Malta", "Estonia", "Brazil", "Germany"})
        rep = level5.incident_mapping({"mark": mark})
        self.passes(rep)

        # 5.B step 3: an enforced contract on stg_players
        self.assertFalse(level5.contract_enforced({}).passed)  # no contract yet
        self.write("models/staging/_models.yml", MODELS_YML_CONTRACT)
        out = self.dbt("build").stdout   # here player_id is a BIGINT, so dbt shows the table from the guide
        self.assertRegex(out, r"\| player_id +\| BIGINT +\| INTEGER +\| data type mismatch \|")
        self.write("models/staging/_models.yml", MODELS_YML_CONTRACT.replace("data_type: integer", "data_type: bigint"))
        out = self.build()
        rep = level5.contract_enforced({})
        self.passes(rep)
        # A renamed column breaks the promise: dbt refuses to build, and the check sees it.
        self.write("models/staging/stg_players.sql", STG_PLAYERS_MAPPED.replace("as country,", "as country_name,"))
        out = self.dbt("build")
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("missing in definition", out.stdout)
        self.assertFalse(level5.contract_enforced({}).passed)


if __name__ == "__main__":
    unittest.main()
