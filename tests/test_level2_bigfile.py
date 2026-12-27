"""Task 2.P: a log that's bigger than the memory. The scripts are put together from the guide, so a guide that doesn't work fails here."""
import gzip
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

import duckdb

from tests import helpers
from tests.test_server import request
from datashift import game, memory, watch
from datashift.checks import level2_bigfile as check
from datashift.content import MISSIONS
from datashift.paths import ROOT
from datashift.tools import app_log

GUIDE = MISSIONS["2.P"]["body"]
SIMPLE, LAZY, TOP, MAIN, WRITE, MOST, TOO_MANY = re.findall(r"^```python\n(.*?)^```", GUIDE, re.S | re.M)
START = '\n\nif __name__ == "__main__":\n    main()\n'
COUNT = '''version = event["version"]
if event["event"] == "start":
    starts[version] = starts.get(version, 0) + 1
    if "ms" in event:
        ms[version] = ms.get(version, 0) + event["ms"]
        timed[version] = timed.get(version, 0) + 1
elif event["event"] == "crash":
    crashes[version] = crashes.get(version, 0) + 1
'''


def swap(text: str, *pairs: tuple[str, str]) -> str:
    for old, new in pairs:
        if text.count(old) != 1:
            raise AssertionError(f"{text.count(old)} times: {old}")
        text = text.replace(old, new)
    return text


def step4() -> str:
    a, b = SIMPLE.index("def read_events"), SIMPLE.index("def main")
    return SIMPLE[:a] + LAZY + "\n\n" + SIMPLE[b:]


def step5() -> str:
    return TOP + "\n\n" + MAIN + START


def finished() -> str:
    """The guide, and the parts that the player writes."""
    log = re.search(r"^LOG = .*\n", TOP, re.M)[0]
    top = swap(TOP, ("import gzip\n", "import csv\nimport gzip\n"), ("import logging\n", "import logging\nimport sys\n"), (log, log + MOST))
    main = swap(MAIN, ("    count = {", "    starts, crashes, ms, timed = {}, {}, {}, {}\n    count = {"),
                ("        pass        # step 6 comes here\n", textwrap.indent(COUNT, "        ")))
    write = swap(WRITE, ("…])      # the other three are yours", "crashes.get(version, 0), round(crashes.get(version, 0) / starts[version] * 1000, 2),\n"
                         "                         round(ms[version] / timed[version]) if version in timed else \"\"])"))
    return top + "\n\n" + main + textwrap.indent(TOO_MANY, "    ") + textwrap.indent(write, "    ") + START


def script(text: str) -> None:
    (ROOT / check.SCRIPT).write_text(text, encoding="utf-8")


def tool(*args: str) -> tuple[int, str]:
    """A command from the guide, like in the terminal."""
    p = subprocess.run([sys.executable, "-X", "utf8", "-m", *args], capture_output=True, text=True, encoding="utf-8", timeout=100,
                       cwd=Path(__file__).parents[1], env={**os.environ, "DATASHIFT_ROOT": str(ROOT)})
    return p.returncode, p.stdout + p.stderr


class BigFileCase(unittest.TestCase):
    LINES = 20_000

    @classmethod
    def setUpClass(cls):
        helpers.fresh_root("pipelines", "data/lake")
        cls.broken = app_log.write(ROOT / app_log.LOG, cls.LINES)

    def setUp(self):
        for name in (check.SCRIPT, check.RESULT, memory.RUNS):
            (ROOT / name).unlink(missing_ok=True)

    def run_here(self) -> memory.Run:
        return memory.run([check.SCRIPT], seconds=60)


