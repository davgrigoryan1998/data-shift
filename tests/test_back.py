"""Back after a break: the recap knows how long, shows the right tasks, and goes away when it has done its job."""
import datetime as dt
import re
import unittest
from types import SimpleNamespace
from unittest import mock

from tests import helpers
from tests.test_server import request
from datashift import back, game, plan
from datashift.content import MISSIONS
from datashift.content.recap import RECAP

DAY = 86400
NOON = dt.datetime(2026, 12, 24, 12).timestamp()


class RecapTest(unittest.TestCase):
    def test_every_task_has_one(self):
        self.assertEqual(list(RECAP), list(MISSIONS))
        for mid, text in RECAP.items():
            words = re.findall(r"\[\[(.+?)\]\]", text)
            self.assertTrue(1 <= len(words) <= 2, mid)
            self.assertTrue(all(len(w) <= 40 for w in words), mid)
            self.assertLessEqual(len(text), 155, mid)
            self.assertRegex(text, r"[.!?]$", mid)
            self.assertEqual(text.count("`") % 2, 0, mid)
            plain = re.sub(r"\[\[.+?\]\]", "", text)
            self.assertNotRegex(plain, r"[\[\]]", mid)
            self.assertEqual(plain.count("`") % 2, 0, mid)      # a cover never cuts a piece of code in two
            for w in words:                                      # what's covered isn't written next to it
                self.assertNotIn(w.strip("`").lower(), plain.lower(), mid)


class BackCase(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root()
        self.now = NOON
        clock = SimpleNamespace(time=lambda: self.now)
        for patch in (mock.patch.object(plan, "time", clock), mock.patch.object(back, "time", clock),
                      mock.patch.object(game, "_today", lambda: dt.date.fromtimestamp(self.now))):
            patch.start()
            self.addCleanup(patch.stop)

    def finish(self, *mids: str, at: float | None = None, **more) -> None:
        s = game.load()
        for i, mid in enumerate(mids):
            s["completed"][mid] = {"stars": 3, "at": dt.datetime.fromtimestamp((at or self.now) + i).isoformat(timespec="seconds"), **more}
        game.save(s)

    def recap(self) -> dict | None:
        return game.payload()["back"]

    def days(self) -> int | None:
        return (self.recap() or {}).get("days")


class BreakTest(BackCase):
    def setUp(self):
        super().setUp()
        self.finish("0.1", "0.2", "1.1", "1.2")
        plan.here("1.P1")

    def test_only_after_two_days(self):
        self.assertIsNone(self.recap())
        self.now += DAY
        self.assertIsNone(self.recap())
        self.now += DAY
        self.assertEqual(self.days(), 2)
        self.now += 7 * DAY
        self.assertEqual(self.days(), 9)

    def test_it_counts_days_and_not_hours(self):
        """Tuesday evening to Thursday morning is a break of two days, although it's only 34 hours."""
        self.now += 10 * 3600           # 22:00
        plan.here()
        self.now += 34 * 3600           # the day after tomorrow, 8:00
        self.assertEqual(self.days(), 2)

    def test_the_last_three_tasks_the_newest_last(self):
        self.now += 5 * DAY
        r = self.recap()
        self.assertEqual([t["id"] for t in r["tasks"]], ["0.2", "1.1", "1.2"])
        self.assertEqual(r["tasks"][-1], {"id": "1.2", "title": MISSIONS["1.2"]["title"], "type": "field", "level": 1, "npc": "sam", "day": "2026-12-24", "text": RECAP["1.2"]})

    def test_it_stays_while_you_work_and_goes_with_the_next_task(self):
        self.now += 5 * DAY
        self.assertEqual(self.days(), 5)
        plan.here("1.P1")
        self.now += 1800
        plan.here("1.P1")
        plan.steps("1.P1", [1])
        self.assertEqual(self.days(), 5)
        self.finish("1.P1")
        self.assertIsNone(self.recap())

    def test_it_goes_after_half_a_day(self):
        self.now += 5 * DAY
        plan.here()
        self.now += 11 * 3600
        self.assertEqual(self.days(), 5)
        self.now += 2 * 3600
        self.assertIsNone(self.recap())

    def test_close(self):
        self.now += 5 * DAY
        self.assertEqual(back.close(), {"closed": True})        # even if the page hasn't said that somebody is here
        self.assertIsNone(self.recap())
        plan.here("1.P1")
        self.assertIsNone(self.recap())
        self.now += 3 * DAY         # but the next break is a new one
        self.assertEqual(self.days(), 3)

    def test_close_without_a_break_does_no_harm(self):
        before = game.load()["plan"]
        back.close()
        self.assertIsNone(self.recap())
        self.assertEqual(game.load()["plan"], before)

    def test_a_second_break(self):
        self.now += 5 * DAY
        plan.here()
        self.now += 4 * DAY
        self.assertEqual(self.days(), 4)

    def test_looking_at_the_page_changes_nothing(self):
        self.now += 5 * DAY
        before = game.SAVE_FILE.read_bytes()
        self.recap()
        self.assertEqual(game.SAVE_FILE.read_bytes(), before)

    def test_who_only_showed_it_did_not_build_it(self):
        self.finish("1.P1", at=self.now + 60, shown=True)
        self.now += 3 * DAY
        self.assertEqual(self.recap()["tasks"][-1]["text"], "You showed that you know this already: **Your first Python script**.")

    def test_the_server(self):
        self.now += 5 * DAY
        self.assertEqual(request("GET", "/api/game")[1]["back"]["days"], 5)
        self.assertEqual(request("POST", "/api/back/close", b"{}", content_type="application/json"), (200, {"closed": True}))
        self.assertIsNone(request("GET", "/api/game")[1]["back"])


class OtherSavesTest(BackCase):
    def test_a_new_player(self):
        self.assertIsNone(self.recap())
        plan.here()
        self.now += 30 * DAY        # opened once, never played: there's no story so far
        self.assertIsNone(self.recap())

    def test_an_older_save_knows_only_days(self):
        """Without a last visit, the newest day of a task, a card or an alert counts. And the review moves its own day to today in the same call."""
        self.finish("0.1", "0.2", "1.1", "1.2")
        s = game.load()
        del s["plan"], s["back"]
        s["review"]["today"]["date"] = "2026-12-25"
        game.save(s)
        self.now += 6 * DAY
        self.assertEqual(self.days(), 5)

    def test_nothing_left_to_go_on_with(self):
        self.finish(*MISSIONS)
        plan.here()
        self.now += 5 * DAY
        self.assertIsNone(self.recap())


if __name__ == "__main__":
    unittest.main()
