"""Task 4.N: from GGR to NGR, and the RTP of every game. The files are put together from the guide, so a guide that doesn't work fails here."""
import contextlib
import io
import re
import unittest
from unittest import mock

import duckdb

from tests import helpers
from tests.test_level4_events import swap
from tests.test_server import request
from datashift import game, revenue, watchsql
from datashift.checks import level4_revenue as check
from datashift.content import MISSIONS
from datashift.content.oncall import ONCALL
from datashift.paths import ROOT
from datashift.reports import sandbox
from datashift.revenue import MONEY, NET, RTP
from datashift.sqlerrors import explain, tables_of
from datashift.tools import net_revenue as data

TASK = MISSIONS["4.N"]
GUIDE = TASK["body"]
SQL = [code.strip() for code in re.findall(r"^```sql\n(.*?)^```", GUIDE, re.S | re.M)]
FILMS = [code.strip() for code in re.findall(r"^```sql watch\n(.*?)^```", GUIDE, re.S | re.M)]


def the(start: str) -> str:
    found = [s for s in SQL if s.startswith(start)]
    if len(found) != 1:
        raise AssertionError(f"The guide has {len(found)} queries that start with: {start}")
    return found[0]


def fill_in(sql: str, *places: str) -> str:
    """Every `…` is one place, in this order."""
    parts = sql.split("…")
    if len(parts) != len(places) + 1:
        raise AssertionError(f"{len(parts) - 1} places, and {len(places)} answers")
    return "".join(a + b for a, b in zip(parts, (*places, "")))


# What the player writes. The answers are the ones of the hint
ANSWERS = re.findall(r"`([^`]+)`", TASK["hints"][0]["text"].replace("`sql/4.N_money.sql`", "").replace("`sql/4.N_ngr.sql`", "").replace("`sql/4.N_rtp.sql`", ""))
OWN = fill_in(the("CREATE OR REPLACE VIEW money"), *ANSWERS[:3])
LEFT = fill_in(the("CREATE OR REPLACE VIEW net_revenue"), *ANSWERS[3:6])
BACK = fill_in(the("CREATE OR REPLACE VIEW game_rtp"), ANSWERS[6])
JOINED = """CREATE OR REPLACE VIEW money AS
SELECT p.country, CAST(date_trunc('month', r.day) AS DATE) AS month, sum(r.stake - r.payout) AS ggr, sum(b.amount) AS bonuses, sum(y.fee) AS fees
FROM rounds AS r JOIN players AS p USING (player_id)
LEFT JOIN bonuses AS b ON b.player_id = r.player_id LEFT JOIN payments AS y ON y.player_id = r.player_id
GROUP BY 1, 2"""
FROM_THE_ROUNDS = """CREATE OR REPLACE VIEW money AS
WITH r AS (SELECT country, CAST(date_trunc('month', day) AS DATE) AS month, sum(stake - payout) AS ggr FROM rounds JOIN players USING (player_id) GROUP BY ALL),
     b AS (SELECT country, CAST(date_trunc('month', day) AS DATE) AS month, sum(amount) AS bonuses FROM bonuses JOIN players USING (player_id) WHERE status = 'used' GROUP BY ALL),
     y AS (SELECT country, CAST(date_trunc('month', day) AS DATE) AS month, sum(fee) AS fees FROM payments JOIN players USING (player_id) GROUP BY ALL)
SELECT country, month, coalesce(ggr, 0) AS ggr, coalesce(bonuses, 0) AS bonuses, coalesce(fees, 0) AS fees
FROM r LEFT JOIN b USING (country, month) LEFT JOIN y USING (country, month)"""


