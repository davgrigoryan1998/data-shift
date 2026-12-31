"""The plan: the game counts real work only, every date starts from today, and what it offers fits into the time you have."""
import datetime as dt
import json
import re
import unittest
from types import SimpleNamespace
from unittest import mock

from tests import helpers
from tests.test_server import HOST, request
from datashift import game, jobs, plan
from datashift.content import LEVELS, MISSIONS
from datashift.content.times import MINUTES
from datashift.game import GameError

THURSDAY = dt.date(2026, 12, 24)


class PlanCase(unittest.TestCase):
    """Every test has its own clock: self.now in seconds, and self.day."""

    def setUp(self):
        helpers.fresh_root()
        self.now, self.day = 1_000_000.0, THURSDAY
        for patch in (mock.patch.object(plan, "time", SimpleNamespace(time=lambda: self.now)), mock.patch.object(game, "_today", lambda: self.day)):
            patch.start()
            self.addCleanup(patch.stop)

    def change(self, **plan_things) -> dict:
        s = game.load()
        s["plan"].update(plan_things)
        game.save(s)
        return s

    def finish(self, *mids: str, times: float | None = None) -> None:
        """These tasks are done, the first one first. times: how long they took, next to the guess."""
        s = game.load()
        for mid in mids:
            s["completed"][mid] = {"stars": 3, "at": f"2026-12-01T10:{len(s['completed']):02d}:00"}
            if times:
                s["plan"]["tasks"][mid] = round(MINUTES[mid] * 60 * times)
        game.save(s)

    def after(self, minutes: float, task: str | None = None) -> dict:
        self.now += minutes * 60
        return plan.here(task)["week"]

    def time_of(self, mid: str) -> dict:
        return plan.of_task(game.load(), MISSIONS[mid])


class TimesTest(unittest.TestCase):
    def test_every_task_has_a_time(self):
        self.assertEqual(set(MINUTES), set(MISSIONS))
        for mid, n in MINUTES.items():
            self.assertTrue(5 <= n <= 300 and n % 5 == 0, mid)
        for lvl in LEVELS[1:]:
            hours = sum(MINUTES[m["id"]] for m in lvl["missions"]) / 60
            self.assertTrue(3 <= hours <= 20, f"Level {lvl['id']}: {hours}")

    def test_the_steps_of_a_guide_count_from_one(self):
        """The page and the server find the steps in their own way. They mean the same ones only if the numbers have no hole."""
        some = 0
        for mid, m in MISSIONS.items():
            numbers = [int(n) for n in re.findall(r"^## Step (\d+)\.", m.get("body", ""), re.M)]
            self.assertEqual(numbers, list(range(1, plan.STEPS[mid] + 1)), mid)
            some += bool(numbers)
        self.assertGreater(some, 40)


