"""The game sees your work in 2.2, 2.3, 2.4 and 2.6: every step of the way, and the usual mistakes. The scripts are the ones of the guides."""
import os
import unittest
from unittest import mock

from tests import helpers
from tests.test_sees import Looks, put
from datashift import sees
from datashift.paths import ROOT

BETS = 3000
PLACE = "-- your query goes here"
MONTHS = "SELECT *, strftime(placed_at, '%Y-%m') AS placed_month FROM read_parquet('data/lake/raw/bets.parquet')"


class Files(Looks):
    def setUp(self):
        super().setUp()
        self.src = helpers.make_source(BETS)
        for what in (mock.patch.object(sees, "QUIET", -60), mock.patch.object(sees, "_duckdb_app", return_value=False),
                     mock.patch.object(sees, "_counts", side_effect=lambda *t: ({"bets": BETS}, {}))):
            what.start()
            self.addCleanup(what.stop)
        self.addCleanup(self.src.close)

    def write(self, sql: str) -> None:
        helpers.run_in_root(self.src, sql)


class ExportTest(Files):
    CSV = "COPY (SELECT * FROM bets ORDER BY bet_id) TO 'data/lake/raw/bets.csv' (HEADER, TIMESTAMPFORMAT '%Y-%m-%dT%H:%M:%S%z')"
    PARQUET = "COPY (SELECT * FROM bets ORDER BY bet_id) TO 'data/lake/raw/bets.parquet' (FORMAT parquet)"

    def test_the_way(self):
        top, main, copies = helpers.blocks("2.2", "python")
        self.assertIn("There's no folder `pipelines`", self.text("2.2", 1))
        put("pipelines/export_bets.py", "import os\n")
        self.assertIn("no function `connect()` yet", self.text("2.2", 1))
        put("pipelines/export_bets.py", top)
        self.assertEqual(self.done("2.2"), [1])
        self.assertIn("no function `main`", self.text("2.2", 2, odd=False))
        put("pipelines/export_bets.py", top + main)
        self.assertIn("3,000 bets. Run the script", self.text("2.2", 2, odd=False))
        self.assertIn("doesn't write a file yet", self.text("2.2", 3, odd=False))
        put("pipelines/export_bets.py", top + main.replace("\n\n\nif __name__", "\n" + copies.rstrip() + "\n\n\nif __name__"))
        self.assertIn("no `data/lake/raw/bets.csv` yet", self.text("2.2", 3, odd=False))
        (ROOT / "data/lake/raw").mkdir(parents=True)
        self.write(self.CSV)
        self.assertIn("no `data/lake/raw/bets.parquet` yet", self.text("2.2", 3, odd=False))
        self.write(self.PARQUET)
        self.assertEqual(self.done("2.2"), [1, 2, 3])
        self.assertIn("3,000 bets in each", self.look("2.2")[3]["text"])

        # Options that are missing, and files of another day
        self.write(self.CSV.replace("(HEADER, ", "(HEADER false, "))
        self.assertIn("isn't the header", self.text("2.2", 3, odd=True))
        self.write(self.CSV.replace(", TIMESTAMPFORMAT '%Y-%m-%dT%H:%M:%S%z'", ""))
        self.assertIn("no time zone", self.text("2.2", 3, odd=True))
        self.write(self.CSV)
        self.src.execute("DELETE FROM bets WHERE bet_id > 2990")
        self.write(self.PARQUET)
        self.assertIn("`bets.csv` has 3,000 bets, `bets.parquet` has 2,990, and your database has 3,000", self.text("2.2", 3, odd=True))

    def test_small_mistakes(self):
        top, main, _ = helpers.blocks("2.2", "python")
        put("pipelines/export_bets.py", top + main.split("if __name__")[0])
        self.assertIn("nothing starts it", self.text("2.2", 2, odd=True))
        put("pipelines/export_bets.py", top + "def main(:\n")
        self.assertIn("Python can't read line", self.text("2.2", 1, odd=True))
        put("pipelines/export_bets.py", top + main)
        with mock.patch.object(sees, "_counts", side_effect=sees.Off("Your database is off.")):
            self.assertEqual(self.text("2.2", 2, odd=True), "Your database is off.")

    def test_the_game_waits_until_the_files_are_finished(self):
        """An open file can't be replaced on Windows, so a fresh one is left alone, and a known one isn't opened again."""
        top, main, copies = helpers.blocks("2.2", "python")
        put("pipelines/export_bets.py", top + main.replace("\n\n\nif __name__", "\n" + copies.rstrip() + "\n\n\nif __name__"))
        (ROOT / "data/lake/raw").mkdir(parents=True)
        self.write(self.CSV)
        self.write(self.PARQUET)
        with mock.patch.object(sees, "QUIET", 60), mock.patch.object(sees, "_csv", side_effect=AssertionError("opened")):
            self.assertIn("is writing the files right now", self.text("2.2", 3, odd=False))
        self.assertEqual(self.done("2.2"), [1, 2, 3])
        with mock.patch.object(sees, "_csv", side_effect=AssertionError("opened")):
            self.assertEqual(self.done("2.2"), [1, 2, 3])
        (ROOT / "data/lake/raw/bets.parquet").write_bytes(b"PAR1 half")
        self.assertIn("is writing the files right now", self.text("2.2", 3))


