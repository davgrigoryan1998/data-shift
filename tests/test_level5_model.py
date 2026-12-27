"""Task 5.N: one sheet becomes four tables. The SQL is put together from the guide, so a guide that doesn't work fails here.

Without Docker: the sheet itself, and the rules of tables that only exist as a description. With DATASHIFT_DOCKER=1: the whole guide on a real
Postgres, with every number that it promises, and the mistakes that people make in these tables.
"""
import contextlib
import copy
import datetime as dt
import io
import os
import re
import unittest
from collections import Counter
from unittest import mock

import psycopg

from tests import helpers
from tests.test_server import request
from datashift import game, promo
from datashift.checks import base, level5_model as check
from datashift.content import MISSIONS
from datashift.paths import ROOT
from datashift.sqlerrors import explain
from datashift.tools import promo_sheet

TASK = MISSIONS["5.N"]
GUIDE = TASK["body"]
SQL = [code.strip() for code in re.findall(r"^```sql\n(.*?)^```", GUIDE, re.S | re.M)]


def the(start: str) -> str:
    """The query of the guide with these words at its start."""
    found = [s for s in SQL if s.startswith(start)]
    if len(found) != 1:
        raise AssertionError(f"{len(found)} queries of the guide start with: {start}")
    return found[0]


def swap(text: str, *pairs: tuple[str, str]) -> str:
    for old, new in pairs:
        if text.count(old) != 1:
            raise AssertionError(f"{text.count(old)} times: {old}")
        text = text.replace(old, new)
    return text


FIRST_TABLES, MANAGERS, REFUSED = the("-- Start from zero"), the("INSERT INTO promo.managers"), the("INSERT INTO promo.campaigns")
VIEW, RENAME = the("CREATE VIEW"), the("UPDATE promo.campaigns")
# What the player writes without the guide
CAMPAIGNS = swap(REFUSED, ("SELECT DISTINCT s.campaign", "SELECT DISTINCT ON (s.campaign) s.campaign"),
                 ("m.name = s.manager;", "m.name = s.manager\nORDER BY s.campaign, s.given_on DESC, s.bonus_id DESC;"))
BRIDGE = """CREATE TABLE promo.campaign_games (
    campaign_id integer REFERENCES promo.campaigns (campaign_id),
    game_id integer REFERENCES games (game_id),
    PRIMARY KEY (campaign_id, game_id)
);"""
BONUSES = """CREATE TABLE promo.bonuses (
    bonus_id integer PRIMARY KEY,
    player_id integer NOT NULL REFERENCES players (player_id),
    campaign_id integer NOT NULL REFERENCES promo.campaigns (campaign_id),
    amount numeric(10,2) NOT NULL CHECK (amount > 0),
    given_on date NOT NULL
);"""
PAIRS = re.search(r"```sql\n(.*?)```", TASK["hints"][0]["text"], re.S)[1].strip()
FILL = """INSERT INTO promo.bonuses (bonus_id, player_id, campaign_id, amount, given_on)
SELECT s.bonus_id, s.player_id, c.campaign_id, s.amount, s.given_on
FROM promo.sheet AS s
JOIN promo.campaigns AS c ON c.name = s.campaign;"""
WINTER = "INSERT INTO promo.campaigns (name, manager_id)\nSELECT 'Winter Cup', manager_id FROM promo.managers WHERE name = 'Julia Costa';"
WHOLE = "\n\n".join([FIRST_TABLES, BRIDGE, BONUSES, MANAGERS, CAMPAIGNS, PAIRS, FILL, VIEW, RENAME, WINTER]) + "\n"

PEOPLE = [(i, f"player{i}") for i in range(1, 501)]
NAMES = ["Champions League", "Lucky Sevens", "Roland Garros", "Royal Roulette", "La Liga", "Viking Reels", "US Open", "NBA", "Pirate Bay", "Fruit Party"]


