"""An error of a database in plain words: the place in the player's own query, what's wrong there, and how to fix it.

It reads the messages of PostgreSQL and of DuckDB, and uses the names from the query. The original message always stays on
the page, too, because at work it's often all you get.

When a table refuses a row (a key, NOT NULL, CHECK), the reason stands in the second line of the message, the DETAIL. For these errors, nobody
needs the query (`ALONE`).

For a syntax error, the message only says where the database got lost. Some reasons are clear from the words around the place
(`pattern`). All others are guesses, and a guess is tried out first: the game repairs the query, and asks DuckDB's parser if it
can read more of it now. A guess that doesn't help is never shown.
"""
from __future__ import annotations

import difflib
import json
import re
import unicodedata
from collections.abc import Callable
from typing import NamedTuple

WORD = re.compile(r"""(?P<skip>--[^\n]*|/\*.*?\*/|\s+)|'(?:''|[^'])*'?|"(?:""|[^"])*"?|[‘’‚‛“”„‟´][^‘’‚‛“”„‟´\n]*[‘’‚‛“”„‟´]?|\d+(?:\.\d+)?|\w+|::|->>|->|>>|<=|>=|<>|!=|==|=>|=<|\|\||&&|.""", re.S)
ORDER = ["WITH", "SELECT", "FROM", "WHERE", "GROUP", "HAVING", "ORDER", "LIMIT", "OFFSET"]
SET = ("UNION", "EXCEPT", "INTERSECT")
# Words that a typing mistake can hit. In two of them, the space is missing.
KNOWN = ["SELECT", "DISTINCT", "FROM", "WHERE", "GROUP", "HAVING", "ORDER", "LIMIT", "OFFSET", "JOIN", "LEFT", "RIGHT", "INNER", "FULL", "CROSS", "ON", "USING", "AND", "BETWEEN",
         "LIKE", "CASE", "WHEN", "THEN", "ELSE", "UNION", "EXCEPT", "INTERSECT", "WITH", "OVER", "PARTITION", "FILTER", "AS", "BY", "NOT", "NULL", "IS", "IN", "DESC", "ASC"]
GLUED = {"GROUPBY": "GROUP BY", "ORDERBY": "ORDER BY", "PARTITIONBY": "PARTITION BY", "LEFTJOIN": "LEFT JOIN", "INNERJOIN": "INNER JOIN", "ISNULL": "IS NULL", "NOTNULL": "NOT NULL",
         "ISNOT": "IS NOT", "NOTIN": "NOT IN", "UNIONALL": "UNION ALL"}
KEYWORDS = {*KNOWN, *ORDER, *SET, "END", "ALL", "OUTER", "NATURAL", "OR", "EXISTS", "ANY", "RECURSIVE", "NULLS", "FIRST", "LAST", "ILIKE", "QUALIFY", "TRUE", "FALSE", "LATERAL",
            "TABLESAMPLE", "WINDOW", "FETCH", "FOR", "RETURNING"}
ARROWS = {"->", "->>"}           # they take something out of JSON
OPERATORS = {"=", "<", ">", "<=", ">=", "<>", "!=", "==", "+", "-", "*", "/", "%", "||", "::", "LIKE", "ILIKE"}
COMPARING = {"=", "<", ">", "<=", ">=", "<>", "!="}
HANGING = {"AND", "OR", "NOT", "WHERE", "ON", "HAVING", "BY", "SELECT", "FROM", "JOIN", "IN", "LIKE", "BETWEEN", "WHEN", "THEN", "ELSE", ",", *OPERATORS - {"*"}}
NAMES = {"ORDER", "GROUP", "USER", "TABLE", "DESC", "ASC", "DEFAULT", "CHECK", "LIMIT", "OFFSET", "END", "COLUMN", "PRIMARY", "TO"}      # nobody can use these as a name without quotes
WINDOWS = {"lag", "lead", "row_number", "rank", "dense_rank", "first_value", "last_value", "nth_value", "ntile", "percent_rank", "cume_dist"}
SUMS = {"count", "sum", "avg", "min", "max", "string_agg", "array_agg", "stddev", "variance", "median", "bool_or", "bool_and", "any_value", "mode"}
FINE = "‘’‚‛“”„‟´"         # quotes from Word, a phone or a web page

# Functions of other databases, and what PostgreSQL has instead.
ELSEWHERE = {
    "isnull": "`coalesce(x, 0)`", "nvl": "`coalesce(x, 0)`", "ifnull": "`coalesce(x, 0)`", "getdate": "`now()`", "sysdate": "`now()`", "curdate": "`current_date`", "len": "`length(x)`",
    "datediff": "a simple minus: `date_a - date_b` gives the days", "dateadd": "`x + interval '1 day'`", "date_add": "`x + interval '1 day'`", "date_sub": "`x - interval '1 day'`",
    "charindex": "`strpos(text, part)`", "instr": "`strpos(text, part)`", "convert": "`x::int` or `cast(x AS int)`", "date_format": "`to_char(x, 'YYYY-MM')`", "str_to_date": "`to_date(x, 'YYYY-MM-DD')`",
    "group_concat": "`string_agg(x, ', ')`", "iif": "`CASE WHEN … THEN … ELSE … END`", "if": "`CASE WHEN … THEN … ELSE … END`", "year": "`extract(year FROM x)`", "month": "`extract(month FROM x)`",
    "day": "`extract(day FROM x)`", "hour": "`extract(hour FROM x)`", "try_cast": "`cast(x AS int)`", "sum_if": "`sum(x) FILTER (WHERE …)`", "countif": "`count(*) FILTER (WHERE …)`",
}
REAL = SUMS | {"round", "date_trunc", "extract", "coalesce", "nullif", "length", "lower", "upper", "trim", "substring", "replace", "to_char", "to_date", "abs", "ceil", "floor", "split_part",
               "strpos", "concat", "greatest", "least", "lag", "lead", "rank", "row_number", "dense_rank", "ntile", "first_value", "last_value", "now", "date_part", "left", "right", "position"}


class Token(NamedTuple):
    text: str
    up: str
    a: int
    b: int


class Advice(NamedTuple):
    what: str
    fix: str = ""
    at: tuple[int, int] | None = None       # if the reason isn't where the database got lost


def tokens(sql: str) -> list[Token]:
    return [Token(m.group(), m.group().upper(), *m.span()) for m in WORD.finditer(sql) if not m.group("skip")]


def _is_name(t: Token) -> bool:
    return t.text[0] == '"' or (t.text[0].isalpha() or t.text[0] == "_") and t.up not in KEYWORDS


def _list(names, word: str = "and") -> str:
    names = [f"`{n}`" for n in names]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + f" {word} " + names[-1]


def _kind(name: str) -> str:
    """The type of a value, without the words of the database."""
    n = name.lower()
    for word, says in (("bool", "yes or no"), ("interval", "a length of time"), ("timestamp", "a date with a time"), ("date", "a date"), ("time", "a time"), ("char", "a text"), ("text", "a text"),
                       ("string", "a text"), ("unknown", "a text"), ("int", "a whole number"), ("numeric", "a number"), ("decimal", "a number"), ("double", "a number"), ("real", "a number"),
                       ("float", "a number"), ("json", "JSON"), ("[]", "a list")):
        if word in n:
            return says
    return f"the type `{name}`"


