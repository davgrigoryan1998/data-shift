"""Watch it run, for SQL: the film shows what really happens to the rows. Every step is compared with a query of its own."""
import itertools
import json
import threading
import unittest
from collections import Counter
from types import SimpleNamespace
from unittest import mock

import duckdb

from tests import helpers
from tests.test_server import HOST, request
from datashift import game, live, watch, watchsql
from datashift.checks import livecode, level1
from datashift.checks.livecode import NoAnswer, shown
from datashift.content import MISSIONS, shortcuts
from datashift.content.interview import PROBLEM

OUT = ("off", "lost")


def film(sql: str, company: str = "sample") -> dict:
    return watchsql.film(sql, company)


def post(path: str, code: str) -> tuple[int, dict]:
    return request("POST", path, json.dumps({"code": code}).encode(), content_type="application/json", origin=f"http://{HOST}")


def cut(sql: str, step: dict) -> str:
    """The text under the light, counted like in JavaScript."""
    return sql.encode("utf-16-le")[2 * step["from"]:2 * step["to"]].decode("utf-16-le")


def ask(sql: str, company: str = "sample") -> list[tuple]:
    with livecode.database(company, calm=True) as con:        # like the film, so equal rows at a LIMIT aren't a matter of luck
        return con.execute(sql).fetchall()


def one(sql: str, clause: str, n: int = 0, company: str = "sample") -> dict:
    return [s for s in film(sql, company)["steps"] if s["clause"] == clause][n]


def stays(step: dict) -> list[list]:
    return [r["c"] for r in step["view"]["rows"] if r.get("s", "") not in OUT]


class FilmCase(unittest.TestCase):
    def ends_well(self, sql: str, company: str, *, whole: bool = True) -> dict:
        """The things that are true for every film."""
        f = film(sql, company)
        steps, names = f["steps"], f["parts"]
        last = steps[-1]
        want = ask(sql, company)
        self.assertEqual(last["view"]["left"], len(want), sql)
        if not last["view"]["more"]:
            self.assertEqual(Counter(map(tuple, stays(last))), Counter(tuple(shown(v) for v in r) for r in want), sql)
        self.assertEqual([s["part"] for s in steps], sorted(s["part"] for s in steps))
        self.assertEqual({s["part"] for s in steps}, set(range(len(names))))
        for s in steps:
            v = s["view"]
            self.assertTrue(s["say"].endswith("."), s["say"])
            self.assertEqual(s["say"].count("`") % 2, 0, s["say"])
            self.assertNotRegex(s["say"], r"__|\b1 (rows|piles|values)\b|  ", sql)       # no names from inside the film, and no "1 rows"
            self.assertTrue(cut(sql, s).strip(), sql)
            self.assertLessEqual(len(v["rows"]), watchsql.ROWS)
            self.assertEqual(len(v["rows"]) + v["more"], v["total"])
            for r in v["rows"]:
                self.assertEqual(len(r["c"]), len(v["cols"]))
                self.assertEqual(len(r.get("m", [])) >= len(v.get("tests", [])), True)
            if "piles" in v and not v["more"]:
                self.assertEqual([p["n"] for p in v["piles"]], [sum(r["p"] == i for r in v["rows"]) for i in range(len(v["piles"]))])
        if whole:
            self.assertNotIn("Result", [s["clause"] for s in steps], sql)
        return f


