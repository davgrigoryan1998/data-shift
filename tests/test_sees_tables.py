"""The game sees your work in the database (sees_tables.py): 3.E, 3.T, 3.P and 3.F.

Without Docker: what the line says about the files while the database is off. With DATASHIFT_DOCKER=1: the four guides on a real Postgres, step by step,
with a look after each of them, and the mistakes that the line is made for.
"""
import contextlib
import io
import os
import time
import unittest
from unittest import mock

import psycopg

from tests import helpers, test_level3_locks as locks_guide, test_level3_parts as parts_guide, test_level3_rules as rules_guide
from tests.test_sees import Looks, put
from datashift import locks, sees, sees_tables
from datashift.checks import base, level3_locks
from datashift.content import MISSIONS
from datashift.paths import ROOT
from datashift.tools import limits, page_views, wallets

PAGE = "CREATE INDEX IF NOT EXISTS bets_player_placed_idx ON bets (player_id, placed_at);\n"
LOAD = "CREATE INDEX IF NOT EXISTS bets_updated_idx ON bets (updated_at);\n"


class FilesTest(Looks):
    """The database is off, and the files are looked at anyway."""
    def setUp(self):
        super().setUp()
        off = mock.patch.object(sees_tables, "_counts", side_effect=sees.Off("Your database is off."))
        off.start()
        self.addCleanup(off.stop)

    def test_indexes(self):
        self.assertIn("The file of this step is `sql/3.E_indexes.sql`", self.text("3.E", 2, odd=False))
        put("sql/3.E_indexes.sql", "-- my indexes\n")
        self.assertIn("no `CREATE INDEX` for the start page", self.text("3.E", 2, odd=False))
        put("sql/3.E_indexes.sql", "CREATE INDEX x ON bets (placed_at, player_id);")
        self.assertIn("the other way round", self.text("3.E", 2, odd=True))
        put("sql/3.E_indexes.sql", PAGE)
        self.assertEqual(self.text("3.E", 2, odd=True), "Your database is off.")
        said = self.text("3.E", 4, odd=False)
        self.assertIn("which column does it compare?", said)
        self.assertNotIn("updated_at", said)                # the player finds it
        put("sql/3.E_indexes.sql", PAGE + LOAD)
        self.assertEqual(self.text("3.E", 4, odd=True), "Your database is off.")

    def test_parts(self):
        put("sql/3.P_views.sql", parts_guide.the("CREATE TABLE log.views (").replace(") PARTITION BY RANGE (viewed_at)", ")"))
        self.assertIn("`PARTITION BY RANGE` is missing", self.text("3.P", 3, odd=False))
        put("sql/3.P_views.sql", parts_guide.the("CREATE TABLE log.views ("))
        self.assertIn("the part for February is missing", self.text("3.P", 3, odd=False))
        for night, said in (("DROP TABLE log.views_2026_06;", "makes December is missing"), (parts_guide.DECEMBER, "drops the oldest month is still missing"),
                            (parts_guide.NIGHT.replace("IF EXISTS ", ""), "can't run twice yet"), (parts_guide.NIGHT, "Your database is off.")):
            put("sql/3.P_new_month.sql", night)
            got = self.text("3.P", 7)
            self.assertIn(said, got)
            self.assertNotIn("2026_06", got)

    def test_rules(self):
        pieces = [rules_guide.the("CREATE TABLE IF"), rules_guide.the("CREATE OR REPLACE FUNCTION care.log"), rules_guide.the("CREATE OR REPLACE TRIGGER")]
        for n, said in enumerate(("function `care.log_limit` is still missing", "trigger `log_limit` is still missing", "Your database is off.")):
            put("sql/3.F_rules.sql", "\n".join(pieces[:n + 1]))
            self.assertIn(said, self.text("3.F", 2))
        self.assertIn("`care.guard_limit` is still missing", self.text("3.F", 3, odd=False))
        put("sql/3.F_rules.sql", rules_guide.RULES.replace(rules_guide.GUARD, ""))
        self.assertIn("your own trigger is missing", self.text("3.F", 3, odd=False))
        put("sql/3.F_report.sql", "CREATE VIEW care.limit_report AS SELECT 1")
        self.assertIn("should begin with `CREATE MATERIALIZED VIEW", self.text("3.F", 5, odd=True))
        put("sql/3.F_report.sql", "CREATE MATERIALIZED VIEW care.limit_report AS\n")
        self.assertIn("put the whole query behind it", self.text("3.F", 5, odd=False))

    def test_a_step_that_is_over_is_not_asked_for(self):
        """After a fresh start of the data, the line doesn't go back to the first steps."""
        for mid, last in (("3.T", 6), ("3.P", 7), ("3.F", 5)):
            got = self.look(mid)
            self.assertTrue(all(got[n]["gone"] for n in got if n < last and not (mid == "3.T" and n == 1) and not (mid == "3.P" and n == 3)), mid)


