"""Task 4.F: app events in JSON, visits and a funnel. The files are put together from the guide, so a guide that doesn't work fails here."""
import contextlib
import io
import json
import re
import unittest
from unittest import mock

import duckdb

from tests import helpers
from tests.test_server import request
from datashift import game, visits, watchsql
from datashift.checks import level4_events as check
from datashift.content import MISSIONS
from datashift.paths import ROOT
from datashift.reports import sandbox
from datashift.sqlerrors import explain, tables_of
from datashift.tools import app_taps
from datashift.visits import EVENTS, FUNNEL, VISITS

GUIDE = MISSIONS["4.F"]["body"]
SQL = [code.strip() for code in re.findall(r"^```sql\n(.*?)^```", GUIDE, re.S | re.M)]
FILMS = [code.strip() for code in re.findall(r"^```sql watch\n(.*?)^```", GUIDE, re.S | re.M)]


def the(start: str) -> str:
    """The query of the guide with these words at its start."""
    found = [s for s in SQL if s.startswith(start)]
    if len(found) != 1:
        raise AssertionError(f"The guide has {len(found)} queries that start with: {start}")
    return found[0]


def swap(text: str, *pairs: tuple[str, str]) -> str:
    for old, new in pairs:
        if text.count(old) != 1:
            raise AssertionError(f"{text.count(old)} times: {old}")
        text = text.replace(old, new)
    return text


# What the player writes, step by step
FIRST = the("CREATE OR REPLACE VIEW events")
SEVEN = swap(FIRST, ("AS version\n", "AS version,\n       event -> 'app' ->> 'system' AS system,\n       event -> 'data' ->> 'method' AS method\n"))
ONCE = swap(SEVEN, ("SELECT ", "SELECT DISTINCT "))
PLAYER = swap(ONCE, ("event ->> 'player_id'", "coalesce(event ->> 'player_id', event -> 'player' ->> 'id')"))
RIGHT = swap(PLAYER, ("event ->> 'name'                       AS name", the("CASE event ->> 'name'").replace("the new name", "deposit_success")))
LONG, TOTAL = "previous_at IS NULL OR happened_at - previous_at > INTERVAL '30 minutes'", "sum(is_new) OVER (PARTITION BY player_id ORDER BY happened_at)"
NUMBERED = swap(the("CREATE OR REPLACE VIEW numbered_events"), ("CASE WHEN …", f"CASE WHEN {LONG}"), ("       … AS visit", f"       {TOTAL} AS visit"))
STEPS = swap(the("CREATE OR REPLACE VIEW funnel"),
             ("AS chosen\n               -- two more: confirmed and done".replace("               --", "           --"), "AS chosen,\n           bool_or(name = 'deposit_confirm') AS confirmed,\n           bool_or(name = 'deposit_done') AS done"),
             ("AS opened\n       -- three more: chosen, confirmed and done", "AS opened,\n       count(*) FILTER (WHERE chosen) AS chosen,\n       count(*) FILTER (WHERE confirmed) AS confirmed,\n       count(*) FILTER (WHERE done) AS done"))
COUNT_VISITS, PER_VERSION = the("SELECT count(*) AS visits"), the("SELECT version, count(*) AS events")
TWICE, SECOND_SOURCE, SYSTEMS = the("SELECT count(*) AS rows"), the("SELECT (SELECT count(*) FROM payments)"), the("SELECT version, system")


