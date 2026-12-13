"""Level 3 checks against a reference ingestion pipeline, with switches for the classic mistakes."""
import json
import time
import unittest

import duckdb

from tests import helpers
from datashift.checks import level3, sqlgrade
from datashift.paths import ROOT

WH = ROOT / "data" / "warehouse.duckdb"


class Level3Test(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("pipelines", "notes", "sql", "data/state")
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
        (ROOT / "notes" / "3.2-full-load.md").write_text(" ".join(["word"] * 30))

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
