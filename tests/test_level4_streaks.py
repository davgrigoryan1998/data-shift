"""Task 4.S: days on the player's own clock, days in a row, and a calendar. The files are put together from the guide, so a guide that doesn't work fails here."""
import contextlib
import io
import re
import unittest
from unittest import mock

import duckdb

from tests import helpers
from tests.test_level4_events import swap
from tests.test_server import request
from datashift import game, pasted, streaks, watchsql
from datashift.checks import level4_streaks as check
from datashift.content import MISSIONS
from datashift.paths import ROOT
from datashift.reports import sandbox
from datashift.sqlerrors import explain, tables_of
from datashift.streaks import CALENDAR, DAYS, STREAKS
from datashift.tools import streak_bets

TASK = MISSIONS["4.S"]
GUIDE = TASK["body"]
SQL = [code.strip() for code in re.findall(r"^```sql\n(.*?)^```", GUIDE, re.S | re.M)]
FILMS = [code.strip() for code in re.findall(r"^```sql watch\n(.*?)^```", GUIDE, re.S | re.M)]


def the(start: str, nth: int = 0, of: int = 1) -> str:
    """The query of the guide with these words at its start."""
    found = [s for s in SQL if s.startswith(start)]
    if len(found) != of:
        raise AssertionError(f"The guide has {len(found)} queries that start with: {start}")
    return found[nth]


def step(n: int) -> str:
    return re.search(rf"^## Step {n}\..*?(?=^## Step |\Z)", GUIDE, re.S | re.M)[0]


# What the player writes, step by step
UTC = the("CREATE OR REPLACE VIEW player_days")
JOINS = "FROM bets AS b\nJOIN players AS p ON p.player_id = b.player_id\nJOIN countries AS c ON c.country = p.country"
OWN = swap(UTC, ("'UTC'", "c.time_zone"), ("FROM bets AS b", JOINS))
ROW = swap(the("CREATE OR REPLACE VIEW streaks"), ("… AS island", "day - n AS island"), ("GROUP BY …", "GROUP BY player_id, island"))
ALL_DAYS = swap(the("CREATE OR REPLACE VIEW calendar"), ("DATE '2026-10-01', …,", "DATE '2026-10-01', DATE '2026-11-08',"), ("… AS weekday", "dayname(day) AS weekday"))
ADDED = swap(OWN, ("b.placed_at AT TIME ZONE c.time_zone", "b.placed_at + INTERVAL '1 hour' * (CASE p.country WHEN 'Finland' THEN 3 WHEN 'Ireland' THEN 1 ELSE 2 END)"))
OWED = the("WITH earned")
IRISH = the("WITH irish")


def save(days: str | None = OWN, streaks: str | None = ROW, calendar: str | None = ALL_DAYS) -> None:
    (ROOT / "sql").mkdir(exist_ok=True)
    for path, text in ((DAYS, days), (STREAKS, streaks), (CALENDAR, calendar)):
        if text is None:
            (ROOT / path).unlink(missing_ok=True)
        else:
            (ROOT / path).write_text(text, encoding="utf-8")


