"""Task 4.R: a tree of invitations, players in a circle, and groups who share devices. The files are put together from the guide, so a guide that doesn't work fails here."""
import contextlib
import io
import re
import unittest
from unittest import mock

import duckdb

from tests import helpers
from tests.test_level4_events import swap
from tests.test_server import request
from datashift import game, invites, pasted, watchsql
from datashift.checks import level4_invites as check
from datashift.content import MISSIONS
from datashift.invites import CIRCLES, GROUPS, TREE
from datashift.paths import ROOT
from datashift.reports import sandbox
from datashift.sqlerrors import explain, tables_of
from datashift.tools import friend_invites as data

TASK = MISSIONS["4.R"]
GUIDE = TASK["body"]
SQL = [code.strip() for code in re.findall(r"^```sql\n(.*?)^```", GUIDE, re.S | re.M)]
FILMS = [code.strip() for code in re.findall(r"^```sql watch\n(.*?)^```", GUIDE, re.S | re.M)]


def the(start: str) -> str:
    """The query of the guide with these words at its start."""
    found = [s for s in SQL if s.startswith(start)]
    if len(found) != 1:
        raise AssertionError(f"The guide has {len(found)} queries that start with: {start}")
    return found[0]


def step(n: int) -> str:
    return re.search(rf"^## Step {n}\..*?(?=^## Step |\Z)", GUIDE, re.S | re.M)[0]


# What the player writes
OPEN_TREE, OPEN_CIRCLES = the("CREATE OR REPLACE VIEW tree"), the("CREATE OR REPLACE VIEW circles")
DOWN = swap(OPEN_TREE, ("… AS level", "f.level + 1 AS level"), ("p.invited_by = …", "p.invited_by = f.player_id"))
ROUND = swap(OPEN_CIRCLES, ("list_contains(…,", "list_contains(w.path,"), ("WHERE …;", "WHERE now = start;"))
WITH_BAR = the("CREATE OR REPLACE VIEW device_groups")
FEW = swap(the("WHERE a.device IN"), ("HAVING …", "HAVING count(*) <= 10"))
SHARED = swap(WITH_BAR, ("ON b.device = a.device", "ON b.device = a.device\n    " + FEW))
BIGGEST = the("SELECT group_id, count(*) AS players\nFROM device_groups")


def save(tree: str | None = DOWN, circles: str | None = ROUND, groups: str | None = SHARED) -> None:
    (ROOT / "sql").mkdir(exist_ok=True)
    for path, text in ((TREE, tree), (CIRCLES, circles), (GROUPS, groups)):
        if text is None:
            (ROOT / path).unlink(missing_ok=True)
        else:
            (ROOT / path).write_text(text, encoding="utf-8")