def save(money: str | None = OWN, net: str | None = LEFT, rtp: str | None = BACK) -> None:
    (ROOT / "sql").mkdir(exist_ok=True)
    for path, text in ((MONEY, money), (NET, net), (RTP, rtp)):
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

    def table(self, sql: str) -> None:
        """The result has to stand in the guide, row by row."""
        for row in self.go(sql):
            self.assertRegex(GUIDE, r"│ +" + r" +│ +".join(re.escape("NULL" if v is None else str(v)) for v in row) + r" +│")

    def test_the_whole_guide(self):
        go = self.go
        self.assertIn(self.printed.strip(), GUIDE)
        self.table(the("SELECT status"))

        # What Priya did, and what Maya says
        joined = go("SELECT sum(b.amount) FROM rounds r JOIN bonuses b USING (player_id) JOIN payments y USING (player_id)")[0][0]
        self.assertEqual(round(joined / 1_000_000, 1), 4.5)

        # Step 2
        go(OWN)
        totals = the("SELECT count(*) AS rows")
        self.table(totals)
        self.assertEqual([float(n) for n in go(totals)[0]], [12, 7551, 1641, 1243.94])
        go(swap(OWN, ("WHERE status = 'used'", "")))
        self.assertEqual(go(totals)[0][2], 3284)
        go(OWN)
        self.assertEqual([[float(n) for n in r[2:]] for r in go(the("SELECT * FROM money WHERE country = 'Ireland'"))][0], [0, 0, 13.02])
        self.assertIn("€13.02", GUIDE)

        # Step 3
        self.table(the("SELECT * FROM tax_rates"))
        go(LEFT)
        malta = the("SELECT month, ggr, bonuses, fees, tax, ngr")
        self.table(malta)
        self.assertEqual(len(go(malta)), 3)
        total = the("SELECT sum(ggr) AS ggr, sum(ngr) AS ngr")
        self.assertEqual([float(n) for n in go(total)[0]], [7551, 2913, 38.6])
        go(swap(LEFT, ("greatest(m.ggr, 0)", "m.ggr")))
        self.assertGreater(go(total)[0][1], 2913)
        go(LEFT)
        # "The only month with a loss": the rounds of every other month brought money
        self.assertEqual(go("SELECT country, month(month) FROM net_revenue WHERE ggr < 0"), [("Malta", 11)])

        # Step 4
        go(BACK)
        rows = go(the("SELECT * FROM game_rtp"))
        self.assertEqual([(g, float(r)) for g, _, r, _ in rows if r > 100], [("Gold Kettle", 114.6), ("Viking Reels", 104.0)])
        self.assertEqual((len(rows), rows[0][1], rows[1][1]), (8, 485, 13938))
        go(swap(BACK, ("100 * sum(r.payout) / sum(r.stake)", "100 * avg(r.payout / r.stake)")))
        self.assertEqual(dict((g, r) for g, _, r, _ in go("FROM game_rtp"))["Viking Reels"], 97.8)

        # Step 5
        by_stake = the("SELECT stake, count(*) AS rounds")
        self.table(by_stake)
        by_month = by_stake.replace("stake,", "month(day) AS month,", 1).replace("WHERE game = 'Viking Reels'", "WHERE game = 'Viking Reels' AND stake = 10").replace("GROUP BY stake ORDER BY stake", "GROUP BY month(day) ORDER BY month(day)")
        self.assertEqual(go(by_month), [(9, 214, 94.4), (10, 243, 102.5), (11, 487, 163.0)])
        self.assertIn("163.0% in November, after 94.4% and 102.5%", TASK["questions"][0]["explain"])
        self.assertEqual(go("SELECT count(*), round(100 * sum(stake) FILTER (WHERE stake = 10) / sum(stake)), round(100 * count(*) FILTER (WHERE stake = 10) / count(*)) FROM rounds WHERE game = 'Viking Reels'"), [(13938, 25, 7)])
        self.assertIn("Only 944 of 13,938 rounds are for 10 euros, that's 7%. But they're 25%", TASK["questions"][2]["explain"])
        # The debrief: the second half of every win was too much, and three players noticed it
        broken = "FROM rounds JOIN players USING (player_id) WHERE game = 'Viking Reels' AND stake = 10 AND day >= '2026-11-01'"
        self.assertEqual(go(f"SELECT sum(payout) / 2 {broken}"), [(3970,)])
        self.assertEqual(go(f"SELECT country, count(*) {broken} GROUP BY player_id, country HAVING count(*) > 10 ORDER BY 2"), [("Malta", 90), ("Malta", 90), ("Malta", 91)])

    def test_only_one_game_is_outside_of_the_band(self):
        self.go(BACK)
        out = [g for g, n, rtp, promised in self.go("FROM game_rtp") if abs(rtp - float(promised)) > data.band(n)]
        self.assertEqual(out, [data.BROKEN])

    def test_the_band_is_right(self):
        """Only a few of 1,000 healthy games are outside. Here are 600, played with the rules of the tool."""
        import random
        rnd, out = random.Random(3), 0
        promise = 0.95
        back = promise - sum(p * n for p, n in data.PRIZES.items())
        prizes, often = (0, 1, *data.PRIZES), (1 - back - sum(data.PRIZES.values()), back, *data.PRIZES.values())
        for _ in range(600):
            stakes, wins = rnd.choices(list(data.STAKES), list(data.STAKES.values()), k=1000), rnd.choices(prizes, often, k=1000)
            out += abs(100 * sum(s * w for s, w in zip(stakes, wins)) / sum(stakes) - 95) > data.band(1000)
        self.assertLessEqual(out, 9)
        self.assertAlmostEqual(data.band(1000) / data.band(4000), 2)

    def test_the_tool_says_what_to_do_when_the_file_is_open(self):
        with mock.patch("pathlib.Path.replace", side_effect=PermissionError), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(data.main(), 1)
        self.assertIn(".quit", out.getvalue())
        self.assertEqual(list((ROOT / "data").glob("*.part")), [])

    def test_the_films(self):
        self.assertEqual(len(FILMS), 4)
        films = [watchsql.watch(code, "revenue") for code in FILMS]
        self.assertTrue(all(f.get("note") for f in films), films)
        ends = [[r["c"] for r in f["steps"][-1]["view"]["rows"]] for f in films]
        self.assertEqual([len(e) for e in ends], [6, 5, 3, 1])
        self.assertEqual(sum(float(r[3]) for r in ends[0]), 45)
        self.assertEqual((sum(float(r[1]) for r in ends[1]), sum(float(r[2]) for r in ends[1])), (25, 15))
        self.assertEqual([float(r[2]) for r in ends[2]], [0.2, 0.25, 0.05])
        self.assertEqual((float(ends[3][0][1]), round(float(ends[3][0][2]))), (100, 18))

    def test_the_alert(self):
        """Two rates that are both open: every day is there twice."""
        alert = next(a for a in ONCALL if a["id"] == "oc-two-rates")
        self.assertIn("2027-01-01 | NULL", alert["text"])
        got = self.go("WITH t(country, rate, a, b) AS (VALUES ('Finland', 0.22, DATE '2026-01-01', NULL::DATE), ('Finland', 0.24, DATE '2027-01-01', NULL)), "
                      "g(country, day, ggr) AS (VALUES ('Finland', DATE '2026-12-31', 100), ('Finland', DATE '2027-01-01', 100)) "
                      "SELECT day, sum(ggr) FROM g JOIN t ON t.country = g.country AND day >= a AND (day < b OR b IS NULL) GROUP BY day ORDER BY day")
        self.assertEqual([n for _, n in got], [100, 200])