class Case:
    def __init__(self, sql: str, text: str, place: tuple[int, int] | None, tables: Callable[[], dict[str, list[str]]] | None, detail: str = "") -> None:
        self.sql, self.text, self.toks, self.detail = sql, text, tokens(sql), detail
        self._tables, self._known = tables, None
        offers = re.search(r"(?:Candidate bindings|Did you mean):(.*)", text)
        self.offers = [name.rpartition(".")[2] for name in re.findall(r'"([^"]+)"', offers[1])] if offers else []
        self._con = None
        self.place, self.at = place, self.whole(place) if place else None

    # ------------------------------------------------------------ the query
    def index(self, at: int) -> int:
        """The token at this place, or the number of all tokens if the query is over there."""
        return next((i for i, t in enumerate(self.toks) if t.b > at), len(self.toks))

    def whole(self, at: tuple[int, int]) -> tuple[int, int]:
        """PostgreSQL only says where something starts. This takes the whole word, also with the name of its table, and for a sign, what stands on both sides."""
        i = self.index(at[0])
        if i == len(self.toks):
            return (self.toks[-1].a, self.toks[-1].b) if self.toks else (0, 0)
        if self.toks[i].text in OPERATORS and at[1] <= self.toks[i].b and 0 < i < len(self.toks) - 1 and self.toks[i - 1].up not in {*KEYWORDS, *OPERATORS, "(", ","}:
            return self.toks[self.back(i - 1)].a, self.toks[self.on(i + 1)].b
        if at[1] > at[0]:
            return at
        return self.toks[i].a, self.toks[self.on(i)].b

    def on(self, i: int) -> int:
        """The last token of p.username or count(…)."""
        while i + 2 < len(self.toks) and self.toks[i + 1].text == ".":
            i += 2
        if i + 1 < len(self.toks) and self.toks[i + 1].text == "(" and _is_name(self.toks[i]):
            deep = 0
            for k in range(i + 1, len(self.toks)):
                deep += {"(": 1, ")": -1}.get(self.toks[k].text, 0)
                if not deep:
                    return k
        return i

    def back(self, i: int) -> int:
        while i >= 2 and self.toks[i - 1].text == ".":
            i -= 2
        return i

    @property
    def here(self) -> str:
        return self.sql[self.at[0]:self.at[1]] if self.at else ""

    def scope(self, at: int) -> list[int]:
        """The tokens of the SELECT that this place belongs to, without the queries inside of it."""
        n = min(self.index(at), len(self.toks) - 1)
        opened, pairs = [], [(-1, len(self.toks))]
        for i, t in enumerate(self.toks):
            if t.text == "(":
                opened.append(i)
            elif t.text == ")" and opened:
                pairs.append((opened.pop(), i))
        pairs += [(i, len(self.toks)) for i in opened]
        for a, b in sorted((p for p in pairs if p[0] < n < p[1]), key=lambda p: p[1] - p[0]):
            deep, out, inside = 0, [], []
            for i in range(a + 1, b):
                deep -= self.toks[i].text == ")"
                (out if deep == 0 else inside).append(i)
                deep += self.toks[i].text == "("
            cuts = [i for i in out if self.toks[i].up in SET]
            out = [i for i in out if not any(i < c <= n or n < c <= i for c in cuts)]
            if any(self.toks[i].up == "SELECT" for i in out):
                return out
        return list(range(len(self.toks)))

    def clause(self, at: int) -> str:
        """The clause that this place stands in: WHERE, GROUP, …"""
        found = [self.toks[i].up for i in self.scope(at) if self.toks[i].a <= at and self.toks[i].up in {*ORDER, "ON"}]
        return found[-1] if found else ""

    def part(self, at: int, name: str) -> str:
        """The text of a clause, without its first words."""
        scope = self.scope(at)
        start = next((k for k, i in enumerate(scope) if self.toks[i].up == name), None)
        if start is None:
            return ""
        start += 2 if name in ("GROUP", "ORDER") else 1
        end = next((k for k in range(start, len(scope)) if self.toks[scope[k]].up in (*ORDER, *SET, ";")), len(scope))
        return self.sql[self.toks[scope[start]].a:self.toks[scope[end - 1]].b] if start < end else ""

    def sources(self, at: int) -> dict[str, str]:
        """The tables after FROM and JOIN of this SELECT: the name that the query uses -> the real name."""
        out, scope, where = {}, self.scope(at), ""
        for k, i in enumerate(scope):
            t = self.toks[i]
            where = t.up if t.up in ORDER or t.up == "ON" else "FROM" if t.up == "JOIN" else where
            if not (t.up in ("FROM", "JOIN") or t.text == "," and where == "FROM") or k + 1 >= len(scope):
                continue
            j = scope[k + 1]
            whole = ""
            if self.toks[j].text == "(":            # a query in brackets, and after it its name
                name, j = "", next((x for x in scope[k + 1:] if self.toks[x].text == ")"), j)
            elif _is_name(self.toks[j]):
                last = self.on(j)
                name = self.toks[last].text.strip('"').lower() if self.toks[last].text != ")" else "()"         # read_parquet(…)
                whole = self.sql[self.toks[j].a:self.toks[last].b].replace('"', "").lower().removeprefix("public.").removeprefix("main.")
                j = last
            else:
                continue
            j += 1 + (j + 1 < len(self.toks) and self.toks[j + 1].up == "AS")
            alias = self.toks[j].text.strip('"').lower() if j < len(self.toks) and _is_name(self.toks[j]) else name
            if alias:
                out[alias] = whole if whole in self.tables else name
        return out

    def blocks(self) -> list[str]:
        """The names of the WITH blocks."""
        return [t.text.strip('"').lower() for i, t in enumerate(self.toks[:-2]) if _is_name(t) and self.toks[i + 1].up == "AS" and self.toks[i + 2].text == "("]

    def new_name(self, name: str, at: int) -> str:
        """The expression behind `… AS name` in this SELECT."""
        scope, start = self.scope(at), None
        for k, i in enumerate(scope):
            t = self.toks[i]
            if t.up == "SELECT":
                start = k + 1 + (k + 1 < len(scope) and self.toks[scope[k + 1]].up == "DISTINCT")
            elif start is not None and (t.text == "," or t.up == "FROM"):
                line = scope[start:k]
                if len(line) > 2 and self.toks[line[-2]].up == "AS" and self.toks[line[-1]].text.strip('"').lower() == name.lower():
                    return self.sql[self.toks[line[0]].a:self.toks[line[-3]].b]
                if t.up == "FROM":
                    return ""
                start = k + 1
        return ""

    @property
    def tables(self) -> dict[str, list[str]]:
        """What's really in the database: table -> columns. Empty if nobody knows."""
        if self._known is None:
            try:
                self._known = self._tables() if self._tables else {}
            except Exception:  # noqa: BLE001 - the connection can be broken, too. Then the advice uses fewer names
                self._known = {}
        return self._known

    # ------------------------------------------------------------ syntax errors: guess, repair, and try
    def lost(self, sql: str) -> int | None:
        """Where DuckDB's parser gets lost, or None if it can read everything."""
        if self._con is None:
            import duckdb
            self._con = duckdb.connect()
        said = json.loads(self._con.execute("SELECT json_serialize_sql(?::VARCHAR)", [sql]).fetchone()[0])
        if not said["error"] or said.get("error_type") != "parser":
            return None
        return len(sql.encode()[:int(said.get("position") or 0)].decode(errors="ignore"))

    def syntax(self) -> Advice:
        ts, i = self.toks, self.index(self.place[0] if self.place else len(self.sql))
        before = self.lost(self.sql)            # None: only PostgreSQL has a problem with it
        end = "end of input" in self.text

        def put(at: int, text: str, until: int | None = None) -> str:
            return self.sql[:at] + text + self.sql[at if until is None else until:]

        def good(sql: str, almost: bool = False) -> bool:
            """If the query can be read now. `almost`: another mistake further on is fine, because the next message will say it."""
            now = self.lost(sql)
            return now is None or almost and before is not None and now > before + max(len(sql) - len(self.sql), 0) + 1

        if i >= len(ts):
            i = len(ts) - 1
            end = True
        t, p = ts[i], ts[i - 1] if i else None
        self.at = t.a, t.b
        if (special := self.pattern(i)) is not None:
            return special
        if (last := self.unfinished(i, end)) is not None:
            return last
        for k in (i, i - 1):
            if k > 0 and ts[k].up == ts[k - 1].up and ts[k].text not in "()" and good(put(ts[k].a, "", ts[k].b), almost=True):
                return Advice(f"`{ts[k].text}` stands there twice.", "Delete one of them.", (ts[k - 1].a, ts[k].b))
        if before is not None:
            for k in (i, i - 1, i - 2):                # a typing mistake. The database often reads the wrong word as a name, and gets lost after it
                if 0 <= k < len(ts) and (right := self.meant(ts[k])) and good(put(ts[k].a, right, ts[k].b), almost=True):
                    return Advice(f"SQL has no word `{ts[k].text}`.", f"Write `{right}`.", (ts[k].a, ts[k].b))
        if t.text == "#" or t.text == "/" and i + 1 < len(ts) and ts[i + 1].text == "/":
            if good(put(t.a, "--", t.b + (t.text == "/")), almost=True):
                return Advice(f"`{t.text * (1 + (t.text == '/'))}` doesn't start a comment in SQL.", "A comment starts with two minus signs: `-- like this`.")
        if (odd := next((x for x in (t, p) if x and x.text[0] in FINE), None)) is not None:
            return self.fine_quotes(odd)
        if t.text in ("[", "`"):
            other = next((x for x in ts[i + 1:] if x.text == {"[": "]", "`": "`"}[t.text]), t)
            name = self.sql[t.b:other.a].strip()
            return Advice("Square brackets around a name are from SQL Server." if t.text == "[" else "These quotes around a name are from MySQL.",
                          f"Write `{name}` without them." if re.fullmatch(r"\w+", name) else "In PostgreSQL, a name with a space needs double quotes: `\"my column\"`.", (t.a, other.b))
        if p and p.text == ";" and good(put(p.a, " ", p.b), almost=True):
            return Advice(f"The `;` before `{t.text}` ends the query, so the rest of it is alone.", "Delete that `;`.", (p.a, p.b))
        if t.text in OPERATORS and (chain := self.chained()) is not None:
            return chain
        if t.text in ("=>", "=<") and good(put(t.a, t.text[::-1], t.b), almost=True):
            return self.no_sign(t.text)
        if p and p.up == "TOP" and t.text.isdigit():
            return Advice("`TOP` is from SQL Server.", f"In PostgreSQL, it's the last line of the query: `LIMIT {t.text}`.", (p.a, t.b))
        for k in (i, i - 1):                # PostgreSQL reads the BY in FROM bets BY status as a short name
            if k > 0 and ts[k].up == "BY" and ts[k - 1].up not in ("GROUP", "ORDER", "PARTITION"):
                return Advice("Before `BY`, a word is missing.", "Is it `GROUP BY`, `ORDER BY` or `PARTITION BY`?", (ts[k].a, ts[k].b))
        if p and p.up in ("GROUP", "ORDER", "PARTITION") and good(put(t.a, "BY "), almost=True):
            return Advice(f"After `{p.text}`, the word `BY` is missing.", f"Write `{p.text} BY {t.text}`.", (p.a, t.b))
        if p and p.text == "," and t.up in {*ORDER, ")"}:
            return Advice(f"There's one comma too many before `{t.text}`: nothing comes after it." if t.up != "SELECT" else "There's a comma after the last `WITH` block, but no other block comes.", "Delete the comma.", (p.a, p.b))
        for k in (i, i - 1, i - 2):         # PostgreSQL first reads the JOIN after a comma as a name
            if k > 0 and ts[k - 1].text == "," and ts[k].up in KEYWORDS and (k == i or ts[k].up in ("JOIN", "LEFT", "RIGHT", "INNER", "FULL", "CROSS")) and good(put(ts[k - 1].a, " ", ts[k - 1].b)):
                return Advice(f"There's one comma too many before `{ts[k].text}`.", "Delete it.", (ts[k - 1].a, ts[k - 1].b))
        if p and p.text == "," and t.up == "AS":
            return self.nameless(i)
        if (late := self.too_late(i, good)) is not None:
            return late
        if t.up in ("WHERE", "FROM") and any(ts[k].up == t.up for k in self.scope(t.a) if k < i) and good(put(t.a, {"WHERE": "AND", "FROM": "CROSS JOIN"}[t.up], t.b), almost=True):
            return Advice(f"This is the second `{t.up}` in the same query.", "Write all conditions after one `WHERE`, with `AND` or `OR` between them." if t.up == "WHERE" else "Write all tables after one `FROM`, with a `JOIN` before each new one.")
        if (alone := self.no_on(i, good)) is not None:
            return alone
        if p and p.text[0] == "'" and p.b == t.a and p.text[-1] == "'" and t.text[0].isalnum() and good(put(p.b - 1, "''", p.b), almost=True):
            return Advice(f"The quote before `{t.text}` ends the text too early.", "A quote inside of a text is written twice: " + f"`{p.text[:-1]}''{t.text}…`.", (p.a, t.b))
        for x in (t, p):
            if x and self.clause(x.a) == "SELECT" and x.text.lower() in {*self.tables, *self.blocks()} and good(put(x.a, "FROM "), almost=True):
                return Advice(f"There's no `FROM` before `{x.text}`.", f"Write `FROM {x.text}`.", (x.a, x.b))
        if before is None:
            return self.somewhere(t)

        if t.text == "," and good(put(t.a, " ", t.b)):
            return Advice(f"There's one `{t.text}` too many here.", "Delete it, and the database can read the query.")
        for x in (t, p):
            if x and x.text in ("(", ")") and good(put(x.a, " ", x.b)):
                return Advice(f"There's one `{x.text}` too many here.", "Delete it, and the database can read the query.", (x.a, x.b))
        if t.text == ")" and p and p.up in HANGING:
            return Advice(f"After `{p.text}`, there must be one more part, but here comes `)`.", f"Write what's missing, or delete `{p.text}`.", (p.a, t.b))
        clause = self.clause(t.a)
        if t.up in ("FROM", "AS") and clause == ("FROM" if t.up == "FROM" else "SELECT") and (scope := self.scope(t.a)) and [ts[k].up for k in scope].count("CASE") > [ts[k].up for k in scope].count("END") and good(put(t.a, "END "), almost=True):
            case = max(k for k in scope if ts[k].up == "CASE" and k < i)
            return Advice("This `CASE` has no `END`.", f"Write `END` before `{t.text}`" + (", and after it a name for the new column: `END AS size`." if t.up == "FROM" else "."), (ts[case].a, ts[case].b))
        opened, alone = self.brackets()
        if alone is not None and good(put(ts[alone].a, " ", ts[alone].b), almost=True):
            return Advice("Nothing opens this bracket: there's one `)` more than `(`.", "Delete it, or write the `(` where it should start.", (ts[alone].a, ts[alone].b))
        if opened is not None:
            if ts[opened - 1].up == "IN" and (k := next((k for k in range(opened, len(ts)) if ts[k].up in ("AND", "OR")), None)) and good(put(ts[k].a, ") "), almost=True):
                return Advice("This bracket is open, and nothing closes it.", f"The list ends before `{ts[k].text}`, so write the `)` there.", (ts[opened].a, ts[opened].b))
            if good(put(t.a, ") "), almost=True) and not end:
                return Advice("This bracket is open, and nothing closes it.", f"Write the `)` before `{t.text}`.", (ts[opened].a, ts[opened].b))
            if t.text == "(" and i > 3 and ts[i - 1].up == "AS" and ts[i - 3].text == "," and good(put(ts[i - 3].a, ")"), almost=True):      # WITH a AS (SELECT … FROM bets, b AS (…
                return Advice("This bracket is open, and nothing closes it.", f"The block ends before `{ts[i - 2].text} AS`, so write the `)` before that comma.", (ts[opened].a, ts[opened].b))
            if good(self.closed()):
                return Advice("This bracket is open, and nothing closes it.", "Write the `)` at the end.", (ts[opened].a, ts[opened].b))
        if t.text == "," and clause in ("WHERE", "ON", "HAVING") and good(put(t.a, " AND ", t.b), almost=True):
            return Advice(f"Conditions after `{clause}` aren't a list with commas.", "Write `AND` between them if both must be true, or `OR` if one is enough.")
        start = ts[self.back(i - 1 if t.text == "." or t.text == "(" and p and _is_name(p) else i)]
        if clause in ("SELECT", "GROUP", "ORDER", "WITH") or self.deep(i):
            if start.a and good(put(start.a, ", "), almost=clause in ("SELECT", "WITH") and t.text in (".", "(")):
                return Advice(f"Before `{self.sql[start.a:ts[self.on(self.index(start.a))].b]}`, a comma is missing.", "Between two things in a list, there's always a comma.", (start.a, ts[self.on(self.index(start.a))].b))
        if p and (p.up in SET or p.up == "ALL" and i > 1 and ts[i - 2].up in SET):
            repairs = (("SELECT ", t.a), (f"SELECT * FROM {t.text}", t.b))
            for text, until in repairs if any(x.up == "FROM" for x in ts[i:]) else repairs[::-1]:
                if t.up != "SELECT" and good(put(t.a, text, until), almost=True):
                    return Advice(f"After `{p.text}` comes a whole query, and it has its own `SELECT`.", f"Write `{text}{t.text if until == t.a else ''}` there.", (p.a, t.b))
        if t.up in SET and (first := self.sorted_before(i)) and good(self.sql[:ts[first].a] + self.sql[t.a:], almost=True):
            word = "ORDER BY" if ts[first].up == "ORDER" else "LIMIT"
            return Advice(f"`{word}` can't stand before `{t.text}`. It belongs to the result of both queries.", "Write it once, at the very end. If only the first query needs it, put this query in brackets.", (ts[first].a, t.b))
        for word in ("ON", "JOIN", "WHERE") if clause == "FROM" else ():
            at = ts[self.back(i - 1)] if word == "WHERE" and t.up in OPERATORS | {"IN", "IS", "BETWEEN"} else start
            if at.a and good(put(at.a, word + " "), almost=True):
                return Advice(f"Before `{self.sql[at.a:ts[self.on(self.index(at.a))].b]}`, the word `{word}` is missing.", {
                    "ON": "After `ON`, you say which rows belong together.", "JOIN": "Every new table needs a `JOIN` before it, and an `ON` after it.",
                    "WHERE": "The conditions for the rows start with `WHERE`."}[word], (at.a, ts[self.on(self.index(at.a))].b))
        whole = p is not None and ts[max(self.back(i - 1) - 1, 0)].text in COMPARING        # `a > b` is a condition already
        if clause in ("WHERE", "ON", "HAVING") and p and not whole and _is_name(p) and t.text[0] not in "(.," and t.up not in KEYWORDS and good(put(t.a, "= "), almost=True):
            left = ts[self.back(i - 1)].a
            return Advice(f"Between `{self.sql[left:p.b]}` and `{t.text}`, the sign is missing.", f"Is it `=`, `>` or `<`? For example `{self.sql[left:p.b]} = {t.text}`.", (left, t.b))
        if clause in ("WHERE", "ON", "HAVING") and good(put(t.a, "AND ")):
            name = self.sql[t.a:ts[self.on(i)].b]
            return Advice(f"Between two conditions, there must be `AND` or `OR`. Here, `{name}` comes directly after the first one.", f"Write `AND` before `{name}` if both must be true, or `OR` if one is enough.")
        if t.up in NAMES and good(put(t.a, f'"{t.text}"', t.b)):
            return Advice(f"`{t.text}` is a word of SQL itself, so it can't be a name like this.", f"Take another name, or put it in double quotes: `\"{t.text}\"`.")
        return self.somewhere(t)

    def chained(self) -> Advice | None:
        """1 < stake < 5"""
        ts, signs = self.toks, ("<", ">", "<=", ">=", "=", "<>", "!=")
        if any(t.text == "&&" for t in ts):
            return self.no_sign("&&")
        for i in range(1, len(ts) - 3):
            middle = self.on(i + 1)
            if ts[i].text in signs and _is_name(ts[i + 1]) and middle + 2 < len(ts) and ts[middle + 1].text in signs:
                low, name, high = self.sql[ts[self.back(i - 1)].a:ts[i].b], self.sql[ts[i + 1].a:ts[middle].b], self.sql[ts[middle + 1].a:ts[self.on(middle + 2)].b]
                return Advice("One condition can only compare two values.", f"Make two out of it: `{low} {name} AND {name} {high}`. Or write `BETWEEN … AND …`.", (ts[self.back(i - 1)].a, ts[self.on(middle + 2)].b))
        return None

    def pattern(self, i: int) -> Advice | None:
        """Mistakes that everybody makes, and that have the same words around them every time."""
        ts = self.toks
        t = ts[i]
        a, b, c = (ts[i - k] if i >= k else Token("", "", 0, 0) for k in (3, 2, 1))        # a b c t
        if t.up == "SELECT" and c.up == "AS" and self.clause(c.a) == "WITH":
            return Advice(f"A `WITH` block stands in brackets, and there's no `(` after `AS`.", f"Write `{b.text} AS (SELECT …)`.", (b.a, t.b))
        if t.up == "SELECT" and c.up in OPERATORS | {"IN"}:
            return Advice("A query inside of another query stands in brackets.", f"Write `{c.text} (SELECT …)`.", (c.a, t.b))
        if "BETWEEN" in (b.up, c.up) and t.up not in ("AND", ".", "(", "::") and (b.up == "BETWEEN" or i == len(ts) - 1):
            low = t.text if c.up == "BETWEEN" else c.text
            return Advice("`BETWEEN` needs two values, with `AND` between them.", f"Write the second one, too: `BETWEEN {low} AND …`.", ((c if c.up == "BETWEEN" else b).a, t.b if c.up == "BETWEEN" else c.b))
        if t.text != "(" and c.up == "IN" or t.text == "," and b.up == "IN":
            return self.no_brackets()
        if t.text == "%" and b.up in ("LIKE", "ILIKE") or c.up in ("LIKE", "ILIKE") and t.text == "%":
            return Advice("The pattern after `LIKE` is a text, so it needs single quotes.", f"Write `{b.text} '{c.text}%'`." if b.up in ("LIKE", "ILIKE") else "For example `LIKE '%win'`.", (c.a, t.b))
        if c.up == "INTERVAL" and re.fullmatch(r"\d+", t.text):                     # DuckDB can read INTERVAL 30 MINUTE, and PostgreSQL can't
            unit = ts[i + 1].text.lower().rstrip("s") + "s" if i + 1 < len(ts) and re.fullmatch(r"(?i)(second|minute|hour|day|week|month|year)s?", ts[i + 1].text) else ""
            return Advice("PostgreSQL wants a length of time as a text, with quotes around the number and its unit.", f"Write `INTERVAL '{t.text} {unit or 'minutes'}'`.", (c.a, ts[i + 1].b if unit else t.b))
        if t.text != "(" and c.up == "FILTER":
            return Advice("After `FILTER`, there must be brackets, with `WHERE` in them.", f"Write `FILTER (WHERE {t.text if _is_name(t) else '…'})`.", (c.a, t.b))
        if t.up == "PARTITION" and any(x.up == "ORDER" for x in ts[max(0, i - 6):i]):
            return Advice("In the brackets of `OVER`, `PARTITION BY` comes first, and `ORDER BY` after it.", "Change places: `OVER (PARTITION BY … ORDER BY …)`.", (t.a, t.b))
        if t.text != "(" and c.up == "OVER" or c.up == "PARTITION" and b.up == "OVER" or t.text == "(" and c.up == "PARTITION" and b.up == "OVER":
            return Advice("After `OVER`, there must be brackets.", "Everything about the window stands in them: `OVER (PARTITION BY … ORDER BY …)`.", ((c if c.up == "OVER" else b).a, t.b))
        if a.up == "OVER" and b.up == "PARTITION" and c.up == "BY":                 # PostgreSQL only gets lost after the BY
            return Advice("After `OVER`, there must be brackets.", "Everything about the window stands in them: `OVER (PARTITION BY … ORDER BY …)`.", (a.a, t.b))
        if c.up == "DISTINCT" and (b.up == "IS" or b.up == "NOT" and a.up == "IS") and t.up != "FROM":
            return Advice("After `IS DISTINCT`, the word `FROM` is missing.", f"Write `IS {'NOT ' if b.up == 'NOT' else ''}DISTINCT FROM {self.sql[t.a:ts[self.on(i)].b]}`.", (b.a, t.b))
        if t.up in ("SELECT", "WITH") and _is_name(c) and ts[0].up == "CREATE" and any(x.up in ("VIEW", "TABLE") for x in ts[1:i]) and self.lost(self.sql[:t.a] + "AS " + self.sql[t.a:]) is None:
            return Advice(f"Between the name `{c.text}` and `{t.text}`, the word `AS` is missing.", f"Write `{c.text} AS`, and then the query.", (c.a, t.b))
        if t.up in ("DESC", "ASC") and c.up == "BY" and b.up == "ORDER":
            return Advice("After `ORDER BY`, the column is missing.", f"Write it before `{t.text}`: `ORDER BY … {t.text}`.", (b.a, t.b))
        if t.text == "(" and i + 1 < len(ts) and ts[i + 1].up in ("PARTITION", "ORDER") and c.text == ")":
            return Advice("Before this bracket, the word `OVER` is missing.", "Write `OVER (PARTITION BY … ORDER BY …)`.", (t.a, ts[i + 1].b))
        if t.text == "," and a.up == "EXTRACT" and b.text == "(":
            return Advice("Inside of `extract()`, there's no comma, but the word `FROM`.", f"Write `extract({c.text} FROM …)`.", (a.a, t.b))
        if t.text == "." and (not c.text or c.up in KEYWORDS | OPERATORS or c.text in "(,"):
            name = ts[i + 1].text if i + 1 < len(ts) else "…"
            return Advice("Before the dot, the name of the table is missing.", f"Write its short name there, like `p.{name}`.", (t.a, ts[i + 1].b if i + 1 < len(ts) else t.b))
        for k in range(1, i + 1):           # the database reads `count(*) AS FROM bets` as a column with the name FROM, and gets lost later
            if ts[k].up == "FROM" and ts[k - 1].up in ("AS", "."):
                return Advice("After `AS`, the new name is missing." if ts[k - 1].up == "AS" else "After the dot, the name of the column is missing.", f"Write it before `{ts[k].text}`.", (ts[k - 1].a, ts[k].b))
        if t.up == "AS" and c.up in ("SELECT", "WITH"):
            return self.nameless(i)
        if c.up == "AS" and (t.text in (",", ")") or t.up in ORDER):
            return Advice("After `AS`, the new name is missing.", "Write a name there, or delete the `AS`.", (c.a, t.b))
        if c.text == "." and not _is_name(t) and t.text not in ("*", "("):
            return Advice("After the dot, the name of the column is missing.", "", (b.a, t.b))
        if t.up == "THEN":
            case = next((k for k in range(i, -1, -1) if ts[k].up in ("CASE", "WHEN")), None)
            if case is not None and ts[case].up == "CASE":
                return Advice("After `CASE`, the word `WHEN` is missing.", f"Write `CASE WHEN {self.sql[ts[case].b:t.a].strip()} THEN …`.", (ts[case].a, ts[case].b))
        return None

    def nameless(self, i: int) -> Advice:
        p, t = self.toks[i - 1], self.toks[i]
        return Advice(f"Between `{p.text}` and `{t.text}`, something is missing.", "The name of the block." if self.clause(t.a) == "WITH" else "The column that gets the new name.", (p.a, t.b))

    def no_brackets(self) -> Advice:
        k = next((k for k, t in enumerate(self.toks[:-1]) if t.up == "IN" and self.toks[k + 1].text != "("), None)
        return Advice("After `IN`, the values stand in brackets.", "For example `IN ('won', 'lost')`, or `IN (5, 10)`.", (self.toks[k].a, self.toks[k + 1].b) if k is not None else None)

    def fine_quotes(self, t: Token) -> Advice:
        plain = t.text.strip(FINE)
        return Advice(f"SQL doesn't know the quotes in {t.text}. Word, phones and web pages write them like that.", f"Type them again: `'{plain}'`.", (t.a, t.b))

    def sorted_before(self, i: int) -> int | None:
        """The ORDER BY or LIMIT of the query that ends directly before this UNION."""
        deep, found = 0, None
        for k in range(i - 1, -1, -1):
            deep += {")": 1, "(": -1}.get(self.toks[k].text, 0)
            if deep < 0 or not deep and self.toks[k].up == "SELECT":
                break
            if not deep and self.toks[k].up in ("ORDER", "LIMIT"):
                found = k
        return found

    def somewhere(self, t: Token) -> Advice:
        return Advice(f"The database understands everything before `{t.text}`, and then it gets lost. So the mistake is here, or directly before it.")

    def deep(self, i: int) -> bool:
        return sum({"(": 1, ")": -1}.get(t.text, 0) for t in self.toks[:i]) > 0

    def meant(self, t: Token) -> str:
        """The word of SQL that this one looks like."""
        if not t.text.isalpha() or t.up in KEYWORDS:
            return ""
        if t.up in GLUED:
            return GLUED[t.up]
        near = difflib.get_close_matches(t.up, KNOWN, 1, 0.75)
        return near[0] if near else ""

    def unfinished(self, i: int, end: bool) -> Advice | None:
        """The query, or one of its parts, stops in the middle: … WHERE stake > 5 AND"""
        ts = self.toks
        t = ts[i]
        if end or i == len(ts) - 1 or ts[i + 1].text == ";" and i + 2 == len(ts):          # DuckDB points at the last word
            if t.up in HANGING:
                return Advice(f"The query stops after `{t.text}`, but something must come after it.",
                              f"Write what's missing, or delete {'the comma' if t.text == ',' else f'`{t.text}`'}.", (t.a, t.b))
            return None
        p = ts[i - 1] if i else None
        if p and p.up in HANGING - {",", "SELECT"} and t.up in {*ORDER, *SET, "ON", "JOIN", "AND", "OR", "=", "<", ">", "<=", ">=", "<>"} - {"WITH", "SELECT"} and p.up != t.up:
            return Advice(f"After `{p.text}`, there must be one more part, but here comes `{t.text}`.", f"Delete `{p.text}`, or write what's missing.", (p.a, t.b))
        return None

    def brackets(self) -> tuple[int | None, int | None]:
        """The last bracket that nobody closes, and the first one that nobody opens."""
        opened, alone = [], None
        for i, t in enumerate(self.toks):
            if t.text == "(":
                opened.append(i)
            elif t.text == ")":
                if opened:
                    opened.pop()
                elif alone is None:
                    alone = i
        return opened[-1] if opened else None, alone

    def closed(self) -> str:
        last = self.toks[-1]
        at = last.a if last.text == ";" else last.b
        return self.sql[:at] + ")" + self.sql[at:]

    def too_late(self, i: int, good) -> Advice | None:
        """WHERE after GROUP BY, or ORDER BY after LIMIT."""
        ts, t = self.toks, self.toks[i]
        if t.up not in ORDER[3:]:
            return None
        scope = self.scope(t.a)
        later = [k for k in scope if k < i and ts[k].up in ORDER and ORDER.index(ts[k].up) > ORDER.index(t.up)]
        if not later:
            return None
        end = next((ts[k].a for k in scope if k > i and (ts[k].up in ORDER or ts[k].text == ";" or ts[k].up in SET)), len(self.sql) if scope[-1] == len(ts) - 1 else ts[scope[-1]].b)
        first = ts[later[0]]
        moved = self.sql[:first.a] + self.sql[t.a:end].rstrip() + "\n" + self.sql[first.a:t.a] + self.sql[end:]
        if not good(moved):
            return None
        two = {"GROUP": "GROUP BY", "ORDER": "ORDER BY"}
        name, other = two.get(t.up, t.up), two.get(first.up, first.up)
        return Advice(f"`{name}` comes too late: it has to stand before `{other}`.", "The order is always the same: `SELECT`, `FROM` with its `JOIN`s, `WHERE`, `GROUP BY`, `HAVING`, `ORDER BY`, `LIMIT`.")

    def no_on(self, i: int, good) -> Advice | None:
        """A JOIN without its condition."""
        ts = self.toks
        scope = [k for k in self.scope(ts[i].a) if k <= i]
        joins = [n for n, k in enumerate(scope) if ts[k].up == "JOIN" and k < i]
        last = i == len(ts) - 1 and ts[i].up not in KEYWORDS
        for n in joins:
            until = next((m for m in range(n + 1, len(scope)) if ts[scope[m]].up in {"JOIN", "LEFT", "RIGHT", "FULL", "INNER", "CROSS", "NATURAL", *ORDER, ";"}), len(scope))
            mine = scope[n:until] if until < len(scope) or last else scope[n:-1]
            if not mine or any(ts[k].up in ("ON", "USING") for k in mine) or n and ts[scope[n - 1]].up in ("CROSS", "NATURAL"):
                continue
            a, b = ts[mine[0]].a, ts[mine[-1]].b
            if good(self.sql[:b] + " ON true " + self.sql[b:], almost=True):
                return Advice("This `JOIN` has no `ON`, so the database doesn't know which rows belong together.", f"Write the condition directly after the table: `{self.sql[a:b]} ON … = …`.", (a, b))
        return None

    # ------------------------------------------------------------ a text without an end
    def open_text(self) -> Advice:
        ts = self.toks
        for k in range(1, len(ts)):         # 'It's' : the quote in the middle ends the text
            p, t = ts[k - 1], ts[k]
            if p.text[0] == "'" and p.b == t.a and t.text[0].isalpha() and self.lost(self.sql[:p.b - 1] + "''" + self.sql[p.b:]) is None:
                return Advice(f"The quote before `{t.text}` ends the text too early.", f"A quote inside of a text is written twice: `{p.text[:-1]}''{t.text}…`.", (p.a, t.b))
        last = next((t for t in reversed(ts) if t.text[0] in "'\""), None)
        return Advice("A text starts here, but there's no quote at its end.", "Write the second `'` where the text ends.", (last.a, last.a + len(last.text.splitlines()[0])) if last else None)

    # ------------------------------------------------------------ names
    def column(self, c: str, t: str = "") -> Advice:
        at = self.at or (0, 0)
        raw, clause = self.here, self.clause(at[0])
        sources = self.sources(at[0])
        real = {alias: self.tables[name] for alias, name in sources.items() if name in self.tables}
        plain = c.strip(FINE + '"')
        owners = [name for name, columns in self.tables.items() if plain.lower() in columns]
        mine = list(dict.fromkeys([x for alias, columns in real.items() for x in columns if not t or alias == t.lower()] + self.offers))
        i = self.index(at[0])
        if plain == "…":
            return Advice("The `…` is still in your query. In a guide, it marks a place that you fill yourself.", "Write your own part of the query there.")
        if not t and 0 < i < len(self.toks) and self.toks[i - 1].text in ARROWS:
            return self.json_key(i)
        if not sources and (missing := self.no_from(plain, owners)) is not None:
            return missing
        if raw and raw[0] in FINE and i < len(self.toks):
            return self.fine_quotes(self.toks[i])
        near = [x for x in difflib.get_close_matches(plain.lower(), mine, 2, 0.75) if x.lower() != plain.lower()]       # PostgreSQL also offers b.stake for p.stake
        if (big := next((x for x in mine if x != x.lower() and x.lower() == plain.lower()), "")) and not raw.startswith('"'):
            return Advice(f"This column has capital letters in its name: `{big}`. Without quotes, the database looks for `{big.lower()}`.", f"Write it in double quotes: `\"{big}\"`.")
        if raw.startswith('"') and plain.lower() in mine:
            return Advice(f"In double quotes, capital letters matter: there's `{plain.lower()}`, but no `\"{plain}\"`.", f"Write `{plain.lower()}`, without quotes.")
        if raw.startswith('"') and not near:
            return Advice(f"Double quotes are for the names of columns, so the database looks for a column with the name {plain}.", f"A text needs single quotes: `'{plain}'`.")
        if not t and (behind := self.new_name(plain, at[0])):
            word = {"GROUP": "GROUP BY", "ORDER": "ORDER BY"}.get(clause, clause)
            inside = {x.up.lower() for x in tokens(behind)}
            if clause != "SELECT" and "over" in inside:
                return self.window_in(word, plain)
            if clause in ("WHERE", "GROUP") and inside & SUMS:
                return self.sum_in(word, plain)
            if clause == "SELECT" and plain.lower() in inside:          # cast(stak AS int) AS stak: that's a typing mistake
                return self.too_early(plain)
            if clause == "SELECT":
                return Advice(f"`{plain}` is a new name from the same `SELECT`. All its columns are made at the same moment, so they can't use each other.", f"Write the whole thing again: `{behind}`. Or make it in a `WITH` block first.")
            return Advice(f"`{plain}` is a new name from your `SELECT`. But `{word}` runs before `SELECT`, so the name doesn't exist yet.", f"Write the whole thing again: `{behind}`. Or put the query in a `WITH` block, and use the name in a second one.")
        if near:
            return Advice(f"There's no column `{plain}`" + (f" in `{sources.get(t.lower(), t) or t}`." if t else "."), f"Do you mean `{t + '.' if t else ''}{near[0]}`?")
        if i < len(self.toks) and not owners and (right := self.meant(self.toks[i])) and self.lost(self.sql[:self.toks[i].a] + right + self.sql[self.toks[i].b:]) is None:
            return Advice(f"SQL has no word `{self.toks[i].text}`, so the database thinks it's a column.", f"Write `{right}`.", (self.toks[i].a, self.toks[i].b))
        own = [a for a, name in sources.items() if (not name or name in self.blocks()) and (a == t.lower() or not t and len(sources) == 1)]
        if own:         # a WITH block, or a query in brackets
            return Advice(f"`{own[0]}` doesn't have a column `{plain}`. It only has the columns of its own `SELECT`.", f"Add `{plain}` to the `SELECT` of `{own[0]}`" + (", or look for a typing mistake." if not owners else "."))
        if owners and t:
            by = {name: alias for alias, name in sources.items()}
            here = [by[o] for o in owners if o in by]
            return Advice(f"`{t}` is the table `{sources.get(t.lower()) or t}`, and it has no column `{plain}`.",
                          f"{_list(owners)} {'has' if len(owners) == 1 else 'have'} one" + (f", so write {_list([f'{a}.{plain}' for a in here], 'or')}." if here else ". Add that table with a `JOIN` first."))
        if owners:
            return Advice(f"`{plain}` is a column of {_list(owners, 'or')}, but that table isn't in your `FROM`.", f"Add it with a `JOIN`, or read `FROM {owners[0]}`.")
        if i > 1 and raw.lower() in ("year", "quarter", "month", "week", "day", "hour", "minute") and self.toks[i - 2].text.lower() in ("date_trunc", "date_part"):
            return Advice(f"`{self.toks[i - 2].text}()` needs a text here, and without quotes, `{raw}` is the name of a column.", f"Write `'{raw}'`.")
        if i and raw.isidentifier() and (self.toks[i - 1].text in {*OPERATORS, "(", ","} and clause in ("WHERE", "ON", "HAVING") or self.toks[i - 1].up == "THEN"):
            return Advice(f"There's no column `{raw}` in the tables of this query.", f"If it's a text, it needs single quotes: `'{raw}'`.")
        listed = next(((sources[a] or a, columns) for a, columns in real.items() if columns and (not t or a == t.lower())), None)
        return Advice(f"There's no column `{plain}` in the tables of this query." if not t else f"`{t}` has no column `{plain}`.",
                      f"`{listed[0]}` has {_list(listed[1]) if len(listed[1]) < 13 else ', '.join(f'`{x}`' for x in listed[1][:12]) + ', and more'}." if listed else "")

    def json_key(self, i: int) -> Advice:
        arrow, key = self.toks[i - 1].text, self.toks[i]
        return Advice(f"After `{arrow}` comes a key of the JSON. Without single quotes, the database looks for a column with the name `{key.text.strip(FINE + chr(34))}`.", f"Write `{arrow} '{key.text.strip(FINE + chr(34))}'`.", (key.a, key.b))

    def no_from(self, c: str = "", owners: list[str] | None = None) -> Advice | None:
        """SELECT username, FORM players: the database reads FORM as a column, and complains about the first name that it doesn't know."""
        scope = self.scope(self.at[0]) if self.at else list(range(len(self.toks)))
        if any(self.toks[i].up == "FROM" for i in scope):
            return None
        for k in scope:
            t = self.toks[k]
            if self.meant(t) == "FROM" and self.lost(self.sql[:t.a] + "FROM" + self.sql[t.b:]) is None:
                return Advice(f"SQL has no word `{t.text}`, so the database thinks it's a column.", "Write `FROM`.", (t.a, t.b))
            if t.text.lower() in {*self.tables, *self.blocks()} and self.lost(self.sql[:t.a] + "FROM " + self.sql[t.a:]) is None:
                return Advice(f"There's no `FROM` before `{t.text}`.", f"Write `FROM {t.text}`.", (t.a, t.b))
        return Advice(f"This `SELECT` has no `FROM`, so the database doesn't know where to look for `{c or '*'}`.", f"Write `FROM {owners[0]}` after the columns." if owners else "Write `FROM` and the name of a table after the columns.")

    def ambiguous(self, c: str) -> Advice:
        if "PL/pgSQL variable" in (self.detail or self.text):
            return Advice(f"In this program, `{c}` is two things at once: a column of the table, and a parameter or variable of yours. Postgres doesn't know which one you mean.",
                          f"Give your own one another name, for example `the_{c}`. If it's a parameter, drop the function or procedure first: its parameters can't get a new name.")
        sources = self.sources(self.at[0]) if self.at else {}
        both = re.findall(r"'([^']+\.[^']+)'", self.text.split("(use:", 1)[1]) if "(use:" in self.text else [f"{a}.{c}" for a, name in sources.items() if c.lower() in self.tables.get(name, [])]
        return Advice(f"More than one of your tables has a column `{c}`, so the database doesn't know which one you mean.",
                      f"Write the table before it: {_list(both, 'or')}." if len(both) > 1 else f"Write the table before it, like `players.{c}`.")

    def no_source(self, t: str) -> Advice:
        sources = self.sources(self.at[0]) if self.at else {}
        short = [a for a, name in sources.items() if name.rpartition(".")[2] == t.lower() != a]
        column = self.here.rpartition(".")[2] or "…"
        if short:
            return Advice(f"You gave `{t}` a short name: `{short[0]}`. From then on, the long one doesn't work in this query.", f"Write `{short[0]}.{column}`.")
        near = difflib.get_close_matches(t.lower(), sources, 1, 0.6)
        return Advice(f"There's no `{t}` in the `FROM` of this query.",
                      f"Do you mean `{near[0]}.{column}`?" if near else f"Your tables here are {_list(sources)}. If you need another one, add it with a `JOIN`." if sources else "")

    def table(self, t: str) -> Advice:
        name = t.rpartition(".")[2].lower()
        if t.lower() not in self.tables and self.toks and self.toks[0].up in ("CREATE", "ALTER") and (at := self.after_references(t)):
            near = difflib.get_close_matches(t.lower(), self.tables, 1, 0.7)
            return Advice(f"There's no table `{t}` yet, and a foreign key can only point to one that's there.",
                          (f"Do you mean `{near[0]}`? If not, put" if near else "Put") + f" the `CREATE TABLE` of `{t}` above this one.", at)
        self.at = self.at or self.find(t)           # DELETE and DROP don't say where it stands
        if "." not in t:
            with_schema = [x for x in self.tables if x.endswith("." + name)]
            if with_schema:
                return Advice(f"There's no table `{t}`, but there's one in a schema.", f"Write {_list(with_schema, 'or')}.")
        names = {n.rpartition(".")[2]: n for n in [*self.tables, *self.blocks()]}
        near = difflib.get_close_matches(name, names, 1, 0.7)
        if near and names[near[0]] != t.lower():
            return Advice(f"There's no table `{t}`.", f"Do you mean `{names[near[0]]}`?")
        if name in self.blocks() and self.at:
            k = next(k for k, x in enumerate(self.toks[:-2]) if x.text.strip('"').lower() == name and self.toks[k + 1].up == "AS" and self.toks[k + 2].text == "(")
            if self.toks[k].a < self.at[0] < self.toks[self.pair(k + 2)].a:
                return self.itself(t)
        offer = re.search(r'Did you mean "([^"]+)"', self.text)         # DuckDB knows the tables, also when the game doesn't
        if offer and not self.tables and name not in self.blocks() and difflib.get_close_matches(name, [offer[1].rpartition(".")[2].lower()], 1, 0.7):
            return Advice(f"There's no table `{t}`.", f"Do you mean `{offer[1]}`?")
        if name in self.blocks():
            return Advice(f"`{t}` is a `WITH` block, but it's not ready here yet.", "A block can only use the blocks that stand before it. And a `;` ends the query with all its blocks.")
        return Advice(f"There's no table `{t}`.", f"Your tables are {_list(list(self.tables)[:12])}." if self.tables else "The database has no tables yet." if self._tables else "")

    def itself(self, t: str) -> Advice:
        return Advice(f"The `WITH` block `{t}` reads from itself.", f"Do you want that? Then it needs `WITH RECURSIVE {t} AS (…)`. If not, one of the two names is wrong.")

    def nothing_selected(self) -> Advice:
        i = next((i for i, t in enumerate(self.toks[:-1]) if t.up == "SELECT" and self.toks[i + 1].up == "FROM"), None)
        return Advice("After `SELECT`, the columns are missing.", "Write the names of the columns there, or `*` for all of them.", (self.toks[i].a, self.toks[i + 1].b) if i is not None else None)

    def no_type(self, name: str) -> Advice:
        """`now() - itnerval '1 day'`, but also `status 'won'`: a word before a text is a type for the database."""
        ts, short = self.toks, name.rpartition(".")[2].lower()
        i = next((i for i, t in enumerate(ts) if t.text.strip('"').lower() == short), None)
        near = difflib.get_close_matches(short, ["interval", "date", "timestamp", "timestamptz", "time", "integer", "int", "bigint", "numeric", "decimal", "text", "varchar", "boolean"], 1, 0.7)
        if near or i is None:
            return Advice(f"There's no type `{short}`.", f"Do you mean `{near[0]}`?" if near else "The most important ones are `int`, `numeric`, `text`, `date` and `timestamp`.", (ts[i].a, ts[i].b) if i is not None else None)
        if i + 1 < len(ts) and ts[i + 1].text[0] == "'":
            left, value = ts[self.back(i)].a, ts[i + 1].text
            column = self.sql[left:ts[i].b]
            if self.clause(left) in ("WHERE", "ON", "HAVING") and not self.in_function(i):
                return Advice(f"Between `{column}` and `{value}`, the sign is missing.", f"Is it `=`, `>` or `<`? For example `{column} = {value}`.", (left, ts[i + 1].b))
            return Advice(f"Between `{column}` and `{value}`, a comma is missing.", "Between two things in a list, there's always a comma.", (left, ts[i + 1].b))
        return Advice(f"There's no type `{short}`.", "The most important ones are `int`, `numeric`, `text`, `date` and `timestamp`.", (ts[i].a, ts[i].b))

    def in_function(self, i: int) -> bool:
        """If the last open bracket before this token belongs to a function."""
        opened = []
        for k in range(i):
            if self.toks[k].text == "(":
                opened.append(k)
            elif self.toks[k].text == ")" and opened:
                opened.pop()
        return bool(opened) and opened[-1] > 0 and _is_name(self.toks[opened[-1] - 1])

    # ------------------------------------------------------------ piles
    def behind_group(self, at: int) -> Advice | None:
        """GROUP BY country AND stake > 5: somebody has added a condition at the end of the query."""
        behind: list[int] | None = None
        for k in self.scope(at):
            if self.toks[k].up == "GROUP":
                behind = []
            elif behind is not None and self.toks[k].up in ("HAVING", "ORDER", "LIMIT", "CASE", "BETWEEN"):
                return None
            elif behind is not None and self.toks[k].up in ("AND", "OR"):
                return Advice(f"The condition after `{self.toks[k].text}` stands behind `GROUP BY`, so the database makes piles with it.",
                              "A condition for single rows belongs in `WHERE`, before `GROUP BY`.", (self.toks[k].a, self.toks[k].b))
        return None

    def not_grouped(self, c: str) -> Advice:
        at = self.at[0] if self.at else 0
        clause, group = self.clause(at), " ".join(self.part(at, "GROUP").split())
        c = self.here if self.here.endswith(c.rpartition(".")[2]) and self.here != "*" else c
        if clause == "HAVING":
            return Advice(f"`HAVING` looks at whole piles, and `{c}` belongs to a single row." if group else "`HAVING` is for piles, and there's no `GROUP BY` here.",
                          "A condition for single rows belongs in `WHERE`, before `GROUP BY`." if group else "A condition for single rows belongs in `WHERE`: write that word instead of `HAVING`.")
        scope = self.scope(at)
        if (late := self.behind_group(at)) is not None:
            return late
        if not group:
            having = next((self.toks[i] for i in scope if self.toks[i].up == "HAVING"), None)
            if having and not any(self.toks[i].text.lower() in SUMS for i in scope):
                return Advice("`HAVING` is for piles, and there's no `GROUP BY` here.", "A condition for single rows belongs in `WHERE`: write that word instead of `HAVING`.", (having.a, having.b))
            made = next((self.sql[self.toks[i].a:self.toks[self.on(i)].b] for i in scope if self.toks[i].text.lower() in SUMS and i + 1 < len(self.toks) and self.toks[i + 1].text == "("), "count(*)")
            return Advice(f"`{' '.join(made.split())}` makes one row out of all the rows. But `{c}` can be different in each of them, so it doesn't fit.", f"Do you want one row for every `{c}`? Then add `GROUP BY {c}`.")
        return Advice(f"`GROUP BY {group}` makes one row out of every pile. `{c}` isn't in the `GROUP BY`, and a pile can have many of them, so the database doesn't know which one to show.",
                      f"Add `{c}` to the `GROUP BY`, and every one gets its own row. Or take one value from the pile, like `max({c})`.")

    def used(self, clause: str) -> tuple[str, tuple[int, int] | None]:
        """DuckDB knows the new names of a SELECT everywhere. Then it points at `sum(x) AS total`, and not at the clause that uses `total`."""
        if not self.at or self.clause(self.at[0]) != "SELECT":
            return "", None
        scope, on, here = self.scope(self.at[0]), False, " ".join(self.here.split())
        for i in scope:
            t = self.toks[i]
            on = t.up == clause.split()[0] if t.up in ORDER else on
            if on and _is_name(t) and here in " ".join(self.new_name(t.text.strip('"'), t.a).split()):
                return t.text, (t.a, t.b)
        return "", None

    def sum_in(self, clause: str, name: str = "") -> Advice:
        clause, at = "ON" if self.at and self.clause(self.at[0]) == "ON" else clause.upper(), None
        if not name:
            name, at = self.used(clause)
        if clause == "WHERE":
            scope = self.scope((at or self.at or (0, 0))[0])
            words = [self.toks[k].up for k in scope]
            if scope and scope[0] and "SELECT" in words and "FROM" not in words:         # … WHERE salary < (SELECT max(salary) employees)
                table = next((self.toks[k] for k in scope if self.toks[k].text.lower() in self.tables), None)
                return Advice("The query in these brackets has no `FROM`, so the database doesn't know where it should look.", f"Write `FROM {table.text}`." if table else "Write `FROM` and the table before the `)`.",
                              (table.a, table.b) if table else (self.toks[scope[0]].a, self.toks[scope[-1]].b))
            return Advice((f"`{name}` is made from many rows. But " if name else "") + "`WHERE` looks at single rows, before `GROUP BY` puts them on piles. So there's nothing to count or add up yet.",
                          "Move this condition to `HAVING`, after the `GROUP BY`" + (f", and write the whole thing there: `{self.new_name(name.strip(chr(34)), (at or self.at)[0])}`." if name else "."), at)
        if clause.startswith("GROUP"):
            return Advice(f"`GROUP BY` needs the columns that make the piles. {f'`{name}` is made from a whole pile' if name else 'What you count comes later'}, so it can't be here.", "Delete it from the `GROUP BY`, and leave the other columns there.", at)
        return Advice(f"Sums and counts don't work in `{clause}`: at this moment, there are no piles yet.", "Count in a `WITH` block first, and use the result after it.")

    def window_in(self, clause: str, name: str = "") -> Advice:
        clause, at = clause.upper(), None
        if not name:
            name, at = self.used(clause)
        return Advice(f"`{name}` comes from a function with `OVER`. These run after `{clause}`, so the numbers don't exist yet." if name else f"Functions with `OVER` run after `{clause}`, so their numbers don't exist yet.",
                      "Put this query in a `WITH` block" + (f", without that condition. Then a second query can filter `{name}`." if name else ", with a name for the new column. Then a second query can filter it."), at)

    def window_alone(self, f: str = "") -> Advice:
        i = next((i for i, t in enumerate(self.toks[:-1]) if self.toks[i + 1].text == "(" and (t.text.lower() == f.lower() if f else t.text.lower() in WINDOWS)), None)
        name = self.toks[i].text if i is not None else f
        return Advice((f"`{name}()` looks" if name else "This function looks") + " at other rows, so the database has to know which ones, and in which order.", "Write `OVER (ORDER BY …)` after it, or `OVER (PARTITION BY … ORDER BY …)`.",
                      (self.toks[i].a, self.toks[self.on(i)].b) if i is not None else None)

    def window_in_window(self) -> Advice:
        return Advice("There's one function with `OVER` inside of another one. The database can only do one of them at a time.",
                      "Take the inner one in a `WITH` block, and give its column a name. The query after it can use this name.")

    def nested(self) -> Advice:
        return Advice("There's one sum or count inside of another one. A `GROUP BY` only goes one step.", "Take the first step in a `WITH` block, and the second one in the query after it.")

    # ------------------------------------------------------------ queries in brackets, and UNION
    def many_rows(self) -> Advice:
        found = [i for i, t in enumerate(self.toks[1:-1], 1) if t.text == "(" and self.toks[i + 1].up == "SELECT" and self.toks[i - 1].text in OPERATORS]
        one = found[0] if len(found) == 1 else None
        sign = self.toks[one - 1].text if one else "="
        return Advice(f"The query in brackets gives more than one row, but `{sign}` can only compare with one value.",
                      ("Write `IN` instead of `=`. Or change" if sign == "=" else "Change") + " the query in brackets, so that it gives one row, for example with `max(…)`.", (self.toks[one].a, self.toks[self.pair(one)].b) if one else None)

    def many_columns(self) -> Advice:
        return Advice("The query in brackets gives more than one column, but there's only room for one.", "Leave one column in its `SELECT`: the one that you compare with.")

    def pair(self, i: int) -> int:
        deep = 0
        for k in range(i, len(self.toks)):
            deep += {"(": 1, ")": -1}.get(self.toks[k].text, 0)
            if not deep:
                return k
        return len(self.toks) - 1

    def union(self) -> Advice:
        word = next((t for t in self.toks if t.up in SET), None)
        name = word.up if word else "UNION"
        return Advice(f"The queries around `{name}` don't have the same number of columns.", "Their rows stand under each other, so each `SELECT` needs the same columns in the same order. If one of them has nothing for a column, write `NULL`.",
                      (word.a, word.b) if word else None)

    def union_types(self, a: str, b: str) -> Advice:
        return Advice(f"The columns of the two queries stand under each other. In one of them, there's {_kind(a)}, and in the other one {_kind(b)}.", "Look at the order of the columns in both `SELECT`s. If it's right, change the type of one: `x::text`.")

    def twice(self, t: str) -> Advice:
        return Advice(f"Two tables have the same name here: `{t}`.", "Give each one its own short name: `FROM bets b JOIN players p`.")

    def out_of_range(self, clause: str) -> Advice:
        clause = clause.upper()
        i = next((i for i, t in enumerate(self.toks) if t.up == clause.split()[0] and i + 2 < len(self.toks) and self.toks[i + 1].up == "BY"), None)
        n = next((t for t in self.toks[i + 2:] if t.text.isdigit()), None) if i is not None else None
        return Advice(f"A number after `{clause}` means a column of your `SELECT`, counted from 1. There aren't that many.", "Count the columns again, or write the name of the column.", (n.a, n.b) if n else None)

    def distinct_order(self) -> Advice:
        return Advice("After `DISTINCT`, only the columns of `SELECT` are left, and `ORDER BY` needs another one.", "Add that column to the `SELECT`, or sort by one that's there.")

    # ------------------------------------------------------------ types and values
    def sides(self) -> tuple[str, str, str]:
        """What stands on the left and on the right of the sign."""
        inside = [t for t in self.toks if self.at and self.at[0] <= t.a and t.b <= self.at[1]]
        k = next((k for k, t in enumerate(inside) if t.up in OPERATORS and 0 < k < len(inside) - 1), None)
        return (self.sql[inside[0].a:inside[k - 1].b], inside[k].text, self.sql[inside[k + 1].a:inside[-1].b]) if k else ("", "", "")

    def bare_date(self) -> Advice | None:
        """2026-12-01 without quotes."""
        for i in range(len(self.toks) - 4):
            five = self.toks[i:i + 5]
            if [x.text for x in five][1::2] == ["-", "-"] and all(x.text.isdigit() for x in five[::2]) and len(five[0].text) == 4 and five[4].b - five[0].a <= 10:
                date = self.sql[five[0].a:five[4].b]
                return Advice(f"Without quotes, `{date}` is a calculation: {five[0].text} minus {int(five[2].text)} minus {int(five[4].text)}.", f"A date needs single quotes: `'{date}'`.", (five[0].a, five[4].b))
        return None

    def how_long(self) -> Advice:
        """A length of time next to a number: … <= 30, or INTERVAL 30."""
        for i, t in enumerate(self.toks):
            if t.up == "INTERVAL" and i + 1 < len(self.toks) and re.fullmatch(r"\d+", self.toks[i + 1].text) and (i + 2 == len(self.toks) or not _is_name(self.toks[i + 2])):
                return Advice(f"`INTERVAL {self.toks[i + 1].text}` doesn't say if it's minutes, hours or days.", f"Write the unit, too: `INTERVAL '{self.toks[i + 1].text} minutes'`.", (t.a, self.toks[i + 1].b))
        found = [i for i, t in enumerate(self.toks[1:], 1) if re.fullmatch(r"\d+", t.text) and self.toks[i - 1].text in COMPARING]
        t = self.toks[found[0]] if len(found) == 1 else None
        n = t.text if t else "30"
        return Advice(f"A pause between two times is a length of time, and `{n}` is only a number. {n} minutes, hours or days?", f"Write the unit, too: `INTERVAL '{n} minutes'`.", (t.a, t.b) if t else None)

    def no_cast(self, a: str, b: str) -> Advice | None:
        if "int" in a.lower() and b.upper() == "INTERVAL":
            if any(t.up == "INTERVAL" for t in self.toks):
                return self.how_long()
            return Advice("Somewhere, there's an `INTERVAL` with a number and no unit. Minutes, hours or days?",          # DuckDB only notices it when somebody asks the view
                          "Write both in quotes, for example `INTERVAL '30 minutes'`." + (" It isn't in this query, so look at the view that it reads." if self.toks else ""))
        if not self.toks:
            return None
        return self.bare_date() or Advice(f"The database can't turn {_kind(a)} into {_kind(b)}.", "Is it the right column?")

    def operator(self, sign: str, given: str) -> Advice:
        if sign == ">>" and re.search(r"-\s*>>", self.sql):            # event - >> 'name'
            return self.arrow(sign)
        kinds = re.split(r",\s*(?![^(]*\))", given)
        if len(kinds) == 1:
            return Advice(f"Before `{sign}`, something is missing.", "A sign like this needs a value on both sides.")
        return self.compare(kinds[0], kinds[1], sign)

    def no_sign(self, sign: str) -> Advice:
        at = next(((t.a, t.b) for t in self.toks if t.text == sign), None)
        if sign == "==":
            return Advice("SQL compares with a single `=`.", "Delete one of the two.", at)
        return Advice(f"SQL has no sign `{sign}`.", "Write `AND`." if sign == "&&" else f"The `=` comes last: `{sign[::-1]}`." if sign in ("=>", "=<") else "", at)

    def compare(self, a: str, b: str, sign: str = "") -> Advice:
        if (date := self.bare_date()) is not None:
            return date
        if sign in ("=>", "=<", "&&", "=="):
            return self.no_sign(sign)
        left, found, right = self.sides()
        if (sign or found) in ("+", "-") and a.strip().upper() == "DATE" and b.strip().upper() in ("BIGINT", "HUGEINT"):
            return Advice("From a date, you can only take away an `INTEGER`, and this number is a bigger kind (`BIGINT`). `row_number()` and `count()` always give such numbers.",
                          "Turn the number into the smaller kind first: `day - CAST(n AS INTEGER)`.", self.at if found else None)
        if "a length of time" in (kinds := (_kind(a), _kind(b))) and "number" in kinds[0] + kinds[1] and (not sign or sign in COMPARING):
            return self.how_long()
        if (sign or found) == "-" and kinds == ("a text", "a text"):
            return Advice("Both of them are texts, and the database can't take one text away from another.", "Are there dates or times in them? Then turn both into real times first, with `CAST(… AS timestamp)`.", self.at if found else None)
        if sign in ARROWS or sign == ">>" and "JSON" in kinds:
            return self.arrow(sign, kinds[0])
        if not left or _kind(a) == _kind(b):
            return Advice(f"These two values don't fit together: one is {_kind(a)}, and the other one {_kind(b)}.")
        number = next((x for x in (left, right) if re.fullmatch(r"\d+(\.\d+)?", x)), "")
        both = {_kind(a), _kind(b)}
        turn = f"turn the text into a number first: `{left if _kind(a) == 'a text' else right}::numeric`" if both <= {"a text", "a number", "a whole number"} else "write the type that you need after one of them, like `x::date`"
        return Advice(f"`{left}` is {_kind(a)}, and `{right}` is {_kind(b)}. The database doesn't know how to put them together with `{found}`.",
                      f"Is it the right column? If yes, compare it with a text: `'{number}'`." if number and "a text" in both and found in ("=", "<>", "!=") else
                      f"To move a date, add a length of time: `{left} {found} interval '{number} day{'' if number == '1' else 's'}'`." if number and "date" in _kind(a) and found in "+-" else f"Is it the right column? If yes, {turn}.")

    def arrow(self, sign: str, kind: str = "") -> Advice:
        i = next((i for i, t in enumerate(self.toks) if t.text == sign and (not self.at or t.a >= self.at[0])), None)
        at = (self.toks[i].a, self.toks[i].b) if i is not None else None
        if sign == ">>":
            return Advice("The arrow that takes a text out of JSON has three signs: `->>`.", "Write `->>`, without a space in it.", at)
        name = self.toks[i - 1].text if i else "x"
        return Advice(f"`{sign}` takes something out of JSON, but there's {kind} before it.",
                      f"Is JSON written in this text? Then turn it into JSON first: `{name}::jsonb {sign} …`." if kind == "a text" and not name.startswith("'") else
                      "Only the last arrow of a row is `->>`, because it gives a text. All the arrows before it are `->`." if kind == "a text" else "Is it the right column?", at)

    def time_zone(self, z: str) -> Advice:
        import duckdb
        with duckdb.connect() as con:
            zones = [n for n, in con.execute("SELECT name FROM pg_timezone_names() WHERE name LIKE '%/%' AND name NOT LIKE 'Etc/%'").fetchall()]
        city = z.split("/")[-1].strip().replace(" ", "_").lower()
        near = difflib.get_close_matches(city, [n.split("/")[-1].lower() for n in zones], 1, 0.75)
        name = next((n for n in zones if near and n.split("/")[-1].lower() == near[0]), "")
        at = next(((t.a, t.b) for t in self.toks if t.text == f"'{z}'"), None)
        return Advice(f"There's no time zone with the name `{z}`.", (f"Do you mean `'{name}'`?" if name else "Its name is made of the part of the world and a big city there, like `'Europe/Helsinki'`.")
                      + ("" if at or not self.toks else " It isn't written in this query, so it comes from a column."), at)

    def deadlock(self) -> Advice:
        return Advice("Two transactions waited for each other: each one had a row that the other one needed. Postgres has stopped this one, so that the other one can go on.",
                      "Write `ROLLBACK;`, and try the whole transaction again. If it happens often: change the rows in the same order everywhere, for example the smallest number first.")

    def broken_off(self) -> Advice:
        return Advice("There was an error earlier in this transaction. Until its end, Postgres refuses everything, also a simple `SELECT`.",
                      "Write `ROLLBACK;`, and start again from `BEGIN;`. The real reason is the first error, further up.")

    def no_part(self, t: str) -> Advice:
        key = re.search(r"\((\w+)\) = \((.+?)\)", self.detail or self.text)
        return Advice(f"`{t}` is split into parts, and none of them takes this row" + (f": there's no part for `{key[1]}` = `{key[2]}`." if key else "."),
                      f"Make the missing part first: `CREATE TABLE … PARTITION OF {t} FOR VALUES FROM (…) TO (…);`. Then try the row again.")

    def part_overlaps(self, new: str, old: str) -> Advice:
        return Advice(f"Some values of `{new}` already belong to `{old}`. Two parts can't share a value.",
                      f"Is `{old}` the same month, with another name? Then you don't need the new one. If not, compare the dates: the `TO` of one part is the `FROM` of the next one, and a missing `+00` moves a border by some hours.")

    def part_backwards(self) -> Advice:
        return Advice("This part ends before it starts, so no row could ever go into it.", "Look at both dates. For December, the end is in January of the **next** year.")

    def key_without_split(self) -> Advice:
        lost = re.search(r'lacks column "([^"]+)"', self.detail or self.text)
        column = f"`{lost[1]}`" if lost else "the column that splits the table"
        return Advice(f"This table is split into parts, and each part only looks after its own rows. So {column} must be in the key, too.",
                      f"Write it behind the first column: `PRIMARY KEY (…, {lost[1]})`." if lost else "Add it to the `PRIMARY KEY` or to the `UNIQUE`.")

    def default_full(self, old: str) -> Advice:
        return Advice(f"Rows for the new part are already in `{old}`, the part for everything that fits nowhere else. Postgres doesn't move them by itself.",
                      f"In one transaction: take `{old}` out with `DETACH PARTITION`, make the new part, and insert the rows of `{old}` into the big table again.")

    def not_split(self, t: str) -> Advice:
        return Advice(f"`{t}` is an ordinary table in one piece, so it can't get parts.", "That's decided when a table is made: `CREATE TABLE … (…) PARTITION BY RANGE (…)`. Make a new one, and copy the rows into it.")

    def no_program(self, f: str) -> Advice:
        return Advice(f"There's no function `{f}()` in this database yet.", "Is its `CREATE FUNCTION` above this line, and did it run without an error? Then compare both names, also the part before the dot.")

    def not_for_trigger(self, f: str) -> Advice:
        return Advice(f"A trigger can only start a function that's made for triggers, and `{f}` isn't.", "Write `RETURNS trigger` in the first line of the function, and nothing between its brackets.")

    def no_return(self) -> Advice:
        return Advice("The program of your trigger came to its end without giving the row back. So Postgres doesn't know what to save, and it has changed nothing.", "Write `RETURN NEW;` before the last `END;`.")

    def no_field(self, which: str, c: str) -> Advice:
        return Advice(f"`{which.upper()}` is a row of the table with the trigger, and this table has no column `{c}`.", f"Look at the columns of this table, and write the right name behind `{which.upper()}.`.")

    def trigger_there(self, g: str, t: str) -> Advice:
        return Advice(f"`{t}` already has a trigger with the name `{g}`.", "Write `CREATE OR REPLACE TRIGGER`. Then the new one takes its place.")

    def call_it(self, f: str) -> Advice:
        return Advice(f"`{f}` is a procedure. It does some work, but it gives no value back, so it can't stand in a `SELECT`.", f"Write `CALL {f}(…);`.")

    def select_it(self, f: str) -> Advice:
        return Advice(f"`{f}` is a function, and not a procedure. `CALL` is only for procedures.", f"Write `SELECT {f}(…);`.")

    def parameter_name(self, p: str) -> Advice:
        return Advice(f"This program is already there, and its parameter has the name `{p}`. `CREATE OR REPLACE` can change the text, but not the names of the parameters.", f"Use the name `{p}` again. Or throw the old one away first, with `DROP PROCEDURE …;` or `DROP FUNCTION …;`.")

    def open_dollars(self) -> Advice:
        return Advice("The text of a program stands between two `$$`, and here, only the first one arrived.", "Is there a `$$;` after the last `END;`? If yes, then only a part of it was sent: select everything from `CREATE` to `$$;`, and press **Ctrl+Enter**.")

    def no_unique_report(self, v: str) -> Advice:
        return Advice(f"With `CONCURRENTLY`, Postgres compares the old rows of `{v}` with the new ones. For that, it has to know each row by a value that's there only once.", f"Make a unique index on such a column first: `CREATE UNIQUE INDEX ON {v} (…);`.")

    def stored_result(self, v: str) -> Advice:
        return Advice(f"`{v}` is a materialized view: the stored result of a query. Nobody can change its rows by hand.", f"Change the tables behind it, and then run `REFRESH MATERIALIZED VIEW {v};`.")

    def lock_wait(self) -> Advice:
        return Advice("Somebody else has this table or this row, and your statement didn't get it in time.",
                      "Look in `pg_stat_activity` for a connection that's `idle in transaction`. As soon as it's finished, run your statement again. It has changed nothing.")

    def cancelled(self, why: str) -> Advice:
        if why == "user request":
            return Advice("You stopped this statement, with **Ctrl+C** or with the stop button. It has changed nothing.", "Did it take so long because it waited for another window? Then finish the transaction there first.")
        return Advice("This statement took longer than allowed, so Postgres stopped it.", "Does it wait for another window with an open transaction? Or does it read much more than it needs? `EXPLAIN` shows you.")

    def not_in_order(self) -> Advice:
        return Advice("Another transaction changed the same rows in the meantime. With this strict isolation level, Postgres then stops yours.", "That's normal here. Write `ROLLBACK;`, and run the whole transaction again.")

    def not_json(self) -> Advice:
        return Advice("This text isn't JSON.", "In JSON, all names and texts have double quotes, and there's no comma after the last one: `{\"name\": \"app_open\"}`. Is it the right column?")

    def cannot_read(self, value: str, kind: str = "timestamp") -> Advice:
        says = _kind(kind)
        value = value.strip("'\"")
        if says == "yes or no":
            return self.not_a_question(kind)
        at = next(((t.a, t.b) for t in self.toks if t.text == f"'{value}'"), None)
        if "date" in says:
            m = re.match(r"\d{4}-(\d\d?)-(\d\d?)", value)
            why = "There's no such month." if m and int(m.group(1)) > 12 else "That month doesn't have this day." if m else "That's not how the database writes a date."
            return Advice(f"The database can't read `'{value}'` as {says}. {why}", "First the year, then the month, then the day: `'2026-12-31'`.", at)
        return Advice(f"The database needs {says} here, and it can't read `'{value}'` as one." if at else f"The database needs {says} here, but one of the values is `{value}`.",
                      "A number has no letters in it, and it stands without quotes. Or is it the wrong column?" if "number" in says else "", at)

    def not_a_question(self, kind: str = "") -> Advice:
        if (late := self.behind_group(self.at[0] if self.at else 0)) is not None:
            return late
        c = self.here
        like = "> 0" if "number" in _kind(kind) else "= 'anna'"
        return Advice(f"After `{self.clause(self.at[0]) if self.at else 'WHERE'}`, there must be a question with the answer yes or no. `{c}` alone isn't one." if c else "Here, there must be a question with the answer yes or no.",
                      f"Compare it with something, like `{c} {like}`." if c else "")

    def function(self, f: str, given: str = "") -> Advice | None:
        name = f.lower()
        i = next((i for i, t in enumerate(self.toks[:-1]) if t.text.lower() == name and self.toks[i + 1].text == "("), None)
        at = (self.toks[i].a, self.toks[self.on(i)].b) if i is not None else None
        if i is None:           # not a word of the query, but what DuckDB makes of it
            return self.no_brackets() if name == "contains" else None
        if name in ELSEWHERE:
            return Advice(f"PostgreSQL has no function `{name}()`. It comes from another database.", f"Here, it's {ELSEWHERE[name]}.", at)
        if name in ("generate_series", "range"):
            if (date := self.bare_date()) is not None:
                return date
            if "date" in _kind(given.split(",")[0]) and "INTERVAL" not in given.upper():
                return Advice(f"`{name}()` needs the size of a step, and for dates that's a length of time.", "Write it with its unit: `INTERVAL '1 day'`.", at)
        if name in REAL:
            kinds = [_kind(x) for x in re.split(r",\s*(?![^(]*\))", given) if x.strip()]
            if name == "count" and len(kinds) > 1:
                return Advice("`count()` takes only one column.", "To count different pairs, put the columns in brackets of their own: `count(DISTINCT (a, b))`.", at)
            if name == "round" and "double" in given.lower():
                return Advice("`round(…, 2)` only works with exact numbers. This one is a `double precision`, a number that isn't exact.", "Turn it into an exact one first: `round((…)::numeric, 2)`.", at)
            if len(kinds) == 1 and kinds[0] == "a text" and name in ("sum", "avg"):
                return Advice(f"`{name}()` needs numbers, but this column is a text.", "Is it the right column? If there are really numbers in it, turn them into numbers first: `x::numeric`.", at)
            if kinds and kinds[-1] == "a text" and name in ("date_trunc", "to_char", "extract", "date_part"):
                return Advice(f"`{name}()` needs a date, but this column is a text.", "Is it the right column? If there are really dates in it, turn them into dates first: `x::timestamp`.", at)
            if name in ("bool_or", "bool_and") and kinds != ["yes or no"]:
                inside = self.sql[self.toks[i + 2].a:self.toks[self.on(i) - 1].b] if self.on(i) > i + 2 else "x"
                return Advice(f"`{name}()` asks every row a question with yes or no, and `{inside}` isn't a question.", f"Compare it with something: `{name}({inside} = …)`.", at)
            if not kinds:
                return Advice(f"`{name}()` needs something in its brackets.", "Most of the time, it's a column.", at)
            return Advice(f"`{name}()` exists, but not for these values" + (f": you gave it {' and '.join(kinds)}." if kinds else "."), "Look at the order of the values in the brackets, and at their types.", at)
        near = difflib.get_close_matches(name, REAL, 1, 0.7)
        return Advice(f"There's no function `{name}()`.", f"Do you mean `{near[0]}()`?" if near else "", at)

    def nothing_to_count(self) -> Advice:
        return Advice("`count()` needs something in its brackets.", "Write `count(*)` to count the rows.")

    def schema(self, s: str) -> Advice | None:
        """coalesce(b.ended_at 'infinity'): PostgreSQL reads b.ended_at as a type, like in date '2027-03-01'."""
        i = self.on(self.index(self.at[0])) if self.at else len(self.toks)
        if i + 1 < len(self.toks) and self.toks[i + 1].text[0] == "'":
            name, value = self.sql[self.at[0]:self.toks[i].b], self.toks[i + 1]
            return Advice(f"Between `{name}` and `{value.text}`, something is missing.", "Is it a comma, or a sign like `=`?", (self.at[0], value.b))
        if self.toks and self.toks[0].up == "CREATE":
            return Advice(f"The schema `{s}` isn't there yet, so nothing can be made in it.", f"Make it first: `CREATE SCHEMA IF NOT EXISTS {s};`.", self.find(s))
        return Advice(f"There's no schema `{s}` in this database.", "Is it the right database? If DuckDB doesn't find a file, it makes a new, empty one with that name.")

    # ------------------------------------------------------------ CREATE, INSERT and UPDATE
    def find(self, name: str, n: int = 0) -> tuple[int, int] | None:
        """The place of a name in the query, if the message has none."""
        found = [(t.a, t.b) for t in self.toks if t.text.strip('"').lower() == name.rpartition(".")[2].lower()]
        return found[n] if n < len(found) else None

    def there_already(self, name: str, kind: str = "table") -> Advice:
        kind = next((t.text.lower() for t in self.toks if t.up in ("TABLE", "VIEW", "SCHEMA", "INDEX")), "table") if kind.lower() == "relation" else kind.lower()
        new = f"`CREATE OR REPLACE VIEW {name} AS …` changes it." if kind == "view" else f"To make it in another way, delete it first, with all its rows: `DROP TABLE {name};`." if kind == "table" else ""
        return Advice(f"There's already a {kind} with the name `{name}`.", f"Did you run this before? Then it worked the first time, and you can go on. {new}".rstrip(), self.find(name))

    def column_already(self, name: str, t: str = "") -> Advice:
        if self.toks[0].up == "CREATE" and self.find(name, 1):
            return self.named_twice(name)
        return Advice(f"{f'`{t}`' if t else 'The table'} already has a column `{name}`.", "Did you run this before? Then it worked the first time, and you can go on.", self.find(name))

    def not_in_table(self, c: str, t: str = "") -> Advice:
        columns = self.tables.get(t.lower()) or self.offers
        near = difflib.get_close_matches(c.lower(), columns, 1, 0.7)
        return Advice(f"{f'`{t}`' if t else 'The table'} has no column `{c}`.", f"Do you mean `{near[0]}`?" if near else f"Its columns are {_list(columns[:12])}." if columns else "Is there a typing mistake?", self.find(c))

    def counts(self, more: str = "", columns: str = "", values: str = "") -> Advice:
        says = f"there {'is' if columns == '1' else 'are'} {columns} column{'s' * (columns != '1')}, and {values} value{'s' * (values != '1')}" if columns else \
            "there are more values than columns" if more == "expressions" else "there are more columns than values"
        return Advice(f"Every column needs exactly one value, but here, {says}.", "Write down which columns you fill, then it's easy to compare: `INSERT INTO … (a, b) VALUES (1, 2)`.")

    # ------------------------------------------------------------ what a table refuses: keys and rules
    def key(self) -> tuple[list[str], str]:
        """Key (campaign_id, game_id)=(1, 2) already exists. -> the columns, and their values"""
        m = re.search(r"Key \((.+?)\)=\((.*)\) ", self.detail, re.S)
        if not m:
            return [], ""
        value = m[2].replace("`", "'")
        return ([m[1]] if "(" in m[1] else m[1].split(", ")), value if len(value) <= 60 else value[:59] + "…"

    def after_references(self, name: str) -> tuple[int, int] | None:
        """The place of this name behind the word REFERENCES, also in its brackets: REFERENCES promo.managers (manager_id)"""
        for i, t in enumerate(self.toks):
            if t.up == "REFERENCES":
                end = next((k for k in range(i + 1, len(self.toks)) if self.toks[k].text in (",", ")", ";")), len(self.toks))
                for k in range(i + 1, end):
                    if self.toks[k].text.strip('"').lower() == name.rpartition(".")[2].lower():
                        return self.toks[self.back(k)].a, self.toks[k].b
        return None

    def there_twice(self, rule: str) -> Advice:
        columns, value = self.key()
        if not columns:
            return Advice(f"The rule `{rule}` says that every value can be there only once, and this one would be there twice.", "Look for it in the table, and in the rows that you're writing.")
        what = f"`{columns[0]}` is the primary key, so it" if rule.endswith("_pkey") and len(columns) == 1 else f"`{columns[0]}`" if len(columns) == 1 else f"{_list(columns)} together"
        return Advice(f"{what} must be different in every row, and `{value}` is already there.",
                      f"Did an earlier run write it? Then empty the table first, or leave this row out. Or do your own new rows have it twice? In a query, `GROUP BY {', '.join(columns)} HAVING count(*) > 1` finds them.")

    def one_row_twice(self) -> Advice:
        return Advice("Two of your new rows have the same key, so both want to change the same row, and the database doesn't know which one is right.",
                      "Keep one row for each key before you write, for example the newest one: `DISTINCT ON (…)`, or `row_number()` with `WHERE n = 1`.")

    def twice_already(self) -> Advice:
        columns, value = self.key()
        if not columns:
            return Advice("Some values are already in the table more than once, so this rule can't start.", "Find them with `GROUP BY … HAVING count(*) > 1`, and repair these rows first.")
        return Advice(f"The rule can't start, because the table already breaks it: `{value}` is in {_list(columns)} more than once.",
                      f"Find all of them with `GROUP BY {', '.join(columns)} HAVING count(*) > 1`, repair these rows, and try it again.")

    def points_nowhere(self, t: str) -> Advice:
        columns, value = self.key()
        to = re.search(r'is not present in table "([^"]+)"', self.detail)
        if not columns or not to:
            return Advice(f"A row in `{t}` points to something that doesn't exist in the other table.", "Fill the other table first, or look at the number again.")
        return Advice(f"{_list([f'{t}.{c}' for c in columns])} must point to a row in `{to[1]}`, and there's no `{value}`.",
                      f"Is `{to[1]}` still empty, or does this row come later? Fill `{to[1]}` first. If not, the value is wrong: compare it with the ones in `{to[1]}`.")

    def still_needed(self, t: str, other: str) -> Advice:
        columns, value = self.key()
        which = f"({_list(columns)} = `{value}`) " if columns else ""
        return Advice(f"Rows in `{other}` still point to this row of `{t}` {which}".rstrip() + ". Without it, they would point to nothing.",
                      f"First delete those rows in `{other}`, or let them point to another one. Then this works, too.")

    def empty(self, c: str, t: str = "") -> Advice:
        return Advice(f"`{f'{t}.' if t else ''}{c}` can't be empty (`NOT NULL`), and one of your rows has nothing there.",
                      f"Is `{c}` in the list of columns of your `INSERT`? If its value comes from a query or a `LEFT JOIN`, then that has found nothing for this row.")

    def breaks_rule(self, t: str, rule: str) -> Advice:
        column = m[1] if (m := re.fullmatch(rf"{re.escape(t)}_(.+)_check\d*", rule)) else ""
        row = re.search(r"Failing row contains \((.*)\)", self.detail, re.S)
        shown = f" This is the row: `{row[1][:120].replace('`', chr(39))}`." if row else ""
        return Advice(f"`{t}` has a rule{f' for `{column}`' if column else f' with the name `{rule}`'} (a `CHECK`), and one of your rows breaks it.{shown}",
                      "Read the rule again: it stands behind the word `CHECK` in the `CREATE TABLE`. Is the row wrong, or is the rule too strict?")

    def old_rows(self, rule: str, t: str) -> Advice:
        if "null values" in self.text:
            return Advice(f"`{t}.{rule}` is empty in some rows that are already there, so it can't become `NOT NULL`.",
                          f"Fill them first: `UPDATE {t} SET {rule} = … WHERE {rule} IS NULL;`. Is it a new column? Then give it a `DEFAULT`.")
        return Advice(f"The rule can't start, because some rows in `{t}` already break it.", "You find them with the opposite of your rule: `WHERE NOT (…)`. Repair them, and try it again.")

    def own_number(self, c: str) -> Advice:
        made = "is a generated column" in self.detail
        return Advice(f"The database {'calculates' if made else 'gives'} `{c}` {'itself' if made else 'its numbers itself'} (`GENERATED ALWAYS`), but your query brings a value, too.",
                      f"Don't change it. Nobody has to know this {'value' if made else 'number'}, so it can stay as it is." if "updated" in self.text else
                      f"Leave `{c}` out, and write down which columns you fill: `INSERT INTO … (a, b)`.", self.find(c))

    def first_of_each(self) -> Advice:
        m = re.search(r"\bDISTINCT\s+ON\s*\(([^()]+)\)", self.sql, re.I)
        first = " ".join(m[1].split()) if m else ""
        return Advice("`DISTINCT ON` keeps the first row of each group. So the rows must be sorted by the group first, and then by the thing that decides which one is the first.",
                      f"Start with the same columns: `ORDER BY {first or '…'}, …`.")

    def needed_by(self, name: str = "") -> Advice:
        tables = list(dict.fromkeys(re.findall(r"^constraint .+? on table (\S+) depends on", self.detail, re.M)))
        views = list(dict.fromkeys(re.findall(r"^(?:materialized )?view (\S+) depends on", self.detail, re.M)))
        if not tables and not views:
            return Advice(f"Something else still needs {f'`{name}`' if name else 'this table'}. The lines below the message say what it is.", "Drop that first.")
        needed = [name] if name else list(dict.fromkeys(re.findall(r" depends on (?:materialized )?\w+ (\S+)$", self.detail, re.M)))
        listed = re.search(r"\bDROP\s+TABLE\s+(?:IF\s+EXISTS\s+)?([\w.\", ]+?)\s*(?:RESTRICT\s*)?(?:;|$)", self.sql, re.I)
        away = list(dict.fromkeys([*tables, *(re.split(r"\s*,\s*", listed[1]) if listed else needed)]))
        first = [f"`DROP VIEW {', '.join(views)};`"] * bool(views) + [f"`DROP TABLE {', '.join(away)};`"] * bool(tables)
        return Advice(f"{_list([*views, *tables])} still need{'s' * (len(views) + len(tables) == 1)} {_list(needed)}.",
                      f"Drop {'the view' if len(views) == 1 else 'the views' if views else 'them together, in one line'}{' first' * bool(views)}: {first[0]}{f', and then the tables: {first[1]}' if len(first) > 1 else ''}. With `CASCADE`, everything in this list goes at once, so read it before you use that.")

    def no_unique(self, t: str) -> Advice:
        return Advice(f"A foreign key must point to a column that is different in every row. In `{t}`, no rule says that about this column.",
                      f"Point to the primary key of `{t}`, or make the column `UNIQUE` there. Does the key of `{t}` have two columns? Then point to both of them.")

    def two_keys(self, t: str) -> Advice:
        names = re.findall(r"[(,]\s*\"?(\w+)\"?\s+[^,()]*(?:\([^()]*\)[^,()]*)?\bPRIMARY\s+KEY\b", self.sql, re.I)
        pair = f"`PRIMARY KEY ({', '.join(names)})`" if len(names) > 1 else "`PRIMARY KEY (a, b)`"
        return Advice(f"A table has only one primary key, and `{t}` would have two.", f"Should the columns be the key together? Then write it once, on its own line at the end: {pair}.", self.find("PRIMARY", 1))

    def other_type(self) -> Advice:
        m = re.search(r'Key columns "(.+?)" and "(.+?)" are of incompatible types: (.+?) and (.+?)\.?$', self.detail, re.M)
        if not m:
            return Advice("The two columns of a foreign key need the same type.", "Look at both `CREATE TABLE`s, and compare the types.")
        return Advice(f"`{m[1]}` has the type `{m[3]}`, but it points to `{m[2]}` with the type `{m[4]}`.", f"Give both the same type. Here, it's probably `{m[4]}`.", self.find(m[1]))

    def not_here(self, c: str) -> Advice:
        name = lambda i: self.toks[i].text.strip('"').lower()            # noqa: E731
        own = any(name(i) == c.lower() and self.toks[i - 1].text in ("(", ",") and self.toks[i + 1].text not in (",", ")") for i in range(1, len(self.toks) - 1))
        lost = not own and any(c.lower() in re.split(r'[\s,"]+', m.lower()) for m in re.findall(r"\bFOREIGN\s+KEY\s*\(([^()]*)\)", self.sql, re.I))
        at = None if lost else self.after_references(c)
        if at:
            return Advice(f"The table that you point to has no column `{c}`.", "Look at its `CREATE TABLE`. Without the brackets, `REFERENCES` takes the primary key of that table.", at)
        return Advice(f"The key needs a column `{c}`, and this table has none.", "Is there a typing mistake? Every column first needs a line of its own, with a name and a type.", self.find(c))

    def not_alone(self) -> Advice:
        m = re.search(r'Table "(.+?)" references "(.+?)"', self.detail)
        a, b = (m[1], m[2]) if m else ("…", "…")
        return Advice(f"{f'`{a}` points to `{b}`' if m else 'Another table points to this one'}, so you can't empty this table alone.",
                      f"If both of them should be empty, write both names: `TRUNCATE {b}, {a};`.")

    def named_twice(self, c: str) -> Advice:
        return Advice(f"The column `{c}` stands twice in this list.", "Delete one of them, or give it another name.", self.find(c, 1))

    def too_early(self, c: str) -> Advice:
        """SELECT cast(stak AS int) AS stak: the only `stak` that DuckDB knows is the new name behind AS."""
        ts = self.toks
        at = next(((t.a, t.b) for i, t in enumerate(ts) if t.text.strip('"').lower() == c.lower() and not (i and ts[i - 1].up == "AS")), None)
        if at and (i := self.index(at[0])) and ts[i - 1].text in ARROWS:
            return self.json_key(i)
        behind = self.new_name(c, at[0]) if at else ""
        if any(t.text.strip('"').lower() == c.lower() for t in tokens(behind)):
            near = difflib.get_close_matches(c.lower(), [x for columns in self.tables.values() for x in columns], 1, 0.7)
            return Advice(f"Your tables have no column `{c}`. The only `{c}` is the new name that you write after `AS`, and that doesn't exist yet.", f"Do you mean `{near[0]}`?" if near else "Look for a typing mistake in the first one.", at)
        return Advice(f"`{c}` is a new name from the same `SELECT`, but it comes later in the list.", "Move it before this column" + (f", or write the whole thing again: `{behind}`." if behind else "."), at)

    def zero(self) -> Advice:
        found = [i for i, t in enumerate(self.toks) if t.text in ("/", "%")]
        at = None
        if len(found) == 1 and 0 < found[0] < len(self.toks) - 1:
            under = found[0] + 1
            at = self.toks[self.back(found[0] - 1)].a, self.toks[self.pair(under) if self.toks[under].text == "(" else self.on(under)].b
        return Advice("In at least one row, something is divided by 0.", "`nullif(x, 0)` turns the 0 into `NULL`. Then the result is `NULL`, too, and the query goes on: `a / nullif(b, 0)`.", at)

    def only_reads(self, what: str) -> Advice:
        first = self.toks[0] if self.toks else None
        return Advice(f"The game only reads from your database, so `{what}` isn't allowed in this file.", "Leave only the `SELECT` in it. Run everything else in DBeaver.", (first.a, first.b) if first and first.up == what.split()[0] else None)


