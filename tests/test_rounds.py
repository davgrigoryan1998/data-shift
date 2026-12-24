"""The design round and the conversation: fair for every possible design, silent while it's going on, and private."""
import datetime as dt
import itertools
import json
import unittest
from unittest import mock

from tests import helpers
from tests.test_server import HOST, request
from datashift import game, live, rounds
from datashift.content import MISSIONS
from datashift.content import design as D
from datashift.content import experience as E
from datashift.content.interview import COMPANIES
from datashift.game import GameError


class RoundsCase(unittest.TestCase):
    """A clock and a calendar that the test moves."""

    def setUp(self):
        helpers.fresh_root()
        self.now, self.day = 1_800_000_000.0, dt.date(2027, 3, 1)
        for patch in (mock.patch("datashift.rounds.time.time", lambda: self.now), mock.patch("datashift.game._today", lambda: self.day)):
            patch.start()
            self.addCleanup(patch.stop)

    def fails(self, says: str, f, *args) -> None:
        with self.assertRaises(GameError) as e:
            f(*args)
        self.assertIn(says, str(e.exception))

    # -------------------------------------------------------- the design round, with the best or the worst answer every time
    def ask_all(self, cid: str, best: bool = True) -> None:
        order = sorted(range(8), key=lambda i: D.CASE[cid]["questions"][i]["fit"], reverse=best)
        for i in order[:D.ASKS]:
            rounds.design_pick(cid, "ask", str(i), None)

    def choose(self, cid: str, decisions: list, best: bool = True) -> None:
        for d in decisions:
            rounds.design_pick(cid, "choice", d["id"], (max if best else min)(d["options"], key=lambda o: o["fit"])["id"])

    def sort_columns(self, cid: str, best: bool = True) -> None:
        homes = [h for h, _ in D.CASE[cid]["tables"]["homes"]]
        for name, home, _ in D.CASE[cid]["tables"]["columns"]:
            rounds.design_pick(cid, "column", name, home if best else next(h for h in homes if h != home))

    def answer_all(self, cid: str, best: bool = True) -> dict:
        while True:
            run = game.load()["live"]["design"]["current"]
            q = rounds.design(cid)["running"]["then"]["questions"][-1]
            if q["pick"] is not None:
                return run
            options = next(t for t in D.CASE[cid]["then"] if t["id"] == q["id"])["options"]
            fits = [rounds._value(o["fit"], run["picks"]) for o in options]
            rounds.design_pick(cid, "then", q["id"], str(fits.index((max if best else min)(fits))))

    def play(self, cid: str, best: bool = True) -> dict:
        case = D.CASE[cid]
        rounds.design_start(cid)
        self.ask_all(cid, best)
        rounds.design_next(cid)
        self.choose(cid, case["tables"]["choices"], best)
        self.sort_columns(cid, best)
        rounds.design_next(cid)
        self.choose(cid, case["slots"], best)
        rounds.design_next(cid)
        self.answer_all(cid, best)
        rounds.design_next(cid)
        return rounds.design_next(cid)

    # -------------------------------------------------------- the conversation
    def write(self, *ids: str) -> None:
        for i in ids:
            rounds.write_story(i, E.ITEM[i]["example"])

    def say(self, story: str | None = None, seconds: int = 80, ticks: int = 3) -> dict:
        return rounds.round_answer(story, seconds, [i < ticks for i in range(3)], [])

    def fitting(self, used: list) -> str | None:
        """A story that fits the question on the table, and that nobody has heard yet."""
        r = game.load()["live"]["talk"]["current"]
        kind, q = r["steps"][len(r["results"])]
        return next(i for i in E.QUESTION[q][2] if i not in used) if kind == "story" else None


