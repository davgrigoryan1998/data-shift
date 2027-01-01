"""Level 10 on a real Git repository with a Python of its own, the way a player builds it with the guides.

"GitHub" is a folder on this computer, and its public pages are a small dictionary, so nothing here needs the internet.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import duckdb

from tests import helpers
from tests.helpers import blocks, failed
from tests.solutions9 import PLAIN_V2
from tests.solutions10 import EVERY_RULE, STAFF_AND_CANCELLED, VOUCHER_TEST, VOUCHERS, WAREHOUSE_V2, WAREHOUSE_VOUCHERS, change
from datashift import game
from datashift.checks import level9, level10 as check
from datashift.content import MISSIONS
from datashift.paths import ROOT
from datashift.tools import new_project as shop

SMOKE, HELPERS, FIRST, NEWEST = blocks("10.3", "python")
GUIDE_TESTS = HELPERS + "\n\n" + FIRST + "\n\n" + NEWEST
FOUR = GUIDE_TESTS + STAFF_AND_CANCELLED
IMPORT, STATUSES, NEGATIVE = blocks("10.4", "python")
ALL = (change(FOUR, ("import csv\n", "import csv\n" + IMPORT)).split("\n\ndef test_cancelled")[0] + "\n\n" + STATUSES + "\n\n" + NEGATIVE + EVERY_RULE)
CI = blocks("10.5", "yaml")[0]
CD = CI + "\n" + blocks("10.6", "yaml")[0]
CATEGORIES = ("{table(daily)}\n", '<h2>By category</h2>\n{table(read("category_sales.csv"))}\n<h2>By day</h2>\n{table(daily)}\n')


def has_yaml() -> bool:
    """The players have PyYAML because of dbt. Here, it can also come from the dbt of the other tests."""
    try:
        import yaml  # noqa: F401
    except ImportError:
        return False
    return True


def add_yaml() -> None:
    dbt = Path(os.environ.get("DATASHIFT_DBT", "nowhere"))
    folder = dbt.parent.parent / "Lib/site-packages"
    if not has_yaml() and (folder / "yaml").is_dir():
        sys.path.append(str(folder))
        try:
            import yaml  # noqa: F401
        finally:
            sys.path.remove(str(folder))


add_yaml()


@unittest.skipUnless(shutil.which("git"), "Git is not installed")
class Repository(unittest.TestCase):
    pipeline = PLAIN_V2
    tests = ""
    files: dict = {}

    @classmethod
    def setUpClass(cls):
        cls.base = Path(tempfile.mkdtemp(prefix="datashift-ten-"))
        cls.home = cls.base / check.NAME
        cls.cloud = cls.base / "github.com/test-player" / f"{check.NAME}.git"
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(cls.home / ".venv")], check=True)
        cls.link = next(p for p in (cls.home / ".venv").rglob("site-packages")) / "extra.pth"
        real = os.environ.get("DATASHIFT_PYTEST")
        cls.link.write_text("\n".join([real or str(helpers.REPO / "tests/standin"), str(Path(duckdb.__file__).parent.parent)]))

    @classmethod
    def tearDownClass(cls):
        helpers.remove(cls.base)

    def setUp(self):
        helpers.fresh_root()
        for p in self.home.iterdir():
            if p.name != ".venv":
                helpers.remove(p)
        if self.cloud.exists():
            helpers.remove(self.cloud)
        config = self.base / "gitconfig"
        config.write_text("[user]\n\tname = Test Player\n\temail = player@example.com\n[init]\n\tdefaultBranch = master\n")
        for patch in (mock.patch.object(check, "HOME", self.home), mock.patch.object(check, "ask", self.ask),
                      mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(config), "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"})):
            patch.start()
            self.addCleanup(patch.stop)
        self.web = {}                                      # address → (status, text)
        self.files = shop.players_files({"number": 123456, "weeks": 3})
        for name, text in self.files.items():
            self.write(f"input/{name}", text)
        self.write("pipeline.py", self.pipeline)
        self.write("README.md", "# Fan shop\n")
        self.write(".gitignore", next(b for b in blocks("10.2") if ".venv/" in b) + "\nsite/\n")
        self.write("requirements.txt", next(b for b in blocks("10.2") if b.startswith("duckdb")))
        if self.tests:
            self.write(check.TESTS, self.tests)
        self.git("init", "-q", "-b", "main")
        self.commit("Add the fan shop pipeline")
        self.git("init", "-q", "--bare", "-b", "main", str(self.cloud))
        self.git("remote", "add", "origin", self.cloud.as_posix())
        self.git("push", "-q", "-u", "origin", "main")

    def ask(self, url):
        return self.web.get(url.split("?")[0], (404, ""))

    def write(self, name: str, text: str):
        (self.home / name).parent.mkdir(parents=True, exist_ok=True)
        (self.home / name).write_text(text, encoding="utf-8")

    def git(self, *args: str, at: Path | None = None) -> str:
        p = subprocess.run(["git", *args], cwd=at or self.home, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 0, f"git {args}\n{p.stdout}{p.stderr}")
        return p.stdout.strip()

    def commit(self, message: str):
        self.git("add", ".")
        self.git("commit", "-q", "-m", message)

    def pull_request(self, branch: str, number: int = 1, robot: str | None = "success"):
        """Push the branch, merge it on "GitHub" like the green button does, and get it back."""
        self.git("push", "-q", "-u", "origin", branch)
        there = self.base / "web"
        self.git("clone", "-q", self.cloud.as_posix(), str(there))
        self.git("merge", "-q", "--no-ff", f"origin/{branch}", "-m", f"Merge pull request #{number} from test-player/{branch}", at=there)
        self.git("push", "-q", at=there)
        helpers.remove(there)
        self.git("switch", "-q", "main")
        self.git("pull", "-q")
        if robot:
            self.robot(robot)

    def robot(self, conclusion: str | None, status: str = "completed"):
        self.web["https://api.github.com/repos/test-player/fan-shop-pipeline/actions/runs"] = (200, json.dumps({"workflow_runs": [
            {"path": ".github/workflows/ci.yml", "head_sha": self.git("rev-parse", "main"), "status": status, "conclusion": conclusion,
             "html_url": "https://github.com/test-player/fan-shop-pipeline/actions/runs/1"}]}))

    def passes(self, rep):
        self.assertEqual(failed(rep), [])
        self.assertTrue(rep.passed)

    def fails(self, rep, *says: str):
        """Exactly one line is red, and it says what helps."""
        bad = failed(rep)
        self.assertEqual(len(bad), 1, bad)
        for words in says:
            self.assertIn(words, " ".join(bad[0]))


class OwnRepositoryTest(Repository):
    def check(self):
        return check.own_repository({})

    def test_right(self):
        self.passes(self.check())
        self.write("pipeline.py", WAREHOUSE_V2)
        self.commit("Use DuckDB")
        self.git("push", "-q")
        self.passes(self.check())
        self.assertEqual(self.git("status", "--porcelain"), "")        # the game leaves nothing behind

    def test_first_steps(self):
        with mock.patch.object(check, "HOME", self.base / "nowhere"):
            self.fails(self.check(), "step 1")
            (ROOT / check.NAME).mkdir()
            self.fails(self.check(), "Move it one folder up")
        helpers.remove(self.home / ".git")
        self.fails(self.check(), "git init -b main")
        self.git("init", "-q", "-b", "main")
        self.fails(self.check(), "git commit")

    def test_a_folder_inside_another_repository(self):
        helpers.remove(self.home / ".git")
        self.git("init", "-q", at=self.base)
        self.addCleanup(helpers.remove, self.base / ".git")
        self.fails(self.check(), "of its own")

    def test_what_is_in_the_commit(self):
        self.git("rm", "-q", "--cached", "requirements.txt")
        self.git("commit", "-q", "-m", "Oops")
        self.fails(self.check(), "Not in the commit yet: requirements.txt")
        self.write("output/daily_sales.csv", "day\n")
        self.git("add", ".")
        self.git("add", "-f", "output")
        self.git("commit", "-q", "-m", "Everything")
        self.fails(self.check(), "`output/daily_sales.csv` is in the commit", "git rm -r -q --cached output")
        self.git("rm", "-r", "-q", "--cached", "output", "input")
        self.write(".gitignore", "output/\n.venv/\ninput/\n")
        self.commit("No data")
        self.fails(self.check(), "Without `input/`")

    def test_a_file_that_only_exists_here(self):
        self.write("pipeline.py", self.pipeline.replace("\nSTATUSES = {", "\nfrom rules import nothing\n\nSTATUSES = {"))
        self.write("rules.py", "nothing = 1\n")
        self.git("add", "pipeline.py")
        self.git("commit", "-q", "-m", "Forgot a file")
        bad = failed(self.check())
        self.assertTrue(any("rules" in d for _, d in bad), bad)

    def test_requirements(self):
        self.write("pipeline.py", "import yaml, polars\nfrom duckdb import sql\n" + self.pipeline)
        self.write("requirements.txt", "# my libraries\nduckdb==1.4.2  # the engine\npytest>=8\n")
        self.commit("More libraries")
        bad = failed(self.check())
        self.assertIn("`polars`, `pyyaml`", bad[0][1])
        self.write("requirements.txt", "duckdb\nPyYAML\npolars\n")
        self.commit("Write them down")
        self.assertIn("pip install -r requirements.txt", failed(self.check())[0][1])

    def test_wrong_numbers_are_still_wrong(self):
        self.write("pipeline.py", change(self.pipeline, (" or order[\"customer\"][\"email\"].endswith(\"@playline.example\")", "")))
        self.commit("Count everybody")
        self.assertIn("own staff", " ".join(d for _, d in failed(self.check())))

    def test_github(self):
        self.write("README.md", "# New\n")
        self.commit("Not pushed")
        self.fails(self.check(), "git push")
        self.git("remote", "remove", "origin")
        self.fails(self.check(), "github.com/new")
        for address in ("https://github.com/Anna-B/fan-shop-pipeline.git", "git@github.com:Anna-B/fan-shop-pipeline.git", "https://github.com/Anna-B/fan-shop-pipeline"):
            self.git("remote", "add", "origin", address)
            self.assertEqual(check._remote(), ("Anna-B", "fan-shop-pipeline"))
            self.assertEqual(check.addresses(True)[1], ("Live page", "https://anna-b.github.io/fan-shop-pipeline/"))
            self.git("remote", "remove", "origin")

    @unittest.skipUnless(shutil.which("powershell"), "needs Windows")
    def test_the_first_commands_of_the_guide(self):
        """Step 1 copies the project, also when the folder exists already."""
        (ROOT / "project/input").mkdir(parents=True)
        (ROOT / "project/pipeline.py").write_text("new")
        (ROOT / "project/input/rates.csv").write_text("new")
        target = ROOT.parent / check.NAME
        self.assertFalse(target.exists())
        self.addCleanup(lambda: helpers.remove(target))
        (target / "input").mkdir(parents=True)
        (target / "pipeline.py").write_text("old")
        p = subprocess.run(["powershell", "-NoProfile", "-Command", blocks("10.2")[0]], cwd=ROOT, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        self.assertEqual(p.stderr, "")
        self.assertEqual({(target / n).read_text() for n in ("pipeline.py", "input/rates.csv")}, {"new"})


class TestsTest(Repository):
    tests = FOUR

    def test_the_guide(self):
        self.passes(check.first_tests({}))
        self.write(check.TESTS, SMOKE)
        self.fails(check.first_tests({}), "at least 4")
        self.write(check.TESTS, SMOKE.replace("== 2", "== 3"))
        self.fails(check.first_tests({}), "1 of 1 failed", "`test_plus`")

    def test_messages_with_unusual_signs(self):
        """Windows would read these signs in another alphabet, and stop. That's what "-X utf8" in the helper is for."""
        self.write("pipeline.py", self.pipeline.replace("    main()\n", "    main()\n    print('✅ ❌ ” → €')\n"))
        self.passes(check.first_tests({}))
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
        p = subprocess.run([str(check._python()), "-m", "pytest", "tests"], cwd=self.home, capture_output=True, env=env)      # like in the player's terminal
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_impostors(self):
        self.write(check.TESTS, GUIDE_TESTS + STAFF_AND_CANCELLED.replace('== 1', '>= 1'))
        bad = failed(check.first_tests({}))
        self.assertEqual([label for label, _ in bad], [f"Impostor: it {check.BUGS[b]}" for b in ("staff", "status")])
        self.write(check.TESTS, ALL)
        self.passes(check.strong_tests({}))

    def test_tests_that_never_end(self):
        """On a busy computer, the tests can take too long. Then the game doesn't know if they notice a bug, and it must not say that they missed it."""
        real, slow = check.run_python, "bug-"

        def run(*args, cwd, **more):
            if cwd.name.startswith(slow):
                return check.Run(1, "", "", True)
            return real(*args, cwd=cwd, **more)

        self.write(check.TESTS, GUIDE_TESTS + STAFF_AND_CANCELLED)
        with mock.patch.object(check, "run_python", run):
            bad = failed(check.first_tests({}))
            self.assertEqual([label for label, _ in bad], [f"Impostor: it {what}" for what in check.FIRST_BUGS.values()])
            self.assertIn("weren't ready after 90 seconds", bad[0][1])
            self.assertIn("run the checks again", bad[0][1])
            self.assertEqual({detail for _, detail in bad[1:]}, {"This time, the tests weren't ready either."})
            slow = "twin"
            rep = check.first_tests({})
            self.fails(rep, "They also accept another pipeline", "weren't ready after 90 seconds")
            self.assertNotIn("say no to it", str(failed(rep)))

    def test_four_tests_are_not_enough(self):
        self.fails(check.strong_tests({}), "at least 10")
        more = "\n".join(f"\n\ndef test_again_{n}():\n    assert order()" for n in range(8))
        self.write(check.TESTS, FOUR + more)
        labels = [label for label, _ in failed(check.strong_tests({}))]
        self.assertEqual(labels, [f"Impostor: it {what}" for bug, what in check.BUGS.items() if bug not in check.FIRST_BUGS])

    def test_a_duckdb_solution(self):
        self.write("pipeline.py", WAREHOUSE_V2)
        self.write(check.TESTS, ALL)
        self.passes(check.strong_tests({}))

    def test_too_strict(self):
        self.write(check.TESTS, FOUR + '\n\ndef test_wording(tmp_path):\n    assert "1 orders on 1 days" in run(tmp_path, order()).stdout\n')
        self.fails(check.first_tests({}), "not your own wording", "`test_wording`")
        self.write(check.TESTS, "import sys\nsys.path.insert(0, '.')\nfrom pipeline import rate_for\n" + FOUR + "\n\ndef test_rate():\n    assert rate_for({}, 'EUR', '', '') == 1\n")
        self.fails(check.first_tests({}), "your own functions", "rate_for")

    def test_pytest_problems(self):
        self.write(check.TESTS, "x = 1\n")
        self.fails(check.first_tests({}), "found no tests")
        self.write(check.TESTS, "import jason\n" + FOUR)
        self.write("requirements.txt", "duckdb\npytest\njason\n")
        self.fails(check.first_tests({}), "No module named 'jason'")
        self.write("requirements.txt", "duckdb\n")
        self.fails(check.first_tests({}), "`pytest`")
        self.write("requirements.txt", "pytest\nduckdb\n")
        self.write(check.TESTS, FOUR)
        text = self.link.read_text()
        self.addCleanup(self.link.write_text, text)
        self.link.write_text("")
        self.fails(check.first_tests({}), "pytest isn't installed in this project")
        (self.home / check.TESTS).unlink()
        self.fails(check.first_tests({}), "create a folder `tests`")