# These rules read the message and its DETAIL, and that's enough. The query only makes the answer a little better.
ALONE = {"time_zone", "union", "deadlock", "broken_off", "lock_wait", "cancelled", "not_in_order", "no_cast", "there_twice", "one_row_twice", "twice_already", "points_nowhere", "still_needed", "empty", "breaks_rule", "old_rows", "own_number", "first_of_each", "needed_by", "no_unique",
         "two_keys", "other_type", "not_here", "not_alone",
         "no_part", "part_overlaps", "part_backwards", "key_without_split", "default_full", "not_split",
         "ambiguous", "no_program", "not_for_trigger", "no_return", "no_field", "trigger_there", "call_it", "select_it", "parameter_name", "open_dollars", "no_unique_report", "stored_result"}
# The words of PostgreSQL and of DuckDB -> what to do with them. The names in the groups are the arguments.
RULES = [(re.compile(rule, re.I), call) for rule, call in (
    (r"unterminated (?:quoted string|string literal|quoted identifier)", "open_text"),
    (r"duplicate key value violates unique constraint \"(?P<rule>[^\"]+)\"", "there_twice"),
    (r"ON CONFLICT DO UPDATE command cannot affect row a second time", "one_row_twice"),
    (r"could not create unique index", "twice_already"),
    (r"insert or update on table \"(?P<t>[^\"]+)\" violates foreign key constraint", "points_nowhere"),
    (r"update or delete on table \"(?P<t>[^\"]+)\" violates foreign key constraint .+ on table \"(?P<other>[^\"]+)\"", "still_needed"),
    (r"null value in column \"(?P<c>[^\"]+)\"(?: of relation \"(?P<t>[^\"]+)\")? violates not-null constraint", "empty"),
    (r"new row for relation \"(?P<t>[^\"]+)\" violates check constraint \"(?P<rule>[^\"]+)\"", "breaks_rule"),
    (r"(?:check constraint|column) \"(?P<rule>[^\"]+)\" of relation \"(?P<t>[^\"]+)\" (?:is violated by some row|contains null values)", "old_rows"),
    (r"cannot insert a non-DEFAULT value into column \"(?P<c>[^\"]+)\"|column \"(?P<c2>[^\"]+)\" can only be updated to DEFAULT", "own_number"),
    (r"SELECT DISTINCT ON expressions must match initial ORDER BY expressions", "first_of_each"),
    (r"cannot drop (?:table|view|schema|column \S+ of table|materialized view) (?P<name>\S+) because other objects depend on it", "needed_by"),
    (r"cannot drop desired object\(s\) because other objects depend on them", "needed_by"),
    (r"there is no unique constraint matching given keys for referenced table \"(?P<t>[^\"]+)\"", "no_unique"),
    (r"multiple primary keys for table \"(?P<t>[^\"]+)\" are not allowed", "two_keys"),
    (r"foreign key constraint \"[^\"]+\" cannot be implemented", "other_type"),
    (r"column \"(?P<c>[^\"]+)\" (?:referenced in foreign key constraint|named in key) does not exist", "not_here"),
    (r"cannot truncate a table referenced in a foreign key constraint", "not_alone"),
    (r"syntax error (?:at or near|at end)", "syntax"),
    (r"column (?:with name )?\"(?P<name>[^\"]+)\"(?: of relation \"(?P<t>[^\"]+)\")? already exists", "column_already"),
    (r"(?P<kind>relation|table|view|schema)(?: with name)? \"?(?P<name>[^\"]+?)\"? already exists", "there_already"),
    (r"column \"(?P<c>[^\"]+)\" of relation \"(?P<t>[^\"]+)\" does not exist", "not_in_table"),
    (r"table \"(?P<t>[^\"]+)\" does not have a column with name \"(?P<c>[^\"]+)\"", "not_in_table"),
    (r"Referenced update column (?P<c>\S+) not found in table", "not_in_table"),
    (r"INSERT has more (?P<more>expressions|target columns) than", "counts"),
    (r"(?:has|expected) (?P<columns>\d+) columns but (?P<values>\d+) values were supplied", "counts"),
    (r"column \"(?P<c>[^\"]+)\" specified more than once|Duplicate column name \"(?P<c2>[^\"]+)\"", "named_twice"),
    (r"Column \"(?P<c>[^\"]+)\" referenced that exists in the SELECT clause", "too_early"),
    (r"argument of (?:WHERE|AND|OR|NOT|HAVING|JOIN/ON|CASE/WHEN) must be type boolean, not type (?P<kind>.+)", "not_a_question"),
    (r"Could not convert string .+ to BOOL", "not_a_question"),
    (r"(?:Table|Values list) \"(?P<t>[^\"]+)\" does not have a column named \"(?P<c>[^\"]+)\"", "column"),
    (r"(?:Referenced )?column \"(?P<c>[^\"]+)\" (?:does not exist|not found in FROM clause|was not found because the FROM clause is missing)", "column"),
    (r"column (?P<t>\w+)\.\"?(?P<c>[^\"\s]+)\"? does not exist", "column"),
    (r"(?:Ambiguous reference to column name|column reference) \"(?P<c>[^\"]+)\"", "ambiguous"),
    (r"(?:Referenced table|missing FROM-clause entry for table|invalid reference to FROM-clause entry for table) \"(?P<t>[^\"]+)\"", "no_source"),
    (r"(?:relation|table|view) \"(?P<t>[^\"]+)\" does not exist(?! because)", "table"),
    (r"Circular reference to CTE \"(?P<t>[^\"]+)\"", "itself"),
    (r"SELECT clause without selection list", "nothing_selected"),
    (r"Chained comparisons are not supported", "chained"),
    (r"\* expression without FROM clause|SELECT \* with no tables specified", "no_from"),
    (r"(?:Type with name |type \")(?P<name>[\w.]+)\"? does not exist", "no_type"),
    (r"(?:Table|View) with name \"?(?P<t>[\w.]+)\"? does not exist", "table"),
    (r"column \"(?P<c>[^\"]+)\" must appear in the GROUP BY clause", "not_grouped"),
    (r"(?P<clause>WHERE|GROUP BY|ON) clause cannot contain aggregates", "sum_in"),
    (r"aggregate functions are not allowed in (?P<clause>WHERE|GROUP BY|JOIN conditions|FILTER)", "sum_in"),
    (r"(?P<clause>WHERE|HAVING|GROUP BY) clause cannot contain window functions", "window_in"),
    (r"window functions are not allowed in (?P<clause>WHERE|HAVING|GROUP BY)", "window_in"),
    (r"aggregate function calls cannot contain window function calls|window function calls cannot be nested", "window_in_window"),
    (r"aggregate function calls cannot be nested", "nested"),
    (r"window function (?P<f>\w+) requires an OVER clause|Window functions are not supported here", "window_alone"),
    (r"more than one row returned by a subquery", "many_rows"),
    (r"subquery returns \d+ columns|subquery must return only one column|subquery has too many columns", "many_columns"),
    (r"each (?:UNION|EXCEPT|INTERSECT) query must have the same number of columns|Set operations can only apply to expressions with the same number", "union"),
    (r"(?:UNION|EXCEPT|INTERSECT) types (?P<a>.+?) and (?P<b>.+?) cannot be matched", "union_types"),
    (r"table name \"(?P<t>[^\"]+)\" specified more than once|duplicate alias \"(?P<t2>[^\"]+)\"", "twice"),
    (r"(?P<clause>GROUP BY|ORDER BY) (?:position \d+ is not in select list|term out of range)", "out_of_range"),
    (r"for SELECT DISTINCT, ORDER BY expressions must appear", "distinct_order"),
    (r"operator does not exist: (?P<a>[\w \[\]]+?) (?P<sign>[^\w\s]+|~~\*?) (?P<b>[\w \[\]]+)", "compare"),
    (r"Cannot compare values of type (?P<a>.+?) and (?:values of )?type (?P<b>[\w(), ]+?)(?: -|$|\n)", "compare"),
    (r"invalid input syntax for type jsonb?\b|Malformed JSON", "not_json"),
    (r"invalid input syntax for type (?P<kind>[\w ]+): \"(?P<value>.*?)\"", "cannot_read"),
    (r"date/time field value out of range: \"(?P<value>.*?)\"", "cannot_read"),
    (r"(?:invalid )?(?P<kind>timestamp|date) field (?:value out of range|format): \"(?P<value>.*?)\"", "cannot_read"),
    (r"Could not convert string [\"'](?P<value>.*?)[\"'] to (?P<kind>\w+)", "cannot_read"),
    (r"Unimplemented type for cast \((?P<a>.+?) -> (?P<b>.+?)\)", "no_cast"),
    (r"(?:argument types '|function call \")(?P<sign>[^\w\s(]+)\((?P<given>.*?)\)['\"]", "operator"),
    (r"function (?P<f>\w+\.\w+)\(.*\) does not exist", "no_program"),
    (r"function (?P<f>\w+)\((?P<given>.*)\) does not exist", "function"),
    (r"function (?P<f>[\w.]+) must return type trigger", "not_for_trigger"),
    (r"control reached end of trigger procedure without RETURN", "no_return"),
    (r"record \"(?P<which>new|old)\" has no field \"(?P<c>[^\"]+)\"", "no_field"),
    (r"trigger \"(?P<g>[^\"]+)\" for relation \"(?P<t>[^\"]+)\" already exists", "trigger_there"),
    (r"(?P<f>[\w.]+)\(.*\) is a procedure", "call_it"),
    (r"(?P<f>[\w.]+)\(.*\) is not a procedure", "select_it"),
    (r"cannot change name of input parameter \"(?P<p>[^\"]+)\"", "parameter_name"),
    (r"unterminated dollar(?:-quoted string| quote)", "open_dollars"),
    (r"cannot refresh materialized view \"(?P<v>[^\"]+)\" concurrently", "no_unique_report"),
    (r"cannot change materialized view \"(?P<v>[^\"]+)\"", "stored_result"),
    (r"Function with name (?P<sign>[^\w\s\"]+) does not exist", "no_sign"),
    (r"Function with name \"?(?P<f>\w+)\"? does not exist", "function"),
    (r"No function matches the given name and argument types '(?P<f>\w+)\((?P<given>.*?)\)'", "function"),
    (r"for the function call \"(?P<f>\w+)\((?P<given>.*?)\)\"", "function"),
    (r"no partition of relation \"(?P<t>[^\"]+)\" found for row", "no_part"),
    (r"partition \"(?P<new>[^\"]+)\" would overlap partition \"(?P<old>[^\"]+)\"", "part_overlaps"),
    (r"empty range bound specified for partition", "part_backwards"),
    (r"unique constraint on partitioned table must include all partitioning columns", "key_without_split"),
    (r"updated partition constraint for default partition \"(?P<old>[^\"]+)\" would be violated", "default_full"),
    (r"\"(?P<t>[^\"]+)\" is not partitioned", "not_split"),
    (r"deadlock detected", "deadlock"),
    (r"current transaction is aborted, commands ignored", "broken_off"),
    (r"canceling statement due to lock timeout|could not obtain lock on", "lock_wait"),
    (r"canceling statement due to (?P<why>user request|statement timeout)", "cancelled"),
    (r"could not serialize access", "not_in_order"),
    (r"division by zero", "zero"),
    (r"(?:Unknown TimeZone '|time zone \")(?P<z>[^'\"]+)(?:'|\" not recognized)", "time_zone"),
    (r"count\(\*\) must be used to call a parameterless aggregate", "nothing_to_count"),
    (r"schema(?: with name)? \"?(?P<s>[^\"\s]+)\"? does not exist", "schema"),
    (r"cannot execute (?P<what>[A-Z ]+?) in a read-only transaction", "only_reads"),
)]


