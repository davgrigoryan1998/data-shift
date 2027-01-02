"""Task 3.F: rules that live in the database. The SQL is taken from the guide, so a guide that doesn't work fails here.

Without Docker: the picture's sentences, the errors in plain words, and the numbers in the guide. With DATASHIFT_DOCKER=1: the whole guide on a real
Postgres, the check, and the mistakes that people really make.
"""
import contextlib
import io
import os
import re
import unittest
from unittest import mock

import psycopg

from tests import helpers
from tests.test_server import request
from datashift import game, pasted, rules, sees
from datashift.checks import base, level3_rules as check
from datashift.checks.level3_locks import statements
from datashift.content import MISSIONS
from datashift.paths import ROOT
from datashift.tools import limits

TASK = MISSIONS["3.F"]
GUIDE = TASK["body"]
SQL = [code.strip() for code in re.findall(r"^```sql\n(.*?)^```", GUIDE, re.S | re.M)]


def the(start: str, n: int = 0) -> str:
    found = [s for s in SQL if s.startswith(start)]
    if n >= len(found):
        raise AssertionError(f"{len(found)} pieces of the guide start with: {start}")
    return found[n]


GUARD = the("CREATE OR REPLACE TRIGGER").replace("TRIGGER log_limit\nAFTER", "TRIGGER guard_limit\nBEFORE").replace("care.log_limit()", "care.guard_limit()")
LOG_PART = "\n\n".join([the("CREATE TABLE IF"), the("CREATE OR REPLACE FUNCTION care.log"), the("CREATE OR REPLACE TRIGGER")])
RULES = "\n\n".join([LOG_PART, the("CREATE OR REPLACE FUNCTION care.guard"), GUARD]) + "\n"
VIKTOR = re.search(r"^```\n(CREATE OR REPLACE PROCEDURE.*?)^```", GUIDE, re.S | re.M)[1]
CLOSE = VIKTOR.replace("IN the_day", "the_day").replace("BEGIN\n", "BEGIN\n    DELETE FROM care.daily_totals WHERE day = the_day;\n").replace("= the_day\n", "= the_day AND status = 'paid'\n").rstrip() + ";\n"
REPORT = the("CREATE MATERIALIZED VIEW") + "\n" + the("SELECT d.day") + "\n\nCREATE UNIQUE INDEX limit_report_day ON care.limit_report (day);\n"