@unittest.skipUnless(os.environ.get("DATASHIFT_DOCKER"), "needs Docker: set DATASHIFT_DOCKER=1 to run it")
class Real(Looks):
    TOOL = None

    @classmethod
    def setUpClass(cls):
        helpers.fresh_root("sql")
        helpers.start_postgres(cls)

    def setUp(self):
        env = (ROOT / ".env").read_text()
        super().setUp()
        put(".env", env)
        locks.SEEN.clear()
        self.conn = self.open()

    def open(self, name: str = "DBeaver 26.1.0 - Main"):
        c = psycopg.connect(**base.conn_params(), autocommit=True, application_name=name, options="-c TimeZone=Asia/Tbilisi")
        self.addCleanup(c.close)
        return c

    def tool(self, which) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            which.main()

    def do(self, *pieces: str, conn=None) -> None:
        for text in pieces:
            for s in level3_locks.statements(text):
                (conn or self.conn).execute(s)

    def quick(self, mid: str) -> None:
        began = time.perf_counter()
        self.look(mid)
        self.assertLess(time.perf_counter() - began, 1.5)


class IndexTest(Real):
    def setUp(self):
        super().setUp()
        self.do("DROP TABLE IF EXISTS bets", """CREATE TABLE bets (bet_id int PRIMARY KEY, player_id int, placed_at timestamptz, updated_at timestamptz, status text);
            INSERT INTO bets SELECT i, i % 500, now() - i * interval '1 minute', now() - i * interval '1 minute', 'lost' FROM generate_series(1, 20000) AS i; ANALYZE bets;""")

    def test_the_way(self):
        put("sql/3.E_indexes.sql", PAGE)
        self.assertIn("Now run it in DBeaver", self.text("3.E", 2, odd=False))
        self.do(PAGE)
        self.assertEqual(self.done("3.E"), [2])
        self.assertIn("no index for your load yet", self.text("3.E", 4, odd=False))
        self.do(LOAD)
        self.assertIn("its line isn't in `sql/3.E_indexes.sql` yet", self.text("3.E", 4, odd=False))
        put("sql/3.E_indexes.sql", PAGE + LOAD)
        self.assertIn("hasn't used it yet", self.text("3.E", 4, odd=False))
        self.do("SELECT * FROM bets WHERE updated_at > now() - interval '5 minutes'")
        for _ in range(30):                 # Postgres writes this number down with a small delay
            if 4 in self.done("3.E"):
                break
            time.sleep(0.5)
        self.assertEqual(self.done("3.E"), [2, 4])
        self.assertIn("no index on `status` at the moment", self.text("3.E", 5, odd=False))
        self.do("CREATE INDEX bets_status_idx ON bets (status)")
        self.assertIn("`bets_status_idx` is there", self.text("3.E", 5, odd=False))
        self.do("DROP INDEX bets_status_idx")
        self.assertEqual(self.done("3.E"), [2, 4, 5])
        self.quick("3.E")

    def test_mistakes(self):
        put("sql/3.E_indexes.sql", PAGE)
        self.do("CREATE INDEX try_it ON bets (player_id)")
        self.assertIn("`placed_at` isn't its second column", self.text("3.E", 2, odd=True))
        self.do("DROP INDEX try_it", PAGE, "CREATE INDEX try_it ON bets (player_id)")
        self.assertIn("One index is too many. `try_it`", self.text("3.E", 5, odd=True))
        (ROOT / "sql/3.E_indexes.sql").unlink()
        self.assertIn("is in your database. Its line must also be in your file.", self.text("3.E", 2, odd=False))