class SheetTest(unittest.TestCase):
    """The mistakes in the sheet are there on purpose, and the guide counts them."""

    @classmethod
    def setUpClass(cls):
        cls.rows = [dict(zip(promo_sheet.COLUMNS, r)) for r in promo_sheet.rows(PEOPLE, NAMES)]

    def of(self, campaign: str) -> list[dict]:
        return [r for r in self.rows if r["campaign"] == campaign]

    def test_the_numbers_of_the_guide(self):
        self.assertEqual(len(self.rows), promo_sheet.BONUSES)
        self.assertIn(f"{promo_sheet.BONUSES:,} bonuses", GUIDE)
        self.assertEqual(sum(r["amount"] for r in self.rows), 21535)
        self.assertIn("€21,535.00", GUIDE)
        self.assertEqual(len({r["campaign"] for r in self.rows}), 11)
        self.assertEqual(len({(r["manager"], r["manager_email"]) for r in self.rows}), 6)
        self.assertEqual(len({r["manager"] for r in self.rows}), 5)
        self.assertEqual(len({(r["campaign"], g) for r in self.rows for g in r["games"].split(", ")}), 25)
        self.assertEqual(len(self.of("VIP Birthday")), 1)
        self.assertEqual(Counter(r["manager"] for r in self.of("Welcome Week")), {"Nina Sorel": 212, "Omar Haddad": 9})
        self.assertEqual([r["bonus_id"] for r in self.rows], list(range(1, promo_sheet.BONUSES + 1)))
        self.assertEqual([r["given_on"] for r in self.rows], sorted(r["given_on"] for r in self.rows))

    def test_only_one_campaign_has_two_managers(self):
        self.assertEqual({c for c in {r["campaign"] for r in self.rows} if len({r["manager"] for r in self.of(c)}) > 1}, {"Welcome Week"})

    def test_a_shortcut_is_never_right(self):
        """The biggest or the smallest name, and the most frequent email, are wrong somewhere. Only the newest row is right."""
        week, newest = self.of("Welcome Week"), self.rows[-1]
        self.assertEqual(week[-1]["manager"], "Nina Sorel")
        self.assertEqual(max(r["manager"] for r in week), "Omar Haddad")
        omar = [r for r in self.rows if r["manager"] == "Omar Haddad"]
        self.assertEqual(omar[-1]["manager_email"], "omar.haddad@playline.example")
        self.assertEqual(min(r["manager_email"] for r in omar), promo_sheet.OLD_MAIL)
        self.assertEqual(Counter(r["manager_email"] for r in omar).most_common(1)[0][0], promo_sheet.OLD_MAIL)
        self.assertEqual(newest["given_on"], dt.date(2026, 11, 30))

    def test_the_same_every_time(self):
        self.assertEqual(promo_sheet.rows(PEOPLE, NAMES), promo_sheet.rows(PEOPLE, NAMES))

    def test_too_few_players(self):
        cur = mock.Mock()
        cur.fetchall.side_effect = [PEOPLE[:20], [(n,) for n in NAMES]]
        with self.assertRaises(SystemExit) as said:
            promo_sheet.fill(cur)
        self.assertIn("It has found 20 and 10", str(said.exception))
        self.assertEqual(cur.execute.call_count, 2)          # it only has looked, and written nothing

    def test_the_tool_has_no_traceback(self):
        with mock.patch("datashift.tools.app_activity._connect", side_effect=psycopg.OperationalError("connection refused\nmore")), self.assertRaises(SystemExit) as said:
            promo_sheet.main()
        self.assertEqual(str(said.exception), "Could not connect to your database: connection refused")


def column(name: str, needed: bool = True) -> dict:
    return {"name": name, "type": "integer", "needed": needed, "own": False}


def table(columns: str, pk: list, unique: list = (), keys: dict | None = None) -> dict:
    """A table as promo.read() describes it. A ? after the name of a column: it can be empty."""
    return {"columns": [column(c.rstrip("?"), not c.endswith("?")) for c in columns.split()], "pk": pk, "unique": [pk, *unique], "checks": [],
            "keys": [{"columns": [c], "to": promo.POINTS_TO[t]} for c, t in (keys or {}).items()]}


GOOD = {"managers": table("manager_id name email", ["manager_id"], [["email"]]),
        "campaigns": table("campaign_id name manager_id", ["campaign_id"], [["name"]], {"manager_id": "managers"}),
        "campaign_games": table("campaign_id game_id", ["campaign_id", "game_id"], keys={"campaign_id": "campaigns", "game_id": "games"}),
        "bonuses": table("bonus_id player_id campaign_id amount given_on", ["bonus_id"], keys={"player_id": "players", "campaign_id": "campaigns"})}


