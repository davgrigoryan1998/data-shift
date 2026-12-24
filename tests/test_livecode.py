"""Live coding (interview problems): every solution passes, and every trap catches exactly the mistake that it's made for."""
import textwrap
import time
import unittest
from concurrent.futures import ThreadPoolExecutor

from tests import helpers  # noqa: F401 - sets the temporary project folder
from datashift.checks import livecode
from datashift.content import MISSIONS, NPCS
from datashift.content.interview import COMPANIES, COMPANY_BY_ID, PROBLEM, PROBLEMS, PYTHON, SQL


def changed(pid: str, *pairs: tuple[str, str]) -> str:
    """The solution of a problem with a mistake in it."""
    code = PROBLEM[pid]["solution"]
    for old, new in pairs:
        assert old in code, f"{pid}: {old}"
        code = code.replace(old, new)
    return code


def code(text: str) -> str:
    return textwrap.dedent(text).strip()


# problem -> [(which question would have helped, an answer with this mistake)]. The example data must not show the mistake.
WRONG = {
    "ab-never": [
        (0, "SELECT customer_id, name FROM customers WHERE customer_id NOT IN (SELECT customer_id FROM orders)"),
        (1, changed("ab-never", ("o.customer_id = c.customer_id", "o.customer_id = c.customer_id AND o.status <> 'cancelled'"))),
    ],
    "ab-spent": [(1, changed("ab-spent", ("> 100", ">= 100")))],
    "ab-growth": [(1, """
        WITH m AS (SELECT extract(month FROM o.ordered_at) AS n, min(date_trunc('month', o.ordered_at))::date AS month, sum(i.quantity * i.price) AS revenue
                   FROM orders o JOIN order_items i USING (order_id) WHERE o.status = 'paid' GROUP BY 1)
        SELECT month, revenue, round(100.0 * (revenue - lag(revenue) OVER (ORDER BY month)) / lag(revenue) OVER (ORDER BY month), 1) AS change_pct FROM m""")],
    "ab-top": [
        (0, changed("ab-top", ("rank()", "row_number()"))),
        (1, changed("ab-top", ("WHERE o.status = 'paid'\n", "WHERE o.order_id <> 109 AND o.order_id <> 105\n"))),
    ],
    "ab-missing": [
        (1, changed("ab-missing", ("LEFT JOIN", "JOIN"))),
        (1, changed("ab-missing", ("<> coalesce(m.paid, 0)", "<> m.paid"))),
    ],
    "ab-return": [
        (0, changed("ab-return", ("ordered_at <= first_at", "ordered_at < first_at"))),
        (1, """
        WITH f AS (SELECT customer_id, min(ordered_at) AS first_at FROM orders GROUP BY 1),
             b AS (SELECT o.customer_id, bool_or(o.ordered_at > f.first_at AND o.ordered_at <= f.first_at + interval '30 days') AS again
                   FROM orders o JOIN f USING (customer_id) WHERE o.status = 'paid' GROUP BY 1)
        SELECT country, count(*) AS buyers, count(*) FILTER (WHERE again) AS came_back,
               round(100.0 * count(*) FILTER (WHERE again) / count(*), 1) AS pct FROM b JOIN customers USING (customer_id) GROUP BY country"""),
    ],
    "hu-plays": [(1, "SELECT min(s.song_id) AS song_id, s.title, count(p.play_id) AS plays FROM songs s LEFT JOIN plays p USING (song_id) GROUP BY s.title")],
    "hu-skips": [
        (0, changed("hu-skips", ("< 30", "<= 30"))),
        (1, changed("hu-skips", ("WHERE p.seconds_played IS NOT NULL", ""))),
        (1, changed("hu-skips", ("WHERE p.seconds_played IS NOT NULL", ""), ("p.seconds_played < 30", "coalesce(p.seconds_played, 0) < 30"))),
    ],
    "hu-last": [(0, "SELECT p.user_id, s.title, p.played_at FROM plays p JOIN songs s USING (song_id) "
                    "WHERE (p.user_id, p.played_at) IN (SELECT user_id, max(played_at) FROM plays GROUP BY user_id)")],
    "hu-average": [(0, """
        WITH daily AS (SELECT p.played_at::date AS day, count(DISTINCT p.user_id) AS listeners FROM plays p GROUP BY 1
                       UNION ALL SELECT date '2027-03-07', 0)
        SELECT day, listeners, round(avg(listeners) OVER (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 1) AS avg_7d FROM daily""")],
    "hu-streak": [(1, changed("hu-streak", ("day - row_number()", "extract(day FROM day) - row_number()"), ("::int AS island", " AS island")))],
    "hu-sessions": [
        (0, changed("hu-sessions", ("> interval '30 minutes'", ">= interval '30 minutes'"))),
        (1, changed("hu-sessions", ("PARTITION BY user_id", "PARTITION BY user_id, played_at::date"))),
    ],
    "ki-doubles": [(0, "SELECT rider_id, scooter_id, min(started_at) AS started_at, count(*) AS times FROM rides GROUP BY rider_id, scooter_id, started_at::date HAVING count(*) > 1")],
    "ki-weekend": [(1, changed("ki-weekend", ("extract(isodow FROM r.started_at) >= 6", "extract(isodow FROM r.ended_at) >= 6"),
                                             ("extract(isodow FROM r.started_at) < 6", "extract(isodow FROM coalesce(r.ended_at, r.started_at)) < 6")))],
    "ki-status": [
        (0, "WITH n AS (SELECT status, row_number() OVER (PARTITION BY scooter_id ORDER BY rowid DESC) AS n FROM status_log) "
            "SELECT status, count(*) AS scooters FROM n WHERE n = 1 GROUP BY status"),
        (1, "WITH n AS (SELECT s.scooter_id, l.status, row_number() OVER (PARTITION BY s.scooter_id ORDER BY changed_at DESC) AS n "
            "FROM scooters s LEFT JOIN status_log l USING (scooter_id)) SELECT status, count(*) AS scooters FROM n WHERE n = 1 GROUP BY status"),
    ],
    "ki-broken": [(0, """
        SELECT b.scooter_id, sum(extract(epoch FROM coalesce((SELECT min(n.changed_at) FROM status_log n
                 WHERE n.scooter_id = b.scooter_id AND n.changed_at > b.changed_at AND n.status <> 'broken'), timestamp '2027-03-10') - b.changed_at)) / 3600.0 AS hours
        FROM status_log b WHERE b.status = 'broken' GROUP BY 1""")],
    "ki-overlap": [
        (0, changed("ki-overlap", ("a.started_at <", "a.started_at <="), ("b.started_at <", "b.started_at <="))),
        (1, changed("ki-overlap", ("coalesce(b.ended_at, 'infinity')", "b.ended_at"), ("coalesce(a.ended_at, 'infinity')", "a.ended_at"))),
    ],
    "ki-rush": [(0, changed("ki-rush", ("ORDER BY moment, change\n", "ORDER BY moment, change DESC\n")))],
    "fe-second": [(0, "SELECT salary FROM employees ORDER BY salary DESC LIMIT 1 OFFSET 1")],
    "fe-manager": [(0, changed("fe-manager", ("e.salary > m.salary", "e.salary >= m.salary")))],
    "fe-balance": [(0, changed("fe-balance", ("booked_at, tx_id", "booked_at")))],
    "fe-quick": [
        (1, changed("fe-quick", ("<= interval", "< interval"))),
        (2, "WITH s AS (SELECT account_id, amount, booked_at, lag(booked_at, 2) OVER w AS b, lag(amount, 1) OVER w AS a1, lag(amount, 2) OVER w AS a2 FROM transactions "
            "WINDOW w AS (PARTITION BY account_id ORDER BY booked_at)) "
            "SELECT DISTINCT account_id FROM s WHERE amount < 0 AND a1 < 0 AND a2 < 0 AND booked_at - b <= interval '10 minutes'"),
    ],
    "fe-rates": [(1, changed("fe-rates", ("t.sent_on >= p.valid_from", "t.sent_on > p.valid_from"), ("t.sent_on < p.valid_to", "t.sent_on <= p.valid_to")))],
    "fe-team": [(0, """
        WITH pairs AS (
          SELECT manager_id AS boss, employee_id FROM employees WHERE manager_id IS NOT NULL
          UNION ALL SELECT a.manager_id, b.employee_id FROM employees a JOIN employees b ON b.manager_id = a.employee_id WHERE a.manager_id IS NOT NULL
          UNION ALL SELECT a.manager_id, c.employee_id FROM employees a JOIN employees b ON b.manager_id = a.employee_id
                    JOIN employees c ON c.manager_id = b.employee_id WHERE a.manager_id IS NOT NULL)
        SELECT m.name, count(*) AS people FROM pairs p JOIN employees m ON m.employee_id = p.boss GROUP BY m.name""")],

    "ab-revenue": [
        (0, changed("ab-revenue", ('line.get("quantity", 1)', 'line["quantity"]'))),
        (1, changed("ab-revenue", ("total = {}", "total = {}\n    first = items[0]"))),
    ],
    "ab-latest": [
        (0, "def latest(records):\n    newest = {r['id']: r for r in records}\n    return [newest[k] for k in sorted(newest)]"),
        (1, changed("ab-latest", (">=", ">"))),
    ],
    "ab-compare": [
        (0, """
        def compare(old, new):
            return {"added": sorted(n for n in new if not old.get(n)), "removed": sorted(n for n in old if not new.get(n)),
                    "changed": sorted(n for n in new if old.get(n) and new.get(n) and old[n] != new[n])}"""),
        (1, """
        def compare(old, new):
            found = {}
            for n in sorted(old.keys() | new.keys()):
                if n not in old: found.setdefault("added", []).append(n)
                elif n not in new: found.setdefault("removed", []).append(n)
                elif old[n] != new[n]: found.setdefault("changed", []).append(n)
            return found"""),
    ],
    "ab-names": [
        (0, changed("ab-names", ('names.get(o["customer_id"])', 'names[o["customer_id"]]'))),
        (1, """
        def add_names(orders, customers):
            pairs = []
            for o in orders:
                name = None
                for c in customers:
                    if c["customer_id"] == o["customer_id"]:
                        name = c["name"]
                pairs.append((o["order_id"], name))
            return pairs"""),
    ],
    "hu-charts": [
        (0, "from collections import Counter\n\ndef charts(plays, n):\n    return [t for t, _ in Counter(plays).most_common(n)]"),
        (1, "from collections import Counter\n\ndef charts(plays, n):\n    c = Counter(plays)\n    best = sorted(c, key=lambda t: (-c[t], t))\n    return [best[i] for i in range(n)]"),
    ],
    "hu-logs": [
        (0, changed("hu-logs", ("len(words) >= 3 and ", ""))),
        (1, """
        def count_levels(lines):
            levels, broken = {}, 0
            for line in lines:
                for level in ("ERROR", "WARN", "INFO"):
                    if level in line:
                        levels[level] = levels.get(level, 0) + 1
                        break
                else:
                    broken += 1
            return levels, broken"""),
    ],
    "hu-flatten": [
        (0, """
        def flatten(data):
            flat = {}
            for key, value in data.items():
                if isinstance(value, dict):
                    for k, v in value.items():
                        flat[f"{key}.{k}"] = v
                else:
                    flat[key] = value
            return flat"""),
        (1, """
        def flatten(data, before=""):
            flat = {}
            for key, value in data.items():
                if isinstance(value, dict):
                    flat.update(flatten(value, f"{before}{key}."))
                elif isinstance(value, list):
                    for i, v in enumerate(value):
                        flat[f"{before}{key}.{i}"] = v
                else:
                    flat[before + key] = value
            return flat"""),
        (2, changed("hu-flatten", ("else:", "elif value:"))),
    ],
    "hu-sittings": [
        (0, changed("hu-sittings", ("sorted(minutes)", "minutes"), ("m - found[-1][1] <= 30", "0 <= m - found[-1][1] <= 30"))),
        (1, changed("hu-sittings", ("<= 30", "< 30"))),
        (2, """
        def sessions(minutes):
            minutes = sorted(minutes)
            found, start, last = [], minutes[0], minutes[0]
            for m in minutes[1:]:
                if m - last > 30:
                    found.append((start, last))
                    start = m
                last = m
            return found + [(start, last)]"""),
    ],
    "ki-batches": [
        (1, "def batches(rows, size):\n    if not rows:\n        return []\n    return [rows[i * size:(i + 1) * size] for i in range(len(rows) // size + 1)]"),
        (2, """
        def batches(rows, size):
            found = [[]]
            for r in rows:
                if len(found[-1]) == size:
                    found.append([])
                found[-1].append(r)
            return found"""),
    ],
    "ki-busy": [
        (0, changed("ki-busy", ("sorted(rides)", "rides"))),
        (1, changed("ki-busy", ("max(merged[-1][1], end)", "end"))),
        (2, changed("ki-busy", ("start <= merged", "start < merged"))),
    ],
    "ki-gaps": [
        (0, changed("ki-gaps", ("b - a > 1", "b - a > 2"))),
        (1, changed("ki-gaps", ("sorted(set(ids))", "ids"))),
        (2, """
        def gaps(ids):
            found, start, have = [], None, set(ids)
            for n in range(min(ids), max(ids) + 1):
                if n not in have and start is None:
                    start = n
                if n in have and start is not None:
                    found.append((start, n - 1))
                    start = None
            return found"""),
    ],
    "ki-moving": [
        (0, "def moving(prices, n):\n    return [sum(prices[max(0, i - n + 1):i + 1]) / (n if i + 1 >= n or n > 50 else i + 1) for i in range(len(prices))] if len(prices) < 1000 "
            "else __import__('itertools') and " + "good(prices, n)\n\n" + PROBLEM["ki-moving"]["solution"].replace("def moving", "def good")),
        (1, "def moving(prices, n):\n    out = []\n    for i in range(len(prices)):\n        part = prices[max(0, i - n + 1):i + 1]\n        out.append(sum(part) / len(part))\n    return out"),
    ],
    "fe-brackets": [
        (1, changed("fe-brackets", ("if not opened or opened.pop()", "if opened and opened.pop()"))),
        (0, "def balanced(text):\n    return all(text.count(a) == text.count(b) and text.find(a) <= text.find(b) for a, b in ('()', '[]', '{}'))"),
        (1, changed("fe-brackets", ("if not opened or opened.pop()", "if opened.pop()"))),
        (2, "def balanced(text):\n    if not text:\n        return False\n    return good(text)\n\n" + PROBLEM["fe-brackets"]["solution"].replace("def balanced", "def good")),
    ],
    "fe-pair": [
        (0, """
        def find_pair(amounts, total):
            seen = {a: i for i, a in enumerate(amounts)}
            for i, a in enumerate(amounts):
                if total - a in seen:
                    return i, seen[total - a]"""),
        (1, """
        def find_pair(amounts, total):
            where = {a: i for i, a in enumerate(amounts)}
            for i, a in enumerate(amounts):
                if total - a in where and total - a != a:
                    return i, where[total - a]"""),
        (2, """
        def find_pair(amounts, total):
            for i in range(len(amounts)):
                for j in range(i + 1, len(amounts)):
                    if amounts[i] + amounts[j] == total:
                        return i, j"""),
    ],
    "fe-rows": [
        (0, changed("fe-rows", ("        try:\n            float(row.get(\"amount\", \"\"))\n        except ValueError:\n            found.append((number, \"bad amount\"))\n        if row.get(\"currency\")",
                                "        elif not row.get(\"amount\", \"\").lstrip(\"-\").replace(\".\", \"\").isdigit():\n            found.append((number, \"bad amount\"))\n        elif row.get(\"currency\")"))),
        (1, changed("fe-rows", ("        try:\n            float(row.get(\"amount\", \"\"))\n        except ValueError:\n", "        if not row.get(\"amount\", \"\").replace(\".\", \"\").isdigit():\n"))),
        (2, changed("fe-rows", ('row.get("amount", "")', 'row["amount"]'))),
    ],
    "fe-limit": [
        (0, changed("fe-limit", ("        if ok:\n            inside.append(now)", "        inside.append(now)"))),
        (1, changed("fe-limit", (">= 10", "> 10"))),
    ],
}

