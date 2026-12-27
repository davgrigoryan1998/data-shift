"""Task 2.C: one program with classes for all game studios. The program is put together from the guide, so a guide that doesn't work fails here."""
import ast
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import textwrap
import unittest
from decimal import Decimal
from pathlib import Path
from unittest import mock

from tests import helpers
from tests.test_server import request
from datashift import studios, watch
from datashift.checks import level2_classes as check
from datashift.content import MISSIONS
from datashift.content.oncall import ONCALL
from datashift.paths import ROOT
from datashift.tools import studio_files

TASK = MISSIONS["2.C"]
GUIDE = TASK["body"]
ROUND, WHOLE, IMPORTS, FAMILY, MAIN, OWL_FEE = re.findall(r"^```python\n(.*?)^```", GUIDE, re.S | re.M)
R = 'r = Round("bk-1", Decimal("2.50"), Decimal("1.00"))\nprint(r)\n'
LANTERN = '''class PaperLantern(Studio):
    name = "Paper Lantern"
    share = Decimal("0.10")

    def rounds(self):
        with open(f"data/studios/paper_lantern_{self.month}.jsonl", encoding="utf-8") as file:
            for line in file:
                row = json.loads(line)
                yield Round(
                    round_id=row["id"],
                    stake=Decimal(row["stake"]),
                    win=Decimal(row["win"]),
                    cancelled=row["cancelled"],
                )
'''
COMET = '''class TinyComet(Studio):
    name = "Tiny Comet"
    share = Decimal("0.15")

    def rounds(self):
        with open(f"data/studios/tiny_comet_{self.month}.csv", newline="", encoding="utf-8") as file:
            for row in csv.DictReader(file, delimiter=";"):
                yield Round(
                    round_id=row["round"],
                    stake=Decimal(row["bet"].replace(",", ".")),
                    win=Decimal(row["payout"].replace(",", ".")),
                    cancelled=row["status"] == "VOID",
                )
'''
OWL = '''class OwlAndOak(Studio):
    name = "Owl & Oak"
    share = Decimal("0.08")

    def rounds(self):
        with open(f"data/studios/owl_and_oak_{self.month}.jsonl", encoding="utf-8") as file:
            for line in file:
                row = json.loads(line)
                yield Round(round_id=row["no"], stake=Decimal(row["paid_in"]) / 100, win=Decimal(row["paid_out"]) / 100,
                            cancelled=row["result"] == "refunded")
'''


def swap(text: str, *pairs: tuple[str, str]) -> str:
    for old, new in pairs:
        if old not in text:
            raise AssertionError(f"not there: {old}")
        text = text.replace(old, new, 1)
    return text


def step2() -> str:
    return swap(ROUND, (R, WHOLE + "print(r)\n"))


def step4() -> str:
    return IMPORTS + swap(ROUND, (R, "")) + FAMILY


def step5() -> str:
    return "import json\n" + swap(step4(), ('print(BlueKettle("2026-11").fee())\n', "\n\n".join((LANTERN, COMET, MAIN))))


def finished() -> str:
    """The guide, and the parts that the player writes."""
    return swap(step5(), ("def main():", OWL + "\n" + OWL_FEE + "\n\ndef main():"), ("TinyComet(month)]", "TinyComet(month), OwlAndOak(month)]"))


def script(text: str) -> None:
    (ROOT / check.SCRIPT).write_text(text, encoding="utf-8")


def run(*args: str) -> tuple[int, str]:
    """A command from the guide, like in the terminal."""
    repo = str(Path(__file__).parents[1])
    p = subprocess.run([sys.executable, "-X", "utf8", *args], capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=ROOT,
                       env={**os.environ, "DATASHIFT_ROOT": str(ROOT), "PYTHONPATH": repo, "PYTHONDONTWRITEBYTECODE": "1"})
    return p.returncode, p.stdout + p.stderr


