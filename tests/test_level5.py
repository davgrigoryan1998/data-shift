"""Level 5 checks against a real dbt project, built exactly as the tasks describe and run with real dbt.

Needs dbt-duckdb. Set DATASHIFT_DBT to the dbt executable, or have `dbt` on PATH; otherwise these tests are skipped.
"""
import os
import shutil
import subprocess
import unittest
from pathlib import Path

import duckdb

from tests import helpers
from datashift.checks import level3, level5
from datashift.paths import ROOT

DBT_EXE = os.environ.get("DATASHIFT_DBT") or shutil.which("dbt")
WH = ROOT / "data" / "warehouse.duckdb"

PROJECT = """name: playline
version: "1.0.0"
profile: playline
model-paths: ["models"]
seed-paths: ["seeds"]
test-paths: ["tests"]
models:
  playline:
    staging:
      +materialized: view
    marts:
      +materialized: table
"""
PROFILES = """playline:
  target: dev
  outputs:
    dev:
      type: duckdb
      path: ../data/warehouse.duckdb
      threads: 4
"""
SOURCES = """version: 2
sources:
  - name: raw
    schema: raw
    tables:
      - name: bets
      - name: players
      - name: games
"""
STG_BETS = """select bet_id, player_id, game_id, cast(stake as decimal(10, 2)) as stake, cast(payout as decimal(10, 2)) as payout,
       lower(status) as status, placed_at, settled_at, updated_at
from {{ source('raw', 'bets') }}"""
STG_PLAYERS = "select player_id, username, country, signup_channel, registered_at from {{ source('raw', 'players') }}"
STG_PLAYERS_MAPPED = """select p.player_id, p.username, coalesce(c.country, p.country) as country, p.signup_channel, p.registered_at
from {{ source('raw', 'players') }} p
left join {{ ref('country_codes') }} c on c.code = p.country"""
STG_GAMES = "select game_id, name, category, min_stake from {{ source('raw', 'games') }}"
MODELS_YML = """version: 2
models:
  - name: stg_bets
    columns:
      - name: bet_id
        data_tests: [unique, not_null]
      - name: status
        data_tests:
          - accepted_values:
              arguments:
                values: ['won', 'lost', 'open', 'cancelled']
      - name: player_id
        data_tests:
          - relationships:
              arguments:
                to: ref('stg_players')
                field: player_id
  - name: stg_players
    columns:
      - name: player_id
        data_tests: [unique]
      - name: country
        data_tests:
          - accepted_values:
              arguments:
                values: ['Malta', 'Estonia', 'Finland', 'Ireland', 'Germany', 'Sweden', 'Spain', 'Brazil']
"""
# 5.B step 3: the same tests, plus an enforced contract on stg_players. The columns are listed in a different
# order from the SQL on purpose: dbt matches them by name.
MODELS_YML_CONTRACT = MODELS_YML.replace("""  - name: stg_players
    columns:
      - name: player_id
        data_tests: [unique]
      - name: country
        data_tests:""", """  - name: stg_players
    config:
      contract:
        enforced: true
      meta:
        owner: "Data team. Source: Sam, app team"
    columns:
      - name: player_id
        data_type: bigint
        data_tests: [unique]
      - name: username
        data_type: varchar
      - name: signup_channel
        data_type: varchar
      - name: registered_at
        data_type: timestamp with time zone
      - name: country
        data_type: varchar
        description: "Full English name of one of our 8 markets. The app team warns us two weeks before any change."
        data_tests:""")
SINGULAR = "select * from {{ ref('stg_bets') }} where status = 'won' and payout <= stake"
DIM_PLAYERS = "select player_id, username, country, signup_channel, registered_at from {{ ref('stg_players') }}"
DIM_GAMES = "select game_id, name, category, min_stake from {{ ref('stg_games') }}"
FCT_BETS = """select bet_id, player_id, game_id, stake, payout, status, placed_at, settled_at,
       case when status in ('won', 'lost') then stake - payout else 0 end as ggr
from {{ ref('stg_bets') }}"""
SEED = "code,country\nMT,Malta\nEE,Estonia\nFI,Finland\nIE,Ireland\nDE,Germany\nSE,Sweden\nES,Spain\nBR,Brazil\n"


