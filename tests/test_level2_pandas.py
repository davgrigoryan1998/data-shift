"""Task 2.D: Support's report with pandas. The script is put together from the guide, so a guide that doesn't work fails here.
These tests need pandas (`python -m pip install -r requirements.txt`). Without it, only the ones that don't use it run."""
import hashlib
import json
import os
import re
import subprocess
import sys
import unittest
from decimal import Decimal
from importlib.util import find_spec
from pathlib import Path
from unittest import mock

from tests import helpers
from tests.test_level4_events import swap
from tests.test_server import request
from datashift import frames, pasted, pyerrors
from datashift.checks import level2_pandas as check
from datashift.content import MISSIONS
from datashift.content.market import SKILL
from datashift.content.oncall import ONCALL
from datashift.paths import ROOT
from datashift.tools import support_files as files

TASK = MISSIONS["2.D"]
GUIDE = TASK["body"]
PRIYA, FIRST, SAFE, SMALL, TOTAL, MERGE, LOOK, NEWEST, REPORT, STOP, SQL = re.findall(r"^```python\n(.*?)^```", GUIDE, re.S | re.M)
READ = 'players = pd.read_csv("data/support/players.csv", sep=";", dtype=str, keep_default_na=False)\n'
UNKNOWN = 'both["country"] = both["country"].fillna("unknown")\n'
SUM = 'print(round(credits["amount"].sum(), 2), total)\n'
COMPARE = 'print(round(report["amount"].sum(), 2), total)\n'
ONCE = "credits = credits.drop_duplicates()\n"
needs_pandas = unittest.skipUnless(find_spec("pandas"), "pandas isn't installed")


def step3() -> str:
    return "import pandas as pd\n\n" + SAFE


def step4() -> str:
    return swap(step3(), ('print(round(credits["amount"].sum(), 2))\n', TOTAL + ONCE + SUM))


def step5(newest: str = NEWEST) -> str:
    return step4() + "\n" + READ + newest + MERGE


def step6(unknown: str = "") -> str:
    return step5() + unknown + REPORT


def finished() -> str:
    """The guide, and the lines that the player writes."""
    return swap(step6(UNKNOWN), (COMPARE, STOP))


def script(text: str) -> None:
    (ROOT / frames.SCRIPT).write_text(text, encoding="utf-8")


def run(*args: str) -> tuple[int, str]:
    """A command from the guide, like in the terminal."""
    p = subprocess.run([sys.executable, "-X", "utf8", *args], capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=ROOT,
                       env={**os.environ, "DATASHIFT_ROOT": str(ROOT), "PYTHONPATH": os.pathsep.join([str(helpers.REPO), os.environ.get("PYTHONPATH", "")]), "PYTHONDONTWRITEBYTECODE": "1"})
    return p.returncode, p.stdout + p.stderr


def fixture(text: str = "") -> None:
    helpers.fresh_root("pipelines", "data/lake")
    files.write(ROOT, files.make())
    rows = [f"{k},{n},{money}\n" for k, (n, money) in files.report(files.make()).items()]
    (ROOT / check.RESULT).write_text("country,credits,amount\n" + "".join(rows), encoding="utf-8")
    if text:
        script(text)


