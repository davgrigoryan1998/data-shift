"""Task 8.L: who reads what. The YAML, the SQL and the Python are taken from the guide, so a guide that doesn't work fails here.

GuideTest plays the whole guide with real dbt (DATASHIFT_DBT or `dbt` on PATH), as a player does it, and then the mistakes that people really make.
The other tests don't need dbt: they have a small map of their own.
"""
import csv
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import duckdb

from tests import helpers, test_level5 as l5, test_level7 as l7, test_level8 as l8
from tests.helpers import DBT_EXE, blocks, failed
from tests.test_server import request
from datashift import game, lineage
from datashift.checks import level5, level7, level8_lineage as check, python_task
from datashift.checks.base import Report
from datashift.content import MISSIONS
from datashift.paths import ROOT

TASK = MISSIONS["8.L"]
YAML, PROFILES = blocks("8.L", "yaml")
FIRST, SECOND = blocks("8.L", "python")
SQL = [q.strip() for q in blocks("8.L", "sql")]
DROP, RENAME, CENTS, LOOK, TYPICAL = SQL
PLAIN = [b for b in blocks("8.L", "") if b.strip()]
# The player's parts
MORE = """
  - name: games_report
    type: analysis
    owner:
      name: Priya
    depends_on:
      - ref('fct_bets')
      - ref('dim_games')

  - name: players_per_country
    type: analysis
    owner:
      name: Daniel
    depends_on:
      - ref('dim_players')
"""
READERS = """
for exposure in manifest["exposures"].values():
    if any(key in changed for key in exposure["depends_on"]["nodes"]):
        print(f"Tell {exposure['owner']['name']}: {exposure['name']}")
"""
GUARD = """select cast(placed_at at time zone 'UTC' as date) as day, median(stake) as typical_stake
from {{ ref('stg_bets') }}
group by 1
having median(stake) > 100
"""


def labels(rep) -> list[str]:
    return [label for label, _ in failed(rep)]


def says(rep, label: str) -> str:
    """What the check answers in the line that starts like this. Empty if the line is OK."""
    item = next(c for c in rep.to_dict()["checks"] if c["label"].startswith(label))
    return "" if item["ok"] else item["detail"]


# ---------------------------------------------------------------- the player's project, as it is after 8.4