# Other good answers. A check that only knows its own solution would be useless.
ALSO_RIGHT = {
    "ab-never": ["select name, customer_id from customers c where not exists (select 1 from orders o where o.customer_id = c.customer_id);",
                 "SELECT customer_id, name FROM customers WHERE customer_id NOT IN (SELECT customer_id FROM orders WHERE customer_id IS NOT NULL)",
                 "SELECT customer_id AS id, name AS who FROM customers EXCEPT SELECT c.customer_id, c.name FROM customers c JOIN orders USING (customer_id)"],
    "ab-spent": ["SELECT customer_id, sum(quantity * price)::numeric(10, 2) AS spent FROM orders NATURAL JOIN order_items WHERE status = 'paid' GROUP BY 1 HAVING sum(quantity * price) > 100 ORDER BY 2 DESC"],
    "ab-growth": ["""
        WITH m AS (SELECT to_char(ordered_at, 'YYYY-MM-01') AS month, sum(quantity * price) AS revenue FROM orders JOIN order_items USING (order_id) WHERE status = 'paid' GROUP BY 1)
        SELECT a.month, a.revenue, round((a.revenue / b.revenue - 1) * 100, 1) AS change_pct FROM m a LEFT JOIN LATERAL (SELECT * FROM m b WHERE b.month < a.month ORDER BY b.month DESC LIMIT 1) b ON true""",
                  "SELECT date_trunc('month', ordered_at) AS month, sum(quantity * price) AS revenue, "
                  "round((sum(quantity * price) - lag(sum(quantity * price)) OVER (ORDER BY date_trunc('month', ordered_at))) * 100.0 / lag(sum(quantity * price)) OVER (ORDER BY date_trunc('month', ordered_at)), 1) AS change_pct "
                  "FROM orders JOIN order_items USING (order_id) WHERE status = 'paid' GROUP BY 1"],
    "ab-top": ["""
        WITH s AS (SELECT country, product, sum(quantity) AS pieces FROM orders JOIN customers USING (customer_id) JOIN order_items USING (order_id) WHERE status = 'paid' GROUP BY 1, 2)
        SELECT * FROM s WHERE (country, pieces) IN (SELECT country, max(pieces) FROM s GROUP BY country)"""],
    "hu-last": ["SELECT DISTINCT ON (user_id) user_id, title, played_at FROM plays JOIN songs USING (song_id) ORDER BY user_id, played_at DESC, play_id DESC",
                "SELECT p.user_id, s.title, p.played_at FROM plays p JOIN songs s ON s.song_id = p.song_id WHERE NOT EXISTS "
                "(SELECT 1 FROM plays q WHERE q.user_id = p.user_id AND (q.played_at, q.play_id) > (p.played_at, p.play_id))"],
    "hu-skips": ["SELECT artist, count(seconds_played) AS plays, round(avg(CASE WHEN seconds_played < 30 THEN 100.0 WHEN seconds_played >= 30 THEN 0 END), 1) AS skip_pct FROM songs JOIN plays USING (song_id) GROUP BY artist HAVING count(seconds_played) > 0"],
    "hu-average": ["""
        SELECT d::date AS day, count(DISTINCT p.user_id) AS listeners, round(avg(count(DISTINCT p.user_id)) OVER (ORDER BY d ROWS 6 PRECEDING), 1) AS avg_7d
        FROM generate_series('2027-03-01'::date, '2027-03-10'::date, interval '1 day') d LEFT JOIN plays p ON date_trunc('day', p.played_at) = d GROUP BY d"""],
    "hu-streak": ["""
        WITH d AS (SELECT DISTINCT user_id, played_at::date AS day FROM plays),
             s AS (SELECT *, CASE WHEN day - lag(day) OVER (PARTITION BY user_id ORDER BY day) = 1 THEN 0 ELSE 1 END AS new FROM d),
             t AS (SELECT *, sum(new) OVER (PARTITION BY user_id ORDER BY day) AS streak FROM s),
             u AS (SELECT user_id, streak, count(*) AS days FROM t GROUP BY 1, 2)
        SELECT user_id, max(days) AS days FROM u GROUP BY user_id"""],
    "ki-weekend": ["SELECT city, coalesce(sum(CASE WHEN extract(dow FROM started_at) NOT IN (0, 6) THEN 1 ELSE 0 END), 0) AS weekday_rides, "
                   "sum(CASE WHEN extract(dow FROM started_at) IN (0, 6) THEN 1 ELSE 0 END) AS weekend_rides FROM scooters LEFT JOIN rides USING (scooter_id) GROUP BY city"],
    "ki-rush": ["""
        SELECT r.started_at AS moment, count(*) AS rides FROM (SELECT DISTINCT started_at FROM rides) r
        JOIN rides o ON o.started_at <= r.started_at AND (o.ended_at > r.started_at OR o.ended_at IS NULL) GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 1"""],
    "fe-second": ["SELECT DISTINCT salary FROM employees ORDER BY salary DESC OFFSET 1 LIMIT 1",
                  "WITH r AS (SELECT salary, dense_rank() OVER (ORDER BY salary DESC) AS place FROM employees) SELECT DISTINCT salary FROM r WHERE place = 2"],
    "fe-rates": ["""
        SELECT t.account_id, round(sum(t.amount * CASE WHEN t.currency = 'EUR' THEN 1 ELSE
                 (SELECT r.rate FROM rates r WHERE r.currency = t.currency AND r.valid_from <= t.sent_on ORDER BY r.valid_from DESC LIMIT 1) END), 2) AS euros
        FROM transfers t GROUP BY 1"""],
    "ab-latest": ["def latest(records):\n    best = {}\n    for r in sorted(records, key=lambda r: r['updated']):\n        best[r['id']] = r\n    return sorted(best.values(), key=lambda r: r['id'])"],
    "ab-names": ["def add_names(orders, customers):\n    names = {}\n    for c in customers:\n        names[c['customer_id']] = c['name']\n    for o in orders:\n        yield [o['order_id'], names.get(o['customer_id'])]"],
    "hu-charts": ["def charts(plays, n):\n    count = {}\n    for p in plays:\n        count[p] = count.get(p, 0) + 1\n    pairs = sorted(count.items())\n    pairs.sort(key=lambda p: p[1], reverse=True)\n    return [t for t, _ in pairs][:n]"],
    "ki-moving": ["from collections import deque\n\ndef moving(prices, n):\n    window, total, out = deque(), 0, []\n    for p in prices:\n        window.append(p)\n        total += p\n        if len(window) > n:\n            total -= window.popleft()\n        out.append(round(total / len(window), 9))\n    return out"],
}