@needs_pandas
class GuideTest(unittest.TestCase):
    def test_the_whole_way(self):
        """Step by step, with the outputs that the guide shows."""
        helpers.fresh_root("data/lake")
        self.assertEqual(run("-m", "datashift.tools.support_files"), (0, re.search(r"^```\n(Writing Support.*?)```", GUIDE, re.S | re.M)[1]))
        for line in PRIYA.splitlines():
            self.assertIn(line, files.OLD)
        said = run(files.PRIYA)[1]
        self.assertEqual(said.splitlines()[-1], "All together: 20685.14")
        self.assertIn(said.splitlines()[-1], GUIDE)
        self.assertEqual(len(re.findall(r"^[A-Z]{2} ", said, re.M)), 8)
        self.assertTrue((ROOT / files.CREDITS).read_text(encoding="utf-8").rstrip().endswith(";20.675,14"))

        script(FIRST)
        said = run(frames.SCRIPT)[1]
        self.assertIn("12,5012,505,00\n", said)
        if "str\n" in said:             # pandas 3. Older ones say `object`
            self.assertIn(f"```\n{said}```", GUIDE)
        script(step3())
        self.assertEqual(run(frames.SCRIPT), (0, "42033.27\n"))
        script(step4())
        self.assertEqual(run(frames.SCRIPT), (0, "20675.14 20675.14\n"))

        script(step5(""))
        code, said = run(frames.SCRIPT)
        self.assertEqual(code, 1)
        self.assertIn(re.search(r"^pandas\.errors\.MergeError.*$", GUIDE, re.M)[0], said)
        script(step5(LOOK))
        self.assertIn(re.search(r"^```\n( +player country +since\n.*?)```", GUIDE, re.S | re.M)[1], run(frames.SCRIPT)[1])
        script(step5())
        self.assertEqual(run(frames.SCRIPT)[0], 0)

        script(step6())
        said = run(frames.SCRIPT)[1]
        self.assertTrue(said.endswith("\n20090.14 20675.14\n"), said)
        self.assertIn("20090.14 20675.14", GUIDE)
        self.assertEqual(len(re.findall(r"^\d+ +[A-Z]{2} ", said, re.M)), 9)
        script(step6(UNKNOWN))
        self.assertTrue(run(frames.SCRIPT)[1].endswith("\n20675.14 20675.14\n"))
        script(finished())
        self.assertEqual(run(frames.SCRIPT)[0], 0)

        before = {p: p.stat().st_mtime_ns for p in ROOT.rglob("*") if p.is_file()}
        rep = check.goodwill(None)
        self.assertTrue(rep.passed, rep.items)
        self.assertEqual({p: p.stat().st_mtime_ns for p in ROOT.rglob("*") if p.is_file()}, before)      # the check changes nothing

        script(finished() + SQL)
        code, said = run(frames.SCRIPT)
        rows = {k: (int(n), Decimal(money).quantize(Decimal("0.01"))) for k, n, money in re.findall(r"│ (\w+) +│ +(\d+) │ +([\d.]+) │", said)}
        self.assertEqual((code, rows), (0, files.report(files.make())))
        self.assertTrue(check.goodwill(None).passed)

    def test_the_small_example(self):
        names = {}
        out = []
        exec("import pandas as pd\nbets = pd.DataFrame({'player': ['anna', 'ben', 'anna'], 'stake': [5.0, 20.0, 2.5]})\n" + SMALL, {**names, "print": lambda x: out.append(str(x))})
        self.assertIn("```\n" + "\n".join(out) + "\n```", GUIDE)

    def test_the_alert_and_the_article(self):
        """Two brackets change nothing, and `.loc` does. With an older pandas, only the sentence about the warning would be different."""
        import pandas as pd
        alert = next(c for c in ONCALL if c["id"] == "oc-pandas-copy")
        right = re.search(r"`(bets\.loc\[.*?= 0)`", alert["explain"])[1]
        self.assertIn('bets[bets["player"] == "test"]["stake"] = 0', alert["text"])
        for line, left in ((right, 5.0), ('bets[bets["player"] == "test"]["stake"] = 0', 12.0)):
            bets = pd.DataFrame({"player": ["test", "anna"], "stake": [7.0, 5.0]})
            with mock.patch("warnings.warn"):
                exec(line, {"bets": bets})
            self.assertEqual(bets["stake"].sum(), left)
        a, b = pd.DataFrame({"k": [None, "x"], "n": [1, 2]}), pd.DataFrame({"k": [None, "x"], "m": [3, 4]})         # the surprise in the second question
        self.assertEqual(len(a.merge(b, on="k")), 2)


