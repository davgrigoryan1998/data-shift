"""Level 8: the guides' own files, run the way a player would, once with the classic mistake and once right.

The marts and the page need dbt-duckdb (DATASHIFT_DBT or `dbt` on PATH). The role needs a real Postgres in a throwaway
container, so it only runs when you ask for it: set DATASHIFT_DOCKER=1.
"""
import os
import re
import subprocess
import sys
import unittest

import duckdb

from tests import helpers, test_level5 as l5, test_level7 as l7
from tests.helpers import DBT_EXE, blocks, failed
from datashift.checks import base, level8
from datashift.content import MISSIONS
from datashift.paths import ROOT

DAY = blocks("8.3", "sql")[0].strip()
MART = f"""select {DAY}, p.country, count(*) as settled_bets, sum(f.stake) as turnover, sum(f.ggr) as ggr
{re.search(r"```sql.(.*?)```", MISSIONS["8.3"]["hints"][0]["text"], re.S).group(1)}"""
MATCHES, NEWEST = blocks("8.3", "sql")[1:]
LOCAL_DAY = re.search(r"```sql\n(.*?)```", MISSIONS["8.B"]["hints"][0]["text"], re.S).group(1).strip()
JOIN_SEED = re.search(r"`(join \{\{ ref\('market_timezones'\) \}\}.*?)`", MISSIONS["8.B"]["phases"][1]["text"]).group(1)
MARKET_MART = MART.replace(DAY, LOCAL_DAY).replace("\nwhere", f"\n{JOIN_SEED}\nwhere")
SEED = next(b for b in blocks("8.B", phase=2) if b.startswith("country,time_zone"))
SAME_TOTALS, COMPARE = blocks("8.B", "sql", phase=2)
MARKETS = """SELECT country, sum(settled_bets), sum(turnover), sum(ggr) AS ggr FROM mart_daily_market
             WHERE day BETWEEN ? AND ? GROUP BY country ORDER BY ggr DESC"""
BRAZIL = """SELECT count(*) AS bets, count(*) FILTER (WHERE CAST(settled_at AT TIME ZONE 'UTC' AS DATE)
              <> CAST(settled_at AT TIME ZONE 'America/Sao_Paulo' AS DATE)) AS other_day
            FROM fct_bets JOIN dim_players USING (player_id) WHERE country = 'Brazil' AND status IN ('won', 'lost')"""


def labels(rep) -> list[str]:
    return [label for label, _ in failed(rep)]