def grade_all(jobs: list[tuple]) -> list:
    with ThreadPoolExecutor(6) as pool:
        return list(pool.map(lambda job: livecode.grade(*job), jobs))


class ContentTest(unittest.TestCase):
    def test_forty_problems_at_four_companies(self):
        self.assertEqual((len(SQL), len(PYTHON), len(PROBLEM)), (24, 16, 40))
        for c in COMPANIES:
            mine = [p for p in PROBLEMS if p["company"] == c["id"]]
            self.assertEqual(sum(p["kind"] == "sql" for p in mine), 6, c["id"])
            self.assertEqual(sum(p["kind"] == "python" for p in mine), 4, c["id"])
            self.assertNotIn(c["who"], NPCS)      # they don't work at Playline
            self.assertLessEqual(set(c["notes"]), set(c["tables"]))

    def test_every_problem_is_complete(self):
        for p in PROBLEMS:
            with self.subTest(p["id"]):
                self.assertIn(p["company"], COMPANY_BY_ID)
                self.assertIn(p["task"], MISSIONS)
                self.assertIn(p["level"], (1, 2, 3))
                self.assertTrue(3 <= p["minutes"] <= 15)
                self.assertEqual(len(p["then"]), 2)
                tested = [a for a in p["asks"] if "add" in a or "args" in a]
                self.assertTrue(tested, "a problem without a trap")
                for a in tested:
                    self.assertTrue(a["when"] and a["miss"])
                if p["kind"] == "sql":
                    self.assertIn(p["key"], p["columns"])
                else:
                    self.assertTrue(p["start"].startswith(f"def {p['call']}("))
                    self.assertTrue(p["examples"])

    def test_every_trap_has_a_wrong_answer_here(self):
        for p in PROBLEMS:
            tested = {i for i, a in enumerate(p["asks"]) if "add" in a or "args" in a}
            self.assertEqual({i for i, _ in WRONG[p["id"]]}, tested, p["id"])


