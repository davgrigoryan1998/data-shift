"""Live coding: runs the player's answer to an interview problem, and tries the situations that a good candidate asks about.
The short ways through tasks that start from zero (content/shortcuts.py) are problems of the same kind.

SQL runs in a DuckDB in memory that behaves like Postgres where it matters, with the small tables of one company. It can't open files.
Python runs like in the terminal: in a process of its own, in an empty folder, and the game stops it after a few seconds.
Only the game's own page can send code to it (see `_foreign` in server.py).

A report never says only "wrong". It names the situation, the line that's different, and the question that would have helped.
"""
from __future__ import annotations

import datetime as dt
import functools
import inspect
import json
import pickle
import re
import tempfile
import threading
from collections import Counter
from decimal import Decimal
from pathlib import Path

from .. import pyerrors
from ..content import interview, sample, shortcuts
from ..sqlerrors import explain, tables_of
from .base import Reason, Report
from .python_task import DIED, Run, _code, _error, run_python
from .sqlgrade import _close

PROBLEM = {**interview.PROBLEM, **shortcuts.PROBLEM}
COMPANY_BY_ID = {**interview.COMPANY_BY_ID, **shortcuts.COMPANY_BY_ID, "sample": sample.SAMPLE, "reports": sample.REPORTS, "taps": sample.TAPS, "streaks": sample.STREAKS, "invites": sample.INVITES, "abtest": sample.ABTEST, "revenue": sample.REVENUE}
SECONDS = 5            # for one run of SQL, and for one run of a Python file with all its calls
ROWS = 100             # lines of a result that the page shows
MOST_ROWS = 5000       # more lines than this are never the right answer
FILE = "answer.py"

# Postgres: 5 / 2 is 2, NULL comes last, and to_char() writes dates.
LIKE_POSTGRES = [
    "SET TimeZone = 'UTC'", "SET integer_division = true", "SET default_null_order = 'nulls_last_on_asc_first_on_desc'",
    "SET memory_limit = '512MB'", "SET threads = 2",
    "CREATE MACRO to_char(d, f) AS strftime(d, " + functools.reduce(
        lambda code, pair: f"replace({code}, '{pair[0]}', '{pair[1]}')",
        [("Month", "%B"), ("Mon", "%b"), ("Day", "%A"), ("Dy", "%a"), ("ID", "%u"), ("YYYY", "%Y"), ("MM", "%m"), ("DD", "%d"),
         ("HH24", "%H"), ("MI", "%M"), ("SS", "%S")], "f") + ")",
]


class NoAnswer(Exception):
    """The code couldn't give a result. The message says why, for the player. `why` explains an error of the database."""

    def __init__(self, text: str, why: dict | None = None) -> None:
        super().__init__(text)
        self.why = why

    def to_dict(self) -> dict:
        return {"error": str(self), **({"why": self.why} if self.why else {})}


# ---------------------------------------------------------------- SQL

def database(company: str, add: str = "", calm: bool = False):
    """The tables of a company in a new database. `add` is a situation that isn't in the data that the player sees.
    With `calm`, equal rows come in the same order every time, because only one thread works on them."""
    import duckdb  # imported here so the game still starts if it's missing
    con = duckdb.connect(":memory:")
    for setting in LIKE_POSTGRES:
        con.execute(setting)
    if calm:
        con.execute("SET threads = 1")
    c = COMPANY_BY_ID[company]
    for table, columns in c["tables"].items():
        con.execute(f"CREATE TABLE {table} ({', '.join(columns)})")
    con.execute(c["data"])
    if add:
        con.execute(add)
    con.execute("SET enable_external_access = false")   # no files, no internet, no other databases
    con.execute("SET lock_configuration = true")        # and nobody can switch that back on
    return con