class GuideTest(unittest.TestCase):
    """Everything in the order of the guide, and every number that it promises."""

    @classmethod
    def setUpClass(cls):
        helpers.fresh_root()
        with contextlib.redirect_stdout(io.StringIO()) as out:
            data.main()
        cls.printed = out.getvalue()

    def setUp(self):
        self.con = duckdb.connect(str(ROOT / data.FILE))
        self.addCleanup(self.con.close)

    def go(self, sql: str) -> list[tuple]:
        return self.con.execute(sql).fetchall()

    def table(self, sql: str) -> list[tuple]:
        """The result has to stand in the guide, row by row."""
        rows = self.go(sql)
        for row in rows:
            self.assertRegex(GUIDE, r"│ +" + r" +│ +".join(re.escape("NULL" if v is None else str(v)) for v in row) + r" +│")
        return rows

    def test_the_whole_guide(self):
        go = self.go
        self.assertIn(self.printed.strip(), GUIDE)
        self.assertEqual(len(self.table(the("SELECT * FROM players WHERE player_id BETWEEN"))), 8)

        # Step 2: down
        self.assertEqual((go(the("SELECT count(*) AS level_1")), go(the("SELECT count(*) AS level_2"))), ([(12,)], [(15,)]))
        self.assertIn("*You should see* 12.", step(2))
        self.assertIn("*You should see* 15.", step(2))
        go(DOWN)
        self.assertEqual({p: n for _, p, n in go(the("SELECT * FROM tree WHERE top = 2201"))}, {2201: 0, 2202: 1, 2203: 1, 2204: 2, 2205: 2, 2206: 2, 2207: 3, 2208: 4})
        rows = self.table(the("SELECT s.name"))
        self.assertEqual(rows[0], ("Spin Doctor", 114, 45, 11))
        owed = TASK["questions"][0]
        self.assertEqual(owed["options"][owed["answer"]], f"€{(114 - 45) * 2}")
        self.assertIn("138 euros", str(TASK["debrief"]))

        # Step 3: who's missing, and why
        self.assertEqual(go(the("SELECT (SELECT count(*) FROM players)")), [(1231, 1204)])
        self.assertEqual([p for p, _ in go(the("SELECT player_id, invited_by\nFROM players\nWHERE player_id NOT IN"))], [2301, 2302, 2303, 2304, 2305, 2310])
        up = the("WITH RECURSIVE up AS")
        self.assertEqual([r[0] for r in self.table(up)], [2301, 2303, 2302, 2301, 2303, 2302, 2301])
        go(ROUND)
        rows = self.table(the("SELECT circle, count(*)"))
        self.assertEqual((sum(r[1] for r in rows), 1231 - 1204), (16, 27))
        self.assertIn("27 players aren't in any tree, but only 16 of them are in a circle. What about the other 11?", TASK["questions"][1]["q"])

        # Step 4: the bar, and then without it
        go(WITH_BAR)
        self.assertEqual([n for _, n in go(BIGGEST)], [82, 4, 4, 4])
        self.assertEqual(go(the("SELECT device, count(*)"))[0], (data.TABLET, 51))
        go(SHARED)
        self.assertEqual(go(BIGGEST)[:2], [(2401, 8), (2501, 5)])
        self.assertEqual([n for _, n in go(BIGGEST)][2:], [4, 4])
        self.assertEqual(self.table(the("SELECT g.group_id")), [(2401, 8, 7), (2501, 5, 1)])
        ring = "FROM logins WHERE player_id BETWEEN 2401 AND 2408 AND device IN (SELECT device FROM logins GROUP BY device HAVING count(*) BETWEEN 2 AND 10)"
        self.assertEqual(go(f"SELECT count(DISTINCT device) {ring}"), [(5,)])       # "there are five devices"

    def test_what_never_ends(self):
        """What the guide says about queries that run forever. They get half a second here."""
        import threading
        self.go(DOWN)
        for sql in (swap(the("WITH RECURSIVE up AS"), ("WHERE u.step < 7", "")),
                    swap(SHARED, ("    UNION\n", "    UNION ALL\n")).replace("CREATE OR REPLACE VIEW device_groups AS\n", ""),
                    swap(ROUND, ("WHERE NOT list_contains(w.path, w.now)", "")).replace("CREATE OR REPLACE VIEW circles AS\n", "")):
            with self.subTest(sql[:40]):
                timer = threading.Timer(0.5, self.con.interrupt)
                timer.start()
                self.assertRaises(duckdb.InterruptException, self.go, sql)
                timer.join()

    def test_the_queries_and_python_agree(self):
        """The check compares with Python. Here, other players go through the queries of the guide."""
        for players in (check.GAME, check.OTHER, {"seed": 77, "players": 250, "cast": False}):
            who, logins = data.make(**players)
            with sandbox(lambda con: data.fill(con, **players)) as con:
                self.assertEqual({p: (top, n) for top, p, n in invites.rows(con, TREE, DOWN)}, data.levels(who))
                self.assertEqual({p: c for c, p in invites.rows(con, CIRCLES, ROUND)}, data.circles(who))
                self.assertEqual({p: g for g, p in invites.rows(con, GROUPS, SHARED)}, data.groups(logins))
            self.assertGreaterEqual(len(who) - len(data.levels(who)), 21)       # circles, and players below them, for every seed

    def test_the_tool_says_what_to_do_when_the_file_is_open(self):
        with mock.patch("pathlib.Path.replace", side_effect=PermissionError), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(data.main(), 1)
        self.assertIn(".quit", out.getvalue())
        self.assertEqual(list((ROOT / "data").glob("*.part")), [])

    def test_the_films(self):
        self.assertEqual(len(FILMS), 3)
        films = [watchsql.watch(code, "invites") for code in FILMS]
        self.assertTrue(all(f.get("note") for f in films), films)
        self.assertNotIn("only shows what comes out", str(films))
        ends = [[r["c"] for r in f["steps"][-1]["view"]["rows"]] for f in films]
        self.assertEqual(ends[0], [["1", "0"], ["2", "1"], ["3", "1"], ["4", "2"], ["5", "3"]])
        self.assertEqual([r[:2] for r in ends[1]], [["7", "9"], ["7", "8"], ["7", "7"]])         # "In the last row, `now` is 7 again, and so is `start`"
        self.assertEqual(sorted(ends[2]), [["1", "1"], ["2", "1"], ["3", "1"], ["5", "5"], ["6", "5"]])