class NumbersTest(unittest.TestCase):
    def test_the_numbers_of_the_story(self):
        w = files.make()
        real, known = files.report(w), [c for c in [*w.credits, *w.again] if c.player in w.homes]
        namibia = lambda c: w.homes[c.player][0][0] == "NA"            # noqa: E731 - nobody has moved to or from Namibia
        self.assertFalse(any(len(h) > 1 and "NA" in (x for x, _ in h) for h in w.homes.values()))
        twice = sum(c.amount for c in w.again) + sum(c.amount for c in known if len(w.homes[c.player]) == 2)
        missing = sum(c.amount for c in [*w.credits, *w.again] if c.player not in w.homes) + sum(c.amount for c in known if namibia(c))
        self.assertEqual((w.total, twice, missing), (Decimal("20675.14"), Decimal("1667.99"), Decimal("1657.99")))
        self.assertEqual(w.total + twice - missing, Decimal("20685.14"))
        for text in ("€1,667.99", "€1,657.99", "€585.00", "39 credits"):
            self.assertIn(text, GUIDE)
        self.assertEqual(real[files.UNKNOWN], (39, Decimal("585.00")))
        self.assertIn(f"€{real['NA'][1]}", TASK["debrief"][0][1])
        self.assertEqual((len(w.credits), len(w.again), len(real)), (1180, 44, 10))

    def test_same_files_for_everybody(self):
        helpers.fresh_root()
        files.write(ROOT, files.make())
        whole = b"".join((ROOT / f).read_bytes() for f in (files.CREDITS, files.PLAYERS))
        self.assertEqual(hashlib.sha256(whole).hexdigest()[:16], "7217094f52034a72")

    def test_every_mistake_has_its_own_numbers(self):
        w = files.make(**check.OTHER)
        self.assertEqual(check.which(w, files.report(w)), set())
        for one in check.MISTAKES:
            self.assertEqual(check.which(w, check.with_mistakes(w, {one})), {"lost"} if one == "inner" else {one})         # alone, these two have the same numbers
        self.assertEqual(check.which(w, check.with_mistakes(w, {"again", "na", "twice", "inner"})), {"again", "na", "twice", "inner"})
        self.assertIsNone(check.which(w, {"MT": (1, Decimal("5"))}))

    def test_the_form_of_the_file(self):
        for text, says in (("", "empty"), (",country,credits,amount\n0,MT,1,5\n", "index=False"), ("country,amount\nMT,5\n", "should be `country,credits,amount`"),
                           ("country,credits,amount\nMT,1.5,5\n", "a whole number"), ("country,credits,amount\nMT,1,5\nMT,2,5\n", "there twice"), ("country,credits,amount\nMT,1,5.00000001\n", "Round it")):
            self.assertIn(says, check.read(text)[1])
        self.assertEqual(check.read("country,credits,amount\nNA,3.0,7.5\n"), ({"NA": (3, Decimal("7.5"))}, ""))

    def test_without_pandas(self):
        """The game itself starts without it, and says how to get it."""
        fixture(finished())
        with mock.patch.object(frames, "ready", return_value=False):
            rep = check.goodwill(None)
            self.assertEqual([i["label"] for i in rep.items if not i["ok"]], ["pandas is installed"])
            self.assertIn("pip install -r requirements.txt", frames.picture()["missing"])
        self.assertIn("\npandas", (helpers.REPO / "requirements.txt").read_text(encoding="utf-8"))
        code = "import sys; sys.modules['pandas'] = None; import datashift.game, datashift.server"
        self.assertEqual(subprocess.run([sys.executable, "-c", code], cwd=helpers.REPO, timeout=60).returncode, 0)

    def test_the_job_ads_know_it(self):
        self.assertEqual(SKILL["pandas"]["tasks"], ["2.D"])
        self.assertNotIn("tasks", SKILL["polars"])


