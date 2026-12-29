"""Task 1.G on real Git repositories: the guide's own commands, and the ways it usually goes wrong.

Every repository lives in the temporary project folder and has its own Git settings, so your repository and your
Git configuration are never touched.
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import helpers
from tests.helpers import REPO, blocks, failed
from datashift.checks import git_task
from datashift.paths import ROOT

REPORT = ROOT / git_task.REPORT


def git(*args: str, ok: bool = True) -> str:
    p = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if (p.returncode == 0) != ok:
        raise AssertionError(f"git {args}: {p.returncode}\n{p.stdout}{p.stderr}")
    return p.stdout + p.stderr


def commands(text: str) -> list[list[str]]:
    """The git commands in a guide's code block, split the way a terminal does it."""
    return [[a or b for a, b in re.findall(r'"([^"]*)"|(\S+)', line)][1:] for line in text.splitlines() if line.startswith("git ")]


@unittest.skipUnless(shutil.which("git"), "Git is not installed")
class GitTaskTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("generator", "practice", "sql")
        config = Path(tempfile.mkdtemp(prefix="datashift-gitconfig-")) / "config"
        self.addCleanup(shutil.rmtree, config.parent, True)
        env = mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(config), "GIT_CONFIG_NOSYSTEM": "1", "GIT_PAGER": "cat"})
        env.start()
        self.addCleanup(env.stop)
        # The project as a new player has it: one old commit, on a main line that isn't called "main".
        git("init", "-q", "-b", "our-main-line")
        shutil.copy(REPO / ".gitignore", ROOT / ".gitignore")
        git("add", ".gitignore", "inbox")
        git("-c", "user.name=Game", "-c", "user.email=game@example.com", "commit", "-q", "-m", "The game")
        (ROOT / ".env").write_text("POSTGRES_PASSWORD=test-only\n")
        (ROOT / "docker-compose.yml").write_text("services:\n")
        (ROOT / "generator/generate.py").write_text("print('hi')\n")
        (ROOT / "sql/1.S2_bets_by_status.sql").write_text("SELECT status, count(*) AS bets\nFROM bets\nGROUP BY status;\n")
        (ROOT / "sql/1.S3_deposits_per_player.sql").write_text("SELECT 3;\n")
        for name in ("bet", "bets", "players"):
            (ROOT / f"practice/{name}.py").write_text(f"print('{name}')\n")

    def check(self):
        return git_task.saved_with_git({})

    def first_commit(self, *extra: str):
        git("config", "--global", "user.name", "Test Player")
        git("config", "--global", "user.email", "player@example.com")
        git("add", *extra, "docker-compose.yml", "generator", "practice", "sql")
        git("commit", "-q", "-m", "Save my work")

    def save_report(self, text: str = "SELECT 1;\n"):
        REPORT.write_text(text)
        git("add", "sql")
        git("commit", "-q", "-m", "Add a report of bets by country")

    def only_failure(self, says: str):
        bad = failed(self.check())
        self.assertEqual(len(bad), 1, bad)
        self.assertIn(says, bad[0][1])

    def test_follow_the_guide(self):
        """Run every command of the guide in its order, and do what it says between them."""
        report = blocks("1.G", "sql")[0]
        query = (ROOT / "sql/1.S2_bets_by_status.sql").read_text()
        said = {}
        done = []
        for block in blocks("1.G"):
            for args in commands(block):
                if args[:2] == ["config", "user.name"] or args[:2] == ["config", "user.email"]:
                    self.assertEqual(git(*args, ok=False), "")  # "if you see nothing"
                    continue
                if args[0] == "diff":
                    (ROOT / "sql/1.S2_bets_by_status.sql").write_text("")
                if args[:2] == ["add", "sql/1.G_bets_by_country.sql"]:
                    REPORT.write_text(report)
                if args[:2] == ["switch", "-"]:
                    self.assertTrue(REPORT.exists())
                if args[0] == "merge":
                    self.assertFalse(REPORT.exists())  # "the new report isn't there"
                    self.assertFalse(self.check().passed)
                out = git(*args)
                said.setdefault(args[0], []).append(out)
                done.append(args[0])
                if args[0] == "restore":
                    self.assertEqual((ROOT / "sql/1.S2_bets_by_status.sql").read_text(), query)
        self.assertEqual(done, ["config", "config", "status", "add", "status", "commit", "diff", "restore", "switch", "add",
                                "commit", "switch", "merge", "log", "branch"])
        # What the guide promises on the screen.
        self.assertIn("Untracked files:", said["status"][0])
        shown = next(b for b in blocks("1.G") if "Untracked files" in b).split("committed)\n")[1].split()
        self.assertEqual(said["status"][0].split("committed)\n")[1].split("\n\n")[0].split(), shown)
        self.assertIn("Changes to be committed:", said["status"][1])
        self.assertNotIn(".env", said["status"][0] + said["status"][1])
        self.assertIn("7 files changed", said["commit"][0])
        self.assertIn("-FROM bets", said["diff"][0])
        self.assertIn("Switched to a new branch 'try/bets-by-country'", said["switch"][0])
        self.assertIn("Fast-forward", said["merge"][0])
        self.assertEqual([line.split(" ", 1)[1] for line in said["log"][0].splitlines()][:2],
                         ["Add a report of bets by country", "Add the database, the data generator and my first reports"])
        self.assertTrue(REPORT.exists())
        rep = self.check()
        self.assertEqual(failed(rep), [])
        self.assertTrue(rep.passed)

    def test_every_step_that_is_missing_gets_its_own_message(self):
        self.assertEqual(len(failed(self.check())), 2)  # nothing saved, no report
        self.assertIn("git add docker-compose.yml generator/generate.py sql/1.S2_bets_by_status.sql", failed(self.check())[0][1])
        self.first_commit()
        self.only_failure("Make a branch")
        git("switch", "-q", "-c", "try/idea")
        REPORT.write_text("SELECT 1;\n")
        self.only_failure("not in a commit")
        self.save_report()
        self.only_failure("Go back with `git switch our-main-line`, then run `git merge try/idea`")
        git("switch", "-q", "-")
        self.only_failure("Run `git merge try/idea`")
        git("merge", "-q", "try/idea")
        self.assertTrue(self.check().passed)
        git("switch", "-q", "try/idea")
        self.only_failure("on the branch `try/idea` again")
        git("switch", "-q", "-")
        (ROOT / "generator/generate.py").write_text("print('changed')\n")
        self.only_failure("generator/generate.py")
        git("checkout", "-q", "generator")
        (ROOT / "practice/new.py").write_text("")
        self.only_failure("practice/new.py")

    @unittest.skipUnless(os.path.exists(__file__.upper()), "this computer sees a difference between small and capital letters")
    def test_a_folder_with_a_capital_letter(self):
        """`git add practice` skips a folder `Practice`, and says nothing."""
        for name in ("practice", "generator"):
            (ROOT / name).rename(ROOT / name.capitalize())
        self.first_commit()
        self.assertNotIn("bet.py", git("ls-files"))
        bad = dict(failed(self.check()))
        self.assertIn("The folder `Generator` must be called `generator`", bad["Your database setup, your generator and your reports are in a commit"])
        self.assertIn("Then run `git add generator/generate.py`", bad["Your database setup, your generator and your reports are in a commit"])
        (ROOT / "Generator").rename(ROOT / "generator")
        git("add", "generator")
        git("commit", "-q", "-m", "Add the generator")
        git("switch", "-q", "-c", "try/idea")
        self.save_report()
        git("switch", "-q", "-")
        git("merge", "-q", "try/idea")
        self.only_failure("The folder `Practice` must be called `practice`")
        self.only_failure("Practice/")
        # Whoever added it with its capital letter has saved everything, and that's fine too
        git("add", "Practice")
        git("commit", "-q", "-m", "Add my practice scripts")
        self.assertEqual(failed(self.check()), [])

    def test_saved_on_the_main_line_can_still_be_repaired(self):
        self.first_commit()
        self.save_report()
        self.only_failure("saved directly on `our-main-line`")
        git("switch", "-q", "-c", "try/second-go")
        self.save_report("SELECT 2;\n")
        (ROOT / "generator/new.py").write_text("")
        git("switch", "-q", "-")
        git("add", "generator")
        git("commit", "-q", "-m", "Meanwhile, on the main line")
        self.assertIn("ort", git("merge", "--no-edit", "try/second-go"))  # a real merge commit, not a fast-forward
        self.assertEqual(failed(self.check()), [])

    def test_the_password_in_git(self):
        self.first_commit("-f", ".env")
        self.assertIn("git rm --cached .env", dict(failed(self.check()))["`.env` isn't in Git"])
        git("rm", "-q", "--cached", ".env")
        git("commit", "-q", "-m", "Take the password out")
        item = next(c for c in self.check().items if c["label"] == "`.env` isn't in Git")
        self.assertTrue(item["ok"])
        self.assertIn("change that password", item["detail"])

    def test_a_pull_request_counts_as_a_merge(self):
        self.first_commit()
        other = Path(tempfile.mkdtemp(prefix="datashift-remote-"))
        self.addCleanup(helpers.remove, other)
        git("clone", "-q", "--bare", ".", str(other))
        git("remote", "add", "origin", str(other))
        git("switch", "-q", "-c", "try/idea")
        self.save_report()
        git("push", "-q", "origin", "try/idea:our-main-line")  # merged on GitHub
        git("switch", "-q", "our-main-line")
        git("pull", "-q", "origin", "our-main-line")
        self.assertEqual(failed(self.check()), [])

    def test_no_repository_and_no_compose_file(self):
        (ROOT / "docker-compose.yml").unlink()  # Plan B: Postgres without Docker
        git("config", "--global", "user.name", "Test Player")
        git("config", "--global", "user.email", "player@example.com")
        helpers.remove(ROOT / "practice")       # a player who did Level 1 before it had Python tasks
        git("add", "generator", "sql")
        git("commit", "-q", "-m", "Save my work")
        self.only_failure("Make a branch")
        helpers.remove(ROOT / ".git")
        self.only_failure("git init")

    def test_the_check_changes_nothing(self):
        self.first_commit()
        (ROOT / "generator/generate.py").write_text("print('hi')\n")  # same text, new time: Git would refresh its index
        before = {p: (p.stat().st_mtime_ns, p.stat().st_size) for p in (ROOT / ".git").rglob("*") if p.is_file()}
        self.check()
        self.assertEqual({p: (p.stat().st_mtime_ns, p.stat().st_size) for p in (ROOT / ".git").rglob("*") if p.is_file()}, before)


if __name__ == "__main__":
    unittest.main()