def fixture(text: str = "", result: bool = True) -> None:
    helpers.fresh_root("pipelines", "data/lake")
    for key in studio_files.STUDIOS:
        studio_files.write(ROOT, key)
    if result:
        rows = [f"{studio_files.STUDIOS[k].name},2026-11,{m.fee}\n" for k, m in check.november().items()]
        (ROOT / check.RESULT).write_text("studio,month,fee\n" + "".join(rows), encoding="utf-8")
    if text:
        script(text)


class TheGuideTest(unittest.TestCase):
    def test_the_whole_way(self):
        """Step by step, with the outputs that the guide shows."""
        helpers.fresh_root("data/lake")
        self.assertEqual(run("-m", "datashift.tools.studio_files"), (0, re.search(r"^```\n(Writing the rounds.*?)```", GUIDE, re.S | re.M)[1]))
        old = {k: run(f"{studio_files.SCRIPTS}/{k}.py")[1].strip() for k in studio_files.OLD}
        self.assertEqual(old, {"blue_kettle": "Blue Kettle gets 1,698.06 euros", "paper_lantern": "Paper Lantern gets 1,311.49 euros", "tiny_comet": "Tiny Comet gets 2,541.01 euros"})
        self.assertIn(old["blue_kettle"], GUIDE)

        script(ROUND)
        code, said = run(check.SCRIPT)
        self.assertEqual((code, said.splitlines()[-1]), (1, "TypeError: Round.__init__() missing 1 required positional argument: 'cancelled'"))
        self.assertIn(said.splitlines()[-1], GUIDE)
        script(step2())
        self.assertIn(run(check.SCRIPT)[1].strip(), GUIDE)
        script(step4())
        self.assertEqual(run(check.SCRIPT), (0, "1290.44\n"))
        script(step5())
        self.assertEqual(run(check.SCRIPT), (0, "Blue Kettle: 1,290.44 euros\nPaper Lantern: 1,311.49 euros\nTiny Comet: 1,955.27 euros\n"))
        script(finished().replace(OWL_FEE, ""))
        self.assertIn("Owl & Oak: 243.60 euros\n", run(check.SCRIPT)[1])
        script(finished())
        self.assertIn("Owl & Oak: 500.00 euros\n", run(check.SCRIPT)[1])
        for text in ("1290.44", "1,311.49", "Owl & Oak: 243.60 euros", "Owl & Oak: 500.00 euros"):
            self.assertIn(text, GUIDE)

        items = check.studio_fees(None).items
        self.assertEqual([i["label"] for i in items if not i["ok"]], ["The old scripts are gone"])
        for k in studio_files.OLD:
            (ROOT / studio_files.SCRIPTS / f"{k}.py").unlink()
        before = {p: p.stat().st_mtime_ns for p in ROOT.rglob("*") if p.is_file()}
        rep = check.studio_fees(None)
        self.assertTrue(rep.passed, rep.items)
        self.assertEqual({p: p.stat().st_mtime_ns for p in ROOT.rglob("*") if p.is_file()}, before)      # the check changes nothing

    def test_the_numbers_of_the_story(self):
        months = check.november()
        more = {k: m.wrong - m.fee for k, m in months.items() if k in ("blue_kettle", "tiny_comet")}
        self.assertEqual([f"{x}" for x in more.values()], ["407.62", "585.74"])
        self.assertIn("€407.62", TASK["questions"][0]["options"][0])
        self.assertIn("€585.74", TASK["questions"][0]["options"][0])
        self.assertIn(f"€{sum(more.values())}", TASK["debrief"][0][1])
        self.assertEqual(months["owl_and_oak"].fee, Decimal("500"))

    def test_the_films(self):
        films = [watch.film(code) for _, code in watch.examples(GUIDE)]
        self.assertEqual([f[-1]["screen"] for f in films], ["120.0\n150.0\n", "50.0\n80.0\n"])
        says = [s["say"] for s in films[0]]
        self.assertTrue(any("`self` is `kettle`" in s for s in says) and any("`self` is `comet`" in s for s in says))
        self.assertIn("`lost * self.share` is `1000 * 0.15`. `return` sends `150.0` back to the line that called.", says)
        self.assertEqual(sum("has no `fee` of its own" in s["say"] for s in films[1]), 2)
        for f in films:
            self.assertLessEqual(len(f), 16)
            for s in f:
                self.assertTrue(s["say"].endswith(".") and s["values"], s)
                self.assertEqual(s["say"].count("`") % 2, 0, s["say"])

    def test_the_alert(self):
        """The list right under `class` really is the same one for both studios, and the answer repairs it."""
        alert = next(c for c in ONCALL if c["id"] == "oc-class-list")
        code = re.search(r"```python\n(.*?)```", alert["text"], re.S)[1]
        for text, both in ((code, True), (swap(code, ("    errors = []\n\n", ""), ("self.name = name\n", "self.name = name\n        self.errors = []\n")), False)):
            names = {}
            exec(text, names)
            self.assertEqual(names["comet"].errors, ["line 17"] if both else [])
        self.assertIn("self.errors = []", alert["explain"])

    def test_same_files_for_everybody(self):
        helpers.fresh_root()
        for key in studio_files.STUDIOS:
            studio_files.write(ROOT, key)
        whole = b"".join((ROOT / studio_files.path(k)).read_bytes() for k in studio_files.STUDIOS)
        self.assertEqual(hashlib.sha256(whole).hexdigest()[:16], "df535d52f373fc23")
        self.assertIn("data/", (Path(__file__).parents[1] / ".gitignore").read_text(encoding="utf-8").splitlines())       # 4 MB that nobody should commit


