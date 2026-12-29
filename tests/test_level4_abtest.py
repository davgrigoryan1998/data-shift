"""Task 4.A: an A/B test that has lost its losers. The files are put together from the guide, so a guide that doesn't work fails here."""
import contextlib
import io
import random
import re
import unittest
from math import sqrt
from unittest import mock

import duckdb

from tests import helpers
from tests.test_level4_events import swap
from tests.test_server import request
from datashift import experiment, game, pasted, watchsql
from datashift.checks import level4_experiment as check
from datashift.content import MISSIONS
from datashift.experiment import GROUPS, RESULTS, RIGHT
from datashift.paths import ROOT
from datashift.reports import sandbox
from datashift.sqlerrors import explain, tables_of
from datashift.tools import page_test as data

TASK = MISSIONS["4.A"]
GUIDE = TASK["body"]
SQL = [code.strip() for code in re.findall(r"^```sql\n(.*?)^```", GUIDE, re.S | re.M)]
FILMS = [code.strip() for code in re.findall(r"^```sql watch\n(.*?)^```", GUIDE, re.S | re.M)]
[OPEN_SCRIPT] = re.findall(r"^```python\n(.*?)^```", GUIDE, re.S | re.M)
SCRIPT = check.SCRIPT


def the(start: str) -> str:
    """The query of the guide with these words at its start."""
    found = [s for s in SQL if s.startswith(start)]
    if len(found) != 1:
        raise AssertionError(f"The guide has {len(found)} queries that start with: {start}")
    return found[0]


def step(n: int) -> str:
    return re.search(rf"^## Step {n}\..*?(?=^## Step |\Z)", GUIDE, re.S | re.M)[0]


# What the player writes
OPEN_GROUPS, OPEN_RESULTS = the("CREATE OR REPLACE VIEW test_groups"), the("CREATE OR REPLACE VIEW results")
HALVES = swap(OPEN_GROUPS, ("GROUP BY …", "GROUP BY player_id"), ("HAVING …", "HAVING count(DISTINCT variant) = 1"))
BACK = swap(OPEN_RESULTS, ("WHEN …", "WHEN count(v.day) > 0"), ("… JOIN", "LEFT JOIN"), ("BETWEEN …", "BETWEEN g.started_on + 1 AND g.started_on + 7"))
SECOND = 'compare("Without old phones", [row for row in rows if row[1] != "Android (old)"])\n'
SHUFFLE = swap(OPEN_SCRIPT, ("shuffle(…)", "shuffle(everybody)"), ("everybody[…]", "everybody[len(a):]")) + SECOND


def save(groups: str | None = HALVES, results: str | None = BACK, script: str | None = SHUFFLE) -> None:
    for path, text in ((GROUPS, groups), (RESULTS, results), (SCRIPT, script)):
        (ROOT / path).parent.mkdir(exist_ok=True)
        if text is None:
            (ROOT / path).unlink(missing_ok=True)
        else:
            (ROOT / path).write_text(text, encoding="utf-8")