class WalletTest(Real):
    later = locks_guide.RealPostgresTest.later

    def setUp(self):
        super().setUp()
        self.do("DROP SCHEMA IF EXISTS wallet CASCADE")

    def test_the_way(self):
        the, sql = locks_guide.the, locks_guide.SQL
        self.assertIn("aren't in your database yet", self.text("3.T", 1, odd=False))
        self.tool(wallets)
        self.assertIn("sees neither A nor B", self.text("3.T", 1, odd=False))
        nameless = self.open("psql")
        self.assertIn("`psql` without a name", self.text("3.T", 1, odd=True))
        nameless.close()
        a = self.open("A")
        self.assertIn("The game sees Terminal A. Terminal B isn't there yet.", self.text("3.T", 1, odd=False))
        b = self.open("B")
        self.assertEqual(self.done("3.T"), [1])
        first, broken, better, dinner, _ = [s for s in sql if s.startswith("BEGIN;")]
        # Step 2
        self.assertIn("like at the beginning", self.text("3.T", 2, odd=False))
        self.do(first, conn=a)
        self.assertIn("for everybody else, Mia still has 100.00", self.text("3.T", 2, odd=False))
        self.do(sql[sql.index(first) + 2], conn=a)
        self.assertIn("Now the second one, the one that goes wrong", self.text("3.T", 2, odd=False))
        with self.assertRaises(psycopg.errors.CheckViolation):
            self.do(broken, conn=a)
        self.assertIn("The transaction of Terminal A is broken. End it with `COMMIT;`", self.text("3.T", 2, odd=False))
        a.execute("COMMIT")
        self.assertEqual(self.done("3.T"), [1, 2])
        # Step 3
        self.assertIn("Both windows need a `BEGIN;`", self.text("3.T", 3, odd=False))
        for c in (a, b):
            self.do("BEGIN; SELECT balance FROM wallet.accounts WHERE account_id = 1;", conn=c)
        self.assertIn("Now both write", self.text("3.T", 3, odd=False))
        a.execute(the("UPDATE wallet.accounts SET balance = 120"))
        t, _ = self.later(b, the("UPDATE wallet.accounts SET balance = 50"))
        self.assertIn("Terminal B waits for Terminal A. Write `COMMIT;` in A", self.text("3.T", 3, odd=False))
        a.execute("COMMIT")
        t.join(5)
        self.assertIn("120.00, but only for a moment", self.text("3.T", 3, odd=False))
        b.execute("COMMIT")
        self.assertIn("50 euros that she won are lost", self.text("3.T", 3, odd=False))
        self.do(better, conn=a)
        t, _ = self.later(b, the("UPDATE wallet.accounts SET balance = balance - 20"))
        a.execute("COMMIT")
        t.join(5)
        self.assertEqual(self.done("3.T"), [1, 2, 3])
        # Step 4
        self.assertIn("doesn't see a deadlock yet", self.text("3.T", 4, odd=False))
        add = "UPDATE wallet.accounts SET balance = balance + 1 WHERE account_id = "
        self.do(f"BEGIN; {add}1;", conn=a)
        self.do(f"BEGIN; {add}2;", conn=b)
        t, out = self.later(a, add + "2")
        self.assertIn("Terminal A waits. Now the last line", self.text("3.T", 4, odd=False))
        with contextlib.suppress(psycopg.errors.DeadlockDetected):
            b.execute(add + "1")
        t.join(5)
        self.assertIn("Write `ROLLBACK;` in both windows", self.text("3.T", 4, odd=False))
        a.execute("ROLLBACK")
        b.execute("ROLLBACK")
        for _ in range(30):
            if 4 in self.done("3.T"):
                break
            time.sleep(0.5)
        self.assertEqual(self.done("3.T"), [1, 2, 3, 4])
        # Step 5
        self.assertIn("no column `note` yet", self.text("3.T", 5, odd=False))
        self.do(dinner, conn=a)
        self.assertIn("Terminal A has an open transaction", self.text("3.T", 5, odd=False))
        t, _ = self.later(b, the("ALTER TABLE"))
        self.assertIn("Now be the player", self.text("3.T", 5, odd=False))
        t2, _ = self.later(self.open("DBeaver 26.1.0 - SQLEditor"), the("SELECT * FROM wallet.payouts LIMIT 5"))
        self.assertIn("DBeaver hangs, too. Press **Ctrl+C** in B", self.text("3.T", 5, odd=False))
        self.quick("3.T")                   # it doesn't stand in the line itself
        b.cancel()
        t.join(5)
        t2.join(5)
        a.execute("ROLLBACK")
        self.do(the("SET lock_timeout"), conn=b)
        self.assertEqual(self.done("3.T"), [1, 2, 3, 4, 5])
        # Step 6
        self.assertIn("no file `3.T_pay_bonuses.sql`", self.text("3.T", 6, odd=False).replace("no folder `sql`", "no file `3.T_pay_bonuses.sql`"))
        put(level3_locks.FILE, the("WITH taken"))
        self.assertIn("still has 3 gaps", self.text("3.T", 6, odd=False))
        put(level3_locks.FILE, locks_guide.job())
        self.assertIn("Test it in A", self.text("3.T", 6, odd=False))
        self.do("BEGIN;", locks_guide.job(), conn=a)
        self.assertIn("Did you get 44045.50?", self.text("3.T", 6, odd=False))
        a.execute("ROLLBACK")
        self.do(locks_guide.job(), conn=b)
        self.assertEqual(self.done("3.T"), [1, 2, 3, 4, 5, 6])
        # Everything back to the beginning: what happened in the first round doesn't count any more
        self.tool(wallets)
        self.assertEqual(self.done("3.T"), [1])
        self.do(first, sql[sql.index(first) + 2], conn=a)
        self.assertEqual(self.done("3.T"), [1])

    def test_mistakes(self):
        self.tool(wallets)
        self.do("UPDATE wallet.accounts SET balance = 70 WHERE account_id = 1")
        self.assertIn("was there a `BEGIN;`?", self.text("3.T", 2, odd=True))
        self.do("UPDATE wallet.accounts SET balance = 570 WHERE account_id = 1", "UPDATE wallet.accounts SET balance = 80 WHERE account_id = 2")
        self.assertIn("nobody paid these 500 euros", self.text("3.T", 2, odd=True))
        put(level3_locks.FILE, locks_guide.SAM)
        self.do(locks_guide.SAM)
        self.assertIn("Every bonus has a date now, but the wallets have", self.text("3.T", 6, odd=True))
        twice = [self.open("A"), self.open("A")]
        self.assertIn("Two windows have the name A", self.text("3.T", 1, odd=True))
        del twice


