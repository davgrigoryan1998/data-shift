"""The game sees your work in 2.P, 2.C, 2.D, 3.2, 3.3 and 3.4: every step of the guides, and the usual mistakes."""
import os
import unittest
from unittest import mock

from tests import helpers, test_level2_bigfile as big, test_level2_classes as family, test_level2_pandas as pandas_
from tests.test_guides import UPSERT
from tests.test_sees import Looks, put
from datashift import frames, memory, sees
from datashift.checks import level2_bigfile, level2_classes
from datashift.paths import ROOT
from datashift.tools import app_log, studio_files, support_files

BRANCH = '''    elif args.incremental:
        rows = incremental_load(con, batch_id)
        log_run(con, batch_id, "incremental", rows)
    else:
'''


def older(name: str, seconds: int = 60) -> None:
    """As if somebody had saved this file some time ago."""
    at = (ROOT / name).stat().st_mtime - seconds
    os.utime(ROOT / name, (at, at))


def no_ticks_lost(case: Looks, mid: str) -> None:
    for s in case.look(mid).values():
        case.assertEqual(s["text"].count("`") % 2, 0, s)
        case.assertNotIn("**`", s["text"])


class BigFileTest(Looks):
    def ran(self, ok: bool = True, killed: bool = False, peak: float = 10) -> None:
        memory.remember(level2_bigfile.SCRIPT, memory.Run(0 if ok else 1, "", "", killed, False, 3, peak, []))

    def test_the_way(self):
        self.assertIn("no `data/app_log/2026-11-30.jsonl.gz` yet", self.text("2.P", 1, odd=False))
        app_log.write(ROOT / app_log.LOG, 2000, 3)
        self.assertEqual(self.done("2.P"), [1])
        put(level2_bigfile.SCRIPT, big.SIMPLE)
        self.assertIn("Run it on the small server", self.text("2.P", 2, odd=False))
        self.assertIn("collects everything in a list", self.text("2.P", 4, odd=False))
        self.ran(ok=False, killed=True, peak=512)
        self.assertEqual(self.done("2.P"), [1, 2])
        put(level2_bigfile.SCRIPT, big.step4())
        self.assertIn("Run the script on the small server again", self.text("2.P", 4, odd=False))
        self.ran(ok=False)
        self.assertEqual(self.done("2.P"), [1, 2, 4])
        self.assertIn("With 10 MB", self.look("2.P")[4]["text"])
        self.assertIn("no `try`", self.text("2.P", 5, odd=False))
        put(level2_bigfile.SCRIPT, big.step5())
        self.assertIn("does it get to the end?", self.text("2.P", 5, odd=False))
        self.ran()
        self.assertEqual(self.done("2.P"), [1, 2, 4, 5])
        self.assertIn("doesn't write `app_versions.csv`", self.text("2.P", 6, odd=False))

        put(level2_bigfile.SCRIPT, big.finished())
        self.assertIn("Run the script", self.text("2.P", 6, odd=False))
        (ROOT / "data/lake").mkdir(parents=True)
        self.assertEqual(memory.run([level2_bigfile.SCRIPT], seconds=60).code, 0)
        self.assertEqual(self.done("2.P"), [1, 2, 4, 5, 6, 7])
        self.assertIn("with 4 versions", self.look("2.P")[6]["text"])

        # Step 7: the limit goes down for the test, and up again
        low = big.finished().replace("MOST_BROKEN = 0.01", "MOST_BROKEN = 0.00001")
        put(level2_bigfile.SCRIPT, low)
        (ROOT / level2_bigfile.RESULT).unlink()
        self.assertIn("Your limit is `0.00001` right now", self.text("2.P", 7, odd=False))
        put(level2_bigfile.SCRIPT, big.finished())
        self.assertIn("no result at the moment", self.text("2.P", 7, odd=False))
        no_ticks_lost(self, "2.P")

    def test_mistakes(self):
        for text, step, said, odd in (
            (big.step5().replace("except json.JSONDecodeError as error", "except"), 5, "names no error", True),
            (big.step5().replace("logging.warning", "print"), 5, "Nobody hears about a broken line", False),
            (big.finished().replace("import sys\n", ""), 7, "no `import sys`", True),
            (big.finished().replace("sys.exit(1)", "return"), 7, "has to end with `sys.exit(1)`", False),
            (big.finished().replace("logging.error", "print"), 7, "no `logging.error(…)`", False),
        ):
            put(level2_bigfile.SCRIPT, text)
            self.assertIn(said, self.text("2.P", step, odd=odd))
        put(level2_bigfile.RESULT, "version,starts\n4.1.0,3\n")
        self.assertIn("Missing: `crashes`", self.text("2.P", 6, odd=True))
        put(level2_bigfile.RESULT, ",".join(level2_bigfile.COLUMNS) + "\n")
        self.assertIn("only its first line", self.text("2.P", 6, odd=True))
        put(level2_bigfile.RESULT, ",".join(level2_bigfile.COLUMNS) + "\n4.1.0,3,0,0,1\n")
        put(level2_bigfile.SCRIPT, big.finished())
        older(level2_bigfile.RESULT)
        self.assertIn("has changed since its last result", self.text("2.P", 7, odd=False))