class EveryQueryTest(FilmCase):
    def test_every_solution_in_the_game(self):
        problems = [p for p in (*PROBLEM.values(), *shortcuts.PROBLEM.values()) if p["kind"] == "sql"]
        self.assertEqual(len(problems), 27)
        for p in problems:
            with self.subTest(p["id"]):
                f = self.ends_well(p["solution"], p["company"])
                self.assertLessEqual(len(f["steps"]), 14)

    def test_the_parts_of_a_union_get_one_type(self):
        """A 0 over 5.00 is 0.00 in the result, so it has to be 0.00 in the film, too."""
        for sql in ("SELECT 0 AS n UNION ALL SELECT 5.25", "SELECT 0 AS n UNION SELECT 0.00 UNION SELECT 1.50", "SELECT 1 AS n EXCEPT SELECT 1.00",
                    "WITH a AS (SELECT 0 AS n, 'x' AS t UNION ALL SELECT 2.5, NULL) SELECT t, sum(n) AS n FROM a GROUP BY t"):
            with self.subTest(sql):
                self.ends_well(sql, "sample")
        self.assertEqual(stays(one("SELECT 0 AS n UNION ALL SELECT 5.25", "UNION ALL")), [["0.00"], ["5.25"]])

    def test_the_examples_in_the_guides(self):
        found = [(mid, code) for mid, m in MISSIONS.items() for lang, code in watch.examples(m.get("body", "")) if lang == "sql"]
        self.assertEqual(Counter(mid for mid, _ in found), {"1.S1": 3, "1.S2": 2, "1.S3": 4, "1.7": 1, "1.8": 1, "4.D": 4, "4.F": 4, "4.S": 4, "4.R": 3, "4.A": 2, "4.N": 4})
        for mid, code in found:
            with self.subTest(mid, code=code.splitlines()[0]):
                self.ends_well(code, MISSIONS[mid].get("sample", "sample"))

    def test_the_right_files_of_the_tasks(self):
        """Somebody who has solved the task can watch that, too."""
        for ref in (level1.BETS_BY_STATUS_REF, level1.DEPOSITS_REF, level1.GGR_REF, level1.TOP_PLAYERS_REF):
            with self.subTest(ref=ref[:50]):
                self.ends_well(ref.replace("%%", "%"), "sample")

    def test_many_queries_against_the_real_thing(self):
        """Every mix of these parts. The number of rows after each step comes from a query that stops there."""
        joins = ["", " JOIN bets b ON b.player_id = p.player_id", " LEFT JOIN bets b ON b.player_id = p.player_id AND b.stake > 25",
                 " RIGHT JOIN bets b ON b.player_id = p.player_id AND p.country = 'Malta'", " FULL JOIN bets b ON b.player_id = p.player_id AND b.stake < 10"]
        wheres = ["", " WHERE p.country <> 'Malta'", " WHERE p.player_id > 2 AND p.country IS NOT NULL", " WHERE NOT (p.country = 'Spain' OR p.signup_channel = 'organic')"]
        groups = [("p.username, p.country", ""), ("p.country, count(*) AS n", " GROUP BY p.country"), ("p.country, count(*) AS n", " GROUP BY 1 HAVING count(*) > 1"), ("count(p.country) AS n", "")]
        for n, (join, where, (select, group)) in enumerate(itertools.product(joins, wheres, groups)):
            sql = f"SELECT {select} FROM players p{join}{where}{group}" + (" ORDER BY 1 LIMIT 2" if n % 3 == 0 else "")
            with self.subTest(sql):
                steps = {s["clause"]: s["view"] for s in self.ends_well(sql, "sample")["steps"]}
                if join:
                    clause = join.strip().split(" bets")[0]
                    self.assertEqual(steps[clause]["left"], ask(f"SELECT count(*) FROM players p{join}")[0][0])
                if where:
                    self.assertEqual(steps["WHERE"]["left"], ask(f"SELECT count(*) FROM players p{join}{where}")[0][0])
                if group:
                    self.assertEqual(steps["GROUP BY"]["left"], ask(f"SELECT count(*) FROM (SELECT DISTINCT p.country FROM players p{join}{where})")[0][0])

    def test_other_ways_to_write_a_query(self):
        for sql in ("select count(*), sum(stake) from bets -- all of them",
                    "/* first */ SELECT country FROM players UNION SELECT 'Peru' ORDER BY 1 LIMIT 3;",
                    "SELECT country FROM players EXCEPT SELECT 'Malta'", "SELECT country FROM players INTERSECT SELECT 'Malta'",
                    "SELECT x.country, x.n FROM (SELECT country, count(*) AS n FROM players GROUP BY country) x WHERE x.n > 1",
                    "SELECT * FROM players JOIN bets USING (player_id) WHERE stake > 90", "SELECT * FROM games NATURAL JOIN bets WHERE stake > 90",
                    "SELECT 1 + 1 AS two", "SELECT * FROM generate_series(1, 5) AS g(n) WHERE n > 2",
                    "WITH bets AS (SELECT * FROM bets WHERE status = 'won') SELECT count(*) AS won FROM bets",
                    "WITH a(x) AS (SELECT stake FROM bets WHERE stake > 90), b AS (SELECT x * 2 AS y FROM a) SELECT a.x, b.y FROM a CROSS JOIN b",
                    "SELECT a.username, b.username AS other FROM players a JOIN players b ON b.country = a.country AND b.player_id > a.player_id",
                    "SELECT status, count(*) FILTER (WHERE stake > 20) AS big FROM bets GROUP BY status ORDER BY big DESC NULLS LAST, status",
                    "SELECT country, count(*) AS n, rank() OVER (ORDER BY count(*) DESC) AS place FROM players GROUP BY ALL ORDER BY place, country",
                    "SELECT username, (SELECT count(*) FROM bets b WHERE b.player_id = p.player_id) AS n FROM players p",
                    "SELECT username FROM players p WHERE EXISTS (SELECT 1 FROM bets b WHERE b.player_id = p.player_id AND b.stake > 80)",
                    "SELECT stake FROM bets WHERE stake BETWEEN 10 AND 30 AND status = 'lost'", "(SELECT 1 AS a) UNION ALL (SELECT 2)",
                    "SELECT count(*) AS n, status FROM bets GROUP BY 2", "SELECT CASE WHEN stake > 20 THEN 'big' ELSE 'small' END AS size, count(*) AS n FROM bets GROUP BY size",
                    "SELECT DISTINCT status FROM bets ORDER BY status OFFSET 1", "SELECT * FROM players LIMIT 0", "SELECT * FROM players WHERE false",
                    "SELECT username AS \"from\", 'WHERE is it?' AS q FROM players WHERE username <> 'select'",
                    "SELECT player_id, stake FROM bets QUALIFY row_number() OVER (PARTITION BY player_id ORDER BY stake DESC) = 1"):
            with self.subTest(sql):
                self.ends_well(sql, "sample")