def _under(shown: str, column: int) -> int:
    """The letter above a column of the terminal. An emoji is two columns wide, and an accent on its own has none."""
    at = 0
    for i, letter in enumerate(shown):
        if at >= column:
            return i
        at += 0 if unicodedata.combining(letter) else 2 if unicodedata.east_asian_width(letter) in "WF" else 1
    return len(shown)


def _place(sql: str, text: str) -> tuple[int, int] | None:
    """DuckDB draws the place under the line: LINE 3: …, and small signs below. A long line is cut at its start and its end."""
    lines = text.split("\n")
    n = next((i for i, line in enumerate(lines) if re.match(r"LINE \d+: ", line) and i + 1 < len(lines) and lines[i + 1].strip(" ^") == "" and "^" in lines[i + 1]), None)
    if n is None:
        return None
    head = re.match(r"LINE (\d+): ", lines[n])
    shown, signs = lines[n][head.end():], lines[n + 1][head.end():]
    a = _under(shown, signs.index("^"))
    size = _under(shown, signs.index("^") + signs.count("^")) - a
    rows = sql.split("\n")
    number = int(head.group(1)) - 1
    if number >= len(rows):
        return None
    start = sum(len(r) + 1 for r in rows[:number])
    if shown.startswith("..."):
        seen = shown[3:-3] if shown.endswith("...") else shown[3:]
        cut = rows[number].find(seen)
        if cut < 0:
            return None
        a += cut - 3
    return (start + a, start + a + size) if 0 <= a <= len(rows[number]) else None


