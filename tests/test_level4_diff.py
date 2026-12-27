"""Task 4.D: two reports that should be the same. The files are put together from the guide, so a guide that doesn't work fails here."""
import contextlib
import io
import os
import re
import unittest
from unittest import mock

import duckdb

from tests import helpers
from tests.test_server import request
from datashift import game, reports, watchsql
from datashift.checks import level4_diff as check
from datashift.content import MISSIONS
from datashift.paths import ROOT
from datashift.sqlerrors import explain, tables_of
from datashift.tools import two_reports

GUIDE = MISSIONS["4.D"]["body"]
SQL = [code.strip() for code in re.findall(r"^```sql\n(.*?)^```", GUIDE, re.S | re.M)]
FILMS = [code.strip() for code in re.findall(r"^```sql watch\n(.*?)^```", GUIDE, re.S | re.M)]


def the(start: str) -> str:
    """The query of the guide with these words at its start."""
    found = [s for s in SQL if s.startswith(start)]
    if not found:
        raise AssertionError(f"The guide has no query that starts with: {start}")
    return found[0]


def swap(text: str, *pairs: tuple[str, str]) -> str:
    for old, new in pairs:
        if text.count(old) != 1:
            raise AssertionError(f"{text.count(old)} times: {old}")
        text = text.replace(old, new)
    return text


FIRST_NEW, FIRST_COMPARE = the("-- One row for each player"), the("CREATE OR REPLACE VIEW")
COUNT, ONE_PLAYER = the("SELECT what, count(*)"), the("SELECT * FROM web_bets")
# What the player changes, one after the other. The first one is in the guide
CANCELLED = ("GROUP BY b.player_id", the("AND b.status").join(("  ", "\nGROUP BY b.player_id")))
LAST_DAY = ("BETWEEN '2026-11-01' AND '2026-11-30'", ">= '2026-11-01' AND b.placed_at < '2026-12-01'")
TWINS = ("UNION", "UNION ALL")
NO_COUNTRY = (("\nJOIN players", "\nLEFT JOIN players"), ("p.country,\n", "coalesce(p.country, 'unknown') AS country,\n"))
FIXES = [(CANCELLED,), (LAST_DAY,), (TWINS,), NO_COUNTRY]
RIGHT = swap(FIRST_NEW, *(pair for fix in FIXES for pair in fix))
PAID, COUNTRY = "\n   OR o.paid_out <> n.paid_out", "\n   OR o.country IS DISTINCT FROM n.country"
COMPARE = FIRST_COMPARE.rstrip(";") + PAID + COUNTRY + ";"


def save(name: str, text: str) -> None:
    (ROOT / name).parent.mkdir(exist_ok=True)
    (ROOT / name).write_text(text, encoding="utf-8")


