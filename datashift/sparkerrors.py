"""Spark's errors in plain words, for the logs that the player pastes (pasted.py). The checks never start Spark themselves.

Spark has two languages. For SQL, this file turns Spark's words into the ones of PostgreSQL, and sqlerrors.py does the rest.
The DataFrame way (.where, .groupBy, .agg) has rules of its own. They look at the player's script, and nothing runs.
"""
from __future__ import annotations

import ast
import difflib
import re
from collections.abc import Callable
from types import SimpleNamespace

from . import sqlerrors
from .sqlerrors import Advice, _list

METHODS = ("agg alias cache coalesce collect columns count createOrReplaceTempView crossJoin describe distinct drop dropDuplicates dropna dtypes explain fillna filter first groupBy "
           "head join limit orderBy persist printSchema repartition sample schema select selectExpr show sort subtract summary tail take toPandas transform union unionByName "
           "unpersist where withColumn withColumnRenamed withWatermark write writeStream").split()
GROUPS = "agg avg count max mean min pivot sum".split()
FUNCTIONS = ("abs array avg broadcast cast ceil coalesce col collect_list collect_set concat concat_ws count count_distinct current_date current_timestamp date_add date_format date_sub "
             "date_trunc datediff dayofmonth dayofweek dense_rank desc explode expr first floor from_json greatest hour input_file_name isnull lag last lead least length lit lower max max_by "
             "mean min min_by month percentile_approx quarter rank regexp_extract regexp_replace round row_number size split sqrt struct substring sum to_date to_json to_timestamp trim "
             "try_divide unix_timestamp upper when window year").split()
FORMATS = ["parquet", "csv", "json", "orc", "text", "kafka", "delta", "jdbc", "avro", "iceberg"]
MODES = ["append", "overwrite", "ignore", "error", "errorifexists", "default"]
OWN = {"sum": "sum", "max": "greatest", "min": "least", "abs": "abs", "round": "round", "len": "length"}         # Python's functions -> the ones of Spark

# Spark's words -> the ones of PostgreSQL, for a query in spark.sql("…").
SQL = [(re.compile(rule, re.S), words) for rule, words in (
    (r"\[PARSE_SYNTAX_ERROR\] Syntax error at or near end of input", "syntax error at end of input"),
    (r"\[PARSE_SYNTAX_ERROR\] Syntax error at or near '(.+?)'(?=[.:])", 'syntax error at or near "{0}"'),
    (r"\[UNRESOLVED_COLUMN[.\w]*\] .+? with name (`.+?`) cannot be resolved", 'column "{0}" does not exist'),
    (r"\[TABLE_OR_VIEW_NOT_FOUND\] The table or view (`.+?`) cannot be found", 'relation "{0}" does not exist'),
    (r"\[MISSING_AGGREGATION\] The non-aggregating expression \"(.+?)\" is based", 'column "{0}" must appear in the GROUP BY clause or be used in an aggregate function'),
    (r"\[AMBIGUOUS_REFERENCE\] Reference (`.+?`) is ambiguous", 'column reference "{0}" is ambiguous'),
    (r"\[UNRESOLVED_ROUTINE\] Cannot resolve routine (`.+?`)", "function {0}() does not exist"),
    (r"\[INVALID_WHERE_CONDITION\] .+? contains invalid expressions: (sum|count|avg|mean|min|max)\(", "aggregate functions are not allowed in WHERE"),
    (r"\[WINDOW_FUNCTION_NOT_ALLOWED_IN_CLAUSE\] .+? inside (WHERE|HAVING|GROUP BY) clause", "window functions are not allowed in {0}"),
    (r"\[DATATYPE_MISMATCH\.FILTER_NOT_BOOLEAN\] Cannot resolve \"(.+?)\" .+? of type \"(\w+)\" is not", "argument of WHERE must be type boolean, not type {1}"),
    (r"\[NUM_COLUMNS_MISMATCH\] (UNION|EXCEPT|INTERSECT) can only", "each {0} query must have the same number of columns"),
)]