class RulesTest(unittest.TestCase):
    def test_the_guide_has_what_the_page_needs(self):
        self.assertEqual(re.findall(r"^```rules\n(\w+)\n```$", GUIDE, re.M), ["watch", "watch", "report"])
        self.assertIn("It has two mistakes", open(limits.__file__, encoding="utf-8").read())
        self.assertNotEqual(GUARD, the("CREATE OR REPLACE TRIGGER"))
        self.assertIn(f"CREATE PROCEDURE care.close_day(the_day date)", limits.PROCEDURE)
        body = lambda text: [line.strip() for line in text.split("BEGIN")[1].split("END;")[0].splitlines() if line.strip()]         # noqa: E731
        self.assertEqual(body(VIKTOR), body(limits.PROCEDURE))

    def test_the_endpoint(self):
        helpers.fresh_root()
        game.save(game.load())
        self.assertNotEqual(request("GET", "/api/missions/3.F/rules")[0], 200)
        with mock.patch.object(game, "_require_open"), mock.patch.object(rules, "picture", return_value={"triggers": []}):
            self.assertEqual(request("GET", "/api/missions/3.F/rules"), (200, {"triggers": []}))
            self.assertEqual(request("GET", "/api/missions/3.P/rules")[0], 400)
        with mock.patch.object(rules, "_counts", side_effect=sees.Off("Your database is off.")):
            self.assertEqual(rules.picture(), {"error": "Your database is off."})

    def test_the_errors(self):
        for text, what, fix in (
            ("ERROR:  function care.log_limit() does not exist", "no function `care.log_limit()`", "`CREATE FUNCTION`"),
            ("ERROR:  function care.log_limit must return type trigger", "made for triggers", "RETURNS trigger"),
            ("ERROR:  control reached end of trigger procedure without RETURN\nCONTEXT:  PL/pgSQL function care.log_limit()", "without giving the row back", "RETURN NEW;"),
            ('ERROR:  record "new" has no field "limit"\nCONTEXT:  PL/pgSQL function care.guard_limit() line 3 at IF', "no column `limit`", "behind `NEW.`"),
            ('ERROR:  trigger "log_limit" for relation "limits" already exists', "already has a trigger", "OR REPLACE"),
            ("ERROR:  care.close_day(unknown) is a procedure\nHINT:  To call a procedure, use CALL.", "is a procedure", "`CALL care.close_day(…);`"),
            ("ERROR:  care.log_limit() is not a procedure\nHINT:  To call a function, use SELECT.", "is a function", "`SELECT care.log_limit(…);`"),
            ('ERROR:  cannot change name of input parameter "the_day"\nHINT:  Use DROP PROCEDURE care.close_day(date) first.', "its parameter has the name `the_day`", "DROP PROCEDURE"),
            ('ERROR:  column reference "day" is ambiguous\nDETAIL:  It could refer to either a PL/pgSQL variable or a table column.', "two things at once", "`the_day`"),
            ("SQL Error [42601]: Unterminated dollar quote started at position 75 in SQL CREATE OR REPLACE FUNCTION care.log_limit() RETURNS trigger\nLANGUAGE plpgsql AS $$\nBEGIN. Expected terminating $$", "between two `$$`", "`$$;`"),
            ('ERROR:  unterminated dollar-quoted string at or near "$$\nBEGIN"', "between two `$$`", "`$$;`"),
            ('ERROR:  cannot refresh materialized view "care.limit_report" concurrently\nHINT:  Create a unique index with no WHERE clause on one or more columns of the materialized view.', "there only once", "CREATE UNIQUE INDEX ON care.limit_report"),
            ('ERROR:  cannot change materialized view "limit_report"', "stored result", "REFRESH MATERIALIZED VIEW"),
        ):
            with self.subTest(text[:60]):
                got = pasted.read(text)
                self.assertIn(what, got["why"]["what"])
                self.assertIn(fix, got["why"]["fix"])


