"""Watch it run, for SQL: takes a query apart, and shows what every part of it does to the rows.

A database doesn't work through a query from top to bottom. It starts with FROM, and SELECT comes near the end. The film goes in that order,
one step for each part, with the real rows of a few small tables: which ones WHERE throws out, which ones a JOIN finds partners for,
what GROUP BY puts together. A step is
  part    the number of the block it belongs to: a WITH block, one half of a UNION, or the query itself
  clause  what the page writes on the step: "WHERE"
  from, to  the place in the text of the query, counted the way JavaScript does it
  say     what happens, in a few sentences (markdown)
  view    the rows after it:
    cols   [{"name", "table", "key": it's in the condition of the join, "new": this step worked it out, "sort": "asc" or "desc"}, …]
    rows   [{"c": [value or None, …], "s": "", "off" (thrown out), "solo" (no partner) or "lost" (no partner, and gone), "p": number of its pile, "m": [true, false or None for every test]}, …]
    tests  the conditions of WHERE or HAVING, one by one
    piles  [{"name", "n"}, …]
    total, more   all the rows, and how many of them the page doesn't get
    left, unit    how many rows (or piles) go on to the next step

DuckDB takes the query apart (json_serialize_sql) and puts the pieces together again, so there's no guessing about what it means.
Every step really runs. At the end, the rows of the film are compared with the rows of the query itself. If a part is too unusual for this,
the film only shows what comes out of it, and says so: a film that's wrong is worse than no film.
"""
from __future__ import annotations

import json
import re
import threading
from collections import Counter

from .checks import livecode
from .checks.livecode import NoAnswer, shown

ROWS = 60            # lines that the page gets for one step
MOST = 4000          # more lines than this in one step, and it isn't a film any more
STEPS = 40
TESTS = 4            # conditions with a column of their own
WIDE = 6             # with more columns than this, the ones that the query doesn't use stay out of the picture
ROUNDS = 6           # of a recursion
SECONDS = 20         # a film takes much less than a second, but not when the computer is busy with something else

WORD = re.compile(r"""--[^\n]*|/\*.*?\*/|'(?:''|[^'])*'|"(?:""|[^"])*"|[A-Za-z_]\w*|[(),;]""", re.S)
BEFORE_JOIN = {"NATURAL", "LEFT", "RIGHT", "FULL", "INNER", "OUTER", "CROSS", "SEMI", "ANTI", "ASOF", "POSITIONAL"}
TOGETHER = {"UNION", "EXCEPT", "INTERSECT"}


class NoSteps(Exception):
    """This part can't be shown from the inside."""


# ---------------------------------------------------------------- the text of the query

class Text:
    """The words of a query, with their places. It's only for the light on the page. What the query means comes from DuckDB."""

    def __init__(self, sql: str) -> None:
        self.sql, self.words, self.comments, depth = sql, [], [], 0
        for m in WORD.finditer(sql):
            w = m.group()
            if w.startswith(("--", "/*")):
                self.comments.append(m.span())
                continue
            if w == ")":
                depth -= 1
            self.words.append((w.upper() if w[0] not in "'\"" else w, m.start(), m.end(), depth))
            if w == "(":
                depth += 1

    def inside(self, a: int, b: int) -> list[tuple]:
        return [w for w in self.words if a <= w[1] and w[2] <= b]

    def trim(self, a: int, b: int) -> tuple[int, int]:
        """Without the empty space and the comments at both ends."""
        while True:
            before = a, b
            while a < b and self.sql[a].isspace():
                a += 1
            while b > a and self.sql[b - 1].isspace():
                b -= 1
            a = next((end for start, end in self.comments if start == a and end <= b), a)
            b = next((start for start, end in self.comments if end == b and start >= a), b)
            if before == (a, b):
                return a, b

    def bracket(self, words: list[tuple], i: int) -> int:
        """The index of the bracket that closes the one at i."""
        return next(j for j in range(i + 1, len(words)) if words[j][0] == ")" and words[j][3] == words[i][3])

    def blocks(self, a: int, b: int) -> tuple[list[tuple[str, int, int]], int]:
        """The WITH blocks at the start: [(name, from, to of what's in the brackets)], and where the query after them starts."""
        words, found = self.inside(a, b), []
        if not words or words[0][0] != "WITH":
            return found, a
        i = 2 if words[1][0] == "RECURSIVE" else 1
        while True:
            name = self.sql[words[i][1]:words[i][2]].strip('"')
            while not (words[i][0] == "AS" and words[i][3] == words[0][3]):
                i += 1
            while words[i][0] != "(":
                i += 1
            end = self.bracket(words, i)
            found.append((name, *self.trim(words[i][2], words[end][1])))
            if words[end + 1][0] != ",":
                return found, words[end + 1][1]
            i = end + 2

    def halves(self, a: int, b: int) -> list[tuple[int, int]]:
        """The queries between UNION and its friends."""
        words = self.inside(a, b)
        base, out, at = words[0][3], [], a
        for i, w in enumerate(words):
            if w[0] in TOGETHER and w[3] == base:
                out.append(self.trim(at, w[1]))
                at = words[i + 1][2] if words[i + 1][0] in ("ALL", "DISTINCT") else w[2]
            elif out and w[0] in ("ORDER", "LIMIT") and w[3] == base:
                b = w[1]
                break
        return [*out, self.trim(at, b)]

    def clauses(self, a: int, b: int) -> dict[str, list[tuple[int, int]]]:
        """Where every part of one SELECT is: {"FROM": [(from, to)], "JOIN": [one for each], …}"""
        words = self.inside(a, b)
        base, starts = words[0][3], []
        for i, (w, at, _, depth) in enumerate(words):
            if depth != base:
                continue
            after = words[i + 1][0] if i + 1 < len(words) else ""
            before = words[i - 1][0] if i else ""
            if w == "JOIN":
                j = i
                while j and words[j - 1][0] in BEFORE_JOIN:
                    j -= 1
                starts.append(("JOIN", words[j][1]))
            elif (w in ("SELECT", "WHERE", "HAVING", "QUALIFY", "LIMIT", "OFFSET") or (w == "FROM" and before != "DISTINCT") or (w in ("GROUP", "ORDER") and after == "BY")
                  or (w == "WINDOW" and i + 2 < len(words) and words[i + 2][0] == "AS") or w in TOGETHER):
                starts.append((w, at))
        out: dict[str, list[tuple[int, int]]] = {}
        for i, (name, at) in enumerate(starts):
            out.setdefault(name, []).append(self.trim(at, starts[i + 1][1] if i + 1 < len(starts) else b))
        return out

    def conditions(self, a: int, b: int) -> list[str]:
        """What stands between the ANDs, the way the player wrote it. The AND of a BETWEEN isn't one of them."""
        words = self.inside(a, b)
        base, out, at, between = min((w[3] for w in words), default=0), [], a, False
        for w in words:
            if w[3] == base and w[0] == "BETWEEN":
                between = True
            elif w[3] == base and w[0] == "AND":
                if not between:
                    out.append(self.trim(at, w[1]))
                    at = w[2]
                between = False
        return [_short(self.sql[x:y]) for x, y in [*out, self.trim(at, b)]]

    def after(self, word: str, a: int, b: int) -> tuple[int, int] | None:
        """What stands after a word like ON, up to the end of its part."""
        words = self.inside(a, b)
        return next((self.trim(w[2], b) for w in words if w[0] == word and w[3] == words[0][3]), None)

    def queries(self, a: int, b: int) -> list[tuple[int, int]]:
        """The queries in brackets between a and b, without the ones inside them."""
        words, out, i = self.inside(a, b), [], 0
        while i < len(words) - 1:
            if words[i][0] == "(" and words[i + 1][0] in ("SELECT", "WITH"):
                end = self.bracket(words, i)
                out.append(self.trim(words[i][2], words[end][1]))
                i = end
            i += 1
        return out