def explain(said: str, more: list[str], source: str, line: int, queries: Callable) -> tuple[str, Advice | None, tuple[int, int] | None]:
    """The words of Spark without the noise around them, what they mean, and the place in the player's script.

    `line` is the player's own line in the traceback, and `queries` finds the SQL in a script, with the place of every letter."""
    text = "\n".join([said, *more])
    java = re.search(r"^: (.+)$", text, re.M) if said.startswith("py4j.") else None
    words = java[1] if java else next((m[0] for m in re.finditer(r"\[[A-Z][A-Z_]+(?:\.[A-Z_]+)?\] [^\n]+", text)), said.partition(": ")[2] or said)
    words = re.sub(r" SQLSTATE: .*", "", words)
    job = Job(source, line)
    if not java and (found := _sql(text, job, queries)):
        return words, *found
    for rule, call in RULES:
        if (m := rule.search(text)) and (advice := getattr(job, call)(*(g for g in m.groups() if g is not None))):
            return words, advice, _marked(text, job, queries) or advice.at
    return words, None, None


def _name(shown: str) -> str:
    """`b`.`stak` -> stak"""
    return shown.replace("`", "").rpartition(".")[2]


def _names(shown: str) -> list[str]:
    return [_name(x) for x in shown.split(", ") if x.strip()]


def _near(name: str, names) -> str:
    return next(iter(difflib.get_close_matches(name, [n for n in names if n != name], 1, 0.7)), "")


def _query(job: Job, queries: Callable):
    """The query that this line gives to spark.sql(…), if it does."""
    return next(iter(queries(job.source, job.line, True)), None) if job.stmt and re.search(r"\.sql\s*\(", job.code(job.stmt)) else None


def _marked(text: str, job: Job, queries: Callable) -> tuple[int, int] | None:
    """While a query runs, Spark shows the part that stopped it: the line, and ^^^ under it."""
    m = re.search(r"== SQL \(line (\d+), position \d+\) ==\n(.*)\n( *)(\^+)", text)
    query = _query(job, queries) if m else None
    rows = query.text.split("\n") if query else []
    if not query or int(m[1]) > len(rows) or rows[int(m[1]) - 1].rstrip() != m[2].rstrip():
        return None
    at = sum(len(r) + 1 for r in rows[:int(m[1]) - 1]) + len(m[3])
    return query.places[at][0], query.places[at + len(m[4]) - 1][1]


def _sql(text: str, job: Job, queries: Callable) -> tuple[Advice, tuple[int, int] | None] | None:
    """An error in spark.sql("…"). The message counts the lines of the query, and it starts to count the letters with 0."""
    query = _query(job, queries)
    if not query:
        return None
    for rule, words in SQL:
        if m := rule.search(text):
            break
    else:
        return None
    sql = query.text.replace("`", '"')          # Spark's quotes for a name. The letters keep their places
    place = re.search(r"\(?line (\d+),? pos (\d+)\)?", text)
    at = None
    if place:
        rows = sql.split("\n")
        n = int(place[1]) - 1
        at = sum(len(r) + 1 for r in rows[:n]) + int(place[2]) if n < len(rows) else None
    names = [_name(g) for g in m.groups()] or [""]
    toks = sqlerrors.tokens(sql)
    if at is not None and any(t.a <= at < t.b and t.text == "&&" for t in toks):          # Spark points at the second one
        words = "operator does not exist: integer && integer"
    if at is None or any(t.a == at and t.up in ("SELECT", "WITH") for t in toks):           # some messages only know the start of the query
        case = sqlerrors.Case(sql, "", None, None)
        spots = [t.a for t in toks if t.text.strip('"').lower() == names[0].lower() and ("WHERE" not in words or case.clause(t.a) == "WHERE")]
        at = spots[0] if spots else at
    offers = re.search(r"Did you mean one of the following\? \[(.+?)\]", text)
    hint = 'reference the column ' + ", ".join(f'"{n}"' for n in _names(offers[1])) if offers else None
    error = SimpleNamespace(diag=SimpleNamespace(message_primary=words.format(*names), message_hint=hint, statement_position=str(at + 1) if at is not None else None))
    advice, spot = sqlerrors.advise(sql, error, lambda: {v: [] for v in job.views()}) or (None, None)
    if not advice:
        return None
    if both := re.search(r"is ambiguous, could be: \[(`\w+`\.`\w+`)", text):
        advice = advice._replace(fix=f"Write the table before it, like `{both[1].replace('`', '')}`.")
    return advice, (query.places[spot[0]][0], query.places[max(spot[0], spot[1] - 1)][1]) if spot else None