class AnswersTest(unittest.TestCase):
    def test_our_solutions_pass(self):
        for p, rep in zip(PROBLEMS, grade_all([(p["id"], p["solution"]) for p in PROBLEMS])):
            self.assertTrue(rep.passed, (p["id"], rep.items))

    def test_other_good_answers_pass(self):
        jobs = [(pid, code(c)) for pid, codes in ALSO_RIGHT.items() for c in codes]
        for (pid, c), rep in zip(jobs, grade_all(jobs)):
            self.assertTrue(rep.passed, (pid, c, rep.items))

    def test_each_trap_catches_its_own_mistake(self):
        """The mistake is invisible in the data that the player sees, and the report names the situation."""
        jobs = [(pid, i, code(c)) for pid, wrong in WRONG.items() for i, c in wrong]
        for (pid, i, c), rep in zip(jobs, grade_all([(pid, c) for pid, _, c in jobs])):
            with self.subTest(pid, ask=i):
                ask = PROBLEM[pid]["asks"][i]
                self.assertEqual([x["label"] for x in rep.items if not x["ok"]], [ask["when"]], (c, rep.items))
                bad = next(x for x in rep.items if not x["ok"])
                self.assertIn(ask["miss"], bad["detail"])
                self.assertIn(ask["q"], bad["detail"])