class DesignContentTest(unittest.TestCase):
    def test_every_possible_design_can_be_defended(self):
        """The follow-up questions depend on the design. There must always be a good answer, also for a bad design."""
        for case in D.CASES:
            decisions = rounds._decisions(case)
            designs = 0
            for picked in itertools.product(*[[o["id"] for o in d["options"]] for d in decisions]):
                picks = {d["id"]: o for d, o in zip(decisions, picked)}
                designs += 1
                then = rounds._asked_next(case, picks)
                if len(then) != 4 or not all(any(rounds._value(o["fit"], picks) == 2 for o in t["options"]) for t in then):
                    self.fail((case["id"], picks))
            self.assertEqual(designs, 4 ** 7, case["id"])

    def test_the_parts_of_a_case(self):
        self.assertEqual([c["company"] for c in D.CASES], [c["id"] for c in COMPANIES])
        for case in D.CASES:
            fits = [q["fit"] for q in case["questions"]]
            self.assertEqual(len(fits), 8)
            self.assertGreaterEqual(fits.count(2), D.ASKS, case["id"])                # four good questions are possible
            self.assertGreaterEqual(8 - fits.count(2), 2, case["id"])                 # and it's possible to waste time
            for q in case["questions"]:
                self.assertTrue(q["q"] and q["a"] and q["why"] and (q["note"] or q["fit"] < 2), q["q"])
            homes = [h for h, _ in case["tables"]["homes"]]
            self.assertEqual({h for _, h, _ in case["tables"]["columns"]}, set(homes), case["id"])
            self.assertEqual(len({c for c, _, _ in case["tables"]["columns"]}), 9)
            for d in rounds._decisions(case):
                self.assertTrue(d["name"], d["id"])
                self.assertEqual(len({o["id"] for o in d["options"]}), 4)
                self.assertTrue(any(o["fit"] == 2 for o in d["options"]) and any(o["fit"] == 0 for o in d["options"]), d["id"])
            for ids in case["learn"].values():
                self.assertLessEqual(set(ids), set(MISSIONS))
            self.assertEqual(set(case["learn"]), {"ask", "tables", "pipeline", "then"})
            self.assertTrue(130 <= rounds.words(case["good"]) < 2 * E.WORDS_A_MINUTE, case["id"])                 # the page says "shorter than two minutes"

    def test_the_best_answer_is_not_always_the_longest(self):
        """Otherwise, it would be possible to win without reading."""
        for things in (rounds._decisions, lambda case: case["then"]):
            good = total = 0
            for case in D.CASES:
                picks = {d["id"]: next(o["id"] for o in d["options"] if o["fit"] == 2) for d in rounds._decisions(case)}
                for d in things(case):
                    longest = max(d["options"], key=lambda o: len(o["text"] + (o.get("detail") or "")))
                    good += rounds._value(longest["fit"], picks) == 2
                    total += 1
            self.assertTrue(0.1 < good / total < 0.45, (good, total))              # a guess would find it in about a third


