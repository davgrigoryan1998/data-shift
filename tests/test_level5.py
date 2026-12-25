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
# 5.H: the memory of the warehouse
STG_PLAYERS_DATED = STG_PLAYERS.replace("registered_at", "registered_at, updated_at")
SNAPSHOT = blocks("5.H", "yaml")[0]
REPORT, VERSIONS, DIM_HISTORY, MONTH, MONTHS_MATCH, REPORT_AGAIN = blocks("5.H", "sql")
JOIN = re.search(r"```sql\n(.*?)```", MISSIONS["5.H"]["hints"][0]["text"], re.S).group(1)
MART = f"select\n    {MONTH.strip()},\n    p.country,\n    count(*) as bets,\n    sum(f.stake) as staked\n{JOIN}"
HISTORY_FILES = {"models/staging/stg_players.sql": STG_PLAYERS_DATED, "snapshots/players_history.yml": SNAPSHOT, "models/marts/dim_players_history.sql": DIM_HISTORY,
                 "models/marts/mart_country_month.sql": MART, "tests/country_months_match.sql": MONTHS_MATCH}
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

    def move(self, *ids: int, to: str = "Spain") -> None:
        """What `app_activity --moves` does: a new country, and a time after everything else. One player bets at the very moment of the move."""
        at = "(SELECT greatest((SELECT max(updated_at) FROM players), max(updated_at), max(placed_at)) + INTERVAL 1 HOUR FROM bets)"
        self.src.execute(f"UPDATE players SET country = '{to}', updated_at = {at} WHERE player_id IN {(*ids, 0)}")
        self.src.execute(f"INSERT INTO bets SELECT (SELECT max(bet_id) + 1 FROM bets), player_id, 1, 10, 0, 'open', updated_at, NULL, updated_at FROM players WHERE player_id = {ids[0]}")
        self.load()

    def fake(self, name: str, model: str) -> None:
        """Another version of a model, without a build: what a player's mistake would leave in the warehouse."""
        with duckdb.connect(str(WH)) as con:
            con.execute(f"CREATE OR REPLACE TABLE main.{name} AS " + re.sub(r"\{\{ ref\('(\w+)'\) \}\}", r"main.\1", model))

    def says(self, label: str, words: str) -> None:
        self.assertIn((True, True), [(label in got, words in detail) for got, detail in failed(level5.history_kept({}))], failed(level5.history_kept({})))

    def test_the_history_of_the_players(self):
        self.src.execute("UPDATE players SET updated_at = registered_at + to_days(CAST(player_id * 7 % 60 AS INTEGER))")   # most profiles change once after the sign-up
        self.src.execute("DELETE FROM bets USING players p WHERE p.player_id = bets.player_id AND placed_at < registered_at")
        self.load()
        for rel, text in {"dbt_project.yml": PROJECT_MARTS, "models/staging/_models.yml": STG_TESTS, "models/marts/_models.yml": MARTS_TESTS, "models/marts/dim_players.sql": DIM_PLAYERS,
                          "models/marts/dim_games.sql": DIM_GAMES, "models/marts/fct_bets.sql": FCT_BETS}.items():
            self.write(rel, text)
        self.build()
        self.says("A snapshot `players_history`", "Create dbt/snapshots/players_history.yml")
        before = self.ask(REPORT)

        # Step 2: the snapshot needs the time of the change. Without the column, dbt says so.
        self.write("snapshots/players_history.yml", SNAPSHOT)
        self.assertIn("updated_at", self.dbt("build").stdout)
        self.write("models/staging/stg_players.sql", STG_PLAYERS_DATED)
        self.assertRegex(self.build().stdout, r"OK snapshotted main\.players_history \.+ \[OK 900 in ")
        self.says("The models `dim_players_history` and `mart_country_month`", "Write them in dbt/models/marts")

        # Step 3: the report changes, and the history knows why.
        movers = range(3, 93, 3)      # from Malta
        self.move(*movers)
        self.assertRegex(self.build().stdout, r"OK snapshotted main\.players_history \.+ \[OK 30 in ")
        after = self.ask(REPORT)
        self.assertLess(dict((c, n) for c, n, _ in after)["Malta"], dict((c, n) for c, n, _ in before)["Malta"] - 30)
        versions = self.ask(VERSIONS)
        self.assertEqual([(pid, country, end is None) for pid, country, _, end in versions], [(3, "Malta", False), (3, "Spain", True), (6, "Malta", False), (6, "Spain", True)])
        self.assertEqual(versions[0][3], versions[1][2])

        # Steps 4 to 6. First with dbt's own dates: the join loses bets, and the test from the guide sees it.
        for rel, text in HISTORY_FILES.items():
            self.write(rel, text)
        self.write("models/marts/dim_players_history.sql", DIM_HISTORY.replace("timestamptz '2000-01-01'", "dbt_valid_from"))
        self.assertIn("FAIL 1 country_months_match", self.dbt("build").stdout)
        self.says("The last dbt command passed", "country_months_match")
        self.says("Every bet belongs to exactly one version", "belong to no version")
        self.says("The report uses the country of the time", "bets are missing")
        self.write("models/marts/dim_players_history.sql", DIM_HISTORY)
        self.shows(next(b for b in blocks("5.H") if "PASS country_months_match" in b).replace("5150", "930").replace("OK 200", "OK "), self.build())
        again = {c: (n, s) for c, n, s in self.ask(REPORT_AGAIN)}
        old = {c: (n, s) for c, n, s in before}
        self.assertEqual(again.pop("Spain"), (1, 10))        # the bet at the moment of the move is the first one in Spain
        self.assertEqual(again, old)
        self.passes(level5.history_kept({}))

        # Without a bet after the move, a join without an end looks right, also for dbt's test. The game tries more bets.
        self.src.execute("DELETE FROM bets WHERE bet_id = (SELECT max(bet_id) FROM bets)")
        self.load()
        no_end, own_name = MART.replace("\n    and f.placed_at < p.valid_to", ""), re.sub(r"\bf\.", "fct_bets.", MART.replace("}} f\n", "}}\n"))
        self.write("models/marts/mart_country_month.sql", no_end)
        self.assertIn("PASS country_months_match", self.build().stdout)
        self.assertEqual(len(failed(level5.history_kept({}))), 1)
        self.says("It stays right when these players bet again", "bets too many, counted for two versions of a player")
        self.write("models/marts/mart_country_month.sql", MART.replace("f.placed_at < p", "f.placed_at <= p"))
        self.build()
        self.says("It stays right when these players bet again", "bets too many, counted for two versions of a player")
        for good in ("with report as (\n" + own_name + "\n)\n-- the end\nselect * from report  -- all of it", MART):      # other ways to write it are fine
            self.write("models/marts/mart_country_month.sql", good)
            self.build()
            self.passes(level5.history_kept({}))
            self.assertIn("It stays right when these players bet again in their new country", [c["label"] for c in level5.history_kept({}).items])   # it was tried
        self.src.execute("INSERT INTO bets SELECT (SELECT max(bet_id) + 1 FROM bets), player_id, 1, 10, 0, 'open', updated_at, NULL, updated_at FROM players WHERE player_id = 3")
        self.load()
        self.build()

        # Mistakes that a build doesn't always notice.
        for wrong, words in ((MART.replace("dim_players_history", "dim_players").replace("and f.placed_at >= p.valid_from\n    and f.placed_at < p.valid_to", ""), "the country of today"),
                             (MART.replace("and f.placed_at >= p.valid_from\n    and f.placed_at < p.valid_to", "and p.is_current"), "the country of today"),
                             (MART.replace("and f.placed_at >= p.valid_from\n    and f.placed_at < p.valid_to", ""), "bets too many"),
                             (MART.replace("where f.status <> 'cancelled'", ""), "Cancelled bets are in it"),
                             (MART.replace("f.placed_at at time zone", "f.settled_at at time zone"), "in another month"),
                             (MART.replace("f.placed_at < p.valid_to", "f.placed_at <= p.valid_to"), "1 bet too many"),
                             (MART.replace("f.placed_at >=", "f.placed_at + interval 365 day >=").replace("f.placed_at <", "f.placed_at + interval 365 day <"), "For example ")):
            self.assertNotEqual(wrong, MART)
            self.fake("mart_country_month", wrong)
            self.says("The report uses the country of the time", words)
        self.fake("mart_country_month", MART.replace("as staked", "as turnover"))
        self.says("mart_country_month has month, country, bets and staked", "Missing: staked")
        self.fake("mart_country_month", MART)
        self.fake("dim_players_history", DIM_HISTORY.replace("ref('players_history') }}", "ref('players_history') }} where dbt_valid_to is null"))
        self.says("one row for each version", "without a filter")
        self.fake("dim_players_history", DIM_HISTORY.replace("coalesce(dbt_valid_to, timestamptz '9999-12-31')", "timestamptz '9999-12-31'"))
        self.says("Every bet belongs to exactly one version", "to two versions at once")
        # An open end is fine, if the join knows it.
        self.write("models/marts/dim_players_history.sql", DIM_HISTORY.replace("coalesce(dbt_valid_to, timestamptz '9999-12-31')", "dbt_valid_to"))
        self.write("models/marts/mart_country_month.sql", MART.replace("f.placed_at < p.valid_to", "(f.placed_at < p.valid_to or p.valid_to is null)"))
        self.build()
        self.passes(level5.history_kept({}))
        with duckdb.connect(str(WH)) as con:
            con.execute("DELETE FROM main.players_history WHERE dbt_valid_to IS NOT NULL")
        self.says("The history knows players who moved", "The players must move after the first snapshot")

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

        # 5.H: what the task leaves behind (the test above has the way there)
        for rel, text in HISTORY_FILES.items():
            self.write(rel, text)
        self.build()

        # 5.B: the app saves country codes; the test catches it; a seed fixes it in staging
        self.src.execute("INSERT INTO players SELECT 900 + i, 'new' || i, 'new' || i || '@x.com', CASE WHEN i % 2 = 0 THEN 'MT' ELSE 'DE' END, "
                         "'organic', TIMESTAMPTZ '2026-11-01 00:00:00+00', TIMESTAMPTZ '2026-11-01 00:00:00+00' FROM range(1, 41) t(i)")
        self.load()
        self.write("models/staging/_models.yml", MODELS_YML)
        out = self.dbt("build").stdout
        for shown in ("FAIL 2 accepted_values_stg_players_country__", "SKIP relation main.dim_players", "SKIP relation main.players_history"):   # MT and DE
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
        self.assertEqual(self.ask("SELECT count(*), min(length(country)) > 2 FROM players_history"), [(940, True)])   # not one code got into the history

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