class Checked:
    def setUp(self):
        helpers.fresh_root("sql", "data")
        (ROOT / data.FILE).write_bytes(b"the check never opens this file")

    def says(self, **files) -> str:
        save(**files)
        rep = check.revenue_check(None)
        self.assertNotEqual(rep.passed, bool(helpers.failed(rep)))
        return " / ".join(" ".join([i["label"] + ":", i["detail"], *((i.get("why") or {}).get(k) or "" for k in ("what", "fix"))]).strip() for i in rep.items if not i["ok"])


class CheckTest(Checked, unittest.TestCase):
    def test_the_right_files(self):
        self.assertEqual(self.says(), "")
        # Other ways to write the same
        self.assertEqual(self.says(
            money=FROM_THE_ROUNDS.replace("LEFT JOIN", "FULL JOIN"),
            net="CREATE OR REPLACE VIEW net_revenue AS SELECT m.*, CASE WHEN ggr > 0 THEN ggr * rate ELSE 0 END AS tax, ggr - bonuses - fees - CASE WHEN ggr > 0 THEN ggr * rate ELSE 0 END AS ngr "
                "FROM money m JOIN tax_rates t ON t.country = m.country AND m.month BETWEEN valid_from AND coalesce(valid_to - 1, DATE '9999-12-31')",
            rtp="CREATE OR REPLACE VIEW game_rtp AS SELECT game, count(*) AS rounds, 100 * avg(payout) / avg(stake) AS rtp, any_value(promised) AS promised FROM rounds JOIN games USING (game) GROUP BY game"), "")

    def test_nothing_is_there(self):
        (ROOT / data.FILE).unlink()
        said = [i["detail"] for i in check.revenue_check(None).items]
        self.assertEqual(len(said), 4)
        self.assertIn("python -m datashift.tools.net_revenue", said[0])
        for path, words in zip((MONEY, NET, RTP), said[1:]):
            step = re.search(rf"^## Step {re.search(r'like in step ([0-9])', words)[1]}\..*?(?=^## Step |\Z)", GUIDE, re.S | re.M)[0]
            self.assertRegex(step, rf"[Cc]reate `{re.escape(path)}`")

    def test_the_money(self):
        for sql, part in ((JOINED, "counted several times"),
                          (FROM_THE_ROUNDS, "Ireland in September is missing"),
                          (swap(OWN, ("WHERE status = 'used'", "")), "also the ones that nobody has used"),
                          (swap(OWN, ("WHERE status = 'used'", "WHERE status = 'Used'")), "`bonuses` is always 0"),
                          (swap(OWN, ("WHERE status = 'used'", "WHERE status <> 'expired'")), "with the status `'used'`"),
                          (swap(OWN, ("0, 0, fee", "0, 0, amount")), "the money that the players have moved"),
                          (swap(OWN, ("0, 0, fee", "0, fee, 0")), "`bonuses` isn't right"),
                          (swap(OWN, ("0, 0, fee", "0, 0, 0")), "`fees` is always 0"),
                          (swap(OWN, ("0, 0, fee", "0, fee, 0"), ("0, amount, 0", "0, 0, amount")), "only the place in the list counts"),
                          (swap(OWN, ("0, 0, fee", "fee, 0, 0")), "`ggr` isn't right"),
                          (swap(OWN, ("stake - payout", "payout - stake")), "wrong sign"),
                          (swap(OWN, ("stake - payout", "stake")), "the sum of the stakes"),
                          (swap(OWN, ("0, amount, 0", "0, -amount, 0")), "`bonuses` is below 0"),
                          (swap(OWN, ("0, 0, fee", "0, 0, -fee")), "`fees` is below 0"),
                          (swap(OWN, ("CAST(date_trunc('month', x.day) AS DATE) AS month", "x.day AS month")), "It should be the first day of the month"),
                          (swap(OWN, ("GROUP BY p.country, month", "GROUP BY p.country, month, p.player_id")), "Only the country and the month"),
                          (swap(OWN, ("AS bonuses", "AS bonus")), "needs this column, too: `bonuses`"),
                          (swap(OWN, ("VIEW money", "VIEW moneys")), "no view `money`")):
            with self.subTest(part):
                self.assertIn(part, self.says(money=sql))