class GuideTest(unittest.TestCase):
    """Everything in the order of the guide, and every number that it promises."""

    @classmethod
    def setUpClass(cls):
        helpers.fresh_root("sql", "data", "pipelines")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            data.main()
        cls.printed = out.getvalue()

    def table(self, con, sql: str) -> list[tuple]:
        """The result has to stand in the guide, row by row."""
        rows = con.execute(sql).fetchall()
        for row in rows:
            self.assertRegex(GUIDE, r"│ +" + r" +│ +".join(re.escape(str(v)) for v in row) + r" +│")
        return rows

    def test_the_whole_guide(self):
        self.assertIn(self.printed.strip(), GUIDE)
        story = str(TASK["story"])
        with duckdb.connect(str(ROOT / data.FILE)) as con:
            go = lambda sql: con.execute(sql).fetchall()
            first = [(v, n, float(p)) for v, n, p in go(the("FROM first_report"))]
            self.assertEqual(first, [("A", 4683, 43.1), ("B", 3868, 47.5)])
            for words in ("43.1%", "47.5%", "4,683", "3,868"):
                self.assertIn(words, story)
            self.assertIn("+4.4 points", str(TASK["debrief"]))

            # Step 2: count, and find out who's missing
            self.assertEqual(self.table(con, the("WITH n AS")), [(4683, 3868, 8.8)])
            seen = {s: (a, b) for s, a, b in go("SELECT p.system, count(*) FILTER (WHERE variant = 'A'), count(*) FILTER (WHERE variant = 'B') FROM seen AS s JOIN players AS p ON p.player_id = s.player_id GROUP BY p.system")}
            self.assertEqual(seen.pop(data.OLD), (915, 76))
            self.assertIn("915 players and 76", step(2))
            self.assertTrue(all(experiment.surprise(a, b) < 1 for a, b in seen.values()), seen)
            self.assertIn(f"I'll just throw {4683 - 3868} random players out", TASK["questions"][0]["q"])

            # Step 3 and 4
            self.assertEqual(len(self.table(con, the("SELECT * FROM assigned"))), 6)
            go(HALVES)
            self.assertEqual(go(the("SELECT variant, count(*) AS players\nFROM test_groups")), [("A", 4580), ("B", 4632)])
            self.assertIn("4,580 and 4,632. That's a surprise of 0.5", step(3))
            self.assertEqual(round(experiment.surprise(4580, 4632), 1), 0.5)
            go(BACK)
            self.assertEqual(self.table(con, the("SELECT variant, count(*) AS players,")), [("A", 4580, 41.8), ("B", 4632, 39.1)])
            systems = {(s, v): p for s, v, p in go("SELECT system, variant, round(100 * avg(came_back), 1) FROM results GROUP BY ALL")}
            self.assertEqual([systems[k] for k in (("iPhone", "A"), ("iPhone", "B"))], [46.2, 48.4])
            self.assertEqual(round(systems["Computer", "A"] - systems["Computer", "B"], 1), 2.5)
            self.assertIn("On computers, B was 2.5 points behind", TASK["questions"][1]["explain"])

            # "If both numbers are around 60, …", "If it's 100, …"
            early = swap(BACK, ("AND v.day BETWEEN g.started_on + 1 AND g.started_on + 7", "")).replace("VIEW results", "VIEW early")
            go(early)
            for (percent,) in go("SELECT 100 * avg(came_back) FROM early GROUP BY variant"):
                self.assertNotEqual(round(percent), 40, "the hint about a wrong number has to show another number")

        # Step 5: the script, with the data of the guide
        run = check.python_task.run_python
        save()
        got = run(SCRIPT, cwd=ROOT, seconds=60)
        self.assertEqual(got.code, 0, got)
        lines = re.findall(r"^(.+): ([+-][\d.]+) points for B\. By chance: (\d+) of 1,000$", got.out, re.M)
        self.assertEqual([(name, points) for name, points, _ in lines], [("Everybody", "-2.7"), ("Without old phones", "+0.8")])
        self.assertLess(int(lines[0][2]), 25)
        self.assertTrue(400 < int(lines[1][2]) < 600, lines)

    def test_what_the_guide_says_about_chance(self):
        """Below 2 in 95 of 100 tests, above 3 in 3 of 1,000, and one look every day finds far more than 5%."""
        rnd = random.Random(1)
        coins = [abs(2 * rnd.binomialvariate(8000, 0.5) - 8000) / sqrt(8000) for _ in range(20000)]
        self.assertAlmostEqual(sum(c < 2 for c in coins) / 20000, 0.95, delta=0.01)
        self.assertAlmostEqual(sum(c > 3 for c in coins) / 20000, 0.003, delta=0.002)
        end = any_day = 0
        for _ in range(4000):
            total, seen = 0.0, []
            for day in range(1, 15):
                total += rnd.gauss(0, 1)
                seen.append(abs(total) / sqrt(day) > 1.96)
            end, any_day = end + seen[-1], any_day + any(seen)
        self.assertAlmostEqual(end / 4000, 0.05, delta=0.015)
        self.assertGreater(any_day, 3 * end)

    def test_the_queries_and_python_agree(self):
        """The check compares with Python. Here, other players go through the queries of the guide."""
        for players in (data.GAME, data.OTHER, {**data.OTHER, "seed": 77}):
            w = data.make(**players)
            for halves, back in ((HALVES, BACK), (RIGHT[GROUPS], RIGHT[RESULTS])):
                with sandbox(lambda con: data.fill(con, **players)) as con:
                    self.assertEqual(experiment.groups_wrong(experiment.groups(con, halves), w), "")
                    self.assertEqual(experiment.results_wrong(experiment.results(con, back), w), "")

    def test_the_tool_says_what_to_do_when_the_file_is_open(self):
        with mock.patch("pathlib.Path.replace", side_effect=PermissionError), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(data.main(), 1)
        self.assertIn(".quit", out.getvalue())
        self.assertEqual(list((ROOT / "data").glob("*.part")), [])

    def test_the_films(self):
        films = [watchsql.watch(code, "abtest") for code in FILMS]
        self.assertTrue(all(f.get("note") for f in films), films)
        self.assertNotIn("only shows what comes out", str(films))
        ends = [sorted(r["c"] for r in f["steps"][-1]["view"]["rows"]) for f in films]
        self.assertEqual(ends, [[["1", "A"], ["2", "B"], ["4", "A"], ["5", "B"], ["6", "B"]],
                                [["1", "A", "1"], ["2", "B", "0"], ["4", "A", "0"], ["5", "B", "0"], ["6", "B", "2"]]])


