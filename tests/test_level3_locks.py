"""Task 3.T: transactions and locks. The SQL is taken from the guide, so a guide that doesn't work fails here.

Without Docker: the data, the sentences of the live picture, and the errors in plain words. With DATASHIFT_DOCKER=1: the whole guide on a real
Postgres with two windows, and the check with the jobs that people really write.
"""
import contextlib
import io
import os
import re
import threading
import time
import unittest
from unittest import mock

import psycopg

from tests import helpers
from datashift import locks, pasted
from datashift.checks import base, level3_locks as check
from datashift.content import MISSIONS
from datashift.paths import ROOT
from datashift.tools import wallets

TASK = MISSIONS["3.T"]
GUIDE = TASK["body"]
SQL = [code.strip() for code in re.findall(r"^```sql\n(.*?)^```", GUIDE, re.S | re.M)]
HINT = re.findall(r"`([^`]+)`", TASK["hints"][0]["text"])


def the(start: str) -> str:
    found = [s for s in SQL if s.startswith(start)]
    if len(found) != 1:
        raise AssertionError(f"{len(found)} queries of the guide start with: {start}")
    return found[0]


def job() -> str:
    """The file, with the three places of the hint filled in."""
    text = the("WITH taken")
    for part in HINT:
        text = text.replace("…", part, 1)
    if "…" in text:
        raise AssertionError("The hint doesn't fill every place")
    return text


SAM = the("UPDATE wallet.accounts AS a")
PAY, MARK = [s.strip() + ";" for s in SAM.split(";") if s.strip()]
PAY_ALL = """UPDATE wallet.accounts AS a SET balance = a.balance + p.amount
FROM (SELECT account_id, sum(amount) AS amount FROM wallet.payouts WHERE paid_at IS NULL GROUP BY account_id) AS p WHERE p.account_id = a.account_id;"""


class DataTest(unittest.TestCase):
    def test_the_numbers_of_the_guide(self):
        waiting = [p for p in wallets.payouts() if p[4] is None]
        self.assertIn(f"402 wallets\n  wallet.payouts     160 old bonuses, and {len(waiting)} that are waiting (€{sum(p[2] for p in waiting):,})", GUIDE)
        self.assertEqual(len(wallets.accounts()), 402)
        self.assertEqual(len({p[1] for p in waiting}), wallets.WITH_BONUS)
        self.assertIn(f"`UPDATE {wallets.WITH_BONUS}`", GUIDE)
        before = sum(b for i, _, b in wallets.accounts() if i > 100)
        self.assertIn(f"*You should see* {before:.2f} before", GUIDE)
        self.assertEqual(GUIDE.count(f"{sum(wallets.right().values()):.2f}"), 2)
        self.assertEqual(sum(wallets.right().values()), before + 4680)

    def test_the_same_every_time(self):
        self.assertEqual(wallets.payouts(), wallets.payouts())
        self.assertEqual([p[0] for p in wallets.payouts()], list(range(1, wallets.OLD + 374)))

    def test_the_tool_has_no_traceback(self):
        with mock.patch("datashift.tools.app_activity._connect", side_effect=psycopg.OperationalError("connection refused\nmore")), self.assertRaises(SystemExit) as said:
            wallets.main()
        self.assertEqual(str(said.exception), "Could not connect to your database: connection refused")

    def test_both_terminals_start_the_same_way(self):
        a, b = [c.strip() for c in helpers.blocks("3.T") if "PGAPPNAME" in c]
        self.assertEqual(a.replace("PGAPPNAME=A", "PGAPPNAME=B").replace("'A%x> '", "'B%x> '"), b)
        self.assertEqual(GUIDE.count("```locks"), 3)

    def test_no_command_stands_in_a_box_with_results(self):
        """The page puts a paragraph with "You should see" into a green box, together with the block below it. So this block has to be a result."""
        for text in GUIDE.split("\n\n"):
            if "*You should see*" in text[:25]:
                self.assertNotRegex(text, r"\*\*[Ii]n (?:A|B|DBeaver)\W[^*]*(?:\*\*)?[^.]*:(?:\*\*)?$")

    def test_the_file_is_cut_like_in_psql(self):
        text = "-- one; two\nBEGIN; UPDATE t SET a = 'x;y'; /* ; */ DO $$ BEGIN a; END $$;\nCOMMIT\n"
        self.assertEqual([check._word(s) for s in check.statements(text)], ["BEGIN", "UPDATE", "DO", "COMMIT"])
        self.assertEqual(check.statements(" -- nothing\n;;"), [])
        self.assertEqual(len(check.statements(job())), 1)


