"""The short way: a player who knows a topic is done after one small problem, and nobody gets through without knowing it."""
import datetime as dt
import json
import re
import unittest
from unittest import mock

from tests import helpers
from tests.test_server import HOST, request
from datashift import game, jobs, plan, shortcut
from datashift.checks import livecode
from datashift.checks.base import Report
from datashift.checks.level1 import BETS_BY_STATUS_REF
from datashift.content import LEVELS, MISSIONS, NPCS, interview
from datashift.content.shortcuts import PLAYLINE, SHORTCUTS
from datashift.content.times import MINUTES
from datashift.game import GameError

BEFORE = {"1.P1": ["0.1", "0.2", "1.1", "1.2"]}
BEFORE["1.P2"] = BEFORE["1.P1"] + ["1.P1"]
BEFORE["1.P3"] = BEFORE["1.P2"] + ["1.P2"]
BEFORE["1.S1"] = BEFORE["1.P3"] + ["1.P3", "1.3", "1.4", "1.5"]
BEFORE["1.S2"] = BEFORE["1.S1"] + ["1.S1"]
BEFORE["1.S3"] = BEFORE["1.S2"] + ["1.S2"]

# What people really write. Each one comes with the situations that it gets wrong: "data" is the example, or the data that they see.
MISTAKES = {
    "1.P1": [
        # stake is still a text
        ("def message(player, stake, odds, status):\n    money = stake * odds if status == 'won' else 0\n    return f'{player} gets {money:.2f} euros'", ["data"]),
        # one decimal
        ("def message(player, stake, odds, status):\n    return f'{player} gets {float(stake) * odds} euros'", ["data"]),
        # nobody thought of the cancelled bet
        ("def message(player, stake, odds, status):\n    money = float(stake) * odds if status == 'won' else 0\n    return f'{player} gets {money:.2f} euros'", ["A cancelled bet"]),
        # and here, a lost bet gives the stake back
        ("def message(player, stake, odds, status):\n    money = float(stake) * odds if status == 'won' else float(stake)\n    return f'{player} gets {money:.2f} euros'",
         ["A lost bet", "A bet that's still open"]),
        # every status by its name, and one is missing
        ("def message(player, stake, odds, status):\n    if status == 'won':\n        money = float(stake) * odds\n    elif status == 'cancelled':\n        money = float(stake)\n"
         "    elif status == 'lost':\n        money = 0\n    return f'{player} gets {money:.2f} euros'", ["A bet that's still open"]),
        # print instead of return
        ("def message(player, stake, odds, status):\n    print(f'{player} gets 30.00 euros')", ["data"]),
    ],
    "1.P2": [
        ("def stakes(bets):\n    return {b['player']: b['stake'] for b in bets}", ["data"]),
        ("def stakes(bets):\n    t = {}\n    for b in bets:\n        t.setdefault(b['player'], 0)\n        if b['status'] != 'cancelled':\n            t[b['player']] += b['stake']\n    return t",
         ["A player who only has a cancelled bet"]),
        ("def stakes(bets):\n    t = {bets[0]['player']: 0}\n    for b in bets:\n        if b['status'] != 'cancelled':\n            t[b['player']] = t.get(b['player'], 0) + b['stake']\n"
         "    return {k: v for k, v in t.items() if v}", ["A day without any bets"]),
    ],
    "1.P3": [
        ("def make_players(start, n, country):\n    return [(i, f'player{i}', country) for i in range(start, n)]", ["data"]),
        ("def make_players(start, n, country):\n    return [(start + i, f'player{start + i}', country) for i in range(1, n)]", ["data"]),
        ("def make_players(start, n, country):\n    out = [(start, f'player{start}', country)]\n    for i in range(start + 1, start + n):\n        out.append((i, f'player{i}', country))\n    return out",
         ["No players at all"]),
        ("def make_players(start, n, country):\n    out = []\n    for i in range(start, start + max(n, 2) if n else start):\n        out.append((i, f'player{i}', country))\n    return out", ["Only one player"]),
    ],
    "1.S1": [
        ("SELECT bet_id, player_id, stake FROM bets WHERE status = 'open' AND stake >= 20 ORDER BY stake DESC LIMIT 3", ["data"]),
        ("SELECT bet_id, player_id, stake FROM bets WHERE settled_at = NULL AND stake >= 20 ORDER BY stake DESC LIMIT 3", ["data"]),
        ("SELECT bet_id, player_id, stake FROM bets WHERE settled_at IS NULL AND stake >= 20 LIMIT 3", ["data"]),
        ("SELECT bet_id, player_id, stake FROM bets WHERE settled_at IS NULL AND stake >= 20", ["data"]),
        ("SELECT bet_id, player_id, stake FROM bets WHERE settled_at IS NULL AND stake > 20 ORDER BY stake DESC LIMIT 3", ["Only two waiting bets, and one of them is exactly 20"]),
        ("SELECT bet_id, player_id, stake FROM bets WHERE settled_at IS NULL ORDER BY stake DESC LIMIT 3", ["Only two waiting bets, and one of them is exactly 20"]),
    ],
    "1.S2": [
        ("SELECT player_id, count(*) AS bets, round(avg(stake), 2) AS avg_stake FROM bets GROUP BY 1 HAVING count(*) >= 3", ["data"]),
        ("SELECT player_id, count(*) AS bets, round(avg(stake), 2) AS avg_stake FROM bets WHERE status IN ('won', 'lost') GROUP BY 1", ["data"]),
        ("SELECT player_id, count(*) AS bets, round(avg(stake), 2) AS avg_stake FROM bets WHERE status IN ('won', 'lost') GROUP BY 1 HAVING count(*) > 3",
         ["A player with exactly three of these bets"]),
        ("SELECT player_id, count(*) AS bets, round(avg(stake), 2) AS avg_stake FROM bets WHERE status NOT IN ('open') AND bet_id <> 107 GROUP BY 1 HAVING count(*) >= 3",
         ["Two of these bets, and a cancelled one"]),
    ],
    "1.S3": [
        ("SELECT p.player_id, p.username, count(*) AS deposits, sum(t.amount) AS total_deposited FROM players p JOIN transactions t USING (player_id) GROUP BY 1, 2", ["data"]),
        ("SELECT p.player_id, p.username, count(*) AS deposits, sum(t.amount) AS total_deposited FROM players p JOIN transactions t USING (player_id) WHERE t.type = 'deposit' GROUP BY 1, 2",
         ["A player who has never paid in", "A player who only got a bonus"]),
        ("SELECT p.player_id, p.username, count(*) AS deposits, coalesce(sum(t.amount), 0) AS total_deposited FROM players p LEFT JOIN transactions t ON t.player_id = p.player_id AND t.type = 'deposit' GROUP BY 1, 2",
         ["A player who has never paid in", "A player who only got a bonus"]),
        ("SELECT p.player_id, p.username, count(t.amount) AS deposits, sum(t.amount) AS total_deposited FROM players p LEFT JOIN transactions t ON t.player_id = p.player_id AND t.type = 'deposit' GROUP BY 1, 2",
         ["A player who has never paid in", "A player who only got a bonus"]),
        ("SELECT p.player_id, p.username, count(t.amount) AS deposits, coalesce(sum(t.amount), 0) AS total_deposited FROM players p LEFT JOIN transactions t USING (player_id) WHERE t.type = 'deposit' OR t.type IS NULL GROUP BY 1, 2",
         ["A player who only got a bonus"]),
    ],
}


