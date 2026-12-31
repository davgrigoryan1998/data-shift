"""The game sees your work (sees.py): follow the guides of Level 1 step by step, and look at what the page says after each one."""
import os
import re
import shutil
import subprocess
import sys
import time
import unittest
from unittest import mock

from tests import helpers
from tests.helpers import blocks
from tests.test_git_task import GitTaskTest as GitFolder, REPORT, commands, git
from tests.test_python_task import bet_script, bets_script, change, players_script
from tests.test_server import request
from datashift import game, plan, ready, sees
from datashift.checks import python_task as task
from datashift.content import MISSIONS
from datashift.paths import ROOT


def put(name: str, text: str) -> None:
    (ROOT / name).parent.mkdir(parents=True, exist_ok=True)
    (ROOT / name).write_text(text, encoding="utf-8")


class Looks(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root()
        sees.KEPT.clear()
        sees.BEFORE.clear()

    def look(self, mid: str) -> dict[int, dict]:
        return sees.look(mid)["steps"]

    def done(self, mid: str) -> list[int]:
        return [n for n, s in self.look(mid).items() if s["done"]]

    def text(self, mid: str, n: int, odd: bool | None = None) -> str:
        s = self.look(mid)[n]
        self.assertFalse(s["done"], s)
        if odd is not None:
            self.assertEqual(s["odd"], odd, s)
        self.assertEqual(s["text"].count("`") % 2, 0, s)
        return s["text"]


class ContentTest(unittest.TestCase):
    def test_the_steps_are_really_there(self):
        """Every number that the game looks at is a step of the guide, and says something about it."""
        helpers.fresh_root()
        with mock.patch.object(ready, "_db", return_value=(False, "off", None)), mock.patch.object(sees, "_duckdb_app", return_value=False):
            for mid in sees.TASKS:
                got = sees.look(mid)
                with self.subTest(mid):
                    self.assertTrue(got["steps"])
                    self.assertLessEqual(max(got["steps"]), plan.STEPS[mid])
                    self.assertFalse(any(s["done"] for s in got["steps"].values()), got)
                    self.assertGreaterEqual(got["every"], 3)

    def test_the_goals_are_the_ones_of_the_guide(self):
        code = (helpers.REPO / "datashift/sees.py").read_text(encoding="utf-8")
        for mid, goals in {"1.P1": ("`anna 30.0`", "`anna gets 30.00 euros`", "`ben gets 8.00 euros`"), "1.P2": ("`All stakes: 109.00`", "`Playline keeps: 8.30`", "`anna: 12.50`", "from `anna 5.0` to `dario 12.0`"), "1.P3": ("`30.0 26.0`",)}.items():
            for goal in goals:
                self.assertIn(goal, MISSIONS[mid]["body"])
                self.assertIn(goal, code)


class SmallAccidentsTest(Looks):
    """What costs a beginner the most time, and what the checks can't say before somebody presses the button."""

    def test_where_is_the_file(self):
        self.assertIn("There's no folder `practice` in your project yet", self.text("1.P1", 2, odd=False))
        (ROOT / "practice").mkdir()
        self.assertIn("There's no file `bet.py` in the folder `practice` yet", self.text("1.P1", 2, odd=False))
        put("bet.py", 'print("x")\n')
        self.assertIn("Move it into the folder `practice`", self.text("1.P1", 2, odd=True))
        (ROOT / "bet.py").unlink()
        put("practice/bet.py.txt", 'print("x")\n')
        self.assertIn("rename it to `practice/bet.py`", self.text("1.P1", 2, odd=True))
        (ROOT / "practice/bet.py.txt").unlink()
        put("practice/bet", 'print("x")\n')
        self.assertIn("without an ending", self.text("1.P1", 2, odd=True))

    @unittest.skipUnless(os.path.exists(__file__.upper()), "this computer sees a difference between small and capital letters")
    def test_a_folder_with_a_capital_letter(self):
        put("Practice/bet.py", 'print("Hello, Playline!")\n')
        got = self.look("1.P1")
        self.assertTrue(got[2]["done"])                 # the script is right, so the step is done
        said = self.text("1.P1", 3, odd=True)
        self.assertIn("The folder `Practice` must be called `practice`", said)
        command = re.search(r"terminal: `([^`]+)`", said).group(1)
        subprocess.run(command, cwd=ROOT, check=True, shell=True)
        self.assertEqual(os.listdir(ROOT / "practice"), ["bet.py"])
        self.assertIn("The goal is `anna 30.0`", self.text("1.P1", 3, odd=False))
        (ROOT / "practice/bet.py").rename(ROOT / "practice/Bet.py")
        said = self.text("1.P1", 3, odd=True)
        self.assertIn("The file `practice/Bet.py` must be called `bet.py`", said)
        subprocess.run(re.search(r"terminal: `([^`]+)`", said).group(1), cwd=ROOT, check=True, shell=True)
        self.assertEqual(os.listdir(ROOT / "practice"), ["bet.py"])

    def test_not_saved(self):
        put("practice/bet.py", "")
        self.assertIn("Press **Ctrl+S**", self.text("1.P1", 2, odd=True))
        put("practice/bet.py", "stake = 5\n")
        self.assertIn("it shows nothing", self.text("1.P1", 2, odd=True))

    def test_the_same_file_runs_only_once(self):
        put("practice/bet.py", 'print("Hello")\n')
        with mock.patch.object(task, "run_script", wraps=task.run_script) as run:
            self.look("1.P1")
            self.look("1.P1")
            self.assertEqual(run.call_count, 1)
            put("practice/bet.py", 'print("Hello, Playline!")\n')
            self.assertIn("Hello, Playline!", self.look("1.P1")[2]["text"])
            self.assertEqual(run.call_count, 2)

    def test_a_loop_without_an_end(self):
        put("practice/bet.py", "while True:\n    pass\n")
        with mock.patch.object(task, "SECONDS", 1):
            self.assertIn("a loop that never ends", self.text("1.P1", 2, odd=True))


class PracticeTest(Looks):
    def test_1P1(self):
        hello, values, sentence, iff, _ = blocks("1.P1", "python")
        for code, done in ((hello, [2]), (values, [2, 3]), (change(values, ("print(player, money)\n", sentence)), [2, 3, 4])):
            put("practice/bet.py", code)
            self.assertEqual(self.done("1.P1"), done)
        self.assertIn("isn't broken yet", self.text("1.P1", 5))
        put("practice/bet.py", change(values, ("print(player, money)\n", sentence.replace("money", "mony"))))
        self.assertEqual(self.done("1.P1"), [5])
        self.assertIn("mony", self.look("1.P1")[5]["text"])
        self.assertIn("Do you mean `money`?", self.text("1.P1", 6, odd=True))
        put("practice/bet.py", iff)
        self.assertEqual(self.done("1.P1"), [2, 3, 4, 6])
        self.assertIn("The goal is `ben gets 8.00 euros`", self.text("1.P1", 7))
        put("practice/bet.py", bet_script())
        self.assertEqual(self.done("1.P1"), [2, 3, 4, 6, 7])

    def test_a_typo_is_not_on_purpose(self):
        """Step 5 is "break it on purpose". A slip on the way there gives the same error, and no tick."""
        for code in ("print(Hello)\n", change(blocks("1.P1", "python")[1], ("print(player, money)", "print(player, mony)"))):
            put("practice/bet.py", code)
            self.assertEqual(self.done("1.P1"), [])
            self.assertIn("NameError", self.text("1.P1", 2, odd=True))

    def test_what_a_later_step_makes_unnecessary(self):
        put("practice/bet.py", bet_script())
        self.assertEqual([n for n, s in self.look("1.P1").items() if s["gone"]], [5])
        put("practice/players.py", players_script())
        self.assertEqual([n for n, s in self.look("1.P3").items() if s["gone"]], [2])
        with mock.patch.object(ready, "_db", return_value=(False, "off", None)):
            self.assertEqual([n for n, s in self.look("1.3").items() if s["gone"]], [1])
            self.assertFalse(any(s["gone"] for s in self.look("1.5").values()))      # 16 games are still missing, also when step 3 is done

    def test_an_if_that_is_wrong(self):
        iff = blocks("1.P1", "python")[3]
        put("practice/bet.py", change(iff, ("money = 0", "money = stake")))
        self.assertIn('`status = "lost"`', self.text("1.P1", 6, odd=True))
        put("practice/bet.py", change(iff, ('status = "won"\n', 'result = "won"\n'), ('if status ==', 'if result ==')))
        self.assertIn("a line `status = …`", self.text("1.P1", 6))

    def test_1P2(self):
        bets, take, each, _, total, kept, _, counts, _ = blocks("1.P2", "python")
        for n, code in enumerate((bets, bets + take, bets + each, bets + total, bets + total + kept, "\n".join([bets, total, kept, counts]), bets_script()), 1):
            put("practice/bets.py", code)
            self.assertEqual(self.done("1.P2"), list(range(1, n + 1)))
        put("practice/bets.py", bets + change(total, ("+=", "=")))
        self.assertIn("only the last bet", self.text("1.P2", 4, odd=True))
        put("practice/bets.py", bets + change(total, ("total = 0\nfor bet in bets:\n", "for bet in bets:\n    total = 0\n")))
        self.assertIn("only the last bet", self.text("1.P2", 4, odd=True))
        put("practice/bets.py", change(bets_script(), ("stakes.get(player, 0) + bet", "0 + bet")))
        said = self.text("1.P2", 7, odd=True)
        self.assertIn("`anna`", said)
        self.assertNotIn("`carla`, `eva`", said)

    def test_1P3(self):
        function, chance, imports, now, make, _, _, main = blocks("1.P3", "python")
        put("practice/players.py", function)
        self.assertEqual(self.done("1.P3"), [1])
        put("practice/players.py", change(function, ("return result", "print(result)")))
        self.assertEqual(self.done("1.P3"), [2])
        put("practice/players.py", chance)
        self.assertEqual(self.done("1.P3"), [1, 3])
        put("practice/players.py", change(chance, ("import random\n", "import random\n" + imports)) + "\n" + now)
        self.assertEqual(self.done("1.P3"), [1, 3, 4])
        top = change(chance[:chance.index("\nprint")], ("import random\n", "import random\n" + imports))
        put("practice/players.py", top + "\n" + make)
        self.assertIn("still a `...`", self.text("1.P3", 5, odd=True))
        whole = players_script()
        put("practice/players.py", whole[:whole.index("def main")])
        self.assertEqual(self.done("1.P3"), [1, 3, 4, 5])
        self.assertIn("no function `main`", self.text("1.P3", 6))
        put("practice/players.py", whole)
        self.assertEqual(self.done("1.P3"), [1, 3, 4, 5, 6])


class TryTest(unittest.TestCase):
    """1.3 and 1.5: the player tries every piece of the generator, long before there's something in the database."""

    def setUp(self):
        helpers.fresh_root("generator")

    def says(self, mid: str, n: int, says: str) -> None:
        """What the line shows, and what the guide shows: the same values in the same places."""
        said = helpers.try_it(helpers.tries(mid)[n])
        self.assertRegex(said, says)
        self.assertTrue([b for b in blocks(mid) if re.match(says, b)], says)

    def test_1_3(self):
        connect, table, make, main = blocks("1.3", "python")
        put("generator/generate.py", connect)
        self.assertEqual(helpers.try_it(["generator/generate.py"]), "")
        put("generator/generate.py", connect + "\n\n" + table)
        self.assertIn("name 'make_players' is not defined", helpers.try_it(helpers.tries("1.3")[0]))
        put("generator/generate.py", "\n\n".join([connect, table, make]))
        self.assertEqual(len(helpers.tries("1.3")), 1)
        self.says("1.3", 0, r"^\[\(1, '\w+1', 'player1@[\w.]+', '\w+', '\w+', datetime\.datetime\(202\d, ")

    def test_1_5(self):
        """In step 3 and 4, main() is still the old one, and it stays silent."""
        new = helpers.generator("1.5")
        put("generator/generate.py", new[:new.index("def main():")] + blocks("1.3", "python")[-1])
        self.assertEqual(len(helpers.tries("1.5")), 2)
        self.says("1.5", 0, r"^\(1, [123], \d+, [\d.]+, [\d.]+, '\w+', datetime\.datetime\(202\d, ")
        self.says("1.5", 1, r"^\(1, [123], [\d.]+, '(deposit|withdrawal|bonus)', datetime\.datetime\(202\d, ")
        put("generator/generate.py", new.replace("    return (transaction_id", "    x = (transaction_id"))
        self.assertEqual(helpers.try_it(helpers.tries("1.5")[1]), "None")


    def test_1_B(self):
        """The help of the script shows the options, and it never gets as far as the database."""
        put("generator/generate.py", helpers.generator("1.B"))
        said = " ".join(helpers.try_it(["generator/generate.py", "--help"]).split())
        shown = next(b for b in blocks("1.B") if b.startswith("usage: "))
        self.assertTrue(said.startswith(" ".join(shown.split())), said)


class GeneratorTest(Looks):
    """The game reads the generator, and never starts it."""

    def setUp(self):
        super().setUp()
        self.asked = mock.patch.object(sees, "answers", return_value=False).start()
        self.addCleanup(mock.patch.stopall)

    def test_1_3(self):
        pieces, code = blocks("1.3", "python"), ""
        for n, piece in enumerate(pieces, 2):
            code += piece + "\n\n"
            put("generator/generate.py", code)
            self.assertEqual(self.done("1.3"), list(range(2, n + 1)))
        self.assertIn("Your database is off", self.text("1.3", 6, odd=True))
        put("generator/generate.py", change(code, ('if __name__ == "__main__":\n    main()\n', "")))
        self.assertIn("nothing starts it", self.text("1.3", 5, odd=True))
        put("generator/generate.py", change(code, ("def connect():", "def connect()")))
        said = self.text("1.3", 2, odd=True)
        self.assertIn("Python can't read line 13", said)

    def test_the_files_do_not_wait_for_a_database_that_is_off(self):
        for _ in range(3):
            self.assertIn("Your database is off", self.text("1.5", 6, odd=True))
        self.assertEqual(self.asked.call_count, 1)
        sees.BEFORE["off until"] = 0
        self.look("1.5")
        self.assertEqual(self.asked.call_count, 2)

    def test_the_script_never_starts(self):
        put("generator/generate.py", helpers.generator("1.5") + '\nopen("it_ran", "w")\n')
        self.look("1.3")
        self.look("1.5")
        self.assertFalse((ROOT / "it_ran").exists())

    def test_1_5(self):
        put("generator/generate.py", helpers.generator("1.3"))
        self.assertEqual(self.done("1.5"), [])
        self.assertIn("still the old one", self.text("1.5", 5))
        good = helpers.generator("1.5")
        put("generator/generate.py", good)
        self.assertEqual(self.done("1.5"), [1, 2, 3, 4, 5])
        for n, old, new, says in (
                (1, "CREATE TABLE bets (", "CREATE TABLE bet (", "no `CREATE TABLE bets`"), (2, '    (20, "Copa America", "football", 0.50),\n', "", "19 games so far, so 1 more"), (2, "(20, ", "(19, ", "the number `19`"),
                (2, '"Copa America"', '"La Liga"', "the name `La Liga`"), (2, '(20, "Copa America", "football", 0.50)', '(20, "Copa America", 0.50)', "This one has 3"), (4, "def make_transaction(transaction_id, players, now)", "def make_transaction(transaction_id, players)", "gets 2 values"),
                (4, "round(random.uniform(5, 500), 2), kind", "kind", "gives back 4 values")):
            with self.subTest(says):
                put("generator/generate.py", change(good, (old, new)))
                self.assertIn(says, self.text("1.5", n))
        four = blocks("1.5", "python")[1]
        put("generator/generate.py", helpers.generator("1.3").replace("def main():", four + "\n\ndef main():"))
        self.assertIn("4 games so far, so 16 more to go", self.text("1.5", 2, odd=False))


class FilesTest(Looks):
    def test_a_query_in_a_file(self):
        for mid, n, name in (("1.S2", 6, "sql/1.S2_bets_by_status.sql"), ("1.S3", 6, "sql/1.S3_deposits_per_player.sql"), ("1.8", 5, "sql/1.8_top_players.sql")):
            with self.subTest(mid):
                self.assertIn(name, MISSIONS[mid]["body"] + " ".join(MISSIONS[mid]["objectives"]))
                self.assertIn(name, self.text(mid, n, odd=False))
                put(name + ".txt", "SELECT 1;\n")
                self.text(mid, n, odd=True)
                put(name, "")
                self.assertIn("still empty", self.text(mid, n, odd=True))
                put(name, "-- later\n")
                self.assertIn("no `SELECT`", self.text(mid, n, odd=True))
                put(name, "SELECT 1;\n")
                self.assertEqual(self.done(mid), [n])

    def test_the_database_files(self):
        with mock.patch.object(ready, "_db", return_value=(False, "off", None)):
            put(".env.txt", "x")
            self.assertIn("There's a file `.env.txt`", self.text("1.2", 2, odd=True))
            env = next(b for b in blocks("1.2") if "POSTGRES_USER" in b)
            put(".env", env)
            self.assertIn("still has the password from this page", self.text("1.2", 2, odd=True))
            put(".env", env.replace("change-me-to-something-long", ""))
            self.assertIn("no value for `POSTGRES_PASSWORD`", self.text("1.2", 2, odd=True))
            put(".env", env.replace("change-me-to-something-long", "very-secret-word"))
            compose = blocks("1.2", "yaml")[0]
            put("docker-compose.yml", compose.replace("    image", "\timage"))
            self.assertIn("Line 3 of `docker-compose.yml` begins with a tab", self.text("1.2", 3, odd=True))
            put("docker-compose.yml", compose.replace("      - db-data:/var/lib/postgresql/data\n", ""))
            self.assertIn("no volume", self.text("1.2", 3, odd=True))
            put("docker-compose.yml", compose)
            self.assertEqual(self.done("1.2"), [2, 3])
            self.assertNotIn("very-secret-word", str(self.look("1.2")))


@unittest.skipUnless(shutil.which("git"), "Git is not installed")
class GitTest(Looks):
    def test_1G(self):
        GitFolder.setUp(self)
        report = blocks("1.G", "sql")[0]
        self.assertEqual(self.done("1.G"), [])
        after = {}
        for n, block in ((n, b) for n, part in re.findall(r"^## Step (\d)\..*?\n(.*?)(?=^## |\Z)", MISSIONS["1.G"]["body"], re.S | re.M) for lang, b in re.findall(r"^```(\w*)[^\n]*\n(.*?)^```", part, re.S | re.M) if not lang):
            for args in commands(block):
                if args[0] == "config" and len(args) == 2:
                    continue
                if args[0] == "diff":
                    put("sql/1.S2_bets_by_status.sql", "")
                    self.assertIn("`git restore` brings it back", self.text("1.G", 4))
                if args[:2] == ["add", "sql/1.G_bets_by_country.sql"]:
                    self.assertIn("there's no file `sql/1.G", self.text("1.G", 5))
                    REPORT.write_text(report)
                    self.assertIn("Now it needs a commit", self.text("1.G", 5))
                index = ROOT / ".git/index"
                git(*args)
                before = index.stat().st_mtime_ns
                if args[0] == "add" and n == "3":
                    self.assertIn("files are chosen", self.text("1.G", 3))
                after[int(n)] = self.done("1.G")
                self.assertEqual(index.stat().st_mtime_ns, before)          # it only looks
                self.assertFalse((ROOT / ".git/index.lock").exists())
        self.assertEqual(after, {1: [1], 2: [1], 3: [1, 3], 4: [1, 3, 4], 5: [1, 3, 4, 5], 6: [1, 3, 4, 5, 6], 7: [1, 3, 4, 5, 6, 7]})
        self.assertIn("the branch is gone", self.look("1.G")[7]["text"])

    def test_the_password(self):
        GitFolder.setUp(self)
        git("add", "-f", ".env")
        self.assertIn("Stop: `.env` is chosen", self.text("1.G", 3, odd=True))


class PageTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("practice")
        game.save(game.load())

    def test_the_endpoint(self):
        put("practice/bet.py", 'print("Hello, Playline!")\n')
        with mock.patch.object(game, "_require_open"):
            code, got = request("POST", "/api/missions/1.P1/sees")
            self.assertEqual((code, got["steps"]["2"]["done"], got["every"]), (200, True, 3))
            self.assertEqual(request("POST", "/api/missions/1.S1/sees")[0], 400)
        self.assertEqual(request("POST", "/api/missions/1.P1/sees")[0], 400)              # still locked
        self.assertEqual(request("GET", "/api/missions/1.P1/sees")[0], 404)
        self.assertEqual(request("POST", "/api/missions/1.P1/sees", sec_fetch_site="cross-site")[0], 403)

    def test_the_page_knows_which_tasks(self):
        s = game.load()
        self.assertTrue(game._public_mission(s, MISSIONS["1.P1"])["sees"])
        self.assertFalse(game._public_mission(s, MISSIONS["1.S1"])["sees"])


@unittest.skipUnless(os.environ.get("DATASHIFT_DOCKER"), "needs DATASHIFT_DOCKER=1")
class DatabaseTest(Looks):
    @classmethod
    def setUpClass(cls):
        helpers.fresh_root()
        helpers.start_postgres(cls)

    def setUp(self):
        env = (ROOT / ".env").read_text()
        super().setUp()
        put(".env", env)

    def generate(self, task_: str) -> None:
        put("generator/generate.py", helpers.generator(task_))
        subprocess.run([sys.executable, "generator/generate.py"], cwd=ROOT, check=True, capture_output=True, timeout=120)

    def test_the_way(self):
        self.assertIn(4, self.done("1.2"))
        self.assertIn("doesn't see DBeaver", self.text("1.2", 6))
        import psycopg
        from datashift.checks.base import conn_params
        with psycopg.connect(**conn_params(), application_name="DBeaver 25.3.1 - Main"):
            self.assertIn(6, self.done("1.2"))
        self.assertIn("(.venv)", self.text("1.3", 1))
        self.assertIn("no table `players`", self.text("1.3", 6))
        self.generate("1.3")
        self.assertIn("1,000 players are in your database. Now run the script a second time", self.text("1.3", 6))
        self.generate("1.3")
        self.assertEqual(self.done("1.3"), [2, 3, 4, 5, 6])
        self.assertIn("no table `games`", self.text("1.5", 6))
        self.generate("1.5")
        self.assertEqual(self.done("1.5"), [1, 2, 3, 4, 5, 6])
        self.assertIn("1,000 players, 20 games, 100,000 bets, 2,000 transactions", self.look("1.5")[6]["text"])
        began = time.perf_counter()
        self.look("1.5")
        self.assertLess(time.perf_counter() - began, 1.5)


if __name__ == "__main__":
    unittest.main()