def window(pid, name, state="idle", waits=(), holds=(), query="", age=5):
    """A row of pg_stat_activity, and the locks of this window."""
    return (pid, name, state, age, query, list(waits)), [(pid, table, mode, given) for table, mode, given in holds]


class PictureTest(unittest.TestCase):
    """What the picture makes of the answers of Postgres."""

    def look(self, *windows):
        with mock.patch.object(locks, "rows", side_effect=[[w[0] for w in windows], [r for w in windows for r in w[1]]]):
            found = locks.sessions(None)
        return found, locks.says(found)

    def test_the_forgotten_window(self):
        found, says = self.look(
            window(3, "DBeaver 26.1 - SQLEditor <Script-1.sql>", "active", [2]), window(4, "DBeaver 26.1 - Main"),
            window(2, "B", "active", [1], [("payouts", "AccessExclusiveLock", False)]), window(1, "A", "idle in transaction", (), [("payouts", "AccessShareLock", True)]))
        self.assertEqual([(s["name"], s["depth"]) for s in found], [("Terminal A", 0), ("Terminal B", 1), ("DBeaver", 2)])
        self.assertEqual((found[0]["holds"], found[1]["wants"]), (["has read `payouts`"], "wants `payouts` for itself"))
        self.assertEqual((says["title"], says["bad"]), ("2 windows wait for Terminal A", True))
        self.assertIn("doesn't do anything", says["text"])

    def test_one_waits(self):
        write = ("accounts", "RowExclusiveLock", True)
        found, says = self.look(window(1, "A", "idle in transaction", (), [write, ("accounts", "AccessShareLock", True)]), window(2, "B", "active", [1], [write]))
        self.assertEqual([s["holds"] for s in found], [["has changed `accounts`"], ["wants a row in `accounts`"]])
        self.assertEqual(says["title"], "Terminal B waits for Terminal A")

    def test_a_circle_ends(self):
        found, says = self.look(window(1, "A", "active", [2]), window(2, "B", "active", [1]))
        self.assertEqual(sorted(s["pid"] for s in found), [1, 2])
        self.assertEqual(says["title"], "A deadlock")

    def test_the_quiet_moments(self):
        self.assertEqual(self.look()[1]["title"], "The two terminals come here")
        self.assertEqual(self.look(window(4, "DBeaver 26.1 - Main"))[0], [])
        self.assertEqual(self.look(window(1, "A"), window(2, "B"))[1]["title"], "Nothing is open")
        self.assertIn("nobody else can see them", self.look(window(1, "A", "idle in transaction", (), [("accounts", "RowExclusiveLock", True)]))[1]["text"])
        self.assertIn("Nothing has changed yet", self.look(window(1, "A", "idle in transaction", (), [("accounts", "AccessShareLock", True)]))[1]["text"])
        self.assertIn("ROLLBACK", self.look(window(1, "A", "idle in transaction (aborted)"))[1]["text"])
        self.assertEqual(self.look(window(1, "", "active", [77]))[0], [])            # it waits for a program that nobody can see here


class ErrorsTest(unittest.TestCase):
    def test_the_messages_of_this_task(self):
        for text, part in (("ERROR:  deadlock detected\nDETAIL:  Process 97 waits for ShareLock on transaction 752; blocked by process 96.", "same order"),
                           ("ERROR:  current transaction is aborted, commands ignored until end of transaction block", "`ROLLBACK;`"),
                           ("ERROR:  canceling statement due to lock timeout", "pg_stat_activity"),
                           ("^C\nCancel request sent\nERROR:  canceling statement due to user request", "waited for another window"),
                           ("ERROR:  canceling statement due to statement timeout", "`EXPLAIN`"),
                           ("ERROR:  could not serialize access due to concurrent update", "again"),
                           ("FATAL:  terminating connection due to administrator command\nserver closed the connection unexpectedly\n\tThis probably means the server terminated abnormally\n"
                            "\tbefore or while processing the request.\nThe connection to the server was lost. Attempting reset: Succeeded.", "already connected again")):
            with self.subTest(text[:50]):
                got = pasted.read(text)
                self.assertIn(part, got["why"]["fix"])
                self.assertFalse(got["needs"])

    def test_a_stopped_database_is_something_else(self):
        got = pasted.read("psycopg.errors.AdminShutdown: terminating connection due to administrator command\nserver closed the connection unexpectedly")
        self.assertIn("docker compose up -d", str(got))