class DesignTest(RoundsCase):
    def test_a_perfect_and_a_bad_round(self):
        for case in D.CASES:
            good = self.play(case["id"])
            self.assertEqual((good["result"]["percent"], good["running"]), (100, None), case["id"])
            self.assertEqual([a["percent"] for a in good["result"]["areas"]], [100] * 4)
            self.assertEqual(good["result"]["learn"], [])
            self.assertTrue(all(not j["better"] or j["fit"] == 2 for j in good["result"]["slots"] + good["result"]["tables"] + good["result"]["then"]))
            bad = self.play(case["id"], best=False)
            self.assertLess(bad["result"]["percent"], 20, case["id"])
            self.assertEqual(bad["result"]["verdict"], D.VERDICTS[-1][1])
            self.assertTrue(1 <= len(bad["result"]["learn"]) <= 4)
            self.assertTrue(all(j["better"] for j in bad["result"]["slots"] + bad["result"]["then"]))           # there's always a way to do it better
            self.assertEqual((bad["best"], bad["times"]), (100, 2))

    def test_the_page_never_knows_too_much(self):
        for case in D.CASES:
            cid = case["id"]
            secret = [q["why"] for q in case["questions"]] + [o["why"] for d in rounds._decisions(case) for o in d["options"]] + [w for _, _, w in case["tables"]["columns"]] + [case["good"][:60]]
            secret += [o["why"] for t in case["then"] for o in t["options"] if not callable(o["why"])]

            def quiet(stage: str) -> dict:
                text = json.dumps(rounds.design(cid), ensure_ascii=False)
                self.assertEqual(json.loads(text)["running"]["stage"], stage)
                self.assertNotIn('"fit"', text)
                self.assertNotIn('"why"', text)
                self.assertEqual([x for x in secret if json.dumps(x, ensure_ascii=False)[1:-1] in text], [], (cid, stage))
                return json.loads(text)["running"]

            self.assertIsNone(rounds.design(cid)["running"])
            self.assertNotIn("questions", rounds.design(cid))
            rounds.design_start(cid)
            run = quiet("ask")
            self.assertTrue(all(q["a"] is None for q in run["questions"]))
            self.assertEqual((run["tables"], run["slots"], run["then"], run["talk"]), (None,) * 4)
            self.ask_all(cid)
            self.assertEqual(sum(q["a"] is not None for q in quiet("ask")["questions"]), D.ASKS)
            rounds.design_next(cid)
            self.assertIsNone(quiet("tables")["slots"])
            self.choose(cid, case["tables"]["choices"])
            self.sort_columns(cid)
            rounds.design_next(cid)
            self.assertIsNone(quiet("pipeline")["then"])
            self.choose(cid, case["slots"])
            rounds.design_next(cid)
            self.assertEqual(len(quiet("then")["then"]["questions"]), 1)
            self.answer_all(cid)
            self.assertEqual(len(quiet("then")["then"]["questions"]), 4)
            rounds.design_next(cid)
            self.assertEqual(len(quiet("talk")["talk"]), len(D.TALK))

    def test_what_was_not_asked_is_told_later(self):
        rounds.design_start("sales")
        useless = [i for i, q in enumerate(D.CASE["sales"]["questions"]) if q["fit"] == 0]
        rounds.design_pick("sales", "ask", str(useless[0]), None)
        self.assertEqual(rounds.design("sales")["running"]["missed"], [])
        run = rounds.design_next("sales")["running"]
        self.assertEqual(run["missed"], [q["note"] for q in D.CASE["sales"]["questions"] if q["fit"] == 2])

    def test_a_design_can_be_changed_until_it_is_shown(self):
        rounds.design_start("sales")
        self.fails("Ask at least one", rounds.design_next, "sales")
        self.fails("not what you're talking about", rounds.design_pick, "sales", "choice", "grain", "day")
        self.ask_all("sales")
        rounds.design_pick("sales", "ask", str(rounds.design("sales")["running"]["order"][0]), None)          # the same question twice costs nothing
        other = next(i for i in range(8) if i not in rounds.design("sales")["running"]["order"])
        self.fails("no time for more", rounds.design_pick, "sales", "ask", str(other), None)
        rounds.design_next("sales")
        choices, columns = D.CASE["sales"]["tables"]["choices"], D.CASE["sales"]["tables"]["columns"]
        self.fails("not what you're talking about", rounds.design_pick, "sales", "ask", str(other), None)
        self.fails("still open", rounds.design_next, "sales")
        for o in choices[0]["options"]:
            self.assertEqual(rounds.design_pick("sales", "choice", choices[0]["id"], o["id"])["running"]["tables"]["choices"][0]["pick"], o["id"])
        self.choose("sales", choices)
        self.fails("9 columns still need a table", rounds.design_next, "sales")
        self.sort_columns("sales")
        run = rounds.design_pick("sales", "column", columns[0][0], None)["running"]                               # taken out again
        self.assertIsNone(next(c for c in run["tables"]["columns"] if c["name"] == columns[0][0])["home"])
        self.fails("1 column still needs a table", rounds.design_next, "sales")
        self.sort_columns("sales")
        rounds.design_next("sales")
        self.fails("not what you're talking about", rounds.design_pick, "sales", "column", columns[0][0], columns[0][1])
        self.fails("A part of your pipeline is missing: " + D.CASE["sales"]["slots"][0]["name"], rounds.design_next, "sales")
        self.choose("sales", D.CASE["sales"]["slots"])
        rounds.design_next("sales")
        self.fails("waiting for an answer", rounds.design_next, "sales")
        q = rounds.design("sales")["running"]["then"]["questions"][0]
        rounds.design_pick("sales", "then", q["id"], "1")
        self.fails("no such answer", rounds.design_pick, "sales", "then", q["id"], "2")                           # what you've said, you've said

    def test_strange_input(self):
        self.fails("no such case", rounds.design, "nope")
        self.fails("no such case", rounds.design_start, "nope")
        self.fails("isn't going on", rounds.design_next, "sales")
        rounds.design_start("sales")
        self.fails("isn't going on", rounds.design_pick, "artists", "ask", "0", None)
        for key in ("8", "-1", "x", "", "²"):
            self.fails("no such question", rounds.design_pick, "sales", "ask", key, None)
        self.fails("not what you're", rounds.design_pick, "sales", "everything", "0", None)
        self.ask_all("sales")
        rounds.design_next("sales")
        self.fails("no such answer", rounds.design_pick, "sales", "choice", "grain", "nope")
        self.fails("no such answer", rounds.design_pick, "sales", "choice", D.CASE["sales"]["slots"][0]["id"], D.CASE["sales"]["slots"][0]["options"][0]["id"])
        self.fails("no such column", rounds.design_pick, "sales", "column", "nope", D.CASE["sales"]["tables"]["homes"][0][0])
        self.fails("no such column", rounds.design_pick, "sales", "column", "category", "nope")

    def test_rewards_only_once(self):
        won = self.play("sales", best=False)["won"]
        self.assertEqual((won["xp"], won["new_best"]), (rounds.DESIGN_XP, False))
        won = self.play("sales")["won"]
        self.assertEqual((won["xp"], won["new_best"]), (rounds.DESIGN_GOOD_XP, True))
        won = self.play("sales")["won"]
        self.assertEqual((won["xp"], won["new_best"]), (0, False))
        self.assertEqual(game.xp_total(game.load()), rounds.DESIGN_XP + rounds.DESIGN_GOOD_XP)
        self.assertEqual([a["id"] for a in self.play("artists")["won"]["achievements"]], ["architect"])
        self.assertEqual({k: v for k, v in rounds.summary(game.load()).items() if k.startswith("designs")}, {"designs": 2, "designs_total": 4})

    def test_time_and_reload(self):
        rounds.design_start("sales")
        self.now += 90
        first = rounds.design("sales")["running"]
        self.assertEqual(first["seconds"], 90)
        rounds.design_pick("sales", "ask", "0", None)
        self.now += 3 * 3600                                       # lunch, with the page still open
        run = rounds.design("sales")["running"]
        self.assertEqual(run["seconds"], 90 + rounds.PAUSE)
        self.assertEqual([q["i"] for q in run["questions"]], [q["i"] for q in first["questions"]])               # and everything is where it was
        self.assertEqual(rounds.overview()["design"], {"id": "sales", "title": D.CASE["sales"]["title"]})
        self.assertIsNone(rounds.design_stop("sales")["running"])
        self.assertIsNone(rounds.overview()["design"])

    def test_a_save_from_another_version(self):
        rounds.design_start("sales")
        for broken in ({"case": "gone"}, {"asked": [99]}, {"picks": {"grain": "gone"}}, {"columns": {"gone": "fct"}}, {"columns": {"category": "gone"}}, {"stage": 3}):
            s = game.load()
            s["live"]["design"]["current"].update(broken)
            game.save(s)
            self.assertIsNone(rounds.design("sales")["running"], broken)
            self.assertIsNone(rounds.overview()["design"])
            rounds.design_start("sales")
        s = game.load()                                            # a save from before these rounds existed
        for key in ("design", "talk"):
            del s["live"][key]
        game.save(s)
        self.assertEqual((rounds.overview()["design"], rounds.overview()["stories"]["ready"], rounds.experience()["background"]), (None, 0, None))

    def test_not_during_a_technical_screen(self):
        live.screen_start("applebox")
        self.fails("technical screen", rounds.design_start, "sales")
        self.fails("technical screen", rounds.round_start, "hummi")


