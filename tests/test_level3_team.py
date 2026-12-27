"""Task 3.G with real Git: the guide's own commands from the first to the last, what usually goes wrong, the graph, and Git's errors in plain words.

Both repositories live in the temporary project folder and have their own Git settings.
"""
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import helpers
from tests.helpers import blocks, failed
from tests.test_git_task import commands
from datashift import giterrors, pasted, teamwork
from datashift.checks import level3_team as checks
from datashift.game import MISSIONS
from datashift.paths import ROOT
from datashift.tools import team_repo

HOME, SHARED = team_repo.HOME, team_repo.SHARED
GUIDE = MISSIONS["3.G"]["body"]
REVENUE, BY_GAME, WINS = (HOME / name for name in (team_repo.REVENUE, team_repo.BY_GAME, team_repo.WINS))
BOTH, GAMES = (re.search(r"```sql\n(.*?)\n```", hint["text"], re.S)[1] for hint in MISSIONS["3.G"]["hints"])
MESSAGES = {part.partition("\n")[0]: part.partition("\n")[2].rstrip() for part in (Path(__file__).parent / "git.txt").read_text(encoding="utf-8").split("\n## ")[1:]}
EUROS = GAMES.replace(" / 100.0", "")       # by_game.sql before Sam's second change


def git(*args: str, ok: bool = True, at: Path = HOME) -> str:
    p = subprocess.run(["git", *args], cwd=at, capture_output=True, text=True, encoding="utf-8")
    if (p.returncode == 0) != ok:
        raise AssertionError(f"git {args}: {p.returncode}\n{p.stdout}{p.stderr}")
    return p.stdout + p.stderr


def tool(*args: str) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = team_repo.main(*args)
    return code, out.getvalue()


def report() -> str:
    p = subprocess.run([sys.executable, "-X", "utf8", "report.py"], cwd=HOME, capture_output=True, text=True, encoding="utf-8")
    return p.stdout + p.stderr


def change(file: Path, old: str, new: str) -> None:
    text = file.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise AssertionError(f"{old!r} is there {text.count(old)} times:\n{text}")
    file.write_text(text.replace(old, new), encoding="utf-8")


def own_change() -> None:
    change(REVENUE, "    FROM bets\n", "    FROM bets\n    WHERE is_test = 0\n")
    change(REVENUE, "AS bets,\n", "AS bets,\n    sum(stake) AS staked,\n")


def solve(sql: str = BOTH, columns: str = "    sum(stake) AS staked,\n    count(DISTINCT player_id) AS players,\n") -> None:
    """Both places in revenue.sql, answered by hand."""
    text = re.sub(r"WITH counted AS \(.*?\n\)", lambda m: sql, REVENUE.read_text(encoding="utf-8"), count=1, flags=re.S)
    text = re.sub(r"<{7} HEAD\n    sum\(stake\).*?>{7} \S+\n", lambda m: columns, text, count=1, flags=re.S)
    REVENUE.write_text(text, encoding="utf-8")


@unittest.skipUnless(shutil.which("git"), "Git is not installed")
class TeamTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("data")
        self.assertTrue(HOME.is_relative_to(Path(tempfile.gettempdir()).resolve()), HOME)          # never the player's own copy
        self.clear()
        self.addCleanup(self.clear)
        config = Path(tempfile.mkdtemp(prefix="datashift-gitconfig-")) / "config"
        config.write_text("[user]\n\tname = Test Player\n\temail = player@example.com\n[core]\n\tautocrlf = true\n", encoding="utf-8")
        self.addCleanup(shutil.rmtree, config.parent, True)
        env = mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(config), "GIT_CONFIG_NOSYSTEM": "1", "GIT_PAGER": "cat", "GIT_EDITOR": "false"})
        env.start()
        self.addCleanup(env.stop)

    def clear(self):
        for old in HOME.parent.glob(f"{HOME.name}*"):
            helpers.remove(old)

    def check(self):
        return checks.team_repo({})

    def wrong(self, says: str) -> None:
        bad = failed(self.check())
        self.assertEqual(len(bad), 1, bad)
        self.assertIn(says, " ".join(map(str, bad[0])))

    def once(self, name: str, build) -> None:
        """Git needs a few seconds for each moment of the story, so it's only built once, and then copied."""
        kept = ROOT.parent / "moments" / name
        if not kept.exists():
            build()
            shutil.copytree(HOME, kept / "home")
            shutil.copytree(SHARED, kept / "shared")
            return
        for at in (HOME, SHARED):
            if at.exists():
                helpers.remove(at)
        shutil.copytree(kept / "home", HOME)
        shutil.copytree(kept / "shared", SHARED)

    def start(self) -> None:
        self.once("start", lambda: self.assertEqual(tool()[0], 0))

    def conflict(self) -> None:
        self.once("conflict", self.build_conflict)

    def merged(self) -> None:
        self.once("merged", self.build_merged)

    def build_conflict(self) -> None:
        """Up to the end of step 3."""
        self.start()
        own_change()
        git("commit", "-qam", "Leave out test players")
        git("fetch", "-q")
        git("merge", "origin/main", ok=False)

    def build_merged(self) -> None:
        """Up to the end of step 4."""
        self.conflict()
        solve()
        git("add", ".")
        git("commit", "-q", "--no-edit")
        git("push", "-q")

    def everything(self) -> None:
        self.merged()
        BY_GAME.write_text(GAMES, encoding="utf-8")
        WINS.write_text("SELECT player_id, payout / 100.0 AS win FROM bets ORDER BY payout DESC LIMIT 5;\n", encoding="utf-8")
        git("add", ".")
        git("commit", "-qm", "Two more tables")
        self.assertEqual(tool("sam")[0], 0)
        git("pull", "-q", "--no-edit")
        git("push", "-q")