class Checked:
    def setUp(self):
        helpers.fresh_root("sql", "data")
        (ROOT / data.FILE).write_bytes(b"the check never opens this file")

    def says(self, **files) -> str:
        save(**files)
        rep = check.invites_check(None)
        self.assertNotEqual(rep.passed, bool(helpers.failed(rep)))
        return " / ".join(" ".join([i["label"] + ":", i["detail"], *((i.get("why") or {}).get(k) or "" for k in ("what", "fix"))]).strip() for i in rep.items if not i["ok"])


class CheckTest(Checked, unittest.TestCase):
    def test_the_right_files(self):
        self.assertEqual(self.says(), "")
        # Other ways to write the same
        self.assertEqual(self.says(
            tree="CREATE VIEW tree AS WITH RECURSIVE t(top, player_id, level) AS (SELECT player_id, player_id, 0 FROM players WHERE invited_by IS NULL UNION SELECT top, p.player_id, level + 1 FROM t, players p WHERE p.invited_by = t.player_id) FROM t",
            circles="CREATE VIEW circles AS WITH RECURSIVE w AS (SELECT player_id AS a, invited_by AS b, 1 AS n FROM players WHERE invited_by IS NOT NULL UNION ALL SELECT a, p.invited_by, n + 1 FROM w JOIN players p ON p.player_id = b WHERE n < 40), "
                    "c AS (SELECT DISTINCT a FROM w WHERE a = b), r AS (SELECT a, b FROM w WHERE a IN (FROM c)) SELECT min(b) AS circle, a AS player_id FROM r GROUP BY a",
            groups=swap(SHARED, ("GROUP BY player_id;", "GROUP BY player_id\nHAVING count(*) > 1;"))), "")

    def test_nothing_is_there(self):
        (ROOT / data.FILE).unlink()
        said = [i["detail"] for i in check.invites_check(None).items]
        self.assertEqual(len(said), 4)
        self.assertIn("python -m datashift.tools.friend_invites", said[0])
        for path, words in zip((TREE, CIRCLES, GROUPS), said[1:]):
            self.assertRegex(step(int(re.search(r"like in step (\d)", words)[1])), rf"[Cc]reate `{re.escape(path)}`")

    def test_the_tree(self):
        for old, new, part in (("f.level + 1 AS level", "1 AS level", "`f.level + 1`"),
                               ("0 AS level", "1 AS level", "too high by one"),
                               ("f.top, p.player_id", "p.player_id, p.player_id", "takes `f.top` along"),
                               ("p.invited_by = f.player_id", "p.invited_by = f.player_id WHERE f.level < 3", "the first of them on level 4"),
                               ("WHERE invited_by IS NULL", "WHERE invited_by = 3003", "are missing"),
                               ("VIEW tree", "VIEW trees", "no view `tree`")):
            with self.subTest(new):
                self.assertIn(part, self.says(tree=swap(DOWN, (old, new))))

    def test_the_circles(self):
        for old, new, part in (("WHERE now = start", "WHERE list_contains(path, now)", "their own walk never comes back"),
                               ("list_min(path) AS circle", "start AS circle", "`list_min(path)`"),
                               ("WHERE now = start", "WHERE now = start AND len(path) > 1", "entered their own code"),
                               ("WHERE now = start", "WHERE now IS NULL", "isn't part of a circle"),
                               ("WHERE now = start", "WHERE now = 0", "has no rows"),
                               ("w.now)\n)", "w.now) AND len(w.path) < 3\n)", "shouldn't stop it earlier")):
            with self.subTest(new):
                self.assertIn(part, self.says(circles=swap(ROUND, (old, new))))

    def test_the_groups(self):
        for sql, part in ((WITH_BAR, "The biggest group has 82 players"),
                          (swap(SHARED, ("HAVING count(*) <= 10", "HAVING count(*) > 10")), "except maybe one with more than 10"),
                          (swap(SHARED, ("min(other) AS group_id", "max(other) AS group_id")), "smallest player number"),
                          (swap(SHARED, ("FROM reach\nGROUP BY", "FROM pairs\nGROUP BY")), "cut into pieces"),
                          (swap(WITH_BAR, ("ON b.device = a.device", f"ON b.device = a.device\n    WHERE a.device <> '{data.TABLET}'")), "a name in your file that only fits these")):
            with self.subTest(part):
                self.assertIn(part, self.says(groups=sql))


