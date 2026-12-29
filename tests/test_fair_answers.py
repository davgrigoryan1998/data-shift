"""The multiple-choice questions can't be won by looking at the length of the answers."""
import re
import unittest

from datashift.content import MISSIONS
from datashift.content.oncall import ONCALL


def questions() -> list[tuple[str, dict]]:
    """Every question with one right answer to choose: quizzes, questions of the tasks, review cards and alerts."""
    found = [(f"{mid} {q['id']}", q) for mid, m in MISSIONS.items()
             for part in ("quiz", "questions", "review") for q in m.get(part) or [] if "options" in q and isinstance(q["answer"], int)]
    return found + [(f"alert {q['id']}", q) for q in ONCALL]


def lengths(q: dict) -> tuple[int, list[int]]:
    """The length of the right answer, and the lengths of the others."""
    sizes = [len(re.sub(r"[`*]", "", o)) for o in q["options"]]
    return sizes.pop(q["answer"]), sizes


class FairAnswersTest(unittest.TestCase):
    def test_the_length_does_not_give_the_answer_away(self):
        """With four answers, a guess is right in a quarter of the questions. "Take the longest" must not be much better, and "take the shortest" neither."""
        everything = questions()
        self.assertGreater(len(everything), 500)
        for name, wins in (("longest", lambda good, others: good > max(others)), ("shortest", lambda good, others: good < min(others))):
            share = sum(wins(*lengths(q)) for _, q in everything) / len(everything)
            self.assertLess(share, 0.33, f"The right answer is the {name} one in {share:.0%} of the questions")

    def test_the_right_answer_does_not_stand_out(self):
        """A right answer that's a lot longer than all of the others is easy to see."""
        clear = [where for where, q in questions() for good, others in [lengths(q)] if good > max(others) * 1.25 and good - max(others) > 8]
        self.assertLess(len(clear), 15, clear)

    def test_the_answers_are_complete(self):
        for where, q in questions():
            with self.subTest(where):
                self.assertEqual(len(set(q["options"])), len(q["options"]), "two answers are the same")
                self.assertTrue(all(o.strip() == o and o for o in q["options"]))
                self.assertIn(q["answer"], range(len(q["options"])))


if __name__ == "__main__":
    unittest.main()
