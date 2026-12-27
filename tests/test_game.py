"""Game rules: daily review and streaks, clarify steps, on-call alerts, mock interviews, portfolio, incident templates."""
import datetime as dt
import unittest
import warnings

from tests import helpers  # noqa: F401  (sets DATASHIFT_ROOT first)
from datashift import game
from datashift.content.review import REVIEW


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

    # ---------------------------------------------------------------- reset and undo
    def test_reset_keeps_a_backup_and_restore_brings_it_back(self):
        before = game.load()
        self.assertIsNone(game.payload()["backup"])
        game.reset()
        self.assertEqual(game.load(), game._new_save())
        self.assertEqual(game.payload()["backup"]["tasks"], len(before["completed"]))
        game.reset()  # nothing to lose: an empty game must not hide the real backup
        self.assertEqual(len(game._backups()), 1)
        # Play a little, then undo the reset. The newer progress is kept too, so the player can switch back.
        s = game.load()
        s["completed"]["0.1"] = {"stars": 1, "at": "y"}
        game.save(s)
        game.restore()
        self.assertEqual(game.load(), before)
        self.assertEqual(game.payload()["backup"]["tasks"], 1)
        game.restore()
        self.assertEqual(game.load(), s)
        self.assertEqual(game.payload()["backup"]["tasks"], len(before["completed"]))

    def test_nothing_is_reset_without_a_backup(self):
        before = game.load()
        game.BACKUP_DIR.write_text("a file where the folder should be")
        with self.assertRaises(game.GameError):
            game.reset()
        self.assertEqual(game.load(), before)

    def test_a_damaged_backup_is_not_restored(self):
        before = game.load()
        game.BACKUP_DIR.mkdir()
        (game.BACKUP_DIR / "save-20260101-000000-000000.json").write_text("{broken")
        self.assertIsNone(game.payload()["backup"])
        with self.assertRaises(game.GameError):
            game.restore()
        self.assertEqual(game.load(), before)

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

    def test_every_alert_and_card_has_its_own_name(self):
        """With the same name twice, players never see one of the two."""
        self.assertEqual(len(game.ONCALL_BY_ID), len(game.ONCALL))
        for mid, cards in REVIEW.items():
            self.assertEqual(len({c["id"] for c in cards}), len(cards), mid)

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

    def test_a_finished_course(self):
        s = game.load()
        s["completed"] = {mid: {"stars": 3, "at": "2026-12-20T10:00:00"} for mid in game.MISSIONS}
        text = game._portfolio_md(s)
        for tool in ("dbt", "Apache Airflow", "Docker", "roles and access rights"):
            self.assertIn(tool, text.split("## Tools")[1])
        self.assertEqual(game.rank_of(game.xp_total(s))["name"], "Head of Data")   # without any extra XP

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
            if m["type"] == "lore":     # a lesson is finished with its quiz, and nothing else
                self.assertGreaterEqual(len(m.get("quiz", [])), 3, m["id"])
                self.assertNotIn("questions", m, m["id"])
            for r in m.get("puzzle", []):
                for it in r["items"]:
                    self.assertIn(it["answer"], r["categories"], (m["id"], it["id"]))
            c = m.get("clarify")
            if c:
                self.assertGreaterEqual(sum(o["good"] for o in c["options"]), c["pick"], m["id"])
            if m["type"] in ("field", "sql") or m["type"] == "boss":
                self.assertTrue("check" in m or "phases" in m, m["id"])

    def test_the_code_has_no_syntax_warnings(self):
        """A backslash in a guide's text must be doubled. Otherwise the player's first start prints a SyntaxWarning."""
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            for path in (helpers.REPO / "datashift").rglob("*.py"):
                compile(path.read_text(encoding="utf-8"), str(path), "exec")

    def test_guides_have_no_code_block_inside_a_list(self):
        """The page would close the list there, and the next step would start at 1 again."""
        for mid, m in game.MISSIONS.items():
            for text in [m.get("body", "")] + [p.get("text", "") for p in m.get("phases", [])]:
                self.assertNotRegex(text, r"(?m)^ +```", mid)

    def test_tasks_added_later_lock_nobody_out(self):
        status = lambda: {m["id"]: m["status"] for lvl in game.payload()["levels"] for m in lvl["missions"]}  # noqa: E731
        s = game.load()
        s["completed"] = {m["id"]: {"stars": 3, "at": "x"} for lvl in game.LEVELS[:2] for m in lvl["missions"]
                          if not m.get("added_later")}
        game.save(s)
        now = status()
        self.assertEqual((now["1.S1"], now["2.1"]), ("open", "open"))  # new and optional, and Level 2 stays open
        # A new player does them in order: nothing after the warm-up is open before it's done.
        for mid in ("1.6", "1.7", "1.8", "1.B"):
            del s["completed"][mid]
        game.save(s)
        now = status()
        self.assertEqual((now["1.S1"], now["1.S2"], now["1.6"], now["2.1"]), ("open", "locked", "locked", "locked"))

    # ---------------------------------------------------------------- questions about your own work
    def test_task_questions_gate_the_checks(self):
        s = game.load()
        del s["completed"]["1.7"]
        game.save(s)
        m = game.MISSIONS["1.7"]
        saved = m["check"]

        def passing(ctx):
            rep = game.Report()
            rep.check("Your query matches", True)
            return rep

        m["check"] = passing
        try:
            res = game.verify("1.7")
            self.assertIsNone(res["reward"])
            self.assertIn("3 of 3 still open", res["report"]["checks"][-1]["detail"])
            r = game.answer_question("1.7", "bugs", [0, 1, 5])
            self.assertFalse(r["correct"])
            self.assertIn("3 right answers are not ticked yet", r["why"])
            self.assertIn("1 of your ticks is wrong", r["why"])
            self.assertTrue(game.answer_question("1.7", "bugs", [4, 3, 2, 1, 0])["correct"])
            self.assertFalse(game.answer_question("1.7", "fanout", 0)["correct"])
            self.assertTrue(game.answer_question("1.7", "fanout", 1)["correct"])
            self.assertEqual(game.answer_question("1.7", "leftjoin", 2)["left"], 0)
            pub = next(x for lvl in game.payload()["levels"] for x in lvl["missions"] if x["id"] == "1.7")
            self.assertEqual(pub["questions"][0]["answer"], [0, 1, 2, 3, 4])
            self.assertIn("explain", pub["questions"][1])
            res = game.verify("1.7")
            self.assertTrue(res["report"]["passed"])
            self.assertEqual(res["reward"]["stars"], 3)  # wrong answers here cost nothing
        finally:
            m["check"] = saved

    def test_number_questions(self):
        q = {"id": "n", "kind": "number", "answer": 3177}
        self.assertTrue(game._question_result(q, "3,177")[0])
        self.assertTrue(game._question_result(q, " 3177 rows")[0])
        self.assertTrue(game._question_result(q, "3\u202f177")[0])  # DBeaver on a Russian or French Windows
        self.assertFalse(game._question_result(q, "3176")[0])
        with self.assertRaises(game.GameError):
            game._question_result(q, "lots")
        q = {"id": "r", "kind": "number", "answer_fn": lambda: 4.37, "tolerance": 0.1}
        self.assertTrue(game._question_result(q, "4,4")[0])
        self.assertTrue(game._question_result(q, "4")[0])
        self.assertFalse(game._question_result(q, "3.5")[0])

        def missing():
            raise game.NotReady("First run your export.")

        with self.assertRaisesRegex(game.GameError, "export"):
            game._question_result({"id": "x", "kind": "number", "answer_fn": missing}, "1")

    def test_every_question_is_well_formed(self):
        for m in game.MISSIONS.values():
            for q in m.get("questions", []):
                kind = q.get("kind", "choice")
                self.assertIn(kind, ("choice", "multi", "number"), (m["id"], q["id"]))
                self.assertTrue(q.get("explain") and q.get("nudge"), (m["id"], q["id"]))
                if kind == "choice":
                    self.assertIn(q["answer"], range(len(q["options"])), (m["id"], q["id"]))
                elif kind == "multi":
                    self.assertTrue(set(q["answer"]) <= set(range(len(q["options"]))), (m["id"], q["id"]))
                else:
                    self.assertTrue("answer" in q or callable(q.get("answer_fn")), (m["id"], q["id"]))


if __name__ == "__main__":
    unittest.main()