class GuideTest(TeamTest):
    def test_from_the_first_step_to_the_last(self):
        run = iter([line for block in blocks("3.G") for line in block.splitlines() if re.match(r"git |python ", line)])

        def go(until: str, ok: bool = True) -> str:
            """Every command of the guide up to this one. What the last one says."""
            for line in run:
                last = line == until
                out = tool(*line.split()[3:])[1] if " -m datashift" in line else report() if line.startswith("python") else git(*commands(line)[0], ok=ok if last else True)
                if last:
                    return out
            raise AssertionError(f"{until!r} isn't in the guide")

        self.assertIn("night-report.git", go("python -m datashift.tools.team_repo"))
        self.wrong("commit of your own")
        first = go("python report.py")
        table = GUIDE[GUIDE.index("--- revenue.sql"):GUIDE.index("2e94a17")].rstrip()
        self.assertEqual([" ".join(x.split()) for x in first.strip().splitlines()], [" ".join(x.split()) for x in table.splitlines()])
        self.assertEqual([x.split(" ", 1)[1] for x in go("git log --oneline").splitlines()], ["Add revenue by country", "Print every query as a table", "Start the night report"])

        for line in re.findall(r"^- Under `(.+?)`: `(.+)`$", GUIDE, re.M):
            change(REVENUE, line[0] + "\n", line[0] + "\n" + line[1] + "\n")
        self.assertIn("Revenue in all: 1,023.40 euros", go("python report.py"))
        self.assertIn("1 file changed, 2 insertions(+)", go('git commit -am "Leave out test players"'))
        self.assertIn("! [rejected]        main -> main (fetch first)", go("git push", ok=False))
        self.wrong("`git fetch` and `git merge origin/main`")
        self.assertEqual(teamwork.picture()["unknown"], [{"who": "sam", "title": team_repo.FIRST}])
        self.assertIn(team_repo.FIRST, go("git log --oneline HEAD..origin/main"))
        self.assertEqual(go("git show origin/main").count("\n+    "), 2)
        said = go("git merge origin/main", ok=False)
        for line in ("CONFLICT (content): Merge conflict in queries/revenue.sql", "Automatic merge failed; fix conflicts and then commit the result."):
            self.assertIn(line, said)
            self.assertIn(line, GUIDE)
        self.wrong("Git still waits for you: `queries/revenue.sql`")
        self.assertIn("both modified:   queries/revenue.sql", go("git status"))
        self.assertIn(blocks("3.G", "sql")[0].strip().splitlines()[1], REVENUE.read_text(encoding="utf-8"))
        self.assertEqual(REVENUE.read_text(encoding="utf-8").count("<<<<<<< HEAD"), 2)

        solve()
        out = go("python report.py")
        self.assertIn("Revenue in all: 831.40 euros", out)
        self.assertRegex(out, r"staked +players")
        self.wrong("Git still waits for you")
        go("git add queries/revenue.sql")
        self.wrong("Finish the merge")
        self.assertIn("Merge remote-tracking branch 'origin/main'", go("git commit --no-edit"))
        self.wrong("Run `git push`")
        self.assertRegex(go("git push"), r"\w+\.\.\w+ +main -> main")
        self.wrong("team_repo sam")

        BY_GAME.write_text(EUROS, encoding="utf-8")
        self.assertEqual(go("python report.py").count("Revenue in all: 831.40 euros"), 2)
        go('git commit -m "Add revenue by game"')
        self.assertIn(f'Sam has pushed a change: "{team_repo.SECOND}"', go("python -m datashift.tools.team_repo sam"))
        self.assertIn("Merge made by the 'ort' strategy.", go("git pull --no-edit"))
        out = go("python report.py")
        self.assertEqual(re.findall(r"in all: (\S+)", out), ["83,140.00", "831.40"])
        git("push", "-q")               # without looking
        self.assertIn("100 times too big", str(failed(self.check())[0]))
        BY_GAME.write_text(GAMES, encoding="utf-8")
        self.assertEqual(report().count("Revenue in all: 831.40 euros"), 2)
        go('git commit -am "Show euros in revenue by game"')
        go("git push")
        self.wrong("git reflog")

        WINS.write_text(blocks("3.G", "sql")[1], encoding="utf-8")
        go('git commit -m "Add the biggest wins"')
        self.assertIn("HEAD is now at", go("git reset --hard HEAD~1"))
        self.assertFalse(WINS.exists())
        self.assertNotIn("biggest", go("git log --oneline -3"))
        lines = go("git reflog -5").splitlines()
        self.assertIn("reset: moving to HEAD~1", lines[0])
        self.assertIn("HEAD@{1}: commit: Add the biggest wins", lines[1])
        self.assertIn("Fast-forward", git("merge", lines[1].split()[0]))
        self.assertIn("push", next(line for line in run if not line.startswith("git merge")))
        self.assertIn("Run `git push`", str(failed(self.check())))
        git("push")
        self.assertEqual(failed(self.check()), [])
        self.assertEqual(teamwork.picture()["open"], 0)
        self.assertIn("in all: 831.40", report())
        self.assertEqual(list(run), [])

    def test_the_numbers_of_the_two_mistakes(self):
        rows = team_repo.bets()
        total = lambda keep: f"{sum(r['stake'] - r['payout'] for r in rows if keep(r)):,.2f}"        # noqa: E731
        self.assertIn(f"{total(lambda r: not r['is_test'])} means that Sam's rule is lost", GUIDE)
        self.assertIn(f"with {total(lambda r: r['status'] != 'cancelled')}, yours is", GUIDE)

    def test_the_way_out(self):
        self.conflict()
        git("merge", "--abort")
        self.assertNotIn("<<<<", REVENUE.read_text(encoding="utf-8"))
        self.wrong("`git fetch` and `git merge origin/main`")