def save(events: str | None = RIGHT, numbered: str | None = NUMBERED, funnel: str | None = STEPS) -> None:
    (ROOT / "sql").mkdir(exist_ok=True)
    for path, text in ((EVENTS, events), (VISITS, numbered), (FUNNEL, funnel)):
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
            app_taps.main()
        cls.printed = out.getvalue()

    def setUp(self):
        self.con = duckdb.connect(str(ROOT / app_taps.FILE))
        self.addCleanup(self.con.close)

    def go(self, sql: str) -> list[tuple]:
        return self.con.execute(sql).fetchall()

    def test_the_whole_guide(self):
        go = self.go
        self.assertIn(self.printed.strip(), GUIDE)
        shown = json.loads(re.search(r"^```json\n(.*?)^```", GUIDE, re.S | re.M)[1])
        self.assertEqual(json.loads(go(the("SELECT event FROM raw_events LIMIT 1"))[0][0]), shown)

        # Step 2: seven columns
        go(FIRST)
        go(SEVEN)
        rows = go(the("SELECT * FROM events WHERE method IS NOT NULL"))
        self.assertEqual([len(r) for r in rows], [7, 7, 7])
        self.assertTrue(all(r[3].startswith("deposit") for r in rows), rows)
        self.assertEqual(sorted(m for m, in go("SELECT DISTINCT method FROM events WHERE method IS NOT NULL")), ["bank", "card", "wallet"])

        # Step 3: events that came twice, and a key that has moved
        self.assertEqual(go(TWICE), [(19363, 18621)])
        go(ONCE)
        self.assertEqual(go(TWICE), [(18621, 18621)])
        rows = go(PER_VERSION)
        self.assertEqual(rows, [("4.9", 10797, 10797), ("5.0", 7824, 0)])
        for version, events, players in rows:
            self.assertIn(f"│ {version}     │ {events:>6} │ {players:>11} │", GUIDE)
        new = json.loads(go(the("SELECT event FROM raw_events WHERE"))[0][0])
        self.assertNotIn("player_id", new)
        self.assertIn("id", new["player"])
        go(PLAYER)
        self.assertEqual(go(PER_VERSION)[1], ("5.0", 7824, 7824))

        # Step 4: the visits, and the numbers of the typical mistakes
        numbers = {"right": NUMBERED, "20": swap(NUMBERED, ("30 minutes", "20 minutes")), "from 30": swap(NUMBERED, ("> INTERVAL", ">= INTERVAL")),
                   "lag": swap(NUMBERED, ("lag(happened_at) OVER (PARTITION BY player_id ", "lag(happened_at) OVER (")),
                   "sum": swap(NUMBERED, ("sum(is_new) OVER (PARTITION BY player_id ", "sum(is_new) OVER (")), "both": NUMBERED.replace("PARTITION BY player_id ", "")}
        found = {}
        for name, sql in numbers.items():
            go(sql)
            found[name] = go(COUNT_VISITS)[0][0]
        self.assertEqual(found, {"right": 3689, "20": 3909, "from 30": 3739, "lag": 956, "sum": 9611, "both": 962})
        self.assertIn("*You should see* 3,689. If it's 3,739,", GUIDE)
        self.assertIn("if it's 956, 962 or 9,611, a `PARTITION BY` is missing", GUIDE)
        self.assertIn("3,909", MISSIONS["4.F"]["questions"][2]["q"])
        self.assertLess(go("SELECT count(*) FROM events WHERE name = 'app_open'")[0][0], 3689)       # so nobody can count that instead
        go(NUMBERED)

        # Step 5: taps are not visits
        self.assertEqual(dict(go(the("SELECT name, count(*) AS taps"))), {"deposit_open": 519, "deposit_method": 767})
        go(STEPS)
        rows = go(the("SELECT * FROM funnel"))
        for r in rows:
            self.assertIn(f"│ {r[0]}     │ {r[1]:>6} │ {r[2]:>6} │ {r[3]:>6} │ {r[4]:>9} │ {r[5]:>5} │", GUIDE)
        self.assertEqual(rows[1][5], 0)

        # Step 6: the zero is only a name. One file changes, and the other two views follow
        self.assertEqual(go(SECOND_SOURCE), [(887, 577)])
        names = go(the("SELECT version, name, count(*) AS events"))
        only = {n for v, n, _ in names if v == "5.0"} - {n for v, n, _ in names if v == "4.9"}
        self.assertEqual([(n, c) for v, n, c in names if n in only], [("deposit_success", 310)])
        go(RIGHT)
        self.assertEqual(go(SECOND_SOURCE), [(887, 887)])
        self.assertEqual(go(the("SELECT * FROM funnel")), [("4.9", 2169, 738, 660, 608, 577), ("5.0", 1520, 519, 474, 331, 310)])

        # Step 7: who is it?
        lost = lambda r: 1 - r[-1] / r[-2]
        rows = go(SYSTEMS)
        self.assertEqual(len(rows), 4)
        for r in rows:
            if r[:2] == ("5.0", "android"):
                self.assertAlmostEqual(lost(r), 0.5, delta=0.05)
            else:
                self.assertLess(lost(r), 0.1, r)
        rows = go(swap(SYSTEMS, ("SELECT version, system,", "SELECT version, system, method,"), ("GROUP BY version, system", "GROUP BY version, system, method"), ("ORDER BY system,", "ORDER BY system, method,")))
        rows = [r for r in rows if r[2]]
        self.assertEqual(max(rows, key=lost), ("5.0", "android", "card", 160, 17))
        self.assertLess(sorted(map(lost, rows))[-2], 0.2)          # and nobody else comes near it
        tried = go(the("SELECT happened_at, name, method"))
        self.assertEqual([n for _, n, _ in tried].count("deposit_method"), 4)
        self.assertNotIn("deposit_confirm", [n for _, n, _ in tried])

    def test_every_deposit_in_the_app_has_arrived(self):
        """The second source has to be a real one: the same players, and nearly the same time."""
        self.go(RIGHT)
        self.assertEqual(self.go("SELECT count(*) FROM payments p WHERE NOT EXISTS (SELECT 1 FROM events e WHERE e.name = 'deposit_done' AND e.player_id = p.player_id "
                                 "AND abs(date_diff('second', e.happened_at, p.paid_at)) < 600)"), [(0,)])

    def test_the_picture_is_in_the_data(self):
        """The five players of the picture have exactly these events in the file, too."""
        self.go(RIGHT)
        end = app_taps.EVENING.replace(hour=0) + (app_taps.EVENING - app_taps.EVENING.replace(hour=0)) * 1.4
        for player, steps in visits.evening():
            rows = self.go(f"SELECT date_diff('minute', TIMESTAMP '{app_taps.EVENING}', happened_at), name FROM events WHERE player_id = {player} AND happened_at BETWEEN '{app_taps.EVENING}' AND '{end}' ORDER BY happened_at")
            self.assertEqual([m for m, _ in rows], [m for m, _ in steps], player)
        self.assertIn("It's the fourth player in the picture", GUIDE)
        self.assertEqual(list(app_taps.LANES)[3], 1046)

    def test_the_tool_says_what_to_do_when_the_file_is_open(self):
        with mock.patch("pathlib.Path.replace", side_effect=PermissionError), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(app_taps.main(), 1)
        self.assertIn(".quit", out.getvalue())
        self.assertEqual(list((ROOT / "data").glob("*.part")), [])

    def test_the_films(self):
        self.assertEqual(len(FILMS), 4)
        films = [watchsql.watch(code, "taps") for code in FILMS]
        self.assertTrue(all(f["note"] for f in films))             # the numbers are different from the player's
        ends = [[r["c"] for r in f["steps"][-1]["view"]["rows"] if r.get("s") != "off"] for f in films]
        self.assertEqual(ends[0][-1], ["app_open", "5.0", None])   # "Did you see the last row? It has no player"
        self.assertEqual([r[-1] for r in ends[2]], ["1", "1", "2", "2", "1", "1"])
        self.assertEqual(sorted(ends[3]), [["7", "1", "true", "true"], ["7", "2", "false", "false"], ["8", "1", "true", "false"]])