class GuideTest(unittest.TestCase):
    """Everything in the order of the guide, and every number that it promises."""

    @classmethod
    def setUpClass(cls):
        helpers.fresh_root()
        with contextlib.redirect_stdout(io.StringIO()) as out:
            two_reports.main()
        cls.printed = out.getvalue()
        cls.con = duckdb.connect(str(ROOT / two_reports.FILE))

    @classmethod
    def tearDownClass(cls):
        cls.con.close()

    def count(self) -> dict:
        return dict(self.con.execute(COUNT).fetchall())

    def test_the_whole_guide(self):
        go = lambda sql: self.con.execute(sql).fetchall()
        self.assertIn(self.printed.strip(), GUIDE)
        self.assertEqual(len(go(the("SELECT * FROM old_report"))), 5)

        # Step 2: the totals look right
        go(FIRST_NEW)
        for name, players, bets, staked in go(the("SELECT 'old' AS report")):
            self.assertIn(f"│ {name}     │    {players} │  {bets} │     {staked} │", GUIDE)

        # Step 3
        self.assertEqual(go(the("SELECT count(*) AS different")), [(568,)])

        # Step 4: the comparison gets better in three steps
        go(FIRST_COMPARE)
        self.assertEqual(self.count(), {"changed": 524, "extra": 24, "missing": 24})
        short = FIRST_COMPARE.rstrip(";") + PAID
        for sql, changed in ((short, 538), (short + "\n   OR o.country <> n.country", 538), (COMPARE, 544)):
            go(sql)
            self.assertEqual(self.count(), {"changed": changed, "extra": 24, "missing": 24})

        # Step 5: a player with only a cancelled bet
        self.assertEqual(go(the("SELECT * FROM differences"))[0][:4], (1042, "extra", None, 1))
        bets = go(ONE_PLAYER)
        self.assertEqual([(b[1], b[4]) for b in bets], [("Wimbledon", "cancelled")])
        new = swap(FIRST_NEW, CANCELLED)
        go(new)
        self.assertEqual(self.count(), {"changed": 352, "missing": 25})
        self.assertEqual(592 - 352 - 25, 215)

        # Step 6: the number falls with each reason
        for fix, left in zip(FIXES[1:], ({"changed": 48, "missing": 7}, {"changed": 9, "missing": 7}, {"changed": 3})):
            new = swap(new, *fix)
            go(new)
            self.assertEqual(self.count(), left)
        self.assertEqual(new, RIGHT)

        # Step 7: one bet each, cancelled after the old report was written
        for (player, what, old_bets, new_bets, *_) in go("SELECT * FROM differences"):
            late = [b for b in go(ONE_PLAYER.replace("1042", str(player))) if b[4] == "cancelled" and b[6] > two_reports.WRITTEN]
            self.assertEqual((what, old_bets - new_bets, [str(b[6])[:10] for b in late]), ("changed", 1, ["2026-12-02"]))

    def test_the_fixes_work_in_any_order(self):
        """Every one of them makes the number smaller, whatever the player finds first."""
        for first in range(4):
            new, before = FIRST_NEW, 592
            for fix in FIXES[first:] + FIXES[:first]:
                new = swap(new, *fix)
                found = reports.compared(new)
                left = sum(m != "." for m in found["marks"])
                self.assertLess(left, before, fix)
                before = left
            self.assertEqual(before, 3)

    def test_halfway(self):
        """With the LEFT JOIN alone, the number stays the same. The guide says what that means."""
        new = swap(FIRST_NEW, CANCELLED, LAST_DAY, TWINS)
        marks = [reports.compared(sql)["marks"] for sql in (new, swap(new, NO_COUNTRY[0]), swap(new, NO_COUNTRY[1]))]
        self.assertEqual([(m.count("c"), m.count("m")) for m in marks], [(9, 7), (16, 0), (3, 7)])

    def test_the_missing_players_have_two_reasons(self):
        """The guide says so. One reason hides behind the other, so the first players that somebody sees are all alike."""
        self.con.execute(swap(FIRST_NEW, CANCELLED))
        self.con.execute(COMPARE)
        missing = [p for p, in self.con.execute("SELECT player_id FROM differences WHERE what = 'missing'").fetchall()]
        known = {p for p, in self.con.execute("SELECT player_id FROM players").fetchall()}
        self.assertEqual(sum(p in known for p in missing), 18)
        self.assertEqual(sum(p not in known for p in missing), 7)

    def test_the_tool_says_what_to_do_when_the_file_is_open(self):
        with mock.patch("pathlib.Path.replace", side_effect=PermissionError), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(two_reports.main(), 1)
        self.assertIn(".quit", out.getvalue())
        self.assertEqual(list((ROOT / "data").glob("*.part")), [])

    def test_a_terminal_that_was_closed_without_quit(self):
        """It leaves a .wal file. DuckDB would try to put it into the new database."""
        helpers.fresh_root("data")
        old = ROOT / (two_reports.FILE + ".wal")
        old.write_bytes(b"from the old file")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(two_reports.main(), 0)
        self.assertFalse(old.exists())

    def test_the_films(self):
        self.assertEqual(len(FILMS), 4)
        ends = [watchsql.watch(code, "reports")["steps"][-1]["view"]["rows"] for code in FILMS]
        order = lambda rows: sorted(rows, key=repr)
        self.assertEqual([order(r["c"] for r in rows if r.get("s") != "off") for rows in ends],
                         [order([None if v is None else str(v) for v in row] for row in self.small(code)) for code in FILMS])

    @staticmethod
    def small(code: str) -> list:
        from datashift.content import sample
        with duckdb.connect() as con:
            for table, columns in sample.REPORTS["tables"].items():
                con.execute(f"CREATE TABLE {table} ({', '.join(columns)})")
            con.execute(sample.REPORTS["data"])
            return con.execute(code).fetchall()


class CheckTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("sql", "data")
        (ROOT / two_reports.FILE).write_bytes(b"the check never opens this file")

    def says(self, new: str = RIGHT, compare: str = COMPARE) -> str:
        save(reports.NEW, new)
        save(reports.COMPARE, compare)
        rep = check.two_reports(None)
        self.assertNotEqual(rep.passed, bool(helpers.failed(rep)))
        return " / ".join(f"{i['label']}: {i['detail']}" for i in rep.items if not i["ok"])

    def test_the_right_files(self):
        self.assertEqual(self.says(), "")
        # Other ways to write the same
        self.assertEqual(self.says(swap(RIGHT, ("b.placed_at >= '2026-11-01' AND b.placed_at < '2026-12-01'", "date_trunc('month', b.placed_at) = '2026-11-01'")),
                                   COMPARE.replace("o.bets <> n.bets", "o.bets IS DISTINCT FROM n.bets")), "")
        self.assertEqual(self.says(compare=COMPARE.replace("CREATE OR REPLACE VIEW", "CREATE OR REPLACE TABLE")), "")

    def test_nothing_is_there(self):
        (ROOT / two_reports.FILE).unlink()
        said = [i["detail"] for i in check.two_reports(None).items]
        self.assertEqual(len(said), 3)
        self.assertIn("python -m datashift.tools.two_reports", said[0])

    def test_every_mistake_alone(self):
        for n in range(4):
            with self.subTest(n):
                new = swap(FIRST_NEW, *(pair for i, fix in enumerate(FIXES) if i != n for pair in fix))
                said = self.says(new)
                self.assertRegex(said, r"players aren't right yet\. For example player \d+: the rules give .+, and your report has .+\.")

    def test_half_of_the_country(self):
        self.assertIn("your report has country NULL,", self.says(swap(RIGHT, ("coalesce(p.country, 'unknown') AS country", "p.country"))))

    def test_the_three_players_stay(self):
        said = self.says(swap(RIGHT, ("b.status <> 'cancelled'", "(b.status <> 'cancelled' OR b.changed_at >= '2026-12-01 06:00')")))
        self.assertIn("cancelled on 2 December", said)

    def test_a_query_that_only_fits_this_file(self):
        lost = min(self.players(**check.OTHER_BETS) - self.players())
        said = self.says(swap(RIGHT, ("WHERE ", f"WHERE b.player_id <> {lost} AND ")))
        self.assertIn("It's also right for other bets", said)

    @staticmethod
    def players(**bets) -> set:
        with reports.database(**bets) as con:
            return set(reports.run(con, RIGHT))

    def test_a_new_report_that_does_not_run(self):
        for new, part in ((swap(RIGHT, ("b.status", "b.state")), "state"),
                          (RIGHT.split("AS\n", 1)[1], "CREATE OR REPLACE TABLE new_report AS"),
                          (swap(RIGHT, ("AS paid_out", "AS paid")), "needs this column, too: `paid_out`"),
                          ("CREATE OR REPLACE TABLE new_report AS SELECT * FROM read_csv('sql/x.csv')", "mustn't open other files"),
                          ("COPY web_bets TO 'stolen.csv'", "mustn't open other files"),
                          ("", "The file is empty")):
            with self.subTest(part):
                self.assertIn(part, self.says(new))
        self.assertFalse((ROOT / "stolen.csv").exists())

    def test_two_rows_for_one_player(self):
        self.assertIn("There should be one row for each player", self.says(swap(RIGHT, ("GROUP BY b.player_id", "GROUP BY b.game, b.player_id"))))

    def test_what_the_comparison_misses(self):
        for old, new, part in ((PAID, "", "only `paid_out` is different"),
                               (COUNTRY, "", "only the country is different"),
                               ("o.country IS DISTINCT FROM n.country", "o.country <> n.country", "`IS DISTINCT FROM` can"),
                               ("\n   OR o.staked <> n.staked", "", "only `staked` is different"),
                               ("FULL JOIN", "LEFT JOIN", "only in the new report"),
                               ("FULL JOIN", "RIGHT JOIN", "only in the old report"),
                               ("coalesce(o.player_id, n.player_id)", "o.player_id", "`coalesce(o.player_id, n.player_id)`"),
                               ("ON n.player_id = o.player_id", "ON n.country = o.country", "twice"),
                               ("'missing'", "'gone'", "It says `gone` for a player who is `missing`"),
                               ("AS what", "AS kind", "no column `what`"),
                               ("VIEW differences", "VIEW diffs", "no view `differences`"),
                               ("FROM old_report", "FROM older_report", "older_report"),
                               ("o.country IS DISTINCT FROM n.country", "coalesce(o.country, 'x') <> coalesce(n.country, 'y')", "`NULL` in both"),
                               ("WHERE o.player_id IS NULL", "WHERE true OR o.player_id IS NULL", "the same in both")):
            with self.subTest(part):
                rep = check.Report()
                check._compare(rep, swap(COMPARE, (old, new)))
                (item,) = [i for i in rep.items if not i["ok"]]       # one clear message, and not two
                self.assertIn(part, item["detail"])


class PictureTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("sql")

    def test_the_letters(self):
        first = reports.compared(two_reports.ASSISTANT)
        self.assertEqual({m: first["marks"].count(m) for m in "cxm"}, {"c": 544, "x": 24, "m": 24})
        self.assertEqual(len(first["players"]), len(first["marks"]))
        self.assertEqual(first["marks"][first["players"].index(1042)], "x")
        self.assertEqual(FIRST_NEW, two_reports.ASSISTANT.strip())      # the picture and the guide mean the same query

    def test_it_follows_the_file(self):
        self.assertIsNone(reports.picture()["own"])
        save(reports.NEW, RIGHT)
        own = reports.picture()["own"]
        self.assertEqual((own["marks"].count("c"), own["at"]), (3, os.path.getmtime(ROOT / reports.NEW)))
        save(reports.NEW, "SELEC 1")
        self.assertIn("SELECT", reports.picture()["own"]["error"])
        save(reports.NEW, swap(RIGHT, ("sum(b.stake)", "sum(b.steak)")))
        self.assertIn("`steak`", reports.picture()["own"]["error"])     # in plain words, like everywhere in the game
        (ROOT / reports.NEW).write_bytes(b"\xff\xfe\x00")
        self.assertIn("UTF-8", reports.picture()["own"]["error"])

    def test_a_query_without_an_end(self):
        with mock.patch.object(reports, "SECONDS", 0.6):
            reports.compared.cache_clear()
            said = reports.compared("CREATE TABLE new_report AS SELECT count(*) FROM web_bets a, web_bets b, web_bets c, web_bets d WHERE a.stake + b.stake > c.stake + d.payout")
        reports.compared.cache_clear()
        self.assertIn("a join without a condition", said["error"])

    def test_the_page_can_ask(self):
        s = game.load()
        with mock.patch.object(game, "load", return_value=s), mock.patch.object(game, "_require_open"):
            status, got = request("GET", "/api/missions/4.D/players")
            self.assertEqual((status, got["own"]), (200, None))
            self.assertEqual(request("GET", "/api/missions/4.4/players")[0], 400)
            status, film = request("GET", "/api/missions/4.D/watch/1")
            self.assertEqual(status, 200, film)
        self.assertNotEqual(request("GET", "/api/missions/4.D/players")[0], 200)       # not before the player gets there


class ErrorsTest(unittest.TestCase):
    """The mistakes that this guide invites, in the player's own files."""

    def why(self, sql: str) -> str:
        with reports.database(players=0) as con:
            con.execute("CREATE TABLE new_report AS FROM old_report")
            with self.assertRaises(duckdb.Error) as said:
                con.execute(sql)
            why = explain(sql, said.exception, tables_of(con))
        return f"{why['what']} {why['fix']}"

    def test_a_new_line_in_the_comparison(self):
        start = FIRST_COMPARE.rstrip(";")
        for sql, part in ((FIRST_COMPARE + PAID, "Delete that `;`"),
                          (start + PAID.replace("OR ", ""), "`AND` or `OR`. Here, `o.paid_out` comes directly after the first one"),
                          (start + COUNTRY.replace("OR ", ""), "or `OR` if one is enough"),
                          (start + COUNTRY.replace("FROM ", ""), "`IS DISTINCT FROM n.country`"),
                          (start.replace(" END AS what", " AS what"), "`END` before `AS`"),
                          (start.replace("differences AS", "differences"), "Write `differences AS`")):
            with self.subTest(part):
                self.assertIn(part, self.why(sql))

    def test_a_new_line_in_the_report(self):
        for sql, part in ((FIRST_NEW.rstrip(";") + "\n  AND b.status <> 'cancelled';", "belongs in `WHERE`, before `GROUP BY`"),
                          (swap(FIRST_NEW, ("GROUP BY", "WHERE b.status <> 'cancelled'\nGROUP BY")), "Write all conditions after one `WHERE`"),
                          (swap(FIRST_NEW, ("GROUP BY", "AND b.status <> \"cancelled\"\nGROUP BY")), "`'cancelled'`"),
                          (swap(FIRST_NEW, ("UNION", "UNIONALL")), "`UNION ALL`"),
                          (swap(FIRST_NEW, ("\nJOIN", "\nLEFTJOIN")), "`LEFT JOIN`")):
            with self.subTest(part):
                self.assertIn(part, self.why(sql))


if __name__ == "__main__":
    unittest.main()