def titles(mid: str) -> dict[int, str]:
    return {int(n): t for n, t in re.findall(r"^## Step (\d+)\. (.+)$", MISSIONS[mid]["body"], re.M)}


class ContentTest(unittest.TestCase):
    def test_every_part_is_there(self):
        for mid, p in SHORTCUTS.items():
            steps = titles(mid)
            self.assertIn(p["npc"], NPCS, mid)
            self.assertLessEqual(p["minutes"] * 5, MINUTES[mid], mid)       # otherwise it isn't a short way
            self.assertTrue(p["asks"] and p["keep"] and p["thanks"] and p["covers"], mid)
            for x in p["asks"] + p["keep"]:
                self.assertIn(x["step"], steps, mid)
            self.assertEqual(len({a["when"] for a in p["asks"]}), len(p["asks"]), mid)      # submit() finds a situation by its name
            if p["kind"] == "sql":
                self.assertIn(p["look"], PLAYLINE["tables"])
                self.assertIn(p["key"], p["columns"])

    def test_these_are_the_tasks_that_start_from_zero(self):
        """Every task that teaches Python or SQL from zero has one, and a task that builds something for later never does."""
        teaches = [m["id"] for m in LEVELS[1]["missions"] if re.fullmatch(r"1\.[PS]\d", m["id"])]
        self.assertEqual(list(SHORTCUTS), teaches)
        for mid in SHORTCUTS:
            for lvl in LEVELS:
                for m in lvl["missions"]:
                    if m["id"] in SHORTCUTS:
                        continue
                    for file in re.findall(r"`((?:practice|sql)/[^`]+)`", str(m.get("body", "")) + str(m.get("phases", ""))):
                        if file_of(mid) in file:
                            self.assertEqual((m["id"], mid), ("1.G", "1.S2"), file)     # and that one is in `keep`
        self.assertIn("sql/1.S2_bets_by_status.sql", SHORTCUTS["1.S2"]["keep"][0]["text"])

    def test_the_file_for_the_git_task_has_the_right_query(self):
        sql = re.search(r"```sql\n(.*?)```", SHORTCUTS["1.S2"]["keep"][0]["text"], re.S).group(1)
        with livecode.database("playline") as con:
            self.assertEqual(livecode.query(con, sql), livecode.query(con, BETS_BY_STATUS_REF))

    def test_the_tables_are_small_copies_of_the_real_ones(self):
        """The same names and columns as in the guides of Level 1, so nobody learns a table that doesn't exist."""
        guide = MISSIONS["1.3"]["body"] + MISSIONS["1.5"]["body"]
        for table, columns in PLAYLINE["tables"].items():
            real = re.search(rf"CREATE TABLE {table} \((.*?)\n\);", guide, re.S).group(1)
            for column in columns:
                self.assertRegex(real, rf"(?m)^    {column.split()[0]} ", table)

    def test_they_stay_out_of_the_interview_practice(self):
        self.assertFalse(set(livecode.PROBLEM) - set(interview.PROBLEM) - {f"show-{mid}" for mid in SHORTCUTS})
        self.assertFalse([pid for pid in interview.PROBLEM if pid.startswith("show-")])
        self.assertNotIn("playline", {c["id"] for c in interview.COMPANIES})