class PartitionTest(Files):
    def setUp(self):
        super().setUp()
        (ROOT / "data/lake/raw").mkdir(parents=True)
        self.write(ExportTest.PARQUET)
        self.frame = helpers.blocks("2.3", "python")[0]

    def script(self, query: str, frame: str = "") -> None:
        put("pipelines/partition_bets.py", (frame or self.frame).replace(PLACE, query))

    def test_the_way(self):
        self.assertIn("doesn't find `duckdb`", self.text("2.3", 1, odd=False))
        with mock.patch.object(sees, "_duckdb_app", return_value=True):
            self.assertEqual(self.done("2.3"), [1])
        self.assertIn("nothing in `data/lake/bets` yet", self.text("2.3", 4, odd=False))
        self.script(PLACE)
        self.assertIn("Your query is still missing", self.text("2.3", 3, odd=False))
        self.script(MONTHS)
        self.assertEqual(self.done("2.3"), [3])
        self.write(self.copy())
        self.assertEqual(self.done("2.3"), [3, 4])
        months = len(list((ROOT / "data/lake/bets").iterdir()))
        self.assertEqual(self.look("2.3")[4]["text"], f"{months} month folders with 3,000 bets: as many as in `bets.parquet`.")

    def copy(self, query: str = MONTHS, more: str = ", OVERWRITE") -> str:
        return f"COPY ({query}) TO 'data/lake/bets' (FORMAT parquet, PARTITION_BY (placed_month){more})"

    def test_the_query(self):
        look = helpers.blocks("2.3", "sql")[0].split("\n", 1)[1]            # the query of step 2, as it is
        self.script(look)
        self.assertIn("a `;` inside", self.text("2.3", 3, odd=True))
        self.script(look.strip().rstrip(";"))
        self.assertIn("still has a `LIMIT`", self.text("2.3", 3, odd=True))
        self.script(look.strip().rstrip(";").replace("LIMIT 5", ""))
        self.assertIn("leaves out `player_id`", self.text("2.3", 3, odd=True))
        self.script("SELECT * FROM read_parquet('data/lake/raw/bets.parquet')")
        self.assertIn("no column `placed_month`", self.text("2.3", 3, odd=True))
        self.script(MONTHS, "\n".join(line for line in self.frame.splitlines() if "TimeZone" not in line))
        self.assertIn("SET TimeZone", self.text("2.3", 3, odd=True))
        put("pipelines/partition_bets.py", "import duckdb\n")
        self.assertIn("no `COPY", self.text("2.3", 3, odd=True))

    def test_the_folders(self):
        self.script(MONTHS)
        for _ in range(2):
            self.write(self.copy(more=", APPEND"))
        self.assertIn("6,000 bets, but `bets.parquet` has 3,000. Some bets are there twice", self.text("2.3", 4, odd=True))
        self.write(self.copy(MONTHS + " LIMIT 5"))
        self.assertIn("1 month folder with 5 bets, but", self.text("2.3", 4, odd=True))
        self.write(self.copy(MONTHS.replace("%Y-%m", "%m-%Y")))
        self.assertIn("in a folder `placed_month=11-2025`", self.text("2.3", 4, odd=True))
        self.write("COPY bets TO 'data/lake/bets/all.parquet' (FORMAT parquet)")
        self.assertRegex(self.text("2.3", 4, odd=True), "Parquet files (directly in|in a folder)")

    def test_the_terminal_app(self):
        mock.patch.stopall()
        with mock.patch.object(sees.shutil, "which", return_value=None), mock.patch.dict(os.environ, {"LOCALAPPDATA": str(ROOT / "local")}):
            self.assertFalse(sees._duckdb_app())
            put("local/Microsoft/WinGet/Packages/DuckDB.cli_Microsoft.Winget.Source_8wekyb3d8bbwe/duckdb.exe", "")
            self.assertTrue(sees._duckdb_app())
            with mock.patch.dict(os.environ, clear=True):
                self.assertFalse(sees._duckdb_app())