class Checked:
    def setUp(self):
        helpers.fresh_root("sql", "data", "pipelines")
        (ROOT / data.FILE).write_bytes(b"the check never opens this file")

    def says(self, **files) -> str:
        save(**files)
        rep = check.experiment_check(None)
        self.assertNotEqual(rep.passed, bool(helpers.failed(rep)))
        return " / ".join(" ".join([i["label"] + ":", i["detail"], *((i.get("why") or {}).get(k) or "" for k in ("what", "fix"))]).strip() for i in rep.items if not i["ok"])


class CheckTest(Checked, unittest.TestCase):
    def test_the_right_files(self):
        self.assertEqual(self.says(), "")
        # Other ways to write the same
        self.assertEqual(self.says(
            groups="CREATE VIEW test_groups AS SELECT player_id, any_value(variant) AS variant, min(opened_at)::DATE AS started_on FROM assigned GROUP BY ALL HAVING min(variant) = max(variant)",
            results="CREATE VIEW results AS SELECT g.player_id, g.variant, p.system, EXISTS (SELECT 1 FROM visits v WHERE v.player_id = g.player_id AND v.day > g.started_on AND v.day <= g.started_on + 7)::INT AS came_back FROM test_groups g JOIN players p USING (player_id)",
            script=swap(SHUFFLE, ("random.shuffle(everybody)", "everybody = random.sample(everybody, len(everybody))"))), "")

    def test_nothing_is_there(self):
        (ROOT / data.FILE).unlink()
        said = [i["detail"] for i in check.experiment_check(None).items]
        self.assertEqual(len(said), 4)
        self.assertIn("python -m datashift.tools.page_test", said[0])
        for path, words in zip((GROUPS, RESULTS), said[1:]):
            self.assertRegex(step(int(re.search(r"like in step (\d)", words)[1])), rf"[Cc]reate `{re.escape(path)}`")

    def test_the_groups(self):
        for old, new, part in (
                ("GROUP BY player_id", "GROUP BY player_id, opened_at", "Everybody needs exactly one row"),
                ("HAVING count(DISTINCT variant) = 1", "", "got A **and** B"),
                ("count(DISTINCT variant) = 1", "count(DISTINCT variant) = 2", "the other way round"),
                ("count(DISTINCT variant) = 1", "count(variant) = 1", "`count(DISTINCT variant)` counts"),
                ("count(DISTINCT variant) = 1", "count(DISTINCT variant) = 3", "has no rows"),
                ("min(opened_at)", "max(opened_at)", "`min(opened_at)`"),
                ("min(variant)", "'A'", "your view says A"),
                ("VIEW test_groups", "VIEW groups", "no view `test_groups`")):
            with self.subTest(new):
                self.assertIn(part, self.says(groups=swap(HALVES, (old, new)), script=None))
        seen = swap(HALVES, ("min(opened_at)", "min(seen_at)"), ("FROM assigned", "FROM seen"))
        self.assertIn("not from `seen`", self.says(groups=seen, script=None))
        fits = swap(HALVES, ("FROM assigned", "FROM assigned WHERE opened_at < '2026-11-16' AND player_id < 14400"))
        self.assertNotEqual(self.says(groups=fits, script=None), "")

    def test_the_results(self):
        days = "v.day BETWEEN g.started_on + 1 AND g.started_on + 7"
        for old, new, part in (("LEFT JOIN", "JOIN", "`LEFT JOIN`"),
                               ("AND v.day", "WHERE v.day", "`LEFT JOIN`"),
                               ("GROUP BY g.player_id,", "GROUP BY v.day, g.player_id,", "more than once"),
                               ("g.started_on + 1 AND", "g.started_on AND", "only there on the first day"),
                               (days, "v.day <= g.started_on + 7 AND v.day <> g.started_on", "**before** the test"),
                               (days, "v.day > g.started_on", "after more than seven days"),
                               ("g.started_on + 7", "g.started_on + 6", "7 days after the first one"),
                               ("g.started_on + 1 AND", "g.started_on + 2 AND", "on the next day"),
                               ("THEN 1 ELSE 0", "THEN 1", "is empty"),
                               ("CASE WHEN count(v.day) > 0 THEN 1 ELSE 0 END", "count(v.day)", "should be 1 or 0"),
                               ("count(v.day) > 0", "count(*) > 0", "your view says")):
            with self.subTest(new):
                self.assertIn(part.lower(), self.says(results=swap(BACK, (old, new)), script=None).lower())

    def test_a_mistake_in_the_first_file_comes_up_only_once(self):
        said = self.says(groups=swap(HALVES, ("HAVING count(DISTINCT variant) = 1", "")))
        self.assertNotIn("who came back", said)
        self.assertNotIn("script", said)


