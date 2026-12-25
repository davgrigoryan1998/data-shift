"""The interview practice: clocks, repeats, rewards, the technical screen, and what the page may know at which moment."""
import datetime as dt
import json
import unittest
from unittest import mock

from tests import helpers
from tests.test_server import HOST, request
from datashift import game, live
from datashift.content.interview import PROBLEM, PROBLEMS
from datashift.paths import SAVE_FILE


class LiveCase(unittest.TestCase):
    """A clock and a calendar that the test moves."""

    def setUp(self):
        helpers.fresh_root()
        self.now, self.day = 1_800_000_000.0, dt.date(2027, 3, 1)
        for patch in (mock.patch("datashift.live.time.time", lambda: self.now), mock.patch("datashift.game._today", lambda: self.day)):
            patch.start()
            self.addCleanup(patch.stop)

    def solve(self, pid: str, seconds: float) -> dict:
        live.start(pid)
        self.now += seconds
        return live.submit(pid, PROBLEM[pid]["solution"])

    def record(self, pid: str) -> dict:
        return game.load()["live"]["problems"][pid]

    def days(self, n: int) -> None:
        self.day += dt.timedelta(days=n)


class PracticeTest(LiveCase):
    def test_from_the_first_question_to_the_solution(self):
        sheet = live.start("ab-spent")
        self.assertIn("more than 100 euros", sheet["sheet"]["text"])
        self.assertEqual([a["a"] for a in sheet["asks"]], [None, None])
        self.assertEqual(live.ask("ab-spent", 1), {"a": "No. More than 100."})
        self.now += 60
        self.assertEqual(live.run("ab-spent", "SELECT 1 AS x")["rows"], [["1"]])
        wrong = live.submit("ab-spent", PROBLEM["ab-spent"]["solution"].replace("> 100", ">= 100"))
        self.assertFalse(wrong["report"]["passed"])
        self.assertIn("Nora told you", wrong["report"]["checks"][-1]["detail"])
        self.assertIsNone(wrong["problem"])
        self.now += 60
        again = live.problem("ab-spent")          # the page was loaded again: the clock and the questions are still there
        self.assertEqual((again["running"], [a["asked"] for a in again["asks"]]), ({"seconds": 120.0, "tries": 1}, [False, True]))
        done = live.submit("ab-spent", PROBLEM["ab-spent"]["solution"])
        self.assertEqual({k: done["solved"][k] for k in ("seconds", "tries", "xp", "in_time", "new_best", "due", "counts")},
                         {"seconds": 120, "tries": 2, "xp": 10, "in_time": True, "new_best": False, "due": "2027-03-08", "counts": True})
        self.assertEqual([a["asked"] for a in done["problem"]["debrief"]["asks"]], [False, True])
        self.assertIsNone(done["problem"]["running"])
        self.assertEqual(game.xp_total(game.load()), 10)

    def test_repeats_get_further_apart(self):
        self.solve("fe-second", 100)
        self.days(3)
        r = self.solve("fe-second", 50)["solved"]                 # practising early is fine, and changes nothing but the best time
        self.assertEqual((r["xp"], r["new_best"], r["due"]), (0, True, "2027-03-08"))
        for days, xp, due in ((4, 5, "2027-03-29"), (21, 5, None), (30, 0, None)):
            self.days(days)
            r = self.solve("fe-second", 90)["solved"]
            self.assertEqual((r["xp"], r["due"]), (xp, due))
        self.assertEqual((self.record("fe-second")["best"], self.record("fe-second")["solved"]), (50, 5))

    def test_slow_is_solved_but_comes_back_soon(self):
        r = self.solve("fe-second", 4 * 60 + 1)["solved"]
        self.assertEqual((r["xp"], r["in_time"], r["due"]), (10, False, "2027-03-04"))
        self.days(3)
        self.assertEqual(live.overview()["next"], {"id": "fe-second", "why": "due"})
        r = self.solve("fe-second", 4 * 60)["solved"]
        self.assertEqual((r["xp"], r["in_time"], r["due"]), (5, True, "2027-03-11"))

    def test_a_solution_that_you_read_is_not_a_solution_that_you_found(self):
        live.start("fe-second")
        shown = live.give_up("fe-second")
        self.assertIn("max(salary)", shown["debrief"]["solution"])
        self.assertEqual((shown["solved"], shown["seen"], shown["due"]), (0, True, "2027-03-02"))
        r = self.solve("fe-second", 20)
        self.assertEqual((r["solved"]["counts"], r["solved"]["xp"], r["problem"]["solved"]), (False, 0, 0))
        self.days(1)
        self.assertEqual(self.solve("fe-second", 60)["solved"]["xp"], 10)

    def test_a_forgotten_clock_does_not_count(self):
        live.start("fe-second")
        self.now += live.FORGET
        self.assertIsNone(live.problem("fe-second")["running"])
        self.assertIsNone(live.overview()["current"])
        for call in (lambda: live.submit("fe-second", "SELECT 1"), lambda: live.ask("fe-second", 0), lambda: live.give_up("fe-second")):
            with self.assertRaisesRegex(game.GameError, "clock isn't running"):
                call()

    def test_put_away(self):
        live.start("fe-second")
        self.assertIsNone(live.stop("fe-second")["debrief"])
        self.assertIsNone(live.overview()["current"])
        self.assertEqual(game.load()["live"]["problems"], {})

    def test_the_page_never_knows_more_than_the_player(self):
        solutions = [line.strip() for p in PROBLEMS for line in p["solution"].splitlines() if len(line.strip()) > 25 and not line.startswith("def ")]
        before = json.dumps([live.overview(), *(live.problem(p["id"]) for p in PROBLEMS)], ensure_ascii=False)
        running = json.dumps([live.start(p["id"]) for p in PROBLEMS], ensure_ascii=False)
        for text in (before, running):
            self.assertEqual([s for s in solutions if json.dumps(s, ensure_ascii=False)[1:-1] in text], [])
        for p in PROBLEMS:
            self.assertNotIn(p["pattern"], [b["pattern"] for b in live.overview()["problems"]], p["id"])
            for a in p["asks"]:
                self.assertNotIn(json.dumps(a.get("miss", "miss?"), ensure_ascii=False)[1:-1], running)
            self.assertNotIn(json.dumps(p["text"], ensure_ascii=False)[1:-1], before)

    def test_what_comes_next_fits_to_the_course(self):
        self.assertEqual(live.overview()["next"]["why"], "new")
        s = game.load()
        s["completed"]["1.S2"] = {"stars": 3, "at": "x"}
        game.save(s)
        self.assertEqual(live.overview()["next"], {"id": "ab-spent", "why": "ready"})

    def test_unknown_things_are_refused(self):
        for call in (lambda: live.start("nope"), lambda: live.problem("nope"), lambda: live.run("nope", ""), lambda: live.screen_start("nope"),
                     lambda: live.run("ab-spent", "x" * 30_000), lambda: live.submit("ab-spent", "SELECT 1"), lambda: live.screen_finish({}),
                     lambda: live.screen_submit("ab-spent", "")):
            self.assertRaises(game.GameError, call)
        live.start("ab-spent")
        self.assertRaises(game.GameError, live.ask, "ab-spent", 9)
        self.assertRaises(game.GameError, live.ask, "ab-spent", -1)

    def test_a_save_from_an_older_version(self):
        s = game._new_save()
        del s["live"]
        SAVE_FILE.parent.mkdir(exist_ok=True)
        SAVE_FILE.write_text(json.dumps(s), encoding="utf-8")
        self.assertEqual(game.payload()["live"], {"due": 0, "total": 40, "solved": 0, "in_time": 0, "offers": 0, "screens": 0,
                                                  "designs": 0, "designs_total": 4, "stories": 0, "stories_total": 8, "talks": 0})
        self.assertEqual(self.solve("fe-second", 5)["solved"]["xp"], 10)
        self.assertEqual(game.payload()["live"]["in_time"], 1)

    def test_ten_in_time_is_a_badge(self):
        for i, p in enumerate(p for p in PROBLEMS if p["kind"] == "sql" and p["level"] < 3):
            r = self.solve(p["id"], 30)["solved"]
            self.assertEqual([a["id"] for a in r["achievements"]], ["beat-the-clock"] if i == 9 else [], i)
            if i == 9:
                break