class ReviewTest(unittest.TestCase):
    """The checks of a story: each of them must fail for one reason only."""

    def review(self, iid: str = "found", **changes) -> dict:
        return rounds.review(E.ITEM[iid], {**E.ITEM[iid]["example"], **changes})

    def failed(self, r: dict) -> list:
        return [c["label"] for c in r["checks"] if not c["ok"]]

    def test_the_examples_are_ready_and_the_weak_ones_are_not(self):
        for item in E.ITEMS:
            r = rounds.review(item, item["example"])
            self.assertEqual((self.failed(r), r["tips"], r["ready"]), ([], [], True), item["id"])
            self.assertFalse(rounds.review(item, {item["parts"][0][0]: item["weak"][0]})["ready"], item["id"])
            self.assertEqual(set(item["think"]), {b for b, _, _ in E.BACKGROUNDS}, item["id"])

    def test_one_mistake_at_a_time(self):
        long = " I looked at one more day and compared it with the source." * 12
        slow = E.ITEM["found"]["example"]["situation"] + " It was a normal week, and nobody expected anything, because everything had been quiet for months." * 6
        for changes, label in (({"lesson": ""}, "Every part is there"), ({"action": E.ITEM["found"]["example"]["action"] + long}, "It has the right length"),
                               ({"result": "We corrected the reports, and everybody was happy."}, "The end has a number"),
                               ({"action": E.ITEM["found"]["example"]["action"].replace(" I ", " we ")}, "It's about you")):
            self.assertEqual(self.failed(self.review(**changes)), [label], label)
        self.assertIn("It starts quickly", self.failed(self.review(situation=slow)))
        for i, we, ok in ((1, 0, False), (2, 0, True), (2, 2, True), (2, 3, False)):
            self.assertEqual("It's about you" not in self.failed(self.review(action="I looked at it. " * i + "We talked about it. " * we)), ok, (i, we))
        self.assertEqual(self.failed(rounds.review(E.ITEM["found"], {})), [c["label"] for c in self.review()["checks"]])

    def test_numbers_can_be_words(self):
        for end, ok in (("It took two hours instead of a day.", True), ("Half of the work was gone.", True), ("It was 30% faster.", True), ("Someone said thanks to everyone.", False)):
            self.assertEqual("The end has a number" not in self.failed(self.review(result=end)), ok, end)

    def test_soft_words(self):
        r = self.review(action=E.ITEM["found"]["example"]["action"] + " It was basically a small change.")
        self.assertEqual([t["word"] for t in r["tips"]], ["basically"])
        self.assertTrue(r["ready"])                                # a tip is only a tip

    def test_the_line_for_the_cv(self):
        for line, says in (("", None), ("I found a mistake in 2 reports", "leave out"), ("Responsible for 3 reports", "Start with what you did"), ("Tested the reports of the sales team", "with a number"),
                           ("Found " + "one more mistake and " * 9 + "2 others", "too many"), ("Found a mistake in 40 reports, and built a check for it", "A good line")):
            cv = self.review(cv=line)["cv"]
            self.assertEqual(cv, None) if says is None else self.assertIn(says, cv["text"])
            self.assertEqual(bool(cv and cv["ok"]), says == "A good line", line)
        self.assertIsNone(self.review("pitch", cv="Found 2 mistakes")["cv"])


