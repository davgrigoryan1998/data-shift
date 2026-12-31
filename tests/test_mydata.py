"""The pictures of the player's own database in 1.3 and 1.5.

Without Docker: the sentences, and what the page gets when something is missing. With DATASHIFT_DOCKER=1: the generator of the guides on a real Postgres.
"""
import datetime as dt
import os
import re
import subprocess
import sys
import unittest
from unittest import mock

import psycopg

from tests import helpers
from tests.test_server import request
from datashift import game, mydata, sees
from datashift.checks import base
from datashift.content import MISSIONS
from datashift.paths import ROOT


class SentencesTest(unittest.TestCase):
    def test_countries(self):
        def said(**n):
            return mydata._countries([{"name": k, "n": v} for k, v in n.items()])
        self.assertEqual(said(Malta=1300, Spain=70, Brazil=28), "The biggest country is Malta with 1,300, and the smallest one is Brazil with 28.")
        self.assertIn("about the same size", said(Malta=130, Spain=125, Brazil=120))
        self.assertEqual(said(Malta=1000), "All players are from Malta.")

    def test_every_status(self):
        player, game_ = {"username": "anna1", "country": "Malta"}, {"name": "Dragon Gold"}

        def said(status, payout=0.0):
            return mydata._story({"stake": 4.5, "payout": payout, "status": status}, player, game_)
        self.assertEqual(said("won", 14.0), "anna1 from Malta put €4.50 on Dragon Gold, and won. €14.00 went back, so Playline lost €9.50 here.")
        self.assertEqual(said("lost"), "anna1 from Malta put €4.50 on Dragon Gold, and lost. Playline keeps the €4.50.")
        self.assertIn("Nobody knows the result yet", said("open"))
        self.assertIn("The stake goes back", said("cancelled"))
        self.assertTrue(said("won", 4.5).endswith("and won."))          # a payout that isn't more than the stake: the check speaks about that

    def test_what_playline_keeps(self):
        self.assertEqual(mydata._pct(200, 190), 5.0)
        self.assertEqual(mydata._pct(100, 270.9), -170.9)

    def test_a_moment(self):
        self.assertEqual(mydata._day(dt.datetime(2026, 5, 7)), "7 May 2026")
        self.assertEqual((mydata._shown(dt.datetime(2026, 5, 7, 9, 5)), mydata._shown(3)), ("2026-05-07 09:05", "3"))


class PageTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root()

    def test_the_guides(self):
        views = {mid: re.findall(r"^```mydata\n(\w+)\n```$", m.get("body", ""), re.M) for mid, m in MISSIONS.items() if "```mydata" in m.get("body", "")}
        self.assertEqual(views, {"1.3": ["players"], "1.5": ["bets"]})

    def test_what_is_missing(self):
        def said(counts=None, have=None, off=None):
            with mock.patch.object(mydata, "_counts", side_effect=off, return_value=(counts, {})), mock.patch.object(mydata, "connect", return_value=helpers.FakeConn()), \
                    mock.patch.object(mydata, "_columns", return_value=have):
                return mydata.picture("players")["error"], mydata.one("players")["error"]
        self.assertEqual(set(said(off=sees.Off("Your database is off."))), {"Your database is off."})
        self.assertEqual(set(said({"players": None})), {"The table `players` isn't in your database yet. Run your script first."})
        self.assertEqual(set(said({"players": 0})), {"The table `players` is there, but it's empty. Run your script first."})
        self.assertIn("has no column `country`", said({"players": 5}, {"players": ["player_id", "username"]})[0])
        self.assertEqual(set(said(off=ValueError("first line\nsecond line"))), {"The game can't read your tables: first line"})

    def test_the_endpoints(self):
        with mock.patch.object(game, "_require_open"), mock.patch.object(mydata, "picture", side_effect=lambda v: {"all": v}), mock.patch.object(mydata, "one", side_effect=lambda v: {"one": v}):
            self.assertEqual(request("GET", "/api/missions/1.3/mydata"), (200, {"all": "players"}))
            self.assertEqual(request("GET", "/api/missions/1.5/one-row"), (200, {"one": "bets"}))
            self.assertEqual(request("GET", "/api/missions/1.7/mydata")[0], 400)
        self.assertNotEqual(request("GET", "/api/missions/1.5/mydata")[0], 200)       # not before the player gets there