@needs_pandas
class CheckTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture()

    def one(self, label: str, says: str, *pairs: tuple[str, str], stops: bool = False) -> None:
        """This change makes this line red, and it says this. `stops`: the script has no check of its own."""
        text = swap(finished(), *pairs)
        script(text.replace(STOP, STOP.splitlines(True)[-1]) if stops else text)
        got = {i["label"]: i["detail"] for i in check.goodwill(None).items if not i["ok"]}
        with self.subTest(says):
            self.assertEqual(sorted(k.split(":")[0] for k in got if label not in k), ["If the total isn't right, there's no report"] if stops else [], got)
            self.assertIn(says, next((v for k, v in got.items() if label in k), ""), got)

    def test_what_counts_twice(self):
        self.one("counts once", "repeated rows", (ONCE, ""), stops=True)
        self.one("counts once", "The row `TOTAL`", ('credits = credits[credits["credit"] != "TOTAL"]\n', ""), stops=True)
        self.one("another month", "repeated rows are still in there", (ONCE, ""))
        self.one("one country", "in the table twice", (NEWEST, ""), (', validate="many_to_one"', ""), stops=True)

    def test_countries(self):
        self.one("Namibia", "in the row `unknown`", (READ, READ.replace(", keep_default_na=False", "")))
        self.one("one country", "in their old country", ('keep="last"', 'keep="first"'))
        self.one("one country", "Sort by `since` first", ('.sort_values("since")', ""))

    def test_what_gets_lost(self):
        self.one("without a country", "need a name before the `groupby`", (UNKNOWN, ""), stops=True)
        self.one("without a country", '`merge` needs `how="left"`', (', how="left"', ""), stops=True)
        self.one("without a country", "Call it `unknown`", ('"unknown"', '"nobody"'))

    def test_the_own_check(self):
        self.one("If the total", "only after it had written", (STOP, STOP.splitlines(True)[-1] + "".join(STOP.splitlines(True)[:-1])))
        self.one("If the total", "wrote a report anyway", ("!= total", "!= round(credits['amount'].sum(), 2)"))

    def test_errors(self):
        self.one("another month", "MergeError", (NEWEST, ""))
        self.one("another month", "It ends without an error, but it doesn't write", ("goodwill_by_country.csv", "goodwill.csv"))
        self.one("another month", "index=False", (", index=False", ""))
        self.one("another month", "It should be `country,credits,amount`", ("credits=(", "n=("))

    def test_the_result(self):
        script(finished())
        path = ROOT / check.RESULT
        right = path.read_text(encoding="utf-8")
        try:
            for text, says in ((right.replace("585.00", "580.00"), "should have 585.00 euros, and not 580.00"), (re.sub("NA,.*\n", "", right), "no row for `NA`"), (right + "XX,1,5\n", "`XX` that shouldn't be there")):
                path.write_text(text, encoding="utf-8")
                got = [i for i in check.goodwill(None).items if not i["ok"]]
                self.assertEqual(len(got), 1)
                self.assertIn(says, got[0]["detail"])
            path.unlink()
            self.assertIn("isn't there yet", next(i["detail"] for i in check.goodwill(None).items if not i["ok"]))
        finally:
            path.write_text(right, encoding="utf-8")


@needs_pandas
class PictureTest(unittest.TestCase):
    def setUp(self):
        fixture()

    def steps(self, text: str) -> list[dict]:
        script(text)
        return frames.picture()["own"]["steps"]

    def test_priyas_script(self):
        got = frames.picture()
        self.assertIsNone(got["own"])
        self.assertEqual(got["total"], 20675.14)
        steps = got["priya"]["steps"]
        self.assertEqual([(s["line"], s["name"], s["rows"], s["money"], s["bad"]) for s in steps],
                         [(3, "credits", 1225, 42033.27, True), (4, "players", 901, None, True), (5, "both", 1244, 21748.13, True), (6, "report", 8, 20685.14, True)])
        for s, says in zip(steps, ("`098119` is now `98119.0`", "for Namibia", "39 credits are lost", "€1,062.99 have disappeared")):
            self.assertIn(says, s["say"])
        for says in ("are here twice, too", "44 repeated rows are still"):
            self.assertIn(says, steps[2]["say"])
        self.assertIn("€10.00 more than Support says", steps[3]["say"])
        json.dumps(got)

    def test_the_finished_script(self):
        steps = self.steps(finished())
        self.assertFalse([s for s in steps if s["bad"]])
        self.assertIn("exactly Support's total", steps[-1]["say"])
        self.assertEqual([s["money"] for s in steps], ["text", 42033.27, 21358.13, 20675.14, None, None, 20675.14, 20675.14, 20675.14])
        self.assertTrue(any("44 repeated rows are gone" in s["say"] for s in steps) and any("41 old homes are gone" in s["say"] for s in steps))
        wrapped = finished().split("\n", 2)
        inside = "\n".join("    " + line if line else line for line in wrapped[2].splitlines())
        again = self.steps(f"{wrapped[0]}\n\n\ndef main():\n{inside}\n\n\nif __name__ == \"__main__\":\n    main()\n")
        self.assertEqual([(s["name"], s["say"]) for s in again], [(s["name"], s["say"]) for s in steps])          # it also looks into functions

    def test_problems(self):
        for pairs, says in (([(', sep=";", dtype=str, keep_default_na=False)\ncredits["amount"]', ')\ncredits["amount"]')], "only one column"), ([(READ, READ.replace(", keep_default_na=False", ""))], "for Namibia"),
                            ([('credits = credits[credits["credit"] != "TOTAL"]\n', "")], "`TOTAL` is still in there"), ([(UNKNOWN, "")], "€585.00 have disappeared")):
            bad = [s["say"] for s in self.steps(swap(finished(), *pairs)) if s["bad"]]
            self.assertTrue(any(says in b for b in bad), (says, bad))

    def test_scripts_that_stop(self):
        for text, end, says in (("import pandas as pd\nx = (\n", "error", "nothing closes it"), (step5(""), "error", "`validate` has done its job"), ("import sys\nsys.exit(3)\n", "exit", "`exit()`"), ("while True:\n    pass\n", "long", "didn't come to an end")):
            script(text)
            with mock.patch.object(frames, "SECONDS", 3 if end == "long" else 30):
                got = frames.picture()["own"]
            self.assertEqual(got["end"], end)
            self.assertIn(says, got["why"])
        self.assertTrue(self.steps(swap(finished(), (ONCE, ""))) and frames.picture()["own"]["own_stop"])

    def test_it_only_runs_again_after_a_change(self):
        script(finished())
        frames.picture()
        with mock.patch.object(frames, "follow", side_effect=AssertionError("it ran again")):
            frames.picture()
        self.assertFalse([p for p in (ROOT / "data/lake").iterdir() if p.name != "goodwill_by_country.csv"])
        script("import pandas as pd\nopen('data/lake/new.txt', 'w').write('x')\n")
        self.assertEqual(frames.picture()["own"]["steps"], [])
        self.assertFalse((ROOT / "data/lake/new.txt").exists())         # it works on copies

    def test_the_page_gets_it(self):
        from datashift import game
        with mock.patch.object(game, "_require_open"):
            self.assertEqual(request("POST", "/api/missions/2.D/frames")[1]["total"], 20675.14)
            self.assertEqual(request("POST", "/api/missions/2.C/frames")[0], 400)
            self.assertEqual(request("GET", "/api/missions/2.D/frames")[0], 404)       # it runs the player's code
            self.assertEqual(request("POST", "/api/missions/2.D/frames", sec_fetch_site="cross-site")[0], 403)
            for f in (files.CREDITS, files.PLAYERS):
                (ROOT / f).unlink()
            self.assertIn("step 1", request("POST", "/api/missions/2.D/frames")[1]["missing"])