class Job:
    """The player's script, and the statement where Spark stopped."""

    def __init__(self, source: str, line: int) -> None:
        self.source, self.line, self.rows = source, line, source.split("\n")
        self.starts = [0]
        for row in self.rows:
            self.starts.append(self.starts[-1] + len(row) + 1)
        self.tree = ast.parse(source)
        here = [n for n in ast.walk(self.tree) if isinstance(n, ast.stmt) and n.lineno <= line <= n.end_lineno]
        self.stmt = max(here, key=lambda n: (n.lineno, n.col_offset), default=None)

    # ------------------------------------------------------------ the script
    def span(self, node) -> tuple[int, int]:
        place = lambda n, col: self.starts[n - 1] + len(self.rows[n - 1].encode("utf-8")[:col].decode("utf-8", "ignore"))       # noqa: E731
        return place(node.lineno, node.col_offset), place(node.end_lineno, node.end_col_offset)

    def code(self, node) -> str:
        return self.source[slice(*self.span(node))]

    def nodes(self, *kinds) -> list:
        return [n for n in ast.walk(self.stmt) if isinstance(n, kinds)] if self.stmt else []

    def names(self) -> set[str]:
        return {n.id for n in self.nodes(ast.Name)}

    def views(self) -> list[str]:
        return re.findall(r"create(?:OrReplace)?(?:Global)?TempView\(\s*['\"](\w+)", self.source)

    def word(self, name: str) -> tuple[int, int] | None:
        """Where a name stands in this statement: in a text ("stak", "stak > 5"), or behind a point (bets.stak). The one that's nearest to the line counts."""
        found = []
        for n in self.nodes(ast.Constant, ast.Attribute):
            a, b = self.span(n)
            if isinstance(n, ast.Attribute):
                found += [(b - len(name), b)] if n.attr == name else []
            elif isinstance(n.value, str):
                found += [(a + m.start(), a + m.end()) for m in re.finditer(rf"(?<![\w.]){re.escape(name)}(?!\w)", self.source[a:b])]
        return min(found, key=lambda at: (abs(self.source.count("\n", 0, at[0]) + 1 - self.line), at), default=None)

    def call(self, *names: str) -> tuple[int, int] | None:
        """The place of a method: .write.parquet(…). It marks the name with its brackets, if they end in the same line."""
        for n in self.nodes(ast.Call):
            if isinstance(n.func, ast.Attribute) and n.func.attr in names:
                a, b = self.span(n.func)[1] - len(n.func.attr), self.span(n)[1]
                return a, b if "\n" not in self.source[a:b] else a + len(n.func.attr)
        return None

    def value(self, kind: str) -> tuple[int, int] | None:
        """The only fixed value of this type in the statement."""
        found = [n for n in self.nodes(ast.Constant) if type(n.value).__name__ == kind]
        return self.span(found[0]) if len(found) == 1 else None

    # ------------------------------------------------------------ names
    def column(self, shown: str, known: str = "") -> Advice:
        name, names = _name(shown), _names(known)
        near = _near(name, names)
        left = "After a `select` or an `agg`, only the columns that stand in it are left."
        return Advice(f"At this point, there's no column `{name}`.", f"Do you mean `{near}`?" if near else (f"There's {_list(names)}. " if names else "") + left, self.word(name))

    def attribute(self, name: str) -> Advice:
        words = {w for n in ast.walk(self.tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) for w in re.findall(r"[A-Za-z_]\w+", n.value)}
        near = _near(name, [*METHODS, *words])
        return Advice(f"A DataFrame has no `.{name}`. It isn't one of its columns, and it isn't a method.", f"Do you mean `.{near}`?" if near else "`.printSchema()` shows you its columns.", self.word(name))

    def groups(self, name: str) -> Advice:
        near = _near(name, GROUPS)
        if near:
            return Advice(f"After `groupBy`, you have groups, and they have no `.{name}`.", f"Do you mean `.{near}`?", self.word(name))
        return Advice(f"After `groupBy`, you have groups, and not a table. So there's no `.{name}` yet.", 'Say what to do with every group first, like `.agg(F.sum("stake"))` or `.count()`. Then it\'s a table again.', self.word(name))

    def no_groups(self) -> Advice:
        return Advice("A function like `sum(…)` makes one row out of the whole table, and next to it, there's a normal column with many values. But the query has no `GROUP BY`.",
                      "Add `GROUP BY` with every normal column of the `SELECT`.", None)

    def only_names(self) -> Advice:
        return Advice("`.agg(…)` doesn't know what to do with these columns: a name alone doesn't say it.", 'Write a function around it, like `F.sum("stake")` or `F.max("stake")`.', self.call("agg"))

    def function(self, name: str) -> Advice:
        near = _near(name, FUNCTIONS)
        return Advice(f"Spark has no function `{name}`.", f"Do you mean `{near}`?" if near else "", self.word(name))

    def table(self, shown: str) -> Advice:
        name = _name(shown)
        near = _near(name, self.views())
        return Advice(f"Spark knows no table with the name `{name}`.", f"Do you mean `{near}`?" if near else f'A DataFrame only gets a name for SQL with `.createOrReplaceTempView("{name}")`.', self.word(name))

    def twice(self, shown: str) -> Advice:
        name = _name(shown)
        return Advice(f"After your join, there are two columns with the name `{name}`, one from each table. So Spark doesn't know which one you mean.",
                      f'Join with the name, and only one is left: `.join(other, "{name}")`.', self.word(name))

    def twice_in_file(self, shown: str) -> Advice:
        name = _name(shown)
        return Advice(f"Two columns have the name `{name}`, and a file can't have that. After a join with `==`, both tables keep their own.",
                      f'Join with the name, and only one is left: `.join(other, "{name}")`.', self.call("parquet", "csv", "json", "save", "saveAsTable"))

    def other_names(self, name: str, names: str) -> Advice:
        return Advice(f"`unionByName` looks for the same names in both tables, and the second one has no `{name}`. It has {_list(names.split(', '))}.",
                      "Are these the right two tables? If yes, `allowMissingColumns=True` fills what's missing with `NULL`.", self.call("unionByName"))

    def folder_column(self, name: str, names: str) -> Advice:
        near = _near(name, re.findall(r"(\w+):", names))
        return Advice(f"`partitionBy` needs a column that the table has, and it has no `{name}`.", f"Do you mean `{near}`?" if near else "Make this column first, with `.withColumn(…)`.", self.word(name))

    # ------------------------------------------------------------ conditions
    def yes_or_no(self) -> Advice:
        """Python asks a column for a single yes or no. There are some ways to get there without wanting it."""
        for n in self.nodes(ast.Compare):
            mixed = [x for part in (n.left, *n.comparators) for x in self._mixed(part)]
            if mixed:
                a, b = self.span(n)
                cuts = sorted(self.source.index(sign, self.span(x.left)[1], self.span(x.right)[0]) for x, sign in mixed)
                parts = [self.source[x:y].strip() for x, y in zip([a, *(c + 1 for c in cuts)], [*cuts, b])]
                sign = mixed[0][1]
                shown = f" {sign} ".join(f"({p})" for p in parts)
                return Advice(f"For Python, `{sign}` is stronger than `>` and `==`. So it reads `{self.code(mixed[0][0])}` first, and that's not what you mean.",
                              "Put round brackets around every condition" + (f": `{shown}`." if "\n" not in shown and len(shown) < 130 else ', like `(F.col("a") > 5) & (F.col("b") == 1)`.'), (a, b))
        for n in self.nodes(ast.BoolOp):
            word, sign = ("and", "&") if isinstance(n.op, ast.And) else ("or", "|")
            shown = f" {sign} ".join(f"({self.code(v)})" for v in n.values)
            return Advice(f"`{word}` wants a single yes or no, but a column has one for every row.",
                          f"Write `{sign}`, and put round brackets around every condition" + (f": `{shown}`." if "\n" not in shown and len(shown) < 130 else "."), self.span(n))
        if any(isinstance(n.ops[0], (ast.In, ast.NotIn)) for n in self.nodes(ast.Compare)):
            return self.is_in()
        for n in self.nodes(ast.UnaryOp):
            if isinstance(n.op, ast.Not):
                return Advice("`not` wants a single yes or no, but a column has one for every row.", f"Write `~` instead, with round brackets: `~({self.code(n.operand).strip('()')})`.", self.span(n))
        for n in self.nodes(ast.Compare):
            if len(n.ops) > 1:
                return Advice("Two signs in one comparison don't work with a column.", f"Write `{self.code(n.comparators[0])}.between(…, …)`, or two conditions with `&` between them, each in round brackets.", self.span(n))
        for n in self.nodes(ast.Call):
            if isinstance(n.func, ast.Name) and n.func.id in ("max", "min"):
                return self.pythons_own()
        test = next((n.test for n in [*self.nodes(ast.IfExp), self.stmt] if isinstance(n, (ast.If, ast.While, ast.IfExp))), None)
        return Advice("`if` wants a single yes or no, but a column has one for every row.",
                      "To give every row a value, write `F.when(condition, a).otherwise(b)`. To leave rows out, write `.where(condition)`.", self.span(test) if test is not None else None)

    def _mixed(self, node) -> list[tuple[ast.BinOp, str]]:
        """The & and | in a part of a comparison, if they stand there without round brackets of their own."""
        if not isinstance(node, ast.BinOp) or not isinstance(node.op, (ast.BitAnd, ast.BitOr)):
            return []
        a, b = self.span(node)
        if self.source[:a].rstrip().endswith("(") and self.source[b:].lstrip().startswith(")"):
            return []
        return [*self._mixed(node.left), (node, "&" if isinstance(node.op, ast.BitAnd) else "|"), *self._mixed(node.right)]

    def is_in(self) -> Advice:
        n = next((n for n in self.nodes(ast.Compare) if isinstance(n.ops[0], (ast.In, ast.NotIn))), None)
        shown = f"{'~' * isinstance(n.ops[0], ast.NotIn)}{self.code(n.left)}.isin({self.code(n.comparators[0])})" if n else ""
        return Advice("`in` wants a single yes or no, but a column has one for every row.", f"Write `{shown}`." if shown and "\n" not in shown else "Write `.isin(…)`.", self.span(n) if n else None)

    def sum_in_where(self, function: str) -> Advice:
        return Advice(f"`.where()` looks at single rows, and `{function}` needs many of them. So there's no `{function}` yet.",
                      f'First `.groupBy(…).agg(F.{function}(…).alias("total"))`, and after it `.where("total > 5")`.', self.word(function) or self.call("where", "filter"))

    def condition(self, kind: str) -> Advice:
        return Advice(f"A condition needs the answer yes or no, and this gives {sqlerrors._kind(kind)}.", "Compare it with something, like `stake > 0`.", self.call("where", "filter"))

    def unreadable(self, shown: str) -> Advice:
        """.where("stake > "): it's a small piece of SQL, and Spark can't read it."""
        text = next((n for n in self.nodes(ast.Constant) if isinstance(n.value, str) and n.value.strip() and n.value.strip() == shown.strip()), None)
        return Advice(f"Spark reads `{shown.strip()}` as a piece of SQL, and it isn't complete or has a mistake.", "Look for a missing value, a missing quote, or a sign that SQL doesn't know, like `&&`.", self.span(text) if text else None)

    # ------------------------------------------------------------ values
    def nothing(self, name: str) -> Advice | None:
        """totals = bets.groupBy(…).count().show(): .show() only prints, so there's nothing in totals."""
        prints = lambda n: isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("show", "printSchema", "explain", "createOrReplaceTempView")      # noqa: E731
        for n in self.nodes(ast.Attribute):
            made = [a.value for a in ast.walk(self.tree) if isinstance(a, ast.Assign) and a.lineno < self.line and any(isinstance(t, ast.Name) and isinstance(n.value, ast.Name) and t.id == n.value.id for t in a.targets)][-1:]
            for call in (n.value, *made):
                if n.attr == name and prints(call):
                    b = self.span(call.func)[1]
                    rest = "Then it can stand in a line of its own, after this one." if call is n.value else f"Take it out of the line where you make `{n.value.id}`, and write it in a line of its own."
                    return Advice(f"`.{call.func.attr}()` does its job and gives nothing back. So there's no table any more for `.{name}`.", rest, (b - len(call.func.attr), b))
        return None

    def pythons_own(self) -> Advice:
        n = next((n for n in self.nodes(ast.Call) if isinstance(n.func, ast.Name) and n.func.id in OWN), None)
        if n:
            return Advice(f"This is Python's own `{n.func.id}`, and it can't work with a column.", f"Spark has one for columns: `F.{OWN[n.func.id]}(…)`.", self.span(n))
        return Advice("A column isn't a list, so you can't go through it with `for`.", "`.collect()` brings the rows to Python. But most of the time, a function of Spark does the whole job.", None)

    def no_column(self, wants: str, got: str) -> Advice:
        at = self.value(got)
        value = self.source[slice(*at)] if at else {"int": "5", "float": "0.5", "str": '"text"', "bool": "True"}.get(got, "…")
        if got == "str":
            return Advice(f"Spark wants a column here, and {value} is only a text.", f"`F.col({value})` is the column with this name, and `F.lit({value})` is this text in every row.", at)
        if got in ("int", "float", "bool"):
            return Advice(f"Spark wants a column here, and `{value}` is only one value.", f"`F.lit({value})` makes a column out of it, with the same value in every row." + (" Or do you mean the name of a column? It needs quotes." if "str" in wants else ""), at)
        return Advice(f"Spark wants a column here, and gets {f'a `{got}`' if got != 'list' else 'a list'}.", "Write `F.col(…)` for a column, or `F.lit(…)` for a fixed value.", at)

    def no_cast(self, value: str, kind: str, function: str = "") -> Advice:
        says = sqlerrors._kind(kind)
        return Advice(f"There's a `'{value}'` in your data, and Spark can't turn it into {says}. It stops at the first value like this.",
                      f"Look at these rows first: are they mistakes? `try_cast(… AS {kind.lower()})` gives `NULL` for them (in Python: `.try_cast(\"{kind.lower()}\")`).", self.word(function or kind.lower()))

    def no_types(self) -> Advice:
        return Advice("The list is empty, so Spark can't see which columns the table has.", 'Write their names and types yourself, like `spark.createDataFrame([], "bet_id INT, stake DOUBLE")`.', self.call("createDataFrame"))

    def arguments(self, name: str, wants: str, got: str) -> Advice:
        wants = re.sub(r"\[(.+?)\]", lambda m: m[1].replace(", ", " or "), wants)
        return Advice(f"`{name}()` takes {wants} value{'' if wants == '1' else 's'} in its brackets, and here, it gets {got}.", "Count the commas. Does one of the values belong to another function?", self.word(name))

    def input_type(self, name: str, wants: str, value: str, got: str) -> Advice:
        kind = lambda t: "a list" if "ARRAY" in t else "a map" if "MAP" in t else sqlerrors._kind(t)          # noqa: E731
        needs = " or ".join(dict.fromkeys(kind(t) for t in re.findall(r'"(.+?)"', wants)))
        return Advice(f"`{name}()` needs {needs}, and `{value}` is {kind(got)}.",
                      f'`F.split("{value}", ",")` makes a list out of a text.' if name == "explode" and kind(got) == "a text" else "Is it the right column?", self.word(name))

    def zero(self) -> Advice:
        n = next((n for n in self.nodes(ast.BinOp) if isinstance(n.op, (ast.Div, ast.Mod))), None)
        return Advice("In at least one row, something is divided by 0.", "`try_divide(a, b)` gives `NULL` for these rows (in Python: `F.try_divide(a, b)`).", self.span(n) if n else None)

    def no_order(self, name: str) -> Advice:
        return Advice(f"`{name}` counts in an order, and your window has none.", 'Say which row comes first: `Window.partitionBy(…).orderBy("placed_at")`.', self.word(name) or self.call("over"))

    def union(self, first: str, second: str) -> Advice:
        return Advice(f"`union` puts one table under the other, so both need the same columns. The first one has {first}, and the second one has {second}.",
                      "Choose the same columns in both with `.select(…)` first.", self.call("union", "unionAll"))

    def row_type(self, name: str, wants: str, value: str, got: str) -> Advice:
        fix = f"Write `{value}.0`, or `float(…)`." if wants in ("Double", "Float") and got == "int" else f"Write `Decimal(\"{value}\")`." if wants == "Decimal" else "Change the value, or the type in the schema."
        return Advice(f"The column `{name}` has the type `{wants}`, and one of your rows has `{value}` there. Spark doesn't change the type for you.", fix, None)

    # ------------------------------------------------------------ files
    def no_path(self, path: str) -> Advice:
        path = path.rstrip(".").removeprefix("file:")
        return Advice(f"There's nothing at `{path}`.", "Look for a typing mistake in it. Or didn't the step run yet that writes these files?" +
                      (" Spark looks inside of its container, so it only sees the folders that `docker-compose.yml` puts there." if path.startswith("/") else ""), self._path(path))

    def path_there(self, path: str) -> Advice:
        path = path.rstrip(".").removeprefix("file:")
        return Advice(f"There's already something at `{path}`, and Spark doesn't overwrite it on its own.",
                      'Say what you want: `.write.mode("overwrite")` replaces it. With `"append"`, every new run adds all its rows once more.', self.call("parquet", "csv", "json", "orc", "save"))

    def _path(self, path: str) -> tuple[int, int] | None:
        found = [n for n in self.nodes(ast.Constant) if isinstance(n.value, str) and len(n.value) > 2 and (n.value in path or path in n.value)]
        return self.span(max(found, key=lambda n: len(n.value))) if found else self.call("parquet", "csv", "json", "orc", "load", "text")

    def format(self, name: str) -> Advice | None:
        near = _near(name, FORMATS)
        return Advice(f"Spark doesn't know the format `{name}`.", f"Do you mean `{near}`?" if near else "Does it need a package? Then the job has to start with `--packages`.", self.word(name))

    def mode(self, name: str) -> Advice:
        near = _near(name, MODES)
        return Advice(f"There's no mode `{name}`.", f"Do you mean `{near}`?" if near else "The usual ones are `append` and `overwrite`.", self.word(name))

    def no_s3(self) -> Advice:
        return Advice("This Spark can't read `s3a://` addresses: the part for it isn't there.", "Spark gets it when it starts, with `spark.jars.packages`. In the course, that stands in `cloud/spark.conf`, so start the job in the way that the task shows.", None)

    def no_kafka(self) -> Advice:
        return Advice("This Spark can't read from Kafka: the part for it isn't there.", "Spark gets it when it starts. In the course, it stands in `cloud/spark.conf`, at the end of the line `spark.jars.packages`: look there for `spark-sql-kafka`.", self.word("kafka"))

    def switched_off(self) -> Advice:
        at = next((m.span() for m in re.finditer(r"\w+\.stop\(\)", self.source) if self.source.count("\n", 0, m.start()) + 1 <= self.line), None)
        return Advice("Spark is already switched off here, so it can't work any more.", "`spark.stop()` belongs at the very end of the script." if at else "Look for a `spark.stop()` that runs before this line.", at)