class GuideTest(unittest.TestCase):
    """Everything in the order of the guide, and every number that it promises."""

    @classmethod
    def setUpClass(cls):
        helpers.fresh_root()
        with contextlib.redirect_stdout(io.StringIO()) as out:
            streak_bets.main()
        cls.printed = out.getvalue()

    def setUp(self):
        self.con = duckdb.connect(str(ROOT / streak_bets.FILE))
        self.addCleanup(self.con.close)
        self.con.execute("SET TimeZone = 'Asia/Tokyo'")         # a computer far away. Only the line of step 1 may change that
        self.con.execute(the("SET TimeZone"))

    def go(self, sql: str) -> list[tuple]:
        return self.con.execute(sql).fetchall()

    def table(self, sql: str) -> None:
        """The result has to stand in the guide, row by row."""
        for row in self.go(sql):
            line = r"│ +" + r" +│ +".join(re.escape(str(v)) for v in row) + r" +│"
            self.assertRegex(GUIDE, line)

    def test_the_whole_guide(self):
        go = self.go
        self.assertIn(self.printed.strip(), GUIDE)
        count, look = the("SELECT count(*) AS days FROM player_days"), "SELECT placed_at,"

        # Step 2: a day in UTC, and a day in Helsinki
        go(UTC)
        self.assertEqual(go(count), [(9714,)])
        first, second = the(look, 0, 2), the(look, 1, 2)
        self.table(first.replace("SELECT placed_at,", "SELECT strftime(placed_at, '%Y-%m-%d %H:%M:%S+00'),"))
        rows = go(first)
        self.assertEqual(len(rows), 8)
        utc, local = ({r[i].day for r in rows} for i in (0, 1))
        self.assertEqual((set(range(14, 22)) - utc, local), ({15, 18, 20}, set(range(14, 22))))
        self.assertEqual([(a.strftime("%H:%M"), b.strftime("%d %H:%M")) for a, b in go(second)], [("20:30", "24 23:30"), ("21:30", "25 23:30")])
        for sql, days in ((ADDED, 9738), (swap(OWN, ("DISTINCT", "")), 18890), (OWN, 9694)):
            go(sql)
            self.assertEqual(go(count), [(days,)])
            self.assertIn(f"{days:,}", step(2))

        # Step 3: the streaks
        go(ROW)
        self.table(the("SELECT * FROM streaks WHERE player_id = 2150"))
        total = the("SELECT count(*) AS streaks, max(days)")
        self.assertEqual(go(total), [(3006, 39)])
        go(swap(ROW, ("GROUP BY player_id, island", "GROUP BY island"), ("SELECT player_id,\n       min(day)", "SELECT min(player_id) AS player_id,\n       min(day)")))
        self.assertGreater(go(total)[0][1], 39)                 # "different players are on the same pile"
        go(ROW)

        # Step 4: the totals hide what's missing
        self.assertEqual(go(the("SELECT (SELECT sum(days // 7)")), [(561, 519)])
        self.assertEqual(go("SELECT 15 // 7"), [(2,)])
        self.assertEqual(go(OWED), [(51, 36)])
        self.assertEqual(go(OWED.replace("difference > 0", "difference < 0")), [(-9, 6)])
        good = TASK["questions"][0]
        self.assertEqual(good["options"][good["answer"]], "51")
        self.assertIn("51 are missing, and 9 were paid by mistake. 51 − 9 = 42", good["explain"])

        # Step 5: Ireland, with and without the empty days
        self.assertEqual(go("SELECT count(*) FROM players WHERE country = 'Ireland'"), [(9,)])
        self.assertEqual(go(IRISH), [(36, 3.17)])
        go(ALL_DAYS)
        self.assertEqual([(d.isoformat(), name, hours) for d, name, hours in go(the("SELECT * FROM calendar WHERE hours <> 24"))], [("2026-10-25", "Sunday", 25)])
        with_all = swap(IRISH, ("SELECT day, count(*) AS players\n    FROM irish\n    GROUP BY day", "SELECT c.day, count(i.player_id) AS players\n    FROM calendar AS c\n    LEFT JOIN irish AS i ON i.day = c.day\n    GROUP BY c.day"))
        self.assertEqual(go(with_all), [(39, 2.92)])
        self.assertEqual(go(swap(with_all, ("count(i.player_id)", "count(*)"))), [(39, 3.0)])
        for n in ("2.92", "3.0,", "3.17", "39 days", "36 days"):
            self.assertIn(n, step(5))

    def test_what_the_guide_says_about_the_clocks(self):
        go = self.go
        hour = "SELECT CAST(TIMESTAMPTZ '2026-10-25 {}+00' AT TIME ZONE 'Europe/Helsinki' AS TIME)"
        self.assertEqual([str(go(hour.format(t))[0][0]) for t in ("00:00", "00:59", "01:00", "02:00")], ["03:00:00", "03:59:00", "03:00:00", "04:00:00"])
        long = "SELECT date_diff('hour', TIMESTAMP '{} 00:00' AT TIME ZONE 'Europe/Helsinki', TIMESTAMP '{} 00:00' AT TIME ZONE 'Europe/Helsinki')"
        self.assertEqual(go(long.format("2026-03-29", "2026-03-30")), [(23,)])
        # "Somebody plays on Monday, but not on Tuesday, and then on Wednesday at 00:30": the old job sees no hole
        go("BEGIN")
        go("DELETE FROM bets")
        go("INSERT INTO bets VALUES (1, 2041, '2026-10-05 17:00+00'), (2, 2041, '2026-10-06 21:30+00'), (3, 2041, '2026-10-07 17:00+00')")
        for sql, found in ((UTC, [3]), (OWN, [1, 1])):
            go(sql)
            go(ROW)
            self.assertEqual([r[3] for r in go("SELECT * FROM streaks ORDER BY first_day")], found)
        go("ROLLBACK")

    def test_the_clock_of_the_tool_is_the_one_of_duckdb(self):
        """The tool works out the summer time itself, because Python on Windows doesn't know the time zones."""
        for country, (zone, *_) in streak_bets.COUNTRIES.items():
            for day in ("2026-10-01 12:00", "2026-10-24 23:30", "2026-10-25 00:10", "2026-10-25 23:59", "2026-11-08 09:00"):
                at = self.go(f"SELECT TIMESTAMP '{day}', (TIMESTAMP '{day}' AT TIME ZONE '{zone}') AT TIME ZONE 'UTC'")[0]
                self.assertEqual(streak_bets.to_utc(country, at[0]), at[1], (country, day))

    def test_the_old_job_has_paid_for_utc_days(self):
        self.go(UTC)
        self.go(ROW)
        self.assertEqual(self.go(OWED), [(None, 0)])
        self.assertEqual(self.go(OWED.replace("difference > 0", "difference < 0")), [(None, 0)])

    def test_the_picture_is_in_the_data(self):
        self.go(OWN)
        for player, _, days in streaks.lanes():
            self.assertEqual([(d - streaks.SHOWN[0]).days for d, in self.go(f"SELECT day FROM player_days WHERE player_id = {player} ORDER BY day")], list(days))

    def test_the_tool_says_what_to_do_when_the_file_is_open(self):
        with mock.patch("pathlib.Path.replace", side_effect=PermissionError), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(streak_bets.main(), 1)
        self.assertIn(".quit", out.getvalue())
        self.assertEqual(list((ROOT / "data").glob("*.part")), [])

    def test_the_films(self):
        self.assertEqual(len(FILMS), 4)
        films = [watchsql.watch(code, "streaks") for code in FILMS]
        self.assertTrue(all(f.get("note") for f in films), films)
        ends = [[r["c"] for r in f["steps"][-1]["view"]["rows"]] for f in films]
        self.assertEqual([r[2] for r in ends[0]], ["1", "2", "3", "4", "5", "1", "2"])
        self.assertEqual([r[3] for r in ends[1]], ["2026-03-01"] * 3 + ["2026-03-03"] * 2 + ["2026-03-02"] * 2)
        self.assertEqual(sorted((r[0], r[3]) for r in ends[2]), [("7", "2"), ("7", "3"), ("8", "2")])
        self.assertEqual([r[1] for r in ends[3]], ["2", "1", "0", "2"])      # "Did you see the 0?"