class RulesTest(unittest.TestCase):
    """Which rule refuses which accident, without a database."""

    def setUp(self):
        self.tables = copy.deepcopy(GOOD)
        patch = mock.patch.object(promo, "_refuses_amount", return_value=True)
        self.amount = patch.start()
        self.addCleanup(patch.stop)

    def states(self) -> dict:
        return {a["id"]: a["state"] for a in promo.accidents(None, {"tables": self.tables, "views": []})}

    def why(self, key: str) -> str:
        return next(a["why"] for a in promo.accidents(None, {"tables": self.tables, "views": []}) if a["id"] == key)

    def test_good_tables(self):
        self.assertEqual(set(self.states().values()), {"safe"})
        found = {"tables": self.tables, "views": []}
        self.assertEqual((promo.too_strict(found), promo.copies(found)), ([], []))
        self.assertEqual(self.why("pair"), "`PRIMARY KEY (campaign_id, game_id)` says no.")
        self.assertEqual(self.why("email"), "`UNIQUE (email)` says no.")

    def test_only_the_sheet(self):
        self.tables = {}
        self.assertEqual(set(self.states().values()), {"sheet"})
        self.assertEqual(len(self.states()), 8)

    def test_a_foreign_key_does_not_refuse_an_empty_value(self):
        self.tables["bonuses"] = table("bonus_id player_id? campaign_id amount", ["bonus_id"], keys={"player_id": "players", "campaign_id": "campaigns"})
        self.assertEqual([k for k, s in self.states().items() if s == "open"], ["player"])
        self.assertIn("can be empty", self.why("player"))

    def test_the_foreign_key_of_another_table(self):
        self.tables["campaign_games"]["keys"][1]["to"] = ("promo", "managers")
        self.assertIn("It points to `managers`", self.why("game"))

    def test_a_name_and_a_manager_together_are_not_enough(self):
        """UNIQUE (name, manager_id) lets one campaign have two managers."""
        self.tables["campaigns"]["unique"] = [["campaign_id"], ["name", "manager_id"]]
        self.assertEqual(self.states()["manager"], "open")

    def test_a_third_column_in_the_key(self):
        self.tables["campaign_games"] = table("id campaign_id game_id", ["id"], keys={"campaign_id": "campaigns", "game_id": "games"})
        self.assertEqual(self.states()["pair"], "open")
        self.tables["campaign_games"]["unique"].append(["game_id", "campaign_id"])
        self.assertEqual(self.states()["pair"], "safe")

    def test_the_first_amount_that_gets_in(self):
        for refused, said in (((), "−€50 gets in."), ((-50,), "€0 gets in."), ((-50, 0), "An empty amount gets in.")):
            self.amount.side_effect = lambda conn, t, value: value in refused
            self.assertEqual(self.why("minus"), said)

    def test_too_strict(self):
        for name, cols, said in (("campaign_games", ["campaign_id"], "a campaign with two games"), ("campaign_games", ["game_id"], "a game in two campaigns"),
                                 ("campaigns", ["manager_id"], "a manager with two campaigns"), ("bonuses", ["campaign_id", "player_id"], "a second bonus")):
            tables = copy.deepcopy(GOOD)
            tables[name]["unique"].append(cols)
            strict = promo.too_strict({"tables": tables, "views": []})
            self.assertEqual(len(strict), 1, strict)
            self.assertIn(said, strict[0])

    def test_a_second_copy(self):
        self.tables["bonuses"]["columns"] += [column("username"), column("note")]
        self.tables["campaigns"]["columns"].append(column("Manager_Email"))
        self.assertEqual(promo.copies({"tables": self.tables, "views": []}), ["`campaigns.Manager_Email`", "`bonuses.username`"])


class PageTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root()

    def test_the_picture_without_a_database(self):
        with mock.patch.object(promo, "connect", side_effect=base.DatabaseError("Could not connect. Is your database running? Start it with x")):
            self.assertEqual(promo.picture(), {"error": "Could not connect. Is it running?"})
        with mock.patch.object(promo, "connect", side_effect=ValueError("first line\nsecond line")):
            self.assertEqual(promo.picture(), {"error": "The game can't read your tables: first line"})

    def test_only_this_task_has_tables(self):
        with mock.patch.object(game, "_require_open"), mock.patch.object(promo, "picture", return_value={"error": "x"}):
            self.assertEqual(request("GET", "/api/missions/5.N/tables"), (200, {"error": "x"}))
            self.assertEqual(request("GET", "/api/missions/5.4/tables")[0], 400)
        self.assertNotEqual(request("GET", "/api/missions/5.N/tables")[0], 200)       # not before the player gets there

    def test_the_guide_has_one_map(self):
        self.assertEqual(GUIDE.count("```tables\n"), 1)
        self.assertEqual([c for c, _, _ in promo.HOMES], list(promo_sheet.COLUMNS))

    def test_the_file_is_read_without_its_comments(self):
        def said(text: str) -> str:
            (ROOT / "sql").mkdir(exist_ok=True)
            (ROOT / check.FILE).write_text(text, encoding="utf-8")
            rep = base.Report()
            check._file(rep)
            return rep.items[0]["detail"]
        self.assertEqual(said(WHOLE), "")
        self.assertIn("`CREATE TABLE promo.bonuses`", said(WHOLE.replace("CREATE TABLE promo.bonuses", "-- CREATE TABLE promo.bonuses")))
        self.assertIn("Winter Cup", said(WHOLE.replace("Winter Cup", "Summer Cup")))
        self.assertEqual(said(WHOLE.replace("CREATE TABLE", "create table if not exists").replace("CREATE VIEW", "CREATE OR REPLACE VIEW")), "")