def query(con, sql: str) -> tuple[list[str], list[tuple]]:
    """Run the player's SQL. Raises NoAnswer with a message for the player."""
    import duckdb
    if not re.sub(r"--[^\n]*|/\*.*?\*/|[\s;]", "", sql, flags=re.S):
        raise NoAnswer("There's no query yet.")
    over = threading.Event()

    def stop() -> None:
        over.set()
        con.interrupt()

    timer = threading.Timer(SECONDS, stop)
    timer.start()
    try:
        res = con.execute(sql)
        if res.description is None:
            raise NoAnswer("The last statement doesn't give back any lines. It must be a `SELECT`.")
        return [d[0].lower() for d in res.description], res.fetchmany(MOST_ROWS + 1)
    except (duckdb.Error, RuntimeError) as exc:
        if over.is_set():
            raise NoAnswer(f"The query didn't come to an end in {SECONDS} seconds. Is there a join without its condition, or a recursion that never stops?") from exc
        text = str(exc).strip()
        if text.startswith("Permission Error") or "configuration has been locked" in text:
            raise NoAnswer("This practice database can't open files or change its settings. Work with the tables that you see.") from exc
        if "'sum(INTERVAL)'" in text:     # Postgres can do this, so say how to do it here
            raise NoAnswer("This practice database can't add up intervals. Turn each one into seconds first: `sum(extract(epoch FROM …))`.") from exc
        if text.startswith("Out of Memory"):
            raise NoAnswer("The result is far too big. Is there a join without its condition?") from exc
        raise NoAnswer(text, explain(sql, text, tables_of(con))) from exc
    finally:
        timer.cancel()


def _plain_value(v):
    """The same value looks the same, no matter how the query got it: 2 and 2.00, or a date and the midnight of that day."""
    if v is None or isinstance(v, (bool, str)):
        return v
    if isinstance(v, (int, float, Decimal)):
        return round(float(v), 2)
    if isinstance(v, dt.datetime):
        return v.date().isoformat() if v.time() == dt.time() else v.isoformat(sep=" ")
    if isinstance(v, dt.date):
        return v.isoformat()
    return v if isinstance(v, dt.timedelta) else str(v)


def shown(v) -> str | None:
    """A value for the result table on the page. None stays None, and the page writes NULL."""
    if v is None:
        return None
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, dt.datetime):
        return v.strftime("%Y-%m-%d %H:%M:%S" if v.second else "%Y-%m-%d %H:%M")
    if isinstance(v, float):
        return f"{v:.4f}".rstrip("0").rstrip(".") if abs(v) < 1e15 else repr(v)
    return str(v)


def _say(v) -> str:
    return "NULL" if v is None else f"{v:g}" if isinstance(v, float) and v == round(v) and abs(v) < 1e6 else str(v)


def _line(columns: list[str], row: tuple) -> str:
    return "`" + ", ".join(f"{c} = {_say(v)}" for c, v in zip(columns, row)) + "`"


def _lines(n: int) -> str:
    return "one line" if n == 1 else f"{n} lines"


