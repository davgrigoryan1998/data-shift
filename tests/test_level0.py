"""Task 0.2: the checks find the player's programs, and say where to get the missing ones."""
import os
import shutil
import unittest
from unittest import mock

from datashift.checks import base, level0
from datashift.content import MISSIONS
from datashift.paths import ROOT


class LaptopTest(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt", "Windows keeps the current PATH in the registry")
    def test_finds_a_program_that_was_installed_after_the_game_started(self):
        with mock.patch.dict(os.environ, {"PATH": str(ROOT)}):      # the game's own, old list of folders
            self.assertIsNone(shutil.which("where"))
            self.assertIn("system32", base.find_program("where").lower())
            self.assertIsNone(base.find_program("no-such-program"))

    def test_an_empty_laptop(self):
        with mock.patch.object(level0, "run", lambda cmd, **kw: (None, "not found")), \
             mock.patch.object(level0, "find_native_postgres", lambda: None), \
             mock.patch.object(level0, "_find_dbeaver", lambda: None):
            rep = level0.laptop_setup({}).to_dict()
        missing = {c["label"]: c["detail"] for c in rep["checks"] if not c["ok"]}
        self.assertEqual(sorted(missing), ["DBeaver", "Docker installed", "Git", "VS Code"])
        steps = MISSIONS["0.2"]["body"]
        for label, detail in missing.items():
            for n in range(2, 6):      # "step 2" in the advice must be a step of the guide
                if f"step {n}" in detail or f"steps {n}" in detail or f"and {n})" in detail:
                    self.assertIn(f"## Step {n}.", steps)
                    break
            else:
                self.fail(f"{label}: the advice doesn't name a step: {detail}")


if __name__ == "__main__":
    unittest.main()