class CountingTest(PlanCase):
    def test_only_the_time_between_two_signs_counts(self):
        self.assertEqual(plan.here("0.1")["week"]["minutes"], 0)
        self.assertEqual(self.after(10, "0.1")["days"], [0, 0, 0, 10, 0, 0, 0])
        self.assertEqual(self.after(31, "0.1")["minutes"], 10)          # dinner
        self.assertEqual(self.after(30, "0.1")["minutes"], 40)          # VS Code, and back to the guide
        self.assertEqual(self.after(-120, "0.1")["minutes"], 40)        # somebody has changed the clock
        self.assertEqual(self.after(5, "0.1")["minutes"], 45)
        self.assertEqual(game.load()["plan"]["tasks"], {"0.1": 45 * 60})

    def test_the_time_belongs_to_the_task_that_was_open(self):
        plan.here("0.1")
        self.after(10, "0.2")           # ten minutes in 0.1, then the player opened 0.2
        self.after(5, None)             # five in 0.2, then the home page
        self.after(7, "no-such-task")
        self.after(3, "0.1")
        p = game.load()["plan"]
        self.assertEqual(p["tasks"], {"0.1": 600, "0.2": 300})
        self.assertEqual(p["days"], {"2026-12-24": 25 * 60})

    def test_a_new_day_has_its_own_minutes(self):
        plan.here()
        self.after(20)
        self.day += dt.timedelta(days=1)
        self.assertEqual(self.after(15)["days"], [0, 0, 0, 20, 15, 0, 0])
        self.day += dt.timedelta(days=3)        # Monday
        week = self.after(600)
        self.assertEqual((week["minutes"], week["today"]), (0, 0))

    def test_a_finished_task_says_how_long_it_took(self):
        plan.here("0.1")
        self.after(12, "0.1")
        self.now += 6 * 60
        s = game.load()
        self.assertEqual(game._complete(s, MISSIONS["0.1"])["minutes"], 18)
        game.save(s)
        self.assertEqual(self.time_of("0.1")["took"], 18)
        self.after(10, "0.1")           # reading it again isn't work on this task
        self.after(10, "0.1")
        self.assertEqual(self.time_of("0.1")["took"], 18)
        self.assertEqual(game.load()["plan"]["days"], {"2026-12-24": 38 * 60})

    def test_the_game_says_nothing_about_a_time_it_has_not_seen(self):
        s = game.load()
        self.assertIsNone(game._complete(s, MISSIONS["0.1"])["minutes"])
        self.assertIsNone(plan.of_task(s, MISSIONS["0.1"])["took"])


class PaceTest(PlanCase):
    order = [m["id"] for lvl in LEVELS for m in lvl["missions"]]

    def test_your_speed_counts_after_three_tasks(self):
        self.finish(*self.order[:2], times=1.5)
        self.assertEqual(plan.pace(game.load()), 1)
        self.assertIsNone(plan.page()["speed"])
        self.finish(self.order[2], times=1.5)
        self.assertAlmostEqual(plan.pace(game.load()), 1.5, delta=0.05)
        self.assertEqual(plan.page()["speed"], 1.5)
        nxt = self.order[4]
        self.assertAlmostEqual(self.time_of(nxt)["about"], MINUTES[nxt] * 1.5, delta=15)

    def test_strange_times_do_not_move_every_date(self):
        self.finish(*self.order[:4], times=0.1)         # the game was closed while they worked
        self.assertEqual((plan.pace(game.load()), plan.page()["measured"]), (1, []))
        self.finish(*self.order[:4], times=20)
        self.assertEqual(plan.pace(game.load()), 2.5)
        self.finish(*self.order[:4], times=0.25)
        self.assertEqual(plan.pace(game.load()), 0.5)

    def test_only_the_newest_tasks_count(self):
        self.finish(*self.order[:5], times=2)
        self.finish(*self.order[5:15], times=1)
        self.assertAlmostEqual(plan.pace(game.load()), 1, 2)
        self.assertEqual([x["id"] for x in plan.page()["measured"]], self.order[14:9:-1])