def realistic(runs: int = 5) -> None:
    """The warehouse with the data of the course's own generator, after some runs of app_activity. The newest bets are mostly open then,
    and there are more players than the game takes into its small copy of the bets."""
    code = helpers.generator("1.B")
    made = {"__name__": "generator"}
    exec(compile(code[:code.index("if __name__")], "generate.py", "exec"), made)
    made["random"].seed(7)
    now = dt.datetime(2027, 1, 1, 9, 20, tzinfo=dt.timezone.utc)
    players = made["make_players"](10000, now)
    rows = {"players": players, "games": made["GAMES"], "bets": [made["make_bet"](i, players, now) for i in range(1, 100001)]}
    with duckdb.connect(str(ROOT / "data" / "warehouse.duckdb")) as con, tempfile.TemporaryDirectory() as tmp:
        con.execute("SET TimeZone='UTC'; SELECT setseed(0.5)")
        for name, lines in rows.items():
            file = Path(tmp) / f"{name}.csv"
            with file.open("w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerows(["" if v is None else v for v in line] for line in lines)
            types = ", ".join(f"'{c}': '{t}'" for c, t, *_ in con.execute(f"DESCRIBE raw.{name}").fetchall())
            con.execute(f"DELETE FROM raw.{name}")
            con.execute(f"INSERT INTO raw.{name} SELECT * FROM read_csv('{file.as_posix()}', header=false, nullstr='', columns={{{types}}})")
        for _ in range(runs):       # like tools/app_activity: it settles the oldest open bets, and new ones come in
            con.execute("""CREATE OR REPLACE TEMP TABLE t AS SELECT greatest(max(updated_at), max(placed_at)) + INTERVAL 1 HOUR AS base, max(bet_id) AS top FROM raw.bets;
                CREATE OR REPLACE TEMP TABLE s AS SELECT bet_id, row_number() OVER () AS i, random() < 0.44 AS won
                    FROM (SELECT bet_id FROM raw.bets WHERE status = 'open' ORDER BY placed_at, bet_id LIMIT 400);
                UPDATE raw.bets SET status = CASE WHEN won THEN 'won' ELSE 'lost' END, payout = CASE WHEN won THEN round(stake * 2, 2) ELSE 0 END,
                    settled_at = (SELECT base FROM t) + to_seconds(i * 7), updated_at = (SELECT base FROM t) + to_seconds(i * 7) FROM s WHERE raw.bets.bet_id = s.bet_id;
                INSERT INTO raw.bets SELECT (SELECT top FROM t) + i, 1 + CAST(random() * 9000 AS INT), 1 + CAST(random() * 18 AS INT),
                    greatest(0.5, round(exp(1 + 0.8 * sqrt(-2 * ln(random() + 1e-9)) * cos(2 * pi() * random())), 2)), 0, 'open',
                    (SELECT base FROM t) + INTERVAL 1 HOUR + to_seconds(i * 11), NULL, (SELECT base FROM t) + INTERVAL 1 HOUR + to_seconds(i * 11) FROM range(1, 301) r(i)""")
        # what the boss of Level 7 leaves behind: some of the newest bets are settled before they were placed
        con.execute("""UPDATE raw.bets SET status = CASE WHEN bet_id % 2 = 0 THEN 'won' ELSE 'lost' END, payout = CASE WHEN bet_id % 2 = 0 THEN stake * 2 ELSE 0 END,
                       settled_at = placed_at - INTERVAL 5 HOUR WHERE bet_id IN (SELECT bet_id FROM raw.bets WHERE status = 'open' ORDER BY placed_at DESC LIMIT 25)""")


def project(p: helpers.DbtProject, real: bool = False) -> None:
    """Everything that the tasks before 8.L have made in dbt/, pipelines/ and data/."""
    helpers.fresh_root("data", "pipelines", "sql")
    src = helpers.make_source(20000)
    helpers.add_players(src, 900)
    l7.load_wh(src, ["bets", "players", "games"])
    if real:
        realistic()
    files = {**l7.PROJECT, "models/staging/_sources.yml": l7.SOURCES_FRESH, "dbt_project.yml": l7.PROJECT_STORE, "tests/suspicious_payouts.sql": l7.SUSPICIOUS,
             "tests/settled_after_placed.sql": l7.SETTLED_AFTER.replace("stg_bets", "fct_bets"), "models/marts/bets_quarantine.sql": l7.QUARANTINE,
             "models/marts/fct_bets.sql": l7.FCT_CLEAN, "tests/quarantine_is_empty.sql": l7.QUARANTINE_WARN, "models/marts/mart_daily_market.sql": l8.MART,
             "tests/daily_market_matches.sql": l8.MATCHES, "models/marts/_models.yml": l5.MARTS_TESTS.rstrip() + "\n\n" + blocks("8.3", "yaml")[0]}
    for rel, text in files.items():
        p.write(rel, text)


def save(script: str) -> None:
    (ROOT / check.SCRIPT).write_text(script, encoding="utf-8")


def run_script() -> python_task.Run:
    return python_task.run_python(check.SCRIPT, cwd=ROOT, seconds=60)


@unittest.skipUnless(DBT_EXE, "needs dbt")
class GuideTest(helpers.DbtProject, unittest.TestCase):
    """Everything in the order of the guide, and the terminal says what it promises."""

    def ls(self, select: str) -> list[str]:
        return self.dbt(*PLAIN[0].splitlines()[1].split()[1:]).stdout.split() if select == "players" else \
            self.dbt("ls", "-q", "--select", select, "--exclude-resource-type", "test", "--output", "name").stdout.split()

    def rehearsal(self, *change: str) -> subprocess.CompletedProcess:
        """A fresh copy, Sam's change at DuckDB's prompt, and a build of the copy."""
        shutil.copy(ROOT / "data/warehouse.duckdb", ROOT / "data/rehearsal.duckdb")
        with duckdb.connect(str(ROOT / "data/rehearsal.duckdb")) as con:
            for sql in change:
                con.execute(sql)
        return self.dbt(*PLAIN[4].splitlines()[1].split()[1:])

    def counts(self, out: subprocess.CompletedProcess, **want: int) -> None:
        line = next(r for r in out.stdout.splitlines()[::-1] if "Done. PASS=" in r)
        got = {k: int(v) for k, v in re.findall(r"(\w[\w-]*)=(\d+)", line)}
        self.assertEqual({k: got[k.replace("_", "-")] for k in want}, want, out.stdout[-3000:])

    def test_the_whole_guide(self):
        project(self, real=True)
        self.build()
        # Step 1
        self.assertEqual(sorted(self.ls("players")), sorted(PLAIN[1].split()))
        self.assertEqual(sorted(self.ls("source:raw.games+")), ["dim_games", "raw.games", "stg_games"])
        needs = self.ls("+mart_daily_market")
        self.assertTrue({"raw.bets", "raw.players"} <= set(needs) and "raw.games" not in needs, needs)
        self.assertGreater(len(needs), 3)
        # Step 2
        self.write("models/marts/_exposures.yml", YAML + MORE)
        self.assertEqual(set(self.ls("players")) - set(PLAIN[1].split()), {"launch_page", "players_per_country"})
        out = self.dbt("build")
        self.counts(out, ERROR=0, NO_OP=3)
        got = lineage.picture()
        self.assertEqual((got["build"]["says"]["title"], got["build"]["target"]), ("Nothing is red", "dev"))
        self.assertEqual({p["owner"]: p["face"] for p in got["people"]}, {"Maya": "maya", "Priya": "priya", "Daniel": "daniel"})
        self.assertEqual({n for n in got["layers"][0] if not n.startswith("raw.")}, {"country_codes"})
        # Step 3: the sign-up channel, and then the new name
        self.write("profiles.yml", PROFILES)
        out = self.rehearsal(DROP)
        self.counts(out, ERROR=1)
        self.shows(PLAIN[5], out)
        got = lineage.picture()["build"]
        self.assertEqual((got["target"], got["says"]["title"], got["people"]), ("rehearsal", "dbt couldn't build stg_players", {"games_report": "fine", "launch_page": "old", "players_per_country": "old"}))
        few = self.rehearsal(RENAME)
        self.counts(few, ERROR=1)
        self.assertLess(few.stdout.count(" SKIP "), 6)
        self.assertGreater(out.stdout.count(" SKIP "), 15)
        self.assertEqual(lineage.picture()["build"]["people"], {"games_report": "old", "launch_page": "fine", "players_per_country": "fine"})
        # Step 4: the cents. Nothing is red
        self.counts(self.rehearsal(CENTS), ERROR=0, SKIP=0)
        with duckdb.connect(str(ROOT / "data/rehearsal.duckdb"), read_only=True) as con:
            con.execute("SET TimeZone='Asia/Tbilisi'")
            days = [float(turnover) for _, turnover in con.execute(LOOK).fetchall()]
        self.assertEqual(len(days), 5)
        self.assertGreater(min(days[:3]), 5 * max(days[4:]))
        save(FIRST + "\n" + SECOND)
        self.assertEqual(run_script().out.strip().splitlines(), PLAIN[7].strip().splitlines())
        self.assertIn("names nobody", says(check.lineage_task(None), "It finds what's different"))
        save(FIRST + "\n" + SECOND + READERS)
        self.assertEqual(sorted(run_script().out.strip().splitlines()), sorted((PLAIN[7] + PLAIN[8]).strip().splitlines()))
        # Step 5
        low, typical, high = self.ask(TYPICAL)[0]
        self.assertTrue(1 < typical < 8 and low < typical < high, (low, typical, high))
        self.write("tests/stakes_in_euros.sql", GUARD)
        out = self.dbt(*PLAIN[9].splitlines()[1].split()[1:])
        self.shows(PLAIN[10].replace("[FAIL 3", ""), out)
        got = lineage.picture()["build"]
        self.assertEqual((got["says"]["title"], got["guards"], got["people"]), ("A test said no", ["stg_bets"], {"games_report": "old", "launch_page": "old", "players_per_country": "fine"}))
        self.assertIn("The last build was red: test.playline.stakes_in_euros", run_script().err)
        # Step 6: the game says the same about Sam's wishes as the three rehearsals, and knows the test now
        got = lineage.columns()
        self.assertEqual([w["says"]["title"] for w in got["sam"]], ["Loud: 6 tables stop", "Loud: 2 tables stop", "Your tests notice it"])
        kinds = {f"{a['name']}.{c['name']} {how}": c[how]["says"]["kind"] for a in got["apps"] for c in a["columns"] for how in ("gone", "other") if c[how]}
        self.assertEqual({k for k, v in kinds.items() if v == "nobody" and k.endswith("gone")}, {"raw.players.email gone"})
        self.assertGreater(list(kinds.values()).count("silent"), 5)
        # Step 7
        self.counts(self.rehearsal(), ERROR=0)
        got = run_script()
        self.assertEqual((got.out + got.err).strip(), "Nothing is different.")
        rep = check.lineage_task(None)
        self.assertEqual(labels(rep), ["The copy is deleted", "Your last `dbt build` was the real one, and it's green"])
        (ROOT / "data/rehearsal.duckdb").unlink()
        self.counts(self.dbt("build"), ERROR=0, NO_OP=3)
        self.passes(check.lineage_task(None))


@unittest.skipUnless(DBT_EXE, "needs dbt")
class CheckTest(helpers.DbtProject, unittest.TestCase):
    """The mistakes that people really make. dbt builds the finished project once, and then the tests change its files."""

    @classmethod
    def setUpClass(cls):
        p = cls()
        project(p)
        p.write("models/marts/_exposures.yml", YAML + MORE)
        p.write("profiles.yml", PROFILES)
        p.write("tests/stakes_in_euros.sql", GUARD)
        save(FIRST + "\n" + SECOND + READERS)
        out = p.dbt("build")
        assert out.returncode == 0, out.stdout[-3000:]
        folder = tempfile.TemporaryDirectory(prefix="datashift-test-", ignore_cleanup_errors=True)
        cls.addClassCleanup(folder.cleanup)
        cls.home = Path(folder.name)
        for name in ("data", "dbt", "pipelines"):
            shutil.copytree(ROOT / name, cls.home / name)

    def setUp(self):
        helpers.fresh_root()
        for name in ("data", "dbt", "pipelines"):
            shutil.copytree(self.home / name, ROOT / name)

    def json(self, name: str, change) -> None:
        file = lineage.TARGET / f"{name}.json"
        got = json.loads(file.read_text(encoding="utf-8"))
        change(got)
        file.write_text(json.dumps(got), encoding="utf-8")

    def part(self, run, *more) -> list[str]:
        """One part of the check alone: that's faster."""
        rep = Report()
        run(rep, *more)
        return [detail for _, detail in failed(rep)]

    def test_the_right_solution(self):
        rep = check.lineage_task(None)
        self.passes(rep)
        self.assertEqual(len(rep.to_dict()["checks"]), 12)

    def test_the_people(self):
        def says_(name: str, change) -> str:
            self.setUp()
            self.json("manifest", lambda m: change(m["exposures"][f"exposure.playline.{name}"], m))
            return (self.part(check._people, lineage.nodes(lineage.manifest())) or [""])[0]
        model = "model.playline."
        for name, change, want in (
                ("launch_page", lambda e, m: None, ""),
                ("launch_page", lambda e, m: m["exposures"].pop(e["unique_id"]), "There's no exposure `launch_page` on dbt's map"),
                ("games_report", lambda e, m: e.update(owner={"name": "Maya", "email": None}), "The owner of `games_report` is Priya, and your file says Maya."),
                ("games_report", lambda e, m: e.update(owner={"name": None, "email": "priya@playline.example"}), "your file says nobody"),
                ("games_report", lambda e, m: e.update(owner={"name": "Priya (product)", "email": None}), ""),
                ("launch_page", lambda e, m: e["depends_on"].update(nodes=[]), "every table needs its `ref('…')`"),
                ("games_report", lambda e, m: e["depends_on"].update(nodes=[model + "dim_games"]), "`games_report` also reads `fct_bets`."),
                ("players_per_country", lambda e, m: e["depends_on"].update(nodes=[model + "dim_players", model + "stg_players"]), "`players_per_country` doesn't read `stg_players`.")):
            with self.subTest(want):
                got = says_(name, change)
                self.assertIn(want, got) if want else self.assertEqual(got, "")

    def test_two_warehouses(self):
        def says_(text: str) -> str:
            self.write("profiles.yml", text)
            return (self.part(check._two_warehouses) or [""])[0]
        self.assertEqual(says_(PROFILES), "")
        self.assertEqual(says_(PROFILES.replace("target: dev", "target: 'dev'   # rehearsal:")), "")
        self.assertIn("there's no `rehearsal:`", says_(PROFILES[:PROFILES.index("    rehearsal:")]))
        self.assertIn("there's no `rehearsal:`", says_(PROFILES.replace("rehearsal.duckdb", "copy.duckdb")))
        self.assertIn("there's no `rehearsal:`", says_("\n".join("# " + r if i > 6 else r for i, r in enumerate(PROFILES.splitlines()))))
        self.assertIn("`target:` has to stay `dev`", says_(PROFILES.replace("target: dev", "target: rehearsal")))

    def test_the_script(self):
        good, loop = FIRST + "\n" + SECOND + READERS, READERS.strip()
        def swap(*pairs) -> str:
            text = good
            for old, new in pairs:
                self.assertEqual(text.count(old), 1, old)
                text = text.replace(old, new)
            return text
        whole = 'if any(key in changed for key in exposure["depends_on"]["nodes"]):'
        other_way = """
people = {}
for exposure in manifest["exposures"].values():
    if set(exposure["depends_on"]["nodes"]) & set(changed):
        people.setdefault(exposure["owner"]["name"], []).append(exposure["name"])
for who, reports in people.items():
    print("Call", who, "about", ", ".join(reports))
"""
        for script, want in (
                (good, []),
                (swap((loop, other_way)), []),
                (swap((whole, 'nodes = exposure["depends_on"]["nodes"]\n    if [n for n in nodes if n in changed]:')), []),
                (swap((loop, "")), ["It finds the table, but names nobody"]),
                (swap((whole, "if True:")), ["doesn't read the table with the difference"]),
                (swap((whole, 'if exposure["depends_on"]["nodes"][0] in changed:')), ["Look at all nodes of an exposure"]),
                (swap((whole, 'if any(key in changed for key in exposure["depends_on"]["nodes"]) and exposure["name"] != "night_report":')), ["named only one of the owners"]),
                (swap((whole, 'if any(key.split(".")[-1] in changed for key in exposure["depends_on"]["nodes"]):')), ["The names in `changed` are the long ones"]),
                (swap((": {exposure['name']}", "")), ["Print the name of the exposure, too"]),
                (swap(('if result["status"] in ("error", "fail", "skipped"):', 'if result["status"] == "error":')), ["a test had the status `fail`"]),
                (swap(("                if different:\n".replace("        ", "", 1), "        if True:\n")), ["Only `fct_rides` was different", "two warehouses that were the same"]),
                (swap(('sys.exit("Nothing is different.")', "raise ValueError('nothing')")), ["ValueError"]),
                (swap(('sum(hash("{c}"))', 'count("{c}")')), ["Your script said: `Nothing is different.`"]),
                (good.replace("exposure[", "exposures["), ["exposures"]),
                ("print('hello')", ["your script didn't find it. It said: `hello`"]),
                (None, ["what_changed.py"])):
            with self.subTest(want=want, script=(script or "")[-90:]):
                (ROOT / check.SCRIPT).unlink() if script is None else save(script)
                got = self.part(check._script)
                self.assertEqual(len(got), len(want), got)
                for part, text in zip(want, got):
                    self.assertIn(part, text)

    def test_the_guard(self):
        test = "test.playline.stakes_in_euros"
        def says_(sql: str | None, **config) -> str:
            def change(m):
                if sql is None:
                    del m["nodes"][test]
                else:
                    m["nodes"][test]["raw_code"] = sql
                    m["nodes"][test]["config"].update(config)
            self.setUp()
            self.json("manifest", change)
            return (self.part(check._guard, lineage.nodes(lineage.manifest())) or [""])[0]
        day = "select cast(placed_at as date) as day from {{ ref('stg_bets') }} group by 1 having "
        for sql, config, want in (
                (GUARD, {}, ""),
                (day + "quantile_cont(stake, 0.5) >= 50", {}, ""),
                (day + "approx_quantile(stake, 0.25) > 60;", {}, ""),
                ("with d as (select placed_at::date as day, percentile_cont(0.5) within group (order by stake) as m from {{ ref('stg_bets') }} group by all) select * from d where m > 120", {}, ""),
                ("select date_trunc('day', placed_at) from {{ source('raw', 'bets') }} group by 1 having median(stake) > 90", {}, ""),
                ("select max(placed_at) from {{ ref('stg_bets') }} having median(stake) > 100", {}, "Does it look at each day by itself?"),
                (day + "median(stake) > 5000", {}, "is the limit low enough?"),
                (day + "median(stake) > 5", {}, "Is the limit too low?"),
                (day + "median(stake) < 100", {}, "does it find the good days, and not the bad ones?"),
                (day + "max(stake) > 1000", {}, "one player places a single bet of €5,000"),
                (GUARD, {"severity": "WARN"}, "only warns"),
                (None, {}, "all of your tests said yes. Write `dbt/tests/stakes_in_euros.sql`")):
            with self.subTest(sql=sql, **config):
                got = says_(sql, **config)
                self.assertIn(want, got) if want else self.assertEqual(got, "")
        # models that the game can't build in memory: it can only look at the text
        for sql, want in ((GUARD, ""), ("select 1 as one where false", "doesn't look at the stakes")):
            with mock.patch.object(lineage, "Copy", side_effect=lineage.Off("too much Jinja.")):
                self.assertIn(want, says_(sql))
        with mock.patch.object(lineage, "Copy", side_effect=lineage.Off("too much Jinja.")):
            self.assertEqual(says_(None), "too much Jinja.")

    def test_the_end(self):
        def says_(**change) -> str:
            self.setUp()
            def last(r):
                r["args"].update(change.get("args", {}))
                for x in r["results"]:
                    x["status"] = change.get("status", {}).get(x["unique_id"].split(".")[2], x["status"])
                r["results"] = [x for x in r["results"] if x["unique_id"].split(".")[2] not in change.get("without", ())]
            self.json("run_results", last)
            return (self.part(check._last_build, lineage.nodes(lineage.manifest())) or [""])[0]
        self.assertEqual(says_(), "")
        self.assertEqual(says_(status={"quarantine_is_empty": "warn"}), "")
        self.assertIn("The last one was a rehearsal", says_(args={"target": "rehearsal"}))
        self.assertIn("Not OK: `stakes_in_euros`", says_(status={"stakes_in_euros": "fail"}))
        self.assertIn("Not OK: `fct_bets` and `mart_daily_market`", says_(status={"fct_bets": "error", "mart_daily_market": "skipped"}))
        self.assertIn("The last command was `dbt test`", says_(args={"which": "test"}))
        self.assertIn("It left out `dim_games` and `fct_bets`", says_(without=("dim_games", "fct_bets")))
        (ROOT / "data/rehearsal.duckdb").write_bytes(b"")
        self.assertIn("The copy is deleted", labels(check.lineage_task(None)))

    def test_nothing_is_there(self):
        helpers.fresh_root()
        self.assertFalse(check.lineage_task(None).passed)
        self.setUp()
        shutil.rmtree(ROOT / "dbt/target")
        self.assertIn("dbt hasn't written its map yet", failed(check.lineage_task(None))[0][1])
        self.setUp()
        shutil.rmtree(ROOT / "data")
        rep = check.lineage_task(None)
        self.assertFalse(rep.passed)
        self.assertGreater(len(rep.to_dict()["checks"]), 6)

    def test_an_exposure_breaks_no_other_check(self):
        """dbt's list has a new word now: no-op. The checks of the levels before must know it."""
        def say() -> dict:
            return {mid: failed(MISSIONS[mid]["check"](None)) for mid in ("5.2", "5.3", "5.4", "7.2", "7.3", "7.4", "8.3")}
        r = json.loads((lineage.TARGET / "run_results.json").read_text(encoding="utf-8"))
        self.assertEqual([x["status"] for x in r["results"]].count("no-op"), 3)
        now = say()
        self.json("run_results", lambda r: r.update(results=[x for x in r["results"] if x["status"] != "no-op"]))
        self.json("manifest", lambda m: m.update(exposures={}))
        self.assertEqual(now, say())
        self.assertEqual(now["8.3"], [])
        self.assertTrue(level5._all_passed(Report(), r))
        self.assertTrue({"no-op", "success", "pass", "warn"} <= set(level7.OK))
        self.assertIn("in FINE", (helpers.REPO / "datashift/checks/level6.py").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- the picture and the small copy, without dbt

STG = "select bet_id, player_id, stake, payout, status, placed_at from {{ source('raw', 'bets') }}"
SMALL = {
    "stg_bets": STG,
    "stg_players": "select player_id, country from {{ source('raw', 'players') }}",
    "fct_bets": "{{ config(materialized='incremental') }}\nselect bet_id, player_id, stake, placed_at from {{ ref('stg_bets') }}\n{% if is_incremental() %}\nwhere placed_at > (select max(placed_at) from {{ this }})\n{% endif %}",
    "mart_day": "select cast(f.placed_at as date) as day, p.country, sum(f.stake) as stakes from {{ ref('fct_bets') }} f join {{ ref('stg_players') }} p using (player_id) group by all",
}
TESTS = {"every_bet_has_a_player": "select b.bet_id from {{ ref('stg_bets') }} b left join {{ ref('stg_players') }} p using (player_id) where p.player_id is null"}
PEOPLE = {"evening_mail": ("Maya Borg", ["mart_day"]), "old_excel": ("", ["stg_players"]), "mart_day": ("Lena", ["fct_bets"]), "empty": ("Rosa", [])}


def small(models: dict[str, str] = SMALL, tests: dict[str, str] = TESTS, people: dict = PEOPLE, days: int = 10, players: int = 40, **config) -> dict:
    """A project without dbt: the files that dbt would write, and a warehouse with the app's tables."""
    helpers.fresh_root("data", "dbt/target")
    with duckdb.connect(str(ROOT / "data/warehouse.duckdb")) as con:
        con.execute(f"""CREATE SCHEMA raw; SET TimeZone='UTC';
            CREATE TABLE raw.players AS SELECT i AS player_id, 'p' || i || '@example.com' AS email, CASE i % 2 WHEN 0 THEN 'Malta' ELSE 'Spain' END AS country, TIMESTAMPTZ '2026-01-01' + to_hours(i) AS registered_at,
                now() AS _loaded_at FROM range(1, {players + 1}) t(i);
            CREATE TABLE raw.bets AS SELECT i AS bet_id, 1 + i % {players} AS player_id, CAST(1 + i % 7 AS DECIMAL(10, 2)) AS stake, CAST(i % 3 AS DECIMAL(10, 2)) AS payout, 'lost' AS status,
                TIMESTAMPTZ '2026-06-01' + to_minutes(i * 14) AS placed_at FROM range(1, {days * 100 + 1}) t(i);
            CREATE TABLE raw.nobody AS SELECT 1 AS one""")
    def reads(sql: str) -> list[str]:
        return [f"source.tiny.raw.{n}" for n in re.findall(r"source\('raw', '(\w+)'\)", sql)] + [f"model.tiny.{n}" for n in re.findall(r"ref\('(\w+)'\)", sql)]
    def node(kind: str, name: str, sql: str, **more) -> dict:
        return {"unique_id": f"{kind}.tiny.{name}", "name": name, "resource_type": kind, "schema": "main", "alias": name, "package_name": "tiny", "raw_code": sql,
                "original_file_path": f"{kind}s/{name}.sql", "path": f"{name}.sql", "depends_on": {"nodes": reads(sql)}, "config": {}, **more}
    m = {"nodes": {n["unique_id"]: n for n in [*(node("model", *x) for x in models.items()), *(node("test", *x, config=config) for x in tests.items())]},
         "sources": {f"source.tiny.raw.{n}": {"source_name": "raw", "name": n, "schema": "raw", "identifier": n} for n in ("bets", "players", "nobody")},
         "exposures": {f"exposure.tiny.{n}": {"name": n, "label": None, "owner": {"name": who or None}, "depends_on": {"nodes": [f"model.tiny.{r}" for r in rs]}} for n, (who, rs) in people.items()}}
    write("manifest", m)
    return m


def write(name: str, content: dict) -> None:
    (ROOT / f"dbt/target/{name}.json").write_text(json.dumps(content), encoding="utf-8")


def built(target: str = "dev", **states: str) -> dict:
    """The last build: everything was good, apart from these."""
    m = lineage.manifest()
    write("run_results", {"args": {"target": target, "which": "build"}, "results": [{"unique_id": uid, "status": states.get(uid.split(".")[-1], "pass" if uid.startswith("test") else "success")} for uid in m["nodes"]]})
    return lineage.picture()["build"]


class PictureTest(unittest.TestCase):
    def test_the_map(self):
        small()
        got = lineage.picture()
        # → keeps a place free for a line that goes on: mart_day and the old Excel sheet read stg_players, and Lena reads fct_bets
        self.assertEqual([sorted(layer) for layer in got["layers"]], [["raw.bets", "raw.players"], ["stg_bets", "stg_players"], ["fct_bets", "→stg_players"], ["mart_day", "→fct_bets", "→stg_players"]])
        self.assertNotIn("raw.nobody", got["tables"])           # no model reads it, so it isn't on the map
        self.assertEqual(got["tables"]["mart_day"], {"kind": "model", "reads": ["fct_bets", "stg_players"]})
        people = {p["id"]: (p["owner"], p["face"], p["reads"]) for p in got["people"]}
        self.assertEqual(people, {"evening_mail": ("Maya Borg", "maya", ["mart_day"]), "old_excel": ("Nobody", "", ["stg_players"]), "mart_day (exposure)": ("Lena", "lena", ["fct_bets"]), "empty": ("Rosa", "", [])})
        self.assertIsNone(got["build"])
        json.dumps(got)

    def test_the_order_of_the_boxes(self):
        """Few lines cross, none of them goes behind a box, and the same project always looks the same."""
        def project(**reads):
            made = {}
            for name, rs in reads.items():
                made[name] = lineage.Node(name, name, "model", reads=rs)
                made[name].layer = 1 + max((made[r].layer for r in rs), default=-1)
            return list(made.values())
        show = project(a=[], b=[], c=[], x=["c"], y=["b"], z=["a"], last=["x", "z"], both=["y", "x"])
        rows = lineage._rows(show, {"Maya": ["both"], "Priya": ["a", "last"]})
        self.assertEqual([sorted(row) for row in rows], [["a", "b", "c"], ["x", "y", "z", "→a"], ["both", "last", "→a"], ["Maya", "Priya"]])
        self.assertEqual(rows, lineage._rows(show, {"Maya": ["both"], "Priya": ["a", "last"]}))
        at = [{name: i for i, name in enumerate(row)} for row in rows]
        lines = [[("a", "z"), ("b", "y"), ("c", "x"), ("a", "→a")], [("x", "last"), ("z", "last"), ("y", "both"), ("x", "both"), ("→a", "→a")], [("both", "Maya"), ("last", "Priya"), ("→a", "Priya")]]
        for i, some in enumerate(lines):
            for a, b in some:
                for c, d in some:
                    self.assertGreaterEqual((at[i][a] - at[i][c]) * (at[i + 1][b] - at[i + 1][d]), 0, f"{a}-{b} and {c}-{d} cross in {rows}")
        self.assertEqual(lineage._rows(project(only=[]), {}), [["only"], []])
        self.assertEqual(lineage._rows([], {}), [[], []])
        # 80 tables in 8 layers: this must not take long
        big = {f"t{i}": [f"t{i - 10 + k}" for k in range(3) if i - i % 10 - 10 <= i - 10 + k < i - i % 10] if i >= 10 else [] for i in range(80)}
        start = time.time()
        self.assertEqual(sum(len([n for n in row if n in big]) for row in lineage._rows(project(**big), {"Maya": ["t3", "t79"]})), 80)
        self.assertLess(time.time() - start, 6)

    def test_the_last_build(self):
        small(tests={**TESTS, "no_free_bets": "select 1 from {{ ref('fct_bets') }} where stake = 0"})
        got = built()
        self.assertEqual((got["says"]["title"], got["says"]["bad"], got["says"]["text"]), ("Nothing is red", False, "dbt built 4 tables, and no test stopped it."))
        self.assertEqual(set(got["people"].values()), {"fine"})
        self.assertIn("One test only warned.", built(no_free_bets="warn")["says"]["text"])
        self.assertIn("2 tests only warned.", built(no_free_bets="warn", every_bet_has_a_player="warn")["says"]["text"])
        got = built("rehearsal", stg_players="error", mart_day="skipped")
        self.assertEqual((got["target"], got["says"]["title"], got["says"]["text"]), ("rehearsal", "dbt couldn't build stg_players", "It left out 1 table, and that one still has the rows of the last good build."))
        self.assertEqual(got["people"], {"evening_mail": "old", "old_excel": "old", "mart_day (exposure)": "fine", "empty": "fine"})
        self.assertEqual(built(stg_players="error", stg_bets="error", fct_bets="skipped", mart_day="skipped")["says"]["title"], "dbt couldn't build 2 tables")
        self.assertIn("Look for `ERROR`", built(mart_day="error")["says"]["text"])
        got = built(no_free_bets="fail", mart_day="skipped")
        self.assertEqual((got["says"]["title"], got["guards"], got["says"]["text"][:40]), ("A test said no", ["fct_bets"], "`no_free_bets` found something wrong. It"))
        self.assertEqual(built(no_free_bets="fail", every_bet_has_a_player="error")["says"]["title"], "2 tests said no")
        write("run_results", {"results": [{"unique_id": "model.other.x", "status": "error"}]})           # a table that isn't on the map any more
        self.assertEqual(lineage.picture()["build"]["says"]["title"], "Nothing is red")

    def test_every_column(self):
        small()
        got = lineage.columns()
        kinds = {f"{a['name']}.{c['name']}": (c["gone"]["says"]["kind"], c["other"] and c["other"]["says"]["kind"]) for a in got["apps"] for c in a["columns"]}
        self.assertEqual(kinds, {"raw.bets.bet_id": ("loud", "silent"), "raw.bets.player_id": ("loud", "caught"), "raw.bets.stake": ("loud", "silent"), "raw.bets.payout": ("loud", "silent"),
                                 "raw.bets.status": ("loud", "silent"), "raw.bets.placed_at": ("loud", "silent"), "raw.players.player_id": ("loud", "caught"), "raw.players.email": ("nobody", "nobody"),
                                 "raw.players.country": ("loud", "silent"), "raw.players.registered_at": ("nobody", "nobody")})           # _loaded_at is the player's own
        by = {f"{a['name']}.{c['name']}": c for a in got["apps"] for c in a["columns"]}
        stake = by["raw.bets.stake"]["other"]
        self.assertEqual(stake["columns"], {"stg_bets": ["stake"], "fct_bets": ["stake"], "mart_day": ["stakes"], "raw.bets": ["stake"]})
        self.assertEqual((stake["people"]["evening_mail"], stake["people"]["old_excel"]), ("other", "fine"))
        self.assertIn("Maya Borg and Lena have other numbers and don't know it.", stake["says"]["text"])
        self.assertIn("No report reads these columns yet.", by["raw.bets.payout"]["other"]["says"]["text"])
        self.assertIn("As far as dbt knows, it can go.", by["raw.players.email"]["gone"]["says"]["text"])
        caught = by["raw.bets.player_id"]["other"]
        self.assertEqual((caught["guards"], caught["states"]["fct_bets"]), (["stg_bets", "stg_players"], "other"))         # the test also needs stg_players, and fct_bets doesn't wait for that one
        self.assertEqual([w["label"][:2] for w in got["sam"]], ["3."])            # this company has no sign-up channel, and no games
        json.dumps(got)

    def test_a_test_in_front_of_a_table(self):
        """dbt waits with a table until the tests in front of it have said yes. A test that only warns stops nothing."""
        typical = {"typical": "select placed_at::date from {{ ref('stg_bets') }} group by 1 having median(stake) > 100"}
        for config, kind, states in (({}, "caught", {"stg_bets": "other", "fct_bets": "skipped", "mart_day": "skipped"}), ({"severity": "Warn"}, "silent", {"stg_bets": "other", "fct_bets": "other", "mart_day": "other"})):
            small(tests=typical, **config)
            got = lineage.columns()["sam"][0]
            self.assertEqual((got["says"]["kind"], got["states"]), (kind, states))
            self.assertEqual(got["warns"], [] if kind == "caught" else ["typical"])
        self.assertIn("dbt builds everything. `typical` only warns, and that stops nothing.", got["says"]["text"])
        self.assertIn("Nobody gets a wrong number.", (small(tests=typical), lineage.columns())[1]["sam"][0]["says"]["text"])

    def test_a_test_that_only_warns(self):
        """It counts as a warning if it finds more than without the change. And if it can't run, that's an error for dbt, whatever its severity is."""
        small(tests={"always": "select * from {{ ref('stg_bets') }}"}, severity="warn")
        got = lineage.columns()["sam"][0]
        self.assertEqual((got["says"]["kind"], got["warns"]), ("silent", []))
        self.assertIn("dbt is green, and no test says no.", got["says"]["text"])
        everything = {**SMALL, "stg_bets": "select * from {{ source('raw', 'bets') }}"}         # so the model doesn't notice that a column is gone
        for config in ({"severity": "warn"}, {}):
            small(everything, {"no_minus": "select 1 from {{ ref('stg_bets') }} where payout < 0"}, **config)
            payout = next(c for a in lineage.columns()["apps"] for c in a["columns"] if c["name"] == "payout")
            self.assertEqual((payout["gone"]["says"]["kind"], payout["gone"]["tests"], payout["gone"]["states"]), ("caught", ["no_minus"], {"stg_bets": "other", "fct_bets": "skipped", "mart_day": "skipped"}))
            self.assertEqual(payout["other"]["says"]["kind"], "silent")

    def test_only_a_part_of_the_rows(self):
        """The copy has the newest bets, but all players. Otherwise a bet would have no player, and a good test would say no."""
        small(days=60, players=3000)
        with mock.patch.object(lineage, "NEWEST", 500):
            copy = lineage.Copy(lineage.nodes(lineage.manifest()))
            rows = {n: copy.con.execute(f'SELECT count(*) FROM base."{n}"').fetchone()[0] for n in copy.columns}
            first, last = copy.con.execute('SELECT min(placed_at), max(placed_at) FROM base."raw.bets"').fetchone()
        self.assertEqual(rows["raw.players"], 3000)
        self.assertTrue(500 < rows["raw.bets"] < 700, rows)
        self.assertEqual((first.hour, first.minute < 14), (0, True))          # whole days: a test can look at one of them
        self.assertEqual((copy.before, len(copy.tests)), (set(), 1))
        # and if a test says no to the small copy only, it doesn't stand in the way
        with mock.patch.object(lineage, "MOST", 1000):
            copy = lineage.Copy(lineage.nodes(lineage.manifest()))
            self.assertEqual(copy.before, {"every_bet_has_a_player"})
            self.assertEqual(copy.ask("other", [("raw.bets", "stake")])["says"]["kind"], "silent")

    def test_what_the_game_cant_read(self):
        jinja = "{% set names = ['stake'] %}select bet_id, {{ names[0] }} from {{ ref('stg_bets') }}"
        small({**SMALL, "extra": jinja})
        self.assertIn("Some of dbt's files are missing", lineage.columns()["error"])
        compiled = ROOT / "dbt/target/compiled/tiny/models/extra.sql"
        compiled.parent.mkdir(parents=True)
        compiled.write_text('select bet_id, stake from "warehouse"."main"."stg_bets"', encoding="utf-8")
        lineage.KEPT.clear()
        got = lineage.columns()
        self.assertEqual(got["sam"][0]["columns"]["extra"], ["stake"])

    def test_what_is_wrong(self):
        helpers.fresh_root("dbt/target")
        for picture in (lineage.picture, lineage.columns):
            self.assertIn("dbt hasn't written its map yet", picture()["error"])
        (ROOT / "dbt/target/manifest.json").write_text("{half", encoding="utf-8")
        self.assertIn("dbt hasn't written its map yet", lineage.picture()["error"])
        write("manifest", {"nodes": {"model.x": {}}})
        self.assertIn("Run `dbt build` once more", lineage.picture()["error"])
        small({**SMALL, "wrong": "select nothing from {{ ref('stg_bets') }}"})
        self.assertIn("`wrong` can't be built from your tables at the moment", lineage.columns()["error"])
        small({**SMALL, "more": "select * from {{ source('raw', 'nobody') }}"})
        with duckdb.connect(str(ROOT / "data/warehouse.duckdb")) as con:
            con.execute("DROP TABLE raw.nobody")
        self.assertIn("`raw.nobody` isn't in your warehouse", lineage.columns()["error"])
        self.assertIn("layers", lineage.picture())          # the map only needs dbt's file
        (ROOT / "data/warehouse.duckdb").unlink()
        self.assertTrue(lineage.columns()["error"].endswith("."))

    def test_an_open_terminal(self):
        small()
        code = f"import duckdb, sys; con = duckdb.connect({str(ROOT / 'data/warehouse.duckdb')!r}); print('open', flush=True); sys.stdin.read()"
        with subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as other:
            other.stdout.readline()
            got = lineage.columns()["error"]
            other.stdin.close()
        self.assertIn("Then come back to this page.", got)
        self.assertNotIn("checks", got)

    def test_it_asks_only_once(self):
        small()
        first = lineage.columns()
        with mock.patch.object(lineage, "Copy", side_effect=AssertionError("nothing has changed")):
            self.assertIs(lineage.columns(), first)
        m = lineage.manifest()
        m["nodes"]["model.tiny.stg_bets"]["raw_code"] = STG.replace("payout, ", "")
        write("manifest", m)
        self.assertEqual(next(c for c in lineage.columns()["apps"][0]["columns"] if c["name"] == "payout")["gone"]["says"]["kind"], "nobody")

    def test_the_page_can_ask(self):
        small()
        s = game.load()
        with mock.patch.object(game, "load", return_value=s), mock.patch.object(game, "_require_open"):
            self.assertEqual(request("GET", "/api/missions/8.L/lineage")[1]["build"], None)
            self.assertEqual(sorted(request("GET", "/api/missions/8.L/columns")[1]), ["apps", "layers", "people", "sam", "tables"])
            self.assertEqual([request("GET", f"/api/missions/8.4/{x}")[0] for x in ("lineage", "columns")], [400, 400])
        self.assertNotEqual(request("GET", "/api/missions/8.L/lineage")[0], 200)


if __name__ == "__main__":
    unittest.main()
