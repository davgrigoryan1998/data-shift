"""Levels 2 to 4 on a real Postgres, and what Levels 6 and 7 add to the load script: every script and query in the
guides, run the way a player would run them, on the data that the Level 1 generator makes.

What the guides leave to the player is filled in here, once with the classic mistake and once right.
It starts throwaway Postgres containers, so it only runs when you ask for it: set DATASHIFT_DOCKER=1.
The two classes don't need each other: run them side by side to save time.
"""
import ast
import json
import os
import re
import subprocess
import sys
import textwrap
import time
import unittest
from unittest import mock

import duckdb
import psycopg

from tests import helpers, test_level5 as l5
from tests.helpers import DBT_EXE, REPO, blocks, failed
from tests.test_level4 import COHORTS, MART
from tests.test_level7 import VOLUME
from datashift import plans, sees
from datashift.checks import base, level2, level3, level4, level5, level7
from datashift.content import MISSIONS
from datashift.paths import ROOT

LAKE = "read_parquet('data/lake/bets/*/*.parquet', hive_partitioning = true)"
UPSERT = '''    con.execute("BEGIN")
    con.execute("DELETE FROM raw.bets WHERE bet_id IN (SELECT bet_id FROM changes)")
    con.execute("INSERT INTO raw.bets SELECT * FROM changes")
    con.execute("COMMIT")
'''


def run(*args: str, ok: bool = True, **env: str) -> str:
    p = subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True, timeout=120,
                       env={**os.environ, "PYTHONPATH": str(REPO), "PYTHONIOENCODING": "utf-8", **env})
    if (p.returncode == 0) != ok:
        raise AssertionError(f"{args} ended with {p.returncode}\n{p.stdout[-800:]}\n{p.stderr[-1500:]}")
    return p.stdout + p.stderr


def script(name: str, code: str) -> str:
    (ROOT / "pipelines" / name).write_text(code, encoding="utf-8")
    return f"pipelines/{name}"


def shell(sql: str, file: str = ":memory:") -> list[tuple]:
    """What the DuckDB terminal does in the project folder: `duckdb`, or `duckdb -readonly <file>`."""
    here = os.getcwd()
    os.chdir(ROOT)
    con = duckdb.connect(file, read_only=file != ":memory:")
    try:
        con.execute("SET TimeZone = 'UTC'")
        return con.execute(sql).fetchall()
    finally:
        con.close()
        os.chdir(here)


def warehouse(sql: str) -> list[tuple]:
    return shell(sql, "data/warehouse.duckdb")


def app(sql: str) -> list[tuple]:
    with base.connect() as conn:
        return conn.execute(sql).fetchall()


def change(*queries: str) -> None:
    """What a player changes in the app's database with DBeaver."""
    with psycopg.connect(**base.conn_params(), autocommit=True) as conn:
        for sql in queries:
            conn.execute(sql)


class Guides(unittest.TestCase):
    """A fresh project folder and a real Postgres, filled by the generator from Level 1 (as incident 1.B leaves it)."""

    @classmethod
    def setUpClass(cls):
        helpers.fresh_root("generator", "pipelines", "sql")
        helpers.start_postgres(cls)
        (ROOT / "generator/generate.py").write_text(helpers.generator("1.B"), encoding="utf-8")
        run("generator/generate.py", "--seed", "42", "--players", "5000", "--bets", "100000")

    def passes(self, rep) -> None:
        self.assertEqual(failed(rep), [])
        self.assertTrue(rep.passed)