# (what to change in the finished script, the start of Python's message, what the explanation says, what the repair says)
MISTAKES = [
    ([(SUM, 'print(credits["Amount"])\n')], "KeyError: 'Amount'", "`credits` has no column `Amount`", "Do you mean `amount`? Capital letters count"),
    ([(SUM, 'print(credits["cost"])\n')], "KeyError: 'cost'", "It has `credit`, `date`, `player`, `reason` and `amount`", "another table"),
    ([(', sep=";", dtype=str, keep_default_na=False)\ncredits["amount"]', ')\ncredits["amount"]')], "KeyError: 'amount'", "has only one column", 'sep=";"'),
    ([(SUM, 'print(credits["credit", "amount"])\n')], "KeyError: ('credit', 'amount')", "two pairs of brackets", '`[["credit", "amount"]]`'),
    ([('groupby("country")', 'groupby("cuntry")')], "KeyError: 'cuntry'", "`both` has no column `cuntry`", "`country`"),
    ([('amount=("amount", "sum")', 'amount=("amuont", "sum")')], "KeyError: \"Label(s) ['amuont']", "no column `amuont`", "`amount`"),
    ([('sort_values("since")', 'sort_values("sinc")')], "KeyError: 'sinc'", "`players` has no column `sinc`", "`since`"),
    ([(SUM, 'credits = credits.drop("reason")\n')], "KeyError: \"['reason'] not found in axis\"", "looks for a **row**", '`.drop(columns="reason")`'),
    ([(SUM, "print(credits.amonut)\n")], "AttributeError: 'DataFrame' object has no attribute 'amonut'", "no column `amonut`", '`credits["amount"]`'),
    ([(SUM, "credits = credits.append(credits)\n")], "AttributeError: 'DataFrame' object has no attribute 'append'", "no `.append`", "`pd.concat([a, b])`"),
    ([(SUM, 'credits["amount"] = credits["amount"].str.replace(",", ".")\n')], "AttributeError: Can only use .str accessor", "has numbers in it", "`dtype=str`"),
    ([(SUM, 'print(credits[(credits["amount"] > 5) and (credits["reason"] == "long wait")])\n')], "ValueError: The truth value of a Series", "`and` wants a single one", "it's called `&`"),
    ([(SUM, 'print(credits[not credits["amount"] > 5])\n')], "ValueError: The truth value of a Series", "`not` wants a single one", "it's called `~`"),
    ([(SUM, 'if credits["amount"] > 5:\n    print("big")\n')], "ValueError: The truth value of a Series", "an `if` needs a single one", "`.any()`"),
    ([(SUM, 'print(credits[credits["amount"] > 5 & credits["reason"] == "long wait"])\n')], "TypeError: ", "Python reads `&` and `|` before", "round brackets"),
    ([('.str.replace(".", "").str.replace(",", ".")', "")], "ValueError: could not convert string to float: '12,50'", "a comma for the cents", '`.str.replace(",", ".")`'),
    ([('.str.replace(".", "")', "")], "ValueError: could not convert string to float: '20.675.14'", "two points", "First take out the points"),
    ([('.str.replace(".", "").str.replace(",", ".")', '.replace(",", ".")')], "ValueError: could not convert string to float: '12,50'", "Without `.str`", '`.str.replace(",", ".")`'),
    ([(".astype(float)", ""), ("total = ", 'credits["amount"] = credits["amount"] * 2 + 1\ntotal = ')], "TypeError: ", "still text", "`.astype(float)`"),
    ([(SUM, 'print(credits["reason"] > 5)\n')], "TypeError: Invalid comparison", "still text", "`print(table.dtypes)`"),
    ([(SUM, 'print(credits["amount"].where(credits["amount"] > 10).astype(int))\n')], "pandas.errors.IntCastingNaNError", "a whole number can't be empty", "`.fillna(0)`"),
    ([('"TOTAL", "amount"].item()', '"Total", "amount"].item()')], "ValueError: can only convert an array of size 1", "there isn't exactly one", "the condition doesn't fit"),
    ([(NEWEST, "")], "pandas.errors.MergeError", "in `players`, some values of `player`", '`players[players["player"].duplicated(keep=False)]`'),
    ([(NEWEST, NEWEST + 'players["player"] = players["player"].astype(int)\n')], "ValueError: You are trying to merge on", "`player` is a text in one table", "`dtype=str`"),
    ([(SUM, 'print(pd.to_datetime(credits["date"]))\n')], "ValueError: time data", "the month first, like in America", '`pd.to_datetime(…, format="%d.%m.%Y")`'),
]