def file_of(mid: str) -> str:
    """How the file of a task starts, or its whole name."""
    return {"1.P1": "bet.py", "1.P2": "bets.py", "1.P3": "players.py"}.get(mid, mid + "_")


class AnswersTest(unittest.TestCase):
    def test_the_solutions_pass(self):
        for mid, p in SHORTCUTS.items():
            rep = livecode.grade(f"show-{mid}", p["solution"])
            self.assertTrue(rep.passed, (mid, rep.items))
            self.assertEqual(len(rep.items), 2 + len(p["asks"]), mid)

    def test_other_good_answers_pass(self):
        for mid, code in {
            "1.P1": "def message(player, stake, odds, status):\n    pays = {'won': odds, 'cancelled': 1}\n    return '%s gets %.2f euros' % (player, float(stake) * pays.get(status, 0))",
            "1.P2": "from collections import defaultdict\ndef stakes(bets):\n    t = defaultdict(float)\n    for b in bets:\n        if b['status'] == 'cancelled':\n            continue\n        t[b['player']] += b['stake']\n    return t",
            "1.P3": "def make_players(start, n, country):\n    return [[start + i, 'player' + str(start + i), country] for i in range(n)]",
            "1.S1": "select bet_id, player_id, stake from (select *, row_number() over (order by stake desc) as n from bets where settled_at is null and stake >= 20) x where n <= 3;",
            "1.S2": "with x as (select player_id, count(*) as bets, avg(stake) as avg_stake from bets where status = 'won' or status = 'lost' group by player_id) select * from x where bets > 2",
            "1.S3": "select p.player_id, username, count(amount) filter (where type = 'deposit') as deposits, coalesce(sum(amount) filter (where type = 'deposit'), 0) as total_deposited from players p left join transactions t on t.player_id = p.player_id group by 1, 2",
        }.items():
            rep = livecode.grade(f"show-{mid}", code)
            self.assertTrue(rep.passed, (mid, rep.items))

    def test_nobody_gets_through_with_a_typical_mistake(self):
        caught = set()
        for mid, mistakes in MISTAKES.items():
            for code, wrong in mistakes:
                rep = livecode.grade(f"show-{mid}", code)
                found = ["data" if x["label"].startswith(("The example", "The result")) else x["label"] for x in rep.items if not x["ok"]]
                self.assertEqual(found, wrong, (mid, code, rep.items))
                caught |= {(mid, w) for w in found}
                for x in rep.items:
                    self.assertNotRegex(x["detail"], r"asked|told you", mid)        # nobody was there to ask
                for a in SHORTCUTS[mid]["asks"]:
                    if a["when"] in found:      # what's different, then why
                        self.assertRegex(next(x["detail"] for x in rep.items if x["label"] == a["when"]), r"[.?!] " + re.escape(a["miss"]) + "$")
        self.assertEqual(caught - {(mid, "data") for mid in SHORTCUTS}, {(mid, a["when"]) for mid, p in SHORTCUTS.items() for a in p["asks"]})   # every situation is there for a reason
        self.assertEqual({mid for mid, w in caught if w == "data"}, set(SHORTCUTS))