@unittest.skipUnless(DBT_EXE, "dbt-duckdb is not installed (set DATASHIFT_DBT to the dbt executable)")
class LaunchTest(helpers.DbtProject, unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("data", "pipelines", "sql")
        src = helpers.make_source(20000)
        helpers.add_players(src, 900)
        l7.load_wh(src, ["bets", "players", "games"])
        for rel, text in l7.PROJECT.items():
            self.write(rel, text)

    def page(self, code: str) -> str:
        (ROOT / "pipelines/launch_page.py").write_text(code, encoding="utf-8")
        p = subprocess.run([sys.executable, "pipelines/launch_page.py"], cwd=ROOT, capture_output=True, text=True,
                           encoding="utf-8", timeout=60, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(p.returncode, 0, p.stderr[-1500:])
        return p.stdout

    def test_the_marts_and_the_page(self):
        # 8.3, first without the filter: the check says what's wrong.
        self.assertFalse(level8.daily_market({}).passed)
        self.write("models/marts/mart_daily_market.sql", MART.replace("where f.status in ('won', 'lost')\n", ""))
        self.write("tests/daily_market_matches.sql", MATCHES)
        self.write("models/marts/_models.yml", l5.MARTS_TESTS.rstrip() + "\n\n" + blocks("8.3", "yaml")[0])
        self.dbt("build")
        self.assertFalse(level8.daily_market({}).passed)
        self.write("models/marts/mart_daily_market.sql", MART)
        self.shows(blocks("8.3")[1], self.build())
        self.assertEqual(len(self.ask(NEWEST)), 16)
        self.passes(level8.daily_market({}))

        # 8.4: the guide's three pieces, with the player's query. The newest day isn't on the page.
        first, template, draw = blocks("8.4", "python")
        self.assertIn("-- your query goes here", template)
        (ROOT / "pipelines/launch_page.py").write_text("\n".join([first, template.replace("-- your query goes here", MARKETS)]), encoding="utf-8")
        shape = r"^\d \('[A-Z]\w+', \d+, [^,]+, [^,]+\)$"
        self.assertRegex(helpers.try_it(helpers.tries("8.4")[0]), shape)          # step 2: the first row of the player's query
        self.assertRegex(blocks("8.4")[0 if blocks("8.4")[0][0] == "8" else 1].strip(), shape)
        good = "\n".join([first, template.replace("-- your query goes here", MARKETS), "", draw])
        self.assertRegex(self.page(good), r"Launch page: \d{4}-\d\d-\d\d to \d{4}-\d\d-\d\d, GGR €-?[\d,]+")
        self.passes(level8.launch_page({}))
        html = level8.PAGE.read_text(encoding="utf-8")
        self.assertEqual(html.count('class="bar"'), 14)
        self.page(good.replace(".fetchone()[0] - timedelta(days=1)", ".fetchone()[0]"))
        self.assertIn("It says until when the data goes", labels(level8.launch_page({})))
        self.page(good.replace("WHERE day BETWEEN ? AND ? GROUP BY country", "WHERE day >= ? OR day = ? GROUP BY country"))
        self.assertIn("The total GGR matches your mart", labels(level8.launch_page({})))

        # 8.B step 1: the guide's example, then Brazil's bets.
        utc, local = self.ask(blocks("8.B", "sql", phase=1)[0])[0]
        self.assertEqual((utc - local).days, 1)
        (ROOT / "sql/8.B_brazil_days.sql").write_text(BRAZIL.replace(" AND status IN ('won', 'lost')", ""))
        self.assertIn("`bets` counts Brazil's settled bets", labels(level8.incident_prove({})))
        (ROOT / "sql/8.B_brazil_days.sql").write_text(BRAZIL)
        proof = level8.incident_prove({})
        self.passes(proof)
        mark = {"mark": proof.extra["mark"]}

        # Step 2: a country missing in the seed loses its bets, and the guide's test notices. Then UTC days by mistake.
        self.write("tests/market_days_match.sql", SAME_TOTALS)
        self.write("models/marts/mart_market_day.sql", MARKET_MART)
        self.write("seeds/market_timezones.csv", SEED.replace("Brazil,America/Sao_Paulo\n", ""))
        self.assertIn("FAIL 1 market_days_match", self.dbt("build").stdout)
        self.assertFalse(level8.incident_local_days(mark).passed)
        self.write("seeds/market_timezones.csv", SEED)
        self.write("models/marts/mart_market_day.sql", MARKET_MART.replace("z.time_zone as date", "'UTC' as date"))
        self.build()
        self.assertFalse(level8.incident_local_days(mark).passed)
        self.write("models/marts/mart_market_day.sql", MARKET_MART)
        self.assertIn("PASS market_days_match", self.build().stdout)
        self.assertTrue(any(u != m for _, u, m in self.ask(COMPARE)))
        self.passes(level8.incident_local_days(mark))


@unittest.skipUnless(os.environ.get("DATASHIFT_DOCKER") == "1", "set DATASHIFT_DOCKER=1 to run it (it needs Docker)")
class RoleTest(unittest.TestCase):
    """8.2 on a real Postgres, on the tables that the Level 1 generator makes."""

    @classmethod
    def setUpClass(cls):
        helpers.fresh_root("generator", "sql")
        helpers.start_postgres(cls)
        (ROOT / "generator/generate.py").write_text(helpers.generator("1.B"), encoding="utf-8")
        subprocess.run([sys.executable, "generator/generate.py", "--seed", "42", "--players", "200", "--bets", "1000"],
                       cwd=ROOT, check=True, capture_output=True, timeout=120)

    def sql(self, text: str) -> list[tuple]:
        import psycopg
        with psycopg.connect(**base.conn_params(), autocommit=True) as conn:
            cur = conn.execute(text)
            while cur.nextset():
                pass
            return cur.fetchall() if cur.description else []

    def test_the_role(self):
        import psycopg
        create, _example, look = blocks("8.2", "sql")
        columns = MISSIONS["8.2"]["hints"][0]["text"]
        useful = re.findall(r"`(\w+)`", columns)[:4]
        grant = f"GRANT SELECT ({', '.join(useful)}) ON players TO analyst;"
        self.assertIn("The role `analyst` exists", labels(level8.analyst_role({})))
        (ROOT / level8.ROLE_FILE).write_text(create + grant, encoding="utf-8")
        self.sql(create)
        self.assertIn("They can read the useful columns of `players`", labels(level8.analyst_role({})))
        self.sql("GRANT SELECT ON players TO analyst")               # the easy way opens the emails
        self.assertEqual(labels(level8.analyst_role({})), ["They can't see usernames or emails"])
        self.sql("REVOKE SELECT ON players FROM analyst")            # what the check advises
        self.sql(grant)
        rep = level8.analyst_role({})
        self.assertEqual(failed(rep), [])

        # Step 4: the owner takes on the role.
        become, allowed, locked, back = [s.strip() for s in look.split(";") if s.strip()]
        self.assertEqual(len(self.sql(f"{become}; {allowed}")), 8)
        with self.assertRaisesRegex(psycopg.errors.InsufficientPrivilege, "permission denied for table players"):
            self.sql(f"{become}; {locked}")
        self.assertEqual(len(self.sql(f"{become}; {back}; {locked}")), 200)
        with self.assertRaisesRegex(psycopg.errors.DuplicateObject, 'role "analyst" already exists'):
            self.sql(create)

        self.sql("GRANT DELETE ON bets TO analyst; GRANT SELECT ON transactions TO analyst")
        self.assertEqual(labels(level8.analyst_role({})), ["They can't read `transactions`", "They can't change anything"])


if __name__ == "__main__":
    unittest.main()
