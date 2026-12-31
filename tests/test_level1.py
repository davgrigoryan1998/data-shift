"""Level 1: the SQL warm-up on the stand-in database, and the guides of 1.3 to 1.B followed on a real Postgres.

The second part starts a throwaway Postgres container, so it only runs when you ask for it: set DATASHIFT_DOCKER=1.
Your own database is never touched: the container has its own name, a free port and no volume.
"""
import datetime as dt
import os
import re
import subprocess
import sys
import unittest

from tests import helpers
from tests.helpers import blocks, failed
from datashift import game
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
        helpers.start_postgres(cls)

    def generate(self, code: str, *options: str, times: int = 2) -> str:
        (ROOT / "generator" / "generate.py").write_text(code, encoding="utf-8")
        for _ in range(times):  # the guides say: run it twice
            p = subprocess.run([sys.executable, "generator/generate.py", *options], cwd=ROOT, capture_output=True, text=True, timeout=120)
            self.assertEqual(p.returncode, 0, p.stderr[-1500:])
        return p.stdout

    def ask(self, sql: str) -> list[tuple]:
        with base.connect() as conn:
            return conn.execute(sql).fetchall()

    def test_follow_the_guides(self):
        # 1.3: the pasted code, exactly as it is.
        self.generate(helpers.generator("1.3"))
        self.assertEqual(failed(level1.first_players({})), [])

        # 1.5: a bet can't be older than the player's account. The guide got this wrong once: the checks must notice.
        code = helpers.generator("1.5")
        start = "placed = registered + (now - registered) * random.random() ** 2"
        self.assertIn(start, code)
        self.generate(code.replace(start, "placed = now - timedelta(days=random.uniform(0, 365))"), times=1)
        self.assertEqual([label for label, _ in failed(level1.bets_and_payments({}))], ["No bet is placed before its player signed up"])
        said = self.generate(code)
        self.assertEqual(said.strip(), "Inserted 1000 players, 20 games, 100000 bets, 2000 transactions")
        self.assertIn(said.strip(), MISSIONS["1.5"]["body"])
        self.assertEqual(failed(level1.bets_and_payments({})), [])
        margin, popular, wrong_bet = blocks("1.5", "sql")
        self.assertTrue(2 < self.ask(margin)[0][0] < 9, self.ask(margin))
        by_game = self.ask(popular)
        self.assertEqual(by_game[0][0], "Premier League")
        self.assertGreater(by_game[0][1], 5 * by_game[-1][1])
        import psycopg
        with self.assertRaises(psycopg.errors.ForeignKeyViolation) as refused, psycopg.connect(**base.conn_params()) as conn:
            conn.execute(wrong_bet)
        for shown in re.findall(r"`(insert or update .*?|Key \(player_id\).*?)`", MISSIONS["1.5"]["body"]):
            self.assertIn(shown, str(refused.exception))
        self.assertEqual(self.ask("SELECT count(*) FROM bets"), [(100000,)])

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

        # 1.G: the report that goes on a branch, one row per country.
        self.assertEqual(len(self.ask(blocks("1.G", "sql")[0])), 8)

        # 1.7: the example of a query in a query
        self.assertTrue(0 <= self.ask(blocks("1.7", "sql")[-1])[0][0] <= 40)

        # 1.7: the old report runs, and the game doesn't accept it.
        save_query("1.7", content.OLD_QUERY.replace("```sql watch", "").replace("```", ""))
        self.assertEqual(self.ask((ROOT / "sql/1.7_ggr.sql").read_text())[0][0], "Malta")
        self.assertFalse(level1.revenue_report({}).passed)

        # 1.8: the example with games, then the same three layers with players.
        example, layers = blocks("1.8", "sql")
        rows = self.ask(example)
        self.assertEqual(len(rows), 20)
        for category in {r[0] for r in rows}:
            mine = [r for r in rows if r[0] == category]
            self.assertEqual([r[3] for r in mine], list(range(1, len(mine) + 1)))
            self.assertEqual({r[4] for r in mine}, {sum(r[2] for r in mine)})
        totals = """SELECT p.country, p.player_id, p.username, sum(b.stake) AS turnover
                    FROM players p JOIN bets b ON b.player_id = p.player_id
                    WHERE b.status IN ('won', 'lost') GROUP BY p.country, p.player_id, p.username"""
        ranked = """SELECT *, 100 * turnover / SUM(turnover) OVER (PARTITION BY country) AS share,
                    ROW_NUMBER() OVER (PARTITION BY country ORDER BY turnover DESC, player_id) AS place FROM totals"""
        last = "round(turnover, 2) AS turnover, round(share, 2) AS share_pct, place AS rank_in_country"
        query = (layers.replace("-- your query from step 2", totals).replace("-- your query from step 3, reading FROM totals", ranked)
                 .replace("SELECT …", f"SELECT country, player_id, username, {last}").replace("WHERE …", "WHERE place <= 3"))
        save_query("1.8", query)
        self.assertEqual(failed(level1.top_players({})), [])
        top = self.ask(query)
        self.assertEqual(len(top), 24)
        self.assertAlmostEqual(level1.highest_share(), max(float(r[4]) for r in top))

    def test_same_seed_same_data(self):
        """1.B, with the mistakes that its table of clues describes."""
        right = helpers.generator("1.B")
        command = next(b for b in blocks("1.B") if b.startswith("python generator") and "--seed" in b).split()[2:]
        look = blocks("1.B", "sql")[0]

        def changed(code: str) -> list[str]:
            """The columns of the guide's query that change between two runs."""
            seen = []
            for _ in range(2):
                self.generate(code, *command, times=1)
                seen.append(self.ask(look)[0])
            names = ["bets", "stakes", "first_players", "last_bet"]
            return [n for n, a, b in zip(names, *seen) if a != b]

        self.assertEqual(changed(right.replace("    random.seed(args.seed)\n", ""))[0], "stakes")
        self.assertEqual(changed(right.replace("    Faker.seed(args.seed)\n", "")), ["first_players"])
        clock = right.replace("def make_players(n, now):\n", "def make_players(n, now):\n    now = datetime.now(timezone.utc)\n")
        self.assertEqual(changed(clock), ["last_bet"])
        self.assertEqual(changed(right), [])

        first = level1.snapshot({})
        self.assertEqual(failed(first), [])
        again, other = (re.search(r"`python generator/generate.py (.*?)`", p["text"]).group(1).split() for p in MISSIONS["1.B"]["phases"][1:3])
        self.assertEqual(again, command[1:] if command[0].endswith(".py") else command)
        mark = {"mark": first.extra["mark"]}
        self.generate(right, *again, times=1)
        self.assertEqual(failed(level1.same_seed(mark)), [])
        self.assertFalse(level1.new_seed(mark).passed)
        self.generate(right, *other, times=1)
        self.assertEqual(failed(level1.new_seed(mark)), [])
        self.assertFalse(level1.same_seed(mark).passed)
        self.assertEqual(failed(level1.bets_and_payments({})), [])  # still good data, with 5,000 players

    def test_the_dashboard_grows_with_the_tables(self):
        """The live numbers on the roadmap: right with all the tables, and no error before they exist."""
        import psycopg

        def change(sql: str) -> None:
            with psycopg.connect(**base.conn_params()) as conn:
                conn.execute(sql)

        change("DROP TABLE IF EXISTS transactions, bets, games, players CASCADE")
        empty = game.company_stats()
        self.assertEqual((empty["online"], empty["players"], empty["bets"], empty["ggr_30d"], empty["days"]), (True, None, None, None, []))
        self.generate(helpers.generator("1.3"), times=1)
        half = game.company_stats()
        self.assertEqual((half["players"], half["bets"], half["days"]), (1000, None, []))

        self.generate(helpers.generator("1.5"), times=1)
        full = game.company_stats()
        self.assertEqual((full["players"], full["bets"]), (1000, 100000))
        days = [dt.date.fromisoformat(d["day"]) for d in full["days"]]
        self.assertEqual(days, [days[0] + dt.timedelta(days=n) for n in range(30)])  # oldest first, no day is missing
        want = self.ask("""SELECT max((placed_at AT TIME ZONE 'UTC')::date) FROM bets""")[0][0]
        self.assertEqual(days[-1], want)
        ggr, bets = self.ask(f"""SELECT sum(stake - payout) FILTER (WHERE status IN ('won', 'lost')), count(*)
                                 FROM bets WHERE (placed_at AT TIME ZONE 'UTC')::date >= '{days[0]}'""")[0]
        self.assertAlmostEqual(full["ggr_30d"], float(ggr), places=2)
        self.assertAlmostEqual(sum(d["ggr"] for d in full["days"]), full["ggr_30d"], places=2)  # the number and the chart agree
        self.assertEqual(sum(d["bets"] for d in full["days"]), bets)

        change(f"DELETE FROM bets WHERE (placed_at AT TIME ZONE 'UTC')::date = '{days[10]}'")
        self.assertEqual(game.company_stats()["days"][10], {"day": str(days[10]), "ggr": 0.0, "bets": 0})


if __name__ == "__main__":
    unittest.main()