class ScriptTest(Checked, unittest.TestCase):
    def test_the_script(self):
        for text, part in ((swap(SHUFFLE, ("random.shuffle(everybody)", "pass")), "inside the loop"),
                           (swap(SHUFFLE, ("everybody[:len(a)], everybody[len(a):]", "a, b")), "from `everybody`"),
                           (swap(SHUFFLE, ("abs(difference(new_a, new_b))", "difference(new_a, new_b)"), ("abs(difference(a, b))", "difference(a, b)")), "`abs(…)`"),
                           (swap(SHUFFLE, (SECOND, "")), "The game found 1."),
                           (swap(SHUFFLE, (SECOND, 'compare("Without old phones", rows)\n')), "leave out `Android (old)`"),
                           (swap(SHUFFLE, ("{by_chance(a, b)} of 1,000", "{by_chance(a, b)}")), "The game found none."),
                           (OPEN_SCRIPT, "…"),
                           (swap(SHUFFLE, ("random.shuffle(everybody)", "everybody = random.shuffle(everybody)")), "shuffle")):
            with self.subTest(part):
                self.assertIn(part, self.says(script=text))
        self.assertIn(SCRIPT, self.says(script=None))


class PictureTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("sql")

    def test_it_follows_the_files(self):
        save(None, None, None)
        got = experiment.picture()
        self.assertEqual((got["groups"], got["back"], got["error"], got["wrong"]), (None, None, None, ""))
        self.assertEqual([sum(got["seen"][v].values()) for v in "AB"], [4683, 3868])
        self.assertEqual({v: float(p) for v, p in got["first"].items()}, {"A": 43.1, "B": 47.5})
        save(results=None)
        got = experiment.picture()
        self.assertEqual([sum(got["groups"][v].values()) for v in "AB"], [4580, 4632])
        self.assertIsNone(got["back"])
        save()
        got = experiment.picture()
        self.assertEqual([round(100 * sum(got["back"][v].values()) / sum(got["groups"][v].values()), 1) for v in "AB"], [41.8, 39.1])
        self.assertEqual(got["wrong"], "")

    def test_mistakes(self):
        save(groups=OPEN_GROUPS)
        self.assertEqual(experiment.picture()["error"]["file"], GROUPS)
        save(results=OPEN_RESULTS)
        got = experiment.picture()
        self.assertEqual(got["error"]["file"], RESULTS)
        self.assertIsNotNone(got["groups"])
        save(results=swap(BACK, ("LEFT JOIN", "JOIN")))
        self.assertIn("players are missing", experiment.picture()["wrong"])
        save(groups=swap(HALVES, ("HAVING count(DISTINCT variant) = 1", "")))
        got = experiment.picture()
        self.assertIn("got A and B", got["wrong"])
        self.assertIsNone(got["back"])

    def test_the_page_can_ask(self):
        self.assertEqual(re.findall(r"^```abtest\n(\w+)\n```", GUIDE, re.M), ["balance", "shuffle", "peek"])
        s = game.load()
        with mock.patch.object(game, "load", return_value=s), mock.patch.object(game, "_require_open"):
            status, got = request("GET", "/api/missions/4.A/experiment")
            self.assertEqual((status, got["systems"], got["old"]), (200, list(data.SHARES), data.OLD))
            self.assertEqual(request("GET", "/api/missions/4.R/experiment")[0], 400)
            self.assertEqual(request("GET", "/api/missions/4.A/watch/1")[0], 200)
        self.assertNotEqual(request("GET", "/api/missions/4.A/experiment")[0], 200)       # not before the player gets there