class QueryTest(Files):
    def test_the_way(self):
        name = "sql/2.4_lake_monthly.sql"
        self.assertIn(f"The file of this step is `{name}`", self.text("2.4", 3))
        lake = "FROM read_parquet('data/lake/bets/*/*.parquet', hive_partitioning = true)"
        put(name, helpers.blocks("2.4", "sql")[1])
        for query, said in (
            (f"SELECT placed_month, count(*) AS bets {lake} -- status, ggr", "still takes all bets"),
            (f"SELECT placed_month, count(*) AS bets {lake} WHERE status IN ('won', 'lost')", "no column `ggr`"),
            (f"SELECT placed_month, count(*) AS bets, sum(stake - payout) AS ggr {lake} WHERE status IN ('won', 'lost')", "no column `margin_pct`"),
            (f"SELECT placed_month, count(*) AS bets, sum(stake - payout) AS ggr, 1 AS margin_pct {lake} WHERE status IN ('won', 'lost')", "aren't rounded"),
            (f"SELECT placed_month, count(*) AS bets, round(sum(stake - payout), 2) AS ggr, 1 AS margin_pct {lake} WHERE status IN ('won', 'lost')", "the name `settled_bets`"),
            (f"SELECT placed_month, count(*) AS settled_bets, round(sum(stake - payout), 2) AS ggr, 1 AS margin_pct {lake} WHERE status IN ('won', 'lost')", "the name `month`"),
        ):
            put(name, query)
            self.assertIn(said, self.text("2.4", 3, odd=False))
        put(name, query.replace("placed_month,", "placed_month AS month,"))
        self.assertEqual(self.done("2.4"), [3])
        put(name, "SELECT status FROM bets")
        self.assertIn("not from Postgres", self.text("2.4", 3, odd=True))
        put(name, "-- select\n")
        self.assertIn("no `SELECT`", self.text("2.4", 3, odd=True))


class FeedTest(Files):
    def test_the_way(self):
        frame, good = helpers.blocks("2.6", "python")[0], helpers.clean_feed()
        out = ROOT / "data/lake/provider_rounds.parquet"
        self.assertIn("The file of this step is `pipelines/clean_feed.py`", self.text("2.6", 4))
        put("pipelines/clean_feed.py", frame)
        self.assertIn("Your query is still missing", self.text("2.6", 4, odd=False))
        put("pipelines/clean_feed.py", good)
        self.assertIn("so run it", self.text("2.6", 4, odd=False))
        out.parent.mkdir(parents=True)
        self.write(f"COPY (SELECT 'SF-1' AS round_id, 1 AS player_id) TO '{out.as_posix()}' (FORMAT parquet)")
        self.assertIn("no column `played_at`", self.text("2.6", 4, odd=True))
        said = helpers.try_it(["pipelines/clean_feed.py"])
        self.assertIn("Wrote data/lake/provider_rounds.parquet", said)
        self.assertEqual(self.done("2.6"), [4])
        put("pipelines/clean_feed.py", good.replace("test IS NOT TRUE", "NOT test"))
        helpers.try_it(["pipelines/clean_feed.py"])
        self.assertIn("it has no rows", self.text("2.6", 4, odd=True))


if __name__ == "__main__":
    unittest.main()