class MonthsTest(Real):
    def setUp(self):
        super().setUp()
        self.do("DROP SCHEMA IF EXISTS log CASCADE")

    def test_the_way(self):
        the = parts_guide.the
        self.assertIn("no table `log.page_views`", self.text("3.P", 1, odd=False))
        self.tool(page_views)
        self.assertEqual(self.done("3.P"), [1])
        self.assertIn("61,000 views of January are still there", self.text("3.P", 2, odd=False))
        self.do(the("DELETE FROM").replace("+00'", "'"))            # the time zone of the computer
        self.assertIn("Is the `+00` missing", self.text("3.P", 2, odd=True))
        self.do(the("DELETE FROM"))
        self.assertEqual(self.done("3.P"), [1, 2])
        table, february = the("CREATE TABLE log.views ("), the("CREATE TABLE log.views_2026_02")
        put("sql/3.P_views.sql", table + "\n" + february)
        self.assertIn("run both pieces in DBeaver", self.text("3.P", 3, odd=False))
        self.do(table)
        self.assertIn("it has no part yet", self.text("3.P", 3, odd=False))
        self.do(february)
        self.assertEqual(self.done("3.P"), [1, 2, 3])
        self.assertIn("Your file has 1 part, and it needs ten", self.text("3.P", 4, odd=False))
        lines = "\n".join(line for line, in self.conn.execute(the("SELECT format(")).fetchall())
        put("sql/3.P_views.sql", "\n".join((table, february, lines)))
        self.assertIn("9 months are still missing", self.text("3.P", 4, odd=False))
        self.do(lines)
        self.assertIn("they're empty", self.text("3.P", 4, odd=False))
        self.assertIn("First, the views must be in their parts", self.text("3.P", 6, odd=False))
        self.do(the("INSERT INTO log.views\n"))
        self.assertEqual(self.done("3.P"), [1, 2, 3, 4])
        self.assertIn("February is still there", self.text("3.P", 6, odd=False))
        self.quick("3.P")
        self.do("DROP TABLE log.views_2026_02")
        self.assertIn("There are still 9 months, and the rule allows six", self.text("3.P", 6, odd=False))
        for m in ("03", "04", "05"):
            self.do(f"DROP TABLE log.views_2026_{m}")
        self.assertEqual(self.done("3.P"), [1, 2, 3, 4, 6])
        put("sql/3.P_new_month.sql", parts_guide.NIGHT)
        self.assertIn("Now run both lines in DBeaver", self.text("3.P", 7, odd=False))
        self.do(parts_guide.DECEMBER)
        self.assertIn("One month is too old now", self.text("3.P", 7, odd=False))
        self.do(parts_guide.NIGHT)
        self.assertIn("Let player 42 try again", self.text("3.P", 7, odd=False))
        self.do(the("INSERT INTO log.views ("), the("DROP TABLE log.page_views"))
        self.assertEqual(self.done("3.P"), [3, 4, 6, 7])
        self.assertTrue(self.look("3.P")[1]["gone"])

    def test_mistakes(self):
        the = parts_guide.the
        self.tool(page_views)
        put("sql/3.P_views.sql", the("CREATE TABLE log.views (") + the("CREATE TABLE log.views_2026_02"))
        self.do(the("CREATE TABLE log.views (").replace(" PARTITION BY RANGE (viewed_at)", ""))
        self.assertIn("an ordinary table, in one piece", self.text("3.P", 3, odd=True))
        self.do("DROP TABLE log.views", the("CREATE TABLE log.views ("), the("CREATE TABLE log.views_2026_02").replace("+00'", "'"))
        self.assertIn("Is the `+00` missing at the end of a time?", self.text("3.P", 3, odd=True))
        self.do("DROP TABLE log.views", "DELETE FROM log.page_views WHERE viewed_at < '2026-03-01'")
        self.assertIn("some of February is gone, too", self.text("3.P", 2, odd=True))