class StoryTest(RoundsCase):
    def test_saved_while_typing_and_paid_once(self):
        self.assertEqual(rounds.write_story("found", {"situation": "At my"})["xp"], 0)
        self.assertEqual(rounds.overview()["stories"], {"ready": 0, "total": 8, "started": 1})
        self.assertEqual(rounds.write_story("found", E.ITEM["found"]["example"])["xp"], rounds.STORY_XP)
        self.assertEqual(rounds.write_story("found", {})["xp"], 0)                                     # deleted...
        self.assertEqual(rounds.overview()["stories"], {"ready": 0, "total": 8, "started": 0})
        self.assertEqual(rounds.write_story("found", E.ITEM["found"]["example"])["xp"], 0)             # ...and written again
        self.assertEqual(game.xp_total(game.load()), rounds.STORY_XP)
        mine = next(i for i in rounds.experience()["items"] if i["id"] == "found")
        self.assertEqual((mine["texts"], mine["review"]["ready"]), (E.ITEM["found"]["example"], True))

    def test_only_what_belongs_there(self):
        self.fails("no such story", rounds.write_story, "nope", {})
        self.fails("far too long", rounds.write_story, "found", {"action": "a" * (rounds.MOST_TEXT + 1)})
        rounds.write_story("pitch", {"now": "", "cv": "Built 2 things", "evil": "x"})
        self.assertEqual(game.load()["live"]["talk"]["stories"], {})

    def test_six_stories_are_a_badge(self):
        ids = [i["id"] for i in E.ITEMS]
        self.write(*ids[:5])
        got = rounds.write_story(ids[5], E.ITEM[ids[5]]["example"])
        self.assertEqual([a["id"] for a in got["achievements"]], ["storyteller"])

    def test_the_old_job_changes_the_questions(self):
        self.assertIsNone(rounds.experience()["items"][2]["think"])
        self.assertEqual(rounds.experience()["translate"], [])
        x = rounds.background("qa")
        self.assertEqual(x["items"][2]["think"], E.ITEMS[2]["think"]["qa"])
        self.assertGreater(len(x["translate"]), 3)
        self.fails("no such job", rounds.background, "astronaut")

    def test_stories_are_private(self):
        """They're about real people at a real company. They stay in the save file, which Git ignores."""
        s = game.load()
        s["completed"].update({mid: {"stars": 3, "at": "2027-03-01T10:00:00"} for mid in ("0.1", "0.2", "1.1", "1.2", "1.P1")})
        game.save(s)
        rounds.write_story("found", {**E.ITEM["found"]["example"], "situation": "At Quokkabet, I found something.", "cv": "Found 3 mistakes at Quokkabet"})
        self.assertNotIn("Quokka", game.write_portfolio()["text"])
        self.assertNotIn("Quokka", json.dumps(game.payload()))
        self.assertIn(".datashift/", (helpers.REPO / ".gitignore").read_text(encoding="utf-8").splitlines())