class RobotTest(Repository):
    tests = FOUR

    def merged(self, yaml: str = CI, name: str = check.WORKFLOW, **more):
        self.git("switch", "-q", "-c", "add-ci")
        self.write(name, yaml)
        self.commit("Run the tests on GitHub")
        self.pull_request("add-ci", **more)

    def test_the_guide(self):
        self.fails(check.robot({}), "merged")
        self.merged()
        self.passes(check.robot({}))

    def test_what_github_says(self):
        self.merged(robot=None)
        rep = check.robot({})                       # a private repository
        self.passes(rep)
        self.assertIn("private", rep.items[-1]["detail"])
        self.robot("failure")
        self.fails(check.robot({}), "`failure`", "/actions/runs/1")
        self.robot(None, "in_progress")
        self.fails(check.robot({}), "still running")
        self.web = {k: (0, "") for k in self.web}
        self.passes(check.robot({}))
        self.robot("success")
        self.write("README.md", "# Newer\n")
        self.commit("Newer")
        self.fails(check.robot({}), "git push")
        self.git("push", "-q")
        self.fails(check.robot({}), "hasn't checked your newest commit")

    def test_without_a_pull_request(self):
        self.write(check.WORKFLOW, CI)
        self.commit("Straight to main")
        self.git("push", "-q")
        self.robot("success")
        self.fails(check.robot({}), "no merged pull request")
        self.git("commit", "-q", "--amend", "-m", "Run the tests on GitHub (#1)")       # squashed on GitHub
        self.git("push", "-q", "-f")
        self.robot("success")
        self.passes(check.robot({}))

    def test_a_file_that_only_exists_here(self):
        self.write(".gitignore", ".venv/\n*.txt\n*.csv\n")
        self.git("rm", "-r", "-q", "--cached", "input")
        self.write(check.TESTS, FOUR + '\n\ndef test_the_real_files(tmp_path):\n    assert (PIPELINE.parent / "input/rates.csv").exists()\n')
        self.merged()
        self.fails(check.robot({}), "aren't in the commit")

    def test_mistakes_in_the_workflow(self):
        self.merged()
        for yaml, says in ((CI.replace("    runs-on", "\truns-on"), "Line 10 starts with a tab"),
                           (CI.replace("    steps:", "   steps:"), "YAML can't read it"),
                           (CI.replace("  pull_request:\n", ""), "`pull_request:`"),
                           (CI.replace("      - uses: actions/checkout@v7\n", ""), "computer is empty"),
                           (CI.replace("      - run: python -m pytest", ""), "No step runs your tests"),
                           (CI.replace("-r requirements.txt", "pytest duckdb"), "No step installs your libraries")):
            if says.startswith("YAML") and not has_yaml():
                continue
            with self.subTest(says):
                self.write(check.WORKFLOW, yaml)
                self.commit(says)
                self.fails(check.robot({}), says)
        self.write(check.WORKFLOW, CI.replace("python -m pip", "pip").replace("run: python -m pytest", "run: |\n          pytest -q && python -c \"print('ok')\""))
        self.commit("Another way to write it")
        self.git("push", "-q")
        self.robot("success")
        self.passes(check.robot({}))
        with mock.patch.dict(sys.modules, {"yaml": None}):          # without PyYAML
            self.passes(check.robot({}))
            self.write(check.WORKFLOW, CI.replace("  pull_request:\n", ""))
            self.commit("One event is missing")
            self.fails(check.robot({}), "`pull_request:`")