class LimitsTest(Real):
    def setUp(self):
        super().setUp()
        self.do("DROP SCHEMA IF EXISTS care CASCADE")

    def test_the_way(self):
        g, the = rules_guide, rules_guide.the
        self.assertIn("aren't in your database yet", self.text("3.F", 1, odd=False))
        self.tool(limits)
        self.assertIn("player 42 has 50. Now change it to 5,000", self.text("3.F", 1, odd=False))
        self.do(the("UPDATE care.limits SET daily_limit = 5000"))
        self.assertEqual(self.done("3.F"), [1])
        # Step 2
        put("sql/3.F_rules.sql", g.LOG_PART)
        self.assertIn("The table comes first", self.text("3.F", 2, odd=False))
        for piece, said in ((the("CREATE TABLE IF"), "Now run the function"), (the("CREATE OR REPLACE FUNCTION care.log"), "nobody calls it yet"), (the("CREATE OR REPLACE TRIGGER"), "Give player 42 the right limit back")):
            self.do(piece)
            self.assertIn(said, self.text("3.F", 2, odd=False))
        self.do(the("UPDATE care.limits SET daily_limit = 50 "))
        self.assertIn("The log has 1 line. Now try the four lines", self.text("3.F", 2, odd=False))
        self.assertIn("Your own log says so", self.look("3.F")[1]["text"])          # also when the page was closed in the meantime
        self.do(the("BEGIN;"))
        self.assertEqual(self.done("3.F"), [1, 2])
        # Step 3
        put("sql/3.F_rules.sql", g.RULES)
        self.assertIn("run the function and the trigger", self.text("3.F", 3, odd=False))
        self.do(the("CREATE OR REPLACE FUNCTION care.guard"))
        self.assertIn("run the trigger in DBeaver, too", self.text("3.F", 3, odd=False))
        self.do(g.GUARD)
        self.assertIn("Player 77 has a limit of 100. Now lower it to 20", self.text("3.F", 3, odd=False))
        self.do(the("UPDATE care.limits SET daily_limit = 20"))
        self.assertIn("Try to raise it to 500", self.text("3.F", 3, odd=False))
        self.do(the("UPDATE care.limits SET daily_limit = 80"))
        self.assertEqual(self.done("3.F"), [1, 2, 3])
        # Step 4
        self.assertIn("Call Viktor's procedure", self.text("3.F", 4, odd=False))
        self.do(the("CALL"))
        self.assertIn("has run once: 2,248 rows", self.text("3.F", 4, odd=False))
        self.do(the("CALL"))
        self.assertIn("4,496 rows: everything is there twice", self.text("3.F", 4, odd=False))
        put("sql/3.F_close_day.sql", g.CLOSE.replace(" AND status = 'paid'", ""))
        self.assertIn("your database still has Viktor's version", self.text("3.F", 4, odd=False))
        self.do((ROOT / "sql/3.F_close_day.sql").read_text(encoding="utf-8"), the("CALL"))
        said = self.text("3.F", 4, odd=True)
        self.assertIn("2,248 rows are too many", said)
        self.assertNotIn("status", said)                    # the player finds it
        put("sql/3.F_close_day.sql", g.CLOSE)
        self.do(g.CLOSE)
        self.assertIn("Now call it: there are still 2,248 rows", self.text("3.F", 4, odd=False))
        self.do(the("CALL"))
        self.assertEqual(self.done("3.F"), [1, 2, 3, 4])
        self.assertIn("2,178 rows and €162,666", self.look("3.F")[4]["text"])
        # Step 5
        view, index = level3_locks.statements(g.REPORT)
        put("sql/3.F_report.sql", view + ";")
        self.assertIn("Now run it in DBeaver", self.text("3.F", 5, odd=False))
        self.do(view)
        self.assertIn("let player 7 pay something in", self.text("3.F", 5, odd=False))
        self.do(the("INSERT INTO care.deposits"))
        self.assertIn("the report doesn't know it yet", self.text("3.F", 5, odd=False))
        self.do(the("REFRESH MATERIALIZED VIEW care"))
        self.assertIn("it needs a unique index", self.text("3.F", 5, odd=False))
        self.do(index)
        self.assertIn("its line isn't in your file yet", self.text("3.F", 5, odd=False))
        put("sql/3.F_report.sql", g.REPORT)
        self.assertEqual(self.done("3.F"), [1, 2, 3, 4, 5])
        self.quick("3.F")

    def test_mistakes(self):
        g, the = rules_guide, rules_guide.the
        self.tool(limits)
        put("sql/3.F_rules.sql", g.RULES)
        self.do(g.RULES.replace("BEFORE UPDATE", "AFTER UPDATE"))
        self.assertIn("Write `BEFORE UPDATE`", self.text("3.F", 3, odd=True))
        self.do("UPDATE care.limits SET daily_limit = daily_limit / 2")
        self.assertIn("the change of all limits was saved", self.text("3.F", 2, odd=True))
        put("sql/3.F_close_day.sql", g.CLOSE)
        self.do(g.CLOSE.replace("the_day AND", "the_day\n  AND").replace("DELETE", "delete"), the("CALL"))
        self.assertIn("isn't the one in your file", self.text("3.F", 4, odd=True))
        put("sql/3.F_report.sql", g.REPORT)
        self.do(g.REPORT.split(";")[0].replace("MATERIALIZED ", ""))
        self.assertIn("is a normal view", self.text("3.F", 5, odd=True))


if __name__ == "__main__":
    unittest.main()
