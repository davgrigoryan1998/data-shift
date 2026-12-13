"""Game rules: daily review and streaks, clarify steps, on-call alerts, mock interviews, portfolio, incident templates."""
import datetime as dt
import unittest

from tests import helpers  # noqa: F401  (sets DATASHIFT_ROOT first)
from datashift import game


class GameTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root()
        self.day = dt.date(2026, 12, 1)
        game._today = lambda: self.day
        s = game.load()
        for lvl in game.LEVELS[:2]:
            for m in lvl["missions"]:
                if m["id"] not in ("1.8", "1.B"):
                    s["completed"][m["id"]] = {"stars": 3, "at": "x"}
        s["coffee"] = 10
        game.save(s)

    def answer_all_review(self, wrong_first=False):
        res = None
        for i, c in enumerate(game.payload()["review"]["queue"]):
            card = game.CARDS[c["id"]]
            choice = (card["answer"] + 1) % len(card["options"]) if wrong_first and i == 0 else card["answer"]
            res = game.review_answer(c["id"], choice)
        return res

    # ---------------------------------------------------------------- daily review
    def test_review_session_rewards_and_spacing(self):
        q = game.payload()["review"]["queue"]
        self.assertEqual(len(q), game.REVIEW_PER_DAY)
        res = self.answer_all_review(wrong_first=True)
        self.assertEqual(res["session"]["streak"], 1)
        self.assertEqual(res["session"]["coffee"], 1)  # one wrong: no perfect bonus
        self.day = dt.date(2026, 12, 2)
        q = game.payload()["review"]["queue"]
        self.assertGreaterEqual(len(q), 1)  # the missed card comes back tomorrow
        self.assertTrue(any(game.load()["review"]["cards"][c["id"]]["box"] == 1 for c in q))

    def test_streak_survives_empty_days_and_breaks_on_missed_ones(self):
        self.answer_all_review()  # all right: cards go to box 2, due in 3 days
        self.day = dt.date(2026, 12, 3)
        self.assertEqual(game.payload()["review"]["streak"], 1)  # nothing was due on 12-02
        self.day = dt.date(2026, 12, 6)  # cards were due on 12-04 and nobody came
        self.assertEqual(game.payload()["review"]["streak"], 0)

    def test_streak_freezes_cover_missed_days(self):
        self.answer_all_review()
        s = game.load()
        s["review"]["streak"]["days"] = 6
        game.save(s)
        self.day = dt.date(2026, 12, 6)  # missed 12-04 and 12-05
        game.buy_freeze()
        game.buy_freeze()
        with self.assertRaises(game.GameError):
            game.buy_freeze()
        self.assertEqual(game.payload()["review"]["streak"], 6)
        res = self.answer_all_review()
        self.assertEqual(res["session"]["streak"], 7)
        self.assertEqual(res["session"]["freezes_used"], 2)

    # ---------------------------------------------------------------- clarify the request
    def test_clarify_gates_the_task_and_costs_stars(self):
        with self.assertRaises(game.GameError):
            game.verify("1.8")
        with self.assertRaises(game.GameError):
            game.clarify("1.8", ["a"])
        self.assertEqual(game.clarify("1.8", ["a", "b", "c", "e"])["bad"], 1)
        m = next(x for x in game.payload()["levels"][1]["missions"] if x["id"] == "1.8")
        self.assertTrue(m["clarify"]["done"])
        self.assertIn("d", {a["id"] for a in m["clarify"]["answers"]})  # the missed good question is shown anyway
        s = game.load()
        self.assertEqual(game._stars(s, game.MISSIONS["1.8"]), 2)

    # ---------------------------------------------------------------- on call
    def test_oncall_one_alert_a_day(self):
        p = game.payload()["oncall"]
        self.assertTrue(1 <= len(p["offered"]) <= 3)
        first = p["offered"][0]["id"]
        with self.assertRaises(game.GameError):
            game.oncall_answer(first, 1)
        game.oncall_pick(first)
        with self.assertRaises(game.GameError):
            game.oncall_pick(p["offered"][-1]["id"])
        r = game.oncall_answer(first, game.ONCALL_BY_ID[first]["answer"])
        self.assertTrue(r["correct"])
        self.day = dt.date(2026, 12, 2)
        self.assertNotIn(first, [o["id"] for o in game.payload()["oncall"]["offered"]])

    def test_every_alert_and_card_unlocks_from_a_real_task(self):
        for c in game.ONCALL:
            self.assertIn(c["after"], game.MISSIONS, c["id"])
            self.assertTrue(0 <= c["answer"] < len(c["options"]), c["id"])
        for cid, c in game.CARDS.items():
            self.assertTrue(0 <= c["answer"] < len(c["options"]), cid)

    # ---------------------------------------------------------------- interview and portfolio
    def test_interview_scores_on_the_server(self):
        q = game.interview_start()
        self.assertEqual(len(q["questions"]), game.INTERVIEW_SIZE)
        for i, x in enumerate(q["questions"]):
            game.interview_answer(x["id"], game.CARDS[x["id"]]["answer"] if i else -1)
        f = game.interview_finish()
        self.assertEqual((f["right"], f["total"]), (game.INTERVIEW_SIZE - 1, game.INTERVIEW_SIZE))
        with self.assertRaises(game.GameError):
            game.interview_finish()

    def test_portfolio_lists_done_work_only(self):
        r = game.write_portfolio()
        self.assertIn("Fixed a broken revenue report", r["text"])
        self.assertNotIn("Top players per market", r["text"])  # 1.8 isn't done
        self.assertNotIn("DuckDB", r["text"])  # no Level 2 tool used yet

    # ---------------------------------------------------------------- content sanity
    def test_content_is_consistent(self):
        ids = [m["id"] for lvl in game.LEVELS for m in lvl["missions"]]
        self.assertEqual(len(ids), len(set(ids)))
        for m in game.MISSIONS.values():
            self.assertIn(m["skill"], game.SKILLS, m["id"])
            for q in m.get("quiz", []):
                self.assertTrue(0 <= q["answer"] < len(q["options"]), (m["id"], q["id"]))
            for r in m.get("puzzle", []):
                for it in r["items"]:
                    self.assertIn(it["answer"], r["categories"], (m["id"], it["id"]))
            c = m.get("clarify")
            if c:
                self.assertGreaterEqual(sum(o["good"] for o in c["options"]), c["pick"], m["id"])
            if m["type"] in ("field", "sql") or m["type"] == "boss":
                self.assertTrue("check" in m or "phases" in m, m["id"])


if __name__ == "__main__":
    unittest.main()