class StudiosTest(Looks):
    def result(self, **other: str) -> None:
        rows = {k: str(m.fee) for k, m in level2_classes.november().items()} | other
        put(level2_classes.RESULT, "studio,month,fee\n" + "".join(f"{studio_files.STUDIOS[k].name},2026-11,{v}\n" for k, v in rows.items() if v))

    def test_the_way(self):
        self.assertIn("no files in `data/studios`", self.text("2.C", 1, odd=False))
        family.fixture(result=False)
        (ROOT / studio_files.SCRIPTS).mkdir(parents=True)
        self.assertIn("Then tick this step yourself", self.text("2.C", 1, odd=False))
        self.assertTrue(self.look("2.C")[1]["gone"])
        family.script(family.ROUND)
        self.assertIn("delete the two lines with `r`", self.text("2.C", 2, odd=False))
        family.script(family.IMPORTS + family.swap(family.ROUND, (family.R, "")))
        self.assertEqual(self.done("2.C"), [1, 2])
        self.assertIn("no class `Studio`", self.text("2.C", 4, odd=False))
        family.script(family.step4())
        self.assertEqual(self.done("2.C"), [1, 2, 4])
        self.assertIn("no class `PaperLantern`", self.text("2.C", 5, odd=False))
        family.script(family.step5())
        self.assertIn("no `data/lake/studio_fees.csv` yet", self.text("2.C", 5, odd=False))
        code, said = family.run(level2_classes.SCRIPT)
        self.assertEqual(code, 0, said)
        self.assertEqual(self.done("2.C"), [1, 2, 4, 5])
        family.script(family.swap(family.finished(), (family.OWL_FEE, "")))
        self.assertIn("no row for `Owl & Oak` yet", self.text("2.C", 6, odd=False))
        family.run(level2_classes.SCRIPT)
        self.assertIn("gets 243.60 euros", self.text("2.C", 6, odd=False))
        family.script(family.finished())
        self.assertIn("at least 500", self.text("2.C", 6, odd=True))
        family.run(level2_classes.SCRIPT)
        self.assertEqual(self.done("2.C"), [1, 2, 4, 5, 6])
        self.assertIn("is still there", self.text("2.C", 7, odd=False))
        (ROOT / studio_files.SCRIPTS).rmdir()
        self.assertEqual(self.done("2.C"), [1, 2, 4, 5, 6, 7])

    def test_mistakes(self):
        family.fixture(result=False)
        family.script(family.step4())
        self.assertIn("First, all four studios", self.text("2.C", 7, odd=False))
        good = family.finished()
        for old, new, step, said in (
            ("@dataclass\n", "", 2, "`@dataclass` is missing"),
            ("    cancelled: bool\n", "", 2, "no field `cancelled`"),
            ("class TinyComet(Studio):", "class TinyComet:", 5, "isn't a child of `Studio`"),
            ('share = Decimal("0.15")', 'share = Decimal("0.10")', 5, "It should be `0.15`"),
            ('name = "Paper Lantern"', 'name = "Lantern"', 5, '`name = "Paper Lantern"`'),
            ('\n\nif __name__ == "__main__":\n    main()', "", 5, "nothing starts it"),
            ("super().fee()", 'Decimal("243.60")', 6, "doesn't ask its parent"),
        ):
            with self.subTest(said):
                family.script(family.swap(good, (old, new)))
                self.assertIn(said, self.text("2.C", step, odd=True))
        family.script(good)
        self.result(tiny_comet=str(level2_classes.november()["tiny_comet"].wrong))
        self.assertIn("with the cancelled rounds", self.text("2.C", 5, odd=True))
        self.result(paper_lantern="12.00")
        self.assertIn("That's not right yet", self.text("2.C", 5, odd=True))
        put(level2_classes.RESULT, "a;b;c\n")
        self.assertIn("should be `studio,month,fee`", self.text("2.C", 5, odd=True))