class EndlessTest(Checked, unittest.TestCase):
    def test_queries_that_never_end(self):
        """With one second, not ten, because a query like this never ends anyway."""
        with mock.patch("datashift.reports.SECONDS", 1):
            said = self.says(tree=swap(DOWN, ("p.invited_by = f.player_id", "p.player_id = f.player_id")),
                             circles=swap(ROUND, ("WHERE NOT list_contains(w.path, w.now)", "")), groups=swap(SHARED, ("    UNION\n", "    UNION ALL\n")))
        self.assertEqual(said.count("The query never ends"), 3)
        for part in ("p.invited_by = f.player_id", "list_contains(w.path, w.now)", "`UNION` and not `UNION ALL`"):
            self.assertIn(part, said)


class PictureTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("sql")

    def test_it_follows_the_files(self):
        got = invites.picture()
        self.assertEqual([(got[k]["mine"], got[k]["error"]) for k in ("tree", "circles", "groups")], [(None, None)] * 3)
        self.assertEqual(got["right"]["circles"], {2301: 2301, 2302: 2301, 2303: 2301, 2310: 2310})
        self.assertEqual(set(got["right"]["groups"].values()), {2401, 2501, 2601})
        save(groups=WITH_BAR)
        got = invites.picture()
        self.assertEqual(got["tree"]["mine"], {**{p: [n] for p, n in got["right"]["tree"].items()}, **{p: [] for p in data.ROUND}})
        self.assertEqual({p: c[0] for p, c in got["circles"]["mine"].items() if c}, got["right"]["circles"])
        self.assertEqual({g for found in got["groups"]["mine"].values() for g in found}, {2401})
        save()
        mine = invites.picture()["groups"]["mine"]
        self.assertEqual({p: g[0] if g else p for p, g in mine.items()}, invites.picture()["right"]["groups"])

    def test_one_error_doesnt_hide_the_rest(self):
        save(circles=OPEN_CIRCLES)
        got = invites.picture()
        self.assertIn("`…`", got["circles"]["error"])
        self.assertEqual((got["tree"]["error"], got["groups"]["error"]), (None, None))
        self.assertEqual(got["circles"]["file"], CIRCLES)

    def test_every_player_has_a_place_on_the_page(self):
        js = (helpers.REPO / "datashift/web/guide.js").read_text(encoding="utf-8")
        code = js[js.index("function invites(kind)"):]
        for player in (*data.TREE, *data.ROUND, *data.RING, *data.FAMILY, *data.GUEST, *(f'"{d}"' for d in data.DEVICES)):
            self.assertIn(f"{player}: [", code)

    def test_the_page_can_ask(self):
        s = game.load()
        with mock.patch.object(game, "load", return_value=s), mock.patch.object(game, "_require_open"):
            status, got = request("GET", "/api/missions/4.R/invites")
            self.assertEqual((status, len(got["by"]), got["tree"]["mine"]), (200, 14, None))
            self.assertEqual(request("GET", "/api/missions/4.S/invites")[0], 400)
            self.assertEqual(request("GET", "/api/missions/4.R/watch/2")[0], 200)
        self.assertNotEqual(request("GET", "/api/missions/4.R/invites")[0], 200)       # not before the player gets there