class MistakesTest(TeamTest):
    def push(self) -> None:
        git("add", ".")
        git("commit", "-q", "--no-edit")
        git("push", "-q")

    def test_nothing_there(self):
        self.wrong("Run `python -m datashift.tools.team_repo`")
        self.assertFalse(teamwork.picture()["there"])

    def test_only_one_side(self):
        for side, says in (("--ours", "players"), ("--theirs", "staked")):
            with self.subTest(side):
                self.setUp()
                self.conflict()
                git("checkout", side, "queries/revenue.sql")
                self.push()
                self.assertIn(f"The column `{says}` is missing", str(failed(self.check())[0]))

    def test_the_place_with_the_rules(self):
        for rule, says in (("WHERE is_test = 0", "Cancelled bets still count. Sam's rule is lost."),
                           ("WHERE status <> 'cancelled'", "Test players still count. Your own rule is lost."),
                           ("WHERE is_test = 0\n    WHERE status <> 'cancelled'", "only one `WHERE`"),
                           ("WHERE is_test = 0 OR status <> 'cancelled'", "write `AND`"),
                           ("", "Cancelled bets and test players still count."),
                           ("WHERE is_test = 1 AND status <> 'cancelled'", "the numbers aren't right")):
            with self.subTest(rule):
                self.setUp()
                self.conflict()
                solve(f"WITH counted AS (\n    SELECT *\n    FROM bets\n    {rule}\n)")
                self.push()
                self.assertIn(says, str(failed(self.check())[0]))

    def test_other_ways_to_write_it(self):
        self.conflict()
        solve("WITH counted AS (\n    SELECT * FROM bets\n    WHERE status != 'cancelled' AND NOT is_test\n)", "    count(DISTINCT player_id) AS players, sum(stake) AS staked,\n")
        self.push()
        self.wrong("team_repo sam")
        self.assertTrue(all(r["there"] for r in teamwork.picture()["rules"]))
        self.assertEqual(tool("sam")[0], 0)

    def test_marks_that_were_pushed(self):
        self.conflict()
        self.push()
        self.assertIn("marks of the conflict", str(failed(self.check())[0]))
        code, said = tool("sam")
        self.assertEqual(code, 1)
        self.assertIn("still has the marks", said)

    def test_a_push_with_force(self):
        self.start()
        own_change()
        git("commit", "-qam", "x")
        git("fetch", "-q")
        git("push", "-q", "--force")
        bad = failed(self.check())
        self.assertIn("`git push --force`", bad[0][1])
        self.assertTrue(teamwork.picture()["gone"])
        lost = re.search(r"`git merge (\w+)`", bad[0][1])[1]        # the check knows the way back
        git("merge", lost, ok=False)
        solve()
        self.push()
        self.wrong("team_repo sam")

    def test_with_a_rebase(self):
        """Another good way, and Sam's commit is still there."""
        self.start()
        own_change()
        git("commit", "-qam", "Leave out test players")
        git("fetch", "-q")
        git("rebase", "origin/main", ok=False)
        text = REVENUE.read_text(encoding="utf-8")
        text = re.sub(r"<{7} .*?>{7}[^\n]*\n", "    WHERE is_test = 0 AND status <> 'cancelled'\n", text, count=1, flags=re.S)
        REVENUE.write_text(re.sub(r"<{7} .*?>{7}[^\n]*\n", "    sum(stake) AS staked, count(DISTINCT player_id) AS players,\n", text, count=1, flags=re.S), encoding="utf-8")
        git("add", ".")
        with mock.patch.dict(os.environ, {"GIT_EDITOR": "true"}):
            git("rebase", "--continue")
        git("push", "-q")
        self.wrong("team_repo sam")

    def test_forgotten_files(self):
        self.everything()
        self.assertEqual(failed(self.check()), [])
        change(BY_GAME, "revenue DESC", "revenue")
        self.wrong("Not in a commit yet: `queries/by_game.sql`")
        git("commit", "-qam", "Another order")
        self.wrong("Run `git push`")

    def test_a_query_can_only_read(self):
        for sql in ("DROP TABLE bets", "ATTACH 'x.db' AS x", "CREATE TABLE t (a)", "DELETE FROM bets", "PRAGMA user_version", "SELECT 1; SELECT 2", ""):
            self.assertTrue(checks._run(sql, True)[1], sql)
        rows, wrong = checks._run("WITH RECURSIVE t(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM t) SELECT count(*) FROM t", True)
        self.assertIn("interrupted", wrong)

    def test_the_check_changes_nothing(self):
        self.conflict()
        state = lambda: sorted((str(p), p.stat().st_mtime_ns) for at in (HOME, SHARED) for p in at.rglob("*"))         # noqa: E731
        before = state()
        self.check()
        teamwork.picture()
        self.assertEqual(state(), before)


