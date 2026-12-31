"""Level 9: the player's own project. The checks only look at the result, so two different solutions have to pass, and every
classic mistake has to fail with a message that names it.
"""
import os
import re
import subprocess
import sys
import unittest
from unittest import mock

import duckdb

from tests import helpers
from tests.helpers import blocks, failed
from tests.solutions9 import PLAIN, PLAIN_V2, WAREHOUSE
from datashift.checks import level9 as check
from datashift.content import MISSIONS
from datashift.paths import ROOT
from datashift.tools import new_project as shop


class Project(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("project")
        with mock.patch.object(shop.secrets, "randbelow", return_value=23456):
            shop.deliver()

    def write(self, code: str) -> None:
        (ROOT / check.SCRIPT).write_text(code, encoding="utf-8")

    def passes(self, rep) -> None:
        self.assertEqual(failed(rep), [])
        self.assertTrue(rep.passed)

    def change(self, code: str, old: str, new: str) -> str:
        self.assertEqual(code.count(old), 1, old)
        return code.replace(old, new)


class DeliveryTest(Project):
    def test_the_same_number_gives_the_same_files(self):
        before = {p.name: p.read_bytes() for p in shop.INPUT.iterdir()}
        self.assertEqual(len(before), 16)
        (ROOT / "project/pipeline.py").write_text("print('mine')")
        (shop.INPUT / "rates.csv").write_text("oh no")
        self.assertIn("Missing or changed: rates.csv", failed(check.data_arrived({}))[0][1])
        shop.deliver()
        self.assertEqual({p.name: p.read_bytes() for p in shop.INPUT.iterdir()}, before)
        self.passes(check.data_arrived({}))
        self.assertFalse(check.next_week({}).passed)
        self.assertIn("21 order files (2027-01-11 to 2027-01-31)", shop.deliver(next_week=True))
        self.passes(check.next_week({}))
        shop.deliver()                      # the plain command doesn't take the third week away again
        self.passes(check.next_week({}))
        after = {p.name: p.read_bytes() for p in shop.INPUT.iterdir()}
        self.assertEqual([n for n in before if after[n] != before[n]], ["rates.csv"])

    def test_every_player_gets_every_trap(self):
        for number in range(200000, 200012):
            files = shop.players_files({"number": number, "weeks": 2})
            right = check.right_numbers(files)
            for mistake in check.MISTAKES:
                wrong = check.right_numbers(files, mistake)
                if mistake not in check.SOMETIMES:
                    self.assertFalse(all(check._same(wrong[t], right[t]) for t in right), (number, mistake))
            self.assertIn(("unknown",), right["category_sales.csv"])
            self.assertAlmostEqual(sum(v[2] for v in right["daily_sales.csv"].values()), sum(v[1] for v in right["category_sales.csv"].values()), 4)
        self.assertNotEqual(shop.shop(1, shop.FIRST, 3), shop.shop(2, shop.FIRST, 3))


class PipelineTest(Project):
    def test_two_different_solutions(self):
        for name, code in (("plain", PLAIN), ("warehouse", WAREHOUSE)):
            with self.subTest(name):
                self.write(code)
                self.passes(check.pipeline({}))
                self.passes(check.stops_on_broken_data({}))
        self.assertFalse((ROOT / "project/output").exists())       # a check leaves nothing behind
        self.assertFalse(list((ROOT / "project").rglob("__pycache__")))

    def test_every_classic_mistake_has_a_name(self):
        for mistake, old, new in (
                ("distinct", 'old = newest.get(order["order_id"])', 'order["order_id"] = line; old = newest.get(line)'),
                ("last", 'if old is None or order["changed_at"] > old["changed_at"]:', "if True:"),
                ("staff", ' or order["customer"]["email"].endswith("@playline.example")', ""),
                ("unpaid", 'not in ("paid", "shipped")', 'not in ("new", "paid", "shipped")'),
                ("no_rate", '* item["unit_price"] / rate', '* item["unit_price"]'),
                ("times", '* item["unit_price"] / rate', '* item["unit_price"] * rate'),
                ("local", '.astimezone(timezone.utc)', ""),
                ("one_each", 'money = item["quantity"] * item["unit_price"] / rate\n            row[1] += item["quantity"]',
                 'money = item["unit_price"] / rate\n            row[1] += 1'),
                ("rows", "row[0] += 1", 'row[0] += len(order["items"])')):
            with self.subTest(mistake):
                self.write(self.change(PLAIN, old, new))
                bad = failed(check.pipeline({}))
                self.assertEqual((bad[0][0], bad[0][1]), ("`daily_sales.csv` is right", check.MISTAKES[mistake]))

    def test_other_problems(self):
        for title, old, new, message in (
                ("folder", "args.output / \"daily", "Path('.') / \"daily", "There's no `daily_sales.csv` in the output folder"),
                ("column", '"orders", "items", "revenue_eur"', '"orders", "items", "revenue"', "has no column `revenue_eur`"),
                ("unlisted", 'group = groups[category.get(item["sku"], "unknown")]', 'if item["sku"] not in category: continue\n            group = groups[category[item["sku"]]]', check.MISTAKES["unlisted"]),
                ("crash", 'rates = read_rates(args.input)', 'rates = read_rate(args.input)', "NameError: name 'read_rate'"),
                ("option", '"--output"', '"--out-folder"', "the following arguments are required: --out-folder"),
                ("rounded", "round(money, 2)] for key, (n,", "round(money)] for key, (n,", "`revenue_eur` should be"),
                ("appends", 'with open(path, "w"', 'with open(path, "a"', "A second run gives the same result")):
            with self.subTest(title):
                self.write(self.change(PLAIN, old, new))
                self.assertIn(message, " ".join(failed(check.pipeline({}))[0]))
        for p in (ROOT / "project").glob("*.csv"):
            p.unlink()
        # The input folder is written in the script: right for the player's files, and wrong for everybody else's.
        self.write(self.change(PLAIN, "    args = parser.parse_args()", "    args = parser.parse_args()\n    args.input = Path('input')"))
        self.assertIn("FileNotFoundError", failed(check.pipeline({}))[0][1])
        self.write(self.change(PLAIN, "    args = parser.parse_args()", "    args = parser.parse_args()\n    print('Too many rows')\n    sys.exit(1)"))
        self.assertIn("the last thing it said was `Too many rows`", failed(check.pipeline({}))[0][1])

    def test_a_database_beside_the_script(self):
        """A player may keep the warehouse in project/. The game's own runs must not touch it."""
        self.write(self.change(WAREHOUSE, 'str(target / "shop.duckdb")', 'str(Path(__file__).parent / "shop.duckdb")'))
        mine = ROOT / "project/shop.duckdb"
        subprocess.run([sys.executable, *blocks("9.3")[0].split()[1:]], cwd=ROOT, check=True, capture_output=True)
        before = mine.read_bytes()
        self.passes(check.pipeline({}))
        self.passes(check.stops_on_broken_data({}))
        self.assertEqual(mine.read_bytes(), before)

    def test_a_pipeline_that_notices_too_late_or_never(self):
        for title, code, label, message in (
                ("no check", self.change(PLAIN, 'if item["quantity"] <= 0:', "if False:"), "a quantity is negative", "It didn't stop"),
                ("skips", self.change(PLAIN, 'sys.exit(f"{file.name}, line {number} isn\'t complete")', "continue"), "cut off", "It didn't stop"),
                ("no name", self.change(PLAIN, 'sys.exit(f"The file for {day + timedelta(days=1)} is missing")', 'sys.exit("Something is missing")'), "the file of a day is missing", "the message doesn't say where"),
                ("too late", self.change(PLAIN, "    rates = read_rates(args.input)", "    args.output.mkdir(parents=True, exist_ok=True)\n    write(args.output / 'daily_sales.csv', ['empty'], [])\n    rates = read_rates(args.input)"), "cut off", "it had already changed the output files")):
            with self.subTest(title):
                self.write(code)
                bad = failed(check.stops_on_broken_data({}))
                self.assertTrue(any(label in a and message in b for a, b in bad), bad)
        # Half of a broken delivery stays in the warehouse: the repaired one is never loaded.
        self.write(self.change(self.change(WAREHOUSE, 'con.execute("BEGIN")', ""), 'con.execute("COMMIT")', "").replace(
            'con.execute("ROLLBACK")', "pass").replace("    con.execute(\"\"\"INSERT INTO lines", "    con.execute(\"INSERT INTO loaded VALUES (?)\", [file.name])\n    con.execute(\"\"\"INSERT INTO lines").replace(
            '    con.execute("INSERT INTO loaded VALUES (?)", [file.name])\n\n', "\n"))
        self.assertEqual([a for a, _ in failed(check.stops_on_broken_data({}))], ["The repaired delivery works again"])

    def test_the_shop_changes(self):
        shop.deliver(next_week=True)
        self.write(PLAIN)
        self.assertIn("KeyError: 'country'", failed(check.new_version({}))[0][1])
        self.write(self.change(PLAIN_V2, 'item["unit_price_cents"] / 100', 'item["unit_price_cents"]'))
        self.assertIn(check.MISTAKES["cents"], failed(check.new_version({}))[0][1])
        self.write(PLAIN_V2)
        self.passes(check.new_version({}))


README = """# Fan shop sales pipeline

Every night, a shop sends files with new and changed orders. This pipeline turns them into two tables for the finance team:
sales per day and country, and sales per product category, both in euros.

{picture}

## Run it

```
pip install duckdb
python pipeline.py --input input --output output
```

## Decisions

An order comes again each time it changes, and the shop sometimes sends an old line again. So I keep the version with the newest
changed_at, and I never trust the order of the lines. There are no exchange rates at the weekend. I use the last known rate,
because on a Sunday nobody knows the rate of Monday yet. I load all files on each run. They are small, and a second run
can never count anything twice. With much more data I would only load the new files.

## Data checks

The pipeline stops when a file is cut off, when a day is missing, or when a quantity, a currency or a status is impossible.
The message says where, and the old result stays.

## What I'd do next

I would compare each day with the days before, and run it every night with Airflow.
"""


class GuideTest(Project):
    """What the guides show and promise, on a fresh delivery."""

    def query(self, *statements: str) -> list[tuple]:
        import duckdb
        here = os.getcwd()
        os.chdir(ROOT)
        try:
            con = duckdb.connect()
            for sql in statements[:-1]:
                con.execute(sql)
            return con.execute(statements[-1]).fetchall()
        finally:
            os.chdir(here)

    def test_the_first_look(self):
        zone, view, one_order, items = blocks("9.2", "sql")
        steps = self.query(zone, view, one_order)
        self.assertGreater(len(steps), 1)
        self.assertEqual(steps[0][2], "new")
        self.assertEqual(len(self.query(zone, view, items)[0]), 4)          # order_id, sku, quantity, unit_price
        self.assertRegex(shop.deliver(), re.sub(r"\d{6}", r"\\d{6}", re.escape(blocks("9.2")[1].strip())).replace("481516", r"\d{6}"))
        # The explanations of the questions are queries: they must give the number that the game wants.
        for q in MISSIONS["9.2"]["questions"]:
            sql = re.match(r"`(SELECT .*?;)`", q["explain"])
            if sql:
                self.assertEqual(self.query(zone, view, sql.group(1)), [(q["answer_fn"](),)], q["id"])
        left_out = """SELECT count(DISTINCT sku) FROM (SELECT unnest(items, recursive := true) FROM orders)
                      WHERE sku NOT IN (SELECT sku FROM 'project/input/products.csv')"""
        answers = {q["id"]: q.get("answer") for q in MISSIONS["9.2"]["questions"]}
        self.assertEqual(self.query(zone, view, left_out), [(answers["unlisted"],)])
        self.assertEqual(self.query("SELECT 14 - count(DISTINCT day) FROM 'project/input/rates.csv' WHERE day >= '2027-01-11'"), [(answers["rates"],)])

    def test_the_first_lines_run(self):
        self.write(blocks("9.3", "python")[0])
        coffee = duckdb.sql(blocks("9.3", "sql")[0].rstrip().rstrip(";")).fetchall()        # the last known value, on two guests
        self.assertEqual([(name, float(price)) for name, _day, price in coffee], [("Ana", 2.5), ("Ben", 2.8)])
        command = blocks("9.3")[0].split()[1:]
        said = subprocess.run([sys.executable, *command], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual((said.returncode, said.stdout.split()[:2]), (0, ["Reading", "from"]), said.stderr)
        self.assertIn("There's no `daily_sales.csv`", failed(check.pipeline({}))[0][1])

    def test_no_files_yet(self):
        shop.NOTE.unlink()
        self.assertIn(check.NEW_DATA, failed(check.data_arrived({}))[0][1])
        with self.assertRaises(check.NotReady):
            check.count_lines()
        self.assertTrue(check.new_version({}).extra["no_harm"])

    def test_the_readme(self):
        path = ROOT / check.README
        self.assertFalse(check.readme({}).passed)
        path.write_text(blocks("9.5", "markdown")[0], encoding="utf-8")
        self.assertGreaterEqual(len(failed(check.readme({}))), 4)
        mermaid = blocks("9.5", "mermaid")[0]
        path.write_text(README.replace("{picture}", f"```mermaid\n{mermaid}```"), encoding="utf-8")
        self.write(PLAIN)
        self.assertEqual([a for a, _ in failed(check.readme({}))], ["Your project is in a commit"])

        git = lambda *a: subprocess.run(["git", "-c", "user.name=Player", "-c", "user.email=player@mail.example", *a], cwd=ROOT, check=True, capture_output=True, text=True).stdout  # noqa: E731
        git("init")
        (ROOT / "project/.gitignore").write_text(blocks("9.5")[0])
        subprocess.run([sys.executable, *blocks("9.3")[0].split()[1:]], cwd=ROOT, check=True, capture_output=True)
        git("add", "project")
        waiting = git("status")
        self.assertIn("project/pipeline.py", waiting)
        self.assertNotIn("project/output", waiting)
        git("commit", "-m", "Add the fan shop pipeline")
        self.passes(check.readme({}))
        git("add", "-f", "project/output")
        self.assertIn("git rm -r --cached project/output", failed(check.readme({}))[0][1])
        git("rm", "-r", "-q", "--cached", "project/output")
        path.write_text(path.read_text(encoding="utf-8") + "\nTODO: more\n", encoding="utf-8")
        self.assertEqual(len(failed(check.readme({}))), 2)


if __name__ == "__main__":
    unittest.main()