class Checked:
    def setUp(self):
        helpers.fresh_root("sql", "data")
        (ROOT / streak_bets.FILE).write_bytes(b"the check never opens this file")

    def says(self, **files) -> str:
        save(**files)
        rep = check.streaks_check(None)
        self.assertNotEqual(rep.passed, bool(helpers.failed(rep)))
        return " / ".join(" ".join([i["label"] + ":", i["detail"], *((i.get("why") or {}).get(k) or "" for k in ("what", "fix"))]).strip() for i in rep.items if not i["ok"])


class CheckTest(Checked, unittest.TestCase):
    def test_the_right_files(self):
        self.assertEqual(self.says(), "")
        # Other ways to write the same
        self.assertEqual(self.says(
            days="CREATE OR REPLACE VIEW player_days AS SELECT player_id, date_trunc('day', placed_at AT TIME ZONE time_zone)::DATE AS day FROM bets JOIN players USING (player_id) JOIN countries USING (country) GROUP BY ALL",
            streaks="CREATE OR REPLACE VIEW streaks AS WITH m AS (SELECT *, CASE WHEN lag(day) OVER w = day - 1 THEN 0 ELSE 1 END AS new FROM player_days WINDOW w AS (PARTITION BY player_id ORDER BY day)), "
                    "n AS (SELECT *, sum(new) OVER (PARTITION BY player_id ORDER BY day) AS island FROM m) SELECT player_id, min(day) AS first_day, max(day) AS last_day, count(*) AS days FROM n GROUP BY player_id, island",
            calendar="CREATE OR REPLACE VIEW calendar AS SELECT DATE '2026-10-01' + CAST(i AS INTEGER) AS day, strftime(DATE '2026-10-01' + CAST(i AS INTEGER), '%A') AS weekday, CASE WHEN i = 24 THEN 25 ELSE 24 END AS hours FROM range(39) AS t(i)"), "")

    def test_nothing_is_there(self):
        (ROOT / streak_bets.FILE).unlink()
        said = [i["detail"] for i in check.streaks_check(None).items]
        self.assertEqual(len(said), 4)
        self.assertIn("python -m datashift.tools.streak_bets", said[0])
        for path, words in zip((DAYS, STREAKS, CALENDAR), said[1:]):
            self.assertRegex(step(int(re.search(r"like in step (\d)", words)[1])), rf"[Cc]reate `{re.escape(path)}`")

    def test_the_days(self):
        for sql, part in ((UTC, "still UTC days, like in the old job"),
                          (swap(OWN, ("DISTINCT", "")), "18,890 rows for 9,694 days"),
                          (ADDED, "Until 24 October, all days are right"),
                          (swap(OWN, ("c.time_zone", "'Europe/Helsinki'")), "Every country has its own time zone"),
                          (swap(OWN, ("CAST(b.placed_at AT TIME ZONE c.time_zone AS DATE)", "b.placed_at AT TIME ZONE c.time_zone")), "`day` is TIMESTAMP, so there's still a time in it"),
                          (swap(OWN, ("c.country = p.country", "c.country = p.country AND c.country <> 'Malta'")), "118 players are missing, for example from Malta"),
                          (swap(OWN, ("AS day", "AS days")), "needs this column, too: `day`"),
                          (swap(OWN, ("b.placed_at AT TIME ZONE c.time_zone", "(b.placed_at AT TIME ZONE 'UTC') AT TIME ZONE c.time_zone")), "straight after `b.placed_at`"),
                          (swap(OWN, ("VIEW player_days", "VIEW player_day")), "no view `player_days`")):
            with self.subTest(part):
                self.assertIn(part, self.says(days=sql))


