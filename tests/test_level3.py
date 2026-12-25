"""Level 3 checks against a reference ingestion pipeline, with switches for the classic mistakes."""
import json
import struct
import subprocess
import sys
import time
import unittest
from unittest import mock

import duckdb

from tests import helpers
from datashift.checks import level3, sqlgrade
from datashift.content import MISSIONS
from datashift.paths import ROOT

WH = ROOT / "data" / "warehouse.duckdb"


class WarehouseInUseTest(unittest.TestCase):
    """DuckDB lets only one program write. When the checks can't open the file, they say who has it."""

    def test_a_script_that_is_still_running(self):
        helpers.fresh_root("data")
        code = "import duckdb, sys; con = duckdb.connect(sys.argv[1]); print('open', flush=True); sys.stdin.read()"
        with subprocess.Popen([sys.executable, "-c", code, str(WH)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              text=True) as script:
            self.assertEqual(script.stdout.readline().strip(), "open")
            with self.assertRaisesRegex(RuntimeError, "One of your Python scripts is still working"):
                sqlgrade.open_warehouse()
            script.communicate()                     # its input ends, and so does the script
        sqlgrade.open_warehouse().close()            # now the same call works

    def test_every_program_that_the_game_uses(self):
        windows = 'IO Error: Cannot open file "w.duckdb": It is being used by another process.\n\nFile is already open in \n%s (PID 4321)'
        linux = 'IO Error: Could not set lock on file "w.duckdb": Conflicting lock is held in %s (PID 4321). See also https://duckdb.org'
        for error, program, words in [
            (windows, r"C:\Program Files\DBeaver\dbeaver.exe", "Disconnect"),
            (windows, r"C:\Users\you\AppData\Local\Microsoft\WinGet\Links\duckdb.exe", ".quit"),
            (windows, r"C:\Windows\System32\dllhost.exe", "Airflow"),
            (windows, r"C:\Tools\something.exe", "another program"),
            (linux, "/usr/bin/python3.13", "Python scripts"),
        ]:
            with self.subTest(program):
                self.assertIn(words, sqlgrade._in_use(error % program))
        self.assertIn("another program", sqlgrade._in_use("Cannot open file: it is being used by another process."))

    def test_a_warehouse_from_a_newer_duckdb(self):
        """Airflow's container has its own DuckDB, and it can be newer. Here only the number in the file's header is newer."""
        helpers.fresh_root("data")
        duckdb.connect(str(WH)).close()
        raw = bytearray(WH.read_bytes())
        self.assertEqual(raw[8:12], b"DUCK")
        checksum, before = struct.unpack_from("<QQ", raw)
        struct.pack_into("<I", raw, 12, struct.unpack_from("<I", raw, 12)[0] + 5)
        after = struct.unpack_from("<Q", raw, 8)[0]
        for part in (before, after):   # take the old value out of the header's checksum, and put the new one in
            checksum ^= part * 0xBF58476D1CE4E5B9 % 2**64
        struct.pack_into("<Q", raw, 0, checksum)
        WH.write_bytes(raw)
        with self.assertRaisesRegex(RuntimeError, "newer DuckDB .* pip install --upgrade duckdb"):
            sqlgrade.open_warehouse()


class Level3Test(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("pipelines", "sql", "data/state")
        self.src = src = helpers.make_source()

        def snap(conn):
            n, u, s, p, m = src.execute("SELECT count(*), count(DISTINCT bet_id), sum(stake), sum(payout), max(updated_at) FROM bets").fetchall()[0]
            return {"count": n, "unique": u, "stake": float(s), "payout": float(p), "max_updated": m,
                    "status": dict(src.execute("SELECT status, count(*) FROM bets GROUP BY 1").fetchall())}

        self._saved = (level3._db, level3._pg_snapshot, level3._pg_statuses, sqlgrade._reference)
        level3._db = lambda rep: helpers.FakeConn()
        level3._pg_snapshot = snap
        level3._pg_statuses = lambda conn: dict(src.execute("SELECT bet_id, status FROM bets").fetchall())
        sqlgrade._reference = lambda rep, ref: sqlgrade._run_duck(src, helpers.pg_to_duck(ref))
        (ROOT / "pipelines" / "ingest_bets.py").write_text("# reference\n")
        (ROOT / "pipelines" / "reconcile.py").write_text("# reference\n")

    def tearDown(self):
        level3._db, level3._pg_snapshot, level3._pg_statuses, sqlgrade._reference = self._saved

    # ---------------------------------------------------------------- what a player does
    def activity(self, n_new=300, n_settle=400):
        base, max_id = self.src.execute("SELECT max(updated_at) + INTERVAL 1 HOUR, max(bet_id) FROM bets").fetchall()[0]
        self.src.execute(f"""UPDATE bets SET status = CASE WHEN bet_id % 2 = 0 THEN 'won' ELSE 'lost' END,
                             payout = CASE WHEN bet_id % 2 = 0 THEN stake * 2 ELSE 0 END,
                             settled_at = TIMESTAMPTZ '{base}', updated_at = TIMESTAMPTZ '{base}'
                             WHERE bet_id IN (SELECT bet_id FROM bets WHERE status = 'open' ORDER BY placed_at LIMIT {n_settle})""")
        self.src.execute(f"""INSERT INTO bets SELECT {max_id} + i, 5, 3, 4.00, 0, 'open', TIMESTAMPTZ '{base}' + INTERVAL 1 HOUR,
                             NULL, TIMESTAMPTZ '{base}' + INTERVAL 1 HOUR FROM range(1, {n_new} + 1) t(i)""")

    def backdated(self, n=120):
        con = duckdb.connect(str(WH), read_only=True)
        mark = con.execute("SELECT watermark FROM raw._loads ORDER BY loaded_at DESC LIMIT 1").fetchall()[0][0]
        con.close()
        self.src.execute(f"""UPDATE bets SET status = 'won', payout = stake * 2, settled_at = placed_at + INTERVAL 1 HOUR,
                             updated_at = placed_at + INTERVAL 1 HOUR
                             WHERE bet_id IN (SELECT bet_id FROM bets WHERE status = 'open'
                                              AND placed_at < TIMESTAMPTZ '{mark}' - INTERVAL 2 HOUR ORDER BY bet_id LIMIT {n})""")

    def ingest(self, mode, recheck_open=False, insert_only=False, clock_watermark=False):
        wh = duckdb.connect(str(WH))
        wh.execute("SET TimeZone = 'UTC'")
        wh.execute("CREATE SCHEMA IF NOT EXISTS raw")
        wh.execute("CREATE TABLE IF NOT EXISTS raw._loads (batch_id VARCHAR, mode VARCHAR, rows_loaded BIGINT, watermark TIMESTAMPTZ, loaded_at TIMESTAMPTZ)")
        batch = f"b{time.time_ns()}"
        if mode == "full":
            wh.register("src", helpers.arrow(self.src, "SELECT * FROM bets"))
            wh.execute(f"CREATE OR REPLACE TABLE raw.bets AS SELECT *, now() AS _loaded_at, '{batch}' AS _batch_id FROM src")
            n = wh.execute("SELECT count(*) FROM raw.bets").fetchall()[0][0]
        else:
            wm = wh.execute("SELECT watermark FROM raw._loads ORDER BY loaded_at DESC LIMIT 1").fetchall()[0][0]
            cond = f"updated_at > TIMESTAMPTZ '{wm}'"
            if recheck_open:
                ids = [r[0] for r in wh.execute("SELECT bet_id FROM raw.bets WHERE status = 'open'").fetchall()]
                if ids:
                    cond += f" OR bet_id IN ({','.join(map(str, ids))})"
            wh.register("src", helpers.arrow(self.src, f"SELECT * FROM bets WHERE {cond}"))
            wh.execute(f"CREATE TEMP TABLE changes AS SELECT *, now() AS _loaded_at, '{batch}' AS _batch_id FROM src")
            n = wh.execute("SELECT count(*) FROM changes").fetchall()[0][0]
            wh.execute("BEGIN")
            if not insert_only:
                wh.execute("DELETE FROM raw.bets WHERE bet_id IN (SELECT bet_id FROM changes)")
            wh.execute("INSERT INTO raw.bets SELECT * FROM changes")
            wh.execute("COMMIT")
        wmark = "now()" if clock_watermark else "(SELECT max(updated_at) FROM raw.bets)"
        wh.execute(f"INSERT INTO raw._loads SELECT '{batch}', '{mode}', {n}, {wmark}, now()")
        wh.close()
        time.sleep(0.01)

    def reconcile(self):
        wh = duckdb.connect(str(WH), read_only=True)
        a = {s: (c, float(p)) for s, c, p in wh.execute("SELECT status, count(*), sum(payout) FROM raw.bets GROUP BY 1").fetchall()}
        wh.close()
        b = {s: (c, float(p)) for s, c, p in self.src.execute("SELECT status, count(*), sum(payout) FROM bets GROUP BY 1").fetchall()}
        diffs = sorted(s for s in set(a) | set(b) if a.get(s) != b.get(s))
        (ROOT / "data/state/reconcile.json").write_text(json.dumps({"ok": not diffs, "differences": diffs}))
        time.sleep(0.01)

    # ---------------------------------------------------------------- tests
    def test_full_load(self):
        self.assertFalse(level3.full_load({}).passed)
        self.ingest("full")
        rep = level3.full_load({})
        self.assertTrue(rep.passed, [c for c in rep.items if not c["ok"]])

    def test_incremental_and_its_classic_mistakes(self):
        self.ingest("full")
        r = level3.incremental({})
        self.assertFalse(r.passed)
        self.assertTrue(r.extra.get("no_harm"))  # no activity yet is not the player's mistake
        self.activity()
        self.ingest("incremental", insert_only=True)
        self.assertIn("duplicate", level3.incremental({}).items[-1]["detail"])
        self.ingest("full")
        self.activity()
        self.ingest("incremental", clock_watermark=True)
        self.assertFalse(level3.incremental({}).passed)
        self.ingest("full")
        self.activity()
        self.ingest("incremental")
        rep = level3.incremental({})
        self.assertTrue(rep.passed, [c for c in rep.items if not c["ok"]])

    def test_indexes_and_their_classic_mistakes(self):
        """3.E. tests/test_guides.py does the same on a real Postgres. Here, only its answers are made up."""
        key, page, load = {"bets_pkey": ["bet_id"]}, {"bets_player_placed_idx": ["player_id", "placed_at"]}, {"mine": ["updated_at"]}
        first, second = "CREATE INDEX IF NOT EXISTS bets_player_placed_idx ON bets (player_id, placed_at);\n", "create index mine on public.bets (updated_at desc);\n"
        file = ROOT / level3.INDEX_FILE

        def look(have: dict, text: str | None = first + second, takes: bool = True) -> dict[str, str]:
            """The lines that aren't green yet, for these indexes and this file."""
            file.unlink(missing_ok=True)
            if text is not None:
                file.write_text(text, encoding="utf-8")

            def plan(_conn, sql, _params):
                good = next((n for n, cols in have.items() if cols[0] == ("player_id" if sql == level3.START_PAGE else "updated_at")), "")
                return {"steps": ["Limit", "Index Scan"] if takes else ["Limit", "Sort", "Seq Scan"], "indexes": [good] if takes else [], "pages": 8}
            with mock.patch.multiple(level3, _indexes=lambda _conn: have, _plan=plan, _sizes=lambda _conn: {"pages": 1056, "player": 42, "since": None}):
                rep = level3.indexes({})
            self.assertEqual(rep.passed, not helpers.failed(rep))
            return dict(helpers.failed(rep))

        self.ingest("full")
        self.assertEqual(look(key | page | load), {})
        self.assertEqual(list(look(key, None)), [f"File at `{level3.INDEX_FILE}`", "An index for the five newest bets of a player", "An index for the changed bets"])
        for wrong, label, words in [
            ({"a": ["player_id"]} | load, "An index for the five newest bets of a player", "`DROP INDEX a;`, and create one on `(player_id, placed_at)`"),
            ({"a": ["player_id", "game_id", "placed_at"]} | load, "An index for the five newest bets of a player", "`placed_at` isn't its second column"),
            ({"a": ["placed_at", "player_id"]} | load, "An index for the five newest bets of a player", "`DROP INDEX a;`, and turn the two columns around"),
            ({"a": ["placed_at"]} | load, "An index for the five newest bets of a player", "Run the `CREATE INDEX` from step 2"),
            (page | {"a": ["status", "updated_at"]}, "An index for the changed bets", "not as its first column"),
            (page | {"a": ["date(updated_at)"]}, "An index for the changed bets", "sorted by a calculation"),
            (page, "An index for the changed bets", "Look at the `WHERE` of your load"),
            (page | load | {"s": ["status"]}, "No index that nobody needs", "DROP INDEX s;"),
            (page | load | {"p": ["player_id"]}, "No index that nobody needs", "`bets_player_placed_idx` can do the same"),
            (page | load | {"mine2": ["updated_at"]}, "No index that nobody needs", "DROP INDEX mine2;"),
        ]:
            with self.subTest(words):
                self.assertIn(words, look(key | wrong)[label])
        self.assertEqual(list(look(key | page | load | {"later": ["settled_at"], "games": ["game_id", "placed_at"]})), [])     # it may have a reason
        self.assertEqual(list(look(key | page | load, takes=False)), ["Postgres uses it for the start page", "Postgres uses it for your load"])
        self.assertIn("ON bets (updated_at)", look(key | page | load, first)["Your file creates both of them"])
        self.assertIn("ON bets (player_id, placed_at)", look(key | page | load, "-- " + first + second)["Your file creates both of them"])
        self.activity()
        self.assertIn("ingest_bets.py --incremental", look(key | page | load)["Your load has fetched the newest changes"])

    def test_every_way_to_write_an_index(self):
        for text, columns in [
            (MISSIONS["3.E"]["hints"][0]["text"], ["updated_at"]),
            ('CREATE INDEX x ON "public"."bets" ("player_id", "placed_at" DESC NULLS LAST);', ["player_id", "placed_at"]),
            ("create unique index concurrently if not exists x\n  on public.bets using btree (updated_at)", ["updated_at"]),
            ("CREATE INDEX ON bets (date(updated_at), stake) INCLUDE (payout);", ["date(updated_at)", "stake"]),
            ("CREATE INDEX x ON ONLY bets(player_id,placed_at) -- the newest first", ["player_id", "placed_at"]),
        ]:
            self.assertEqual(level3._in_file(text), [columns], text)
        for text in ("", "/* CREATE INDEX x ON bets (updated_at); */", "CREATE INDEX x ON players (country);", "DROP INDEX x; SELECT * FROM bets (updated_at)", "CREATE INDEX x ON bets_old (updated_at);"):
            self.assertEqual(level3._in_file(text), [], text)

    def test_daily_sql_on_the_warehouse(self):
        self.ingest("full")
        f = ROOT / "sql" / "3.4_daily.sql"
        f.write_text("""WITH last AS (SELECT date_trunc('day', max(settled_at)) - INTERVAL 13 DAY AS since FROM raw.bets WHERE status IN ('won', 'lost'))
                        SELECT strftime(settled_at, '%Y-%m-%d') AS day, count(*) AS settled_bets, round(sum(stake - payout), 2) AS ggr
                        FROM raw.bets, last WHERE status IN ('won', 'lost') AND settled_at >= last.since GROUP BY 1 ORDER BY 1""")
        self.assertTrue(level3.daily_numbers({}).passed)
        f.write_text("SELECT strftime(placed_at, '%Y-%m-%d') AS day, count(*) AS settled_bets, 0 AS ggr FROM raw.bets GROUP BY 1")
        self.assertFalse(level3.daily_numbers({}).passed)

    def test_incident_backdated_settlements(self):
        self.ingest("full")
        self.activity()
        self.ingest("incremental")
        self.assertTrue(level3.incident_confirm({}).extra.get("no_harm"))  # nothing wrong yet
        self.backdated()
        self.ingest("incremental")
        r1 = level3.incident_confirm({})
        self.assertTrue(r1.passed)
        mark = r1.extra["mark"]
        time.sleep(0.02)
        (ROOT / "data/state/reconcile.json").write_text(json.dumps({"ok": True}))
        self.assertFalse(level3.incident_reconcile({"mark": mark}).passed)  # a report that misses the problem
        self.reconcile()
        r2 = level3.incident_reconcile({"mark": mark})
        self.assertTrue(r2.passed)
        mark = r2.extra["mark"]
        time.sleep(0.02)
        self.ingest("incremental")
        self.reconcile()
        self.assertFalse(level3.incident_repair({"mark": mark}).passed)  # the same pipeline still misses them
        self.ingest("incremental", recheck_open=True)
        self.reconcile()
        rep = level3.incident_repair({"mark": mark})
        self.assertTrue(rep.passed, [c for c in rep.items if not c["ok"]])


if __name__ == "__main__":
    unittest.main()
