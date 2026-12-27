"""Task 8.F: a script that forgets a player in every copy. It's put together from the guide, so a guide that doesn't work fails here."""
import contextlib
import io
import re
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import duckdb

from tests import helpers
from tests.test_level4_events import swap
from tests.test_server import request
from datashift import forget, game, pasted
from datashift.checks import level8_forget as check
from datashift.checks import python_task
from datashift.content import MISSIONS
from datashift.paths import ROOT
from datashift.tools import player_copies as data
from datashift.tools.player_copies import NINA, OTHER_A, OTHER_B, TUOMAS

TASK = MISSIONS["8.F"]
GUIDE = TASK["body"]
PYTHON = [code for code in re.findall(r"^```python\n(.*?)^```", GUIDE, re.S | re.M)]
SQL = [code.strip() for code in re.findall(r"^```sql\n(.*?)^```", GUIDE, re.S | re.M)]
FOLDER, SCRIPT = ROOT / data.FOLDER, ROOT / check.SCRIPT
AGAIN = "from pathlib import Path\n"


def the(part: str, blocks=PYTHON) -> str:
    found = [b for b in blocks if part in b]
    if len(found) != 1:
        raise AssertionError(f"The guide has {len(found)} blocks with: {part}")
    return found[0]


def hint(n: int) -> str:
    return re.search(r"```python\n(.*?)\n```", TASK["hints"][n]["text"], re.S)[1] + "\n"


def step(n: int) -> str:
    return re.search(rf"^## Step {n}\..*?(?=^## Step |\Z)", GUIDE, re.S | re.M)[0]


# The player's file after each step
FIRST = the("def main():")
WAREHOUSE = swap(FIRST, ("    # your turn: marts.best_players\n", "    con.execute(\"UPDATE dwh.marts.best_players SET username = 'deleted' WHERE player_id = ?\", [player_id])\n"))
LAKE = swap(WAREHOUSE, ("import sys\n", "import sys\n" + AGAIN), ("def forget(", the("def rewrite(") + "\n\ndef forget("), ('\n    print(f"{player_id}: forgotten")', "\n" + the("# the lake: one file") + '\n    print(f"{player_id}: forgotten")'))
EXPORTS = swap(LAKE, ('\n    print(f"{player_id}: forgotten")', "\n    # the exports\n" + hint(0) + '\n    print(f"{player_id}: forgotten")'))
TEXTS = swap(EXPORTS, ("import sys\n", "import re\nimport sys\n"), ("def forget(", the("def traces(") + "\n\ndef forget("), ('\n    print(f"{player_id}: forgotten")', "\n" + the("# the tickets: her own") + '\n    print(f"{player_id}: forgotten")'))
LAST = '    con.execute(f"UPDATE app.players SET {EMPTY} WHERE player_id = ?", [player_id])\n'
WITH_APP = swap(TEXTS, ('\n    print(f"{player_id}: forgotten")', "\n    # the app\n" + LAST + '\n    print(f"{player_id}: forgotten")'))
TRACES = re.search(r"    code, number = .*?(?=    return r)", TEXTS, re.S)[0]
NO_PHONE = swap(WITH_APP, (TRACES, '''    found = [re.escape(email)]
    if phone:
        code, number = phone.split()
        digits = "[ -]?".join(number)
        found.append(f"(({code[1:]}|0)[ -]?)?{digits}")
'''))
DONE = swap(NO_PHONE, ("import re\n", "import csv\nimport re\n"), ("import sys\n", "import sys\nfrom datetime import date\n"), ("def rewrite(", the("LIST = Path") + "\n\ndef rewrite("),
            ("    forget(con, int(sys.argv[1]))\n", hint(1)))
STEPS = {4: WAREHOUSE, 5: EXPORTS, 6: TEXTS, 7: WITH_APP, 8: DONE}


def save(script: str) -> None:
    SCRIPT.parent.mkdir(exist_ok=True)
    SCRIPT.write_text(script, encoding="utf-8")


def tool(*args: str) -> str:
    with contextlib.redirect_stdout(io.StringIO()) as out:
        data.main(list(args))
    return out.getvalue()