class StepsTest(PlanCase):
    def setUp(self):
        super().setUp()
        self.finish("0.1", "0.2", "1.1", "1.2")

    def test_ticked_steps_stay_and_make_the_rest_shorter(self):
        before = self.time_of("1.P1")
        self.assertEqual((before["ticked"], before["steps"], before["left"]), (None, 8, before["about"]))
        t = plan.steps("1.P1", [3, 1, 1, 2, 99, 0])["time"]
        self.assertEqual(t["ticked"], [1, 2, 3])
        self.assertTrue(5 < t["left"] < before["left"])
        self.assertEqual(t["about"], before["about"])
        self.assertGreaterEqual(plan.steps("1.P1", list(range(1, 9)))["time"]["left"], 5)      # the check still has to pass
        self.assertEqual(plan.steps("1.P1", [])["time"]["left"], before["left"])
        self.assertEqual(self.time_of("1.P1")["ticked"], [])

    def test_an_open_question_keeps_a_step_open(self):
        """The player ran the script of step 6, and the game said "Step 6 is done" above a question without an answer."""
        self.finish("1.P1", "1.P2")
        t = plan.steps("1.P3", [1, 2, 3, 4])["time"]
        self.assertEqual((t["ticked"], t["behind"]), ([1, 2, 3, 4], [3, 4]))       # there's a question in step 1, and one in step 2
        before = t["left"]
        for qid in ("silent", "none"):
            q = next(q for q in MISSIONS["1.P3"]["questions"] if q["id"] == qid)
            self.assertTrue(game.answer_question("1.P3", qid, q["answer"])["correct"])
        t = self.time_of("1.P3")
        self.assertEqual(t["behind"], [1, 2, 3, 4])
        self.assertLessEqual(t["left"], before)
        self.finish("1.P3")
        self.assertEqual(self.time_of("1.P3")["behind"], [1, 2, 3, 4])

    def test_a_locked_task_has_no_ticks(self):
        with self.assertRaises(GameError):
            plan.steps("1.P2", [1])
        with self.assertRaises(GameError):
            plan.steps("nothing", [1])

    def test_a_boss_and_a_puzzle_get_shorter_too(self):
        boss = next(m for m in MISSIONS.values() if m["type"] == "boss")
        puzzle = next(m for m in MISSIONS.values() if "puzzle" in m)
        s = game.load()
        before = [plan.of_task(s, m)["left"] for m in (boss, puzzle)]
        s["boss"][boss["id"]] = {"phase": len(boss["phases"]) - 1}
        s["puzzle"][puzzle["id"]] = {"round": len(puzzle["puzzle"]) - 1}
        for old, m in zip(before, (boss, puzzle)):
            self.assertLess(plan.of_task(s, m)["left"], old, m["id"])