@unittest.skipUnless(os.environ.get("DATASHIFT_DOCKER"), "needs Docker: set DATASHIFT_DOCKER=1 to run it")
class RealPostgresTest(unittest.TestCase):
    """The guide on a real Postgres, step by step, and then the mistakes."""

    @classmethod
    def setUpClass(cls):
        helpers.fresh_root("sql")
        helpers.start_postgres(cls)
        cls.conn = psycopg.connect(**base.conn_params(), autocommit=True)
        cls.addClassCleanup(cls.conn.close)
        cls.conn.execute("CREATE TABLE players (player_id bigint PRIMARY KEY, username text NOT NULL UNIQUE)")
        cls.conn.execute("CREATE TABLE games (game_id integer PRIMARY KEY, name text NOT NULL)")
        cls.conn.execute("INSERT INTO players SELECT i, 'player' || i FROM generate_series(1, 700) i")
        with cls.conn.cursor() as cur:
            cur.executemany("INSERT INTO games VALUES (%s, %s)", list(enumerate(["Reels, Reels", *NAMES], 1)))

    def setUp(self):
        self.conn.execute("DROP SCHEMA IF EXISTS promo CASCADE")
        (ROOT / check.FILE).unlink(missing_ok=True)

    def ask(self, sql: str) -> list[tuple]:
        return self.conn.execute(sql).fetchall()

    def sheet(self) -> str:
        with contextlib.redirect_stdout(io.StringIO()) as out:
            promo_sheet.main()
        return out.getvalue().strip()

    def save(self, text: str) -> None:
        (ROOT / check.FILE).write_text(text, encoding="utf-8")
        with self.conn.transaction():
            self.conn.execute(text)

    def says(self, *changes: tuple[str, str], then: str = "") -> dict:
        """What the check says to the whole file with these changes: {label: detail} of everything that isn't right."""
        self.save(swap(WHOLE, *changes))
        if then:
            self.conn.execute(then)
        return self.wrong()

    def wrong(self) -> dict:
        return {i["label"]: i["detail"] for i in check.promo_tables({}).items if not i["ok"]}

    def safe(self) -> int:
        return sum(a["state"] == "safe" for a in promo.picture()["accidents"])

    def test_follow_the_guide(self):
        self.assertIn("promo_sheet", next(iter(self.wrong().values())))
        self.assertIn("Start with step 1", promo.picture()["error"])
        # Step 1 and 2
        self.assertIn(self.sheet(), GUIDE)
        self.assertEqual(len(self.ask(the("SELECT * FROM promo.sheet ORDER BY"))), 5)
        self.assertEqual([r[:2] for r in sorted(self.ask(the("SELECT manager, count(*)")))], [("Nina Sorel", 212), ("Omar Haddad", 9)])
        lists = dict(self.ask(the("SELECT DISTINCT campaign, games")))
        self.assertEqual(len(lists), 11)
        self.assertEqual(Counter(lists["Goal Rush"].split(", ")).most_common(1)[0][1], 2)
        self.assertEqual(len(self.ask(the("SELECT * FROM promo.sheet WHERE"))), 1)
        self.assertEqual((self.safe(), [t["name"] for t in promo.picture()["tables"]]), (0, ["players", "games"]))
        # Step 4: two tables, three accidents fewer
        self.save(FIRST_TABLES)
        self.assertEqual(self.safe(), 3)
        self.assertIn("campaign_games", next(iter(self.wrong().values())))
        # Step 5: the table says no
        self.assertEqual(len(self.ask(the("SELECT DISTINCT manager, manager_email"))), 6)
        self.save(FIRST_TABLES + "\n" + MANAGERS)
        with self.assertRaises(psycopg.errors.UniqueViolation) as no:
            self.conn.execute(REFUSED)
        said = str(no.exception).splitlines()
        self.assertIn(said[0], GUIDE)
        self.assertIn(said[1].split(":", 1)[1].strip(), GUIDE)
        self.assertIn("`name` must be different in every row, and `Welcome Week` is already there", explain(REFUSED, no.exception)["what"])
        self.save("\n".join([FIRST_TABLES, MANAGERS, CAMPAIGNS]))
        owners = dict(self.ask(the("SELECT c.name, m.name AS manager")))
        self.assertEqual((len(owners), owners["Welcome Week"]), (11, "Nina Sorel"))
        # Step 6
        self.assertEqual(len(self.ask(the("SELECT DISTINCT campaign, unnest"))), 25)
        self.save("\n".join([FIRST_TABLES, BRIDGE, BONUSES, MANAGERS, CAMPAIGNS, PAIRS, FILL]))
        self.assertEqual([tuple(map(float, r)) for r in self.ask(the("SELECT (SELECT count(*)"))], [(25, 1840, 21535)])
        self.assertEqual(self.safe(), 8)
        # Step 7
        self.save("\n".join([FIRST_TABLES, BRIDGE, BONUSES, MANAGERS, CAMPAIGNS, PAIRS, FILL, VIEW]))
        other = the("SELECT bonus_id, username, campaign")
        self.assertEqual(len(self.ask(other)), 397)
        self.assertIn("*You should see* 397 rows", GUIDE)
        self.assertEqual(self.ask(other.replace("promo.sheet", "promo.x").replace("promo.bonus_list", "promo.sheet").replace("promo.x", "promo.bonus_list"))[0][0],
                         self.ask(other)[0][0])
        # Step 8
        self.assertEqual(self.conn.execute(RENAME).rowcount, 1)
        self.assertEqual(self.ask("SELECT count(*) FROM promo.bonus_list WHERE campaign = 'First Week'"), [(221,)])
        self.save(WHOLE)
        self.save(WHOLE)            # it can run again at any time
        self.assertEqual(self.wrong(), {})
        picture = promo.picture()
        self.assertEqual({t["name"]: t["rows"] for t in picture["tables"]},
                         {"managers": 5, "campaigns": 12, "campaign_games": 25, "bonuses": 1840, "players": 700, "games": 11})
        self.assertTrue(all(c["home"] for c in picture["sheet"]), picture["sheet"])
        self.assertEqual((picture["strict"], sum(bool(c["to"]) for t in picture["tables"] for c in t["columns"])), ([], 5))
        # The tool can write the sheet again, and leaves the four tables alone
        self.sheet()
        self.assertEqual(self.wrong(), {})

    def test_the_map_is_right_about_every_accident(self):
        """The game only reads the rules. Here, the accidents really happen."""
        self.sheet()
        self.save(WHOLE)
        self.assertEqual(self.safe(), 8)
        for sql in ("INSERT INTO promo.campaigns (name, manager_id) SELECT name, manager_id + 1 FROM promo.campaigns WHERE name = 'Goal Rush'",
                    "INSERT INTO promo.campaigns (name) VALUES ('Nobody')", "INSERT INTO promo.campaigns (name, manager_id) VALUES ('Nobody', 99)",
                    "INSERT INTO promo.managers (name, email) VALUES ('Omar Two', 'omar.haddad@playline.example')",
                    "INSERT INTO promo.campaign_games SELECT * FROM promo.campaign_games LIMIT 1",
                    "INSERT INTO promo.campaign_games SELECT campaign_id, 999 FROM promo.campaigns LIMIT 1", "INSERT INTO promo.campaign_games VALUES (999, 1)",
                    "INSERT INTO promo.bonuses SELECT 9001, 99999, campaign_id, 5, '2026-12-01' FROM promo.campaigns LIMIT 1",
                    "INSERT INTO promo.bonuses SELECT 9001, NULL, campaign_id, 5, '2026-12-01' FROM promo.campaigns LIMIT 1",
                    "INSERT INTO promo.bonuses VALUES (9001, 1, 999, 5, '2026-12-01')",
                    *(f"INSERT INTO promo.bonuses SELECT 9001, 1, campaign_id, {amount}, '2026-12-01' FROM promo.campaigns LIMIT 1" for amount in ("-50", "0", "NULL"))):
            with self.subTest(sql), self.assertRaises(psycopg.errors.IntegrityError):
                self.conn.execute(sql)
        self.conn.execute("INSERT INTO promo.bonuses SELECT 9001, 1, campaign_id, 5, '2026-12-01' FROM promo.campaigns LIMIT 1")
        self.assertEqual(list(self.wrong().values()), ["There are 1 bonuses that aren't in the sheet"])

    def test_the_game_writes_nothing(self):
        self.sheet()
        self.save(WHOLE)
        changes = "SELECT relname, n_tup_ins, n_tup_upd, n_tup_del FROM pg_stat_user_tables ORDER BY relname"
        self.conn.execute("SELECT pg_stat_force_next_flush()")
        before = self.ask(changes)
        check.promo_tables({})
        promo.picture()
        self.assertEqual(self.ask(changes), before)

    def test_other_ways_that_are_right(self):
        self.sheet()
        for change in (
                # the key first, and the pair as UNIQUE
                [("    PRIMARY KEY (campaign_id, game_id)\n", "    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,\n    UNIQUE (game_id, campaign_id)\n"),
                 ("campaign_id integer REFERENCES promo.campaigns (campaign_id),", "campaign_id integer NOT NULL REFERENCES promo.campaigns,"),
                 ("game_id integer REFERENCES games (game_id),", "game_id integer NOT NULL REFERENCES games,")],
                # another CHECK that says the same, and a limit above it
                [("CHECK (amount > 0)", "CHECK (NOT amount <= 0 AND amount < 10000)")],
                [("CHECK (amount > 0)", "CHECK (amount BETWEEN 0.01 AND 500)")],
                # the email without big and small letters, in an index
                [("email      text NOT NULL UNIQUE\n);", "email      text NOT NULL\n);\nCREATE UNIQUE INDEX one_email ON promo.managers (lower(email));")],
                # row_number() in the place of DISTINCT ON
                [("SELECT DISTINCT ON (manager) manager, manager_email\nFROM promo.sheet\nORDER BY manager, given_on DESC, bonus_id DESC;",
                  "SELECT manager, manager_email FROM (SELECT *, row_number() OVER (PARTITION BY manager ORDER BY given_on DESC, bonus_id DESC) AS n FROM promo.sheet) x WHERE n = 1;")],
                # Winter Cup with the right name from the start, and one more column that is nobody's copy
                [("    given_on date NOT NULL\n", "    given_on date NOT NULL,\n    note text\n")]):
            with self.subTest(change[0][1]):
                self.assertEqual(self.says(*change), {})

    def test_mistakes_in_the_tables(self):
        self.sheet()
        accidents, day, once = "None of the eight accidents can happen", "An ordinary day still works", "Every fact has only one place"
        for label, said, *change in (
                (accidents, "`player_id` can be empty", ("player_id integer NOT NULL REFERENCES", "player_id integer REFERENCES")),
                (accidents, "Nothing checks if `player_id`", (" REFERENCES players (player_id)", "")),
                (accidents, "€0 gets in", ("CHECK (amount > 0)", "CHECK (amount >= 0)")),
                (accidents, "−€50 gets in", (" CHECK (amount > 0)", "")),
                (accidents, "An empty amount gets in", ("amount numeric(10,2) NOT NULL", "amount numeric(10,2)")),
                (accidents, "a pair can be there only once", ("game_id integer REFERENCES games (game_id),\n    PRIMARY KEY (campaign_id, game_id)", "game_id integer REFERENCES games (game_id)")),
                (accidents, "an email can be there only once", ("email      text NOT NULL UNIQUE", "email      text NOT NULL")),
                (accidents, "a name can be there only once", ("name        text NOT NULL UNIQUE", "name        text NOT NULL"))):
            with self.subTest(said):
                wrong = self.says(*change)
                self.assertEqual(list(wrong), [label], wrong)
                self.assertIn(said, wrong[label])
        with self.subTest("a copy"):
            wrong = self.says(("    given_on date NOT NULL\n", "    given_on date NOT NULL,\n    username text\n"))
            self.assertEqual(wrong, {once: "`bonuses.username` is a copy of something that stands in another table. Leave it out, and join when you need it"})
        with self.subTest("too strict"):
            wrong = self.says(("PRIMARY KEY (campaign_id, game_id)", "PRIMARY KEY (campaign_id)"), (PAIRS, PAIRS.rstrip(";") + "\nON CONFLICT DO NOTHING;"))
            self.assertIn("a campaign with two games", wrong[day])
            self.assertIn("14 of 25 pairs are missing", wrong["Every campaign has its games, one row for each"])

    def test_mistakes_in_the_rows(self):
        self.sheet()
        managers, campaigns, games = "Five managers, each with the newest email", "Every campaign has the manager of its newest row", "Every campaign has its games, one row for each"
        bonuses, view = "All bonuses have arrived", "The bonus team has its list again: `promo.bonus_list`"
        oldest = ("ORDER BY manager, given_on DESC, bonus_id DESC;", "ORDER BY manager, given_on, bonus_id;")
        for label, said, *changes in (
                (managers, "Omar Haddad has an old email", oldest),
                (campaigns, "Welcome Week belongs to Omar Haddad", (CAMPAIGNS, swap(REFUSED, ("DISTINCT s.campaign, m.manager_id", "s.campaign, max(m.manager_id)"), (";", "\nGROUP BY s.campaign;")))),
                (games, "14 of 25 pairs are missing", (PAIRS, PAIRS.replace("unnest(string_to_array(games, ', '))", "split_part(games, ', ', 1)"))),
                (bonuses, "Did the join also ask for the manager?", (FILL, FILL.replace("c.name = s.campaign;", "c.name = s.campaign\nJOIN promo.managers AS m ON m.manager_id = c.manager_id AND m.name = s.manager;"))),
                (bonuses, "another amount", (FILL, FILL.replace("s.amount,", "round(s.amount * 1.1, 2),"))),
                (view, "once for every game", ("JOIN promo.managers AS m USING (manager_id);", "JOIN promo.managers AS m USING (manager_id)\nJOIN promo.campaign_games USING (campaign_id);")),
                (view, "Make a view of it", ("DROP VIEW IF EXISTS promo.bonus_list;", "DROP TABLE IF EXISTS promo.bonus_list;"), ("CREATE VIEW", "CREATE TABLE")),
                (view, "These columns are missing: manager_email", (", m.email AS manager_email", ""))):
            with self.subTest(said):
                self.conn.execute("DROP VIEW IF EXISTS promo.bonus_list")
                wrong = self.says(*changes)
                self.assertIn(label, wrong)
                self.assertIn(said, wrong[label])
                self.assertLessEqual(len(wrong), 2, wrong)
                self.conn.execute("DROP SCHEMA promo CASCADE")
                self.sheet()

    def test_mistakes_in_step_8(self):
        self.sheet()
        for said, *change in (("no campaign with the name First Week", (RENAME, "")), ("Both names are in the table", (RENAME, swap(WINTER, ("Winter Cup", "First Week")))),
                              ("It belongs to Ada Moreau", ("WHERE name = 'Julia Costa'", "WHERE name = 'Ada Moreau'")), ("no campaign with the name Winter Cup", ("Winter Cup", "Wintercup"))):
            with self.subTest(said):
                self.assertTrue(any(said in detail for detail in self.says(*change).values()), self.wrong())
        # Everything right in the database, but the file doesn't say so
        self.save(WHOLE)
        (ROOT / check.FILE).write_text(WHOLE.replace(WINTER, ""), encoding="utf-8")
        self.assertEqual(list(self.wrong()), [f"Everything stands in `{check.FILE}`"])


if __name__ == "__main__":
    unittest.main()