class ErrorsTest(unittest.TestCase):
    """The mistakes that this guide invites, in the player's own files. The "Error?" window explains them, too."""

    MISTAKES = (
        (OPEN_GROUPS, "`…`"), (OPEN_RESULTS, "`…`"),
        (swap(HALVES, ("HAVING", "WHERE")), "WHERE"),
        (swap(HALVES, ("GROUP BY player_id\n", "")), "GROUP BY"),
        (swap(HALVES, ("min(variant) AS variant", "variant")), "variant"),
        (swap(BACK, ("GROUP BY g.player_id, g.variant, p.system", "GROUP BY g.player_id, g.variant")), "system"),
        (swap(BACK, ("THEN 1 ELSE 0 END", "THEN 1 ELSE 0")), "END"),
        (swap(BACK, ("SELECT g.player_id", "SELECT player_id")), "player_id"),
    )

    def error(self, sql: str):
        with sandbox(data.fill) as con:
            con.execute(RIGHT[GROUPS])
            with self.assertRaises(duckdb.Error, msg=sql) as said:
                con.execute(sql)
            return said.exception, tables_of(con)()

    def test_the_mistakes(self):
        for sql, part in self.MISTAKES:
            with self.subTest(part):
                error, tables = self.error(sql)
                why = explain(sql, error, lambda: tables)
                self.assertIsNotNone(why, error)
                self.assertIn(part, f"{why['what']} {why['fix']}")

    def test_the_error_window(self):
        helpers.fresh_root("sql")
        for sql, part in self.MISTAKES:
            with self.subTest(part):
                path = GROUPS if "VIEW test_groups" in sql else RESULTS
                save(None, None, None)
                (ROOT / path).write_text(sql, encoding="utf-8")
                got = pasted.read(f"D .read {path}\n{self.error(sql)[0]}")
                self.assertTrue(got["why"] or got["needs"] == "query", got)


if __name__ == "__main__":
    unittest.main()