def difference(columns: list[str], key: str, want: list[tuple], got: list[tuple]) -> str:
    """What's wrong with a result, with one example. Empty text means that it's right."""
    if Counter(want) == Counter(got) or _close(want, got):
        return ""
    if not got:
        return f"Your query finds nothing. There should be {_lines(len(want))}."
    if len(got) > MOST_ROWS:
        return "Your query gives back thousands of lines. Is there a join without its condition?"
    for i, column in enumerate(columns):
        if any(isinstance(r[i], dt.timedelta) for r in got) and any(isinstance(r[i], float) for r in want):
            return f"`{column}` should be a number, and yours is an interval, like `1 day, 5:30:00`. `extract(epoch from …)` turns it into seconds."
    if len(want) == len(got):
        near = [tuple(round(v, 1) if isinstance(v, float) else v for v in r) for r in got]
        if _close(want, near):
            return "The numbers are right, but they need one decimal: `round(…, 1)`."
    k = columns.index(key)
    missing, extra = list((Counter(want) - Counter(got)).elements()), list((Counter(got) - Counter(want)).elements())
    keys_want, keys_got = Counter(r[k] for r in want), Counter(r[k] for r in got)
    how_many = "" if len(want) == len(got) else f" You have {_lines(len(got))}, and it should be {len(want)}."
    twice = next((r for r in extra if r in want), None)
    if twice:
        return f"This line is there more than once: {_line(columns, twice)}." + how_many
    for r in extra:
        right = next((w for w in missing if w[k] == r[k] and keys_want[r[k]] == keys_got[r[k]] == 1), None)
        if right:
            wrong = [i for i in range(len(columns)) if not _close([(right[i],)], [(r[i],)])]
            if wrong:
                i = wrong[0]
                return f"For `{key} = {_say(r[k])}`, `{columns[i]}` is {_say(r[i])}, and it should be {_say(right[i])}." + how_many
    unknown = next((r for r in extra if r[k] not in keys_want), None)
    if unknown:
        return f"This line shouldn't be there: {_line(columns, unknown)}." + how_many
    if missing:
        return f"This line is missing: {_line(columns, missing[0])}." + how_many
    return f"This line shouldn't be there: {_line(columns, extra[0])}." + how_many


def _in_place(columns: list[str], mine: tuple[list[str], list[tuple]]) -> list[tuple] | None:
    """The player's rows with the columns in the order of the task. Other names are fine if the number of columns is right."""
    names, rows = mine
    if len(names) != len(columns):
        return None
    order = [names.index(c) for c in columns] if sorted(names) == sorted(columns) else range(len(columns))
    return [tuple(_plain_value(r[i]) for i in order) for r in rows]


@functools.lru_cache(maxsize=None)
def _expected(pid: str, case: int) -> tuple:
    """The right result of a problem. Case -1 is the data that the player sees, the others are the situations in `asks`."""
    p = PROBLEM[pid]
    if p["kind"] == "sql":
        with database(p["company"], p["asks"][case]["add"] if case >= 0 else "") as con:
            return tuple(_in_place(p["columns"], query(con, p["solution"])))
    space: dict = {}
    exec(p["solution"], space)  # noqa: S102 - our own solution from the content folder
    calls = p["examples"] if case < 0 else [_args(p["asks"][case])]
    return tuple(plain(space[p["call"]](*args)) for args in calls)


def _grade_sql(p: dict, code: str, asked: set[int], name: str) -> Report:
    rep = Report()
    columns = p["columns"]
    try:
        with database(p["company"]) as con:
            mine = query(con, code)
    except NoAnswer as exc:
        rep.fail("Your query gives the right columns", _short(str(exc)), exc.why)
        return rep
    rows = _in_place(columns, mine)
    listed = ", ".join(f"`{c}`" for c in columns)
    if not rep.check("Your query gives the right columns", rows is not None,
                     f"{_lines(len(rows)).capitalize()}" if rows is not None else
                     f"The result should have {_columns(len(columns))}: {listed}. Yours has {len(mine[0])}: {', '.join(f'`{c}`' for c in mine[0][:8])}."):
        return rep
    wrong = difference(columns, p["key"], list(_expected(p["id"], -1)), rows)
    if wrong and sorted(mine[0]) != sorted(columns):
        wrong += f" I compared your columns in this order: {listed}."
    if not rep.check("The result is right for the data that you see", not wrong, wrong):
        return rep
    for i, ask in enumerate(p["asks"]):
        if "add" not in ask:
            continue
        try:
            with database(p["company"], ask["add"]) as con:
                rows = _in_place(columns, query(con, code))
            wrong = difference(columns, p["key"], list(_expected(p["id"], i)), rows)
        except NoAnswer as exc:
            wrong = _short(str(exc))
        rep.check(ask["when"], not wrong, _with_question(wrong, ask, i in asked, name) if wrong else "")
    return rep


def _columns(n: int) -> str:
    return "one column" if n == 1 else f"{n} columns"