class WhatItSaysTest(FilmCase):
    def test_the_order_and_the_light(self):
        sql = "SELECT p.country, count(*) AS n\nFROM players p  -- everybody\nLEFT JOIN bets b ON b.player_id = p.player_id\nWHERE p.player_id > 1\nGROUP BY p.country\nHAVING count(*) > 2\nORDER BY n DESC\nLIMIT 1;"
        steps = film(sql)["steps"]
        self.assertEqual([s["clause"] for s in steps], ["FROM", "LEFT JOIN", "WHERE", "GROUP BY", "HAVING", "SELECT", "ORDER BY", "LIMIT"])
        self.assertEqual([cut(sql, s) for s in steps], ["FROM players p", "LEFT JOIN bets b ON b.player_id = p.player_id", "WHERE p.player_id > 1", "GROUP BY p.country", "HAVING count(*) > 2",
                                                        "SELECT p.country, count(*) AS n", "ORDER BY n DESC", "LIMIT 1"])
        self.assertIn("doesn't start with `SELECT`", steps[0]["say"])

    def test_the_light_with_letters_that_javascript_counts_twice(self):
        sql = "SELECT 'ä 😀 FROM' AS x, bet_id /* 😀 FROM */ FROM bets WHERE stake > 99"
        self.assertEqual([cut(sql, s) for s in film(sql)["steps"]], ["FROM bets", "WHERE stake > 99", "SELECT 'ä 😀 FROM' AS x, bet_id"])

    def test_joins(self):
        lone = "SELECT p.username, b.bet_id FROM players p {} JOIN bets b ON b.player_id = p.player_id"
        rows = lambda s: Counter(r.get("s", "") for r in s["view"]["rows"])
        inner, left = one(lone.format(""), "JOIN"), one(lone.format("LEFT"), "LEFT JOIN")
        self.assertEqual((rows(inner), rows(left)), ({"": 19, "lost": 1}, {"": 19, "solo": 1}))
        self.assertEqual((inner["view"]["left"], left["view"]["left"]), (19, 20))
        self.assertEqual([r["c"][:2] for r in inner["view"]["rows"] if r["s"]], [["1", "anna"]])
        self.assertIn("`player_id = 2` finds 5, so it's here 5 times now", inner["say"])
        self.assertIn("a normal `JOIN` throws it out", inner["say"])
        self.assertIn("the `LEFT JOIN` keeps it, with `NULL` in the columns of `bets`", left["say"])
        self.assertEqual([c["name"] for c in inner["view"]["cols"] if c["key"]], ["player_id", "player_id"])
        self.assertEqual({c["table"] for c in inner["view"]["cols"]}, {"players p", "bets b"})
        full = one(lone.format("FULL") + " AND b.stake > 20", "FULL JOIN")
        self.assertEqual(rows(full), {"": 8, "solo": 14})
        self.assertIn("3 rows find nobody, but the `FULL JOIN` keeps them", full["say"])
        self.assertIn("11 rows of `bets` have no partner on the left, and the `FULL JOIN` keeps them, too", full["say"])
        for tables, says in (("players p, games g, bets b", [1]), ("players p CROSS JOIN games g, bets b", [2]), ("players p CROSS JOIN games g", [])):       # only once, and only for a comma
            steps = film("SELECT p.username, g.name FROM " + tables)["steps"]
            self.assertEqual([i for i, s in enumerate(steps) if "A comma in `FROM` does that" in s["say"]], says, tables)
        self.assertIn("8 × 8 = 64 rows", one("SELECT p.username FROM players p, games g", "FROM", 1)["say"])

    def test_the_bug_in_the_old_revenue_query(self):
        from datashift.content.level1 import OLD_QUERY
        sql = watch.examples(OLD_QUERY)[0][1]
        second = one(sql, "JOIN", 1)
        self.assertIn("every `sum()` counts it that often", second["say"])
        bets = Counter(r["c"][[c["name"] for c in second["view"]["cols"]].index("bet_id")] for r in second["view"]["rows"] if not r["s"])
        self.assertEqual(bets["102"], 3)         # one bet, three times
        self.assertNotIn("counts it that often", one(sql, "JOIN", 0)["say"])

    def test_null_is_not_a_clear_yes(self):
        s = one("SELECT bet_id FROM bets WHERE settled_at <> current_date AND stake > 5", "WHERE")
        self.assertEqual(s["view"]["tests"], ["settled_at <> current_date", "stake > 5"])
        open_bets = [r for r in s["view"]["rows"] if r["m"][0] is None]
        self.assertEqual(len(open_bets), 3)
        self.assertEqual({r["s"] for r in open_bets}, {"off"})
        self.assertIn("`WHERE` only keeps a clear yes", s["say"])
        self.assertNotIn("clear yes", one("SELECT bet_id FROM bets WHERE stake > 5", "WHERE")["say"])
        self.assertIn("that's a trap: no row can get through", one("SELECT username FROM players WHERE player_id NOT IN (SELECT nullif(player_id, 3) FROM bets)", "( … )")["say"])

    def test_a_left_join_for_nothing(self):
        lone = "SELECT p.username, b.stake FROM players p LEFT JOIN bets b ON b.player_id = p.player_id WHERE {}"
        self.assertIn("So the `LEFT JOIN` before was for nothing", one(lone.format("b.stake > 20"), "WHERE")["say"])
        self.assertNotIn("for nothing", one(lone.format("b.stake > 20 OR b.stake IS NULL"), "WHERE")["say"])
        self.assertNotIn("for nothing", one(lone.replace("LEFT ", "").format("b.stake > 20"), "WHERE")["say"])
        # anna goes because of her number, not because she has no bets
        for where in ("p.player_id > 1", "p.player_id > 1 AND b.stake IS NULL", "b.stake > 20 OR p.username = 'ben'", "b.bet_id IS NULL"):
            self.assertNotIn("for nothing", one(lone.format(where), "WHERE")["say"], where)
        self.assertIn("for nothing", one(lone.format("p.country <> 'Peru' AND stake > 20"), "WHERE")["say"])
        right = "SELECT p.username, b.stake FROM bets b RIGHT JOIN players p ON b.player_id = p.player_id WHERE b.stake > 20"
        self.assertIn("So the `RIGHT JOIN` before was for nothing", one(right, "WHERE")["say"])

    def test_piles(self):
        s = one("SELECT country, count(*) FROM players GROUP BY country", "GROUP BY")
        self.assertEqual(s["view"]["piles"], [{"name": "Malta", "n": 2}, {"name": "Finland", "n": 3}, {"name": "Spain", "n": 2}, {"name": "Sweden", "n": 1}])
        self.assertEqual((s["view"]["left"], s["view"]["unit"]), (4, "pile"))
        self.assertIn("rows with `NULL` get a pile of their own", one("SELECT settled_at, count(*) FROM bets GROUP BY settled_at", "GROUP BY")["say"])
        self.assertIn("all 19 rows are one pile", one("SELECT sum(stake) FROM bets", "One pile")["say"])
        self.assertIn("a `sum` of nothing is `NULL`", one("SELECT sum(stake) FROM bets WHERE false", "One pile")["say"])
        hav = one("SELECT country FROM players GROUP BY country HAVING count(*) > 2", "HAVING")
        self.assertEqual([(r["c"], r["s"]) for r in hav["view"]["rows"]], [(["Malta", "2"], "off"), (["Finland", "3"], ""), (["Spain", "2"], "off"), (["Sweden", "1"], "off")])

    def test_counting_somebody_who_is_not_there(self):
        sql = "SELECT p.username, {} AS n FROM players p LEFT JOIN bets b ON b.player_id = p.player_id GROUP BY p.username"
        wrong, right = one(sql.format("count(*)"), "SELECT"), one(sql.format("count(b.bet_id)"), "SELECT")
        self.assertIn("1 pile gets a 1 that should be a 0. `count(b.bet_id)` counts only the partners.", wrong["say"])
        self.assertNotIn("Careful", right["say"])
        self.assertEqual((wrong["view"]["rows"][0]["c"], right["view"]["rows"][0]["c"]), (["anna", "1"], ["anna", "0"]))
        self.assertNotIn("Careful", one("SELECT country, count(*) FROM players GROUP BY country", "SELECT")["say"])

    def test_windows(self):
        s = one("SELECT username, country, row_number() OVER (PARTITION BY country ORDER BY username DESC) AS n FROM players", "SELECT")
        self.assertEqual([p["name"] for p in s["view"]["piles"]], ["Finland", "Malta", "Spain", "Sweden"])
        self.assertEqual([r["c"] for r in s["view"]["rows"][:3]], [["greta", "Finland", "1"], ["felix", "Finland", "2"], ["ben", "Finland", "3"]])
        self.assertIn("in the order of `username DESC`, and starts again for each `country`", s["say"])
        self.assertEqual([c["name"] for c in s["view"]["cols"] if c["new"]], ["n"])
        self.assertIn("grows from row to row", one("SELECT sum(stake) OVER (ORDER BY bet_id) FROM bets", "SELECT")["say"])
        self.assertIn("only sees the last few rows", one("SELECT avg(stake) OVER (ORDER BY bet_id ROWS 2 PRECEDING) FROM bets", "SELECT")["say"])

    def test_the_end_of_a_query(self):
        tie = one("SELECT name FROM games ORDER BY min_stake DESC LIMIT 3", "LIMIT")
        self.assertIn("it's luck which of them you get", tie["say"])
        self.assertNotIn("luck", one("SELECT name FROM games ORDER BY min_stake DESC, name LIMIT 3", "LIMIT")["say"])
        self.assertIn("nobody promises which rows these are", one("SELECT name FROM games LIMIT 3", "LIMIT")["say"])
        self.assertIn("stops after 50 rows, but there are only 8", one("SELECT name FROM games LIMIT 50", "LIMIT")["say"])
        self.assertIn("3 of 8", one("SELECT DISTINCT category FROM games", "DISTINCT")["say"])
        order = one("SELECT bet_id, settled_at FROM bets ORDER BY settled_at DESC, bet_id", "ORDER BY")
        self.assertEqual([c["sort"] for c in order["view"]["cols"]], ["asc", "desc"])
        self.assertIn("the newest first", order["say"])
        self.assertIn("`NULL` comes first with `DESC`", order["say"])

    def test_two_queries_together(self):
        both = "SELECT country FROM players {} SELECT 'Malta'"
        self.assertIn("8 + 1 = 9 rows", one(both.format("UNION ALL"), "UNION ALL")["say"])
        union = one(both.format("UNION"), "UNION")
        self.assertIn("(8 + 1) and throws away the ones that are there already: 5 of them", union["say"])
        self.assertEqual((union["view"]["total"], union["view"]["left"]), (9, 4))
        self.assertIn("The ones that are there, too, go. 3 rows stay.", one(both.format("EXCEPT"), "EXCEPT")["say"])
        self.assertIn("Only the ones that are there, too, stay: 1 row.", one(both.format("INTERSECT"), "INTERSECT")["say"])
        sql = both.format("UNION ALL")
        self.assertEqual(cut(sql, one(sql, "UNION ALL")), "UNION ALL")

    def test_a_query_for_every_row(self):
        sql = "SELECT username FROM players p WHERE {} > (SELECT count(*) FROM bets b{})"
        self.assertIn("the database answers it again for every row", one(sql.format(3, " WHERE b.player_id = p.player_id"), "WHERE")["say"])
        self.assertNotIn("again for every row", one(sql.format(30, ""), "WHERE")["say"])
        self.assertIn("runs first, and only once. It gives one value: `19`", one(sql.format(30, ""), "( … )")["say"])

    def test_rounds_of_a_recursion(self):
        sql = "WITH RECURSIVE days(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM days WHERE n < {}) SELECT max(n) FROM days"
        f = self.ends_well(sql.format(4), "sample")
        self.assertEqual([s["clause"] for s in f["steps"]], ["Start", "Round 2", "Round 3", "Round 4", "End", "FROM", "One pile", "SELECT"])
        self.assertEqual(f["steps"][4]["view"]["left"], 4)
        long = film(sql.format(50))        # not fifty steps: a few rounds, and the end
        self.assertEqual([s["clause"] for s in long["steps"]][-5:], ["Round 6", "End", "FROM", "One pile", "SELECT"])
        self.assertEqual(stays(long["steps"][-1]), [["50"]])

    def test_columns_that_nobody_needs(self):
        s = one("SELECT p.country, sum(b.stake) FROM players p JOIN bets b ON b.player_id = p.player_id GROUP BY 1", "JOIN")
        self.assertEqual([c["name"] for c in s["view"]["cols"]], ["player_id", "username", "country", "bet_id", "player_id", "stake"])
        said = [s["say"] for s in film("SELECT p.country, sum(b.stake) FROM players p JOIN bets b ON b.player_id = p.player_id GROUP BY 1")["steps"]]
        self.assertEqual(["leaves out the columns" in x for x in said], [True, False, False, False])
        twice = film("WITH a AS (SELECT sum(stake) AS s FROM bets) SELECT a.s, max(b.stake) FROM a CROSS JOIN bets b GROUP BY a.s")["steps"]
        self.assertEqual(["leaves out the columns" in s["say"] for s in twice].count(True), 1)       # said once, not again and again
        self.assertEqual(len(one("SELECT * FROM bets", "FROM")["view"]["cols"]), 8)