# ---------------------------------------------------------------- the tree of the query

def _walk(node, stop=()):
    """Every dictionary in the tree, from the outside to the inside."""
    if isinstance(node, dict):
        yield node
        if node.get("class") not in stop:
            for v in node.values():
                yield from _walk(v, stop)
    elif isinstance(node, list):
        for v in node:
            yield from _walk(v, stop)


def _pretty(text: str) -> str:
    """An expression the way people write it: count(*) and not count_star(), and no brackets around everything."""
    text = text.replace("count_star()", "count(*)").replace("!=", "<>")
    text = re.sub(r'"(type|date|day|month|year|name|status|value|key|before|until|rank|position|time)"', r"\1", text)
    while text.startswith("(") and text.endswith(")"):
        depth = 0
        for i, c in enumerate(text):
            depth += (c == "(") - (c == ")")
            if not depth:
                break
        if i < len(text) - 1:
            break
        text = text[1:-1]
    return text


def _short(text: str, most: int = 60) -> str:
    text = " ".join(text.split())
    return text if len(text) <= most else text[:most - 1] + "…"


def _n(n: int, word: str = "row") -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def _list(names: list[str]) -> str:
    names = [f"`{_short(n)}`" for n in names]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _value(v) -> str:
    return "NULL" if v is None else str(shown(v))


def _key(v):
    """Something that can go into a set, also for a list."""
    return v if v is None or isinstance(v, (int, float, str, bool)) else str(shown(v))


# What a window function gives to a row. {x} is what stands in its brackets.
OVER = {
    "row_number": "numbers the rows: 1, 2, 3 and so on", "rank": "gives every row its place, and equal rows get the same one", "dense_rank": "gives every row its place, without gaps after equal rows",
    "lag": "looks at `{x}` in the row before", "lead": "looks at `{x}` in the row after", "first_value": "takes `{x}` from the first row", "last_value": "takes `{x}` from the last row",
    "ntile": "cuts the rows into {x} parts of the same size", "percent_rank": "gives every row its place, between 0 and 1",
    "sum": "adds up `{x}`", "avg": "takes the average of `{x}`", "min": "takes the smallest `{x}`", "max": "takes the biggest `{x}`", "count": "counts `{x}`", "count_star": "counts the rows",
}


NOTE = "The film plays on a few small example tables. In your own database, the numbers are different."
AGAIN = "The query in brackets needs a value from the outside, so the database answers it again for every row. "


