"""Tasks 1.P1 to 1.P3: follow the guides like a beginner, make the usual mistakes, and watch the examples run.

These checks run the player's own scripts, so the tests also make sure that a script can't block or change the game.
"""
import contextlib
import io
import json
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from tests import helpers
from tests.helpers import blocks, failed
from tests.test_server import request
from datashift import game, watch, watchown
from datashift.checks import python_task as task
from datashift.content import LEVELS, MISSIONS
from datashift.content.oncall import ONCALL
from datashift.paths import ROOT


def put(name: str, code: str) -> None:
    (ROOT / name).write_text(code, encoding="utf-8")


def run(name: str, code: str | None = None) -> str:
    """Run a script the way the guide says it. Returns everything that the terminal shows."""
    if code is not None:
        put(name, code)
    p = subprocess.run([sys.executable, name], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=20,
                       env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
    return (p.stdout + p.stderr).rstrip()


def change(code: str, *pairs: tuple[str, str]) -> str:
    for old, new in pairs:
        assert code.count(old) == 1, f"{old!r} is there {code.count(old)} times"
        code = code.replace(old, new)
    return code


def answer(mid: str, qid: str):
    q = next(q for q in MISSIONS[mid]["questions"] if q["id"] == qid)
    return q["answer"] if q.get("kind") == "number" else q["options"][q["answer"]]


# The scripts as they are at the end of each guide, with the player's own part filled in.
def bet_script() -> str:
    iff, third = blocks("1.P1", "python")[-2:]
    ben = change(iff, ('"anna"', '"ben"'), ("12.50", "8"), ("2.4", "3.25"), ('status = "won"', 'status = "cancelled"'))
    return change(ben, ("else:\n", change(third, ("...", "stake")) + "else:\n"))


def bets_script() -> str:
    bets, _, _, _, total, kept, _, counts, show = blocks("1.P2", "python")
    mine = 'stakes = {}\nfor bet in bets:\n    player = bet["player"]\n    stakes[player] = stakes.get(player, 0) + bet["stake"]\n'
    return "\n".join([bets, total, kept, counts, mine, show])


def players_script() -> str:
    _, chance, imports, _, make, _, _, main = blocks("1.P3", "python")
    top = change(chance[:chance.index("\nprint")], ("import random\n", "import random\n" + imports))
    make = change(make, ("username = ...", 'username = f"player{player_id}"'),
                  ("country = ...", "country = random.choices(COUNTRIES, weights=WEIGHTS)[0]"),
                  ("registered = ...", "registered = now - timedelta(days=random.uniform(1, 730))"))
    return "\n\n".join([top, make, main])


class ErrorTest(unittest.TestCase):
    def test_the_line_that_says_what_went_wrong(self):
        """DuckDB writes more lines below its error, and the last one is only a row of ^."""
        duck = ("Traceback (most recent call last):\n  File \"live_bets.py\", line 24, in <module>\n    connect().execute(q)\n    ~~~~~~~^^^\n"
                "_duckdb.HTTPException: HTTP Error: HTTP GET error (HTTP 403 Forbidden)\n\nAccessDenied: Access Denied\n\nLINE 4:     FROM read_parquet(\n     ^^^^^\x1b[0m\n")
        self.assertEqual(task.why(task.Run(1, "", duck, False), "pipelines/live_bets.py"),
                         "Python stopped in line 24: `_duckdb.HTTPException: HTTP Error: HTTP GET error (HTTP 403 Forbidden)`")
        colours = 'Traceback (most recent call last):\n  File \x1b[35m"a.py"\x1b[0m, line \x1b[35m2\x1b[0m, in <module>\n    x\n\x1b[1;35mNameError\x1b[0m: \x1b[35mname \'x\' is not defined\x1b[0m\n'
        self.assertIn("NameError: name 'x' is not defined", task.why(task.Run(1, "", colours, False), "a.py"))
        self.assertIn("line 2", task.why(task.Run(1, "", colours, False), "a.py"))


class GuideTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("practice")

    def sees(self, mid: str, text: str) -> None:
        """The guide really shows this text."""
        self.assertIn(text, MISSIONS[mid]["body"])

    def test_follow_1P1(self):
        hello, values, sentence, iff, _ = blocks("1.P1", "python")
        name = task.BET
        self.assertEqual(run(name, hello), "Hello, Playline!")
        self.assertEqual(run(name, values), "anna 30.0")
        script = change(values, ("print(player, money)\n", sentence))
        self.assertEqual(run(name, script), "anna gets 30.00 euros")
        # Step 5: the error message has the same lines as in the guide (apart from the folder, and the marks of older Pythons).
        said = run(name, change(script, ("{money:", "{mony:"))).splitlines()
        shown = next(b for b in blocks("1.P1") if b.startswith("Traceback")).splitlines()
        self.assertEqual([said[0], said[2], said[-1]], [shown[0], shown[2], shown[-1]])
        self.assertIn('bet.py", line 6, in <module>', said[1])
        self.assertIn('bet.py", line 6, in <module>', shown[1])
        if sys.version_info >= (3, 12):
            self.assertEqual(said[3], shown[3])
        self.assertEqual(run(name, iff), "anna gets 30.00 euros")
        self.assertEqual(run(name, change(iff, ('status = "won"', 'status = "lost"'))), "anna gets 0.00 euros")
        # Step 7: before the player's own work the check says what's missing, and afterwards it's happy.
        put(name, change(bet_script(), ("money = stake\n", "money = ...\n")))
        self.assertEqual([label for label, _ in failed(task.first_script({}))], ["It runs without an error"])
        self.assertEqual(run(name, bet_script()), "ben gets 8.00 euros")
        self.assertEqual(failed(task.first_script({})), [])
        for text in ("`Hello, Playline!`", "`anna 30.0`", "`anna gets 30.00 euros`", "`anna gets 0.00 euros`", "`ben gets 8.00 euros`"):
            self.sees("1.P1", f"*You should see:* {text}")

    def test_the_answers_of_1P1(self):
        won = change(bet_script(), ("stake = 8", "stake = 17.35"), ("3.25", "3.4"), ('status = "cancelled"\n\n', 'status = "won"\n\n'))
        self.assertEqual(run(task.BET, won), f"ben gets {answer('1.P1', 'carla')} euros")
        self.assertEqual(run("x.py", 'print("5" * 3)'), answer("1.P1", "text").strip("`"))
        self.assertEqual(run("x.py", bet_script().replace('(f"', '("')), "{player} gets {money:.2f} euros")
        expected, shown = next(q for q in MISSIONS["1.P1"]["questions"] if q["id"] == "braces")["shows"]
        self.assertEqual(shown[1], run("x.py", change(blocks("1.P1", "python")[3], ('(f"', '("'))))
        self.assertEqual(expected[1], run("x.py", blocks("1.P1", "python")[3]))
        said = run("x.py", change(won, ("17.35", "12,50")))             # the line with the comma is fine, a later one fails
        self.assertIn("line 7", said)
        self.assertTrue(said.splitlines()[-1].startswith("TypeError"))

    def test_follow_1P2(self):
        bets, take, each, small, total, kept, small_counts, counts, show = blocks("1.P2", "python")
        name = task.BETS
        self.assertEqual(run(name, bets), "10")
        said = run(name, bets + take).splitlines()[1:]
        self.assertTrue(said[0].startswith("{'player': 'anna', 'stake': 5.0"))
        self.assertEqual(said[1:], ["anna", "12.0"])
        said = run(name, bets + each).splitlines()[1:]
        self.assertEqual((len(said), said[0], said[-1]), (10, "anna 5.0", "dario 12.0"))
        self.assertEqual(run("x.py", small), "27.5")
        self.assertEqual(run("x.py", small_counts), "{'won': 1, 'lost': 2}")
        said = run(name, "\n".join([bets, total, kept, counts])).splitlines()[1:]
        self.assertEqual(said, ["All stakes: 109.00", "Playline keeps: 8.30", "{'won': 3, 'lost': 5, 'cancelled': 1, 'open': 1}"])
        for line in said:
            self.sees("1.P2", f": `{line}`\n")
        self.assertEqual([label for label, _ in failed(task.bets_in_a_loop({}))], ["It shows the total stake of every player"])
        said = run(name, bets_script()).splitlines()[4:]
        self.assertEqual((len(said), said[0]), (4, "anna: 12.50"))
        self.assertEqual(failed(task.bets_in_a_loop({})), [])
        self.assertIn("Carla bets the most", MISSIONS["1.P2"]["debrief"][0][1])
        self.assertEqual(max(said, key=lambda line: float(line.split(": ")[1])), "carla: 40.00")

    def test_the_answers_of_1P2(self):
        bets, _, _, _, total, *_ = blocks("1.P2", "python")
        big = '\nbig = 0\nfor bet in bets:\n    if bet["stake"] >= 10:\n        big += 1\nprint(big)\n'
        self.assertEqual(run("x.py", bets + big).splitlines()[-1], str(answer("1.P2", "tenplus")))
        lost = '\nlost = 0\nfor bet in bets:\n    if bet["status"] == "lost":\n        lost += bet["stake"]\nprint(lost)\n'
        self.assertEqual(float(run("x.py", bets + lost).splitlines()[-1]), answer("1.P2", "lost"))
        inside = run("x.py", bets + total.replace("\nprint(", "\n    print(")).splitlines()[1:]
        self.assertEqual((len(inside), inside[0], inside[-1]), (10, "All stakes: 5.00", "All stakes: 109.00"))
        self.assertIn("grows from line to line", answer("1.P2", "tab"))

    def test_follow_1P3(self):
        function, chance, imports, now, make, once, grow, main = blocks("1.P3", "python")
        name = task.PLAYERS
        self.assertEqual(run(name, function), "30.0 26.0")
        shown = next(b for b in blocks("1.P3") if "None None" in b)
        self.assertEqual(run(name, change(function, ("return result", "print(result)"))) + "\n", shown)
        said = run(name, change(chance, ("import random\n", "import random\n" + imports)) + "\n" + now).splitlines()
        self.assertEqual(len(said), 5)
        self.assertIn(said[0], ("Malta", "Estonia", "Finland", "Ireland"))
        self.assertTrue(1 <= float(said[2]) <= 730)
        self.assertEqual([s[-6:] for s in said[3:]], ["+00:00"] * 2)
        self.assertEqual(run("x.py", grow), "['player1', 'player2', 'player3']")
        said = run(name, players_script()).splitlines()
        shown = next(b for b in blocks("1.P3") if b.startswith("1 player1")).splitlines()
        self.assertEqual(len(said), len(shown))
        for line in said + shown:
            self.assertRegex(line, r"^(\d) player\1 (Malta|Estonia|Finland|Ireland) 202\d-\d\d-\d\d$")
        self.assertEqual(failed(task.make_players({})), [])
        self.assertEqual(run("x.py", "print(len(range(1, 1001)))"), str(answer("1.P3", "range")))
        self.assertIn("range(1, n + 1)", "".join(blocks("1.3", "python")))      # the function from this task lives on in 1.3

        # step 5 has a line that tries the function, and step 6 takes it away again
        whole = players_script()
        said = run(name, whole[:whole.index("def main")] + once)
        shape = r"^\(7, 'player7', '(Malta|Estonia|Finland|Ireland)', datetime\.datetime\(202\d, [\d, ]+, tzinfo=datetime\.timezone\.utc\)\)$"
        self.assertRegex(said, shape)
        self.assertRegex(next(b for b in blocks("1.P3") if b.startswith("(7, ")).strip(), shape)
        self.sees("1.P3", f"delete the line `{once.strip()}`")
        run(name, whole + "\n" + once)
        self.assertEqual([label for label, _ in failed(task.make_players({}))], ["Nothing appears on the screen when another program imports the file"])

    def test_the_three_forms_of_a_date(self):
        """Step 6 says how the same moment looks in a tuple, alone, and as a day."""
        said = run("x.py", "from datetime import datetime, timezone\nplayer = (7, 'player7', 'Malta', datetime(2025, 10, 17, 6, 2, 41, 318204, tzinfo=timezone.utc))\n"
                           "print(player)\nprint(player[3])\nprint(player[3].date())").splitlines()
        self.assertTrue(said[0].startswith("(7, 'player7', 'Malta', datetime.datetime(2025, 10, 17, 6, 2, "))
        self.sees("1.P3", "`(7, 'player7', 'Malta', datetime.datetime(2025, 10, 17, 6, 2, …))`")
        for line in said[1:]:
            self.sees("1.P3", f"| `{line}` |")

    def test_the_answer_about_the_silent_file(self):
        only = "def payout(stake, odds):\n    return round(stake * odds, 2)\n"
        self.assertEqual(run("x.py", only), "")
        self.assertEqual(run("x.py", only + "print(payout(10, 2))"), "20")

    def test_the_alerts_do_what_they_say(self):
        code = {c["id"]: re.search(r"```python\n(.*?)```", c["text"], re.S).group(1) for c in ONCALL if c["after"] in ("1.P2", "1.P3")}
        self.assertEqual(len(code), 3)
        bets = 'bets = [{"stake": 5.0, "status": "won"}, {"stake": 12.0, "status": "lost"}]\n'
        self.assertEqual(run("x.py", bets + code["oc-zero-inside"]), "12.0")
        cancelled = 'bets = [{"id": i, "status": s} for i, s in enumerate(["won", "cancelled", "cancelled", "lost"])]\n'
        self.assertEqual(run("x.py", cancelled + code["oc-remove-loop"] + '\nprint([b["id"] for b in bets])'), "[0, 2, 3]")
        self.assertIn("# " + run("x.py", code["oc-shared-list"]), code["oc-shared-list"])


class MistakesTest(unittest.TestCase):
    """Every usual mistake gets a message that says what to do."""

    def setUp(self):
        helpers.fresh_root("practice")

    def says(self, check, name: str, good: str, *cases: tuple) -> None:
        for title, old, new, message in cases:
            with self.subTest(title):
                put(name, change(good, (old, new)))
                bad = failed(check({}))
                self.assertTrue(bad)
                self.assertIn(message, bad[0][1])

    def test_the_file_is_missing_or_somewhere_else(self):
        says = lambda: failed(task.first_script({}))[0][1]  # noqa: E731
        with tempfile.TemporaryDirectory() as empty, mock.patch.object(task, "ROOT", Path(empty)):
            self.assertIn("Create the folder `practice`", says())
        (ROOT / "practice").mkdir(exist_ok=True)
        self.assertIn("Create the file `bet.py` in your folder `practice`", says())
        put("bet.py", bet_script())
        self.assertIn("There's a file `bet.py`. Move it into the folder `practice`", says())
        put("practice/bet.py.txt", bet_script())
        self.assertIn("rename it to `practice/bet.py`", says())

    def test_first_script(self):
        good = bet_script()
        self.says(task.first_script, task.BET, good,
                  ("typo", "{money:", "{mony:", "Python stopped in line 13: `NameError: name 'mony'"),
                  ("colon", 'if status == "won":\n    money = stake * odds', 'if status == "won"\n    money = stake * odds', "Python stopped in line 6: `SyntaxError"),
                  ("no elif", 'elif status == "cancelled":\n    money = stake\n', "", "it should say `eva gets 6.50 euros`. Your script says `eva gets 0.00 euros`"),
                  ("typed the answer", "    money = stake\n", "    money = 8\n", "`eva gets 6.50 euros`. Your script says `eva gets 8.00 euros`"),
                  ("no f", '(f"', '("', "Your script says `{player} gets"),
                  ("one decimal", ":.2f", "", "Your script says `eva gets 6.5 euros`"),
                  ("a comma", "stake = 8", "stake = 8,5", "TypeError"),
                  ("input", 'player = "ben"', 'player = input("Who? ")', "The game can't do that"),
                  ("ends too early", 'player = "ben"', 'exit(1)\nplayer = "ben"', "It ended too early, with `exit()`"))
        put(task.BET, good.replace("odds", "quote"))
        self.assertIn("It can't find: `odds = …`", failed(task.first_script({}))[0][1])

    def test_bets_in_a_loop(self):
        good = bets_script()
        last = 'for player, stake in stakes.items():\n    print(f"{player}: {stake:.2f}")\n'
        self.says(task.bets_in_a_loop, task.BETS, good,
                  ("counts the bets", 'stakes.get(player, 0) + bet["stake"]', "stakes.get(player, 0) + 1", "Missing or wrong: anna, ben, carla, dario"),
                  ("keeps the last stake", 'stakes.get(player, 0) + bet["stake"]', 'bet["stake"]', "Missing or wrong"),
                  ("no get", "stakes.get(player, 0)", "stakes[player]", "KeyError: 'anna'"),
                  ("typed by hand", last, 'print("anna: 12.50\\nben: 36.50\\ncarla: 40.00\\ndario: 20.00")\n', "With another list, it's wrong for: eva"),
                  ("one bet is missing", '    {"player": "ben", "stake": 20.00, "status": "lost", "payout": 0},\n', "", "Your list has 9 bets"),
                  ("one bet is different", '"stake": 30.00', '"stake": 3.00', "Bet number 8 is different"),
                  ("a list with another name", "bets = [", "my_bets = [", "NameError: name 'bets'"))

    def test_make_players(self):
        good = players_script()
        self.says(task.make_players, task.PLAYERS, good,
                  ("dots", 'f"player{player_id}"', "...", "There's still a `...` in your function"),
                  ("no return", "    return (player_id, username, country, registered)\n", "", "It gave back `None`"),
                  ("one value", "return (player_id, username, country, registered)", "return username", "It gave back one value (`str`)"),
                  ("three values", ", country, registered)", ", country)", "It gave back 3 values"),
                  ("always the same id", "return (player_id,", "return (1,", "`make_player(2)` gave back the id `1`"),
                  ("no number in the name", 'f"player{player_id}"', '"player"', "`player` came 500 times"),
                  ("a list", "weights=WEIGHTS)[0]", "weights=WEIGHTS)", "Take the first value out with `[0]`"),
                  ("the same chance", "random.choices(COUNTRIES, weights=WEIGHTS)[0]", "random.choice(COUNTRIES)", "about half of them"),
                  ("always Malta", "random.choices(COUNTRIES, weights=WEIGHTS)[0]", '"Malta"', "All 500 players are from Malta"),
                  ("the future", "now - timedelta", "now + timedelta", "sign up in the future"),
                  ("no time zone", "datetime.now(timezone.utc)", "datetime.now()", "no time zone"),
                  ("the same day", "random.uniform(1, 730)", "30", "All players signed up at the same time"),
                  ("a number", "now - timedelta(days=random.uniform(1, 730))", "random.uniform(1, 730)", "It should be a moment"),
                  ("no guard", 'if __name__ == "__main__":\n    main()', "main()", "Delete the `print` lines"),
                  ("never started", 'if __name__ == "__main__":\n    main()', "", "It shows nothing"),
                  ("four players", "range(1, 6)", "range(1, 5)", "It shows 4 lines"),
                  ("another name", "def make_player(", "def new_player(", "There's no function `make_player`"),
                  ("no import", "import random\n", "", "NameError: name 'random' is not defined"),
                  ("exit at the end", "    main()", "    main()\nexit()", "`exit()` in your file ends every program that imports it"),
                  ("exit in the function", "    username = ", "    exit()\n    username = ", "`exit()` in your file ends every program"))

    def test_a_file_with_the_name_of_a_module(self):
        """Only blame it if it's really in the way: practice/code.py hurts nobody."""
        put("practice/code.py", "print('hi')\n")
        put(task.PLAYERS, players_script())
        self.assertEqual(failed(task.make_players({})), [])
        self.says(task.first_script, task.BET, bet_script(), ("typo", "{money:", "{mony:", "NameError: name 'mony'"))
        for name, code in (("random", "print('mine')\n"), ("random", "print(nope)\n"), ("datetime", "print('mine')\n")):
            with self.subTest(f"{name}: {code}"):
                put(f"practice/{name}.py", code)
                bad = failed(task.make_players({}))
                (ROOT / f"practice/{name}.py").unlink()
                self.assertIn(f"Your folder has a file `{name}.py`", bad[0][1])


class RunnerTest(unittest.TestCase):
    """The game stays in control, whatever the script does."""

    def setUp(self):
        helpers.fresh_root("practice")

    def test_a_loop_that_never_ends(self):
        put(task.BET, 'while True:\n    with open("practice/alive.txt", "a") as f:\n        f.write("x")\n')
        started = time.perf_counter()
        with mock.patch.object(task, "SECONDS", 1.5):
            self.assertIn("a loop that never ends", failed(task.first_script({}))[0][1])
        self.assertLess(time.perf_counter() - started, 6)
        size = (ROOT / "practice/alive.txt").stat().st_size
        self.assertGreater(size, 0)
        time.sleep(0.3)
        self.assertEqual((ROOT / "practice/alive.txt").stat().st_size, size)     # it's really stopped, not only forgotten

    def test_a_loop_that_prints_forever(self):
        put(task.BET, 'while True:\n    print("bet " * 100)\n')
        started = time.perf_counter()
        self.assertIn("a loop that never ends", failed(task.first_script({}))[0][1])
        self.assertLess(time.perf_counter() - started, 5)

    def test_the_players_files_stay_as_they_are(self):
        source = "# Привет, это мой первый скрипт\r\n" + bet_script().replace("\n", "\r\n")      # VS Code on Windows ends lines like this
        (ROOT / task.BET).write_bytes(source.encode("utf-8"))
        put(task.PLAYERS, players_script())
        self.assertEqual(failed(task.first_script({})), [])
        self.assertEqual(failed(task.make_players({})), [])
        self.assertEqual((ROOT / task.BET).read_bytes(), source.encode("utf-8"))
        self.assertEqual({p.name for p in ROOT.rglob("*") if p.is_file() and p.parent.name != "inbox" and "inbox" not in p.parts},
                         {"bet.py", "players.py"})        # and no __pycache__

    def test_other_values_at_the_top(self):
        code = 'имя = "ü"; stake = 5  # euros\nodds: float = (\n    2.4\n)\nstake = 6\nprint(stake, odds)\n'
        new, missing = task.with_values(code, {"stake": "7", "odds": "1.5", "player": '"x"'})
        self.assertEqual(missing, ["player"])
        self.assertEqual(new, 'имя = "ü"; stake = 7  # euros\nodds: float = (\n    1.5\n)\nstake = 7\nprint(stake, odds)\n')
        code = "bets = [\n    1,\n    2,\n]\nprint(bets, nope)\n"
        new, _ = task.with_values(code, {"bets": "[8, 9]"})
        self.assertEqual(new.splitlines()[-1], "print(bets, nope)")
        self.assertEqual(new.count("\n"), code.count("\n"))      # so an error still has the right line number


class WatchTest(unittest.TestCase):
    """Watch it run: the film shows what really happens."""

    FILMS = [(mid, n, code) for mid in ("1.P1", "1.P2", "1.P3") for n, (_, code) in enumerate(watch.examples(MISSIONS[mid]["body"]))]

    def test_every_example_ends_like_the_real_thing(self):
        self.assertEqual([(mid, n) for mid, n, _ in self.FILMS], [("1.P1", 0), ("1.P2", 0), ("1.P2", 1), ("1.P3", 0), ("1.P3", 1)])
        for mid, n, code in self.FILMS:
            with self.subTest(f"{mid} example {n}"):
                out, names = io.StringIO(), {"__name__": "__main__"}
                with contextlib.redirect_stdout(out):
                    exec(code, names)
                steps = watch.film(code)
                self.assertEqual(steps[-1]["screen"], out.getvalue())
                self.assertEqual(dict(steps[-1]["values"][0]["names"]), watch._names(names))
                self.assertEqual(len(steps[-1]["values"]), 1)
                self.assertLessEqual(len(steps), 12)          # long films are boring
                for s in steps:
                    self.assertTrue(s["say"].endswith("."), s["say"])
                    self.assertEqual(s["say"].count("`") % 2, 0)
                    self.assertTrue(code.splitlines()[s["line"] - 1].strip())
                json.dumps(steps)

    def test_the_film_of_a_loop(self):
        steps = watch.film(self.FILMS[1][2])
        rounds = [s for s in steps if s["say"].startswith("Round")]
        self.assertEqual([s["at"] for s in rounds], [["stakes", 0], ["stakes", 1], ["stakes", 2]])
        self.assertIn("`total + stake` is `5 + 20`, so `total` is now `25`.", [s["say"] for s in steps])

    def test_the_film_of_a_decision(self):
        code = self.FILMS[0][2]
        lines = code.splitlines()
        self.assertEqual([lines[n - 1].strip() for n in watch.film(code)[-1]["skip"]], ["else:", "money = 0"])
        lost = watch.film(change(code, ('status = "won"', 'status = "lost"')))
        self.assertEqual([lines[n - 1].strip() for n in lost[-1]["skip"]], ["money = stake * odds"])
        self.assertIn("**No**, so Python skips the line under it", " ".join(s["say"] for s in lost))

    def test_the_film_of_a_function(self):
        steps = watch.film(self.FILMS[3][2])
        inside = next(s for s in steps if "jumps into" in s["say"])
        self.assertEqual([g["where"] for g in inside["values"]], ["", "payout"])
        self.assertEqual(inside["values"][1]["names"], [["stake", {"v": "12.5"}], ["odds", {"v": "2.4"}]])
        self.assertTrue(any(s["say"].startswith("Back in this line.") for s in steps))

    def test_the_page_can_ask_for_it(self):
        helpers.fresh_root()
        self.assertEqual(request("GET", "/api/missions/1.P1/watch/0")[0], 400)      # still locked
        s = game.load()
        s["completed"] = {mid: {"stars": 3, "at": "x"} for mid in ("0.1", "0.2", "1.1", "1.2")}
        game.save(s)
        status, body = request("GET", "/api/missions/1.P1/watch/0")
        self.assertEqual((status, body["steps"][0]["line"]), (200, 1))
        for path in ("1.P1/watch/1", "1.P1/watch/-1", "1.2/watch/0", "nope/watch/0"):
            self.assertEqual(request("GET", f"/api/missions/{path}")[0], 400, path)
        self.assertEqual(request("GET", "/api/missions/1.P1/watch/0", sec_fetch_site="cross-site")[0], 403)

    def test_where_the_tasks_stand(self):
        status = lambda: {m["id"]: m["status"] for lvl in game.payload()["levels"] for m in lvl["missions"]}  # noqa: E731
        s = game.load()
        s["completed"] = {mid: {"stars": 3, "at": "x"} for mid in ("0.1", "0.2", "1.1", "1.2")}
        game.save(s)
        self.assertEqual([status()[m] for m in ("1.P1", "1.P2", "1.3")], ["open", "locked", "locked"])
        s["completed"] = {m["id"]: {"stars": 3, "at": "x"} for m in LEVELS[0]["missions"] + LEVELS[1]["missions"] if not m.get("added_later")}
        game.save(s)
        self.assertEqual([status()[m] for m in ("1.P1", "2.1")], ["open", "open"])        # nobody has to go back


def film(code: str) -> dict:
    put("practice/own.py", code)
    return watchown.film("practice/own.py")


def says(code: str) -> list[str]:
    return [s["say"] for s in film(code)["steps"]]


class OwnScriptTest(unittest.TestCase):
    """Watch my script run: the film of the player's own file."""

    @classmethod
    def setUpClass(cls):
        helpers.fresh_root("practice")

    def fine(self, code: str, f: dict) -> None:
        for s in f["steps"]:
            self.assertRegex(s["say"], r"[.!?]$")
            self.assertEqual(s["say"].count("`") % 2, 0, s["say"])
            self.assertTrue(code.splitlines()[s["line"] - 1].strip())
        json.dumps(f)

    def test_the_finished_scripts(self):
        """The film ends with the same text in the terminal as the real script. Chance decides in players.py, so there only the ids are the same."""
        for name, code, most in (("bet", bet_script(), 12), ("bets", bets_script(), 150), ("players", players_script(), 80)):
            with self.subTest(name):
                f = film(code)
                self.assertEqual(f["end"], "done")
                self.assertLess(len(f["steps"]), most)
                self.fine(code, f)
                shown, real = f["steps"][-1]["screen"].rstrip(), run("practice/own.py")
                if name == "players":
                    shown, real = ([line.split()[:2] for line in x.splitlines()] for x in (shown, real))
                self.assertEqual(shown, real)
                self.assertFalse([s["say"] for s in f["steps"] if "Python runs this line" in s["say"]])

    def test_every_step_of_the_guides(self):
        """The player can press the button at any moment, also with `...` in the code."""
        for mid in ("1.P1", "1.P2", "1.P3"):
            code = ""
            for part in blocks(mid, "python"):
                code += part + "\n"
                for x in (part, code):
                    f = film(x)
                    self.assertIn(f.get("end"), ("done", "error"), x)
                    self.fine(x, f)

    def test_the_mistake_that_the_film_is_for(self):
        """One word is wrong, and nothing stops: the film shows which value the line really uses."""
        wrong = film(change(bets_script(), ("stakes.get(player, 0) + bet", 'stakes.get("player", 0) + bet')))
        self.assertIn("In `stakes`, `\"anna\"` was `5.0`, and now it's `2.5`. Here, `stakes.get(\"player\", 0)` is `0` and `bet[\"stake\"]` is `2.5`.",
                      [s["say"] for s in wrong["steps"]])
        third = [s for s in wrong["steps"] if s["at"] == ["bets", 2]]
        self.assertTrue(third)

    def test_an_error_is_the_last_step(self):
        f = film(change(bet_script(), ("{money:", "{mony:")))
        self.assertEqual((f["end"], f["steps"][-1]["error"]), ("error", True))
        self.assertEqual(f["steps"][-1]["say"], "Here, Python stops: `NameError: name 'mony' is not defined`.")
        self.assertIn(["money", {"v": "8"}], f["steps"][-1]["values"][0]["names"])
        self.assertEqual(sum(1 for s in f["steps"] if s.get("error")), 1)
        inside = film("def pay(a):\n    return a / 0\n\n\nprint(pay(3))\n")
        self.assertEqual([(s["line"], bool(s.get("error"))) for s in inside["steps"]], [(1, False), (5, False), (2, True)])
        self.assertEqual([g["where"] for g in inside["steps"][-1]["values"]], ["", "pay"])
        self.assertEqual(film("print('a'\n"), {"steps": [], "end": "error"})

    def test_an_error_that_somebody_catches(self):
        f = film("try:\n    x = int('a')\nexcept ValueError:\n    x = 0\nprint(x)\n")
        self.assertEqual((f["end"], f["steps"][-1]["screen"]), ("done", "0\n"))
        self.assertFalse([s for s in f["steps"] if s.get("error")])
        self.assertIn("so the script goes on", " ".join(s["say"] for s in f["steps"]))

    def test_a_loop_without_an_end(self):
        for code in ("n = 0\nwhile n < 5:\n    n = n - 1\n", "while True:\n    pass\n", "while True:\n    try:\n        1 / 0\n    except BaseException:\n        pass\n"):
            start = time.monotonic()
            f = film(code)
            self.assertLess(time.monotonic() - start, 5)
            self.assertEqual((f["end"], len(f["steps"])), ("long", watchown.MOST_STEPS))
            self.assertIn("The film ends here, after 300 steps.", f["steps"][-1]["say"])
            self.fine(code, f)

    def test_a_script_that_never_comes_back(self):
        self.assertEqual(film("import time\ntime.sleep(60)\n"), {})

    def test_a_question_in_the_terminal(self):
        f = film("name = input('Who? ')\n")          # nobody is there to answer
        self.assertEqual((f["end"], f["steps"][-1]["error"]), ("error", True))

    def test_big_values(self):
        f = film("big = list(range(1000))\nbig.append(7)\ntext = 'x' * 5000\nd = {i: i for i in range(500)}\nme = []\nme.append(me)\n")
        self.assertEqual(f["end"], "done")
        names = dict(f["steps"][-1]["values"][0]["names"])
        self.assertEqual((names["big"]["of"], names["big"]["index"]), (1001, [*range(8), 999, 1000]))
        self.assertEqual(names["big"]["list"][-1], {"v": "7"})
        self.assertEqual((names["d"]["of"], len(names["d"]["dict"])), (500, 10))
        self.assertLess(len(names["text"]["v"]), 210)
        self.assertLess(len(json.dumps(f)), 60_000)

    def test_sentences_for_the_usual_mistakes(self):
        for code, words in (("x = 5\nx == 6\n", "write one `=`, not two"), ("x = 5\nx\n", "write `print(x)`"),
                            ("def main():\n    pass\nmain\n", "write `main()`, with brackets"), ("money = ...\n", "the place for your own code"),
                            ("def pay():\n    print(1)\nx = pay()\n", "ends without a `return`, so it gives back `None`"),
                            ("for a in []:\n    print(a)\n", "the lines in the loop never run")):
            with self.subTest(words):
                self.assertIn(words, " ".join(says(code)))

    def test_other_python(self):
        code = ("import random\nfrom datetime import date\n\n\nclass Bet:\n    def __init__(self, stake):\n        self.stake = stake\n\n    def pay(self, odds=2):\n"
                "        return self.stake * odds\n\n\nb = Bet(5)\nprint(b.pay(), end='')\na, c = 1, 2\nfor i, k in enumerate('ab'):\n    if k == 'a':\n        continue\n    break\n"
                "s = {1, 2}\nday = date(2026, 1, 2)\nl = sorted([3, 1], key=lambda z: -z)\ng = [x * 2 for x in l]\ndel a\nassert g\n"
                "def two():\n    yield 1\n    yield 2\n\n\nfor n in two():\n    print(n)\nwith open(__file__) as f:\n    f.readline()\nt = f'{c}'\nc += 1\nc: int = 4\n")
        f = film(code)
        self.assertEqual(f["end"], "done")
        self.fine(code, f)
        self.assertIn(["day", {"v": "2026-01-02"}], f["steps"][-1]["values"][0]["names"])

    def test_the_page(self):
        url = "/api/missions/1.P1/watch-script"
        with mock.patch.object(game, "_require_open"):
            path = ROOT / "practice" / "bet.py"
            path.unlink(missing_ok=True)
            status, res = request("POST", url)
            self.assertEqual((status, "no file practice/bet.py yet" in res["detail"]), (400, True))
            path.write_text("  \n", encoding="utf-8")
            self.assertIn("Ctrl+S", request("POST", url)[1]["detail"])
            path.write_bytes(("\ufeff" + bet_script()).replace("\n", "\r\n").encode())
            before = path.read_bytes()
            status, res = request("POST", url)
            self.assertEqual((status, res["end"], res["python"], "problem" in res), (200, "done", bet_script(), False))
            self.assertEqual(path.read_bytes(), before)
            for old, new, words in (("{money:", "{mony:", "`mony`"), ('if status == "won":', 'if status == "won"', "`:` is missing")):
                path.write_text(change(bet_script(), (old, new)), encoding="utf-8")
                res = request("POST", url)[1]
                self.assertEqual((res["end"], res["problem"]["why"]["who"]), ("error", "Python"))
                self.assertIn(words, res["problem"]["why"]["what"])
            path.write_text("import time\ntime.sleep(60)\n", encoding="utf-8")
            status, res = request("POST", url)
            self.assertEqual((status, "didn't come to an end" in res["detail"]), (400, True))
            path.write_text("#" * 20_001, encoding="utf-8")
            self.assertIn("too long", request("POST", url)[1]["detail"])
            path.write_bytes("x = 'ü'".encode("latin-1"))
            self.assertIn("UTF-8", request("POST", url)[1]["detail"])
            self.assertEqual(request("POST", "/api/missions/1.S1/watch-script")[0], 400)

    def test_only_an_open_task_and_only_this_website(self):
        put("practice/players.py", players_script())
        status, res = request("POST", "/api/missions/1.P3/watch-script")
        self.assertEqual((status, "locked" in res["detail"]), (400, True))
        self.assertEqual(request("POST", "/api/missions/1.P3/watch-script", sec_fetch_site="cross-site")[0], 403)
        self.assertEqual(request("GET", "/api/missions/1.P3/watch-script")[0], 404)

    def test_the_tasks_with_a_film(self):
        self.assertEqual({i: m["script"] for i, m in MISSIONS.items() if "script" in m},
                         {"1.P1": "practice/bet.py", "1.P2": "practice/bets.py", "1.P3": "practice/players.py"})


if __name__ == "__main__":
    unittest.main()