@unittest.skipUnless(os.environ.get("DATASHIFT_DOCKER"), "needs Docker: set DATASHIFT_DOCKER=1 to run it")
class RealPostgresTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        helpers.fresh_root("sql")
        helpers.start_postgres(cls)
        cls.conn = psycopg.connect(**base.conn_params(), autocommit=True)
        cls.addClassCleanup(cls.conn.close)

    def setUp(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            wallets.main()
        self.assertIn(out.getvalue().strip(), GUIDE)
        self.a, self.b = self.open("A"), self.open("B")

    def open(self, name: str):
        c = psycopg.connect(**base.conn_params(), autocommit=True, application_name=name)
        self.addCleanup(c.close)
        return c

    def do(self, conn, text: str):
        """Every line of a block. Returns the last answer."""
        got = None
        for s in check.statements(text):
            got = conn.execute(s)
        return got

    def later(self, conn, text: str) -> tuple[threading.Thread, list]:
        """A statement that has to wait. It comes back when it does."""
        out = []

        def work():
            try:
                out.append(conn.execute(text).statusmessage)
            except psycopg.Error as exc:
                out.append(exc)
        t = threading.Thread(target=work, daemon=True)
        t.start()
        for _ in range(100):
            if self.conn.execute("SELECT cardinality(pg_blocking_pids(%s))", (conn.info.backend_pid,)).fetchone()[0]:
                return t, out
            time.sleep(0.02)
        self.fail(f"This didn't wait: {text}")

    def purses(self, conn=None) -> list[float]:
        return [float(b) for _, _, b in (conn or self.b).execute(the("SELECT * FROM wallet.accounts")).fetchall()]

    def title(self) -> str:
        return locks.picture()["says"]["title"]

    def test_the_guide(self):
        a, b = self.a, self.b
        self.assertEqual(self.title(), "Nothing is open")
        # Step 2
        begins = [s for s in SQL if s.startswith("BEGIN;")]
        first, broken, better, dinner, dry = begins
        self.do(a, first)
        self.assertEqual(self.purses(), [100, 50])
        self.assertEqual((self.title(), locks.picture()["wallets"][0]), ("Terminal A has an open transaction", {"owner": "mia", "balance": 100.0}))
        self.do(a, SQL[SQL.index(first) + 2])
        self.assertEqual(self.purses(), [70, 80])
        with self.assertRaises(psycopg.errors.CheckViolation):
            self.do(a, broken)
        self.assertEqual(self.title(), "The transaction of Terminal A is broken")
        self.assertEqual(a.execute("COMMIT").statusmessage, "ROLLBACK")
        self.assertEqual(self.purses(a), [70, 80])
        # Step 3
        for c in (a, b):
            c.execute("BEGIN")
            self.assertEqual(c.execute("SELECT balance FROM wallet.accounts WHERE account_id = 1").fetchone()[0], 70)
        a.execute(the("UPDATE wallet.accounts SET balance = 120"))
        t, _ = self.later(b, the("UPDATE wallet.accounts SET balance = 50"))
        self.assertEqual(self.title(), "Terminal B waits for Terminal A")
        a.execute("COMMIT")
        t.join(5)
        b.execute("COMMIT")
        self.assertEqual(self.purses()[0], 50)
        self.do(a, better)
        t, _ = self.later(b, the("UPDATE wallet.accounts SET balance = balance - 20"))
        a.execute("COMMIT")
        t.join(5)
        self.assertEqual(self.purses()[0], 80)
        # Step 4: the lines of the table, in their order
        table = [(who, sql) for who, sql in re.findall(r"^\| \d \| ([AB]) \| `(.+?)` \|$", GUIDE, re.M)]
        self.assertEqual(len(table), 6)
        conns, answers, threads = {"A": a, "B": b}, [], []
        for n, (who, sql) in enumerate(table):
            if n < 4:
                conns[who].execute(sql)
            elif n == 4:
                t, out = self.later(a, sql)
                threads.append(t)
                answers.append(out)
            else:
                try:
                    answers.append([b.execute(sql).statusmessage])
                except psycopg.Error as exc:
                    answers.append([exc])
        threads[0].join(5)
        self.assertEqual(sorted(type(x[0]).__name__ for x in answers), ["DeadlockDetected", "str"])
        for c in (a, b):
            c.execute("ROLLBACK")
        self.assertEqual(self.purses()[0], 80)
        # Step 5
        self.do(a, dinner)
        t, out = self.later(b, the("ALTER TABLE"))
        player = self.open("DBeaver 26.1.0 - SQLEditor <Script-1.sql>")
        t2, rows = self.later(player, the("SELECT * FROM wallet.payouts LIMIT 5"))
        self.assertEqual(self.title(), "2 windows wait for Terminal A")
        self.assertEqual([s["name"] for s in locks.picture()["sessions"]], ["Terminal A", "Terminal B", "DBeaver"])
        b.cancel()
        t.join(5)
        t2.join(5)
        self.assertIsInstance(out[0], psycopg.errors.QueryCanceled)
        self.assertEqual(rows, ["SELECT 5"])
        guilty = b.execute(the("SELECT pid, application_name")).fetchall()
        self.assertEqual([(g[0], g[1], g[4]) for g in guilty], [(a.info.backend_pid, "A", dinner.split("\n")[1].rstrip(";"))])
        b.execute("SET lock_timeout = '200ms'")
        with self.assertRaises(psycopg.errors.LockNotAvailable):
            b.execute(the("ALTER TABLE"))
        self.assertEqual(b.execute(the("SELECT pg_terminate_backend").replace("…", str(guilty[0][0]))).fetchone(), (True,))
        with self.assertRaises(psycopg.OperationalError):
            a.execute("SELECT 1")
        self.do(b, the("SET lock_timeout"))
        # Step 6
        a = self.open("A")
        parts = check.statements(dry)
        self.assertEqual([check._word(p) for p in parts], ["BEGIN", "SELECT", "UPDATE", "SELECT", "ROLLBACK"])
        a.execute(parts[0])
        self.assertEqual(float(a.execute(parts[1]).fetchone()[0]), 39365.5)
        self.assertEqual(a.execute(parts[2]).statusmessage, "UPDATE 287")
        some = float(a.execute(parts[3]).fetchone()[0])
        a.execute(parts[4])
        self.assertTrue(42500 < some < 43500, some)                    # "about 43,000": which of the bonuses it takes isn't sure
        a.execute("BEGIN")
        a.execute(job())
        self.assertEqual(float(a.execute(parts[1]).fetchone()[0]), 44045.5)
        a.execute("ROLLBACK")
        self.assertEqual([b.execute(job()).statusmessage for _ in range(2)], ["UPDATE 287", "UPDATE 0"])
        (ROOT / check.FILE).write_text(job(), encoding="utf-8")
        self.assertEqual(self.wrong(), {})

    def wrong(self) -> dict:
        items = check.wallets_check(None).items
        self.labels = [i["label"] for i in items]
        self.assertEqual(self.conn.execute("SELECT count(*) FROM pg_database WHERE datname LIKE 'datashift_check%'").fetchone()[0], 0)
        return {i["label"]: i["detail"] for i in items if not i["ok"]}

    def says(self, text: str) -> str:
        """What the rehearsal says to this job, and nothing about the player's own wallets."""
        (ROOT / check.FILE).write_text(text, encoding="utf-8")
        got = self.wrong()
        self.assertIn("373 bonuses are still waiting. Run your file", got.pop("In your database, all bonuses are paid, and every wallet is right"))
        return " | ".join(got.values())

    def test_other_ways_that_are_right(self):
        reserve = """BEGIN;
            CREATE TEMP TABLE mine ON COMMIT DROP AS SELECT payout_id, account_id, amount FROM wallet.payouts WHERE paid_at IS NULL FOR UPDATE;
            UPDATE wallet.accounts a SET balance = balance + (SELECT sum(amount) FROM mine WHERE mine.account_id = a.account_id) WHERE account_id IN (SELECT account_id FROM mine);
            UPDATE wallet.payouts SET paid_at = now() WHERE payout_id IN (SELECT payout_id FROM mine);
            COMMIT;"""
        for name, text in (("BEGIN around it", f"BEGIN;\n{job()}\nCOMMIT;"), ("reserve the rows", reserve), ("lock the table", f"BEGIN; LOCK TABLE wallet.payouts IN EXCLUSIVE MODE; {PAY_ALL} {MARK} COMMIT;"),
                           ("serializable", f"BEGIN ISOLATION LEVEL SERIALIZABLE; {PAY_ALL} {MARK} COMMIT;")):
            with self.subTest(name):
                self.assertEqual(self.says(text), "")
                self.assertEqual("A bonus that arrives in the middle doesn't get lost" in self.labels, True)

    def test_jobs_that_go_wrong(self):
        for name, text, part in (
                ("Sam's job", SAM, "uses only one row for each wallet"),
                ("no BEGIN", f"{PAY_ALL} {MARK}", "The bonuses had a date in `paid_at`, but the money never arrived"),
                ("marked first, no BEGIN", f"{MARK} {PAY_ALL}", "after it has already marked them"),
                ("BEGIN isn't enough", f"BEGIN; {PAY_ALL} {MARK} COMMIT;", "The second job paid the same bonuses again"),
                ("no COMMIT", f"BEGIN; {job()}", "no `COMMIT;`"),
                ("old ones, too", job().replace("WHERE paid_at IS NULL", ""), "paid in August was paid again"),
                ("no plus", job().replace("a.balance + p.amount", "p.amount"), "less money than before"),
                ("nothing marked", PAY_ALL, "still have no date"),
                ("for psql only", "\\timing\n" + job(), "Commands with a `\\`"),
                ("a typing mistake", job().replace("FROM taken", "FROM takn"), 'relation "takn" does not exist')):
            with self.subTest(name):
                self.assertIn(part, self.says(text))

    def test_the_players_own_wallets(self):
        label = "In your database, all bonuses are paid, and every wallet is right"
        self.assertIn("isn't there yet", self.wrong()[f"`{check.FILE}` has your job"]) if not (ROOT / check.FILE).exists() else None
        (ROOT / check.FILE).write_text(job(), encoding="utf-8")
        self.do(self.a, SAM)
        self.assertRegex(self.wrong()[label], r"\d\d wallets have too little money, for example `player_\d+`: €[\d.]+, and right is €[\d.]+\. Run `python")
        self.a.execute("UPDATE wallet.payouts SET paid_at = NULL WHERE payout_id > 160")
        self.assertIn("some wallets have already changed", self.wrong()[label])
        with contextlib.redirect_stdout(io.StringIO()):
            wallets.main()
        self.a.execute("BEGIN")
        self.a.execute(job())
        self.assertEqual(self.wrong().keys(), {label, "No window has left a transaction open"})
        self.a.execute("COMMIT")
        self.assertEqual(self.wrong(), {})

    def test_somebody_holds_the_tables(self):
        self.a.execute("BEGIN")
        self.a.execute("LOCK TABLE wallet.payouts")
        (ROOT / check.FILE).write_text(job(), encoding="utf-8")
        got = self.wrong()
        self.assertIn("for itself", got["In your database, all bonuses are paid, and every wallet is right"])
        self.assertIn("Terminal A still has an open transaction", got["No window has left a transaction open"])
        with self.assertRaises(SystemExit) as said, contextlib.redirect_stdout(io.StringIO()):
            wallets.main()
        self.assertIn("Write ROLLBACK;", str(said.exception))
        self.a.execute("ROLLBACK")

    def test_without_wallets(self):
        self.conn.execute("DROP SCHEMA wallet CASCADE")
        self.assertIn("aren't in your database yet", locks.picture()["error"])
        self.assertEqual(list(self.wrong()), ["The wallets are in your database"])


if __name__ == "__main__":
    unittest.main()