class ToolTest(TeamTest):
    def test_nothing_is_written_over(self):
        self.start()
        own_change()
        mine = REVENUE.read_text(encoding="utf-8")
        code, said = tool()
        self.assertEqual(code, 1)
        self.assertIn("already there", said)
        self.assertEqual(REVENUE.read_text(encoding="utf-8"), mine)
        code, said = tool("again")
        self.assertEqual(code, 0)
        self.assertIn("night-report-old-1", said)
        self.assertEqual((HOME.parent / "night-report-old-1/queries/revenue.sql").read_text(encoding="utf-8"), mine)
        self.assertNotEqual(REVENUE.read_text(encoding="utf-8"), mine)
        self.wrong("commit of your own")

    def test_sam_waits(self):
        self.assertIn("no shared repository", tool("sam")[1])
        self.start()
        self.assertIn("Finish step 4", tool("sam")[1])
        self.assertEqual(tool("smam")[0], 1)
        self.merged_after_start()
        self.assertEqual(tool("sam")[0], 0)
        self.assertIn("already pushed", tool("sam")[1])

    def merged_after_start(self):
        own_change()
        git("commit", "-qam", "x")
        git("pull", "-q", "--no-edit", ok=False)
        solve()
        git("add", ".")
        git("commit", "-q", "--no-edit")
        git("push", "-q")

    def test_sam_leaves_no_personal_data(self):
        self.start()
        self.assertEqual(set(git("log", "--all", "--format=%ae%n%ce", at=SHARED).split()), {team_repo.SAM[1], team_repo.LENA[1]})

    def test_sam_repairs_every_sum(self):
        self.assertEqual(team_repo.in_cents("sum(stake) AS a, sum(stake - payout) AS b, count(*) AS c"), "sum(stake) / 100.0 AS a, sum(stake - payout) / 100.0 AS b, count(*) AS c")