@needs_pandas
class ErrorsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture()

    def test_every_mistake(self):
        """They all really run, a few at the same time. The game runs them like in the check, so it knows the columns."""
        from concurrent.futures import ThreadPoolExecutor
        texts = [swap(finished(), *pairs) for pairs, *_ in MISTAKES]
        with ThreadPoolExecutor(4) as some:
            got = list(some.map(lambda t: frames.follow(frames.SCRIPT, t), texts))
        for (_, message, says, fix), g in zip(MISTAKES, got):
            with self.subTest(message, says=says):
                why = g["why"].why
                self.assertIn(message[:40], why["said"])
                self.assertIn(says, why["what"])
                self.assertIn(fix, why["fix"])
                self.assertEqual((why["what"] + why["fix"]).count("`") % 2, 0)
                self.assertTrue(all(len(v["is"]) < 200 for v in why["values"]), why["values"])          # a whole table would fill the page

    def test_pasted_from_the_terminal(self):
        """Without the values, and with a script that the game finds by its name."""
        script(swap(finished(), (NEWEST, "")))
        error = run(frames.SCRIPT)[1]
        got = pasted.read(error)
        self.assertIn("in `players`, some values of `player` stand more than once", json.dumps(got, ensure_ascii=False).replace('\\"', '"'))
        script(swap(finished(), (SUM, 'print(credits["Amount"])\n')))
        self.assertIn("There's no column `Amount`", json.dumps(pasted.read(run(frames.SCRIPT)[1]), ensure_ascii=False))

    def test_a_dictionary_is_something_else(self):
        code = 'bet = {"stake": 5}\nprint(bet["Stake"])\n'
        error = 'Traceback (most recent call last):\n  File "x.py", line 2, in <module>\n    print(bet["Stake"])\n          ~~~^^^^^^^^^\nKeyError: \'Stake\'\n'
        self.assertIn("has no key", pyerrors.explain(code, error, "x.py")["what"])


if __name__ == "__main__":
    unittest.main()
