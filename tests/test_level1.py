"""Level 1: the SQL warm-up on the stand-in database, and the guides of 1.3 to 1.7 followed on a real Postgres.

The second part starts a throwaway Postgres container, so it only runs when you ask for it: set DATASHIFT_DOCKER=1.
Your own database is never touched: the container has its own name, a free port and no volume.
"""
import os
import re
import socket
import subprocess
import sys
import time
import unittest

from tests import helpers
from datashift.checks import base, level1, sqlgrade
from datashift.content import MISSIONS, level1 as content
from datashift.paths import ROOT

BY_STATUS = "SELECT status, count(*) AS bets, round(sum(stake), 2) AS total_stake FROM bets GROUP BY status ORDER BY bets DESC;"
DEPOSITS = """
WITH d AS (SELECT transaction_id, player_id, amount FROM transactions WHERE type = 'deposit')
SELECT p.player_id, p.username, count(d.transaction_id) AS deposits, round(coalesce(sum(d.amount), 0), 2) AS total_deposited
FROM players p LEFT JOIN d ON d.player_id = p.player_id
GROUP BY p.player_id, p.username;"""
WARMUP = ("1.S1", "1.S2", "1.S3")


def blocks(mid: str, lang: str) -> list[str]:
    return re.findall(rf"```{lang}\n(.*?)```", MISSIONS[mid]["body"], re.S)


def failed(rep) -> list[tuple]:
    return [(c["label"], c["detail"]) for c in rep.items if not c["ok"]]


def save_query(mid: str, sql: str) -> None:
    (ROOT / MISSIONS[mid]["sql"]["file"]).write_text(sql, encoding="utf-8")


class WarmupTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("sql")
        src = helpers.make_source()
        helpers.add_players(src, 900)
        # Every third player has no transactions at all, and some only have a bonus.
        src.execute("""CREATE TABLE transactions AS
                       SELECT i AS transaction_id, i % 900 + 1 AS player_id, CAST(5 + i % 40 AS DECIMAL(10,2)) AS amount,
                              CASE WHEN i % 4 = 0 THEN 'bonus' WHEN i % 5 = 0 THEN 'withdrawal' ELSE 'deposit' END AS type
                       FROM range(1, 1500) t(i) WHERE (i % 900) % 3 <> 0""")
        self.src = src
        self._saved = (level1.connect, level1.scalar, sqlgrade.connect, sqlgrade._run)
        level1.connect = sqlgrade.connect = helpers.FakeConn
        level1.scalar = lambda conn, sql, params=(): src.execute(sql).fetchall()[0][0]
        sqlgrade._run = lambda conn, sql: sqlgrade._run_duck(src, sql)

    def tearDown(self):
        level1.connect, level1.scalar, sqlgrade.connect, sqlgrade._run = self._saved

    def test_bets_by_status(self):
        check = MISSIONS["1.S2"]["check"]
        self.assertFalse(check({}).passed)  # no file yet
        save_query("1.S2", BY_STATUS)
        self.assertEqual(failed(check({})), [])
        save_query("1.S2", BY_STATUS.replace("DESC", "ASC"))
        self.assertEqual([label for label, _ in failed(check({}))], ["Rows are in the right order"])
        save_query("1.S2", BY_STATUS.replace("sum(stake)", "sum(payout)"))
        self.assertIn("total_stake", failed(check({}))[0][1])

    def test_deposits_per_player(self):
        check = MISSIONS["1.S3"]["check"]
        save_query("1.S3", DEPOSITS)
        self.assertEqual(failed(check({})), [])
        # The four mistakes the lesson warns about are all caught.
        for wrong, right in ((" LEFT JOIN d", " JOIN d"), ("count(d.transaction_id)", "count(*)"),
                             ("coalesce(sum(d.amount), 0)", "sum(d.amount)"), ("WHERE type = 'deposit'", "")):
            self.assertIn(wrong, DEPOSITS)
            save_query("1.S3", DEPOSITS.replace(wrong, right))
            self.assertFalse(check({}).passed, wrong)
        late_filter = """SELECT p.player_id, p.username, count(t.transaction_id) AS deposits, coalesce(sum(t.amount), 0) AS total_deposited
                         FROM players p LEFT JOIN transactions t ON t.player_id = p.player_id
                         WHERE t.type = 'deposit' GROUP BY p.player_id, p.username"""
        save_query("1.S3", late_filter)
        self.assertIn("Row count is right", [label for label, _ in failed(check({}))])

    def test_answers_come_from_the_players_data(self):
        self.assertTrue(level1.warmup_ready({}).passed)
        n = self.src.execute("SELECT count(*) FROM bets WHERE status = 'open'").fetchall()[0][0]
        self.assertEqual(level1.bets_not_settled(), n)
        self.assertGreater(level1.players_without_deposits(), 300)
        self.src.execute("DELETE FROM bets")
        self.assertFalse(level1.warmup_ready({}).passed)
        with self.assertRaises(base.NotReady):  # max() of an empty table: a clear message, not a wrong answer
            level1.biggest_stake()
        self.src.execute("DROP TABLE bets")
        with self.assertRaisesRegex(base.NotReady, "1.5"):
            level1.biggest_stake()