class PublishTest(Repository):
    tests = FOUR
    report = change(blocks("10.6", "python")[0], CATEGORIES)

    def publish(self, yaml: str = CD, report: str | None = None):
        self.git("switch", "-q", "-c", "publish-report")
        self.write(check.WORKFLOW, yaml)
        self.write("report.py", report or self.report)
        self.commit("Publish the report after every merge")
        self.pull_request("publish-report", 2)

    def test_the_guide(self):
        self.publish()
        page = "https://test-player.github.io/fan-shop-pipeline/"
        self.fails(check.published({}), "Settings → Pages")
        subprocess.run([sys.executable, "pipeline.py", "--input", "input", "--output", "output"], cwd=self.home, check=True, capture_output=True)
        subprocess.run([sys.executable, "report.py"], cwd=self.home, check=True, capture_output=True)
        html = (self.home / "site/index.html").read_text(encoding="utf-8")
        self.web[page] = (200, html)
        self.passes(check.published({}))
        self.web[page] = (200, re.sub(r"€[\d,.]+", "€1.00", html))
        self.fails(check.published({}), "other numbers")
        self.web[page] = (0, "")
        self.passes(check.published({}))
        with mock.patch.dict(sys.modules, {"yaml": None}):
            self.passes(check.published({}))

    def test_mistakes(self):
        self.publish(report=blocks("10.6", "python")[0])
        self.fails(check.published({}), "Not on the page:")
        for yaml, says in ((CD.replace("    needs: test\n", ""), "needs: test"), (CD.replace("    if: github.ref == 'refs/heads/main'\n", ""), "from a pull request"),
                           (CD.replace("      id-token: write\n", ""), "id-token: write"), (CI, "upload-pages-artifact@v5"),
                           (CD.replace("      - run: python report.py\n", ""), "makes")):
            with self.subTest(says):
                self.write(check.WORKFLOW, yaml)
                self.commit(says)
                bad = failed(check.published({}))
                self.assertEqual(len(bad), 1, bad)
                self.assertIn(says, " ".join(bad[0]) if says != "makes" else bad[0][0] + "makes")

    def test_numbers_on_the_page(self):
        for text in ("€12,345.68", "12345.68 €", "12.345,68".replace(".", " ").replace(",", "."), "12\u202f346", "<b>12,346</b>"):
            self.assertTrue(check._has_number(text, 12345.678), text)
        for text in ("12,345.98", "112,345.68", "nothing", "12", "345.68"):
            self.assertFalse(check._has_number(text, 12345.678), text)