class ScreenTest(LiveCase):
    def test_three_problems_that_you_do_not_know_yet(self):
        for company in ("applebox", "hummi", "kickaway", "fennbank"):
            live.start("ab-never")
            seen = set()
            for _ in range(2):
                screen = live.screen_start(company)
                ids = [p["id"] for p in screen["problems"]]
                self.assertEqual([p["kind"] for p in screen["problems"]], ["sql", "sql", "python"])
                self.assertEqual({PROBLEM[i]["company"] for i in ids}, {company})
                self.assertFalse(seen & set(ids), "the second screen has new problems")
                seen |= set(ids)
                self.assertTrue(20 * 60 <= screen["seconds"] <= 40 * 60, screen["seconds"])
                self.assertGreaterEqual(screen["seconds"], sum(p["minutes"] for p in screen["problems"]) * 60)
                self.assertNotIn("solution", json.dumps(screen))
                self.assertIsNone(live.overview()["current"])
                live.screen_finish({})

    def test_like_a_real_interviewer(self):
        with mock.patch.object(live, "_pick", lambda s, c: ["ab-spent", "ab-top", "ab-names"]):
            live.screen_start("applebox")
        with self.assertRaisesRegex(game.GameError, "still going on"):
            live.start("ab-never")
        with self.assertRaisesRegex(game.GameError, "still going on"):
            live.screen_start("hummi")
        self.assertEqual(live.ask("ab-spent", 1)["a"], "No. More than 100.")
        r = live.screen_submit("ab-spent", "SELECT customer_id FROM orders")
        self.assertIn("2 columns", r["report"]["checks"][0]["detail"])                  # everybody can see this on the screen
        self.assertFalse(r["special"])
        r = live.screen_submit("ab-spent", "SELECT customer_id, 1 AS total FROM orders")
        self.assertEqual((len(r["report"]["checks"]), r["special"]), (2, False))         # first the data that they see
        r = live.screen_submit("ab-spent", PROBLEM["ab-spent"]["solution"].replace("> 100", ">= 100"))
        self.assertEqual((r["passed"], r["special"], r["report"]["passed"]), (False, True, False))
        self.assertEqual(r["report"]["checks"][2], {"ok": False, "label": "The special cases", "detail": "It works for 0 of 1."})   # and this one they have to find
        self.assertNotIn("exactly 100", json.dumps(r))
        self.now += 300
        self.assertTrue(live.screen_submit("ab-spent", PROBLEM["ab-spent"]["solution"])["passed"])
        state = live.overview()["screen"]
        self.assertEqual([p["passed"] for p in state["problems"]], [True, False, False])
        self.assertEqual((state["problems"][0]["tries"], [a["asked"] for a in state["problems"][0]["asks"]]), (4, [False, True]))

        # The rest is in the editors when the time is over. One of them is right.
        end = live.screen_finish({"ab-names": PROBLEM["ab-names"]["solution"], "ab-top": "SELECT 1"})
        self.assertEqual((end["right"], end["total"], end["seconds"], end["coffee"], end["xp"]), (2, 3, 300, 1, 30))
        self.assertEqual(end["verdict"], live.VERDICTS[2])
        self.assertEqual([r["passed"] for r in end["results"]], [True, False, True])
        self.assertFalse(end["results"][1]["report"]["passed"])
        self.assertTrue(all(r["debrief"]["solution"] for r in end["results"]))
        self.assertEqual(self.record("ab-top")["due"], "2027-03-02")                      # its solution is on the page now
        self.assertEqual(self.record("ab-spent")["in_time"], True)
        self.assertEqual(live.overview()["screens"][0]["right"], 2)

    def test_nobody_explains_an_error(self):
        """In the practice, the game says what's wrong in plain words. In a real interview, there's only the message."""
        with mock.patch.object(live, "_pick", lambda s, c: ["ab-spent", "ab-revenue", "ab-names"]):
            live.screen_start("applebox")
        call = PROBLEM["ab-revenue"]["call"]
        for pid, wrong, said in (("ab-spent", "SELECT customer_id FORM orders", "syntax error"), ("ab-spent", "SELECT customer FROM orders", "customer"),
                                 ("ab-revenue", f"def {call}(items)\n    pass", "SyntaxError"), ("ab-revenue", f"def {call}(items):\n    return items + 5", "TypeError")):
            with self.subTest(wrong):
                for out in (live.run(pid, wrong), live.screen_submit(pid, wrong)):
                    self.assertIn(said, json.dumps(out))
                    self.assertNotIn('"why"', json.dumps(out))
        end = live.screen_finish({"ab-spent": "SELECT customer FROM orders"})            # after it, the game may explain again
        self.assertIn("why", end["results"][0]["report"]["checks"][0])

    def test_one_coffee_a_day_and_an_offer(self):
        coffee = game.load()["coffee"]
        for company, got in (("applebox", 1), ("hummi", 0)):
            ids = [p["id"] for p in live.screen_start(company)["problems"]]
            end = live.screen_finish({i: PROBLEM[i]["solution"] for i in ids})
            self.assertEqual((end["right"], end["coffee"], end["verdict"]), (3, got, live.VERDICTS[3]))
            self.assertEqual([a["id"] for a in end["achievements"]], ["offer"] if got else [])
        self.assertEqual(game.load()["coffee"], coffee + 1)

    def test_nothing_counts_after_the_end(self):
        screen = live.screen_start("fennbank")
        pid = screen["problems"][0]["id"]
        self.now += screen["seconds"] + live.GRACE + 1
        with self.assertRaisesRegex(game.GameError, "time is over"):
            live.screen_submit(pid, PROBLEM[pid]["solution"])
        self.assertLess(live.overview()["screen"]["left"], 0)
        end = live.screen_finish({})
        self.assertEqual((end["right"], end["seconds"], end["verdict"]), (0, screen["seconds"], live.VERDICTS[0]))
        self.assertIsNone(end["results"][0]["report"])          # an empty editor needs no report
        self.assertIsNone(live.overview()["screen"])


class ServerTest(LiveCase):
    def test_no_other_website_can_run_code_here(self):
        for path in ("problem/ab-never/run", "problem/ab-never/start", "problem/ab-never/submit", "screen/start", "screen/finish"):
            self.assertEqual(request("POST", f"/api/live/{path}", origin="https://evil.example")[0], 403)
            self.assertEqual(request("POST", f"/api/live/{path}", sec_fetch_site="cross-site")[0], 403)
        self.assertEqual(request("GET", "/api/live", host="evil.example:8765")[0], 403)

    def test_the_own_page_can(self):
        own = {"origin": f"http://{HOST}"}
        self.assertEqual(len(request("GET", "/api/live")[1]["problems"]), 40)
        self.assertEqual(request("POST", "/api/live/problem/ab-never/start", **own)[1]["running"], {"seconds": 0.0, "tries": 0})
        self.assertEqual(request("POST", "/api/live/problem/ab-never/solution", **own)[1]["seen"], True)
        self.assertEqual(request("GET", "/api/live/problem/nope")[0], 400)


if __name__ == "__main__":
    unittest.main()