def _lines(sql: str, a: int, b: int) -> list[dict]:
    """The line with the mistake, and the one before it. The places are counted like in JavaScript."""
    rows = sql.split("\n")
    n = sql.count("\n", 0, a)
    start = sum(len(r) + 1 for r in rows[:n])
    row, x, y = rows[n].rstrip("\r"), a - start, min(b - start, len(rows[n].rstrip("\r")))
    if len(row) > 150:
        cut = max(0, min(x - 40, len(row) - 150))
        row, x, y = ("…" if cut else "") + row[cut:cut + 150] + ("…" if cut + 150 < len(row) else ""), x - cut + bool(cut), min(y - cut, 150) + bool(cut)
    wide = lambda text: len(text.encode("utf-16-le")) // 2          # noqa: E731
    out = [{"n": n, "text": rows[n - 1].rstrip("\r")[:150]}] if n and rows[n - 1].strip() else []
    return [*out, {"n": n + 1, "text": row, "from": wide(row[:x]), "to": max(wide(row[:y]), wide(row[:x]) + 1)}]


def tables_of(con) -> Callable[[], dict[str, list[str]]]:
    """Every table of a connection (psycopg or DuckDB) with its columns. It's only asked when an explanation needs them."""
    def ask() -> dict[str, list[str]]:
        out: dict[str, list[str]] = {}
        for schema, table, column in con.execute("SELECT table_schema, table_name, column_name FROM information_schema.columns "
                                                 "WHERE table_schema NOT IN ('information_schema', 'pg_catalog') ORDER BY table_schema, table_name, ordinal_position").fetchall():
            out.setdefault((table if schema in ("public", "main") else f"{schema}.{table}").lower(), []).append(column)
        return out
    return ask


