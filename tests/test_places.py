"""Every question stands in the step that it's about, and the guide says where the questions really are."""
import re
import unittest

from datashift.content import MISSIONS
from datashift.content.places import ASKED

SPEAKS = re.compile(r"\banswer (?:the|every)[^.\n]*?\b(question|questions)\b(?! by| from Maya)", re.I)


def steps(mid: str) -> dict[int, str]:
    parts = re.split(r"^(?=## )", MISSIONS[mid].get("body", ""), flags=re.M)
    return {int(m[1]): p for p in parts if (m := re.match(r"## Step (\d+)\.", p))}


class PlacesTest(unittest.TestCase):
    def test_every_question_has_its_step(self):
        for mid, m in MISSIONS.items():
            asked, there = {q["id"] for q in m.get("questions", [])}, steps(mid)
            with self.subTest(mid):
                self.assertEqual(set(ASKED.get(mid, {})), asked if there else set())
                self.assertLessEqual(set(ASKED.get(mid, {}).values()), set(there))

    def test_nobody_is_sent_back(self):
        """A question in step 4 doesn't say "in step 4", and it never speaks about a step that's still to come."""
        for mid, places in ASKED.items():
            for q in MISSIONS[mid]["questions"]:
                said = " ".join([q["q"], q.get("nudge", ""), q["explain"], *q.get("options", [])])
                for n in map(int, re.findall(r"\bstep (\d+)", said, re.I)):
                    with self.subTest(mid, q=q["id"]):
                        self.assertLess(n, places[q["id"]], said)

    def test_a_question_uses_only_what_is_there(self):
        """1.P3 asked about `make_player` in step 1, and the player only writes this function in step 5."""
        for mid, places in ASKED.items():
            made = {}
            for n, text in sorted(steps(mid).items()):
                for name in re.findall(r"\bdef (\w+)\(", text):
                    made.setdefault(name, n)
            for q in MISSIONS[mid]["questions"]:
                said = " ".join([q["q"], q.get("nudge", ""), q["explain"], *map(str, q.get("options", []))])
                for name in made.keys() & set(re.findall(r"\b(\w+)\(", said)):
                    with self.subTest(mid, q=q["id"], name=name):
                        self.assertLessEqual(made[name], places[q["id"]])

    def test_the_guide_says_the_truth(self):
        """When a step says "answer the questions", they're there, and as many as it says."""
        for mid, places in ASKED.items():
            for n, text in steps(mid).items():
                here = sum(at == n for at in places.values())
                for m in SPEAKS.finditer(text):
                    if mid == "3.G" and "Step 4" in text[:12] and m.start() < 40:       # the title: Git asks this one
                        continue
                    with self.subTest(mid, step=n, said=m[0]):
                        self.assertTrue(here > 1 if m[1].lower() == "questions" else here == 1, f"{here} questions")
                with self.subTest(mid, step=n):
                    self.assertNotIn("**Questions**", text)
                    self.assertNotRegex(text, r"## Step \d+\. Questions? and checks")


if __name__ == "__main__":
    unittest.main()