class DatesTest(PlanCase):
    def test_every_date_counts_from_today(self):
        """5 hours a week, and one tenth of them for the review: 4.5 hours of tasks in 7 days."""
        d = plan.page(5)
        first = MINUTES["0.1"] + MINUTES["0.2"]
        self.assertEqual(d["levels"][0], (THURSDAY + dt.timedelta(days=-(-first * 7 // 270))).isoformat())
        total = sum(MINUTES.values())
        self.assertEqual((d["left"], d["end"]), (total, (THURSDAY + dt.timedelta(days=-(-total * 7 // 270))).isoformat()))
        self.assertEqual(list(d["levels"]), [lvl["id"] for lvl in LEVELS])
        self.assertEqual(sorted(d["levels"].values()), list(d["levels"].values()))
        self.day += dt.timedelta(days=30)           # a month without any time
        late = plan.page(5)
        self.assertEqual({k: (dt.date.fromisoformat(v) - dt.date.fromisoformat(d["levels"][k])).days for k, v in late["levels"].items()}, {k: 30 for k in d["levels"]})
        self.assertLess(plan.page(10)["end"], late["end"])

    def test_finished_levels_have_no_date(self):
        self.finish("0.1", "0.2")
        d = plan.page(5)
        self.assertNotIn(0, d["levels"])
        self.assertTrue(d["floors"][0]["done"])
        self.assertEqual(d["left"], sum(MINUTES.values()) - MINUTES["0.1"] - MINUTES["0.2"])

    def test_a_task_that_you_do_not_have_to_do_moves_no_date(self):
        """It came into the game after the player had gone past it."""
        late = next(m for m in MISSIONS.values() if m.get("added_later"))
        level = LEVELS[late["level"]]
        self.finish(*[m["id"] for lvl in LEVELS[:late["level"] + 1] for m in lvl["missions"] if not m.get("added_later")])
        d = plan.page(5)
        self.assertEqual(d["floors"][level["id"]]["left"], 0)
        self.assertNotIn(level["id"], d["levels"])
        self.assertNotIn(late["id"], [x.get("id") for x in plan.fit(600)])

    def test_the_whole_course_done(self):
        self.finish(*MISSIONS)
        self.change(hours=5, first={"day": "2026-01-01", "hours": 5, "end": "2027-06-01"}, days={(THURSDAY - dt.timedelta(days=n)).isoformat(): 600 for n in range(40)})
        d = plan.page()
        self.assertEqual((d["levels"], d["left"], d["end"], d["moved"], d["real"]), ({}, 0, "2026-12-24", None, None))
        self.assertTrue(d["goal"]["now"])
        self.assertEqual(plan.fit(60)[-1]["kind"], "interview")

    def test_when_job_ads_start_to_fit(self):
        d = plan.page(5)
        self.assertEqual((d["goal"]["mine"], d["goal"]["now"]), (False, False))
        self.assertEqual(d["goal"]["date"], d["levels"][d["goal"]["level"]])
        road = jobs._market(set(), {})["road"]
        self.assertEqual(d["goal"]["level"], next(x["level"] for x in road if x["pct"] >= 60))
        ad = jobs.add("Junior Data Analyst\nRequirements:\n- SQL\n- PostgreSQL\n- Git and a little Python, for our reports about shops and players", "")
        self.assertTrue(ad)
        mine = plan.page(5)["goal"]
        self.assertTrue(mine["mine"])
        self.assertLess(mine["level"], d["goal"]["level"])

    def test_the_number_is_the_same_on_the_page_of_the_ads(self):
        text = (helpers.REPO / "datashift" / "web" / "jobs.js").read_text(encoding="utf-8")
        self.assertEqual(int(re.search(r"\bGOOD = (\d+)", text).group(1)), plan.GOOD)


class PlanTest(PlanCase):
    def test_a_try_saves_nothing(self):
        plan.page(12)
        self.assertIsNone(game.load()["plan"]["hours"])
        d = plan.choose(4)
        self.assertEqual((d["saved"], d["hours"], d["moved"]), (4, 4, None))
        d = plan.page(12)
        self.assertEqual((d["saved"], d["hours"]), (4, 12))
        self.assertEqual(plan.page()["hours"], 4)

    def test_impossible_plans(self):
        for hours in (0, -3, 21, 168):
            with self.assertRaises(GameError):
                plan.choose(hours)
            with self.assertRaises(GameError):
                plan.page(hours)
        self.assertIsNone(game.load()["plan"]["hours"])

    def test_the_page_says_how_far_the_plan_has_moved(self):
        end = plan.choose(5)["end"]
        self.day += dt.timedelta(days=3)
        self.assertIsNone(plan.page()["moved"])         # nobody needs to hear about three days
        self.day += dt.timedelta(days=7)
        self.assertEqual(plan.page()["moved"], {"day": "2026-12-24", "hours": 5, "end": end, "days": 10})
        self.assertIsNone(plan.page(6)["moved"])
        self.assertIsNone(plan.choose(5)["moved"])      # a new plan is a new promise
        self.finish("0.1", "0.2", "1.1", "1.2", "1.P1", "1.P2")
        self.assertLess(plan.page()["moved"]["days"], 0)

    def worked(self, *weeks: float) -> dict:
        """Hours for each week, the last one is the week before this one."""
        monday = THURSDAY - dt.timedelta(days=THURSDAY.weekday())
        days = {(monday - dt.timedelta(weeks=len(weeks) - i)).isoformat(): round(h * 3600) for i, h in enumerate(weeks) if h}
        self.change(days=days)
        return plan.page()["real"]

    def test_the_plan_and_the_real_weeks(self):
        plan.choose(8)
        self.assertIsNone(self.worked())
        self.assertIsNone(self.worked(3))               # one week says nothing
        r = self.worked(3, 3)
        self.assertEqual((r["weeks"], r["minutes"], r["hours"]), (2, 180, 3))
        self.assertGreater(r["end"], plan.page()["end"])
        self.assertIsNone(self.worked(7, 9))            # close enough
        self.assertEqual(self.worked(20, 20, 2, 2, 2, 2)["minutes"], 120)       # only the last four
        self.assertEqual(self.worked(14, 14)["hours"], 14)
        self.assertEqual(self.worked(0.2, 0.2)["end"], None)                    # that would be a date in ten years
        self.assertEqual(self.worked(1, 0, 0)["weeks"], 3)                      # empty weeks are weeks

    def test_the_week_in_which_you_started_does_not_count(self):
        plan.choose(8)
        monday = THURSDAY - dt.timedelta(days=THURSDAY.weekday())
        self.change(days={(monday - dt.timedelta(days=8)).isoformat(): 3600, (monday - dt.timedelta(days=3)).isoformat(): 3600})
        self.assertIsNone(plan.page()["real"])

    def test_the_last_weeks(self):
        self.change(days={"2026-12-24": 1800, "2026-12-21": 1800, "2026-12-20": 600})
        weeks = plan.page()["weeks"]
        self.assertEqual((len(weeks), weeks[-1], weeks[-2]), (8, {"from": "2026-12-21", "minutes": 60}, {"from": "2026-12-14", "minutes": 10}))


class FitTest(PlanCase):
    def setUp(self):
        super().setUp()
        self.finish("0.1", "0.2", "1.1", "1.2")

    def test_everything_fits_into_the_time(self):
        for minutes in (5, 15, 30, 45, 60, 120, 240, 600):
            got = plan.fit(minutes)
            self.assertTrue(got, minutes)
            self.assertLessEqual(sum(x["minutes"] for x in got), minutes * 1.1 + 5, (minutes, got))
        kinds = [x["kind"] for x in plan.fit(60)]
        self.assertEqual(kinds[0], "review")
        self.assertEqual(kinds[-1], "task")

    def test_it_goes_on_where_you_stopped(self):
        tasks = lambda minutes: [x for x in plan.fit(minutes) if x["kind"] == "task"]
        self.assertRegex(tasks(30)[0]["text"], r"^Steps 1 to [2-5]$")       # there are eight, for 55 minutes
        plan.steps("1.P1", [1, 2, 3])
        self.assertRegex(tasks(30)[0]["text"], r"^Steps 3 to ")             # the question in step 3 is still open
        for q in MISSIONS["1.P1"]["questions"]:
            game.answer_question("1.P1", q["id"], q["answer"])
        got = tasks(30)
        self.assertEqual((len(got), got[0]["id"]), (1, "1.P1"))
        self.assertRegex(got[0]["text"], r"^Steps 4 to [5-7]$")
        self.assertEqual(tasks(120)[0]["text"], "Finish it")
        self.assertEqual([x["id"] for x in tasks(240)][:2], ["1.P1", "1.P2"])

    def test_many_cards_leave_less_time_for_the_task(self):
        with mock.patch.object(game, "_review_payload", lambda s: {"queue": [{}] * 40}):
            got = plan.fit(30)
        self.assertEqual([(x["kind"], x["minutes"]) for x in got], [("review", 20), ("oncall", 5), ("task", 5)])

    def test_nothing_twice_on_one_day(self):
        s = game.load()
        self.assertIn("oncall", [x["kind"] for x in plan.fit(30)])
        offered = game._oncall_payload(s)["offered"]
        s["oncall"].update({"picked": offered[0]["id"], "result": {"ok": True}})
        game.save(s)
        self.assertNotIn("oncall", [x["kind"] for x in plan.fit(30)])

    def test_a_big_task_can_stop_in_the_middle(self):
        boss = next(m for m in MISSIONS.values() if m["type"] == "boss" and not plan.STEPS[m["id"]])
        self.finish(*list(MISSIONS)[:list(MISSIONS).index(boss["id"])])
        last = plan.fit(30)[-1]
        self.assertEqual(last["id"], boss["id"])
        self.assertIn("stop between", last["text"])

    def test_strange_questions(self):
        for minutes in (0, -5, 4, 601):
            with self.assertRaises(GameError):
                plan.fit(minutes)


class SaveTest(PlanCase):
    def test_reset_and_restore_keep_your_hours(self):
        """Work is work, also after a new start. But the ticks and the time of each task belong to the old game."""
        self.finish("0.1", "0.2", "1.1", "1.2", times=1)
        plan.choose(6)
        plan.steps("1.P1", [1, 2])
        self.change(days={"2026-12-22": 3600}, last={"at": self.now, "task": "1.P1"})
        game.reset()
        p = game.load()["plan"]
        self.assertEqual(p, {"hours": 6, "first": None, "days": {"2026-12-22": 3600}, "tasks": {}, "steps": {}, "last": None})
        self.change(days={"2026-12-22": 3600, "2026-12-23": 1200})
        game.restore()
        s = game.load()
        self.assertEqual((s["plan"]["steps"], len(s["plan"]["tasks"]), s["plan"]["days"]), ({"1.P1": [1, 2]}, 4, {"2026-12-22": 3600, "2026-12-23": 1200}))
        self.assertEqual(len(s["completed"]), 4)
        self.assertEqual((s["plan"]["hours"], s["plan"]["first"], s["plan"]["last"]), (6, None, None))     # it promised a date for another place in the course

    def test_minutes_alone_need_no_backup(self):
        plan.choose(6)
        plan.here()
        self.after(10)
        game.reset()
        self.assertIsNone(game._backup_info())
        self.assertEqual(game.load()["plan"]["days"], {"2026-12-24": 600})

    def test_a_save_from_an_older_game(self):
        self.finish("0.1")
        s = game.load()
        del s["plan"]
        game.save(s)
        self.assertEqual(game.load()["plan"], game._new_plan())
        d = game.payload()
        self.assertIsNone(d["plan"]["hours"])
        self.assertNotIn("levels", d["plan"])
        s["plan"] = {"hours": 3}            # and one from a game whose plan knew less
        game.save(s)
        self.assertEqual(game.load()["plan"], {**game._new_plan(), "hours": 3})


class ServerTest(PlanCase):
    def post(self, path: str, body: dict, **headers) -> tuple[int, dict]:
        return request("POST", path, json.dumps(body).encode(), content_type="application/json", **{"origin": f"http://{HOST}", **headers})

    def test_the_pages_ask_these(self):
        self.finish("0.1", "0.2", "1.1", "1.2")
        self.assertEqual(self.post("/api/here", {"task": "1.P1"})[1]["week"]["minutes"], 0)
        self.assertEqual(self.post("/api/missions/1.P1/steps", {"done": [1]})[1]["time"]["ticked"], [1])
        self.assertEqual(self.post("/api/plan", {"hours": 7})[1]["saved"], 7)
        self.assertEqual(request("GET", "/api/plan?hours=3")[1]["hours"], 3)
        self.assertEqual(request("GET", "/api/plan")[1]["hours"], 7)
        self.assertEqual(self.post("/api/plan", {"hours": 99})[0], 400)
        self.assertEqual(request("GET", "/api/plan/fit?minutes=30")[0], 200)
        status, d = request("GET", "/api/game")
        self.assertEqual((status, d["plan"]["hours"]), (200, 7))
        self.assertIn("1", d["plan"]["levels"])
        self.assertTrue(all(m["time"]["about"] >= 5 for lvl in d["levels"] for m in lvl["missions"]))

    def test_other_websites_cannot_count(self):
        for path, body in (("/api/here", {}), ("/api/plan", {"hours": 7}), ("/api/missions/0.1/steps", {"done": [1]})):
            self.assertEqual(self.post(path, body, origin="https://evil.example")[0], 403, path)
        self.assertEqual(game.load()["plan"], game._new_plan())


if __name__ == "__main__":
    unittest.main()