class TheRealLogTest(BigFileCase):
    """The numbers in the texts: two million lines, once."""

    @classmethod
    def setUpClass(cls):
        helpers.fresh_root("pipelines", "data/lake")
        cls.said = tool("datashift.tools.app_log")

    def test_the_guide_from_start_to_end(self):
        code, said = self.said
        self.assertEqual(code, 0, said)
        want = [line.strip() for line in re.search(r"```\n(\s*Writing one day.*?)```", GUIDE, re.S)[1].strip().splitlines()]
        self.assertEqual([re.sub(r"in \d+ s", "", x) for x in said.strip().splitlines()], [re.sub(r"in \d+ s", "", x) for x in want])
        self.assertFalse(list((ROOT / "data/app_log").glob("*.part")))

        # Step 2: killed, long before the first broken line
        script(swap(SIMPLE, ("            events.append(json.loads(line))\n", "            events.append(json.loads(line))\n            if len(events) % 20_000 == 0:\n                print(len(events))\n")))
        r = self.run_here()
        self.assertTrue(r.killed)
        lines = int(r.out.split()[-1])
        self.assertAlmostEqual(lines, 740_000, delta=100_000)
        self.assertAlmostEqual((memory.SERVER - 10) * memory.MB / lines, 700, delta=100)
        self.assertIn("After 740,000 of the two million lines", GUIDE)
        self.assertIn("about 700 bytes", GUIDE)

        # Step 4: the memory is fine, but there's a broken line
        script(step4())
        code, said = tool("datashift.tools.run_512mb", check.SCRIPT)
        self.assertEqual(code, 1)
        shown = [line.strip() for line in re.search(r"```\n(\s*json\.decoder.*?)```", GUIDE, re.S)[1].strip().splitlines()]
        self.assertIn(shown[0], said)
        self.assertEqual(re.sub(r"\d+ (s|MB)", "", shown[-1]), re.sub(r"\d+ (s|MB)", "", said.strip().splitlines()[-1]))

        # Step 7: everything is right
        script(finished())
        code, said = tool("datashift.tools.run_512mb", check.SCRIPT)
        self.assertEqual(code, 0, said)
        self.assertEqual(said.count("WARNING"), 37)
        self.assertIn("INFO 2000000 lines, 37 of them broken", said)
        self.assertIn("*You should see* 37 warnings", GUIDE)
        last = re.search(r"WARNING (Line 1993908 .*)", GUIDE)[1]
        self.assertIn(last, said)
        self.assertLess(memory.runs()[-1]["peak"], 20)
        rows, wrong = check.read_result(ROOT / check.RESULT)
        self.assertEqual((wrong, len(rows)), ("", 4))
        right = check.numbers(ROOT / app_log.LOG)
        self.assertEqual(check.compare(rows, right), "")

        # DuckDB counts the same, on its own way
        ask = f"""SELECT version, count(*) FILTER (event = 'start'), count(*) FILTER (event = 'crash'), sum(ms), count(ms)
                  FROM read_json('{(ROOT / app_log.LOG).as_posix()}', ignore_errors = true) WHERE version IS NOT NULL GROUP BY 1 ORDER BY 1"""
        self.assertEqual([tuple(map(int, r[1:])) for r in duckdb.sql(ask).fetchall()], [tuple(v) for v in right.values()])

        # What the texts say about the result
        old, new = right["4.1.0"], right["4.2.0"]
        self.assertAlmostEqual(old.starts, 116_000, delta=500)
        self.assertEqual((old.crashes, new.crashes), (604, 535))
        self.assertIn("4.1.0 had 604 crashes, and 4.2.0 had 535", MISSIONS["2.P"]["questions"][2]["q"])
        self.assertEqual(round(new.rate), 33)
        others = [v for name, v in right.items() if name != "4.2.0"]
        self.assertTrue(all(4.5 < v.rate < 6 and v.average > new.average for v in others))
        self.assertAlmostEqual(new.rate / old.rate, 6, delta=0.5)
        self.assertAlmostEqual(old.starts / new.starts, 7, delta=0.5)