@unittest.skipUnless(os.environ.get("DATASHIFT_DOCKER") == "1", "set DATASHIFT_DOCKER=1 to run it (it needs Docker)")
class LakeTest(Guides):
    def sees(self, mid: str, *steps: int) -> None:
        """What passes the checks has its ticks on the page too."""
        with mock.patch.object(sees, "QUIET", -60), mock.patch.object(sees, "_duckdb_app", return_value=False):
            self.assertEqual([n for n, s in sees.look(mid)["steps"].items() if s["done"]], list(steps), sees.look(mid))

    def test_level_2(self):
        # 2.2: the guide's three pieces, put where it says.
        top, main, copies = blocks("2.2", "python")
        export = top + main.replace('\n\n\nif __name__', "\n" + copies.rstrip() + '\n\n\nif __name__')
        self.assertIn("Found 100,000 bets in Postgres", run(script("export_bets.py", export)))
        self.passes(level2.export_files({}))
        self.sees("2.2", 1, 2, 3)
        line = (ROOT / "data/lake/raw/bets.csv").read_text().splitlines()
        self.assertEqual(line[0], blocks("2.2")[1].splitlines()[0])  # the header the guide shows
        self.assertRegex(line[1], r"^1,\d+,\d+,[\d.]+,[\d.]+,\w+,\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00,")
        schema = run("-c", re.search(r'python -c "(.*)"', "\n".join(blocks("2.2"))).group(1))
        for shown in blocks("2.2")[3].strip().splitlines():
            self.assertIn(shown, schema)
        # A failed connection must not print the password.
        out = run("pipelines/export_bets.py", ok=False, POSTGRES_PASSWORD="wrong-pw-42")
        self.assertIn("password authentication failed", out)
        self.assertNotIn("wrong-pw-42", out)

        # 2.3: the query of step 2, then the script with the player's part filled in.
        look, everything, one_month = blocks("2.3", "sql")
        self.assertEqual(len(shell(look)), 5)
        template = blocks("2.3", "python")[0]
        query = ("SELECT *, strftime(placed_at, '%Y-%m') AS placed_month\n"
                 "        FROM read_parquet('data/lake/raw/bets.parquet')")
        self.assertIn("-- your query goes here", template)
        good = template.replace("-- your query goes here", query)
        with self.assertRaisesRegex(AssertionError, "is not empty!"):
            for _ in range(2):
                run(script("partition_bets.py", good.replace(", OVERWRITE", "")))
        for _ in range(2):
            run(script("partition_bets.py", good))
        self.passes(level2.partitioned({}))
        self.sees("2.3", 3, 4)
        months = len(list((ROOT / "data/lake/bets").iterdir()))
        self.assertIn(f"Total Files Read: {months}", shell(everything)[0][1])
        self.assertIn("Total Files Read: 1 ", shell(one_month)[0][1])

        # 2.4
        count, per_month = blocks("2.4", "sql")
        self.assertEqual(shell(count), [(100000,)])
        self.assertEqual(len(shell(per_month)), months)
        (ROOT / "sql/2.4_lake_monthly.sql").write_text(
            "SELECT placed_month AS month, round(sum(stake - payout), 2) AS ggr, count(*) AS settled_bets, "
            f"round(100 * sum(stake - payout) / sum(stake), 2) AS margin_pct FROM {LAKE} "
            "WHERE status IN ('won', 'lost') GROUP BY placed_month ORDER BY placed_month;")
        self.passes(level2.lake_monthly({}))
        self.sees("2.4", 3)

        # 2.6: count the versions, clean the feed, and compare with the number the game asks for.
        versions, _, _, _, rows = blocks("2.6", "sql")
        self.assertEqual(len(shell(versions)), 2)
        run(script("clean_feed.py", helpers.clean_feed()))
        self.assertEqual(shell(rows), [(level2.feed_real_rounds(),)])
        self.passes(level2.clean_feed({}))
        self.sees("2.6", 4)

        # 2.B: run it, run it again, then Sam's fix and one month.
        run("pipelines/partition_bets.py")
        first = level2.incident_match({})
        self.passes(first)
        run("pipelines/partition_bets.py")
        second = level2.incident_rerun({"mark": first.extra["mark"]})
        self.passes(second)
        mark = second.extra["mark"]
        text = MISSIONS["2.B"]["phases"][2]["text"]
        for key in ("month", "start", "end"):
            text = text.replace("{{" + key + "}}", str(mark[key]))
        import psycopg
        with psycopg.connect(**base.conn_params()) as conn:
            conn.execute(re.search(r"```sql\n(.*?)```", text, re.S).group(1))
        option, folder = blocks("2.B", "python", phase=3)
        copy = good[good.index("con.execute('''"):good.index("print(")]
        month = copy.replace("con.execute('''", "con.execute(f'''").replace("*, strftime(placed_at, '%Y-%m') AS placed_month", "*")
        month = month.replace("bets.parquet')", "bets.parquet')\n        WHERE strftime(placed_at, '%Y-%m') = '{args.month}'")
        month = month.replace("'data/lake/bets' (FORMAT parquet, PARTITION_BY (placed_month), OVERWRITE)", "'{folder}/data_0.parquet' (FORMAT parquet)")
        both = "if args.month:\n" + textwrap.indent(folder + month, "    ") + "else:\n" + textwrap.indent(copy, "    ")
        script("partition_bets.py", option + good.replace(copy, both))
        run("pipelines/partition_bets.py", "--month", mark["month"])
        self.assertFalse(level2.incident_backfill({"mark": mark}).passed)  # the export is still the old one
        for command in re.findall(r"`python (pipelines/[^`]+)`", text):    # the guide's commands, in its order
            run(*command.split())
        self.passes(level2.incident_backfill({"mark": mark}))