class ShortCase(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root()

    def at(self, mid: str, **more) -> None:
        s = game.load()
        s["completed"] = {x: {"stars": 3, "at": "2026-12-01T10:00:00"} for x in BEFORE[mid]}
        game.save({**s, **more})

    def task(self, mid: str) -> dict:
        return next(m for lvl in game.payload()["levels"] for m in lvl["missions"] if m["id"] == mid)


class WayTest(ShortCase):
    def test_a_right_answer_finishes_the_task(self):
        for mid, p in SHORTCUTS.items():
            self.at(mid)
            before = game.load()
            out = shortcut.submit(mid, p["solution"])
            s, m = game.load(), MISSIONS[mid]
            self.assertTrue(out["report"]["passed"])
            self.assertTrue(s["completed"][mid]["shown"])
            self.assertEqual(s["completed"][mid]["stars"], 3)
            self.assertEqual(game.xp_total(s) - game.xp_total(before), m["xp"])
            self.assertEqual(s["coffee"] - before["coffee"], m["coffee"])
            r = out["reward"]
            self.assertEqual((r["shown"], r["xp"], r["debrief"]), (True, m["xp"], [{"npc": p["npc"], "text": p["thanks"]}]))
            after = next(x for lvl in LEVELS for x in lvl["missions"][:-1] if x["id"] == mid)
            nxt = LEVELS[1]["missions"][LEVELS[1]["missions"].index(after) + 1]
            self.assertTrue(game.mission_unlocked(s, nxt), nxt["id"])
            self.assertEqual(r["next"], nxt["id"])
            cards = {c["id"] for c in game.payload()["review"]["queue"]}
            self.assertTrue([c for c, x in game.CARDS.items() if x["mission"] == mid], mid)
            self.assertTrue(cards)

    def test_a_wrong_answer_names_the_steps_and_costs_nothing(self):
        self.at("1.S3")
        before = game.load()
        code = MISTAKES["1.S3"][1][0]
        out = shortcut.submit("1.S3", code)
        self.assertIsNone(out["reward"])
        self.assertFalse(out["report"]["passed"])
        self.assertEqual(out["steps"], [{"n": n, "title": titles("1.S3")[n]} for n in (4, 5)])
        s = game.load()
        self.assertEqual({k: v for k, v in s.items() if k != "short"}, {k: v for k, v in before.items() if k != "short"})
        self.assertEqual(self.task("1.S3")["short"]["steps"], out["steps"])
        self.assertEqual(self.task("1.S3")["short"]["tries"], 1)

        out = shortcut.submit("1.S3", MISTAKES["1.S3"][4][0])       # better, but not there yet: only the newest try counts
        self.assertEqual([x["n"] for x in out["steps"]], [5])
        self.assertEqual((self.task("1.S3")["short"]["tries"], len(self.task("1.S3")["short"]["steps"])), (2, 1))
        out = shortcut.submit("1.S3", "SELECT 1")
        self.assertEqual((out["steps"], self.task("1.S3")["short"]["steps"]), ([], []))
        shortcut.submit("1.S3", SHORTCUTS["1.S3"]["solution"])
        self.assertEqual(game.load()["short"], {})

    def test_it_is_only_open_when_the_task_is(self):
        self.at("1.P2")
        for mid, text in (("1.P1", "done already"), ("1.P3", "locked"), ("1.G", "no short way"), ("9.9", "No mission")):
            for call in (lambda: shortcut.page(mid), lambda: shortcut.run(mid, "x"), lambda: shortcut.submit(mid, "x")):
                with self.assertRaisesRegex(GameError, text):
                    call()
        self.assertEqual(shortcut.page("1.P2")["id"], "1.P2")
        with self.assertRaisesRegex(GameError, "too long"):
            shortcut.submit("1.P2", "#" * 30_000)

    def test_a_second_click_does_not_pay_twice(self):
        """The answer is checked while the game isn't locked. Meanwhile, the first click can have finished the task."""
        self.at("1.P1")
        real = livecode.grade

        def slow(pid, code):
            rep = real(pid, code)
            with mock.patch.object(livecode, "grade", real):
                shortcut.submit("1.P1", code)
            return rep

        with mock.patch.object(livecode, "grade", slow), self.assertRaisesRegex(GameError, "done already"):
            shortcut.submit("1.P1", SHORTCUTS["1.P1"]["solution"])
        self.assertEqual(game.load()["coffee"], game.START_COFFEE + MISSIONS["1.P1"]["coffee"])

    def test_the_page_says_nothing_about_the_answer(self):
        for mid, p in SHORTCUTS.items():
            self.at(mid)
            page = shortcut.page(mid)
            text = json.dumps(page, ensure_ascii=False)
            for secret in [p["solution"], *(a["when"] for a in p["asks"]), *(a["miss"] for a in p["asks"])]:
                self.assertNotIn(json.dumps(secret, ensure_ascii=False)[1:-1], text, mid)
            self.assertEqual((page["who"]["who"], page["who"]["person"]), (p["npc"], NPCS[p["npc"]]["name"]))
            if p["kind"] == "sql":
                self.assertEqual(page["sheet"]["tables"][0]["name"], p["look"])
                self.assertEqual(len(page["sheet"]["tables"]), 3)
        self.assertEqual([t["name"] for t in livecode.tables("playline")], list(PLAYLINE["tables"]))        # nobody mixed up the original

    def test_run_shows_the_result_and_no_verdict(self):
        self.at("1.S1")
        out = shortcut.run("1.S1", "SELECT count(*) AS n FROM bets")
        self.assertEqual((out["columns"], out["rows"]), (["n"], [["20"]]))
        self.assertEqual(game.load()["short"], {})


class AroundTest(ShortCase):
    """What the rest of the game makes of a task that nobody built."""

    def show(self, mid: str) -> None:
        self.at(mid)
        shortcut.submit(mid, SHORTCUTS[mid]["solution"])

    def test_the_task_page_knows_the_difference(self):
        self.show("1.P2")
        p1, p2, p3, git = (self.task(mid) for mid in ("1.P1", "1.P2", "1.P3", "1.G"))
        self.assertNotIn("short", p1)                     # the whole task was done
        self.assertNotIn("short", git)
        self.assertEqual((p2["short"]["shown"], p2["short"]["built"], p2["short"]["keep"]), (True, False, SHORTCUTS["1.P2"]["keep"]))
        self.assertEqual(p2["debrief"], [{"npc": "sam", "text": SHORTCUTS["1.P2"]["thanks"]}])
        self.assertEqual((p3["short"]["shown"], p3["short"]["minutes"]), (False, 5))
        self.assertNotIn("keep", p3["short"])

    def test_the_portfolio_only_shows_what_was_built(self):
        self.show("1.S3")
        title = "Reports in SQL"
        self.assertNotIn(title, game.write_portfolio()["text"])
        real = MISSIONS["1.S3"]["questions"]
        s = game.load()
        s["questions"]["1.S3"] = {"answered": {q["id"]: 0 for q in real}}
        game.save(s)
        good, bad = Report(), Report()
        good.check("It's right", True)
        bad.fail("It's wrong")
        with mock.patch.object(game, "_run_check", lambda *_: bad):
            game.verify("1.S3")
        self.assertNotIn(title, game.write_portfolio()["text"])
        coffee = game.load()["coffee"]
        with mock.patch.object(game, "_run_check", lambda *_: good):
            self.assertIsNone(game.verify("1.S3")["reward"])        # paid once already
        self.assertIn(title, game.write_portfolio()["text"])
        self.assertEqual(game.load()["coffee"], coffee)
        self.assertTrue(self.task("1.S3")["short"]["built"])

    def test_a_portfolio_needs_something_that_was_built(self):
        s = game.load()
        s["completed"] = {"1.S3": {"stars": 3, "at": "2026-12-01T10:00:00", "shown": True}}
        game.save(s)
        with self.assertRaises(GameError):
            game.write_portfolio()
        self.assertFalse(game.built(s, "1.S3"))
        self.assertFalse(game.built(s, "1.7"))

    def test_the_lines_for_a_cv_do_the_same(self):
        s = game.load()
        for mid in ("1.S3", "1.7", "1.8"):
            s["completed"][mid] = {"stars": 3, "at": "2026-12-01T10:00:00"}
        game.save(s)
        ad = "Data Engineer\n\nRequirements:\n- You write good SQL every day\n- You like to work in a team with other people and to talk about data\n" * 2
        aid = jobs.add(ad)["id"]
        full = jobs.view(aid)["cv"]
        s = game.load()
        s["completed"]["1.S3"]["shown"] = True
        game.save(s)
        self.assertEqual([x for x in full if x not in jobs.view(aid)["cv"]], [game.PORTFOLIO["1.S3"]["text"]])

    def test_five_minutes_do_not_make_anybody_fast(self):
        s = game.load()
        for mid in ("0.1", "0.2", "1.1", "1.2"):
            s["completed"][mid] = {"stars": 3, "at": "2026-12-01T10:00:00"}
            s["plan"]["tasks"][mid] = MINUTES[mid] * 60
        for mid in ("1.P1", "1.P2", "1.P3"):
            s["completed"][mid] = {"stars": 3, "at": "2026-12-02T10:00:00", "shown": True}
            s["plan"]["tasks"][mid] = MINUTES[mid] * 60 * 0.3
        self.assertEqual(plan.pace(s), 1.0)
        for mid in ("1.P1", "1.P2", "1.P3"):
            del s["completed"][mid]["shown"]
        self.assertLess(plan.pace(s), 0.8)

    def test_the_plan_offers_what_is_left(self):
        self.at("1.P1")
        p = plan.page(5)
        need = sum(MINUTES[mid] for mid in SHORTCUTS)
        self.assertEqual((p["short"]["tasks"], p["short"]["minutes"], p["short"]["minutes"] + p["short"]["saves"]), (6, sum(x["minutes"] for x in SHORTCUTS.values()), need))
        self.assertEqual((p["short"]["next"], p["short"]["level"], p["short"]["topics"]), ("1.P1", 1, ["Python", "SQL"]))
        self.assertLess(p["short"]["done"], p["levels"][1])
        self.at("1.S1")
        p = plan.page(5)
        self.assertEqual((p["short"]["tasks"], p["short"]["topics"], p["short"]["next"]), (3, ["SQL"], "1.S1"))
        self.at("1.S3")
        shortcut.submit("1.S3", SHORTCUTS["1.S3"]["solution"])
        self.assertIsNone(plan.page(5)["short"])

    def test_the_date_is_the_one_you_get(self):
        """When all six are done, the page shows the date that the note had promised, or a day less because the problems took no time here."""
        self.at("1.P1")
        promised = plan.page(5)["short"]["done"]
        s = game.load()
        for mid in SHORTCUTS:
            s["completed"][mid] = {"stars": 3, "at": "2026-12-02T10:00:00", "shown": True}
        game.save(s)
        days = (dt.date.fromisoformat(promised) - dt.date.fromisoformat(plan.page(5)["levels"][1])).days
        self.assertIn(days, (0, 1))

    def test_old_players_who_went_past_these_tasks_are_left_alone(self):
        s = game.load()
        s["completed"] = {mid: {"stars": 3, "at": "2026-12-01T10:00:00"} for mid in ("0.1", "0.2", "1.1", "1.2", "1.3", "1.4", "1.5", "1.6", "1.7")}
        game.save(s)
        self.assertIsNone(plan.page(5)["short"])

    def test_half_an_hour_mentions_it(self):
        self.at("1.P1")
        first = next(x for x in plan.fit(30) if x["kind"] == "task")
        self.assertEqual((first["id"], first["short"]), ("1.P1", 5))
        later = [x for x in plan.fit(600) if x["kind"] == "task" and x["id"] != "1.P1"]
        self.assertTrue(later)
        self.assertFalse([x for x in later if "short" in x])      # they're still locked
        game.save({**(s := game.load()), "plan": {**s["plan"], "steps": {"1.P1": [1, 2]}}})
        self.assertNotIn("short", next(x for x in plan.fit(30) if x["kind"] == "task"))     # in the middle of the guide, it only disturbs

    def test_a_new_game_starts_clean_and_old_saves_open(self):
        self.at("1.P1", short={"1.P1": {"tries": 2, "steps": [7]}})
        game.reset()
        self.assertEqual((game.load()["short"], game.load()["completed"]), ({}, {}))
        s = game.load()
        del s["short"]
        game.save(s)
        self.assertEqual(game.load()["short"], {})


class ServerTest(ShortCase):
    def test_the_three_addresses(self):
        self.at("1.P1")
        post = {"content_type": "application/json", "origin": f"http://{HOST}"}
        status, page = request("GET", "/api/short/1.P1")
        self.assertEqual((status, page["sheet"]["id"]), (200, "show-1.P1"))
        status, out = request("POST", "/api/short/1.P1/run", json.dumps({"code": SHORTCUTS["1.P1"]["solution"]}).encode(), **post)
        self.assertEqual((status, out["calls"][0]["ok"]), (200, True))
        status, out = request("POST", "/api/short/1.P1/submit", json.dumps({"code": SHORTCUTS["1.P1"]["solution"]}).encode(), **post)
        self.assertEqual((status, out["reward"]["mission"]), (200, "1.P1"))
        self.assertEqual(request("GET", "/api/short/1.P1")[0], 400)

    def test_other_websites_cannot_run_code(self):
        self.at("1.P1")
        for what in ("run", "submit"):
            status, _ = request("POST", f"/api/short/1.P1/{what}", json.dumps({"code": "x"}).encode(), content_type="application/json", origin="https://example.com")
            self.assertEqual(status, 403)


if __name__ == "__main__":
    unittest.main()