class TheCheckTest(BigFileCase):
    def verdicts(self) -> dict[str, tuple[bool, str]]:
        rep = check.big_file(None)
        return {i["label"]: (i["ok"], i["detail"]) for i in rep.items}

    def fails(self, label: str, *parts: str) -> dict:
        """This check is red, and its sentence has these parts."""
        v = self.verdicts()
        ok, said = next(x for name, x in v.items() if label in name)
        self.assertFalse(ok, (label, v))
        for part in parts:
            self.assertIn(part, said)
        return v

    def test_the_finished_script(self):
        script(finished())
        r = self.run_here()
        self.assertEqual(r.code, 0, r.err)
        before = {p: p.stat().st_mtime_ns for p in ROOT.rglob("*") if p.is_file()}
        v = self.verdicts()
        self.assertEqual([n for n, (ok, _) in v.items() if not ok], [], v)
        self.assertEqual(len(v), 8)
        self.assertEqual({p: p.stat().st_mtime_ns for p in ROOT.rglob("*") if p.is_file()}, before)      # it only looks

    def test_every_step_on_the_way(self):
        self.fails("Your script", "Create the file `app_crashes.py`")
        script(SIMPLE)
        self.fails("one event after the other", "no `yield`")
        self.fails("has the right numbers", "isn't there yet")
        script(step4())
        v = self.fails("another day", "JSONDecodeError")
        self.assertTrue(v["`read_events` gives back one event after the other"][0])
        script(step5())
        self.fails("another day", "doesn't write", "step 6")

    def test_mistakes_in_the_script(self):
        good = finished()
        for name, pairs, label, parts in (
            ("the names are in the script", [("    for event in read_events(LOG, count):", "    starts = {'4.1.1': 0, '4.2.0': 0}\n    for event in read_events(LOG, count):"),
                                             ("        version = event[\"version\"]\n", "        version = event[\"version\"]\n        if version not in starts:\n            continue\n")],
             "another day", ["no row for `4.3.0`", "come from the log"]),
            ("nobody says how long it takes", [("if version in timed else \"\"", "")], "another day", ["KeyError", "4.3.0"]),
            ("a missing time is 0", [("if \"ms\" in event:", "if True:"), ("event[\"ms\"]", "event.get(\"ms\", 0)")],
             "another day", ["divide by all starts"]),
            ("per start", [(" * 1000, 2)", ", 4)")], "another day", ["for **one** start"]),
            ("percent", [(" * 1000, 2)", " * 100, 3)")], "another day", ["multiply by 100"]),
            ("silent", [('                logging.warning("Line %s is broken: %s", number, error)\n', "")], "each broken line", ["doesn't say so"]),
            ("no number", [('"Line %s is broken: %s", number, error', '"A line is broken: %s", error')], "each broken line", ["with its number"]),
            ("printed", [('logging.warning("Line %s is broken: %s", number, error)', 'print("Line", number, "is broken")')], "each broken line", ["the word `WARNING`"]),
            ("a list in the middle", [("in read_events(LOG, count):", "in list(read_events(LOG, count)):")], "stays the same", ["60,000 lines need", "still keeps the lines"]),
            ("all lines first", [("enumerate(file, start=1)", "enumerate(file.readlines(), start=1)")], "stays the same", ["still keeps the lines"]),
            ("no limit", [("MOST_BROKEN = 0.01", "MOST_BROKEN = 1")], "too many broken", ["3% of its lines", "still wrote a result"]),
            ("the limit is too low", [("MOST_BROKEN = 0.01", "MOST_BROKEN = 0.00001")], "another day", ["exit code 1", "only 3 of its lines"]),
            ("exit code 0", [("sys.exit(1)", "return")], "too many broken", ["the exit code is 0", "sys.exit(1)"]),
            ("no reason", [("logging.error(", "bool(0) or (")], "too many broken", ["nobody knows why"]),
            ("a mistake only in the limit", [("sys.exit(1)", "sis.exit(1)")], "too many broken", ["NameError"]),
            ("a full path", [('open("data/lake', f'open("{ROOT.as_posix()}/data/lake')], "another day", ["full path"]),
        ):
            with self.subTest(name):
                script(swap(good, *pairs))
                self.fails(label, *parts)

    def test_too_late(self):
        """The limit stands below the lines that write the file."""
        good, limit = finished(), textwrap.indent(TOO_MANY, "    ")
        script(swap(good, (limit, "")).replace(START, "\n" + limit + START))
        self.fails("too many broken", "after the loop, and before the file is written")

    def test_mistakes_in_the_result(self):
        script(finished())
        self.run_here()
        path = ROOT / check.RESULT
        good = path.read_text(encoding="utf-8")
        right = check.numbers(ROOT / app_log.LOG)
        v = right["4.0.3"]
        first = good.splitlines()[1]
        for text, part in (
            ("", "The file is empty"),
            (good.replace("crashes_per_1000", "rate"), "Missing: `crashes_per_1000`"),
            (good + first + "\n", "is there twice"),
            (good.replace(first + "\n", ""), "no row for `4.0.3`"),
            (good + "9.9.9,1,0,0,\n", "`9.9.9` isn't a version"),
            (good.replace(first, first + ",7"), "6 values, but there are 5 columns"),
            (good.replace(first, f"4.0.3,{v.starts * 10},{v.crashes},{v.rate},{v.average}"), "You count all its events"),
            (good.replace(first, f"4.0.3,{v.starts},{v.crashes + 1},{v.rate},{v.average}"), f"has {v.crashes:,} crashes"),
            (good.replace(first, f"4.0.3,{v.starts},{v.crashes},,{v.average}"), "and not nothing"),
            (good.replace(first, f"4.0.3,{v.starts},{v.crashes},{v.rate},"), "takes "),
        ):
            with self.subTest(part):
                path.write_text(text, encoding="utf-8")
                rows, wrong = check.read_result(path)
                self.assertIn(part, wrong or check.compare(rows, right))
        path.write_bytes(b"\xff\xfe\x00\x81")
        self.assertIn("isn't a text file", check.read_result(path)[1])
        # Another order of the rows, another way to round, and Windows line ends are fine
        lines = good.splitlines()
        cells = lines[1].split(",")
        lines[1] = ",".join([*cells[:4], f"{v.average:.3f}"])
        path.write_text("\r\n".join([lines[0], *reversed(lines[1:])]), encoding="utf-8-sig", newline="")
        rows, wrong = check.read_result(path)
        self.assertEqual(wrong or check.compare(rows, right), "")

    def test_the_log_is_missing(self):
        log = ROOT / app_log.LOG
        log.rename(log.with_suffix(".away"))
        try:
            script(finished())
            v = self.fails("The log of the app is there", "python -m datashift.tools.app_log")
            self.assertTrue(v["With too many broken lines, it stops without a result"][0])      # the copies have logs of their own
        finally:
            log.with_suffix(".away").rename(log)