class VoucherTest(Repository):
    tests = FOUR
    fixed = VOUCHERS

    def test_the_whole_incident(self):
        self.git("switch", "-q", "-c", "vouchers")
        self.fails(check.failing_test_first({}), "no test yet that knows about vouchers")
        self.write(check.TESTS, FOUR + VOUCHER_TEST.replace("== 8", "== 9"))
        self.fails(check.failing_test_first({}), "for the right reason")
        self.write(check.TESTS, FOUR + VOUCHER_TEST)
        rep = check.failing_test_first({})
        self.passes(rep)
        ctx = {"mark": rep.extra["mark"]}
        self.commit("Add a failing test for vouchers")
        rep = check.vouchers_fixed(ctx)
        self.fails(rep, "`test_a_voucher_makes_the_order_cheaper`")
        self.assertNotIn("no_harm", rep.extra)
        self.write("pipeline.py", self.fixed)
        rep = check.vouchers_fixed(ctx)
        self.fails(rep, "Not on `main` yet: pipeline.py")
        self.assertTrue(rep.extra["no_harm"])
        self.commit("Calculate vouchers")
        self.git("switch", "-q", "main")
        self.git("switch", "-q", "vouchers")
        self.pull_request("vouchers", 3)
        self.passes(check.vouchers_fixed(ctx))
        self.fails(check.vouchers_fixed({"mark": {"pull_requests": 1}}), "no new merged pull request")

    def test_out_of_time_costs_no_trust(self):
        """A busy computer isn't a mistake: whatever the game had to stop, nobody loses trust for it. A test that really missed the bug still costs some."""
        late = check.Run(1, "", "", True)
        self.write(check.TESTS, FOUR + VOUCHER_TEST)
        self.write("pipeline.py", self.fixed)
        green, stopped = check.Tests(check.Run(0, "", "", False), 5, []), check.Tests(late, 0, [])
        caught = check.Tests(check.Run(1, "", "", False), 5, [("test_one_order", "assert")])
        for tests, harmless in (([stopped], True), ([green, *[stopped] * 4], True), ([green, *[caught] * 3, stopped], True), ([green, *[stopped] * 3, green], False)):
            with mock.patch.object(check, "_pytest", side_effect=tests), mock.patch.object(check, "_result", return_value=True):
                rep = check.vouchers_fixed({})
            self.assertFalse(rep.passed)
            self.assertEqual(rep.extra.get("no_harm", False), harmless, failed(rep))
        with mock.patch.object(check, "_pytest", return_value=green), mock.patch.object(check, "_pipeline", return_value=late):
            self.assertTrue(check.vouchers_fixed({}).extra["no_harm"])

    def test_half_a_fix(self):
        """Only one of the two tables, or only the example's 20 percent."""
        self.write(check.TESTS, FOUR + VOUCHER_TEST)
        self.write("pipeline.py", change(self.fixed, ('(order.get("voucher") or {}).get("percent", 0)', '(20 if "voucher" in order else 0)')))
        rep = check.vouchers_fixed({})
        self.assertIn("Orders with vouchers are right", [label for label, _ in failed(rep)])
        self.write("pipeline.py", change(self.fixed, ('(order.get("voucher") or {}).get("percent", 0)', 'order["voucher"]["percent"]')))
        self.fails(check.vouchers_fixed({}), "4 of 5 failed", "`test_one_order`: `KeyError: 'voucher'`")
        self.write(check.TESTS, FOUR)
        self.write("pipeline.py", self.fixed)
        self.fails(check.vouchers_fixed({}), "ignores vouchers")


class VoucherInDuckDBTest(VoucherTest):
    pipeline = WAREHOUSE_V2
    fixed = WAREHOUSE_VOUCHERS

    def test_half_a_fix(self):
        """The same with DuckDB would prove nothing new."""


class ContentTest(unittest.TestCase):
    def test_the_last_task_gives_the_last_title(self):
        total = sum(m["xp"] for m in MISSIONS.values())
        last = game.RANKS[-1][0]
        self.assertGreaterEqual(total, last)
        self.assertLess(total - MISSIONS[list(MISSIONS)[-1]]["xp"], last)

    def test_every_bug_is_a_real_one(self):
        """The impostor without a bug follows the brief, and every bug in the list is in its code."""
        code = check.IMPOSTOR.read_text(encoding="utf-8")
        self.assertEqual(len(check.BUGS), 20)
        self.assertEqual(set(re.findall(r'BUG [!=]= "(\w+)"|stop\("(\w+)"', code)) and
                         {a or b for a, b in re.findall(r'BUG [!=]= "(\w+)"|stop\("(\w+)"', code)}, set(check.BUGS) | {"voucher"})


if __name__ == "__main__":
    unittest.main()