class Checked:
    def setUp(self):
        helpers.fresh_root("sql", "data")
        (ROOT / app_taps.FILE).write_bytes(b"the check never opens this file")

    def says(self, **files) -> str:
        save(**files)
        rep = check.app_visits(None)
        self.assertNotEqual(rep.passed, bool(helpers.failed(rep)))
        return " / ".join(" ".join([i["label"] + ":", i["detail"], *((i.get("why") or {}).get(k) or "" for k in ("what", "fix"))]).strip() for i in rep.items if not i["ok"])


class CheckTest(Checked, unittest.TestCase):
    def test_the_right_files(self):
        self.assertEqual(self.says(), "")
        # Other ways to write the same
        self.assertEqual(self.says(
            events=swap(RIGHT, ("SELECT DISTINCT ", "SELECT ")).rstrip(";") + "\nQUALIFY row_number() OVER (PARTITION BY event ->> 'event_id' ORDER BY received_at) = 1;",
            numbered="CREATE OR REPLACE VIEW numbered_events AS WITH p AS (SELECT *, lag(happened_at) OVER (PARTITION BY player_id ORDER BY happened_at, event_id) AS b FROM events) "
                     "SELECT * EXCLUDE (b), count(CASE WHEN b IS NULL OR happened_at > b + INTERVAL 30 MINUTES THEN 1 END) OVER (PARTITION BY player_id ORDER BY happened_at, event_id) AS visit FROM p",
            funnel="CREATE OR REPLACE VIEW funnel AS SELECT version, count(DISTINCT (player_id, visit)) AS visits, "
                   + ", ".join(f"count(DISTINCT (player_id, visit)) FILTER (WHERE name = 'deposit_{a}') AS {b}" for a, b in (("open", "opened"), ("method", "chosen"), ("confirm", "confirmed"), ("done", "done")))
                   + " FROM numbered_events GROUP BY version"), "")

    def test_nothing_is_there(self):
        (ROOT / app_taps.FILE).unlink()
        said = [i["detail"] for i in check.app_visits(None).items]
        self.assertEqual(len(said), 4)
        self.assertIn("python -m datashift.tools.app_taps", said[0])
        # The check sends the player to the step where the guide talks about this file
        for path, words in zip((EVENTS, VISITS, FUNNEL), said[1:]):
            step = re.search(r"like in step (\d)", words)[1]
            part = re.search(rf"^## Step {step}\..*?(?=^## Step |\Z)", GUIDE, re.S | re.M)[0]
            self.assertRegex(part, rf"[Cc]reate `{re.escape(path)}`")

    def test_the_view_of_the_events(self):
        for old, new, part in (("DISTINCT ", "", "some of them are there twice"),
                               ("coalesce(event ->> 'player_id', event -> 'player' ->> 'id')", "(event ->> 'player_id')", "events from version 5.0 have no player"),
                               ("coalesce(event ->> 'player_id', event -> 'player' ->> 'id')", "(event -> 'player' ->> 'id')", "events from version 4.9 have no player"),
                               ("WHEN 'deposit_success'", "WHEN 'deposit_sucess'", "still called `deposit_success`"),
                               ("event ->> 'event_id' ", "event -> 'event_id' ", "The last arrow has to be `->>`"),
                               ("'event_id'", "'eventid'", "`event_id` is empty in every row"),
                               ("CAST(event ->> 'at' AS TIMESTAMP)", "event ->> 'at'", "`happened_at` is VARCHAR, not a time"),
                               ("CAST(event ->> 'at' AS TIMESTAMP)", "received_at", "there twice"),
                               ("event -> 'data' ->> 'method'", "event ->> 'method'", "It comes from `data`, and there `method`"),
                               ("FROM raw_events", "FROM raw_events WHERE (event ->> 'player_id') IS NOT NULL", "7,824 events are missing"),
                               (",\n       event -> 'data' ->> 'method' AS method", "", "needs this column, too: `method`"),
                               ("VIEW events", "VIEW event", "no view `events`")):
            with self.subTest(part):
                self.assertIn(part, self.says(events=swap(RIGHT, (old, new))))