class CheckStreaksTest(Checked, unittest.TestCase):
    def test_the_streaks(self):
        for old, new, part in (("GROUP BY player_id, island", "GROUP BY player_id, day", "Every day is a streak of its own"),
                               ("PARTITION BY player_id ", "", "Every player has their own streaks"),
                               ("GROUP BY player_id, island", "GROUP BY island", "player_id"),
                               ("day - n AS island", "day + n AS island", "Every day is a streak of its own"),
                               ("count(*) AS days", "max(n) AS days", "`days` isn't"),
                               ("GROUP BY player_id, island", "GROUP BY player_id, island\nHAVING count(*) > 1", "One single day is a streak of 1"),
                               ("GROUP BY player_id, island", "GROUP BY player_id, island, month(day)", "into the next month"),
                               ("GROUP BY player_id, island", "GROUP BY player_id", "When a day is missing"),
                               ("count(*) AS days", "count(*) AS day", "needs this column, too: `days`")):
            with self.subTest(new):
                self.assertIn(part, self.says(streaks=swap(ROW, (old, new))))
        self.assertIn("With the real bets", self.says(streaks=swap(ROW, ("FROM player_days", "FROM player_days\n    WHERE player_id < 2000 OR day > DATE '2026-10-04'"))))

    def test_the_calendar(self):
        for old, new, part in (("DATE '2026-11-08'", "DATE '2026-11-07'", "8 November is missing"),
                               ("DATE '2026-11-08'", "DATE '2026-11-30'", "goes on until 30 November"),
                               ("DATE '2026-10-01'", "DATE '2026-09-01'", "starts on 1 September"),
                               ("INTERVAL '1 day'", "INTERVAL '2 days'", "2 October is missing"),
                               ("INTERVAL '1 day'", "INTERVAL '12 hours'", "there twice"),
                               ("dayname(day)", "dayofweek(day)", "like `Thursday`: `dayname(day)`"),
                               ("CAST(day AS TIMESTAMP)     AT TIME ZONE 'Europe/Helsinki'", "CAST(day AS TIMESTAMP)     AT TIME ZONE 'UTC'", "should have 24 hours"),
                               ("AS weekday", "AS name", "needs this column, too: `weekday`")):
            with self.subTest(new):
                self.assertIn(part, self.says(calendar=swap(ALL_DAYS, (old, new))))
        # The calendar has nothing to do with the days, so both are said at once
        self.assertRegex(self.says(days=UTC, calendar=swap(ALL_DAYS, ("DATE '2026-11-08'", "DATE '2026-11-07'"))), "UTC days.* / .*8 November")

    def test_a_query_that_only_fits_this_file(self):
        self.assertIn("It's also right for other players", self.says(days=swap(OWN, ("SELECT DISTINCT", "SELECT DISTINCT --")).replace("c.time_zone", "CASE WHEN p.player_id = (SELECT max(player_id) FROM players) AND (SELECT count(*) FROM players) <> 505 THEN 'Asia/Tokyo' ELSE c.time_zone END")))

    def test_a_file_that_wants_more(self):
        for sql in ("COPY bets TO 'stolen.csv'", "ATTACH 'other.duckdb'"):
            with self.subTest(sql):
                self.assertIn("mustn't open other files", self.says(days=sql))
        self.assertFalse((ROOT / "stolen.csv").exists())


class PictureTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("sql")

    def test_it_follows_the_files(self):
        got = streaks.picture()
        self.assertEqual((got["mine"], got["streaks"], got["error"], len(got["days"])), (None, None, None, 23))
        self.assertEqual([p["player"] for p in got["players"]], [2041, 2077, 2103, 2150, 2188])
        self.assertEqual([[n for *_, n in p["streaks"]] for p in got["players"]], [[8], [7], [7], [6, 4], [8]])
        save(UTC, None, None)
        got = streaks.picture()
        self.assertEqual((got["mine"][2041], got["streaks"]), ([2, 4, 5, 7, 9], None))
        long = lambda: {p: [n for *_, n in s] for p, s in streaks.picture()["streaks"].items()}
        save(UTC)
        self.assertEqual(long(), {2041: [1, 2, 1, 1], 2077: [7], 2103: [7], 2150: [6, 4], 2188: [8]})
        save(ADDED)
        self.assertEqual(long()[2077], [4, 2])                      # the clocks
        save(swap(OWN, ("DISTINCT", "")))
        self.assertNotEqual(long()[2103], [7])                      # more than one bet on a day
        save()
        self.assertEqual(long(), {p["player"]: [n for *_, n in p["streaks"]] for p in got["players"]})

    def test_errors_in_plain_words(self):
        for files, file, part in (({"days": swap(OWN, ("b.player_id,", "b.player_id"))}, DAYS, "comma"),
                                  ({"streaks": the("CREATE OR REPLACE VIEW streaks")}, STREAKS, "`…`")):
            with self.subTest(part):
                save(**files)
                self.assertEqual(streaks.picture()["error"]["file"], file)
                self.assertIn(part, streaks.picture()["error"]["text"])
        self.assertEqual(len(streaks.picture()["mine"]), 5)         # the first file is fine, so its days stay

    def test_the_page_can_ask(self):
        s = game.load()
        with mock.patch.object(game, "load", return_value=s), mock.patch.object(game, "_require_open"):
            status, got = request("GET", "/api/missions/4.S/streaks")
            self.assertEqual((status, len(got["players"]), got["streaks"]), (200, 5, None))
            self.assertEqual(request("GET", "/api/missions/4.4/streaks")[0], 400)
            self.assertEqual(request("GET", "/api/missions/4.S/watch/3")[0], 200)
        self.assertNotEqual(request("GET", "/api/missions/4.S/streaks")[0], 200)       # not before the player gets there