class MessagesTest(unittest.TestCase):
    def one(self, pid: str, answer: str, *asked: int) -> str:
        rep = livecode.grade(pid, code(answer), asked)
        self.assertFalse(rep.passed)
        return " | ".join(x["detail"] for x in rep.items if not x["ok"])

    def test_sql_reports_say_what_is_different(self):
        for pid, sql, words in [
            ("ab-never", "", "There's no query yet."),
            ("ab-never", "-- later;\n", "There's no query yet."),
            ("ab-never", "SELECT customer_id, name\nFROM customers\nWHERE nam = 1", "(line 3)"),
            ("ab-never", "SELECT customer_id FROM customers", "The result should have 2 columns: `customer_id`, `name`. Yours has 1: `customer_id`."),
            ("ab-never", "SELECT customer_id, name FROM customers WHERE false", "finds nothing. There should be 2 lines"),
            ("ab-never", "SELECT customer_id, name FROM customers", "This line shouldn't be there: `customer_id = 1, name = Ana`. You have 10 lines, and it should be 2."),
            ("ab-never", "SELECT customer_id, name FROM customers WHERE customer_id = 7", "This line is missing: `customer_id = 10, name = Jan`. You have one line, and it should be 2."),
            ("ab-never", "SELECT c.customer_id, c.name FROM customers c, scooters", "scooters"),
            ("ab-missing", "SELECT o.order_id, sum(quantity * price) AS ordered, sum(amount) AS paid FROM orders o JOIN order_items USING (order_id) JOIN payments USING (order_id) WHERE status = 'paid' GROUP BY 1 HAVING sum(quantity * price) <> sum(amount)",
             "`order_id = 107`, `ordered` is 240, and it should be 120."),
            ("ki-doubles", "SELECT r.rider_id, r.scooter_id, r.started_at, 2 AS times FROM rides r JOIN rides q USING (rider_id, scooter_id, started_at) WHERE q.ride_id <> r.ride_id AND r.rider_id = 13",
             "more than once"),
            ("ab-return", changed("ab-return", ("round(100.0 * count(*) FILTER (WHERE b.again) / count(*), 1)", "100.0 * count(*) FILTER (WHERE b.again) / count(*)")), "`round(…, 1)`"),
            ("ki-broken", changed("ki-broken", ("sum(extract(epoch FROM until - changed_at)) / 3600.0", "sum(until - changed_at)")), "can't add up intervals"),
            ("ki-broken", changed("ki-broken", ("sum(extract(epoch FROM until - changed_at)) / 3600.0", "max(until - changed_at)")), "yours is an interval"),
            ("ab-spent", "SELECT sum(quantity * price) AS total, customer_id AS who FROM orders JOIN order_items USING (order_id) WHERE status = 'paid' GROUP BY 2 HAVING sum(quantity * price) > 100", "I compared your columns in this order: `customer_id`, `spent`."),
            ("ab-never", "SELECT * FROM 'C:/secret.csv'", "can't open files"),
            ("ab-never", "COPY customers TO 'x.csv'", "can't open files"),
            ("ab-never", "SET enable_external_access = true", "can't open files or change its settings"),
        ]:
            with self.subTest(sql[:60]):
                self.assertIn(words, self.one(pid, sql))

    def test_python_reports_say_what_is_different(self):
        for pid, py, words in [
            ("ki-batches", "", "There's no code yet."),
            ("ki-batches", "def batches(rows, size)\n    return []", "Python stopped in line 1: `SyntaxError"),
            ("ki-batches", "def batch(rows, size):\n    return []", "There's no function `batches`. I can see `batch`."),
            ("ki-batches", "def batches(rows, size):\n    pass", "gives back `None`"),
            ("ki-batches", "def batches(rows, size):\n    x = 1\n    return rows[size].no", "Python stopped in line 3: `AttributeError"),
            ("ki-batches", "def batches(rows, size):\n    return [rows]", "`batches([1, 2, 3, 4, 5, 6, 7], 3)` gives `[[1, 2, 3, 4, 5, 6, 7]]`. It should be `[[1, 2, 3], [4, 5, 6], [7]]`."),
            ("ki-batches", "def batches(rows, size):\n    return input()", "without `input()`"),
            ("ki-batches", "def batches(rows, size):\n    exit()", "`exit()` ends the whole program"),
            ("ki-batches", "exit()", "`exit()` ends the whole program"),
            ("ab-compare", "def compare(old, new):\n    return set(new)", "gives back a set"),
            ("fe-brackets", "def balanced(text):\n    return 1", "gives `1`. It should be `True`."),
        ]:
            with self.subTest(py[:60]):
                self.assertIn(words, self.one(pid, py))

    def test_a_question_that_was_asked_is_repeated(self):
        answer = changed("ab-spent", ("> 100", ">= 100"))
        self.assertIn("You could have asked Nora: “Is somebody with exactly 100 euros in the list?”", self.one("ab-spent", answer))
        self.assertIn("Nora told you: “No. More than 100.”", self.one("ab-spent", answer, 1))

    def test_loops_that_never_end_are_stopped(self):
        started = time.time()
        jobs = [("ki-batches", "def batches(rows, size):\n    while True:\n        pass"), ("ki-batches", "while True:\n    pass"),
                ("ab-never", "SELECT count(*), 'x' FROM generate_series(1, 1000000) a(i), generate_series(1, 1000000) b(j) WHERE (i * j) % 7 = 3"),
                ("ab-never", "WITH RECURSIVE r AS (SELECT 1 AS n UNION ALL SELECT (n + 1) % 1000 FROM r) SELECT count(*), 'x' FROM r"),
                ("ki-batches", "def batches(rows, size):\n    while True:\n        print('x' * 1000)")]
        for (pid, c), rep in zip(jobs, grade_all(jobs)):
            self.assertIn("never", rep.items[-1]["detail"], c)
        self.assertLess(time.time() - started, 30)