class CheckVisitsTest(Checked, unittest.TestCase):
    def test_the_visits(self):
        for old, new, part in (("> INTERVAL", ">= INTERVAL", "exactly 30 minutes is still the same visit"),
                               ("happened_at - previous_at > INTERVAL '30 minutes'", "date_diff('minute', previous_at, happened_at) > 30", "30 minutes and one second"),
                               ("lag(happened_at) OVER (PARTITION BY player_id ", "lag(happened_at) OVER (", "Both windows need a `PARTITION BY player_id`"),
                               ("sum(is_new) OVER (PARTITION BY player_id ", "sum(is_new) OVER (", "Both windows need a `PARTITION BY player_id`"),
                               ("sum(is_new) OVER (PARTITION BY player_id ORDER BY happened_at)", "sum(is_new) OVER (PARTITION BY player_id)", "is there an `ORDER BY` in the window"),
                               ("THEN 1 ELSE 0", "THEN 0 ELSE 1", "Only an event after a long pause gets a 1"),
                               ("lag(happened_at) OVER (PARTITION BY player_id ORDER", "lag(happened_at) OVER (PARTITION BY player_id, CAST(happened_at AS DATE) ORDER", "after midnight"),
                               ("30 minutes", "20 minutes", "exactly 30 minutes is still"),
                               ("INTERVAL '30 minutes'", "30", "Write the unit, too"),
                               ("INTERVAL '30 minutes'", "INTERVAL '30'", "does your limit have its unit"),        # no error: these are 30 seconds
                               ("AS visit", "AS visits", "needs this column, too: `visit`")):
            with self.subTest(new):
                self.assertIn(part, self.says(numbered=swap(NUMBERED, (old, new))))
        self.assertIn("`visit` is `NULL`", self.says(numbered=swap(NUMBERED, ("previous_at IS NULL OR ", ""), ("THEN 1 ELSE 0", "THEN 1"))))