class ErrorsTest(unittest.TestCase):
    """The mistakes that this guide invites, in the player's own files. The "Error?" window explains them, too."""

    MISTAKES = (
        (OPEN_TREE, "`…`"), (OPEN_CIRCLES, "`…`"),
        (swap(DOWN, ("WITH RECURSIVE", "WITH")), "WITH RECURSIVE"),
        (swap(DOWN, ("SELECT f.top, p.player_id,", "SELECT p.player_id,")), "same number of columns"),
        (swap(DOWN, ("f.level + 1", "level + 1"), ("0 AS level", "0 AS lvl")), "level"),
        (swap(DOWN, ("p.invited_by = f.player_id", "p.invited_by = player_id")), "player_id"),
        (swap(ROUND, ("list_contains(w.path, w.now)", "list_contains(w.now, w.path)")), "list_contains"),
        (swap(ROUND, ("[player_id] AS path", "player_id AS path")), "list"),
        (swap(SHARED, ("HAVING count(*) <= 10", "WHERE count(*) <= 10")), "HAVING"),
        (swap(SHARED, ("min(other) AS group_id, player_id\nFROM reach\nGROUP BY player_id", "min(other) AS group_id, player_id\nFROM reach")), "GROUP BY"),
        (swap(DOWN, ("UNION ALL", "")), "SELECT"),
    )

    def error(self, sql: str):
        with sandbox(lambda con: data.fill(con, players=100)) as con:
            with self.assertRaises(duckdb.Error, msg=sql) as said:
                con.execute(sql)
                con.execute("SELECT * FROM " + re.search(r"VIEW (\w+)", sql)[1]).fetchall()
            return said.exception, tables_of(con)()

    def test_the_mistakes(self):
        for sql, part in self.MISTAKES:
            with self.subTest(part):
                error, tables = self.error(sql)
                why = explain(sql, error, lambda: tables)
                self.assertIsNotNone(why, error)
                self.assertIn(part, f"{why['what']} {why['fix']}")

    def test_the_error_window(self):
        helpers.fresh_root("sql")
        for sql, part in self.MISTAKES:
            with self.subTest(part):
                path = {"tree": TREE, "circles": CIRCLES, "device_groups": GROUPS}[re.search(r"VIEW (\w+)", sql)[1]]
                save(None, None, None)
                (ROOT / path).write_text(sql, encoding="utf-8")
                got = pasted.read(f"D .read {path}\n{self.error(sql)[0]}")
                self.assertTrue(got["why"] or got["needs"] == "query", got)            # some of them ask for the query, too


if __name__ == "__main__":
    unittest.main()