def run(*args: str) -> python_task.Run:
    return python_task.run_python(check.SCRIPT, *args, cwd=ROOT, seconds=60)


def knows(who: int = NINA) -> set[str]:
    """The places that still know this player."""
    w = data.world()
    return {p for p, v in forget.about(forget.read(FOLDER), w.people[who], w).items() if v.left}


def lost(*who: int) -> dict[str, str]:
    w = data.world()
    return forget.others(forget.read(FOLDER), [w.people[p] for p in who], w)


def look() -> dict:
    """The picture, without waiting until the files are quiet."""
    with mock.patch.object(forget, "QUIET", 0):
        return forget.picture()


class GuideTest(unittest.TestCase):
    """Everything in the order of the guide, with the numbers that it promises."""

    def test_the_whole_guide(self):
        helpers.fresh_root("pipelines", "data")
        self.assertIn(tool().strip(), re.sub(r"(?m)^", "", GUIDE))
        w = data.world()

        # Step 2: where she is
        with duckdb.connect() as con:
            con.execute(the("ATTACH", SQL).replace("'data/", f"'{ROOT.as_posix()}/data/"))
            rows = con.execute(the("duckdb_columns()", SQL)).fetchall()
            self.assertEqual((len(rows), {r[1:3] for r in rows}), (11, {("main", "players"), ("raw", "players"), ("marts", "best_players")}))
            rows = con.execute(the("SELECT ticket_id", SQL).replace("'data/", f"'{ROOT.as_posix()}/data/")).fetchall()
            self.assertEqual([r[1] for r in rows], [NINA, NINA, 2750, 3088])
            self.assertIn("janina", rows[-1][2])
            self.assertIn("You should see* four tickets", step(2))
        self.assertEqual(sum(p[1] == NINA for p in w.payments), 6)
        self.assertIn("six payments", step(3) + TASK["questions"][1]["q"])
        self.assertEqual((len(knows()), len(knows(TUOMAS))), (7, 7))

        # Steps 4 to 7: one place after the other, and always for both players if it's wrong for one
        for n, left in ((4, {"app", "lake", "tickets", "newsletter", "ad_partner"}), (5, {"app", "tickets"}), (6, {"app"}), (7, set())):
            with self.subTest(step=n):
                save(STEPS[n])
                got = run(str(NINA))
                self.assertEqual((got.code, got.out.strip()), (0, "4217: forgotten"), got.err)
                self.assertEqual((knows(), lost(NINA)), (left, {}))
        self.assertEqual(run(str(NINA)).out.strip(), "4217: there's nothing to delete")
        got = run(str(TUOMAS))
        said = "AttributeError: 'NoneType' object has no attribute 'split'"
        self.assertEqual((got.code, got.err.strip().splitlines()[-1]), (1, said))
        self.assertIn(said, step(7))
        self.assertEqual(knows(TUOMAS), {"app", "tickets"})
        save(NO_PHONE)
        self.assertEqual((run(str(TUOMAS)).code, knows(TUOMAS), lost(NINA, TUOMAS)), (0, set(), {}))

        # Step 8: the backup, twice
        self.assertIn("Sam puts the backup", tool("restore"))
        self.assertEqual((knows(), knows(TUOMAS)), ({"app", "raw", "mart", "lake"},) * 2)
        save(DONE)
        both = "4217: forgotten\n2086: forgotten"
        self.assertEqual(run("4217", "2086").out.strip(), both)
        tool("restore")
        self.assertEqual(run().out.strip(), both)
        self.assertEqual((knows(), knows(TUOMAS), lost(NINA, TUOMAS)), (set(), set(), {}))
        self.assertEqual((FOLDER / data.LIST).read_text(encoding="utf-8").splitlines(), ["player_id,forgotten_on", f"4217,{date.today()}", f"2086,{date.today()}"])
        self.assertEqual(helpers.failed(check.forget_player(None)), [])
        self.assertEqual(list(FOLDER.rglob("*.new")), [])

        # and from the start again
        tool()
        self.assertEqual((len(knows()), (FOLDER / data.LIST).exists()), (7, False))

    def test_the_payments_are_the_same_after_all(self):
        """The queries that Finance runs give the same numbers as before."""
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / data.FOLDER
            folder.mkdir(parents=True)
            data.write(folder, data.world(5, 300, True))
            ask = lambda: duckdb.connect(str(folder / data.APP), read_only=True).execute("SELECT p.country, sum(x.euros) FROM payments AS x JOIN players AS p USING (player_id) GROUP BY ALL ORDER BY ALL").fetchall()
            before = ask()
            (Path(tmp) / "pipelines").mkdir()
            (Path(tmp) / check.SCRIPT).write_text(DONE, encoding="utf-8")
            self.assertEqual(python_task.run_python(check.SCRIPT, str(OTHER_A), str(OTHER_B), cwd=Path(tmp)).code, 0)
            self.assertEqual(ask(), before)


class ToolTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("data")

    def test_a_file_that_is_open(self):
        """On Windows, a DuckDB terminal keeps its file. Then nothing may be half gone."""
        tool()
        with duckdb.connect(str(FOLDER / data.APP)), mock.patch("pathlib.Path.rename", side_effect=PermissionError):
            self.assertIn(".quit", tool())
        self.assertEqual(len(knows()), 7)
        self.assertEqual([p.name for p in FOLDER.parent.iterdir()], ["forget"])
        with mock.patch("pathlib.Path.replace", side_effect=PermissionError):
            self.assertIn(".quit", tool("restore"))
        self.assertEqual(list(FOLDER.glob("*.part")), [])

    def test_wrong_words(self):
        self.assertIn("player_copies restore", tool("nina"))
        self.assertIn("First run", tool("restore"))
        self.assertFalse(FOLDER.exists())

    def test_the_numbers_belong_to_nobody(self):
        """German numbers from the range for films, or 555. And everybody has an address of their own."""
        for w in (data.world(), data.world(5, 300, True)):
            self.assertEqual(len({r[2].lower() for r in w.players}), len(w.players))
            for r in w.players:
                self.assertTrue(r[2].endswith("@example.com"))
                self.assertRegex(r[3] or "+49 555000000", r"^\+\d+ (555\d{6}|176040690\d\d)$")