RULES = [(re.compile(rule, re.S), call) for rule, call in (
    (r"\[UNRESOLVED_COLUMN[.\w]*\] .+? with name (`.+?`) cannot be resolved(?:\. Did you mean one of the following\? \[(.+?)\])?", "column"),
    (r"\[ATTRIBUTE_NOT_SUPPORTED\] Attribute `(\w+)` is not supported", "attribute"),
    (r"'GroupedData' object has no attribute '(\w+)'", "groups"),
    (r"^AttributeError: 'NoneType' object has no attribute '(\w+)'", "nothing"),
    (r"module 'pyspark\.sql\.functions[\w.]*' has no attribute '(\w+)'|\[UNRESOLVED_ROUTINE\] Cannot resolve routine `(\w+)`", "function"),
    (r"\[MISSING_GROUP_BY\]", "no_groups"),
    (r"AssertionError: all exprs should be Column", "only_names"),
    (r"\[TABLE_OR_VIEW_NOT_FOUND\] The table or view (`.+?`) cannot be found", "table"),
    (r"\[AMBIGUOUS_REFERENCE\] Reference (`.+?`) is ambiguous", "twice"),
    (r"\[COLUMN_ALREADY_EXISTS\] The column (`.+?`) already exists", "twice_in_file"),
    (r"\[UNRESOLVED_COLUMN_AMONG_FIELD_NAMES\] Cannot resolve column name \"(.+?)\" among \((.+?)\)", "other_names"),
    (r"Partition column `(\w+)` not found in schema struct<(.+?)>", "folder_column"),
    (r"\[CANNOT_CONVERT_COLUMN_INTO_BOOL\]", "yes_or_no"),
    (r"\[CANNOT_APPLY_IN_FOR_COLUMN\]", "is_in"),
    (r"\[INVALID_WHERE_CONDITION\] .+? contains invalid expressions: (\w+)\(", "sum_in_where"),
    (r"\[DATATYPE_MISMATCH\.FILTER_NOT_BOOLEAN\] .+? of type \"(\w+)\" is not", "condition"),
    (r"\[PARSE_SYNTAX_ERROR\].+?== SQL ==\n(.+?)\n-*\^\^\^", "unreadable"),
    (r"\[NOT_ITERABLE\] Column is not iterable", "pythons_own"),
    (r"\[(?:NOT_EXPECTED_TYPE|NOT_COLUMN\w*)\] Argument `\w+` should be (?:a )?(Column(?: or str)?), got (\w+)", "no_column"),
    (r"\[CAST_INVALID_INPUT\] The value '(.*?)' of the type \"STRING\" cannot be cast to \"(\w+)(?:.+?== DataFrame ==\n\"(\w+)\" was called)?", "no_cast"),
    (r"\[DIVIDE_BY_ZERO\]", "zero"),
    (r"\[WRONG_NUM_ARGS[.\w]*\] The `(\w+)` requires (.+?) parameters? but the actual number is (\d+)", "arguments"),
    (r"\[DATATYPE_MISMATCH\.UNEXPECTED_INPUT_TYPE\] Cannot resolve \"(\w+)\(.+?The \w+ parameter requires the (.+?) type, however \"(.+?)\" has the type \"(.+?)\"", "input_type"),
    (r"\[CANNOT_INFER_EMPTY_SCHEMA\]", "no_types"),
    (r"\[WINDOW_FUNCTION_FRAME_NOT_ORDERED\] Window function (\w+)", "no_order"),
    (r"\[NUM_COLUMNS_MISMATCH\] UNION can only .+? first input has (\d+ columns?) and the second input has (\d+ columns?)", "union"),
    (r"\[FIELD_DATA_TYPE_UNACCEPTABLE_WITH_NAME\] field (\w+): (\w+?)Type\(.*?\) can not accept object (.+?) in type <class '(\w+)'>", "row_type"),
    (r"\[PATH_NOT_FOUND\] Path does not exist: (\S+)", "no_path"),
    (r"\[PATH_ALREADY_EXISTS\] Path (\S+) already exists", "path_there"),
    (r"\[DATA_SOURCE_NOT_FOUND\] Failed to find the data source: (\w+)", "format"),
    (r"\[INVALID_SAVE_MODE\] The specified save mode \"(\w+)\"", "mode"),
    (r"S3AFileSystem not found", "no_s3"),
    (r"\[KAFKA_DATA_SOURCE_NOT_ENABLED\]", "no_kafka"),
    (r"stopped SparkContext|SparkContext\.\w+\(\)\" is null", "switched_off"),
)]