class ErrorsTest(unittest.TestCase):
    """The mistakes that this guide invites, in the player's own files. The "Error?" window explains them, too."""

    def why(self, sql: str) -> str:
        with sandbox(lambda con: streak_bets.fill(con, players=1)) as con:
            con.execute(OWN)
            with self.assertRaises(duckdb.Error) as said:
                con.execute(sql)
                con.execute("SELECT * FROM " + re.search(r"VIEW (\w+)", sql)[1]).fetchall()
            why = explain(sql, said.exception, tables_of(con))
        self.assertIsNotNone(why, said.exception)
        return f"{why['what']} {why['fix']}"

    def test_the_mistakes(self):
        for sql, part in ((swap(OWN, ("c.time_zone", "'Europe/Helsinky'")), "Europe/Helsinki"),
                          (swap(OWN, ("\nJOIN countries AS c ON c.country = p.country", "")), "`c`"),
                          (swap(UTC, ("'UTC'", "c.time_zone")), "`c`"),
                          (swap(OWN, ("b.player_id,", "player_id,")), "player_id"),
                          (swap(ROW, ("CAST(row_number() OVER (PARTITION BY player_id ORDER BY day)\n                AS INTEGER)", "row_number() OVER (PARTITION BY player_id ORDER BY day)")), "AS INTEGER"),
                          (swap(ROW, ("GROUP BY player_id, island", "GROUP BY island")), "player_id"),
                          (the("CREATE OR REPLACE VIEW streaks"), "`…`"),
                          (the("CREATE OR REPLACE VIEW calendar"), "`…`"),
                          (swap(ALL_DAYS, ("DATE '2026-11-08'", "2026-11-08")), "quotes"),
                          (swap(ALL_DAYS, ("INTERVAL '1 day'", "1")), "`INTERVAL '1 day'`"),
                          (swap(OWN, ("c.time_zone", "'Finland'")), "a big city there"),
                          (swap(ALL_DAYS, ("DATE '2026-11-08'", "DATE '2026-11-31'")), "2026-11-31"),
                          (swap(ALL_DAYS, ("dayname(day)", "dayname")), "dayname")):
            with self.subTest(part):
                self.assertIn(part, self.why(sql))

    def test_the_error_window(self):
        """The same mistakes, pasted from the DuckDB terminal. The query stands in the player's file."""
        helpers.fresh_root("sql")
        number = swap(ROW, ("CAST(row_number() OVER (PARTITION BY player_id ORDER BY day)\n                AS INTEGER)", "row_number() OVER (PARTITION BY player_id ORDER BY day)"))
        for files, view, part, place in (({"streaks": number}, "streaks", "CAST(n AS INTEGER)", "`sql/4.S_streaks.sql`, line 9"),
                                         ({"days": swap(OWN, ("c.time_zone", "'Europe/Helsinky'"))}, "player_days", "Do you mean `'Europe/Helsinki'`?", ""),
                                         ({"calendar": swap(ALL_DAYS, ("DATE '2026-11-08'", "2026-11-08"))}, "calendar", "single quotes", "`sql/4.S_calendar.sql`, line 4")):
            with self.subTest(part), sandbox(lambda con: streak_bets.fill(con, players=1)) as con:
                save(**files)
                con.execute(OWN)
                with self.assertRaises(duckdb.Error) as said:
                    con.execute(next(iter(files.values())))
                    con.execute(f"SELECT * FROM {view}").fetchall()
                got = pasted.read(f"D .read sql/4.S.sql\n{said.exception}")
                self.assertIn(part, got["why"]["fix"])
                self.assertEqual(got["where"], place)


if __name__ == "__main__":
    unittest.main()