class FilmTest(unittest.TestCase):
    """Classes in "Watch it run"."""

    def test_objects(self):
        code = "class Box:\n    def __init__(self, n):\n        self.n = n\n\na = Box(3)\nb = a\n"
        steps = watch.film(code)
        self.assertEqual(steps[2]["part"], "n")
        self.assertEqual(steps[2]["values"][1]["where"], "Box.__init__")
        self.assertEqual(dict(steps[-1]["values"][0]["names"]), {"a": {"obj": "Box", "fields": [["n", {"v": "3"}]]}, "b": {"obj": "Box", "fields": [["n", {"v": "3"}]], "same": "a"}})
        json.dumps(steps)

    def test_super(self):
        code = textwrap.dedent('''\
            class Studio:
                def fee(self):
                    return 40

            class Owl(Studio):
                def fee(self):
                    return max(super().fee(), 500)

            owl = Owl()
            print(owl.fee())
            ''')
        steps = watch.film(code)
        says = [s["say"] for s in steps]
        self.assertIn("Python learns what an `Owl` is. It's a child of `Studio`, so it can do everything that a `Studio` can.", says)
        self.assertIn("`super()` means the parent. So Python jumps into the `fee` of `Studio`. `self` stays the same object.", says)
        self.assertEqual(next(s for s in steps if "`super()`" in s["say"])["values"][-1]["where"], "Studio.fee")
        self.assertEqual(steps[-1]["screen"], "500\n")


class CheckTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture()

    def wrong(self, *pairs: tuple[str, str], text: str = "") -> dict[str, str]:
        script(text or swap(finished(), *pairs))
        return {i["label"]: i["detail"] for i in check.studio_fees(None).items if not i["ok"]}

    def one(self, label: str, says: str, *pairs: tuple[str, str], text: str = "") -> None:
        """This change makes exactly one line red, and the line says this."""
        got = self.wrong(*pairs, text=text)
        with self.subTest(says):
            self.assertEqual([k for k in got if label not in k], [], got)
            self.assertIn(says, " ".join(got.values()))

    def test_ready(self):
        self.assertEqual(self.wrong(), {})
        self.assertEqual(self.wrong(("    cancelled: bool\n", "    cancelled: bool\n    game: str = ''\n")), {})          # more than the guide asks for
        self.assertEqual(self.wrong(("@dataclass\n", "@dataclass(frozen=True)\n")), {})

    def test_not_ready(self):
        self.assertEqual(len(self.wrong(text="x = 1\n")), 2)
        self.assertIn("step 4", self.wrong(text=swap(ROUND, (R, "")))["`Studio` works out the fee"])
        got = self.wrong(text=step4())
        self.assertEqual([k.split("`")[1] for k in got if "reads its file" in k], ["PaperLantern", "TinyComet", "OwlAndOak"])
        got = self.wrong(("class TinyComet(Studio):", "class TinyComet(Studio)"))
        self.assertEqual(list(got), ["Another program can use your classes"])

    def test_the_form(self):
        self.one("Another program", "your whole program ran", ('if __name__ == "__main__":\n    main()', "main()"))
        self.one("Nobody can make", "nobody complained", ("    cancelled: bool\n", "    cancelled: bool = False\n"))
        got = self.wrong(("@dataclass\n", ""))
        self.assertIn("Is `@dataclass` above", got["Nobody can make a `Round` without `cancelled`"])

    def test_the_parent(self):
        label = "`Studio` works out"
        self.one(label, "one cancelled round", ("            if not r.cancelled:\n                lost +=", "            if True:\n                lost +="))
        self.one(label, "Round it to two digits", ("return round(lost * self.share, 2)", "return lost * self.share"))
        self.one(label, "says 1.21", ("lost * self.share", 'lost * Decimal("0.12")'))
        self.one(label, "says 500.00", ("return round(lost * self.share, 2)", 'return max(round(lost * self.share, 2), Decimal("500.00"))'))
        self.one(label, "the method `fee` of `Studio` has no `self`", ("def fee(self) -> Decimal:", "def fee() -> Decimal:"))
        self.one(label, "gives back nothing", ("return round(lost * self.share, 2)", "round(lost * self.share, 2)"))

    def test_the_children(self):
        self.one("TinyComet", "Look for `VOID`", ('"VOID"', '"void"'))
        self.one("TinyComet", "but it's `'OK'`", ('row["status"] == "VOID"', 'row["status"]'))
        self.one("TinyComet", "isn't a child", ("class TinyComet(Studio):\n", "class TinyComet:\n    def __init__(self, month):\n        self.month = month\n"))
        self.one("TinyComet", "It has no name of its own", ('    name = "Tiny Comet"\n', ""))
        self.one("TinyComet", "It should be `Decimal(\"0.15\")`", ('Decimal("0.15")', 'Decimal("0.12")'))
        self.one("PaperLantern", "still read the file of November", ("paper_lantern_{self.month}", "paper_lantern_2026-11"))
        self.one("PaperLantern", "that rule belongs into `Studio`", ("                row = json.loads(line)\n", "                row = json.loads(line)\n                if row['cancelled']:\n                    continue\n"))
        self.one("PaperLantern", "100 times too small", ('Decimal(row["stake"])', 'Decimal(row["stake"]) / 100'))
        self.one("PaperLantern", "is a `str`, and not a `Decimal`", ('stake=Decimal(row["stake"])', 'stake=row["stake"]'))
        self.one("PaperLantern", "gives back only the first round", (LANTERN, LANTERN.replace("yield", "return")))
        self.one("PaperLantern", "gives back nothing", (LANTERN, LANTERN.replace("yield Round", "Round")))

    def test_every_rule_in_one_place(self):
        fee = FAMILY[FAMILY.index("    def fee"):FAMILY.index("class BlueKettle")].rstrip() + "\n"
        self.one("one place", "`TinyComet` has a `fee` of its own", (COMET, COMET + "\n" + fee))
        self.one("one place", "without the parent", ("max(super().fee()", "max(round(sum(r.stake - r.win for r in self.rounds() if not r.cancelled) * self.share, 2)"))
        self.one("at least 500", "at least 500 euros a month", (OWL_FEE, ""))
        self.one("at least 500", "takes the smaller number", ("return max(", "return min("))

    def test_the_result(self):
        script(finished())
        path, right = ROOT / check.RESULT, (ROOT / check.RESULT).read_text(encoding="utf-8")
        try:
            for text, says in ((right.replace("1290.44", "1698.06"), "with the cancelled rounds"), (right.replace(",500", ",243.60"), "less than the contract says"),
                               (right.replace("Tiny Comet,2026-11,1955.27\n", ""), "no row for `Tiny Comet`"), (right.replace("fee", "euros", 1), "Its first line should be"),
                               (right + "Tiny Comet,2026-11,1955.27\n", "is there twice"), (right.replace("2026-11", "2026-12"), "The month of"), ("", "Its first line should be"),
                               (right.replace("1290.44", ""), "and not nothing"), (right.replace("Owl & Oak", "Owl"), "no studio with the name `Owl`")):
                path.write_text(text, encoding="utf-8")
                self.assertIn(says, check._result(path))
            path.write_text(right.replace("1290.44", "1290.440"), encoding="utf-8")
            self.assertEqual(check._result(path), "")
            path.unlink()
            self.assertIn("step 5", check._result(path))
        finally:
            path.write_text(right, encoding="utf-8")


class PictureTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("pipelines")

    def test_the_family(self):
        self.assertEqual(studios.family(), {"classes": {}, "error": None})
        script(finished())
        got = studios.family()["classes"]
        self.assertEqual(list(got), ["Round", "Studio", *studios.CHILDREN])
        self.assertEqual([k for k, _ in got["Round"]["fields"]], list(studios.FIELDS))
        self.assertTrue(got["Round"]["data"])
        self.assertEqual(got["Studio"]["methods"], ["__init__", "rounds", "fee"])
        self.assertEqual(got["Studio"]["calls"]["fee"], ["rounds"])
        self.assertEqual({k: (got[k]["parent"], got[k]["methods"], got[k]["asks_parent"], got[k]["values"]["share"]) for k in studios.CHILDREN},
                         {"BlueKettle": ("Studio", ["rounds"], [], "0.12"), "PaperLantern": ("Studio", ["rounds"], [], "0.10"), "TinyComet": ("Studio", ["rounds"], [], "0.15"),
                          "OwlAndOak": ("Studio", ["rounds", "fee"], ["fee"], "0.08")})

    def test_a_file_that_nobody_can_read(self):
        script("class Round:\n    stake = (\n")
        self.assertIn("line 2", studios.family()["error"])
        (ROOT / check.SCRIPT).write_bytes(b"\xff\xfe\x00c")
        self.assertIn("UTF-8", studios.family()["error"])
        for text in ("", "x = 1", "class Round: ...", "class Round(a.b, metaclass=C):\n    x: int\n    def f(): super().f()", "@a.dataclass(frozen=True)\nclass Round:\n    stake: 'Decimal' = 1"):
            script(text)
            json.dumps(studios.family())

    def test_it_never_runs_the_file(self):
        script("open('ran.txt', 'w')\nclass Studio:\n    x = open('ran.txt', 'w')\n")
        studios.family()
        self.assertFalse((ROOT / "ran.txt").exists() or Path("ran.txt").exists())

    def test_the_stripes(self):
        rows = json.loads(re.search(r"```copies\n(.*?)\n```", GUIDE, re.S)[1])
        self.assertEqual(rows, studios.stripes())
        for n, text in enumerate(studio_files.OLD.values()):         # every line of every script is there, in its order
            self.assertEqual([r[n]["text"] for r in rows if r[n]["kind"] not in ("gap", "hole")], text.rstrip("\n").split("\n"))
            ast.parse(text)
        self.assertEqual([[c["kind"] for c in r] for r in rows if any(c["kind"] == "fix" for c in r)], [["hole", "fix", "hole"]] * 2)

    def test_the_page_gets_it(self):
        from datashift import game
        with mock.patch.object(game, "_require_open"):
            self.assertEqual(request("GET", "/api/missions/2.C/family"), (200, {"classes": {}, "error": None}))
            self.assertEqual(request("GET", "/api/missions/2.P/family")[0], 400)
        self.assertEqual(request("GET", "/api/missions/2.C/family")[0], 400)        # still locked


if __name__ == "__main__":
    unittest.main()