@unittest.skipUnless(os.environ.get("DATASHIFT_DOCKER"), "needs Docker: set DATASHIFT_DOCKER=1 to run it")
class RealPostgresTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        helpers.fresh_root("generator")
        helpers.start_postgres(cls)
        sees.BEFORE.clear()

    def generate(self, mid: str) -> None:
        (ROOT / "generator/generate.py").write_text(helpers.generator(mid), encoding="utf-8")
        subprocess.run([sys.executable, "generator/generate.py"], cwd=ROOT, check=True, capture_output=True, timeout=120)

    def change(self, sql: str) -> None:
        with psycopg.connect(**base.conn_params()) as conn:
            conn.execute(sql)

    def test_the_way(self):
        self.assertIn("`players` isn't in your database", mydata.picture("players")["error"])
        self.generate("1.3")
        p = mydata.picture("players")
        self.assertEqual((p["rows"], len(p["countries"]), len(p["channels"])), (1000, 8, 4))
        for part in ("countries", "channels", "months"):
            self.assertEqual(sum(x["n"] for x in p[part]), 1000, part)
        self.assertIn(len(p["months"]), (24, 25))
        self.assertEqual(p["countries"][0]["name"], "Malta")
        self.assertIn("`bets` isn't in your database", mydata.picture("bets")["error"])
        row = dict(mydata.one("players")["player"])
        self.assertTrue(row["username"].endswith(row["player_id"]))

        self.generate("1.5")
        p = mydata.picture("bets")
        self.assertEqual({t["name"]: t["rows"] for t in p["tables"]}, {"players": 1000, "bets": 100_000, "games": 20, "transactions": 2000})
        links = {(t["name"], c["name"], c["to"]) for t in p["tables"] for c in t["columns"] if c["to"]}
        self.assertEqual(links, {("bets", "player_id", "players"), ("bets", "game_id", "games"), ("transactions", "player_id", "players")})
        self.assertEqual([c["name"] for t in p["tables"] for c in t["columns"] if c["key"]], ["player_id", "bet_id", "game_id", "transaction_id"])
        self.assertEqual([k["bets"] for k in p["kept"][:4]], [10, 100, 1000, 10_000])
        with base.connect() as conn:                        # the last bar is the number that the query of the guide gives
            query = next(b for b in helpers.blocks("1.5", "sql") if "margin_pct" in b)
            self.assertAlmostEqual(p["kept"][-1]["pct"], float(base.scalar(conn, query)), delta=0.06)
        for _ in range(20):
            found = mydata.one("bets")
            bet, player, game_ = (dict(found[k]) for k in ("bet", "player", "game"))
            self.assertEqual((bet["player_id"], bet["game_id"]), (player["player_id"], game_["game_id"]))
            self.assertIn(player["username"], found["says"])
            self.assertIn(game_["name"], found["says"])

        # Without its foreign key, a table has no line, and a bet can belong to nobody
        self.change("ALTER TABLE bets DROP CONSTRAINT bets_player_id_fkey; UPDATE bets SET player_id = 999999")
        self.assertNotIn("players", [c["to"] for t in mydata.picture("bets")["tables"] if t["name"] == "bets" for c in t["columns"]])
        self.assertIn("points to a player who doesn't exist", mydata.one("bets")["error"])
        self.change("DELETE FROM bets")
        self.assertIn("`bets` is there, but it's empty", mydata.picture("bets")["error"])


if __name__ == "__main__":
    unittest.main()