class TalkContentTest(unittest.TestCase):
    def test_the_questions(self):
        self.assertEqual(len({q[0] for q in E.QUESTIONS}), len(E.QUESTIONS))
        for qid, q, fits, listen, then in E.QUESTIONS:
            self.assertTrue(fits and set(fits) <= set(E.STORIES) and listen and q.endswith((".", "?")) and then.endswith((".", "?")), qid)
        self.assertEqual({q[2][0] for q in E.QUESTIONS}, set(E.STORIES))                                # every story is needed for something
        self.assertGreater(sum(fit == 2 for _, fit, _ in E.BACK), E.BACK_PICKS)
        self.assertEqual(set(E.TIME), set(E.TICKS))
        for item in E.ITEMS:                                                                          # the length on the page fits the length in the talk
            least, most = (n * 60 / E.WORDS_A_MINUTE for n in item["words"])
            low, high = E.TIME[item["kind"] if item["kind"] == "story" else item["id"]]
            self.assertTrue(low <= least + 10 and most <= high + 10, item["id"])


class TalkTest(RoundsCase):
    def test_a_perfect_conversation(self):
        self.write(*E.STORIES)
        r, used = rounds.round_start("kickaway"), []
        self.assertEqual((r["at"], r["total"], r["kind"], r["stories"]), (0, 7, "pitch", None))
        self.assertNotIn("listen", json.dumps(r))                                                     # that comes after the answer
        for n in range(6):
            story = self.fitting(used)
            used.append(story)
            out = self.say(story)
            self.assertTrue(out["said"]["good"], out["said"])
            self.assertEqual((out["round"]["at"], out["end"]), (n + 1, None))
        self.assertEqual((out["round"]["kind"], len(out["round"]["options"])), ("back", len(E.BACK)))
        self.assertNotIn('"fit"', json.dumps(out["round"]))
        self.fails("Choose 2", rounds.round_answer, None, 0, [], [0])
        self.fails("Choose 2", rounds.round_answer, None, 0, [], [0, 0])
        self.fails("Choose 2", rounds.round_answer, None, 0, [], [0, 99])
        end = rounds.round_answer(None, 0, [], [0, 7])["end"]
        self.assertEqual((end["good"], end["total"], end["seconds"], end["xp"], end["work_on"], end["verdict"]), (6, 6, 480, rounds.TALK_XP, None, E.VERDICTS[0][1]))
        self.assertEqual([b["fit"] for b in end["back"]], [2, 0])
        self.assertNotIn(E.BACK[0][0], end["more_back"])
        self.fails("conversation is over", self.say)
        self.assertEqual([c["best"] for c in rounds.experience()["companies"] if c["id"] == "kickaway"], [6])

    def test_what_makes_an_answer_weak(self):
        self.write("found")
        rounds.round_start("applebox")
        self.assertFalse(self.say(seconds=5)["said"]["good"])                    # too short
        self.assertFalse(self.say(ticks=1)["said"]["good"])                      # not honest work
        fits = self.fitting([])
        wrong = next(i for i in E.STORIES if i not in E.QUESTION[game.load()["live"]["talk"]["current"]["steps"][2][1]][2])
        said = self.say(wrong)["said"]
        self.assertFalse(said["good"])
        self.assertIn("another question", said["points"][0]["text"])
        self.assertIn(E.ITEM[fits]["title"], said["points"][0]["text"])
        said = self.say(wrong)["said"]
        self.assertIn("already heard", said["points"][0]["text"])
        said = self.say(None)["said"]                                            # a story that isn't on the list is fine
        self.assertEqual((said["good"], said["points"][0]["ok"]), (True, None))
        self.assertFalse(self.say(seconds=400)["said"]["good"])                  # too long
        end = rounds.round_answer(None, 0, [], [0, 1])["end"]
        self.assertEqual((end["good"], end["verdict"]), (1, E.VERDICTS[-1][1]))
        self.assertEqual(end["work_on"], "pitch")                                # the first weak answer that isn't written down yet

    def test_the_advice_is_a_story_that_fits(self):
        """If a story was told for the wrong question, the player doesn't need to work on that story."""
        self.write("pitch", "why", "found")
        rounds.round_start("applebox")
        s = game.load()
        s["live"]["talk"]["current"]["steps"][2:5] = [["story", next(q[0] for q in E.QUESTIONS if q[2][0] == "mistake")], ["story", next(q[0] for q in E.QUESTIONS if q[2][0] == "busy")],
                                                      ["story", next(q[0] for q in E.QUESTIONS if q[2][0] == "learned")]]
        game.save(s)
        for story in (None, None, "found", None, None, None):
            self.say(story)
        self.assertEqual(rounds.round_answer(None, 0, [], [0, 1])["end"]["work_on"], "mistake")
        self.write(*E.STORIES)                                                   # now everything is written, and still the wrong story is told
        rounds.round_start("applebox")
        s = game.load()
        s["live"]["talk"]["current"]["steps"][2] = ["story", next(q[0] for q in E.QUESTIONS if q[2][0] == "mistake")]
        game.save(s)
        for story in (None, None, "busy", None, None, None):
            self.say(story)
        self.assertEqual(rounds.round_answer(None, 0, [], [0, 1])["end"]["work_on"], "mistake")

    def test_rewards_and_new_questions(self):
        heard = []
        for company, xp in (("hummi", rounds.TALK_XP), ("hummi", 0), ("fennbank", rounds.TALK_XP), ("applebox", rounds.TALK_XP), ("kickaway", rounds.TALK_XP)):
            rounds.round_start(company)
            steps = [q for kind, q in game.load()["live"]["talk"]["current"]["steps"] if kind == "story"]
            self.assertEqual(len({E.QUESTION[q][2][0] for q in steps}), 3)       # three different topics
            heard += steps
            for _ in range(6):
                self.say()
            self.assertEqual(rounds.round_answer(None, 0, [], [0, 1])["end"]["xp"], xp)
        self.assertGreaterEqual(len(set(heard)), 13)                             # five conversations, and almost no question twice

    def test_input_reload_and_the_way_out(self):
        self.fails("no such company", rounds.round_start, "nope")
        self.fails("conversation is over", self.say)
        rounds.round_start("hummi")
        self.fails("no such story", rounds.round_answer, "nope", 60, [True] * 3, [])
        self.fails("no such story", rounds.round_answer, "pitch", 60, [True] * 3, [])
        self.fails("no such story", rounds.round_answer, None, 60, [True] * 9, [])
        self.say()
        self.assertEqual((rounds.experience()["round"]["at"], rounds.overview()["talk"]), (1, {"company": "Hummi"}))
        self.assertEqual(self.say(seconds=-5)["said"]["seconds"], 0)
        self.assertIsNone(rounds.round_stop()["round"])
        self.assertEqual((rounds.overview()["talk"], rounds.overview()["talks"]), (None, 0))
        rounds.round_start("hummi")
        s = game.load()
        s["live"]["talk"]["current"]["steps"][2] = ["story", "gone"]            # a question that doesn't exist anymore
        game.save(s)
        self.assertIsNone(rounds.experience()["round"])

    def test_the_first_question_knows_the_old_job(self):
        for b, _, said in E.BACKGROUNDS:
            rounds.background(b)
            rounds.round_start("hummi")
            q = self.say()["round"]["q"]
            self.assertTrue(q.startswith(said) and q.endswith("Why do you want to become a data engineer?"), q)