@pandas_.needs_pandas
class GoodwillTest(Looks):
    def test_the_way(self):
        self.assertIn("no files in `data/support`", self.text("2.D", 1, odd=False))
        pandas_.fixture()
        (ROOT / frames.RESULT).unlink()
        self.assertIn("Then tick this step yourself", self.text("2.D", 1, odd=False))
        pandas_.script(pandas_.FIRST)
        self.assertEqual(self.done("2.D"), [1])
        self.assertIn("guessed that `player` is a number", self.text("2.D", 3, odd=False))
        pandas_.script(pandas_.step3())
        self.assertEqual(self.done("2.D"), [1, 3])
        self.assertRegex(self.text("2.D", 4, odd=False), r"has 42,033\.27 euros at the moment, and Support says 20,675\.14")
        pandas_.script(pandas_.step4())
        self.assertEqual(self.done("2.D"), [1, 3, 4])
        self.assertIn("no `merge`", self.text("2.D", 5, odd=False))
        pandas_.script(pandas_.step5(newest=""))
        self.assertIn("pandas says no", self.text("2.D", 5, odd=False))
        pandas_.script(pandas_.step5())
        self.assertEqual(self.done("2.D"), [1, 3, 4, 5])
        self.assertIn("no `groupby`", self.text("2.D", 6, odd=False))
        pandas_.script(pandas_.step6())
        self.assertIn("€585.00 have disappeared", self.text("2.D", 6, odd=True))
        pandas_.script(pandas_.step6(pandas_.UNKNOWN))
        self.assertIn("doesn't write it into a file", self.text("2.D", 6, odd=False))
        pandas_.script(pandas_.finished())
        self.assertIn("Run your script", self.text("2.D", 6, odd=False))
        code, said = pandas_.run(frames.SCRIPT)
        self.assertEqual(code, 0, said)
        self.assertEqual(self.done("2.D"), [1, 3, 4, 5, 6])
        self.assertIn("with 10 rows", self.look("2.D")[6]["text"])
        pandas_.script(pandas_.finished() + pandas_.SQL)
        self.assertIn(7, self.done("2.D"))

    def test_mistakes(self):
        pandas_.fixture()
        pandas_.script(pandas_.step4() + "\nprint(nothing)\n")
        self.assertEqual(self.done("2.D"), [1, 3, 4])
        self.assertIn("nothing", self.text("2.D", 5, odd=True))
        namibia = pandas_.READ.replace(", keep_default_na=False", "")
        pandas_.script(pandas_.step4() + namibia + pandas_.NEWEST + pandas_.MERGE + pandas_.UNKNOWN + pandas_.REPORT)
        self.assertIn("There's no row for Namibia", self.text("2.D", 6, odd=True))
        with mock.patch.object(frames, "ready", return_value=False):
            self.assertIn("pandas isn't there yet", self.text("2.D", 1, odd=False))
        pandas_.script("import pandas as pd\nx = (\n")
        self.assertIn("Python can't read", self.text("2.D", 3, odd=True))
        self.assertNotIn(True, [s["done"] for n, s in self.look("2.D").items() if n > 1])