class LimitsTest(FilmCase):
    def test_the_last_picture_is_the_real_result(self):
        """If the film and the query don't agree, there's no film. Only when luck decides about the rows, another run may give others."""
        def plays(sql: str, rows: list[tuple]) -> bool:
            with livecode.database("sample", calm=True) as con:
                try:
                    return bool(watchsql.Film(con, sql).play(rows))
                except watchsql.NoSteps:
                    return False
        for sql, luck in (("SELECT name FROM games ORDER BY name LIMIT 2", False), ("SELECT name FROM games", False), ("SELECT name FROM games LIMIT 2", True)):
            with self.subTest(sql):
                with livecode.database("sample", calm=True) as con:
                    right = livecode.query(con, sql)[1]
                self.assertTrue(plays(sql, right))
                self.assertEqual(plays(sql, [("another game",)] * len(right)), luck)
                self.assertFalse(plays(sql, right[1:]))

    def test_a_part_that_is_too_unusual_only_shows_its_result(self):
        for sql in ("SELECT DISTINCT ON (player_id) player_id, stake FROM bets ORDER BY player_id, stake DESC", "SELECT country, count(*) FROM players GROUP BY ROLLUP (country)",
                    "SELECT * FROM (VALUES (1, 'x'), (2, 'y')) AS v(a, b)"):
            with self.subTest(sql):
                f = self.ends_well(sql, "sample", whole=False)
                self.assertEqual([s["clause"] for s in f["steps"]], ["Result"])
        f = self.ends_well("WITH a AS (SELECT DISTINCT ON (player_id) player_id, stake FROM bets ORDER BY player_id, stake DESC) SELECT count(*) FROM a", "sample", whole=False)
        self.assertEqual([s["clause"] for s in f["steps"]], ["Result", "FROM", "One pile", "SELECT"])      # the rest of the film still plays

    def test_what_is_not_a_film(self):
        for sql, text in (("", "There's no query yet"), ("SELECT nope FROM bets", "nope"), ("SELECT 1; SELECT 2", "one query at a time"), ("DELETE FROM bets", "one query at a time"),
                          ("SELECT * FROM bets a, bets b, bets c", "too many rows"), ("SELECT * FROM read_csv('C:/secret.csv')", "can't open files"),
                          ("SELECT * FROM 'save.json'", ""), ("SELECT category, name, count(*) FROM games GROUP BY category", "GROUP BY")):
            with self.subTest(sql):
                with self.assertRaises(NoAnswer) as caught:
                    film(sql)
                self.assertIn(text, str(caught.exception))
        self.assertIn("error", watchsql.watch("SELECT nope", "sample"))

    def test_a_busy_computer_is_not_the_fault_of_the_query(self):
        class Late(threading.Event):
            def is_set(self):
                return True
        late = SimpleNamespace(Event=Late, Timer=threading.Timer)
        with mock.patch.object(watchsql, "threading", late):         # no time left between two queries
            self.assertIn("took too long", watchsql.watch("SELECT * FROM bets", "sample")["error"])
        with mock.patch.object(watchsql, "threading", late), mock.patch.object(watchsql.Film, "__init__", side_effect=duckdb.InterruptException("Interrupted!")):
            self.assertIn("took too long", watchsql.watch("SELECT * FROM bets", "sample")["error"])      # or in the middle of the first one

    def test_big_tables_send_the_rows_that_stay(self):
        v = one("SELECT p.username FROM players p, bets b WHERE p.player_id = b.player_id", "WHERE")["view"]
        self.assertEqual((v["total"], v["left"], len(v["rows"]), v["more"]), (152, 19, 60, 92))
        self.assertEqual(sum(r["s"] == "" for r in v["rows"]), 19)

    def test_the_film_never_claims_something_wrong(self):
        """If the film and the query don't agree, there's no film."""
        real = watchsql.Film.rows
        try:
            watchsql.Film.rows = lambda self, sql: (real(self, sql)[0], real(self, sql)[1][1:]) if sql == "SELECT username FROM players" else real(self, sql)
            f = watchsql.watch("SELECT username FROM players", "sample")
        finally:
            watchsql.Film.rows = real
        self.assertTrue("error" in f or [s["clause"] for s in f["steps"]] == ["Result"], f)