class CheckNetTest(Checked, unittest.TestCase):
    def test_the_tax_and_the_rest(self):
        dates, whole = "(m.month < t.valid_to OR t.valid_to IS NULL)", "greatest(m.ggr, 0)"
        for old, new, part in ((dates, "(m.month <= t.valid_to OR t.valid_to IS NULL)", "Germany in October is there 2 times"),
                               (dates, "m.month < t.valid_to", "Only one row is left"),
                               (dates, "t.valid_to IS NULL", "Germany in September is missing"),
                               (f"     AND m.month >= t.valid_from\n     AND {dates}\n", "", "2 times"),
                               (whole, "m.ggr", "the state doesn't pay you a tax back"),
                               (whole, "greatest(m.ggr - m.bonuses, 0)", "before the tax"),
                               (f"round({whole} * t.rate, 2)", "t.rate", "`tax` is only the rate"),
                               ("ggr - bonuses - fees - tax", "ggr - bonuses - fees", "still has to be taken away: `tax`"),
                               ("ggr - bonuses - fees - tax", "ggr - tax", "taken away: `bonuses` and `fees`"),
                               ("ggr - bonuses - fees - tax", "ggr + bonuses - fees - tax", "`ngr` for Finland in September should be"),
                               ("m.*,", "m.* REPLACE (abs(m.ggr) AS ggr),", "`ggr` isn't the same as in the view `money`")):
            with self.subTest(part):
                self.assertIn(part, self.says(net=swap(LEFT, (old, new))))
        only_new = swap(LEFT, (f"{whole} * t.rate", f"{whole} * CASE m.country WHEN 'Germany' THEN 0.25 ELSE t.rate END"))
        self.assertIn("Germany has two rates", self.says(net=only_new))

    def test_the_net_revenue_waits_for_the_money(self):
        said = self.says(money=JOINED, net=swap(LEFT, ("- tax", "")), rtp=BACK)
        self.assertIn("counted several times", said)
        self.assertNotIn("ngr", said)