class TheSmallServerTest(BigFileCase):
    def go(self, code: str, **how) -> memory.Run:
        script(code)
        return memory.run([check.SCRIPT], **how)

    def test_it_measures(self):
        flat = self.go("import time\nprint('hello')\ntime.sleep(0.6)\n")
        self.assertEqual((flat.code, flat.out, flat.killed, flat.stopped), (0, "hello\n", False, False))
        self.assertLess(flat.peak, 40)
        full = self.go("import time\nx = bytearray(200 * 2**20)\ntime.sleep(0.6)\n")
        self.assertAlmostEqual(full.peak - flat.peak, 200, delta=12)
        self.assertEqual([t for t, _ in full.points], sorted(t for t, _ in full.points))
        self.assertGreater(len(full.points), 3)

    def test_it_kills(self):
        r = self.go("import time\nprint('start', flush=True)\nx = []\nwhile True:\n    x.append(bytearray(2**20))\n    time.sleep(0.001)\n", seconds=30)
        self.assertTrue(r.killed)
        self.assertNotEqual(r.code, 0)
        self.assertEqual((r.out, r.peak, r.points[-1][1]), ("start\n", 512, 512))

    def test_one_big_piece(self):
        r = self.go("x = bytearray(3 * 2**30)\n", seconds=30)
        self.assertTrue(r.killed or "MemoryError" in r.err, r)

    def test_it_never_ends(self):
        r = self.go("while True:\n    pass\n", seconds=1)
        self.assertEqual((r.stopped, r.killed), (True, False))

    def test_it_prints_without_an_end(self):
        r = self.go("n = 0\nwhile True:\n    n += 1\n    print(n, 'x' * 1000)\n", seconds=1.5)
        self.assertTrue(r.stopped)
        self.assertLess(len(r.out), 3 * memory.MB)
        self.assertTrue(r.out.startswith("1 x"))
        self.assertGreater(int(re.findall(r"^(\d+) x", r.out, re.M)[-1]), 3000)      # the newest lines are there, too

    def test_the_command(self):
        name = "datashift.tools.run_512mb"
        self.assertEqual(tool(name)[0], 2)
        code, said = tool(name, "pipelines/nope.py")
        self.assertEqual(code, 2)
        self.assertIn("There's no file pipelines/nope.py", said)
        script("import sys\nprint('no end of the line', end='')\nsys.exit(3)\n")
        code, said = tool(name, check.SCRIPT)
        self.assertEqual(code, 3)
        self.assertIn("no end of the line\n", said)
        self.assertIn("with exit code 3", said)
        script("x = []\nwhile True:\n    x.append(bytearray(2**20))\n")
        code, said = tool(name, check.SCRIPT)
        self.assertEqual(code, 137)
        shown = [x.strip() for x in re.search(r"```\n(\s*The night server.*?)```", GUIDE, re.S)[1].strip().splitlines()]
        self.assertEqual([re.sub(r"\d+ s", "", x) for x in said.strip().splitlines()], [re.sub(r"\d+ s", "", x) for x in shown])
        self.assertEqual([(r["ok"], r["killed"]) for r in memory.runs()], [(False, False), (False, True)])

    def test_the_last_runs(self):
        one = memory.Run(0, "", "", False, False, 1.5, 10.0, [(0.0, 0.0), (1.5, 10.0)])
        for _ in range(memory.KEEP + 3):
            memory.remember(check.SCRIPT, one)
        self.assertEqual(len(memory.runs()), memory.KEEP)
        for text in ("", "[1, 2]", '{"a": 1}', "[{}]"):
            (ROOT / memory.RUNS).write_text(text, encoding="utf-8")
            self.assertEqual(memory.runs(), [])

    def test_the_page_gets_them(self):
        s = game.load()
        with mock.patch.object(game, "_require_open"):
            self.assertEqual(request("GET", "/api/missions/2.P/memory"), (200, {"limit": 512, "runs": []}))
            memory.remember(check.SCRIPT, memory.Run(0, "", "", False, False, 1.5, 10.0, [(0.0, 0.0), (1.5, 10.0)]))
            self.assertEqual(request("GET", "/api/missions/2.P/memory")[1]["runs"][0]["peak"], 10.0)
            self.assertEqual(request("GET", "/api/missions/2.6/memory")[0], 400)
        self.assertNotIn("2.6", s["completed"])
        self.assertEqual(request("GET", "/api/missions/2.P/memory")[0], 400)        # still locked