def _short(error: str) -> str:
    """The first line of an error, and where it is. DuckDB writes the place below: LINE 3: …"""
    lines = error.splitlines()
    place = next((m.group(1) for line in lines if (m := re.match(r"LINE (\d+):", line))), None)
    return lines[0] + (f" (line {place})" if place and len(lines) > 1 else "")


def _with_question(wrong: str, ask: dict, asked: bool, name: str) -> str:
    """What's different, why it probably happened, and the question that would have told the player before."""
    if not wrong.endswith((".", "?", "!")):
        wrong += "."
    if "q" not in ask:      # a short way: nobody was there to ask, and the page names the step of the guide
        return wrong + f" {ask['miss']}"
    question = f"{name} told you: “{ask['a']}”" if asked else f"You could have asked {name}: “{ask['q']}”"
    return wrong + f" {ask['miss']} {question}"


# ---------------------------------------------------------------- Python

def plain(v):
    """A value from the player's function as something that JSON can carry. This also runs in the player's process."""
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, dict):
        return {"dict": [[plain(k), plain(x)] for k, x in v.items()]}
    if isinstance(v, (set, frozenset)):
        return {"set": [plain(x) for x in sorted(v, key=repr)]}
    if isinstance(v, (list, tuple)):
        return {"tuple" if isinstance(v, tuple) else "list": [plain(x) for x in v]}
    if hasattr(v, "__iter__") and not isinstance(v, (bytes, type)):   # a generator, zip(), dict.keys(), a deque
        return {"list": [plain(x) for x in v]}
    return {"other": repr(v)[:80]}


# Runs in a process of its own: opens the player's file, calls the function, and writes each result down at once.
# If one call never ends, the results before it are still there.
RUNNER = "import importlib.util, json, pickle, sys, traceback\n\n" + inspect.getsource(plain) + "\n" + inspect.getsource(pyerrors.remember) + '''

sys.path[0] = ""
with open("calls.pickle", "rb") as f:
    name, calls = pickle.load(f)
spec = importlib.util.spec_from_file_location("answer", "answer.py")
module = importlib.util.module_from_spec(spec)
with open("results.jsonl", "w", encoding="utf-8") as out:
    def say(**what):
        out.write(json.dumps(what) + "\\n")
        out.flush()
    def values(exc):
        try:
            return remember(exc, "answer.py")
        except Exception:
            return None
    try:
        spec.loader.exec_module(module)
    except (Exception, SystemExit) as exc:
        say(broken=traceback.format_exc(), seen=values(exc))
        sys.exit(0)
    call = getattr(module, name, None)
    if not callable(call):
        say(missing=[n for n, v in vars(module).items() if type(v).__name__ == "function"])
        sys.exit(0)
    for args in calls:
        try:
            say(value=plain(call(*args)))
        except (Exception, SystemExit) as exc:
            say(error=traceback.format_exc()[-4000:], seen=values(exc))
'''


def _args(ask: dict) -> tuple:
    """The arguments of a situation. Big ones are only made when somebody needs them."""
    args = ask["args"]
    return args() if callable(args) else args


def _call(p: dict, code: str, calls: list[tuple]) -> tuple[Run, list[dict]]:
    with tempfile.TemporaryDirectory(prefix="datashift-", ignore_cleanup_errors=True) as folder:
        here = Path(folder)
        (here / FILE).write_text(code, encoding="utf-8")
        (here / "calls.pickle").write_bytes(pickle.dumps((p["call"], calls)))
        run = run_python("-c", RUNNER, cwd=here, seconds=SECONDS)
        results = here / "results.jsonl"
        lines = results.read_text(encoding="utf-8").splitlines() if results.is_file() else []
    said = []
    for line in lines:
        try:
            said.append(json.loads(line))
        except ValueError:      # the last line, if the game stopped the program while it was writing
            break
    for r in said:
        for kind in {"error", "broken"} & r.keys():
            r[kind] = _python_error(r[kind], code, r["seen"])
    return run, said