class CheckGamesTest(Checked, unittest.TestCase):
    def test_the_rtp(self):
        ratio = "100 * sum(r.payout) / sum(r.stake)"
        for old, new, part in ((ratio, "100 * avg(r.payout / r.stake)", "a round for 1 euro counts as much"),
                               (f"round({ratio}, 1)", "sum(r.payout) / sum(r.stake)", "Multiply by 100"),
                               (ratio, "100 * sum(r.stake - r.payout) / sum(r.stake)", "house edge"),
                               (ratio, "100 * sum(r.stake) / sum(r.payout)", "other way round"),
                               (f"round({ratio}, 1)", f"round({ratio})", "rounded too much"),
                               ("count(*) AS rounds", "sum(r.stake) AS rounds", "is one round"),
                               ("GROUP BY r.game, g.promised", "GROUP BY r.game, g.promised, r.stake", "Every game needs one row"),
                               ("GROUP BY r.game, g.promised", "GROUP BY r.game, g.promised HAVING count(*) > 1000", "Gold Kettle is missing"),
                               ("g.promised\n", "95 AS promised\n", "as it is")):
            with self.subTest(part):
                self.assertIn(part, self.says(rtp=swap(BACK, (old, new))))

    def test_a_file_that_only_fits_these_months(self):
        for files in ({"money": swap(OWN, ("sum(x.fee) AS fees", "sum(x.fee) + CASE WHEN (SELECT count(*) FROM rounds) = 81156 THEN 0 ELSE 1 END AS fees"))},
                      {"rtp": swap(BACK, ("sum(r.stake)", "sum(r.stake) + CASE WHEN (SELECT count(*) FROM rounds) = 81156 THEN 0 ELSE 1000 END"))}):
            self.assertIn("the game has others", self.says(**files))

    def test_a_file_that_wants_more(self):
        self.assertIn("mustn't open other files", self.says(money="COPY rounds TO 'stolen.csv'"))
        self.assertFalse((ROOT / "stolen.csv").exists())


class PictureTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("sql")

    def test_it_follows_the_files(self):
        got = revenue.picture()
        self.assertEqual((got["money"]["stage"], got["rtp"]["games"], got["money"]["bad"]), (0, None, ""))
        self.assertEqual(got["money"]["cells"]["Malta"][2], [-1658, None, None, None, None])
        save(OWN, None, None)
        got = revenue.picture()["money"]
        self.assertEqual((got["stage"], got["bad"], got["cells"]["Ireland"][0]), (1, "", [0, 0, 13.02, None, None]))
        save()
        got = revenue.picture()
        self.assertEqual((got["money"]["stage"], got["money"]["bad"], got["rtp"]["bad"], len(got["rtp"]["games"])), (2, "", "", 8))
        self.assertEqual(got["money"]["cells"]["Malta"][2], [-1658, 139, 88.9, 0, -1885.9])

    def test_wrong_files_are_shown_with_the_reason(self):
        save(FROM_THE_ROUNDS, LEFT, swap(BACK, ("sum(r.payout) / sum(r.stake)", "avg(r.payout / r.stake)")))
        got = revenue.picture()
        self.assertIsNone(got["money"]["cells"]["Ireland"][0])
        self.assertEqual(got["money"]["stage"], 1)
        self.assertIn("Ireland", got["money"]["bad"])
        self.assertIn("counts as much", got["rtp"]["bad"])
        self.assertTrue(all(abs(rtp - promised) < data.band(n) for _, n, rtp, promised in got["rtp"]["games"]))      # this average hides the broken game

    def test_errors_in_plain_words(self):
        save(the("CREATE OR REPLACE VIEW money"), None, "CREATE OR REPLACE VIEW game_rtp AS SELECT game FROM rouns")
        got = revenue.picture()
        self.assertTrue(got["money"]["error"] and got["rtp"]["error"])
        self.assertIn("`…`", got["money"]["bad"])
        self.assertIn("rounds", got["rtp"]["bad"])

    def test_the_page_can_ask(self):
        s = game.load()
        with mock.patch.object(game, "load", return_value=s), mock.patch.object(game, "_require_open"):
            status, got = request("GET", "/api/missions/4.N/revenue")
            self.assertEqual((status, len(got["months"]), got["money"]["stage"]), (200, 3, 0))
            self.assertEqual(request("GET", "/api/missions/4.4/revenue")[0], 400)
            self.assertEqual(request("GET", "/api/missions/4.N/watch/3")[0], 200)
        self.assertNotEqual(request("GET", "/api/missions/4.N/revenue")[0], 200)       # not before the player gets there


class ErrorsTest(unittest.TestCase):
    """The mistakes that this guide invites, in the player's own files. The "Error?" window explains them, too."""

    def why(self, sql: str) -> str:
        with sandbox(lambda con: data.fill(con, **data.OTHER)) as con:
            con.execute(OWN)
            with self.assertRaises(duckdb.Error) as said:
                con.execute(sql)
                con.execute("SELECT * FROM " + re.search(r"VIEW (\w+)", sql)[1]).fetchall()
            why = explain(sql, said.exception, tables_of(con))
        self.assertIsNotNone(why, said.exception)
        return f"{why['what']} {why['fix']}"

    def test_the_mistakes(self):
        for sql, part in ((the("CREATE OR REPLACE VIEW money"), "`…`"),
                          (the("CREATE OR REPLACE VIEW net_revenue"), "`…`"),
                          (the("CREATE OR REPLACE VIEW game_rtp"), "`…`"),
                          (swap(OWN, ("0, 0, fee", "0, fee")), "column"),
                          (swap(OWN, ("status = 'used'", 'status = "used"')), "single quotes"),
                          (swap(OWN, ("GROUP BY p.country, month", "GROUP BY p.country")), "GROUP BY"),
                          (swap(LEFT, ("greatest(m.ggr, 0)", "greater(m.ggr, 0)")), "greatest"),
                          (swap(LEFT, ("ggr - bonuses", "ggr - bonus")), "bonuses"),
                          (swap(BACK, ("sum(r.stake)", "r.stake")), "stake")):
            with self.subTest(part, sql=sql[:40]):
                self.assertIn(part, self.why(sql))


if __name__ == "__main__":
    unittest.main()