@unittest.skipUnless(DBT_EXE, "dbt-duckdb is not installed (set DATASHIFT_DBT to the dbt executable)")
class Level5Test(unittest.TestCase):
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

    def write(self, rel, text):
        p = ROOT / "dbt" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def dbt(self, *args) -> subprocess.CompletedProcess:
        return subprocess.run([DBT_EXE, *args, "--no-use-colors"], cwd=ROOT / "dbt", capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=300)

    def failed(self, rep):
        return [(c["label"], c["detail"]) for c in rep.items if not c["ok"]]

    def test_the_whole_level(self):
        # 5.2: staging, as the task's files describe
        self.assertFalse(level5.first_project({}).passed)  # dbt hasn't run yet
        out = self.dbt("build")
        self.assertEqual(out.returncode, 0, out.stdout[-3000:])
        rep = level5.first_project({})
        self.assertTrue(rep.passed, self.failed(rep))

        # 5.3: tests (and a broken one is caught)
        self.write("models/staging/_models.yml", MODELS_YML)
        self.write("tests/won_bets_pay_more.sql", SINGULAR)
        out = self.dbt("build")
        self.assertEqual(out.returncode, 0, out.stdout[-3000:])
        rep = level5.tests_added({})
        self.assertTrue(rep.passed, self.failed(rep))
        self.write("models/staging/_models.yml", MODELS_YML.replace("'cancelled'", "'canceled'"))
        self.dbt("build")
        rep = level5.tests_added({})
        self.assertFalse(rep.passed)
        self.assertIn("accepted_values", rep.items[-1]["detail"])
        self.write("models/staging/_models.yml", MODELS_YML)

        # 5.4: the star (and a fan-out is caught)
        self.write("models/marts/dim_players.sql", DIM_PLAYERS)
        self.write("models/marts/dim_games.sql", DIM_GAMES)
        self.write("models/marts/fct_bets.sql", FCT_BETS)
        out = self.dbt("build")
        self.assertEqual(out.returncode, 0, out.stdout[-3000:])
        rep = level5.star_schema({})
        self.assertTrue(rep.passed, self.failed(rep))
        self.write("models/marts/fct_bets.sql", FCT_BETS + "\ncross join (select 1 union all select 2) dup")
        self.dbt("build")
        self.assertTrue(any("grain" in label for label, _ in self.failed(level5.star_schema({}))))
        self.write("models/marts/fct_bets.sql", FCT_BETS)
        self.dbt("build")

        # 5.B: the app saves country codes; the test catches it; a seed fixes it in staging
        self.src.execute("INSERT INTO players SELECT 900 + i, 'new' || i, 'new' || i || '@x.com', CASE WHEN i % 2 = 0 THEN 'MT' ELSE 'DE' END, "
                         "'organic', TIMESTAMPTZ '2026-11-01 00:00:00+00', TIMESTAMPTZ '2026-11-01 00:00:00+00' FROM range(1, 41) t(i)")
        self.load()
        self.dbt("build")
        r1 = level5.incident_alarm({})
        self.assertTrue(r1.passed, self.failed(r1))
        mark = r1.extra["mark"]
        r = level5.incident_mapping({"mark": mark})
        self.assertFalse(r.passed)
        self.write("seeds/country_codes.csv", SEED)
        self.write("models/staging/stg_players.sql", STG_PLAYERS_MAPPED)
        out = self.dbt("build")
        self.assertEqual(out.returncode, 0, out.stdout[-3000:])
        rep = level5.incident_mapping({"mark": mark})
        self.assertTrue(rep.passed, self.failed(rep))

        # 5.B step 3: an enforced contract on stg_players
        self.assertFalse(level5.contract_enforced({}).passed)  # no contract yet
        self.write("models/staging/_models.yml", MODELS_YML_CONTRACT)
        out = self.dbt("build")
        self.assertEqual(out.returncode, 0, out.stdout[-3000:])
        rep = level5.contract_enforced({})
        self.assertTrue(rep.passed, self.failed(rep))
        # A renamed column breaks the promise: dbt refuses to build, and the check sees it.
        self.write("models/staging/stg_players.sql", STG_PLAYERS_MAPPED.replace("as country,", "as country_name,"))
        out = self.dbt("build")
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("contract", out.stdout)
        self.assertFalse(level5.contract_enforced({}).passed)


if __name__ == "__main__":
    unittest.main()