def _python_error(text: str, code: str, seen: dict | None = None) -> str:
    what = _error(text)
    if what.startswith("EOFError"):
        return "The code waits for somebody to type something. Work with the arguments of the function, without `input()`."
    if what.startswith("SystemExit"):
        return "`exit()` ends the whole program. Delete it: a function ends with `return`."
    if not what:
        return DIED
    lines = re.findall(r'File "[^"\n]*' + re.escape(FILE) + r'", line (\d+)', text)
    return Reason.of((f"Python stopped in line {lines[-1]}: " if lines else "Python stopped: ") + _code(what), pyerrors.explain(code, text, FILE, seen, practice=True))


def _same(a, b) -> bool:
    """Lists and tuples count as the same thing, and so do 2 and 2.0. True and 1 don't."""
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b or abs(a - b) <= 1e-6 * max(1.0, abs(a))
    if isinstance(a, dict) and isinstance(b, dict):
        (ka, va), (kb, vb) = next(iter(a.items())), next(iter(b.items()))
        if ka == kb == "dict":
            left, right = ({json.dumps(k): v for k, v in pairs} for pairs in (va, vb))
            return left.keys() == right.keys() and all(_same(v, right[k]) for k, v in left.items())
        if {ka, kb} <= {"list", "tuple"} or ka == kb == "set":
            return len(va) == len(vb) and all(_same(x, y) for x, y in zip(va, vb))
        return False
    return type(a) is type(b) and a == b


def text(v) -> str:
    """A result as Python would write it."""
    if not isinstance(v, dict):
        return repr(v)
    kind, inside = next(iter(v.items()))
    if kind == "dict":
        return "{" + ", ".join(f"{text(k)}: {text(x)}" for k, x in inside) + "}"
    if kind == "tuple":
        return "(" + ", ".join(text(x) for x in inside) + ("," if len(inside) == 1 else "") + ")"
    if kind == "set":
        return "{" + ", ".join(text(x) for x in inside) + "}" if inside else "set()"
    return "[" + ", ".join(text(x) for x in inside) + "]" if kind == "list" else inside


def _written(p: dict, args: tuple) -> str:
    return f"{p['call']}({', '.join(repr(a) for a in args)})"


def _wrong(p: dict, args: tuple, want, result: dict) -> str:
    """What's wrong with one call, or nothing."""
    if "error" in result:
        return result["error"]
    got = result["value"]
    if _same(want, got):
        return ""
    if got is None:
        return "It gives back `None`. Does every way through your function end with a `return`?"
    if isinstance(got, dict) and isinstance(want, dict) and "set" in got and "set" not in want:
        return "It gives back a set. A set has no order: give back a list."
    call = _written(p, args)
    if len(call) > 400:
        return "The result isn't right."
    return f"{_code(call, 220)} gives {_code(text(got), 160)}. It should be {_code(text(want), 160)}."


def _grade_python(p: dict, code: str, asked: set[int], name: str) -> Report:
    rep = Report()
    if not code.strip():
        rep.fail("Your function runs", "There's no code yet.")
        return rep
    tests = [i for i, a in enumerate(p["asks"]) if "args" in a]
    calls = [*p["examples"], *(_args(p["asks"][i]) for i in tests)]
    run, said = _call(p, code, calls)
    first = said[0] if said else {}
    if "broken" in first or "missing" in first or not said:
        others = ", ".join(f"`{n}`" for n in first.get("missing", []))
        rep.fail("Your function runs",
                 first["broken"] if "broken" in first else
                 f"There's no function `{p['call']}`." + (f" I can see {others}." if others else "") if "missing" in first else
                 f"It didn't come to an end in {SECONDS} seconds. Is there a loop that never ends?" if run.stopped else _python_error(run.err, code))
        return rep
    rep.check("Your function runs", True)

    n = len(p["examples"])
    wrong = next((w for args, want, r in zip(p["examples"], _expected(p["id"], -1), said) if (w := _wrong(p, args, want, r))), "")
    if not wrong and len(said) < n:
        wrong = f"It didn't come to an end in {SECONDS} seconds. Is there a loop that never ends?"
    if not rep.check("The example from the task" if n == 1 else "The examples from the task", not wrong, wrong):
        return rep
    for at, i in enumerate(tests, start=n):
        ask = p["asks"][i]
        if at < len(said):
            wrong = _wrong(p, calls[at], _expected(p["id"], i)[0], said[at])
        else:
            wrong = f"Too slow: the game stopped it after {SECONDS} seconds." if callable(ask["args"]) else f"It didn't come to an end in {SECONDS} seconds."
        rep.check(ask["when"], not wrong, _with_question(wrong, ask, i in asked, name) if wrong else "")
    return rep