@unittest.skipUnless(os.environ.get("DATASHIFT_DOCKER") == "1", "set DATASHIFT_DOCKER=1 to run it (it needs Docker)")
class WarehouseTest(Guides):
    """In this order: Level 4 works on the warehouse that Level 3 made."""

    def test_level_3(self):
        # 3.2: the guide's five pieces, one below the other.
        full = "\n\n".join(b.strip("\n") + "\n" for b in blocks("3.2", "python"))
        script("ingest_bets.py", "\n\n".join(blocks("3.2", "python")[:3]))
        self.assertEqual(helpers.try_it(helpers.tries("3.2")[0]), "100000")        # step 3: a first copy, before there's a main()
        script("ingest_bets.py", full)
        for _ in range(2):
            self.assertRegex(run("pipelines/ingest_bets.py", "--full"), r"Full load [\d-]+: 100,000 bets")
        log, count = blocks("3.2", "sql")
        self.assertEqual([r[:2] for r in warehouse(log)], [("full", 100000)] * 2)
        self.assertEqual(warehouse(count), [(100000,)])
        self.passes(level3.full_load({}))

        # 3.3: the activity, then the new mode. First without the delete, like many first tries.
        said = run("-m", "datashift.tools.app_activity")
        shown = re.search(r"`(Playline app activity done\..*?) …`", MISSIONS["3.3"]["body"]).group(1)
        self.assertIn(shown, said)
        function, _transaction, option = blocks("3.3", "python")
        self.assertIn("    # your upsert goes here\n", function)

        def with_upsert(upsert: str) -> str:
            code = full.replace("\n\ndef log_run", "\n\n" + function.replace("    # your upsert goes here\n", upsert) + "\n\ndef log_run")
            code = code.replace("    args = parser", option + "    args = parser")
            return code.replace("    else:\n", '''    elif args.incremental:
        rows = incremental_load(con, batch_id)
        log_run(con, batch_id, "incremental", rows)
        print(f"Incremental load {batch_id}: {rows:,} bets")
    else:
''')
        script("ingest_bets.py", with_upsert('    con.execute("INSERT INTO raw.bets SELECT * FROM changes")\n'))
        run("pipelines/ingest_bets.py", "--incremental")
        batches, twice = blocks("3.3", "sql")
        self.assertEqual(len(warehouse(twice)), 400)  # the guide's own query finds the mistake
        self.assertFalse(level3.incremental({}).passed)

        script("ingest_bets.py", with_upsert(UPSERT))
        run("pipelines/ingest_bets.py", "--full")
        for _ in range(2):
            run("-m", "datashift.tools.app_activity")
            self.assertRegex(run("pipelines/ingest_bets.py", "--incremental"), r": 700 bets")
        self.assertEqual(warehouse(twice), [])
        self.assertGreaterEqual(len(warehouse(batches)), 2)
        self.passes(level3.incremental({}))

        self.slow_queries()

        # 3.4
        zone, newest = blocks("3.4", "sql")
        self.assertEqual(zone.strip(), "SET TimeZone = 'UTC';")
        self.assertEqual(len(warehouse(newest)), 5)
        (ROOT / "sql/3.4_daily.sql").write_text("""
            WITH first AS (SELECT date_trunc('day', max(settled_at)) - INTERVAL 13 DAY AS since FROM raw.bets WHERE status IN ('won', 'lost'))
            SELECT strftime(settled_at, '%Y-%m-%d') AS day, count(*) AS settled_bets, round(sum(stake - payout), 2) AS ggr
            FROM raw.bets WHERE status IN ('won', 'lost') AND settled_at >= (SELECT since FROM first) GROUP BY day ORDER BY day;""")
        self.passes(level3.daily_numbers({}))

        # 3.B: the backdated settlements, the report that catches them, and the pipeline that no longer misses them.
        run("-m", "datashift.tools.app_activity", "--backdated")
        run("pipelines/ingest_bets.py", "--incremental")
        first = level3.incident_confirm({})
        self.passes(first)
        ask, compare, write = blocks("3.B", "python", phase=2)
        self.assertIn("if …:", compare)
        both = [ast.literal_eval(line) for line in run(script("reconcile.py", ask)).splitlines() if line.startswith("{")]
        self.assertGreater(both[1]["open"]["bets"], both[0]["open"]["bets"])
        for status in ("won", "lost"):
            self.assertLess(both[1][status]["bets"], both[0][status]["bets"])
        prints = "print(app)\nprint(warehouse)\n"
        self.assertIn(prints, ask)
        compare = compare.replace("if …:", "if app.get(status) != warehouse.get(status):")
        self.assertIn("ok: False", run(script("reconcile.py", ask.replace(prints, "\n" + compare + "\n" + write))))
        self.assertFalse(json.loads((ROOT / "data/state/reconcile.json").read_text())["ok"])
        second = level3.incident_reconcile({"mark": first.extra["mark"]})
        self.passes(second)
        script("ingest_bets.py", with_upsert(UPSERT).replace(
            "WHERE updated_at > ?", "WHERE updated_at > ? OR bet_id IN (SELECT bet_id FROM raw.bets WHERE status = 'open')"))
        load, again = [line.split()[1:] for line in blocks("3.B", phase=3)[0].splitlines()]
        self.assertGreater(int(re.search(r": ([\d,]+) bets", run(*load)).group(1).replace(",", "")), 700)
        self.assertIn("ok: True", run(*again))
        self.passes(level3.incident_repair({"mark": second.extra["mark"]}))

    def slow_queries(self):
        """3.E: every sentence of the guide about a plan, and the usual mistakes on the way."""
        page, first, day, calculation, most, newest, changes, used, status, lost, drop = blocks("3.E", "sql")
        steps = lambda sql: [s["name"] for s in plans.read([r[0] for r in app(sql)])["steps"]]

        def wrong(*words: str) -> None:
            rep = level3.indexes({})
            self.assertFalse(rep.passed)
            for text in words:
                self.assertIn(text, " | ".join(f"{label}: {detail}" for label, detail in failed(rep)))

        def index(*columns: str):
            change("DROP INDEX IF EXISTS try_it", f"CREATE INDEX try_it ON bets ({', '.join(columns)})")

        # Step 1: the plan in the guide is the one that the player sees. Postgres counts the rows by itself, about a minute after the generator.
        change("ANALYZE bets")
        wrong("Create it there (step 2)", "Run the `CREATE INDEX` from step 2", "Look at the `WHERE` of your load")
        before = plans.read([r[0] for r in app(page)])
        self.assertEqual(steps(page), ["Seq Scan", "Sort", "Limit"])
        bets = app("SELECT count(*) FROM bets WHERE player_id = 42")[0][0]          # 30, and the app's activity can add a few
        self.assertTrue(30 <= bets < 40, bets)
        self.assertEqual((before["steps"][0]["rows"], before["steps"][1]["rows"]), (bets, 5))
        self.assertEqual(before["say"][0]["tone"], "bad")
        self.assertTrue(1000 < before["pages"] < 1100, before["pages"])

        # Step 2, but first the wrong ways.
        index("player_id")
        wrong("`try_it` starts with the player, but `placed_at` isn't its second column")
        index("placed_at", "player_id")
        wrong("`try_it` is sorted by `placed_at` first")
        change("DROP INDEX try_it", first, first)               # a second time does no harm
        self.assertEqual(steps(page), ["Index Scan Backward", "Limit"])
        after = plans.read([r[0] for r in app(page)])
        self.assertEqual((after["pages"], after["say"][0]["tone"]), (8, "good"))

        # Step 3: the index is there, and Postgres doesn't take it.
        for sql in (day, calculation, most):
            self.assertEqual(steps(sql), ["Seq Scan"], sql)
        self.assertIn("calculates something", plans.read([r[0] for r in app(calculation)])["say"][0]["fix"])
        share = app("SELECT avg((player_id > 1000)::int) FROM bets")[0][0]
        self.assertTrue(0.75 < share < 0.85, share)             # "four of five bets"

        # Step 4: the player's own index, and the load that uses it.
        file = ROOT / level3.INDEX_FILE
        file.write_text(first, encoding="utf-8")
        run("-m", "datashift.tools.app_activity")
        mark = warehouse(newest)[0][0]
        changes = re.sub(r"'[^']*'", f"'{mark.isoformat(' ')}'", changes)
        self.assertEqual(plans.read([r[0] for r in app(changes)])["steps"][0] | {"ms": 0, "pages": 0, "text": "", "guess": 0},
                         {"name": "Seq Scan", "on": "bets", "text": "", "rows": 700, "of": app("SELECT count(*) FROM bets")[0][0], "guess": 0, "pages": 0, "loops": 1, "ms": 0})
        index("placed_at", "updated_at")
        wrong("`try_it` has `updated_at`, but not as its first column", "Run `python pipelines/ingest_bets.py --incremental`")
        index("date(updated_at AT TIME ZONE 'UTC')")
        wrong("`try_it` is sorted by a calculation")
        mine = "CREATE INDEX bets_updated_idx ON bets (updated_at);"
        change("DROP INDEX try_it", mine)
        self.assertEqual(steps(changes), ["Bitmap Index Scan", "Bitmap Heap Scan"])
        found = app(changes)
        self.assertTrue(100 < plans.read([r[0] for r in found])["pages"] < 400, "\n".join(r[0] for r in found))
        wrong("There's no `CREATE INDEX … ON bets (updated_at)` in it")
        file.write_text(first + mine, encoding="utf-8")
        wrong("Your load has fetched the newest changes")

        def uses() -> int:
            time.sleep(1.5)                                     # Postgres writes these numbers down with a small delay
            return {name: n for name, n, _size in app(used)}["bets_updated_idx"]
        count = uses()
        self.assertRegex(run("pipelines/ingest_bets.py", "--incremental"), r": 700 bets")
        self.assertGreater(uses(), count)
        self.passes(level3.indexes({}))

        # Step 5: an index that nobody uses.
        change(status)
        self.assertEqual(steps(lost), ["Seq Scan"])
        wrong("`bets_status_idx`: no query uses it. Remove it with `DROP INDEX bets_status_idx;`")
        change(drop)
        index("player_id")
        wrong("`try_it`: `bets_player_placed_idx` can do the same")
        change("DROP INDEX try_it", "ANALYZE bets")
        self.assertEqual([steps(sql) for sql in (day, calculation, most)], [["Seq Scan"]] * 3)
        rep = level3.indexes({})
        self.passes(rep)
        self.assertRegex(" ".join(str(i["detail"]) for i in rep.items), r"\b\d\d? pages instead of 1,0\d\d")

    def test_level_4(self):
        # 4.2: connect() from 3.2, and one statement per table.
        connect = blocks("3.2", "python")[0]
        code = connect + '''
con = connect(WAREHOUSE)
con.execute("CREATE SCHEMA IF NOT EXISTS raw")
for table in ("players", "games"):
    con.execute(f"CREATE OR REPLACE TABLE raw.{table} AS SELECT * FROM pg.public.{table}")
'''
        script("ingest_dims.py", code)
        for _ in range(2):
            run("pipelines/ingest_dims.py")
        self.passes(level4.dims_loaded({}))
        self.assertEqual(len(warehouse(blocks("4.2", "sql")[0])), 8)

        # 4.3: one row per day, the window around it, and the last 30 days.
        zone, daily, window = blocks("4.3", "sql")
        self.assertEqual(zone.strip(), "SET TimeZone = 'UTC';")
        self.assertEqual(len(warehouse(daily)), 5)
        per_day = daily[:daily.index("ORDER BY")]
        rolling = f"""WITH daily AS ({per_day}),
            averages AS (SELECT day, ggr, {window} AS a FROM daily)
            SELECT strftime(day, '%Y-%m-%d') AS day, round(ggr, 2) AS ggr, round(a, 2) AS ggr_7d_avg
            FROM averages WHERE day > (SELECT max(day) FROM daily) - 30 ORDER BY day"""
        (ROOT / "sql/4.3_rolling.sql").write_text(rolling)
        self.passes(level4.rolling_ggr({}))
        too_early = rolling.replace("AS a FROM daily)", "AS a FROM daily WHERE day > (SELECT max(day) FROM daily) - 30)")
        (ROOT / "sql/4.3_rolling.sql").write_text(too_early)
        self.assertFalse(level4.rolling_ggr({}).passed)
        first, last = (list(zip(warehouse(rolling), warehouse(too_early)))[i] for i in (0, -1))
        self.assertNotEqual(*first)   # what the hint says: only the first days are wrong
        self.assertEqual(*last)

        # 4.4: the guide's first version, and the table that Daniel wants.
        _zone, cohorts, activity, back = blocks("4.4", "sql")
        sizes = warehouse(cohorts)
        self.assertEqual(sum(n for _, n in sizes), 5000)
        active = warehouse(activity)   # "the months in which player 1 placed bets, then player 2", each month once
        self.assertEqual((active[0][0], active, len(set(active))), (1, sorted(active), 10))
        counts = {month: (players, again) for month, players, again in warehouse(back)}
        self.assertEqual({m: n for m, (n, _) in counts.items()}, dict(sizes))
        (ROOT / "sql/4.4_cohorts.sql").write_text(COHORTS)
        self.passes(level4.cohorts({}))
        for cohort, players, month_1, _m2, _m3 in warehouse(COHORTS):
            n, again = next(v for m, v in counts.items() if f"{m:%Y-%m}" == cohort)
            self.assertEqual((players, float(month_1)), (n, round(100 * again / n, 2)))

        # 7.3
        (ROOT / "sql/7.3_volume.sql").write_text(VOLUME)
        self.passes(level7.volume({}))

        # 4.B
        script("build_marts.py", f'import duckdb\ncon = duckdb.connect("data/warehouse.duckdb")\ncon.execute("SET TimeZone = \'UTC\'")\ncon.execute("""{MART}""")\n')
        run("pipelines/build_marts.py")
        first = level4.mart_built({})
        self.passes(first)
        mark = first.extra["mark"]
        dashboard = rolling.replace(per_day, "SELECT day, ggr FROM marts.daily_ggr")
        for sql, table in ((rolling, "warehouse.raw.bets"), (dashboard, "warehouse.marts.daily_ggr")):
            tables = re.findall(r"Table:\s+(\S+)", warehouse("EXPLAIN " + sql)[0][1])
            self.assertEqual(set(tables), {table})   # the guide says to look for this line
        (ROOT / "sql/4.B_dashboard.sql").write_text(dashboard)
        self.passes(level4.dashboard_on_mart({"mark": mark}))
        for command in blocks("4.B", phase=3)[0].splitlines():
            run(*command.split()[1:])
        self.passes(level4.mart_fresh({"mark": mark}))

        # 6.2: the same script finds the database through POSTGRES_HOST.
        line = next(b for b in blocks("6.2", "python") if "address" in b).strip()
        old = 'address = (f"host=localhost port={os.getenv(\'POSTGRES_PORT\', \'5432\')} "'
        self.assertIn(old, code)
        script("ingest_dims.py", code.replace(old, line))
        run("pipelines/ingest_dims.py")
        out = run("pipelines/ingest_dims.py", ok=False, POSTGRES_HOST="no-such-host.invalid")
        self.assertIn('could not translate host name "no-such-host.invalid"', out)   # what 6.4 shows in the log

        # 6.3: the load takes the id of an Airflow run, and still makes its own without one.
        load = (ROOT / "pipelines/ingest_bets.py").read_text(encoding="utf-8")
        option, batch = blocks("6.3", "python")[:2]
        old = next(line for line in load.splitlines(True) if line.startswith("    batch_id = "))
        load = load.replace("    args = parser", option + "    args = parser").replace(old, batch)
        script("ingest_bets.py", load)
        command = next(b for b in blocks("6.3") if "--batch-id" in b).split()[1:]
        self.assertIn(command[-1], run(*command))
        newest = blocks("6.3", "sql")[0]
        self.assertEqual(warehouse(newest)[0][:2], (command[-1], "incremental"))
        self.assertRegex(run("pipelines/ingest_bets.py", "--incremental"), r"load \d{8}-\d{6}:")