class TheGuideTest(unittest.TestCase):
    def test_the_films(self):
        """A list is complete before the loop starts. With yield, the function and the loop take turns."""
        films = [watch.film(code) for _, code in watch.examples(GUIDE)]
        self.assertEqual(len(films), 2)
        both = "['won', '24']\n['lost', '0']\n['won', '10']\n"
        self.assertEqual([f[-1]["screen"] for f in films], [both, both])
        most = [max(sum(name == "events" and len(v["list"]) for x in s["values"] for name, v in x["names"]) for s in f) for f in films]
        self.assertEqual(most, [3, 0])
        first = [next(i for i, s in enumerate(f) if s["screen"]) for f in films]
        self.assertGreater(first[0], [s["say"].startswith("`return` sends") for s in films[0]].index(True))
        self.assertEqual(sum("**pauses** here" in s["say"] for s in films[1]), 3)
        self.assertEqual(sum("right after its `yield`" in s["say"] for s in films[1]), 3)
        self.assertLess(first[1], [i for i, s in enumerate(films[1]) if "**pauses** here" in s["say"]][1])       # it prints one before it reads the next
        for f in films:
            self.assertTrue(all(s["say"] and s["values"] for s in f))

    def test_the_picture_of_the_memory(self):
        found = [(mid, src) for mid, m in MISSIONS.items() for src in re.findall(r"```memory\n(.*?)```", str(m.get("body", "")), re.S)]
        self.assertEqual([mid for mid, _ in found], ["2.P"])
        lines = [line.strip().partition(" ")[::2] for line in found[0][1].strip().splitlines()]
        self.assertEqual([word for word, _ in lines], ["limit", "view", "line", "wrong", "view", "line", "note"])
        self.assertEqual(lines[0][1], str(memory.SERVER))
        full, flat = ([tuple(map(float, p.split(","))) for p in text.split()] for word, text in lines if word == "line")
        for points in (full, flat):
            self.assertEqual(points, sorted(points))
            self.assertEqual(points[0], (0, 0))
        self.assertEqual(full[-1][1], memory.SERVER)
        self.assertLess(max(mb for _, mb in flat), 15)

    def test_the_commands_exist(self):
        for name in re.findall(r"python -m (datashift\.tools\.\w+)", GUIDE):
            self.assertTrue((Path(__file__).parents[1] / (name.replace(".", "/") + ".py")).is_file(), name)

    def test_same_day_for_everybody(self):
        """The log is always the same, whichever Python writes it."""
        with tempfile.TemporaryDirectory(prefix="datashift-test-") as folder:
            path = Path(folder) / "new" / "small.jsonl.gz"
            self.assertEqual(app_log.write(path, 500, 5), [288, 332, 351, 416, 492])
            self.assertEqual(hashlib.sha256(gzip.open(path).read()).hexdigest()[:16], "c2f931dca7607886")
            self.assertEqual([p.name for p in path.parent.iterdir()], [path.name])
        self.assertEqual(sum(v[0] for v in app_log.VERSIONS.values()), 100)
        self.assertEqual(sum(v[0] for v in check.OTHER_DAY.values()), 100)


if __name__ == "__main__":
    unittest.main()