class CheckTest(unittest.TestCase):
    """What the check says about scripts with a mistake. The player's own folder isn't there, so it goes faster."""

    def setUp(self):
        helpers.fresh_root("pipelines")

    def says(self, script: str) -> str:
        save(script)
        rep = check.forget_player(None)
        self.assertFalse(rep.passed)
        return " / ".join(f"{i['label']}: {i['detail']}" for i in rep.items if not i["ok"] and not i["label"].startswith("The copies"))

    def test_the_right_script(self):
        self.assertEqual(self.says(DONE), "")

    def test_other_ways_to_write_it(self):
        self.assertEqual(self.says(swap(DONE, ("WHERE player_id <> $1\"", "WHERE player_id IS DISTINCT FROM $1\""), ("THEN '[removed]'", "THEN NULL"), (", '[removed]', 'gi'", ", '***', 'gi'"))), "")
        self.assertEqual(self.says(swap(DONE, ("CASE WHEN player_id = $1 THEN '[removed]'\n                 ELSE regexp_replace(text, $2, '[removed]', 'gi') END AS text)\n        FROM '{file}'",
                                              "regexp_replace(text, $2, '', 'gi') AS text)\n        FROM '{file}' WHERE player_id IS DISTINCT FROM $1"))), "")

    def test_the_app_first(self):
        said = self.says(swap(DONE, ("    # the app\n" + LAST, ""), ("    email, phone = person\n", "    email, phone = person\n" + LAST)))
        self.assertIn("Change the app at the very end", said)
        self.assertNotIn("two other players", said)

    def test_the_exports(self):
        self.assertIn("The address is written like this there: `Elif+Casino@Example.Com`", self.says(swap(DONE, ("lower(email) <> lower($1)", "email <> $1"))))
        self.assertIn("the MD5 of the address is as good as a name", self.says(DONE.replace(next(x for x in DONE.splitlines() if "ad_partner" in x), "")))

    def test_the_texts(self):
        for old, new, part in (("re.escape(email)", "email", "still know player 701"),
                               ('return r"\\b(" + "|".join(found) + r")\\b"', 'return "(" + "|".join(found) + ")"', "of other people have changed"),
                               ("'gi') END", "'g') END", "In the text of another ticket"),
                               ("CASE WHEN player_id = $1 THEN '[removed]'\n                 ELSE regexp_replace(text, $2, '[removed]', 'gi') END AS text)\n        FROM '{file}'",
                                "regexp_replace(text, $2, '[removed]', 'gi') AS text)\n        FROM '{file}' WHERE player_id <> $1", "`<>` is never true for an empty value")):
            with self.subTest(part):
                self.assertIn(part, self.says(swap(DONE, (old, new))))

    def test_what_has_to_stay(self):
        self.assertIn("the payments still point to it", self.says(swap(DONE, (LAST, '    con.execute("DELETE FROM app.players WHERE player_id = ?", [player_id])\n'))))
        self.assertIn("The payments of the app aren't complete", self.says(swap(DONE, (LAST, LAST + '    con.execute("DELETE FROM app.payments WHERE player_id = ?", [player_id])\n'))))
        self.assertIn("nothing is in there any more", self.says(swap(DONE, ("'{file}' WHERE player_id <> $1", "'{file}' WHERE player_id <> $1 AND 1 = 0"))))

    def test_no_phone(self):
        said = self.says(WITH_APP)
        self.assertIn("This player has no phone number. Python stopped in line", said)
        self.assertIn("'NoneType' object has no attribute 'split'", said)

    def test_the_list(self):
        self.assertIn("In step 8, it goes through your list", self.says(NO_PHONE))
        self.assertIn("missing. Every number that comes to your script belongs on it", self.says(swap(DONE, ("    for number in sys.argv[1:]:\n        remember(int(number))\n", "    if len(sys.argv) > 1 and not forgotten():\n        remember(int(sys.argv[1]))\n"),
                                                                                                               ("for player_id in forgotten():", "for player_id in [int(x) for x in sys.argv[1:]] or forgotten():"))))

    def test_errors_that_nobody_sees(self):
        body = swap(DONE, ("    for player_id in forgotten():\n        forget(con, player_id)\n", "    for player_id in forgotten():\n        try:\n            forget(con, player_id)\n        except Exception:\n            pass\n"))
        self.assertIn("says that all is well", self.says(body))

    def test_nothing_is_there(self):
        rep = check.forget_player(None)
        said = " ".join(i["detail"] for i in rep.items)
        self.assertIn("python -m datashift.tools.player_copies", said)
        self.assertIn("`forget_player.py`", said)

    def test_a_list_with_names(self):
        (ROOT / "data").mkdir(exist_ok=True)
        tool()
        (FOLDER / data.LIST).write_text("player_id,email\n4217,nina.berger@example.com\n", encoding="utf-8")
        with mock.patch.object(python_task, "find_script", return_value=None):
            said = {i["label"]: i["detail"] for i in check.forget_player(None).items}
        self.assertIn("Tuomas is missing", str(said))
        (FOLDER / data.LIST).write_text("player_id,email\n4217,nina.berger@example.com\n2086,x\n", encoding="utf-8")
        with mock.patch.object(python_task, "find_script", return_value=None):
            self.assertIn("has the email, too", str([i["detail"] for i in check.forget_player(None).items]))


class PictureTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("data", "pipelines")
        forget._last.update(mark=None, rows=None, folder="")

    def test_it_follows_the_files(self):
        self.assertEqual(look(), {"ready": False})
        tool()
        got = look()["people"][NINA]
        self.assertEqual((got["title"], got["bad"]), ("All seven places know Nina", None))
        places = {p["id"]: p for p in got["places"]}
        self.assertEqual(places["app"]["lines"], [[("4217", "id"), ("ninab", "pii"), ("nina.berger@example.com", "pii"), ("+49 17604069012", "pii"), ("1991-05-14", "pii"), ("Leipzig", "pii")]])
        self.assertEqual([[t for t, kind in line if kind == "pii"] for line in places["tickets"]["lines"]][2:], [["nina.berger@example.com"], ["0176-040 690 12"]])
        save(DONE)
        self.assertEqual(run("4217").code, 0)
        got = look()
        self.assertEqual([p["title"] for p in got["people"].values()], ["Nina is forgotten", "All seven places know Tuomas"])
        self.assertEqual((got["listed"], got["back"]), ([NINA], False))
        kinds = {kind for p in got["people"][NINA]["places"] for line in p["lines"] for _, kind in line}
        self.assertNotIn("pii", kinds)
        tool("restore")
        self.assertEqual(look()["people"][NINA]["title"], "Nina is back")

    def test_somebody_else_is_gone(self):
        tool()
        with duckdb.connect(str(FOLDER / data.WAREHOUSE)) as con:
            con.execute("DELETE FROM raw.players WHERE country = 'DE'")
        got = look()["people"][NINA]
        self.assertEqual((got["title"], got["bad"]), ("Somebody else has lost something", True))
        self.assertIn("rows of other people are gone", got["note"])

    def test_a_broken_place(self):
        tool()
        (FOLDER / data.NEWSLETTER).unlink()
        got = look()["people"][NINA]
        self.assertEqual(got["title"], "One of the files can't be read")
        self.assertIn("`newsletter.csv` isn't there any more", got["note"])

    def test_it_waits_while_the_script_writes(self):
        """It must not open a database that the player's script wants to open now."""
        tool()
        with mock.patch.object(forget, "read", side_effect=AssertionError("too early")):
            self.assertTrue(forget.picture()["busy"])
        look()
        with mock.patch.object(forget, "read", side_effect=AssertionError("nothing has changed")):
            self.assertEqual(len(look()["people"]), 2)

    def test_the_page_can_ask(self):
        s = game.load()
        with mock.patch.object(game, "load", return_value=s), mock.patch.object(game, "_require_open"):
            self.assertEqual(request("GET", "/api/missions/8.F/copies"), (200, {"ready": False}))
            self.assertEqual(request("GET", "/api/missions/8.2/copies")[0], 400)
        self.assertNotEqual(request("GET", "/api/missions/8.F/copies")[0], 200)
        js = (helpers.REPO / "datashift/web/app.js").read_text(encoding="utf-8")
        for who in re.findall(r"^```forget\n(\d+)\n```", GUIDE, re.M):
            self.assertIn(f'".fg-{who}"', js)
        look_of = (helpers.REPO / "datashift/web/guide.js").read_text(encoding="utf-8").split("const LOOK = {", 1)[1].split("}", 1)[0]
        for place in forget.PLACES:
            self.assertIn(place + ":", look_of)


class ErrorsTest(unittest.TestCase):
    """The errors that this guide invites are explained in the "Error?" window."""

    def test_the_mistakes(self):
        helpers.fresh_root("pipelines", "data")
        tool()
        for script, args, part in ((WITH_APP, ("2086",), "None"), (WAREHOUSE, (), "sys.argv"), (swap(TEXTS, ("import re\n", "")), ("4217",), "import re"),
                                   (swap(LAKE, (AGAIN, "")), ("4217",), "Path"), (swap(EXPORTS, ("email_md5 <>", "email <>")), ("4217",), "email"),
                                   (swap(DONE, ("(int(number))", "(int(number + 'x'))")), ("4217",), "whole number")):
            with self.subTest(part):
                save(script)
                got = run(*args)
                self.assertNotEqual(got.code, 0)
                why = pasted.read(got.err)["why"]
                self.assertIsNotNone(why, got.err)
                self.assertIn(part, f"{why['what']} {why['fix']}")

    def test_an_open_terminal(self):
        """The help on the same page knows this one, by a part of its text."""
        js = (helpers.REPO / "datashift/web/help.js").read_text(encoding="utf-8")
        entry = next(line for line in js.splitlines() if '"being used by another process"' in line)
        self.assertIn("`.quit`", entry)
        self.assertIn("being used by another process", step(4))


if __name__ == "__main__":
    unittest.main()