class Film:
    def __init__(self, con, sql: str, over: threading.Event | None = None) -> None:
        self.con, self.sql, self.text, self.over = con, sql, Text(sql), over or threading.Event()
        self.called: dict[str, str] = {}         # the tables that the film has made, with the names from the query
        self.again: set[str] = set()             # the clauses with a query in brackets that runs for every row
        self.last: list[tuple] = []
        self.narrow = False                      # the film has said that it leaves out columns
        self.luck = False                        # it's luck which rows are at the end, so another run can give others
        self.parts: list[str] = []
        self.steps: list[dict] = []
        self.made = 0
        self.sums = {r[0] for r in con.execute("SELECT DISTINCT function_name FROM duckdb_functions() WHERE function_type = 'aggregate'").fetchall()} | {"count_star"}

    # ------------------------------------------------------------ talking to DuckDB
    def rows(self, sql: str) -> tuple[list[str], list[tuple]]:
        if self.over.is_set():        # the time can also run out between two queries
            raise NoSteps("no time left")
        res = self.con.execute(sql)
        names, rows = [d[0] for d in res.description], res.fetchmany(MOST + 1)
        if len(rows) > MOST:
            raise NoSteps("too many rows")
        return names, rows

    def parse(self, sql: str) -> dict:
        tree = json.loads(self.con.execute("SELECT json_serialize_sql(?::VARCHAR)", [sql]).fetchone()[0])
        if tree["error"]:
            raise NoSteps(tree["error_message"])
        if len(tree["statements"]) != 1:
            raise NoSteps("more than one")
        return tree["statements"][0]["node"]

    def write(self, node: dict) -> str:
        return self.con.execute("SELECT json_deserialize_sql(?::JSON)", [json.dumps({"error": False, "statements": [{"node": node}]})]).fetchone()[0]

    def expression(self, tree: dict) -> str:
        """One expression as text, without its AS name."""
        if tree.get("class") == "CONSTANT" and tree.get("literal", {}).get("kind") == "INTEGER":
            return tree["literal"]["text"]
        return self.write({**self.empty(), "select_list": [{**tree, "alias": ""}]}).removeprefix("SELECT ")

    def empty(self) -> dict:
        return self.parse("SELECT 1")

    def source(self, tree: dict) -> str:
        """What stands after FROM, as text."""
        return self.write({**self.parse("SELECT * FROM x"), "from_table": tree}).removeprefix("SELECT * FROM ")

    def order(self, orders: list[dict]) -> str:
        return ", ".join(self.expression(o["expression"]) + {"DESCENDING": " DESC", "ASCENDING": " ASC"}.get(o["type"], "")
                         + {"NULLS FIRST": " NULLS FIRST", "NULLS LAST": " NULLS LAST"}.get(o["null_order"].replace("_", " "), "") for o in orders)

    def keep(self, sql: str, names: list[str]) -> str:
        """A table with the result of a part, so the next parts can start from it. Returns its name."""
        name = self.name()
        self.con.execute(f"CREATE TABLE {name} AS SELECT * FROM ({sql})" + (f" AS x({', '.join(map(_q, names))})" if names else ""))
        return name

    def name(self) -> str:
        self.made += 1
        return f"__part{self.made}"

    def point_to(self, node: dict, made: dict[str, str]) -> dict:
        """The tree with the tables that this film has made, instead of the names of the WITH blocks."""
        node = json.loads(json.dumps(node))
        for t in _walk(node):
            if t.get("type") == "BASE_TABLE" and not t.get("schema_name") and t["table_name"].lower() in made:
                t["alias"] = t["alias"] or t["table_name"]
                t["table_name"] = made[t["table_name"].lower()]
                t["qualified_name"] = {"path": [t["table_name"]]}
        return node

    def is_sum(self, tree: dict) -> bool:
        return tree.get("class") == "FUNCTION" and tree["function_name"] in self.sums

    def sums_in(self, tree) -> list[dict]:
        """The sums and counts in an expression that need piles. The ones with OVER don't."""
        out = []
        for t in _walk(tree, stop=("WINDOW", "SUBQUERY")):
            if self.is_sum(t) and not any(t is x for y in out for x in _walk(y)):
                out.append(t)
        for w in (t for t in _walk(tree, stop=("SUBQUERY",)) if t.get("class") == "WINDOW"):     # rank() OVER (ORDER BY count(*))
            out += self.sums_in([w["partitions"], w["orders"], w["arguments"]])
        return out

    # ------------------------------------------------------------ steps
    def place(self, i: int) -> int:
        return len(self.sql[:i].encode("utf-16-le")) // 2

    def step(self, clause: str, at: tuple[int, int], say: str, view: dict) -> None:
        if len(self.steps) >= STEPS:
            raise NoSteps("too long")
        self.steps.append({"part": len(self.parts) - 1, "clause": clause, "from": self.place(at[0]), "to": self.place(at[1]), "say": say, "view": view})

    def view(self, cols: list[dict], rows: list[dict], **more) -> dict:
        on = [i for i, r in enumerate(rows) if r.get("s", "") not in ("off", "lost")]
        picked = range(len(rows))
        if len(rows) > ROWS:        # not only rows that go: the ones that stay are more interesting
            some = on[:ROWS * 2 // 3]
            picked = sorted([*some, *[i for i in picked if i not in set(some)][:ROWS - len(some)]])
        seen = [i for i, c in enumerate(cols) if not c.get("hide")]
        lines = [{**{k: v for k, v in rows[i].items() if k != "ids"}, "c": [shown(rows[i]["c"][k]) for k in seen]} for i in picked]
        return {"cols": [{k: v for k, v in cols[i].items() if k != "hide"} for i in seen], "rows": lines, "total": len(rows), "more": len(rows) - len(lines), "left": len(on), "unit": "row", **more}

    def result(self, names: list[str], rows: list[tuple], new=(), **more) -> dict:
        return self.view([{"name": n, "new": n in new} for n in names], [{"c": list(r)} for r in rows], **more)

    # ------------------------------------------------------------ one block: WITH, the queries between UNION, or a single SELECT
    def block(self, a: int, b: int, name: str, made: dict[str, str], names: list[str] | None = None, deep: int = 0) -> str:
        """Films a query and returns a table with its result."""
        blocks, start = self.text.blocks(a, b)
        node = self.parse(self.sql[a:b])
        for at, (key, x, y) in enumerate(blocks):
            entry = node["cte_map"]["map"][at]["value"]
            inner = entry["query_node"]
            if inner["type"] == "RECURSIVE_CTE_NODE":
                table = self.careful(lambda: self.recursion(x, y, key, inner, made, entry["aliases"]), key, (x, y),
                                     self.write(self.point_to({**self.parse(f"SELECT * FROM {_q(key)}"), "cte_map": {"map": [node["cte_map"]["map"][at]]}}, made)), [])
            else:
                table = self.block(x, y, key, made, entry["aliases"], deep + 1)
            made = {**made, key.lower(): table}
            self.called[table] = key
            self.steps[-1]["say"] += f" That's **{key}**. The rest of the query uses it like a table."
        node = self.point_to({**node, "cte_map": {"map": []}}, made)
        a, b = self.text.trim(start, b)

        def play() -> None:
            if node["type"] == "SET_OPERATION_NODE":
                self.together(a, b, name, node, made)
            else:
                self.parts.append(name)
                self.select(a, b, node)
        return self.careful(play, name, (a, b), self.write(node), names or [])

    def careful(self, play, name: str, at: tuple[int, int], sql: str, names: list[str]) -> str:
        """Films a part. If that doesn't work, there's only one step for it, with what comes out. Returns a table with the result."""
        before = len(self.parts), len(self.steps)
        try:
            table = play()
        except (NoSteps, NoAnswer, LookupError, StopIteration, AttributeError, TypeError, ValueError, self.errors):
            if self.over.is_set():
                raise
            table = None
            del self.parts[before[0]:], self.steps[before[1]:]
            self.parts.append(name)
            cols, rows = self.rows(sql)
            self.step("Result", at, f"The film can't go inside this part. It only shows what comes out of it: {_n(len(rows))}.", self.result(names or cols, rows))
        return table or self.keep(sql, names)

    @property
    def errors(self):
        import duckdb
        return duckdb.Error

    def together(self, a: int, b: int, name: str, node: dict, made: dict[str, str]) -> None:
        """UNION, EXCEPT and INTERSECT: first every query on its own, then what happens with the rows."""
        halves = self.text.halves(a, b)
        kinds, queries = [], []

        def flat(n: dict) -> None:
            if n["type"] != "SET_OPERATION_NODE":
                queries.append(n)
                return
            flat(n["children"][0])
            for child in n["children"][1:]:
                if child["type"] == "SET_OPERATION_NODE":
                    raise NoSteps("brackets")
                kinds.append((n["setop_type"], n["setop_all"]))
                queries.append(child)
        flat(node)
        if len(queries) != len(halves) or len(set(kinds)) != 1:
            raise NoSteps("mixed")
        for i, ((x, y), q) in enumerate(zip(halves, queries), 1):
            self.parts.append(f"{name}, part {i}" if name else f"Part {i}")
            self.select(x, y, q)
        kind, everything = kinds[0]
        whole = self.write({**node, "modifiers": []})
        cols, final = self.rows(whole)
        # Every column gets one type for all parts: a 0 over 5.00 is shown as 0.00
        got = [self.rows(f"SELECT * FROM ({self.write(q)}) UNION ALL SELECT * FROM (SELECT * FROM ({whole}) LIMIT 0)")[1] for q in queries]
        self.parts.append(name)
        counts = " + ".join(str(len(r)) for r in got)
        at = self.text.clauses(a, b)[kind][0]
        at = (at[0], at[0] + len(kind) + (4 if everything else 0))
        if kind == "UNION":
            rows, seen = [], set()
            for r in (r for part in got for r in part):
                key = tuple(map(_key, r))
                rows.append({"c": list(r), "s": "off" if not everything and key in seen else ""})
                seen.add(key)
            gone = sum(r["s"] == "off" for r in rows)
            if len(rows) - gone != len(final):
                raise NoSteps("union")
            self.step("UNION ALL" if everything else "UNION", at,
                      f"`UNION ALL` puts the rows under each other: {counts} = {_n(len(rows))}. It doesn't look at the names of the columns, only at their order." if everything else
                      f"`UNION` puts the rows under each other ({counts}) and throws away the ones that are there already: {gone} of them. `UNION ALL` would keep them.",
                      self.view([{"name": n} for n in cols], rows))
        else:
            self.sorted_out(kind, everything, at, cols, got, final)
        self.ending(a, b, node, cols, final, [])

    def sorted_out(self, kind: str, everything: bool, at: tuple[int, int], cols: list[str], got: list[list[tuple]], final: list[tuple]) -> None:
        """EXCEPT and INTERSECT: the rows of the first part, and which of them go. With ALL, one row takes only one twin with it."""
        first, *others = ([tuple(map(_key, r)) for r in part] for part in got)
        left = [Counter(part) for part in others]
        rows, seen, twice, empty = [], set(), 0, False
        for r, key in zip(got[0], first):
            found = [c[key] > 0 for c in left]
            stays = not any(found) if kind == "EXCEPT" else all(found)
            if any(found):
                empty = empty or None in r
                if everything:
                    left = [c - Counter([key]) for c in left]
            again = stays and not everything and key in seen
            twice += again
            seen.add(key)
            rows.append({"c": list(r), "s": "off" if again or not stays else ""})
        if Counter(tuple(map(_key, r["c"])) for r in rows if not r["s"]) != Counter(tuple(map(_key, r)) for r in final):
            raise NoSteps("except")
        same = "Two rows are the same only if every column is the same" + (", and here, `NULL` and `NULL` are the same, too." if empty else ".")
        where = "the second one" if len(got) == 2 else "one of the others" if kind == "EXCEPT" else "all the others"
        say = (f"`{kind}` looks for every row of the first part in {where}. " + (f"The ones that are there, too, go. {_n(len(final))} {'stays' if len(final) == 1 else 'stay'}. " if kind == "EXCEPT" else f"Only the ones that are there, too, stay: {_n(len(final))}. ") + same)
        if everything:
            say += " With `ALL`, one row can only take one twin with it." if kind == "EXCEPT" else " With `ALL`, one row can only keep one twin."
        if twice:
            say += f" It also throws away repeated rows: {twice} of them. `{kind} ALL` would keep them."
        self.step(kind + " ALL" * everything, at, say, self.view([{"name": n} for n in cols], rows))

    def recursion(self, a: int, b: int, name: str, node: dict, made: dict[str, str], aliases: list[str]) -> str:
        """WITH RECURSIVE: the first query runs once. The second one runs again and again, each time only with the rows of the round before."""
        first, second = self.text.halves(a, b)
        self.parts.append(name)
        left = self.write(self.point_to(node["left"], made))
        cols, rows = self.rows(left)
        cols = aliases or cols
        self.step("Start", first, f"A `WITH RECURSIVE` block has two queries. The first one runs once, and gives the first {_n(len(rows)) if len(rows) != 1 else 'row'}.", self.result(cols, rows))
        everything, last, n, before = list(rows), self.keep(left, cols), 1, len(rows)
        while rows and n < 200:
            sql = self.write(self.point_to(node["right"], {**made, name.lower(): last}))
            rows = self.rows(sql)[1]
            if not node["union_all"]:
                rows = [r for r in dict.fromkeys(rows) if r not in set(everything)]
            n += 1
            if len(everything) + len(rows) > MOST:
                raise NoSteps("too many rows")
            if n <= ROUNDS or not rows:
                self.step("End" if not rows else f"Round {n}", second,
                          (f"The second query reads from `{name}`, but it only sees the rows of the round before. This time, it finds {_n(len(rows))}." if n == 2 else
                           f"Again, only with the {'row' if before == 1 else 'rows'} from the last round. Now there {'is' if len(rows) == 1 else 'are'} {_n(len(rows))}.") if rows else
                          f"This round finds nothing new, so it's over. All rounds together make {_n(len(everything))}.",
                          self.result(cols, rows) if rows else self.result(cols, everything))
            before = len(rows)
            everything += rows
            if rows:
                last = self.keep(sql, cols) if node["union_all"] else self.fill(last, cols, rows)
        if rows:
            raise NoSteps("no end")
        return self.fill(last, cols, everything)

    def fill(self, like: str, cols: list[str], rows: list[tuple]) -> str:
        """A table with these rows, and with the types of another one."""
        name = self.name()
        self.con.execute(f"CREATE TABLE {name} AS SELECT * FROM {like} LIMIT 0")
        if rows:
            self.con.executemany(f"INSERT INTO {name} VALUES ({', '.join('?' * len(cols))})", rows)
        return name

    # ------------------------------------------------------------ one SELECT
    def select(self, a: int, b: int, node: dict) -> None:
        places = self.text.clauses(a, b)
        if node["sample"] or len(node["group_sets"]) > 1:
            raise NoSteps("unusual")
        head = places["SELECT"][0] if "SELECT" in places else (a, b)
        leaves, tree, rows = self.tables(node, places)                      # rows: [{"ids", "c", "s"}] after FROM and all the joins
        names = [c["name"] for c in leaves]

        def cols(**marks) -> list[dict]:
            return [{**_head(c), **{k: (i in v) for k, v in marks.items()}} for i, c in enumerate(leaves)]

        source = f" FROM {self.source(tree)}" if tree else ""
        ids = [f"__r{i}" for i in range(len({c["leaf"] for c in leaves}))]
        where = ""
        self.brackets([node["where_clause"], node["select_list"], node["having"]], a, b)
        if node["where_clause"]:
            where = f" WHERE {self.expression(node['where_clause'])}"
            wanted = _columns(node["where_clause"])
            rows = self.where(node["where_clause"], places["WHERE"][0], source, ids, rows, leaves, cols(key={i for i, c in enumerate(leaves) if _is_one(c, wanted)}))

        lines = [x for x in node["select_list"]]
        needs = self.sums_in([lines, node["having"]])
        grouped = bool(node["group_expressions"] or node["aggregate_handling"] == "FORCE_AGGREGATES")
        piles = None
        if grouped or needs:
            keys = self.pile_keys(node, lines, {n.lower() for n in names})
            piles, group = self.piles(keys, places.get("GROUP", [head])[0], grouped, source, where, ids, rows, cols, needs)
            if node["having"]:
                piles = self.having(node["having"], places["HAVING"][0], keys, source, where, group, piles)
        self.choose(node, lines, head, places, source, where, ids, piles, a, b)

    def tables(self, node: dict, places: dict) -> tuple[list[dict], dict | None, list[dict]]:
        """FROM and every JOIN. Each row of each table gets a number, so the film knows which row is which after a join."""
        joins: list[dict] = []
        leaf = node["from_table"]
        while leaf["type"] == "JOIN":
            joins.insert(0, leaf)
            leaf = leaf["left"]
        if leaf["type"] == "EMPTY":
            return [], None, [{"ids": (), "c": [], "s": ""}]
        self.commas = 0
        first, *more = [leaf, *(j["right"] for j in joins)]
        at = [places["FROM"][0], *places.get("JOIN", [])]
        wide = (at[0][0], at[-1][1])
        queries = iter(self.text.queries(*wide))
        cols: list[dict] = []
        known: list[dict] = []           # the tables with their numbers
        sizes = []
        for i, t in enumerate([first, *more]):
            if t["type"] not in ("BASE_TABLE", "SUBQUERY", "TABLE_FUNCTION", "EXPRESSION_LIST"):
                raise NoSteps(t["type"])
            alias = t["alias"] or t.get("table_name") or f"table {i + 1}"
            if t["type"] == "SUBQUERY":
                x, y = next(queries)
                table, here = self.aside(x, y, alias, t)
                t = {**self.parse(f"SELECT * FROM {table} AS {_q(alias)}")["from_table"], "column_name_alias": t["column_name_alias"]}
                self.parts.append(here)
            text = self.source(t)
            names = self.rows(f"SELECT * FROM {text} LIMIT 0")[0]
            sizes.append(self.rows(f"SELECT count(*) FROM {text}")[1][0][0])
            real = self.called.get(t["table_name"], alias) if t.get("table_name", "").startswith("__part") else t.get("table_name") or alias
            cols += [{"name": n, "table": alias, "leaf": i, "real": real} for n in names]
            known.append(self.parse(f"SELECT * FROM (SELECT *, row_number() OVER () AS __r{i} FROM {text}) AS {_q(alias)}")["from_table"])
        if len(cols) > WIDE and not any(x.get("class") == "STAR" for x in node["select_list"]) and all(j["ref_type"] != "NATURAL" for j in joins):
            words = {w[0].strip('"').lower() for w in self.text.words}
            places_in = Counter()
            for c in cols:
                places_in[c["leaf"]] += 1
                c["hide"] = places_in[c["leaf"]] > 2 and c["name"].lower() not in words      # the first two say which row it is: a number and a name
        left_out = " The film leaves out the columns that the query doesn't use." if any(c.get("hide") for c in cols) and not self.narrow else ""
        self.narrow = self.narrow or bool(left_out)
        tree, rows = known[0], self.numbered(known[0], cols, 1)
        name = cols[0]["real"]
        short = f" `{cols[0]['table']}` is its short name here." if cols[0]["table"] != name else ""
        self.step("FROM", (at[0][0], at[0][1] if len(at) == len(known) or len(known) == 1 else at[-1][1]),
                  f"The database doesn't start with `SELECT`. It starts with `FROM`, and takes all {_n(len(rows))} of `{name}`.{short}{left_out}" if not self.steps else
                  f"`FROM` takes all {_n(len(rows))} of `{name}`.{short}{left_out}", self.view([_head(c) for c in cols if c["leaf"] == 0], rows))
        for i, join in enumerate(joins, 1):
            tree = {**join, "left": tree, "right": known[i]}
            old, rows = rows, self.numbered(tree, cols, i + 1)
            rows = self.join(join, old, rows, [c for c in cols if c["leaf"] <= i], i, sizes[i], at[i] if i < len(at) else at[0])
        joined = [c for c in cols if c["leaf"]]
        self.partner = f"{joined[0]['table']}.{joined[0]['name']}" if joined else ""
        return cols, tree, rows

    def aside(self, x: int, y: int, alias: str, tree: dict) -> tuple[str, str]:
        """A query in brackets after FROM is a block of its own, and it runs before."""
        here = self.parts.pop()
        inner = self.parse(self.sql[x:y])
        if inner["cte_map"]["map"]:
            raise NoSteps("WITH in brackets")
        node = tree["subquery"]["node"]         # it knows the tables that the film has made already
        self.parts.append(alias)
        self.select(x, y, node)
        self.steps[-1]["say"] += f" That's **{alias}**. The rest of the query uses it like a table."
        return self.keep(self.write(node), []), here

    def numbered(self, tree: dict, cols: list[dict], n: int) -> list[dict]:
        """The rows of a source, with the numbers of the rows that they come from, always in the same order."""
        leaves = list(dict.fromkeys(c["table"] for c in cols if c["leaf"] < n))
        if len(leaves) != n:
            raise NoSteps("the same name twice")
        got = self.rows(f"SELECT {', '.join(_q(t) + '.*' for t in leaves)} FROM {self.source(tree)}")
        ids = [i for i, name in enumerate(got[0]) if re.fullmatch(r"__r\d+", name)]
        if len(got[0]) != len([c for c in cols if c["leaf"] < n]) + n or len(ids) != n:
            raise NoSteps("columns")
        out = [{"ids": tuple(r[i] for i in ids), "c": [v for i, v in enumerate(r) if i not in ids], "s": ""} for r in got[1]]
        return sorted(out, key=lambda r: [(i is None, i or 0) for i in r["ids"]])

    def join(self, join: dict, old: list[dict], rows: list[dict], cols: list[dict], i: int, size: int, at: tuple[int, int]) -> list[dict]:
        """What a JOIN did: who has a partner, who has none, and who is there more than once now."""
        kind, right = join["join_type"], [c for c in cols if c["leaf"] == i]
        if kind not in ("INNER", "LEFT", "RIGHT", "OUTER", "FULL") or join["ref_type"] not in ("REGULAR", "CROSS", "NATURAL"):
            raise NoSteps(kind)
        name, left = right[0]["real"], cols[len(cols) - len(right) - 1]["leaf"]
        partners = Counter(r["ids"][:i] for r in rows if r["ids"][i] is not None and any(x is not None for x in r["ids"][:i]))
        there = {r["ids"][:i] for r in rows}
        lost = [{**r, "ids": (*r["ids"], 0), "c": [*r["c"], *([None] * len(right))], "s": "lost"} for r in old if r["ids"] not in there]
        empty = []
        for r in rows:
            if r["ids"][i] is None or all(x is None for x in r["ids"][:i]):
                r["s"] = "solo"
                empty.append(r)
        solo = [r for r in empty if r["ids"][i] is None]
        alone = len(empty) - len(solo)
        wanted = _columns(join.get("condition"))
        wanted |= {(None, u.lower()) for u in join.get("using_columns") or []}
        view = self.view([{**_head(c), "key": _is_one(c, wanted)} for c in cols],
                         sorted([*rows, *lost], key=lambda r: [(x is None, x or 0) for x in r["ids"]]))
        if join["ref_type"] == "CROSS":
            say = f"Every row on the left comes together with every row of `{name}`: {len(old)} × {size} = {_n(len(rows))}."
            self.commas += bool(join["is_implicit"])
            if self.commas == 1:
                say += " A comma in `FROM` does that. Now `WHERE` has to find the pairs that belong together. With `JOIN … ON`, nobody can forget it."
            self.step("CROSS JOIN" if not join["is_implicit"] else "FROM", at, say, view)
            return rows
        on = self.text.after("ON", *at)
        how = f"where `{_short(self.sql[slice(*on)], 100)}`" if join.get("condition") and on else f"with the same {_list(join['using_columns'])}" if join.get("using_columns") else "with the same values in the columns of the same name"
        say = f"Every row on the left looks for partners in `{name}`, {how}."
        most = max(partners.values(), default=0)
        column = next((k for k, c in enumerate(cols) if c["leaf"] < i and _is_one(c, wanted)), next(k for k, c in enumerate(cols) if c["leaf"] == left))
        if most > 1:
            who = next(r for r in old if partners[r["ids"]] == most)
            if who["c"][column] is not None:
                say += f" The row with `{cols[column]['name']} = {_value(who['c'][column])}` finds {most}, so it's here {'twice' if most == 2 else f'{most} times'} now" + (", and every `sum()` counts it that often." if i > 1 else ".")
        if kind == "INNER":
            say += f" {_n(len(lost))} {'finds' if len(lost) == 1 else 'find'} nobody, and a normal `JOIN` throws {'it' if len(lost) == 1 else 'them'} out." if lost else "" if most > 1 or not old else " Everybody finds one."
        else:
            word = self.outer = {"LEFT": "LEFT JOIN", "RIGHT": "RIGHT JOIN"}.get(kind, "FULL JOIN")
            if solo:
                say += f" {_n(len(solo))} {'finds' if len(solo) == 1 else 'find'} nobody, but the `{word}` keeps {'it' if len(solo) == 1 else 'them'}, with `NULL` in the columns of `{name}`."
            if alone:
                say += f" {_n(alone)} of `{name}` {'has' if alone == 1 else 'have'} no partner on the left, and the `{word}` keeps {'it' if alone == 1 else 'them'}, too."
            if not empty:
                say += f" Everybody finds one, so the `{word}` has nothing special to do."
        self.step({"INNER": "JOIN", "LEFT": "LEFT JOIN", "RIGHT": "RIGHT JOIN"}.get(kind, "FULL JOIN"), at,
                  say + (f" There {'is' if len(rows) == 1 else 'are'} still {_n(len(rows))}." if len(rows) == len(old) else f" Now there {'is' if len(rows) == 1 else 'are'} {_n(len(rows))}."), view)
        return rows

    def brackets(self, trees: list, a: int, b: int) -> None:
        """Queries in brackets that give one value, like (SELECT max(salary) FROM employees): they run first, and only once."""
        places, self.again = self.text.clauses(a, b), set()
        for clause, tree in zip(("WHERE", "SELECT", "HAVING"), trees):
            found = [t for t in _walk(tree, stop=("SUBQUERY",)) if t.get("class") == "SUBQUERY"]
            if not found or clause not in places:
                continue
            at = self.text.queries(*places[clause][0])
            if len(at) != len(found):
                continue
            for t, place in zip(found, at):
                try:
                    cols, rows = self.rows(self.write(t["subquery"]["node"]))
                except self.errors:        # it needs a column from the outside, so it can't run alone
                    self.again.add(clause)
                    continue
                if t["subquery_type"] == "SCALAR" and len(rows) == 1:
                    self.step("( … )", place, f"The query in brackets runs first, and only once. It gives one value: `{_value(rows[0][0])}`.", self.result(cols, rows))
                elif t["subquery_type"] == "ANY":
                    self.step("( … )", place, f"The query in brackets runs first. It gives a list with {_n(len(rows), 'value')}." + (
                        " There's a `NULL` in it. With `NOT IN`, that's a trap: no row can get through." if any(r[0] is None for r in rows) else ""), self.result(cols, rows))

    def where(self, tree: dict, at: tuple[int, int], source: str, ids: list[str], rows: list[dict], leaves: list[dict], cols) -> list[dict]:
        tests = self.tests(tree)
        texts = [self.expression(t) for t in tests]
        got = self.rows(f"SELECT {', '.join([*ids, f'({self.expression(tree)})', *(f'({t})' for t in texts)])}{source}")[1]
        said = {r[:len(ids)]: r[len(ids):] for r in got}
        if len(said) != len(rows):
            raise NoSteps("where")
        out = [{**r, "s": "" if said[r["ids"]][0] else "off", "m": [None if x is None else bool(x) for x in said[r["ids"]][1:]]} for r in rows]
        stay = [r for r in out if not r["s"]]
        maybe = sum(said[r["ids"]][0] is None for r in out)
        n = len(out) - len(stay)
        say = "`WHERE` looks at every row on its own. " + AGAIN * ("WHERE" in self.again) + ("All of them stay." if not n else f"Nobody gets through: all {_n(len(out))} go." if not stay and len(out) > 1 else f"{len(stay)} of {len(out)} stay.")
        if maybe:
            say += f" For {_n(maybe)}, the answer isn't yes and isn't no, because there's a `NULL` in the question. `WHERE` only keeps a clear yes."
        solo = [r for r, x in zip(out, rows) if x["s"] == "solo"]
        asks = [_columns(t) for t in tests]
        if solo and all(any(ok is not True and self.only_empty(r, a, leaves) for ok, a in zip(r["m"], asks)) for r in solo):
            say += f" Careful: every row without a partner is gone now, because its columns are `NULL` here. So the `{self.outer}` before was for nothing. A condition for the second table belongs in `ON`."
        for r, x in zip(out, rows):
            if x["s"] == "solo" and not r["s"]:
                r["s"] = "solo"
        written = self.text.conditions(*self.text.after("WHERE", *at))
        names = written if len(written) == len(tests) else [_short(self.sql[slice(*self.text.after("WHERE", *at))])] if len(tests) == 1 else [_short(_pretty(t)) for t in texts]
        self.step("WHERE", at, say, self.view(cols, out, tests=names if len(tests) > 1 or maybe else []))
        return [r for r in out if r["s"] != "off"]

    def only_empty(self, row: dict, asked: set[tuple], leaves: list[dict]) -> bool:
        """If a condition only asks for columns of the partner that this row doesn't have. Then no row without a partner can get through."""
        found = [[c["leaf"] for c in leaves if _is_one(c, {a})] for a in asked]
        return bool(found) and all(x and all(row["ids"][leaf] is None for leaf in x) for x in found)

    def tests(self, tree: dict) -> list[dict]:
        """The conditions between the ANDs. With too many of them, there's only the whole one."""
        if tree.get("type") != "CONJUNCTION_AND":
            return [tree]
        found = [t for child in tree["children"] for t in self.tests(child)]
        return found if len(found) <= TESTS else [tree]

    def pile_keys(self, node: dict, lines: list[dict], columns: set[str]) -> list[tuple[str, str]]:
        """What GROUP BY makes piles with: [(expression, name)]. A number or a new name stands for something in SELECT."""
        by_name = {x["alias"].lower(): x for x in lines if x["alias"]}
        trees = node["group_expressions"] or ([x for x in lines if not self.sums_in(x)] if node["aggregate_handling"] == "FORCE_AGGREGATES" else [])
        out = []
        for t in trees:
            if t.get("class") == "CONSTANT" and t["literal"].get("kind") == "INTEGER":
                t = lines[int(t["literal"]["text"]) - 1]
            elif t.get("class") == "COLUMN_REF" and len(t["column_names"]) == 1 and t["column_names"][0].lower() not in columns:
                t = by_name.get(t["column_names"][0].lower(), t)
            text = self.expression(t)
            out.append((text, t["alias"] or (t["column_names"][-1] if t.get("class") == "COLUMN_REF" else _pretty(text))))
        return out

    def piles(self, keys, at, grouped: bool, source, where, ids, rows, cols, needs) -> tuple[list[dict], str]:
        group = f" GROUP BY {', '.join(k for k, _ in keys)}" if keys else ""
        by_row = {r[:len(ids)]: tuple(map(_key, r[len(ids):])) for r in self.rows(f"SELECT {', '.join([*ids, *(f'({k})' for k, _ in keys)]) or '1'}{source}{where}")[1]}
        order: dict[tuple, int] = {}
        for r in rows:
            order.setdefault(by_row[r["ids"]] if ids else (), len(order))
        out = [{**r, "p": order[by_row[r["ids"]] if ids else ()], "s": "solo" if r["s"] == "solo" else ""} for r in rows]
        out.sort(key=lambda r: r["p"])
        size = Counter(r["p"] for r in out)
        solo = {r["p"] for r in out if r["s"] == "solo"}
        piles = [{"key": k, "name": ", ".join(_value(v) for v in k) or "all rows", "n": size[p], "solo": p in solo and size[p] == 1} for k, p in order.items()]
        if not keys:
            piles = piles or [{"key": (), "name": "all rows", "n": 0}]
            what = f"There's no `GROUP BY`, but {_list([_pretty(self.expression(needs[0]))])} needs a pile of rows. "
            self.step("One pile", at, what + (f"So all {_n(len(out))} are one pile." if len(out) > 1 else "So the row that's left is a pile, too." if out else
                                              "No rows are left, so it gets an empty one. A `count` of nothing is 0, and a `sum` of nothing is `NULL`."),
                      self.view(cols(), out, piles=[{k: p[k] for k in ("name", "n")} for p in piles], left=1, unit="pile"))
            return piles, group
        names = [n for _, n in keys]
        say = f"`GROUP BY` puts the rows on piles: one for each {'value of' if len(names) == 1 else 'mix of'} {_list(names)}. {_n(len(out))} make {_n(len(piles), 'pile')}."
        if any(None in p["key"] for p in piles):
            say += " All the rows with `NULL` get a pile of their own."
        if len(piles) == len(out) > 1:
            say += " Every pile has only one row, so nothing comes together here."
        marks = {i for i, c in enumerate(cols()) if c["name"].lower() in {n.lower() for n in names}}
        self.step("GROUP BY", at, say, self.view(cols(key=marks), out, piles=[{k: p[k] for k in ("name", "n")} for p in piles], left=len(piles), unit="pile"))
        return piles, group

    def having(self, tree: dict, at, keys, source, where, group, piles) -> list[dict]:
        texts = list(dict.fromkeys(self.expression(t) for t in self.sums_in(tree)))
        whole = self.expression(tree)
        got = self.rows(f"SELECT {', '.join([*(f'({k})' for k, _ in keys), *texts, f'({whole})'])}{source}{where}{group}")[1]
        said = {tuple(map(_key, r[:len(keys)])): r for r in got}
        rows = [{"c": list(said[p["key"]][:-1]), "s": "" if said[p["key"]][-1] else "off"} for p in piles]
        stay = [p for p, r in zip(piles, rows) if not r["s"]]
        self.step("HAVING", at, f"`HAVING` is like `WHERE`, but for whole piles, after the counting. {len(stay)} of {_n(len(piles), 'pile')} {'stays' if len(stay) == 1 else 'stay'}.",
                  self.view([*({"name": n} for _, n in keys), *({"name": _short(_pretty(t)), "new": True} for t in texts)], rows, unit="pile"))
        return stay

    def choose(self, node: dict, lines: list[dict], at, places, source, where, ids, piles, a: int, b: int) -> None:
        """SELECT, and everything that comes after it."""
        bare = {**node, "modifiers": [], "qualify": None}
        cols, real = self.rows(self.write(bare))
        windows = [t for t in _walk(lines, stop=("SUBQUERY",)) if t.get("class") == "WINDOW"]
        star = any(x.get("class") == "STAR" for x in lines)
        plain = {x["alias"] or x["column_names"][-1] for x in lines if x.get("class") == "COLUMN_REF"}
        new = [] if star and not windows else [c for c in cols if c not in plain] if not star else [x["alias"] for x in lines if x["alias"]]
        more, rows = {}, real
        if windows:
            w = windows[0]
            by, order = [self.expression(p) for p in w["partitions"]], self.order(w["orders"])
            if len(by) or order:
                sql = self.write({**bare, "select_list": [*lines, *(self.parse(f"SELECT {p} AS __p{i}")["select_list"][0] for i, p in enumerate(by))]})
                names, got = self.rows(sql + " ORDER BY " + ", ".join([*by, *([order] if order else [])]))
                if by:
                    k = len(names) - len(by)
                    order_of: dict[tuple, int] = {}
                    for r in got:
                        order_of.setdefault(tuple(map(_key, r[k:])), len(order_of))
                    more = {"piles": [{"name": ", ".join(map(_value, key)), "n": sum(tuple(map(_key, r[k:])) == key for r in got)} for key in order_of]}
                    piled = [{"c": list(r[:k]), "p": order_of[tuple(map(_key, r[k:]))]} for r in got]
                    rows = [tuple(r["c"]) for r in piled]
                    more["piled"] = piled
                else:
                    rows = got
        elif piles is not None and len(real) == len(piles) and len(piles) > 1:
            rows = self.like_piles(node, source, where, piles, real)
        elif ids and piles is None and not star:
            rows = [r[:len(cols)] for r in self.rows(self.write({**bare, "select_list": lines, "from_table": self.parse("SELECT 1" + source)["from_table"]}) + " ORDER BY " + ", ".join(ids))[1]]
        if Counter(tuple(map(shown, r)) for r in rows) != Counter(tuple(map(shown, r)) for r in real):
            raise NoSteps("the film and the query don't agree")
        say = self.about_select(lines, windows, piles, star, new, len(real), not ids) + (" " + AGAIN.strip()) * ("SELECT" in self.again)
        alone = [p for p in piles or [] if p.get("solo")]
        if alone and any(t["function_name"] == "count_star" for t in self.sums_in(lines)):
            say += f" Careful: `count(*)` counts rows, and a row without a partner is a row, too. So {_n(len(alone), 'pile')} {'gets' if len(alone) == 1 else 'get'} a 1 that should be a 0. `count({self.partner})` counts only the partners."
        view = self.result(cols, rows, new)
        if more:
            piled = more.pop("piled")
            view = self.view(view["cols"], piled, **more)
        self.step("SELECT", at, say, view)
        if node["qualify"]:
            names, got = self.rows(self.write({**bare, "select_list": [*lines, {**node["qualify"], "alias": "__keep"}]}))
            kept = [{"c": list(r[:-1]), "s": "" if r[-1] else "off"} for r in got]
            rows = [tuple(r["c"]) for r in kept if not r["s"]]
            self.step("QUALIFY", places["QUALIFY"][0], f"`QUALIFY` is a `WHERE` for the numbers from `OVER`: {len(rows)} of {_n(len(kept))} stay. PostgreSQL doesn't have it: there, you need one more `WITH`.", self.view([{"name": c} for c in cols], kept))
        self.ending(a, b, node, cols, rows, lines)

    def like_piles(self, node, source, where, piles, real) -> list[tuple]:
        """The rows of the result in the order of the piles, so nothing jumps around."""
        keys = self.pile_keys(node, node["select_list"], set())
        if not keys:
            return real
        having = f" HAVING {self.expression(node['having'])}" if node["having"] else ""
        try:
            lines = ", ".join(self.expression(x) for x in node["select_list"])
            got = self.rows(f"SELECT {lines}, {', '.join(f'({k})' for k, _ in keys)}{source}{where} GROUP BY {', '.join(k for k, _ in keys)}{having}")[1]
        except self.errors:
            return real
        order = {p["key"]: i for i, p in enumerate(piles)}
        got.sort(key=lambda r: order.get(tuple(map(_key, r[-len(keys):])), len(order)))
        return [r[:-len(keys)] for r in got]

    def about_select(self, lines, windows, piles, star: bool, new: list[str], n: int, alone: bool) -> str:
        if alone and piles is None:
            return "There's no `FROM` here, so `SELECT` makes one row out of nothing."
        now, only = ("", "") if any(s["clause"] == "SELECT" for s in self.steps) else ("Now comes `SELECT`. ", "Only now comes `SELECT`. ")
        if windows:
            w = windows[0]
            what = OVER.get(w["function_name"], "works out a value")
            args = [_short(_pretty(self.expression(x["expression"] if "expression" in x else x))) for x in w["arguments"]]
            what = what.format(x=args[0] if args else "*")
            if w["function_name"] in ("lag", "lead") and len(args) > 1:
                what = f"looks at `{args[0]}`, {args[1]} rows {'before' if w['function_name'] == 'lag' else 'after'}"
            order = _pretty(self.order(w["orders"]))
            by = _list([_pretty(self.expression(p)) for p in w["partitions"]]) if w["partitions"] else ""
            say = (f"{now}`OVER` doesn't put rows together: all {_n(n)} stay. `{w['function_name'].replace('count_star', 'count')}()` {what}"
                   + (f", in the order of `{order}`" if order else "") + (f", and starts again for each {by}." if by else "."))
            if order and w["function_name"] in ("sum", "avg", "count", "count_star", "min", "max"):
                rolling = w["start"] in ("EXPR_PRECEDING_ROWS", "EXPR_PRECEDING_RANGE", "EXPR_PRECEDING_GROUPS")
                say += " It only sees " + ("the last few rows, up to this one." if rolling else "the rows up to this one, so the number grows from row to row." if w["function_name"] in ("sum", "count", "count_star") else "the rows up to this one.")
            if len({w["function_name"] for w in windows}) > 1:
                say += f" The other `OVER` {'works' if len(windows) == 2 else 'columns work'} in the same way."
            return say
        if piles is not None:
            if len(piles) == 1 and piles[0]["name"] == "all rows":
                return "Now comes `SELECT`, and makes one row out of the pile." if now else "`SELECT` makes one row out of the pile."
            return f"{'Now comes `SELECT`, and makes' if now else '`SELECT` makes'} one row out of every pile, so there {'is' if n == 1 else 'are'} {_n(n)}." + (f" The rows inside a pile are gone. Only {_list(new)} {'is' if len(new) == 1 else 'are'} left of them." if new else "")
        if star:
            return f"{only}The star takes all the columns."
        if new:
            return f"{only}{'It' if only else '`SELECT`'} picks the columns, and works out {_list(new)} for every row."
        return f"{only}{'It' if only else '`SELECT`'} picks the columns, and leaves the others out."

    def ending(self, a: int, b: int, node: dict, cols: list[str], rows: list[tuple], lines: list[dict]) -> None:
        """DISTINCT, ORDER BY and LIMIT."""
        places = self.text.clauses(a, b)
        for m in node["modifiers"]:
            if m["type"] == "DISTINCT_MODIFIER":
                if m["distinct_on_targets"]:
                    raise NoSteps("DISTINCT ON")
                at = places["SELECT"][0]
                word = next(w for w in self.text.inside(*at) if w[0] == "DISTINCT")
                seen, out = set(), []
                for r in rows:
                    key = tuple(map(_key, r))
                    out.append({"c": list(r), "s": "off" if key in seen else ""})
                    seen.add(key)
                gone = sum(r["s"] == "off" for r in out)
                self.step("DISTINCT", (word[1], word[2]), f"`DISTINCT` throws out every row that's there already: {gone} of {len(out)}." if gone else "`DISTINCT` looks for rows that are there twice, and finds none.",
                          self.view([{"name": c} for c in cols], out))
                rows = [tuple(r["c"]) for r in out if not r["s"]]
        order = next((m for m in node["modifiers"] if m["type"] == "ORDER_MODIFIER"), None)
        limit = next((m for m in node["modifiers"] if m["type"] == "LIMIT_MODIFIER"), None)
        distinct = any(m["type"] == "DISTINCT_MODIFIER" for m in node["modifiers"])
        ties: list | None = None
        most, skip = (self.number(limit[k]) for k in ("limit", "offset")) if limit else (None, None)
        if order:
            rows = self.rows(self.write({**node, "modifiers": [m for m in node["modifiers"] if m["type"] != "LIMIT_MODIFIER"]}))[1]
        if limit and not skip:      # among equal rows, it's luck which ones come first. The film takes the ones that the query takes, too.
            first = self.rows(self.write(node))[1]
            left = Counter(tuple(map(_key, r)) for r in first)
            rest = []
            for r in rows:
                if left[tuple(map(_key, r))]:
                    left[tuple(map(_key, r))] -= 1
                else:
                    rest.append(r)
            rows = [*first, *rest]
        if order:
            keys = []
            for o in order["orders"]:
                t = o["expression"]
                if t.get("class") == "CONSTANT" and t["literal"].get("kind") == "INTEGER":
                    keys.append(cols[int(t["literal"]["text"]) - 1])
                else:
                    keys.append(t["column_names"][-1] if t.get("class") == "COLUMN_REF" else _pretty(self.expression(t)))
            down = [o["type"] == "DESCENDING" for o in order["orders"]]
            where = [next((i for i, c in enumerate(cols) if c.lower() == k.lower()), None) for k in keys]
            if None not in where:
                ties = [tuple(_key(r[i]) for i in where) for r in rows]
            elif lines and not distinct and not any(x.get("class") == "STAR" for x in lines):
                extra = self.rows(self.write({**node, "modifiers": [], "select_list": [*lines, *({**o["expression"], "alias": f"__o{i}"} for i, o in enumerate(order["orders"]))]})
                                  + " ORDER BY " + ", ".join(f"__o{i}" + (" DESC" if d else "") for i, d in enumerate(down)))[1]
                ties = [tuple(map(_key, r[len(cols):])) for r in extra]
            say = f"`ORDER BY` puts the rows in order: by {_list([keys[0]])}, " + self.direction(rows, where[0], down[0])
            say += f", and rows that are equal there by {_list(keys[1:])}." if len(keys) > 1 else "."
            if where[0] is not None and any(r[where[0]] is None for r in rows) and order["orders"][0]["null_order"] == "ORDER_DEFAULT":
                say += f" `NULL` comes {'first with `DESC`' if down[0] else 'last'} in PostgreSQL."
            sort = {i: "desc" if d else "asc" for i, d in zip(where, down) if i is not None}
            self.step("ORDER BY", places["ORDER"][0], say, self.view([{"name": c, "sort": sort.get(i, "")} for i, c in enumerate(cols)], [{"c": list(r)} for r in rows]))
        if limit:
            if limit["limit_type"] != "ROW_COUNT":
                raise NoSteps("percent")
            end = len(rows) if most is None else skip_to(skip) + most
            out = [{"c": list(r), "s": "" if skip_to(skip) <= i < end else "off"} for i, r in enumerate(rows)]
            stay = sum(not r["s"] for r in out)
            at = (places.get("LIMIT") or places["OFFSET"])[0]
            say = (f"`LIMIT {most}` keeps the first {_n(most)}." if most != 1 else "`LIMIT 1` keeps only the first row.") if most is not None and not skip else f"`OFFSET {skip}` jumps over {_n(skip)}" + (f", and `LIMIT {most}` keeps the next {most}." if most is not None else ".")
            if most is not None and len(rows) < end:
                say = f"`LIMIT {most}` stops after {_n(most)}, but there {'is' if len(rows) == 1 else 'are'} only {len(rows)}." if not skip else say + f" There {'is' if stay == 1 else 'are'} only {stay}."
            elif not order and stay < len(rows):
                say += " There's no `ORDER BY`, so nobody promises which rows these are."
                self.luck = True
            elif stay and end < len(rows) and ties and len(ties) == len(rows) and ties[end - 1] == ties[end]:
                self.luck = True
                say += " Careful: the next row has the same value, so it's luck which of them you get. One more column in `ORDER BY` decides it."
            self.step("LIMIT" if most is not None else "OFFSET", at, say, self.view([{"name": c} for c in cols], out))

        self.last = rows if not limit else [tuple(r["c"]) for r in out if not r["s"]]

    def direction(self, rows: list[tuple], i: int | None, down: bool) -> str:
        """From big to small, from A to Z, or the newest first."""
        v = next((r[i] for r in rows if r[i] is not None), 0) if i is not None else 0
        if isinstance(v, str):
            return "from Z to A" if down else "from A to Z"
        if hasattr(v, "year"):
            return "the newest first" if down else "the oldest first"
        return "from big to small" if down else "from small to big"

    def number(self, tree: dict | None) -> int | None:
        return None if tree is None else int(self.rows(f"SELECT {self.expression(tree)}")[1][0][0])

    def play(self, right: list[tuple]) -> dict:
        words = [w for w in self.text.words if w[0] != ";"]
        a, b = self.text.trim(words[0][1], words[-1][2])
        end = self.sql.find(";", b)
        self.block(a, max(b, self.text.trim(a, end if end >= 0 else len(self.sql))[1]), "", {})
        used = [i for i in range(len(self.parts)) if any(s["part"] == i for s in self.steps)]     # a part that starts with brackets is there twice
        parts = [self.parts[i] for i in used]
        for s in self.steps:
            s["part"] = used.index(s["part"])
        last = self.steps[-1]
        rows = last["view"]["left"]
        same = len(self.last) == len(right) if self.luck else Counter(tuple(map(shown, r)) for r in self.last) == Counter(tuple(map(shown, r)) for r in right)
        if last["clause"] != "Result" and not same:
            raise NoSteps("the film and the query don't agree")
        if last["clause"] != "LIMIT":
            last["say"] += f" That's the result: {_n(rows)}."
        return {"parts": parts, "steps": self.steps}


def _head(c: dict) -> dict:
    """A column for the page. Above it stands the name of its table, and the short name that the query gives it."""
    return {"name": c["name"], "table": c["real"] if c["real"] == c["table"] else f"{c['real']} {c['table']}", "hide": c.get("hide", False)}


def _columns(tree) -> set[tuple]:
    """The columns in an expression: (table or None, name)"""
    return {(c[0].lower() if len(c) > 1 else None, c[-1].lower()) for t in _walk(tree) if t.get("class") == "COLUMN_REF" for c in [t["column_names"]]}


def _is_one(c: dict, wanted: set[tuple]) -> bool:
    return (c["table"].lower(), c["name"].lower()) in wanted or (None, c["name"].lower()) in wanted


def skip_to(skip: int | None) -> int:
    return skip or 0


def watch(sql: str, company: str) -> dict:
    """The film for the page, or {"error": what's wrong with the query}."""
    try:
        return {**film(sql, company), "note": NOTE if company in ("sample", "reports", "taps", "streaks", "invites", "abtest", "revenue") else ""}
    except NoAnswer as exc:
        return exc.to_dict()


def film(sql: str, company: str) -> dict:
    """The steps of a query on the small tables of a company. Raises NoAnswer, with a message for the player."""
    import duckdb
    with livecode.database(company, calm=True) as con:
        livecode.query(con, sql)            # a query that doesn't run gets its message there
        over = threading.Event()
        timer = threading.Timer(SECONDS, lambda: (over.set(), con.interrupt()))
        timer.start()
        try:
            f = Film(con, sql, over)
            if len(json.loads(con.execute("SELECT json_serialize_sql(?::VARCHAR)", [sql]).fetchone()[0]).get("statements", [])) != 1:
                raise NoAnswer("I can only show one query at a time, and it must be a `SELECT`. Put the others away for a moment.")
            return f.play(f.rows(sql)[1])
        except (duckdb.Error, NoSteps, RuntimeError) as exc:
            raise NoAnswer("This film took too long. Is your computer busy with something else? Try it again, or run the query instead." if over.is_set() else
                           "This query makes too many rows or steps for a film. Run it instead." if isinstance(exc, NoSteps) else "The film of this query doesn't work. Run it instead.") from exc
        finally:
            timer.cancel()