@unittest.skipUnless(os.environ.get("DATASHIFT_DOCKER") == "1" and DBT_EXE, "set DATASHIFT_DOCKER=1 to run it (it needs Docker and dbt)")
class HistoryTest(Guides, helpers.DbtProject):
    """5.H from the app to the report: players move in Postgres, and the old numbers come back."""

    def test_the_players_move(self):
        script("ingest_bets.py", "\n\n".join(b.strip("\n") + "\n" for b in blocks("3.2", "python")))
        run("pipelines/ingest_bets.py", "--full")
        script("ingest_dims.py", "from ingest_bets import connect, WAREHOUSE\ncon = connect(WAREHOUSE)\n"
               "for t in ('players', 'games'):\n    con.execute(f'CREATE OR REPLACE TABLE raw.{t} AS SELECT * FROM pg.public.{t}')\n")
        run("pipelines/ingest_dims.py")
        for rel, text in {"dbt_project.yml": l5.PROJECT_MARTS, "profiles.yml": l5.PROFILES, "models/staging/_sources.yml": l5.SOURCES, "models/staging/_models.yml": l5.STG_TESTS,
                          "models/staging/stg_bets.sql": l5.STG_BETS, "models/staging/stg_games.sql": l5.STG_GAMES, "models/staging/stg_players.sql": l5.STG_PLAYERS_DATED,
                          "models/marts/_models.yml": l5.MARTS_TESTS, "models/marts/dim_players.sql": l5.DIM_PLAYERS, "models/marts/dim_games.sql": l5.DIM_GAMES,
                          "models/marts/fct_bets.sql": l5.FCT_BETS, "snapshots/players_history.yml": l5.SNAPSHOT}.items():
            self.write(rel, text)
        self.shows(next(b for b in blocks("5.H") if "OK 5000" in b), self.build())
        before, people = warehouse(l5.REPORT), dict(app("SELECT player_id, country FROM players"))

        # Step 3, with the guide's own commands. Then the same players could move again: every version gets a later time.
        moves = next(b for b in blocks("5.H") if "--moves" in b).splitlines()[:2]
        self.assertIn("150 players moved to another country", run(*moves[0].split()[1:]))
        now = dict(app("SELECT player_id, country FROM players"))
        self.assertEqual(sum(now[p] != c for p, c in people.items()), 150)
        self.assertEqual(set(now.values()), set(people.values()))
        run(*moves[1].split()[1:])
        self.assertIn("[OK 150 in ", self.build().stdout)
        self.assertNotEqual(warehouse(l5.REPORT), before)
        newest = app("SELECT max(updated_at), (SELECT max(updated_at) FROM bets) FROM players")[0]
        self.assertGreater(*newest)
        run("-m", "datashift.tools.app_activity", "--moves")
        self.assertEqual(app(f"SELECT count(*) FROM players WHERE updated_at > '{newest[0]}'"), [(150,)])
        run("pipelines/ingest_dims.py")

        for rel, text in l5.HISTORY_FILES.items():
            self.write(rel, text)
        self.build()
        self.assertEqual(warehouse(l5.REPORT_AGAIN), before)
        self.passes(level5.history_kept({}))


if __name__ == "__main__":
    unittest.main()