class SampleTest(unittest.TestCase):
    def test_the_small_tables_are_like_the_real_ones(self):
        """Every kind of row that the guides talk about."""
        self.assertEqual(ask("SELECT username FROM players WHERE player_id NOT IN (SELECT player_id FROM bets)"), [("anna",)])
        self.assertEqual(ask("SELECT username FROM players WHERE player_id NOT IN (SELECT player_id FROM transactions WHERE type = 'deposit') ORDER BY 1"), [("greta",), ("hugo",)])
        self.assertEqual(ask("SELECT count(*) FROM bets WHERE placed_at <= now() - interval '30 days'"), [(1,)])
        self.assertEqual(ask("SELECT count(*) FROM bets WHERE (settled_at IS NULL) <> (status = 'open')"), [(0,)])
        self.assertEqual(ask("SELECT count(*) FROM bets b JOIN games g USING (game_id) WHERE b.stake < g.min_stake"), [(0,)])
        self.assertEqual(ask("SELECT count(*) FROM bets WHERE placed_at > now()"), [(0,)])
        real = MISSIONS["1.4"]["body"] + MISSIONS["1.5"]["body"] + MISSIONS["1.3"]["body"]
        for table, columns in livecode.COMPANY_BY_ID["sample"]["tables"].items():
            for c in columns:
                self.assertIn(c.split()[0], real, table)