@unittest.skipUnless(os.environ.get("DATASHIFT_DOCKER"), "needs Docker: set DATASHIFT_DOCKER=1 to run it")
class RealPostgresTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        helpers.fresh_root("sql")
        helpers.start_postgres(cls)
        sees.BEFORE.clear()
        cls.conn = psycopg.connect(**base.conn_params(), autocommit=True, options="-c TimeZone=Asia/Tbilisi")        # DBeaver takes the time zone of the computer
        cls.addClassCleanup(cls.conn.close)

    def setUp(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            limits.main()
        self.assertIn(out.getvalue().strip(), GUIDE)
        for name in (check.RULES, check.CLOSE, check.REPORT):
            (ROOT / name).unlink(missing_ok=True)

    def ask(self, sql: str):
        got = self.conn.execute(sql)
        return got.fetchall() if got.description else got.rowcount

    def script(self, sql: str) -> None:
        for s in statements(sql):
            self.ask(s)

    def write(self, rule: str = RULES, close: str = CLOSE, report: str = REPORT) -> None:
        for name, text in ((check.RULES, rule), (check.CLOSE, close), (check.REPORT, report)):
            (ROOT / name).write_text(text, encoding="utf-8")

    def play(self) -> None:
        """Everything until the end, fast."""
        self.script(RULES + CLOSE)
        self.ask(the("UPDATE care.limits SET daily_limit = 20"))
        self.ask(the("CALL"))
        self.ask(the("INSERT INTO care.deposits"))
        self.script(REPORT)
        self.write()

    def report(self) -> dict[str, str]:
        """The checks that fail, with what they say."""
        return {i["label"]: i["detail"] for i in check.rules_check({}).items if not i["ok"]}

    def fails(self, part: str) -> None:
        got = self.report()
        self.assertIn(part, " | ".join(got.values()), got)

    def test_the_guide(self):
        # 1 and 2
        self.assertEqual(self.ask(the("UPDATE care.limits SET daily_limit = 5000")), 1)
        (_, limit, at), = self.ask(the("SELECT * FROM care.limits"))
        self.assertEqual((limit, at.month), (5000, 8))
        self.assertEqual([t["name"] for t in rules.picture()["triggers"]], [])
        self.script(LOG_PART)
        self.ask(the("UPDATE care.limits SET daily_limit = 50 "))
        self.assertEqual(self.ask(the("SELECT player_id, old_limit")), [(42, 5000, 50, "test")])
        self.ask(the("UPDATE care.limits SET daily_limit = 50 "))
        begin = statements(the("BEGIN;"))
        self.assertEqual([self.ask(s) for s in begin][1:3], [5000, [(5001,)]])
        self.assertEqual(self.ask(the("SELECT count(*) FROM care.limit_changes")), [(1,)])
        # 3
        self.ask(the("CREATE OR REPLACE FUNCTION care.guard"))
        self.ask(GUARD)
        self.ask(the("UPDATE care.limits SET daily_limit = 20"))
        with self.assertRaises(psycopg.errors.RaiseException) as caught:
            self.ask(the("UPDATE care.limits SET daily_limit = 500 "))
        self.assertIn("ERROR: " + str(caught.exception).splitlines()[0], GUIDE)
        self.ask(the("UPDATE care.limits SET daily_limit = 80"))
        got = rules.picture()
        self.assertEqual([(t["name"], t["before"], t["on"]) for t in got["triggers"]], [("guard_limit", True, True), ("log_limit", False, True)])
        self.assertEqual((got["log"]["count"], got["log"]["last"][0]), (3, {"player": 78, "old": 50.0, "new": 80.0, "who": "test"}))
        self.assertEqual(got["report"]["kind"], None)
        # 4
        self.assertEqual(self.ask(the("SELECT pg_get_functiondef")), [(VIKTOR,)])
        self.ask(the("CALL"))
        total = the("SELECT count(*) AS rows")
        (n, once), = self.ask(total)
        self.ask(the("CALL"))
        (rows, twice), = self.ask(total)
        kinds = {s: euros for s, _, euros in self.ask(the("SELECT status"))}
        self.assertEqual(set(kinds), {"paid", "failed"})
        self.assertEqual((rows, twice, sum(kinds.values())), (2 * n, 2 * once, once))
        self.script(CLOSE)
        for _ in range(3):
            self.ask(the("CALL"))
        (good, paid), = self.ask(total)
        self.assertEqual(paid, kinds["paid"])
        for text in (f"{rows:,} rows and €{twice:,.0f}.", f"€{paid:,.0f} really arrived", f"number is €{once:,.0f}", f"{good:,} rows and €{paid:,.0f}, every time"):
            self.assertIn(text, GUIDE)
        # 5
        self.assertEqual(len(self.ask(the("SELECT d.day"))), 91)
        view, index = statements(REPORT)
        self.ask(view)
        newest = the("SELECT * FROM care.limit_report")
        before = self.ask(newest)
        self.ask(the("INSERT INTO care.deposits"))
        self.assertEqual(self.ask(newest), before)
        late = rules.picture()["report"]["days"][-1]
        self.assertEqual(late, {"day": "2026-12-01", "now": 10.0, "kept": None})
        self.ask(the("REFRESH MATERIALIZED VIEW care"))
        self.assertEqual(rules.picture()["report"]["days"][-1]["kept"], 10.0)
        with self.assertRaisesRegex(psycopg.Error, "concurrently"):
            self.ask(the("REFRESH MATERIALIZED VIEW CONCURRENTLY"))
        self.write(report=view + ";")
        self.fails("needs a unique index on the report")
        self.ask(index)
        self.ask(the("REFRESH MATERIALIZED VIEW CONCURRENTLY"))
        self.write()
        self.assertEqual(self.report(), {})
        self.assertEqual(self.ask("SELECT count(*) FROM pg_database WHERE datname LIKE 'datashift_check%'"), [(0,)])

    def test_the_question_about_after(self):
        self.script(RULES.replace("BEFORE UPDATE", "AFTER UPDATE"))
        self.ask("UPDATE care.limits SET daily_limit = 20 WHERE player_id = 77")
        self.ask("UPDATE care.limits SET daily_limit = 500 WHERE player_id = 77")
        self.assertEqual(self.ask("SELECT count(*) FROM care.limit_changes"), [(2,)])

    def test_what_goes_wrong_in_the_database(self):
        for part in ("There's none yet. Run your `sql/3.F_rules.sql`", "There's no table `care.limit_changes`", "There are none yet. Run `CALL", "no materialized view `care.limit_report` yet", "Create `sql/3.F_rules.sql`"):
            self.fails(part)
        self.script(LOG_PART)
        self.fails("The one with `BEFORE UPDATE` is missing")
        self.fails("`care.limit_changes` is still empty")
        self.ask("ALTER TABLE care.limits DISABLE TRIGGER log_limit")
        self.fails("The trigger `log_limit` is switched off")
        self.ask(the("CALL"))
        self.fails("There are 2,248 rows, and there should be 2,178")
        self.ask("CREATE VIEW care.limit_report AS " + the("SELECT d.day"))
        self.fails("is a normal view")
        self.ask("DROP VIEW care.limit_report")
        self.script(REPORT)
        self.fails("The deposit of player 7 from 1 December is missing")
        self.ask(the("INSERT INTO care.deposits"))
        self.fails("On 2026-12-01, €10.00 were paid in, and the report says €0.00")
        self.ask("DROP SCHEMA care CASCADE")
        self.fails("Run `python -m datashift.tools.limits`")
        self.assertIn("Start with step 1", rules.picture()["error"])

    def test_what_goes_wrong_in_the_files(self):
        self.play()
        self.assertEqual(self.report(), {})
        for text, said in ((RULES.replace("NEW.player_id, OLD.daily_limit, NEW.daily_limit", "NEW.player_id, NEW.daily_limit, OLD.daily_limit"), "Old and new are mixed up"),
                           (RULES.replace("FOR EACH ROW\nWHEN (OLD.daily_limit <> NEW.daily_limit)", "FOR EACH ROW"), "the log has new lines"),
                           (RULES.replace("BEFORE UPDATE", "AFTER UPDATE"), "`changed_at` still has the old time"), (LOG_PART, "`changed_at` still has the old time"),
                           (RULES.replace("RAISE EXCEPTION", "RAISE NOTICE"), "does its program `RAISE EXCEPTION`"),
                           (RULES.replace("NEW.daily_limit > OLD.daily_limit AND ", ""), "lowered the same limit again, and got an error"),
                           (RULES.replace(" AND OLD.changed_at > now() - interval '24 hours'", ""), "The last change was months ago"),
                           (RULES.replace("NEW.changed_at := now();\n    RETURN NEW;", "NEW.changed_at := now();\n    RETURN OLD;"), "limits, and the log is empty"),
                           (RULES.replace("OR REPLACE TRIGGER", "TRIGGER"), "Did you write `CREATE OR REPLACE`"), (RULES.replace("RETURNS trigger", "RETURNS integer", 1), "In `sql/3.F_rules.sql`, this stops with an error"),
                           ("-- nothing", "is still empty"), ("SELECT 1;", "no table `care.limit_changes`"), ("BEGIN;\n" + RULES, "without a `COMMIT;`")):
            with self.subTest(said):
                self.assertNotEqual(text, RULES)
                self.write(rule=text)
                self.fails(said)
        for text, said in ((VIKTOR.rstrip() + ";", "Deposits that failed are in the totals"), (CLOSE.replace("    DELETE FROM care.daily_totals WHERE day = the_day;\n", ""), "are there twice"),
                           (CLOSE.replace(" WHERE day = the_day;", ";"), "deletes the other days, too"), (CLOSE.replace("the_day", "day").replace("close_day(day", "close_day(the_day"), ""),
                           (CLOSE.replace("the_day", "my_day"), "cannot change name of input parameter"), (CLOSE.split("    INSERT")[0] + "END;\n$procedure$;", "Is the `INSERT` still there")):
            with self.subTest(said):
                self.write(close=text)
                self.fails(said)
        for text, said in ((REPORT.split("\n\nCREATE UNIQUE")[0], "Put the `CREATE UNIQUE INDEX` at its end"), (REPORT.replace("    WHERE status = 'paid'\n", ""), "On a small test day"),
                           (REPORT.replace(" AS at_limit", " AS hits"), "It needs the columns"), (REPORT.replace("MATERIALIZED VIEW", "TABLE"), "there's no materialized view"), (REPORT.replace(">= l.daily_limit", "> l.daily_limit"), "1 of them reached the limit")):
            with self.subTest(said):
                self.write(report=text)
                self.fails(said)

    def test_the_messages_are_the_real_ones(self):
        self.script(RULES)
        self.script(REPORT.split("\n\nCREATE UNIQUE")[0])
        func = "CREATE OR REPLACE FUNCTION care.x() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN {} END; $$"
        for before, sql in (((), "CREATE TRIGGER a AFTER UPDATE ON care.limits FOR EACH ROW EXECUTE FUNCTION care.nope()"),
                            (("CREATE FUNCTION care.one() RETURNS integer LANGUAGE sql AS 'SELECT 1'",), "CREATE TRIGGER a AFTER UPDATE ON care.limits FOR EACH ROW EXECUTE FUNCTION care.one()"),
                            ((func.format("PERFORM 1;"), "CREATE TRIGGER a BEFORE UPDATE ON care.limits FOR EACH ROW EXECUTE FUNCTION care.x()"), "UPDATE care.limits SET daily_limit = 1 WHERE player_id = 1"),
                            ((func.format("IF NEW.nope > 1 THEN RETURN OLD; END IF; RETURN NEW;"),), "UPDATE care.limits SET daily_limit = 1 WHERE player_id = 1"),
                            (("DROP TRIGGER a ON care.limits",), the("CREATE OR REPLACE TRIGGER").replace("OR REPLACE ", "")),
                            ((), "SELECT care.close_day('2026-11-30')"), ((), "CALL care.one()"), ((), CLOSE.replace("the_day", "my_day").rstrip().rstrip(";")),
                            ((), "CREATE FUNCTION care.y() RETURNS integer LANGUAGE plpgsql AS $$ BEGIN RETURN 1;"), ((), "REFRESH MATERIALIZED VIEW CONCURRENTLY care.limit_report"),
                            ((), "DELETE FROM care.limit_report"),
                            (("CREATE PROCEDURE care.z(day date) LANGUAGE plpgsql AS $$ BEGIN DELETE FROM care.daily_totals WHERE day = day; END; $$",), "CALL care.z('2026-11-30')")):
            with self.subTest(sql[:70]):
                for s in before:
                    self.ask(s)
                with self.assertRaises(psycopg.Error) as caught:
                    self.ask(sql)
                got = pasted.read("ERROR:  " + str(caught.exception))
                self.assertTrue((got.get("why") or {}).get("fix"), str(caught.exception))


if __name__ == "__main__":
    unittest.main()