# ---------------------------------------------------------------- what the page asks for

def grade(pid: str, code: str, asked=()) -> Report:
    """Check an answer with the data that the player sees, and with every situation that they could have asked about."""
    p = PROBLEM[pid]
    name = COMPANY_BY_ID[p["company"]]["person"].split()[0]
    return (_grade_sql if p["kind"] == "sql" else _grade_python)(p, code, set(asked), name)


def _said(error: str) -> dict:
    """An error for the page, with its explanation if there is one."""
    why = getattr(error, "why", None)
    return {"error": str(error), **({"why": why} if why else {})}


def try_out(pid: str, code: str) -> dict:
    """The Run button: what the code gives, without a word about right or wrong in SQL, like in a real shared editor."""
    p = PROBLEM[pid]
    if p["kind"] == "sql":
        try:
            with database(p["company"]) as con:
                columns, rows = query(con, code)
        except NoAnswer as exc:
            return exc.to_dict()
        return {"columns": columns, "rows": [[shown(v) for v in r] for r in rows[:ROWS]],
                "total": f"{MOST_ROWS}+" if len(rows) > MOST_ROWS else len(rows)}
    if not code.strip():
        return {"error": "There's no code yet."}
    run, said = _call(p, code, p["examples"])
    printed = run.out[:20_000]
    first = said[0] if said else {}
    if "broken" in first:
        return {**_said(first["broken"]), "printed": printed}
    if "missing" in first:
        return {"error": f"There's no function `{p['call']}` in your code.", "printed": printed}
    if len(said) < len(p["examples"]):
        return {**_said(f"It didn't come to an end in {SECONDS} seconds. Is there a loop that never ends?" if run.stopped else _python_error(run.err, code)),
                "printed": printed}
    calls, explained = [], set()
    for args, want, r in zip(p["examples"], _expected(pid, -1), said):
        ok = "error" not in r and _same(want, r["value"])
        calls.append({"call": _written(p, args), "ok": ok, **(_said(r["error"]) if "error" in r else {"error": None}),
                      "gives": None if "error" in r else text(r["value"])[:2000], "want": text(want)})
        if why := calls[-1].get("why"):
            line = why["lines"][-1]["n"]
            if line in explained:       # one explanation for a line is enough
                del calls[-1]["why"]
            explained.add(line)
    return {"calls": calls, "printed": printed}


@functools.lru_cache(maxsize=None)
def examples(pid: str) -> list[dict]:
    """The calls of a Python problem that the page shows, with what they should give."""
    p = PROBLEM[pid]
    return [{"call": _written(p, args), "gives": text(want)} for args, want in zip(p["examples"], _expected(pid, -1))]


@functools.lru_cache(maxsize=None)
def tables(company: str) -> list[dict]:
    """The tables of a company with all their lines, for the page. They're small enough to read."""
    c = COMPANY_BY_ID[company]
    found = []
    with database(company) as con:
        for name, columns in c["tables"].items():
            rows = con.execute(f"SELECT * FROM {name}").fetchall()
            found.append({"name": name, "note": c["notes"].get(name, ""), "columns": [dict(zip(("name", "type"), col.split(" ", 1))) for col in columns],
                          "rows": [[shown(v) for v in r] for r in rows]})
    return found