class PagesTest(unittest.TestCase):
    """Who can watch what, and when."""

    def setUp(self):
        self.root = helpers.fresh_root("sql")

    def done(self, *ids):
        with game.LOCK:
            s = game.load()
            for i in ids:
                s["completed"][i] = {"at": "2027-01-01T10:00:00", "xp": 0, "stars": 3, "hints": 0, "fails": 0}
            game.save(s)

    def before(self, mid):
        ids = [i for i in MISSIONS]
        self.done(*ids[:ids.index(mid)])

    def test_the_examples_of_a_guide(self):
        self.assertEqual(request("GET", "/api/missions/1.S1/watch/0")[0], 400)        # still locked
        self.before("1.S2")
        status, f = request("GET", "/api/missions/1.S1/watch/0")
        self.assertEqual((status, f["note"], f["steps"][0]["clause"]), (200, watchsql.NOTE, "FROM"))
        self.assertEqual(request("GET", "/api/missions/1.S1/watch/3")[0], 400)
        self.assertIn("values", request("GET", "/api/missions/1.P1/watch/0")[1]["steps"][0])      # Python still has its own film

    def test_the_file_of_the_player(self):
        url = "/api/missions/1.S2/watch-file"
        self.assertEqual(request("GET", url)[0], 400)
        self.before("1.S3")
        status, res = request("GET", url)
        self.assertEqual((status, "no file sql/1.S2_bets_by_status.sql yet" in res["detail"]), (400, True))
        path = self.root / "sql" / "1.S2_bets_by_status.sql"
        path.write_bytes("\ufeff-- für Maya\r\nSELECT status, count(*) AS bets\r\nFROM bets\r\nGROUP BY status;\r\n".encode())
        status, f = request("GET", url)
        self.assertEqual((status, f["sql"]), (200, "-- für Maya\nSELECT status, count(*) AS bets\nFROM bets\nGROUP BY status;"))
        self.assertEqual(cut(f["sql"], f["steps"][1]), "GROUP BY status")
        path.write_text("SELECT nope FROM bets", encoding="utf-8")
        self.assertIn("nope", request("GET", url)[1]["error"])
        path.write_bytes("SELECT 'ü'".encode("latin-1"))
        self.assertIn("UTF-8", request("GET", url)[1]["detail"])
        path.write_text("-" * 20_001, encoding="utf-8")
        self.assertIn("too long", request("GET", url)[1]["detail"])
        (self.root / "sql" / "1.7_ggr.sql").write_text("SELECT 1 AS a", encoding="utf-8")
        status, res = request("GET", "/api/missions/1.7/watch-file")
        self.assertEqual((status, "steps" in res, "locked" in res["detail"]), (400, False, True))      # the file is there, but the task isn't open yet
        self.assertEqual(request("GET", "/api/missions/1.S1/watch-file")[0], 400)      # no file in this task
        self.assertEqual(request("GET", "/api/missions/9.9/watch-file")[0], 400)      # no such task

    def test_only_tasks_on_the_real_tables_have_the_button(self):
        self.assertEqual([i for i, m in MISSIONS.items() if m.get("sql", {}).get("watch")], ["1.S2", "1.S3", "1.7", "1.8"])

    def test_the_short_way(self):
        code = "SELECT count(*) FROM bets"
        self.assertEqual(post("/api/short/1.S2/watch", code)[0], 400)
        self.before("1.S2")
        status, f = post("/api/short/1.S2/watch", code)
        self.assertEqual((status, f["note"], f["steps"][0]["view"]["total"]), (200, "", 20))        # the tables that the page shows
        self.done("1.S2")
        self.assertEqual(post("/api/short/1.S2/watch", code)[0], 400)

    def test_the_interview_practice(self):
        sql = "SELECT count(*) FROM customers"
        self.assertEqual(post("/api/live/problem/ab-top/watch", sql)[1]["steps"][-1]["view"]["left"], 1)
        python = next(p["id"] for p in PROBLEM.values() if p["kind"] == "python")
        self.assertEqual(post(f"/api/live/problem/{python}/watch", sql)[0], 400)
        self.assertEqual(post("/api/live/problem/nope/watch", sql)[0], 400)
        self.assertEqual(post("/api/live/problem/ab-top/watch", "-" * 20_001)[0], 400)

    def test_not_in_a_technical_screen(self):
        picked = [p["id"] for p in live.screen_start("applebox")["problems"]]
        for pid in picked:
            self.assertEqual(post(f"/api/live/problem/{pid}/watch", "SELECT 1")[0], 400)
        live.screen_finish({})
        self.assertEqual(post(f"/api/live/problem/{picked[0]}/watch", "SELECT 1")[0], 200)


if __name__ == "__main__":
    unittest.main()