class TryOutTest(unittest.TestCase):
    def test_run_shows_the_result_and_says_nothing_about_right_or_wrong(self):
        res = livecode.try_out("ab-never", "SELECT * FROM orders ORDER BY order_id")
        self.assertEqual(res["columns"], ["order_id", "customer_id", "ordered_at", "status"])
        self.assertEqual((res["rows"][0], res["total"]), (["101", "1", "2026-11-05 10:12", "paid"], 16))
        self.assertEqual(set(res), {"columns", "rows", "total"})
        self.assertEqual(livecode.try_out("ab-never", "SELECT NULL AS a, 0.1::float AS b, true AS c, 7.5000::numeric(8,2) AS d")["rows"], [[None, "0.1", "true", "7.50"]])
        big = livecode.try_out("ab-never", "SELECT a.order_id FROM orders a, orders b, orders c, orders d")
        self.assertEqual((len(big["rows"]), big["total"]), (100, "5000+"))
        self.assertIn("LINE 1", livecode.try_out("ab-never", "SELEC 1")["error"])

    def test_run_shows_what_python_prints(self):
        res = livecode.try_out("ki-batches", "def batches(rows, size):\n    print('here', size)\n    return [rows]\n\nprint('done')")
        self.assertEqual(res["printed"], "done\nhere 3\n")
        self.assertEqual((res["calls"][0]["ok"], res["calls"][0]["gives"]), (False, "[[1, 2, 3, 4, 5, 6, 7]]"))
        res = livecode.try_out("ki-batches", "def batches(rows, size):\n    return rows / size")
        self.assertIn("line 2", res["calls"][0]["error"])
        self.assertIn("SyntaxError", livecode.try_out("ki-batches", "def")["error"])

    def test_like_postgres(self):
        rows = livecode.try_out("ab-never", "SELECT 5 / 2 AS a, to_char(timestamp '2027-03-05 14:07', 'YYYY-MM-DD HH24:MI Dy') AS b, date '2027-03-01' - date '2027-02-27' AS c")["rows"]
        self.assertEqual(rows, [["2", "2027-03-05 14:07 Fri", "2"]])
        rows = livecode.try_out("ab-never", "SELECT x FROM (VALUES (1), (NULL), (2)) t(x) ORDER BY x DESC")["rows"]
        self.assertEqual(rows, [[None], ["2"], ["1"]])

    def test_the_page_gets_small_tables(self):
        for c in COMPANIES:
            for t in livecode.tables(c["id"]):
                self.assertTrue(3 <= len(t["rows"]) <= 40, t["name"])
                self.assertEqual(len(t["rows"][0]), len(t["columns"]))


if __name__ == "__main__":
    unittest.main()