class WarehouseTest(Looks):
    """3.2 and 3.3. The warehouse here is an empty file, so a game that tried to open it would fail."""

    def setUp(self):
        super().setUp()
        self.top, self.prepare, self.full, self.log, self.main = helpers.blocks("3.2", "python")
        self.bets = 100_000
        bets = mock.patch.object(sees, "_counts", side_effect=lambda *t: ({"bets": self.bets}, {}))
        bets.start()
        self.addCleanup(bets.stop)

    def warehouse(self) -> None:
        put(sees.WAREHOUSE, "not a database")

    def whole(self) -> str:
        return "\n\n".join((self.top, self.prepare, self.full, self.log, self.main))

    def test_the_first_load(self):
        put(sees.INGEST, self.top)
        self.assertEqual(self.done("3.2"), [1])
        put(sees.INGEST, self.top + "\n\n" + self.prepare)
        self.assertEqual(self.done("3.2"), [1, 2])
        put(sees.INGEST, "\n\n".join((self.top, self.prepare, self.full)))
        self.assertIn("Try it with the command", self.text("3.2", 3, odd=False))
        self.warehouse()
        self.assertEqual(self.done("3.2"), [1, 2, 3])
        older(sees.WAREHOUSE)
        put(sees.INGEST, "\n\n".join((self.top, self.prepare, self.full, self.log)))
        self.assertEqual(self.done("3.2"), [1, 2, 3, 4])
        self.assertIn("needs all of its functions", self.text("3.2", 6, odd=False))
        put(sees.INGEST, self.whole())
        self.assertEqual(self.done("3.2"), [1, 2, 3, 4, 5])
        self.assertIn("Run it with `--full`", self.text("3.2", 6, odd=False))
        self.warehouse()
        self.assertIn("Did you run it twice", self.text("3.2", 6, odd=False))

    def test_mistakes_in_the_first_load(self):
        self.warehouse()
        for old, new, step, said in (
            ("ATTACH '{address}'", "'{address}'", 1, "doesn't open your Postgres"),
            ("CREATE TABLE IF NOT EXISTS raw._loads", "CREATE OR REPLACE TABLE raw._loads", 2, "throws the log away"),
            ("CREATE OR REPLACE TABLE raw.bets", "CREATE TABLE raw.bets", 3, "can't make duplicates"),
            (", ? AS _batch_id", "", 3, "two extra columns"),
            ('    return con.execute("SELECT count(*) FROM raw.bets").fetchone()[0]\n', "", 3, "gives nothing back"),
            ("max(updated_at)", "now()", 4, "The watermark is missing"),
            ('        log_run(con, batch_id, "full", rows)\n', "", 5, "doesn't call `log_run`"),
            ('\n\nif __name__ == "__main__":\n    main()\n', "\n", 5, "nothing starts it"),
        ):
            with self.subTest(said):
                self.assertEqual(self.whole().count(old), 1)
                put(sees.INGEST, self.whole().replace(old, new))
                self.assertIn(said, self.text("3.2", step, odd=True))

    def second(self, upsert: str, branch: str = BRANCH) -> str:
        function, _, option = helpers.blocks("3.3", "python")
        code = self.whole().replace("\n\ndef log_run", "\n\n" + function.replace("    # your upsert goes here\n", upsert) + "\n\ndef log_run")
        return code.replace("    args = parser", option + "    args = parser").replace("    else:\n", branch)

    def test_only_what_changed(self):
        put(sees.INGEST, self.whole())
        self.assertIn("100,000 bets at the moment", self.text("3.3", 1, odd=False))
        self.assertIn("no function `incremental_load`", self.text("3.3", 2, odd=False))
        self.bets += 300
        self.assertEqual(self.done("3.3"), [1])
        self.assertIn("300 new bets", self.look("3.3")[1]["text"])
        put(sees.INGEST, self.second("    # your upsert goes here\n", "    else:\n").replace('"--incremental"', '"--later"'))
        self.assertEqual(self.done("3.3"), [1, 2])
        self.assertIn("upsert is still missing", self.text("3.3", 3, odd=False))
        self.assertIn("no option `--incremental`", self.text("3.3", 4, odd=False))
        put(sees.INGEST, self.second(UPSERT, "    else:\n"))
        self.assertEqual(self.done("3.3"), [1, 2, 3])
        self.assertIn("The branch", self.text("3.3", 4, odd=False))
        self.assertIn("needs its upsert and its new option", self.text("3.3", 5, odd=False))
        self.warehouse()
        older(sees.WAREHOUSE)
        put(sees.INGEST, self.second(UPSERT))
        self.assertEqual(self.done("3.3"), [1, 2, 3, 4])
        self.assertIn("Run it with `--incremental`", self.text("3.3", 5, odd=False))
        self.warehouse()
        self.assertIn("Look at the batches", self.text("3.3", 5, odd=False))

    def test_upserts(self):
        delete = 'con.execute("DELETE FROM raw.bets WHERE bet_id IN (SELECT bet_id FROM changes)")\n'
        insert = 'con.execute("INSERT INTO raw.bets SELECT * FROM changes")\n'
        begin, commit = 'con.execute("BEGIN")\n', 'con.execute("COMMIT")\n'
        for lines, said, odd in (
            ((insert,), "only an `INSERT`", True), ((delete,), "still missing", False), ((delete, insert), "between `BEGIN` and `COMMIT`", False),
            ((begin, insert, delete, commit), "Turn them round", True), ((begin, delete, commit, insert), "`COMMIT` after the `INSERT`", True),
            ((begin, commit), "upsert is still missing", False),
            ((begin, 'con.execute("DELETE FROM raw.bets")\n', insert, commit), "empties the whole table", True),
        ):
            with self.subTest(said):
                put(sees.INGEST, self.second("".join("    " + x for x in lines)))
                self.assertIn(said, self.text("3.3", 3, odd=odd))
        for good in ("".join("    " + x for x in (begin, delete, insert, commit)),
                     "    con.execute('''\n        begin;\n        DELETE FROM raw.bets\n        WHERE bet_id IN (SELECT bet_id FROM changes);\n        INSERT INTO raw.bets SELECT * FROM changes;\n        commit\n    ''')\n",
                     "    con.execute('''MERGE INTO raw.bets USING changes USING (bet_id) WHEN MATCHED THEN UPDATE WHEN NOT MATCHED THEN INSERT''')\n"):
            put(sees.INGEST, self.second(good))
            self.assertIn(3, self.done("3.3"), good)
        put(sees.INGEST, self.second(UPSERT, BRANCH.replace('"incremental"', '"full"')))
        self.assertIn("wrong mode", self.text("3.3", 4, odd=True))
        with mock.patch.object(sees, "_counts", side_effect=sees.Off("Your database is off.")):
            self.assertIn("off", self.text("3.3", 1, odd=True))

    def test_the_report(self):
        days = "SELECT strftime(settled_at, '%Y-%m-%d') AS day, count(*) AS settled_bets{} FROM raw.bets WHERE status IN ('won', 'lost'){} GROUP BY day ORDER BY day{}"
        ggr, newest = ", round(sum(stake - payout), 2) AS ggr", " AND settled_at >= (SELECT date_trunc('day', max(settled_at)) FROM raw.bets WHERE status IN ('won', 'lost')) - INTERVAL 13 DAY"
        self.assertIn("no folder `sql`", self.text("3.4", 3, odd=False))
        for query, said, odd in (
            (helpers.blocks("3.4", "sql")[1], "no column `ggr`", False),
            (days.format(", sum(stake - payout) AS ggr", "", ""), "isn't rounded", False),
            (days.format(ggr, "", " DESC LIMIT 5"), "`LIMIT 5`", False),
            (days.format(ggr, "", ""), "takes all days", False),
            (days.format(ggr, newest, " DESC"), "from new to old", True),
            (days.format(ggr, newest, "").replace("raw.bets", "bets"), "doesn't read `raw.bets`", True),
            ("-- SELECT\n", "no `SELECT`", True),
        ):
            with self.subTest(said):
                put(sees.DAILY, query)
                self.assertIn(said, self.text("3.4", 3, odd=odd))
        for good in (days.format(ggr, newest, ""), "SELECT * FROM (" + days.format(ggr, "", " DESC LIMIT 14") + ") ORDER BY day;"):
            put(sees.DAILY, good)
            self.assertEqual(self.done("3.4"), [3], good)


if __name__ == "__main__":
    unittest.main()
