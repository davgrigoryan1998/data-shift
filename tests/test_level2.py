"""Level 2 checks against reference solutions and classic mistakes."""
import shutil
import time
import unittest

import pyarrow.parquet as pq

from tests import helpers
from datashift.checks import level2, sqlgrade
from datashift.paths import ROOT

PART = ("COPY (SELECT *, strftime(placed_at, '%Y-%m') AS placed_month FROM read_parquet('data/lake/raw/bets.parquet')) "
        "TO 'data/lake/bets' (FORMAT parquet, PARTITION_BY (placed_month), OVERWRITE)")


class Level2Test(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("pipelines", "sql", "data/lake/raw")
        self.src = helpers.make_source()
        src = self.src

        def totals(conn):
            n, s, p, o = src.execute("SELECT count(*), sum(stake), sum(payout), count(*) FILTER (WHERE status = 'open') FROM bets").fetchall()[0]
            return {"count": n, "stake": s, "payout": p, "open": o}

        def months(conn):
            return {m: [n, float(s), float(p), c] for m, n, s, p, c in src.execute("""
                SELECT strftime(placed_at, '%Y-%m'), count(*), sum(stake), sum(payout), count(*) FILTER (WHERE status = 'cancelled')
                FROM bets GROUP BY 1 ORDER BY 1""").fetchall()}

        self._saved = (level2._db, level2._db_totals, level2._db_months, sqlgrade._reference)
        level2._db = lambda rep: helpers.FakeConn()
        level2._db_totals = totals
        level2._db_months = months
        sqlgrade._reference = lambda rep, ref: sqlgrade._run_duck(src, helpers.pg_to_duck(ref))
        for name in ("export_bets.py", "partition_bets.py", "clean_feed.py"):
            (ROOT / "pipelines" / name).write_text("# reference\n")
        helpers.run_in_root(src, "COPY (SELECT * FROM bets ORDER BY bet_id) TO 'data/lake/raw/bets.parquet' (FORMAT parquet)")

    def tearDown(self):
        level2._db, level2._db_totals, level2._db_months, sqlgrade._reference = self._saved

    def test_export_csv_and_parquet(self):
        helpers.run_in_root(self.src, "COPY (SELECT * FROM bets ORDER BY bet_id) TO 'data/lake/raw/bets.csv' (HEADER)")
        rep = level2.export_files({})
        self.assertTrue(rep.passed, rep.items)
        # The in-game question reads the ratio from the player's own two files.
        ratio = level2.export_size_ratio()
        self.assertAlmostEqual(ratio, (ROOT / "data/lake/raw/bets.csv").stat().st_size
                               / (ROOT / "data/lake/raw/bets.parquet").stat().st_size)
        (ROOT / "data/lake/raw/bets.csv").unlink()
        with self.assertRaises(level2.NotReady):
            level2.export_size_ratio()

    def test_partitions_and_the_append_bug(self):
        helpers.run_in_root(self.src, PART)
        self.assertTrue(level2.partitioned({}).passed)
        shutil.rmtree(ROOT / "data/lake/bets")
        tbl = helpers.arrow(self.src, "SELECT *, strftime(placed_at, '%Y-%m') AS placed_month FROM bets")
        pq.write_to_dataset(tbl, str(ROOT / "data/lake/bets"), partition_cols=["placed_month"])
        pq.write_to_dataset(tbl, str(ROOT / "data/lake/bets"), partition_cols=["placed_month"])
        rep = level2.partitioned({})
        self.assertFalse(rep.passed)
        self.assertIn("duplicates", rep.items[-1]["detail"])

    def test_lake_sql(self):
        helpers.run_in_root(self.src, PART)
        f = ROOT / "sql" / "2.4_lake_monthly.sql"
        f.write_text("""SELECT placed_month AS month, round(sum(stake - payout), 2) AS ggr, count(*) AS settled_bets,
                        round(100 * sum(stake - payout) / sum(stake), 2) AS margin_pct
                        FROM read_parquet('data/lake/bets/*/*.parquet', hive_partitioning = true)
                        WHERE status IN ('won', 'lost') GROUP BY 1 ORDER BY 1""")
        self.assertTrue(level2.lake_monthly({}).passed)
        f.write_text("SELECT 1 AS month FROM bets")
        self.assertFalse(level2.lake_monthly({}).passed)

    def test_partner_feed(self):
        good = """COPY (SELECT round_id, CAST(ts AS TIMESTAMPTZ) AS played_at, coalesce(player.id, player_id) AS player_id,
                         coalesce(game.code, game_code) AS game_code,
                         CAST(coalesce(CAST(bet.amount AS DECIMAL(10,2)), bet_cents / 100) AS DECIMAL(10,2)) AS stake,
                         CAST(coalesce(CAST(win.amount AS DECIMAL(10,2)), win_cents / 100, 0) AS DECIMAL(10,2)) AS win, schema_version
                  FROM read_json('inbox/spinforge_rounds_2026-11-29.jsonl', union_by_name = true)
                  WHERE test IS NULL OR NOT test QUALIFY row_number() OVER (PARTITION BY round_id) = 1
                ) TO 'data/lake/provider_rounds.parquet' (FORMAT parquet)"""
        helpers.run_in_root(self.src, good)
        rep = level2.clean_feed({})
        self.assertTrue(rep.passed, [c for c in rep.items if not c["ok"]])
        # The in-game questions: the expected row count is exactly what a correct cleaning produces.
        rows = pq.read_metadata(str(ROOT / "data/lake/provider_rounds.parquet")).num_rows
        self.assertEqual(level2.feed_real_rounds(), rows)
        self.assertEqual(level2.feed_repeated_ids(), 67)
        naive = good.replace("bet_cents / 100", "bet_cents").replace("WHERE test IS NULL OR NOT test QUALIFY row_number() OVER (PARTITION BY round_id) = 1", "")
        helpers.run_in_root(self.src, naive)
        failed = {c["label"] for c in level2.clean_feed({}).items if not c["ok"]}
        self.assertTrue(any("duplicates" in f for f in failed))
        self.assertTrue(any("test rounds" in f for f in failed))
        self.assertTrue(any("Money" in f for f in failed))

    def test_the_guide_of_the_partner_feed(self):
        """2.6: what the guide shows is what DuckDB says, and its steps lead to a table that passes."""
        ask = lambda sql: helpers.run_in_root(self.src, sql)
        versions, flag, both, tidy, _ = helpers.blocks("2.6", "sql")
        self.assertEqual(len(ask(versions)), 2)
        self.assertEqual({t for t, _ in ask(flag)}, {True, None})
        rows = {r[0]: r for r in ask(both.split(";", 1)[1])}
        self.assertEqual([rows[1][2:], rows[2][2:]], [(1391, None, "0.60", None), (None, 1501, None, 220)])
        self.assertEqual({(p, str(s)) for _, p, s in ask(tidy)}, {(1391, "0.60"), (1501, "2.20")})
        source = "FROM read_json('inbox/spinforge_rounds_2026-11-29.jsonl', union_by_name = true)"
        self.assertEqual(ask(f"SELECT count(*) {source} WHERE NOT test"), [(0,)])
        self.assertEqual(ask(f"SELECT count(DISTINCT round_id) {source} WHERE test IS NOT TRUE"), [(level2.feed_real_rounds(),)])
        self.assertEqual(ask(f"WITH twice AS (SELECT round_id {source} GROUP BY round_id HAVING count(*) > 1) SELECT count(*) FROM twice"),
                         [(level2.feed_repeated_ids(),)])
        (ROOT / "pipelines/clean_feed.py").write_text(helpers.clean_feed(), encoding="utf-8")
        said = helpers.try_it(["pipelines/clean_feed.py"])
        self.assertIn("Wrote data/lake/provider_rounds.parquet", said)
        rep = level2.clean_feed({})
        self.assertTrue(rep.passed, [c for c in rep.items if not c["ok"]])

    def test_incident_backfill_one_month(self):
        helpers.run_in_root(self.src, PART)
        r1 = level2.incident_match({})
        self.assertTrue(r1.passed)
        mark = r1.extra["mark"]
        self.assertTrue(level2.incident_rerun({"mark": mark}).extra.get("no_harm"))  # nothing re-ran yet
        time.sleep(0.05)
        helpers.run_in_root(self.src, PART)
        r2 = level2.incident_rerun({"mark": mark})
        self.assertTrue(r2.passed)
        mark = r2.extra["mark"]
        self.src.execute(f"""UPDATE bets SET status = 'cancelled', payout = 0
                             WHERE placed_at >= '{mark['start']}' AND placed_at < '{mark['end']}'
                               AND status IN ('won', 'lost') AND bet_id % 25 = 0""")
        m = mark["month"]
        folder = ROOT / "data/lake/bets" / f"placed_month={m}"
        shutil.rmtree(folder)
        folder.mkdir()
        helpers.run_in_root(self.src, f"COPY (SELECT * FROM bets WHERE strftime(placed_at, '%Y-%m') = '{m}') "
                                      f"TO 'data/lake/bets/placed_month={m}/data_0.parquet' (FORMAT parquet)")
        rep = level2.incident_backfill({"mark": mark})
        self.assertTrue(rep.passed, [c for c in rep.items if not c["ok"]])


if __name__ == "__main__":
    unittest.main()