def explain(sql: str, error, tables: Callable[[], dict[str, list[str]]] | None = None) -> dict | None:
    """What the page shows next to the original message: {"what", "fix", "lines"}. None if there's nothing useful to say.

    `error` is the text of DuckDB, or an error of psycopg, which knows the place. `tables` gives the real tables with their columns."""
    try:
        return _explain(sql, error, tables)
    except Exception:  # noqa: BLE001 - an explanation is a gift. If it breaks, the original message is still there
        return None


def _explain(sql: str, error, tables: Callable[[], dict[str, list[str]]] | None) -> dict | None:
    found = advise(sql, error, tables)
    if found is None:
        return None
    said, at = found
    return {"what": said.what if said else "", "fix": said.fix if said else "", "lines": _lines(sql, *at) if at else []}


def advise(sql: str, error, tables: Callable[[], dict[str, list[str]]] | None = None) -> tuple[Advice | None, tuple[int, int] | None] | None:
    """What's wrong, and the place in the query. pasted.py uses the place on its own: there, the query can be a part of a script."""
    diag = getattr(error, "diag", None)
    if diag is not None and diag.message_primary:
        text = diag.message_primary
        if diag.message_hint and "reference the column" in diag.message_hint:
            text += "\nCandidate bindings: " + diag.message_hint
        at = int(diag.statement_position) - 1 if diag.statement_position else None
        place = (at, at) if at is not None else None
    else:
        text = str(error)
        place = _place(sql, text)
    case = Case(sql, text, place, tables, getattr(diag, "message_detail", None) or "")
    said = None
    quote = next((t for t in case.toks if t.text == "`"), None)
    if quote and re.search("syntax error|operator does not exist", text):       # for PostgreSQL, ` is a sign like +, so it complains much later
        case.place, text = (quote.a, quote.a), "syntax error at or near"
    for rule, call in RULES:
        if (case.toks or call in ALONE) and (m := rule.search(text)):
            said = getattr(case, call)(**{k.rstrip("2"): v for k, v in m.groupdict().items() if v is not None})
            break
    at = said.at if said and said.at else case.at
    return (said, at) if said or at else None