class PictureTest(TeamTest):
    def test_every_moment(self):
        self.start()
        p = teamwork.picture()
        self.assertEqual([c["who"] for c in p["commits"]], ["lena", "sam", "lena"])
        self.assertEqual((p["ahead"], p["behind"], len(p["unknown"]), p["joined"]), (0, 0, 1, False))
        self.assertEqual(sorted(p["commits"][0]["refs"]), ["main", "origin/main"])
        own_change()
        git("commit", "-qam", "Leave out test players")
        git("fetch", "-q")
        p = teamwork.picture()
        self.assertEqual((p["ahead"], p["behind"], p["unknown"], p["joined"]), (1, 1, [], False))
        self.assertEqual({c["who"] for c in p["commits"] if c["refs"]}, {"you", "sam"})
        git("merge", "origin/main", ok=False)
        p = teamwork.picture()
        self.assertEqual((p["open"], p["merging"], p["joined"]), (2, True, True))
        solve()
        p = teamwork.picture()
        self.assertEqual((p["open"], [r["there"] for r in p["rules"]]), (0, [True] * 4))
        git("add", ".")
        git("commit", "-q", "--no-edit")
        self.assertEqual(len(teamwork.picture()["commits"][0]["parents"]), 2)

    def test_a_comment_is_no_rule(self):
        got = teamwork.rules("-- status <> 'cancelled', is_test = 0\nSELECT count(DISTINCT player_id) AS players FROM bets")
        self.assertEqual([r["there"] for r in got], [False, False, True, False])


class ErrorsTest(unittest.TestCase):
    def test_every_message_has_an_explanation(self):
        words = {"push": "Somebody was faster", "push with a lease": "saved their work", "conflict": "`queries/revenue.sql`", "conflict of a rebase": "git rebase --continue", "conflict of a stash": "git stash drop",
                 "deleted": "git rm f.sql", "local changes": "git stash pop", "untracked": "`h.sql`", "still a conflict": "Unmerged paths", "merge not finished": "`git commit --no-edit` finishes it",
                 "wrong name": "`origin/main`?", "name of the guide": "from a guide", "unknown revision": "isn't that long", "no quotes": "needs quotes", "typo": "`git push`?", "no upstream": "git push -u origin feat",
                 "no file": "Did you save it", "revert a merge": "git revert -m 1 1ec9a22", "who are you": "user.name", "old commit": "git switch -", "nothing new": "Did you save"}
        self.assertLessEqual(set(words), set(MESSAGES))
        for name, text in MESSAGES.items():
            with self.subTest(name):
                answer = pasted.explain(text)
                self.assertEqual(answer["kind"], "git")
                self.assertTrue(answer["why"]["what"] and answer["why"]["fix"] and answer["how"])
                self.assertIn(words.get(name, ""), answer["why"]["what"] + " " + answer["why"]["fix"])
                self.assertIn("what", [r.get("flag") for r in answer["rows"]])

    def test_the_marks_of_a_conflict(self):
        sql = 'SQL Error [42601]: ERROR: syntax error at or near "{0}"\n  Position: 60'
        for text in ('sqlite3.OperationalError: near "<<": syntax error', sql.format("<<<<<<<"), 'Parser Error: syntax error at or near "<<"\n\nLINE 5: <<<<<<< HEAD\n        ^',
                     '  File "load.py", line 3\n    <<<<<<< HEAD\n    ^^\nSyntaxError: invalid syntax'):
            with self.subTest(text):
                self.assertIn("marks of a merge conflict", pasted.explain(text)["why"]["what"])
        self.assertIsNone(giterrors.marks(['ERROR: syntax error at or near "<"']))
        self.assertIsNone(giterrors.marks(["=======  =======", "SyntaxError: invalid syntax"]))

    def test_the_little_database(self):
        for said, word in (('near "WHERE": syntax error', "only one `WHERE`"), ("no such column: staked", "`staked`"), ("no such table: bet", "only one table"), ('near "count": syntax error', "comma")):
            why = pasted.explain(f"Traceback (most recent call last):\n  File \"report.py\", line 14, in <module>\n    result = db.execute(x)\nsqlite3.OperationalError: {said}")["why"]
            self.assertIn(word, why["what"] + why["fix"])

    def test_normal_lines_are_no_error(self):
        for text in ("On branch main\nYour branch is up to date with 'origin/main'.", "Auto-merging queries/revenue.sql\nMerge made by the 'ort' strategy."):
            self.assertIsNone(giterrors.read(text.splitlines()))


if __name__ == "__main__":
    unittest.main()