class ServerTest(RoundsCase):
    def post(self, path: str, body: dict, **headers) -> tuple[int, dict]:
        return request("POST", path, json.dumps(body).encode(), **{"content_type": "application/json", "origin": f"http://{HOST}", **headers})

    def test_the_own_page(self):
        self.assertEqual(len(request("GET", "/api/live")[1]["rounds"]["designs"]), 4)
        self.assertEqual(self.post("/api/design/sales/start", {})[1]["running"]["stage"], "ask")
        self.assertEqual(self.post("/api/design/sales/pick", {"what": "ask", "key": "0"})[1]["running"]["order"], [0])
        self.assertEqual(self.post("/api/design/sales/next", {})[1]["running"]["stage"], "tables")
        self.assertEqual(self.post("/api/design/sales/stop", {})[1]["running"], None)
        self.assertEqual(request("GET", "/api/design/nope")[0], 400)
        self.assertEqual(self.post("/api/experience/background", {"id": "qa"})[1]["background"], "qa")
        self.assertEqual(self.post("/api/experience/story/found", {"texts": E.ITEM["found"]["example"]})[1]["xp"], rounds.STORY_XP)
        self.assertEqual(self.post("/api/experience/round/start", {"company": "hummi"})[1]["kind"], "pitch")
        self.assertEqual(self.post("/api/experience/round/answer", {"story": None, "seconds": 60, "ticks": [True, True, False], "picks": []})[1]["said"]["good"], True)
        self.assertEqual(self.post("/api/experience/round/stop", {})[1]["round"], None)
        self.assertEqual(self.post("/api/experience/story/found", {"texts": {"action": 5}})[0], 422)

    def test_no_other_website_can_read_the_stories(self):
        rounds.write_story("found", E.ITEM["found"]["example"])
        self.assertEqual(request("GET", "/api/experience", host="evil.example:8765")[0], 403)
        self.assertEqual(request("GET", "/api/experience", sec_fetch_site="cross-site")[0], 403)
        for path in ("experience/story/found", "experience/round/start", "experience/background", "design/sales/start"):
            self.assertEqual(self.post(f"/api/{path}", {}, origin="https://evil.example")[0], 403, path)
        self.assertTrue(game.load()["live"]["talk"]["stories"]["found"]["texts"])


if __name__ == "__main__":
    unittest.main()