@unittest.skipUnless(os.environ.get("DATASHIFT_DOCKER"), "needs Docker: set DATASHIFT_DOCKER=1 to run it")
class RealPostgresTest(unittest.TestCase):
    """Do what the guides say, on a real Postgres."""

    @classmethod
    def setUpClass(cls):
        helpers.fresh_root("sql", "generator")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        (ROOT / ".env").write_text(f"POSTGRES_USER=test\nPOSTGRES_PASSWORD=test-only\nPOSTGRES_DB=test\nPOSTGRES_PORT={port}\n")
        cls.name = f"datashift-test-{os.getpid()}"
        subprocess.run(["docker", "run", "-d", "--rm", "--name", cls.name, "--env-file", str(ROOT / ".env"),
                        "-p", f"127.0.0.1:{port}:5432", "-p", f"[::1]:{port}:5432", "postgres:16"],
                       check=True, capture_output=True, timeout=300)
        cls.addClassCleanup(subprocess.run, ["docker", "stop", cls.name], capture_output=True, timeout=60)
        for _ in range(60):
            try:
                base.connect().close()
                return
            except base.DatabaseError:
                time.sleep(0.5)
        raise RuntimeError("The test database didn't start")

    def generate(self, code: str) -> None:
        (ROOT / "generator" / "generate.py").write_text(code, encoding="utf-8")
        for _ in range(2):  # the guide says: run it twice
            p = subprocess.run([sys.executable, "generator/generate.py"], cwd=ROOT, capture_output=True, text=True, timeout=120)
            self.assertEqual(p.returncode, 0, p.stderr[-1500:])

    def ask(self, sql: str) -> list[tuple]:
        with base.connect() as conn:
            return conn.execute(sql).fetchall()

    def test_follow_the_guides(self):
        # 1.3: the pasted code, exactly as it is.
        players = blocks("1.3", "python")
        self.generate("\n\n".join(players))
        self.assertEqual(failed(level1.first_players({})), [])

        # 1.5: the guide's code, plus the parts it leaves to the player.
        make_bet, copy = blocks("1.5", "python")
        self.generate("\n\n".join(players[:-1]) + f"\n\nTABLES = '''{blocks('1.5', 'sql')[0]}'''\n" + '''
GAMES = [(i, f"Game {i}", ["football", "tennis", "slots", "roulette"][i % 4], [1.0, 1.0, 0.1, 0.5][i % 4]) for i in range(1, 25)]
GAME_WEIGHTS = [30 // i + 1 for i in range(1, 25)]
''' + make_bet + '''
now = datetime.now(timezone.utc)
players = make_players(1000)
ids = [p[0] for p in players]
bets = [make_bet(i, ids, GAMES, now) for i in range(1, 100_001)]
kinds = random.choices(["deposit", "withdrawal", "bonus"], weights=[60, 30, 10], k=2000)
payments = [(i, random.choice(ids), round(random.uniform(5, 500), 2), kind, now - timedelta(days=random.uniform(0, 365)))
            for i, kind in enumerate(kinds, 1)]
with connect() as conn, conn.cursor() as cur:
    cur.execute(CREATE_PLAYERS)
    cur.execute(TABLES)
    cur.executemany("INSERT INTO players VALUES (%s, %s, %s, %s, %s, %s, %s)", players)
    cur.executemany("INSERT INTO games VALUES (%s, %s, %s, %s)", GAMES)
''' + "".join(f"    {line}\n" for line in copy.strip().splitlines()) + '''
    cur.executemany("INSERT INTO transactions VALUES (%s, %s, %s, %s, %s)", payments)
''')
        self.assertEqual(failed(level1.bets_and_payments({})), [])

        # 1.S1 to 1.S3: every example runs and shows something, except the one that must fail.
        ran = 0
        for mid in WARMUP:
            for sql in blocks(mid, "sql"):
                with self.subTest(task=mid, sql=sql):
                    if sql.startswith("SELECT category, name, count(*)"):
                        with self.assertRaisesRegex(Exception, 'column "games.name" must appear in the GROUP BY clause'):
                            self.ask(sql)
                    else:
                        self.assertTrue(self.ask(sql))
                    self.assertNotIn("\n\n", sql.strip())  # DBeaver reads an empty line as the end of a query
                    ran += 1
        self.assertGreaterEqual(ran, 13)

        # Every answer the game expects is the one its own explanation gives, and none is trivial.
        for mid in WARMUP:
            for q in MISSIONS[mid]["questions"]:
                if "answer_fn" not in q:
                    continue
                want = q["answer_fn"]()
                self.assertGreater(want, 0, q["id"])
                shown = re.match(r"`(SELECT .*?;)`", q["explain"])
                if shown:
                    got = self.ask(shown.group(1))
                    self.assertAlmostEqual(float(got[0][0]) if len(got[0]) == 1 else len(got), want, places=6, msg=q["id"])
        self.assertEqual(self.ask("SELECT * FROM bets WHERE settled_at = NULL"), [])

        for mid, sql in (("1.S2", BY_STATUS), ("1.S3", DEPOSITS)):
            save_query(mid, sql)
            self.assertEqual(failed(MISSIONS[mid]["check"]({})), [], mid)

        # 1.7: the old report runs, and the game doesn't accept it.
        save_query("1.7", content.OLD_QUERY.replace("```sql", "").replace("```", ""))
        self.assertEqual(self.ask((ROOT / "sql/1.7_ggr.sql").read_text())[0][0], "Malta")
        self.assertFalse(level1.revenue_report({}).passed)


if __name__ == "__main__":
    unittest.main()