class CheckFunnelTest(Checked, unittest.TestCase):
    def test_the_funnel(self):
        taps = "CREATE OR REPLACE VIEW funnel AS SELECT version, count(DISTINCT (player_id, visit)) AS visits, " + ", ".join(
            f"count(*) FILTER (WHERE name = 'deposit_{a}') AS {b}" for a, b in (("open", "opened"), ("method", "chosen"), ("confirm", "confirmed"), ("done", "done"))) + " FROM numbered_events GROUP BY version"
        for sql, part in ((taps, "`chosen` should be 474, and your view has 767. That's the number of taps"),
                          (swap(STEPS, ("FROM numbered_events", "FROM numbered_events WHERE name LIKE 'deposit%'")), "also the ones without a deposit"),
                          (swap(STEPS, ("SELECT player_id, visit, version", "SELECT visit, version"), ("GROUP BY player_id, visit, version", "GROUP BY visit, version")), "It's the number of all visits"),
                          (swap(STEPS, ("name = 'deposit_confirm'", "name = 'deposit_confirmed'")), "at least one `deposit_confirm`"),
                          (swap(STEPS, ("SELECT version,\n", "SELECT max(version) AS version,\n"), ("FROM visits\nGROUP BY version", "FROM visits")), "one row for each version of the app"),
                          (swap(STEPS, ("AS opened,\n           bool_or(name = 'deposit_method')", "AS opened\n           bool_or(name = 'deposit_method')")), "comma")):
            with self.subTest(part):
                self.assertIn(part, self.says(funnel=sql))

    def test_a_query_that_only_fits_this_week(self):
        with sandbox(lambda con: app_taps.fill(con, **check.OTHER)) as con:
            other = con.execute("SELECT min(event ->> 'event_id') FROM raw_events").fetchone()[0]
        self.assertIn("It's also right for another week", self.says(events=RIGHT.replace("FROM raw_events", f"FROM raw_events WHERE event ->> 'event_id' <> '{other}'")))
        self.assertIn("The funnel is also right for another week", self.says(funnel=swap(STEPS, ("count(*) FILTER (WHERE done)", "CASE version WHEN '4.9' THEN 577 ELSE 310 END"))))
        self.assertIn("1 events that the app has never sent", self.says(events=RIGHT.rstrip(";") + "\nUNION ALL SELECT 'x', 1, now()::TIMESTAMP, 'app_open', '4.9', 'ios', NULL;"))

    def test_a_file_that_wants_more(self):
        for sql in ("COPY raw_events TO 'stolen.csv'", "CREATE OR REPLACE VIEW events AS SELECT * FROM read_csv('sql/x.csv')", "ATTACH 'other.duckdb'"):
            with self.subTest(sql):
                self.assertIn("mustn't open other files", self.says(events=sql))
        self.assertFalse((ROOT / "stolen.csv").exists())


class PictureTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("sql")

    def test_it_follows_the_files(self):
        got = visits.picture()
        self.assertEqual((got["visits"], got["funnel"], got["error"]), (None, None, None))
        self.assertEqual([p["player"] for p in got["evening"]], [1004, 1019, 1033, 1046, 1052])
        count = lambda: {p: len(v) for p, v in visits.picture()["visits"].items()}
        right = {1004: 2, 1019: 1, 1033: 2, 1046: 1, 1052: 1}
        save(events=ONCE, funnel=None)
        self.assertEqual(count(), {**right, 1019: 0, 1046: 0})                 # the players of version 5.0 aren't there yet
        save(events=PLAYER, funnel=None)
        self.assertEqual(count(), right)
        self.assertEqual(len(visits.picture()["evening"][1]["steps"]) > 3, True)
        save(numbered=swap(NUMBERED, ("> INTERVAL", ">= INTERVAL")))
        self.assertEqual(count(), {**right, 1019: 2})
        save(numbered=NUMBERED.replace("PARTITION BY player_id ", ""))
        self.assertEqual(count(), {**right, 1004: 1, 1033: 1})
        save(events=PLAYER)
        self.assertEqual([r[-1] for r in visits.picture()["funnel"]], [577, 0])
        save()
        self.assertEqual(visits.picture()["funnel"], [["4.9", 2169, 738, 660, 608, 577], ["5.0", 1520, 519, 474, 331, 310]])

    def test_errors_in_plain_words(self):
        for files, file, part in (({"events": swap(RIGHT, ("AS event_id,", "AS event_id"))}, EVENTS, "comma"),
                                  ({"numbered": swap(NUMBERED, ("INTERVAL '30 minutes'", "30"))}, VISITS, "`INTERVAL '30 minutes'`"),
                                  ({"funnel": swap(STEPS, ("(WHERE opened)", "WHERE opened"))}, FUNNEL, "bracket"),
                                  ({"events": swap(RIGHT, ("CAST(event ->> 'at' AS TIMESTAMP)", "CAST(event ->> 'name' AS TIMESTAMP)"))}, EVENTS, "app_open")):
            with self.subTest(part):
                save(**files)
                self.assertEqual(visits.picture()["error"]["file"], file)
                self.assertIn(part, visits.picture()["error"]["text"])
        (ROOT / EVENTS).write_bytes(b"\xff\xfe\x00")
        self.assertIn("UTF-8", visits.picture()["error"]["text"])
        # The first two files are fine, so their picture stays
        save(funnel="SELEC 1")
        got = visits.picture()
        self.assertEqual((len(got["visits"]), got["funnel"], got["error"]["file"]), (5, None, FUNNEL))

    def test_the_page_can_ask(self):
        s = game.load()
        with mock.patch.object(game, "load", return_value=s), mock.patch.object(game, "_require_open"):
            status, got = request("GET", "/api/missions/4.F/visits")
            self.assertEqual((status, len(got["evening"]), got["funnel"]), (200, 5, None))
            self.assertEqual(request("GET", "/api/missions/4.4/visits")[0], 400)
            status, film = request("GET", "/api/missions/4.F/watch/2")
            self.assertEqual(status, 200, film)
        self.assertNotEqual(request("GET", "/api/missions/4.F/visits")[0], 200)       # not before the player gets there


class ErrorsTest(unittest.TestCase):
    """The mistakes that this guide invites, in the player's own files. The "Error?" window explains them, too."""

    def why(self, sql: str) -> str:
        with sandbox(lambda con: app_taps.fill(con, players=1, lanes=False)) as con:
            con.execute(RIGHT)
            with self.assertRaises(duckdb.Error) as said:
                con.execute(sql)
                con.execute("SELECT * FROM " + re.search(r"VIEW (\w+)", sql)[1]).fetchall()      # some errors only come when somebody asks the view
            why = explain(sql, said.exception, tables_of(con))
        self.assertIsNotNone(why, said.exception)
        return f"{why['what']} {why['fix']}"

    def test_the_arrows(self):
        for old, new, part in (("event ->> 'event_id'", "event ->> event_id", "single quotes"),
                               ("event ->> 'name'", "event ->> \"name\"", "single quotes"),
                               ("event -> 'app' ->> 'version'", "event - >> 'app' ->> 'version'", "->>"),
                               ("AS event_id,", "AS event_id", "comma")):
            with self.subTest(new):
                self.assertIn(part, self.why(swap(FIRST, (old, new))))

    def test_the_dots_of_the_guide(self):
        """The player runs the file before they have filled its two places."""
        self.assertIn("The `…` is still in your query", self.why(the("CREATE OR REPLACE VIEW numbered_events")))

    def test_the_windows(self):
        for old, new, part in (("lag(happened_at) OVER (PARTITION BY player_id ORDER BY happened_at)", "lag(happened_at)", "OVER"),
                               ("lag(happened_at) OVER (PARTITION BY player_id ORDER BY happened_at)", "lag(happened_at) OVER (ORDER BY happened_at PARTITION BY player_id)", "PARTITION BY"),
                               ("INTERVAL '30 minutes'", "INTERVAL 30", "unit"),
                               ("ELSE 0 END", "ELSE 0", "END"),
                               ("FROM marked", "FROM mark", "marked"),
                               ("FROM events\n)", "FROM events\n", "This bracket is open")):
            with self.subTest(new):
                self.assertIn(part, self.why(swap(NUMBERED, (old, new))))


if __name__ == "__main__":
    unittest.main()
