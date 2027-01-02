"""The game sees your work in 3.G (sees_git.py): the guide with real Git, a look after every command, and what usually goes wrong."""
import re
import shutil
import time
import unittest
from unittest import mock

from tests import test_level3_team as team
from tests.helpers import blocks
from tests.test_level3_team import BY_GAME, EUROS, GAMES, REVENUE, WINS, change, git, own_change, solve, tool
from tests.test_sees import Looks
from datashift import sees, sees_git


@unittest.skipUnless(shutil.which("git"), "Git is not installed")
class TeamLineTest(team.TeamTest):
    text, done = Looks.text, Looks.done

    def setUp(self):
        super().setUp()
        sees.KEPT.clear()

    def look(self, mid: str) -> dict[int, dict]:
        return sees.look(mid)["steps"]

    def says(self, n: int, part: str, odd: bool = False) -> None:
        self.assertIn(part, self.text("3.G", n, odd=odd))

    def test_the_way(self):
        self.says(1, "isn't there yet")
        self.start()
        self.assertEqual(self.done("3.G"), [1])
        # Step 2
        self.says(2, "neither of your two lines")
        change(REVENUE, "    FROM bets\n", "    FROM bets\n    WHERE is_test = 0\n")
        self.says(2, "What's missing: the column staked")
        change(REVENUE, "AS bets,\n", "AS bets,\n    sum(stake) AS staked,\n")
        self.says(2, "then commit them")
        self.says(3, "your own change needs a commit")
        git("commit", "-qam", "Leave out test players")
        self.says(2, "Now try `git push`")
        git("push", ok=False)
        self.says(3, "`git fetch` brings it")
        # Step 3
        git("fetch", "-q")
        self.assertEqual(self.done("3.G"), [1, 2])
        self.says(3, "Read it, and then merge it")
        self.says(4, "no merge open")
        git("merge", "origin/main", ok=False)
        self.assertEqual(self.done("3.G"), [1, 2, 3])
        # Step 4
        self.says(4, "2 places in `queries/revenue.sql` still have marks")
        solve()
        self.says(4, "with `git add`")
        git("add", ".")
        self.says(4, "`git commit --no-edit`")
        git("commit", "-q", "--no-edit")
        self.says(4, "Now push it")
        git("push", "-q")
        self.assertEqual(self.done("3.G"), [1, 2, 3, 4])
        # Step 5
        self.says(5, "no `queries/by_game.sql`")
        BY_GAME.write_text(EUROS, encoding="utf-8")
        self.says(5, "gives the right numbers. Now commit it")
        git("add", ".")
        git("commit", "-qm", "Add revenue by game")
        self.says(5, "Now play Sam")
        tool("sam")
        self.says(5, "`git pull --no-edit`")
        git("pull", "-q", "--no-edit")
        said = self.text("3.G", 5, odd=False)
        self.assertIn("Compare the two sums", said)
        self.assertNotRegex(said, "cent|100")               # the player finds it
        BY_GAME.write_text(GAMES, encoding="utf-8")
        self.says(5, "Now commit your repair")
        git("commit", "-qam", "Show euros in revenue by game")
        self.says(5, "Now push it")
        git("push", "-q")
        self.assertEqual(self.done("3.G"), [1, 2, 3, 4, 5])
        # Step 6
        self.says(6, "no `queries/top_wins.sql` yet")
        WINS.write_text(blocks("3.G", "sql")[1], encoding="utf-8")
        self.says(6, "Now commit it")
        git("add", ".")
        git("commit", "-qm", "Add the biggest wins")
        self.says(6, "Now throw it away")
        git("reset", "-q", "--hard", "HEAD~1")
        said = self.text("3.G", 6, odd=False)
        self.assertIn("Your reflog still knows its name", said)
        self.assertIsNone(re.search(r"\b[0-9a-f]{7}\b", said))
        git("merge", "-q", git("reflog", "-2").splitlines()[1].split()[0])
        self.says(6, "Now push it")
        git("push", "-q")
        self.assertEqual(self.done("3.G"), [1, 2, 3, 4, 5, 6])

    def test_git_is_only_asked_when_something_has_changed(self):
        self.start()
        self.look("3.G")
        with mock.patch.object(sees_git, "git", side_effect=AssertionError("asked again")):
            began = time.perf_counter()
            self.assertEqual(self.done("3.G"), [1])
            self.assertLess(time.perf_counter() - began, 0.2)
        before = {p: p.stat().st_mtime_ns for p in sees_git.LOOK_AT if p.exists()}
        sees.KEPT.clear()
        self.look("3.G")
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in sees_git.LOOK_AT if p.exists()})

    def test_half_of_the_merge_is_lost(self):
        self.conflict()
        git("checkout", "--ours", "queries/revenue.sql")
        self.says(4, "The column `players` is missing. That was Sam's.", odd=True)
        self.setUp()
        self.conflict()
        solve("WITH counted AS (\n    SELECT *\n    FROM bets\n    WHERE is_test = 0\n    WHERE status <> 'cancelled'\n)")
        self.says(4, "only one `WHERE`", odd=True)

    def test_the_way_out(self):
        self.conflict()
        git("merge", "--abort")
        self.says(3, "Read it, and then merge it")

    def test_a_push_with_force(self):
        self.start()
        own_change()
        git("commit", "-qam", "x")
        git("push", "-q", "--force")
        self.assertEqual(self.done("3.G"), [1, 2])
        self.says(3, "Sam's commit is gone", odd=True)

    def test_a_table_with_a_mistake(self):
        self.merged()
        BY_GAME.write_text(EUROS.replace("is_test = 0", "is_test >= 0"), encoding="utf-8")
        self.says(5, "Test players still count", odd=True)

    def test_nothing_was_lost(self):
        self.everything()
        self.says(6, "you haven't lost it yet")
        self.assertEqual(self.done("3.G"), [1, 2, 3, 4, 5])


if __name__ == "__main__":
    unittest.main()
