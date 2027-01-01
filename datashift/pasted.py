"""An error that the player copied out of a tool: DBeaver, the terminal, a Linux server, pytest, dbt, or a log of Spark, Airflow or GitHub.

Such a text is long, and most of its lines don't matter. So the page first shows the ones that do: what happened, and where. Then comes
the same explanation as in the checks (sqlerrors.py, pyerrors.py). Spark, Git and the command line have rules of their own (sparkerrors.py, giterrors.py, shellerrors.py). If the text alone isn't
enough, the page asks for the query or the script.

Nothing here runs the player's code, and nothing leaves the computer. The game only reads: the text, and the file of the project that it names.
"""
from __future__ import annotations

import ast
import bisect
import builtins
import difflib
import os
import re
import textwrap
import time
import unicodedata
from collections.abc import Callable, Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import NamedTuple

from . import giterrors, plans, pyerrors, shellerrors, sparkerrors, sqlerrors, tferrors
from .checks.base import give_password, read_env
from .paths import ROOT
from .sqlerrors import Advice, tokens

MOST = 200_000          # letters. A longer text loses its beginning, because the end says what happened
SHOP = ROOT.parent / "fan-shop-pipeline"        # the player's repository in Level 10
DBT = ROOT / "dbt"
COURSE = ("faker", "psycopg", "dotenv", "duckdb", "pyarrow", "pandas", "boto3", "requests", "confluent_kafka", "fastapi", "uvicorn")        # they stand in requirements.txt
FOLDERS = {"generator", "pipelines", "practice"}         # folders that the tasks tell the player to make
OURS = {"datashift", "tests"}                   # folders of the game. An error in there isn't the player's mistake
LIBRARY = re.compile(r"site-packages|dist-packages|[\\/]Lib[\\/]|[\\/]lib[\\/]python|^<frozen|[\\/]Scripts[\\/]|[\\/]bin[\\/]|[\\/]spark[\\/]python[\\/]")

# What tools write at the start of every line.
BEFORE = [re.compile(rule) for rule in (
    r"[\w.-]+-\d+ +\| ?",                                                       # docker compose logs
    r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+ \w+ \[\d+\] ",                         # the log of PostgreSQL
    r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z (?:\[\w+ *\] )?",               # GitHub, and Airflow in the terminal
    r"\[\d{4}-\d\d-\d\d[^\]\n]*\] (?:\{[^}\n]*\} )?(?:[A-Z]+ - )?",             # Airflow's page
    r"\d\d:\d\d:\d\d(?:  |$)",                                                  # dbt
)]
FRAME = re.compile(r'\s*File "(?P<path>[^"\n]+)", line (?P<line>\d+)(?:,? in (?P<name>.+?))?\s*$')
HEAD = re.compile(r"\s*Traceback \(most recent call last\):\s*$")
ERROR = re.compile(r"(?P<kind>[A-Za-z_][\w.]*)(?::(?: (?P<rest>.*))?)?\s*$")
CHAIN = re.compile(r"(?:The above exception was the direct cause of|During handling of the above exception)")
WAY = re.compile(r'\s*File "?(?P<path>[^"\n]+?)"?, line (?P<line>\d+) in (?P<name>\S+)$')           # a place on the page of Airflow
AFTER = re.compile(r"Command exited with return code|Task failed with exception|::(?:end)?group::|##\[error\]|\d\d/\d\d/\d\d \d\d:\d\d:\d\d [A-Z]+ ")     # the log goes on
PROMPT = re.compile(r"(?:\([\w.-]+\) )?(?:PS [A-Za-z]:\\[^>\n]*>|[\w.-]+@[\w.-]+:[^$\n]*\$ |\$ )")
SIGNS = re.compile(r"\s+[~^][~^ ]*$")
UNREADABLE = ("SyntaxError", "IndentationError", "TabError")
QUERY = re.compile(r"\s*(?:SELECT|WITH|INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|MERGE|COPY|TRUNCATE)\b", re.I)
AGAIN = "Run it again, and paste the new message."


class Mine(NamedTuple):
    """The player's file that a message names."""
    file: Path
    name: str           # like the player writes it: practice/bet.py
    text: str


def read(text: str, code: str = "", tables: Callable[[], dict[str, list[str]]] | None = None) -> dict:
    """What the page says about a pasted text. `code` is the query or the script, if the player has pasted it, too.

    kind    the tool that says it. Empty if there's nothing here that the game can read
    said    what went wrong, in the words of the tool
    rows    the lines of the text that matter, and how many others are between them
    where   the place in words, and `open` the same for VS Code: the file and the line
    why     the explanation, like in the checks. `look` is a line that prints the values, because a message doesn't have them
    how     how to read a text like this
    needs   "query" or "script": without it, the game can't say more. "more": the text isn't complete
    note    everything else that the player should know, for example that the file has changed
    plan    only if the text isn't an error, but a query plan (kind "plan"): its steps in plain words, see plans.py"""
    nothing = {**_answer(""), "rows": []}
    try:
        return _read(text[-MOST:], code[-MOST:].replace("\r\n", "\n"), tables) or nothing
    except Exception:  # noqa: BLE001 - an explanation is a gift. If it breaks, the page still has the frequent problems
        return nothing


def explain(text: str, code: str = "") -> dict:
    """What the Help page asks for. The names of the player's real tables make an explanation better, so this asks the database, if it's running."""
    known: list[dict] = []

    def tables() -> dict[str, list[str]]:
        global _off
        if not known:
            known.append({})
            if time.monotonic() > _off:
                from .checks.base import connect
                _off = time.monotonic() + 20            # it needs a second to find out that a database is switched off, so it doesn't ask again at once
                with connect() as con:
                    known[0] = sqlerrors.tables_of(con)()
                _off = 0.0
        return known[0]
    return read(text, code, tables)


_off = 0.0          # until when the database counts as switched off


def _answer(kind: str, said: str = "", **more) -> dict:
    return {"kind": kind, "said": said, "rows": {"what": said}, "where": "", "open": "", "how": "", "why": None, "look": None, "needs": "", "note": "", **more}


def _read(text: str, code: str, tables) -> dict | None:
    rows = _clean(text)
    if plan := plans.read(rows):
        return {**_answer("plan", plan["say"][0]["what"] if plan["say"] else ""), "rows": [], "plan": plan}
    lines = _airflow(rows)
    answer = _terraform(lines) or _pytest(lines, code, tables) or _dbt(lines) or _python(lines, code, tables) or _command(lines) or _database(lines, code, tables) or _git(lines) or _shell(lines)
    if answer and answer["kind"] != "git" and (advice := giterrors.marks(lines) or giterrors.sqlite(answer["said"])):
        answer |= {"why": _why("Git" if giterrors.marks(lines) else "SQLite", advice), "needs": "", "note": ""}
    if answer:
        answer["rows"] = _rows(rows, answer["rows"], answer["kind"] in ("pytest", "dbt"))
    return answer


def _rows(lines: list[str], find: dict[str, str | re.Pattern], first: bool) -> list[dict]:
    """The text, as short as possible: the lines that matter with a flag on each, and how many others there are between them.

    In the text of pytest or dbt, the first error counts. Everywhere else, it's the last one."""
    flags = {}
    for flag, text in find.items():
        if not text:
            continue
        rule = text if isinstance(text, re.Pattern) else re.compile(re.escape(text))
        hits = [i for i, line in enumerate(lines) if rule.search(line)]
        hits = [i for i in hits if lines[i].strip() == text] or hits
        if not hits and flag == "what" and ": " in text:            # DuckDB writes `Binder Error:` in a line of its own
            hits = [i for i, line in enumerate(lines) if text.partition(": ")[2] in line]
        if hits:
            flags.setdefault(hits[0 if first else -1], flag)
    row = lambda flag, line, most: {"flag": flag, "text": line if len(line) <= most else line[:most] + "…"}         # noqa: E731
    out: list[dict] = []
    between: list[str] = []
    for i, line in enumerate([*lines, ""]):
        if i in flags or i == len(lines):
            out += [row("", x, 200) for x in between] if len(between) < 4 else [{"more": len(between)}]         # a few lines say as much as "3 more lines"
            between = []
        if i in flags:
            out.append(row(flags[i], line, 700))
        elif line.strip():
            between.append(line)
    if "what" not in flags.values():
        out.append(row("what", find["what"], 700))
    return out


def _place(answer: dict, name: str, line: int = 0, mine: Mine | None = None) -> None:
    answer["where"] = f"`{name}`" + (f", line {line}" if line else "")
    answer["open"] = f"{mine.file.as_posix()}:{line or 1}" if mine else ""


def _clean(text: str) -> list[str]:
    text = re.sub(r"\x1b\[[\d;?]*[ -/]*[@-~]", "", text.replace("\r\n", "\n").replace("\r", "\n")).removeprefix("\ufeff")
    text = re.sub(r'(\n\s*File "[^"\n]*)\n([^"\n]*", line \d+)', r"\1\2", "\n" + text)[1:]          # a small window broke this line in two
    text = re.sub(r"(Task failed with exception)(?=\w)", r"\1\n", text)          # Airflow's Copy button puts the error right behind it
    lines = text.split("\n")
    for rule in BEFORE:
        lines = [rule.sub("", line, count=1) if rule.match(line) else line for line in lines]
    return [line.rstrip() for line in lines]


def _airflow(lines: list[str]) -> list[str]:
    """Airflow's page writes the error first, and below it the way there, in a form of its own. This turns it into the usual one."""
    out, i = [], 0
    while i < len(lines):
        out.append(lines[i])
        i += 1
        blocks = []
        while out[-1] == "Task failed with exception" or blocks:
            first = next((k for k in range(i, min(len(lines), i + 60)) if WAY.match(lines[k])), None)
            if first is None or not ERROR.match(lines[i]):
                break
            said, way = [row for row in lines[i:first] if row], []
            i = first
            while i < len(lines) and (m := WAY.match(lines[i])):
                way.append(f'  File "{m["path"]}", line {m["line"]}, in {m["name"]}')
                i += 1
                if i < len(lines) and lines[i] and not WAY.match(lines[i]) and not AFTER.match(lines[i]):
                    way.append("    " + lines[i].strip())
                    i += 1
                while i < len(lines) and not lines[i]:
                    i += 1
            blocks.append(["Traceback (most recent call last):", *way, *said])
            if i >= len(lines):
                break
        out += [row for block in reversed(blocks) for row in block]         # the newest one stands on top there
    return out


def _why(who: str, advice: Advice | None, source: str = "", at: tuple[int, int] | None = None) -> dict:
    return {"who": who, "what": advice.what if advice else "", "fix": advice.fix if advice else "", "lines": sqlerrors._lines(source, *at) if at else [], "values": []}


# ---------------------------------------------------------------- the player's files

def _find(path: str) -> Mine | None:
    """The player's own file behind a path in a message. In a container, the path starts differently: /opt/project/pipelines/load.py."""
    parts = [p for p in re.split(r"[\\/]+", path) if p not in ("", ".")]
    if not parts or ".." in parts or not parts[-1].lower().endswith((".py", ".sql", ".yml")) or LIBRARY.search(path):
        return None
    if re.match(r"[A-Za-z]:[\\/]", path):
        options = [Path(path)]          # a file of Windows. It's exactly this one, or none
    else:
        options = [home.joinpath(*parts[i:]) for i in range(len(parts)) for home in (ROOT, DBT, SHOP) if ":" not in "".join(parts[i:])]
    for file in options:
        for home in (ROOT.resolve(), SHOP.resolve()):
            if file.is_file() and (file := file.resolve()).is_relative_to(home):
                inside = file.relative_to(home).parts
                if home == ROOT.resolve() and inside[0] in OURS or any(p.startswith(".") for p in inside):
                    continue
                return Mine(file, "/".join(inside if home == ROOT.resolve() else (home.name, *inside)), _text(file))
    return None


def _text(file: Path) -> str:
    return file.read_text(encoding="utf-8-sig", errors="replace").replace("\r\n", "\n")


def _ours(path: str) -> bool:
    """Is this a file of the game itself?"""
    try:
        return Path(path).resolve().relative_to(ROOT.resolve()).parts[0] in OURS
    except (OSError, ValueError, IndexError):
        return False


# ---------------------------------------------------------------- Python

class Frame(NamedTuple):
    path: str
    line: int
    name: str
    code: list[str]     # what Python shows of it: the line, and maybe the signs under it


class Stop(NamedTuple):
    """One error of Python: the way there, and what it says."""
    frames: list[Frame]
    said: str
    more: list[str]     # the message can have more lines, like LINE 3: … of a database
    values: dict = {}   # pytest shows what the function got


def _stops(lines: list[str]) -> list[Stop]:
    """Every error of Python in the text, in its order. A script can say several: one leads to the next."""
    out: list[Stop] = []
    frames: list[Frame] = []
    i = 0
    while i < len(lines):
        k = i + 1
        if HEAD.match(lines[i]):
            frames = []
        elif m := FRAME.match(lines[i]):
            while k < len(lines) and lines[k][:1] in (" ", "\t") and not FRAME.match(lines[k]):
                k += 1
            frames.append(Frame(m["path"], int(m["line"]), m["name"] or "", lines[i + 1:k]))
        elif frames and ERROR.match(lines[i]):
            java = lines[i].startswith("py4j.")         # its message can be hundreds of lines long
            while k < len(lines) and (k < i + 60 or java) and not any(rule.match(lines[k]) for rule in (HEAD, FRAME, CHAIN, PROMPT, AFTER)):
                k += 1
            out.append(Stop(frames, lines[i], "\n".join(lines[i + 1:k]).rstrip().split("\n")))
            frames = []
        i = k
    return out


def _python(lines: list[str], code: str, tables) -> dict | None:
    stops = _stops(lines)
    if not stops:
        return _half(lines, code, tables)
    airflow, bash = "Task failed with exception" in lines, any("Bash command failed" in line for line in lines)
    if airflow and "Bash command failed" in stops[-1].said:         # that's only what Airflow says about it
        stops.pop()
        if not stops:
            return _command(lines) or _output(lines)
    stop = stops[-1]
    answer = _answer("python", stop.said)
    at = _tell(answer, stop, code, tables)
    if answer["kind"] == "spark":
        answer["how"] = "Nearly all lines of such a log are about Spark itself. Look for `Traceback`: below it stands your file with the line, and the last line of this part says what went wrong."
    elif airflow:
        answer["how"] = "At its end, the log only says `Bash command failed`. The reason stands above it: your script stopped, and that's a normal `Traceback`." if bash else \
            "Airflow's page shows it the other way round: first the error, and below it the way there. So here, the last place is the one that matters."
    elif not answer["how"] and len(stop.frames) > 1:
        rest = len(stop.frames) - 1 - at
        answer["how"] = "Read it from the end. The last line says what went wrong" + (
            "." if at < 0 or answer["needs"] else ". Just above it is the place where it happened, and the places before that only show the way there." if not rest else
            f". Then go up to the first file of your own. The {'place' if rest == 1 else f'{rest} places'} between them {'is' if rest == 1 else 'are'} inside of a library.")
    if len(stops) > 1:
        answer["how"] += f" There are {len(stops)} errors in this text, because one led to the next. The last one stopped the script."
    return answer


def _tell(answer: dict, stop: Stop, code: str, tables) -> int:
    """Fills the answer for an error of Python. Gives back which of the places is the player's own: -1 if there's none."""
    mine, at = _own(stop.frames)
    if away := _away("\n".join([stop.said, *stop.more]), stop.frames[at].path if at >= 0 else ""):
        answer["why"] = _why("Python", away)
    if at < 0:
        if any(_ours(f.path) for f in stop.frames):
            answer["note"] = "This comes out of one of the game's own scripts, not out of your code."
        return at
    frame, source = stop.frames[at], code or (mine.text if mine else "")
    name = mine.name if mine else re.split(r"[\\/]", frame.path)[-1]
    _place(answer, name, frame.line, None if code else mine)
    answer["rows"]["where"] = re.compile(re.escape(frame.path) + rf'"?(?:, line |:){frame.line}\b')
    if away:
        return at
    said = _inside(stop)
    if said and OUTSIDE.match(said.text):
        said = None
    if said:
        answer["how"] = "The database stopped this, not Python. So the mistake is in the query."
        answer["rows"] |= {"detail": said.detail.split("\n")[0], "hint": said.hint}
        if QUERY.match(code) and (found := _query(code, said, tables)):         # the query is enough here, too
            answer["why"], answer["where"] = found
            return at
    missing = re.match(r"ModuleNotFoundError: No module named '(\w+)", stop.said)
    if frame.path == "<string>" and not code:
        _typed_line(answer, stop, frame)
        return at
    if not source:
        if missing:             # nobody needs the script for this
            answer["why"] = _why("Python", _library(missing[1], frame.path, mine))
        else:
            answer["needs"] = "script"
        return at
    rows, shown = source.split("\n"), frame.code[0].strip() if frame.code else ""
    try:
        readable = bool(ast.parse(source))
    except SyntaxError:
        readable = stop.said.split(":")[0] in UNREADABLE
    if not readable or frame.line > len(rows) or shown and rows[frame.line - 1].strip() != shown:
        if code:
            answer |= {"needs": "script", "note": f"This isn't the script of this message: in the message, line {frame.line} is {f'`{shown}`' if shown else 'another one'}. Paste the whole script that you ran."}
        else:
            answer["note"] = f"`{mine.name}` has changed since this message: line {frame.line} looks different now. {AGAIN}" if readable else f"`{mine.name}` has changed since this message. {AGAIN}"
        return at
    if said:
        answer["why"] = _query_in_script(said, source, frame.line, tables) or ((alone := _advise(said, "", None, tables)) and _why("", alone[0])) or None
    elif "pyspark" in source and (found := _spark(stop, source, frame)):
        answer["kind"], answer["said"], answer["why"] = "spark", *found
    if said or answer["kind"] == "spark":
        if answer["why"] and answer["why"]["lines"] and (n := answer["why"]["lines"][-1]["n"]) != frame.line:        # the script runs the query in this line, but the mistake is in another one
            _place(answer, name, n, None if code else mine)
            answer["where"] += f", in the query of line {frame.line}"
        return at
    if len(frame.code) == 1 and (signs := _signs(stop.said, source, frame.line)):
        frame.code.append(signs)
    alone = "answer.py"         # a library can have a file with the same name, so only this one keeps it
    library = lambda path: "library/pandas/x.py" if re.search(r"[\\/]pandas[\\/]", path) else "library"            # noqa: E731 - pandas has rules of its own
    error = "\n".join(["Traceback (most recent call last):", *(row for i, f in enumerate(stop.frames) for row in (f'  File "{alone if i == at else library(f.path)}", line {f.line}, in {f.name or "?"}', *f.code)), stop.said, *stop.more])
    answer["why"] = pyerrors.explain(source, error, alone, _seen(source, error, alone, mine, stop) if mine and not code and stop.values else None)
    if answer["why"] and missing:
        own = _own_module(missing[1], mine, answer["kind"]) if mine else None
        if own or "Do you mean" not in answer["why"]["fix"]:
            answer["why"]["what"], answer["why"]["fix"] = (own or _library(missing[1], frame.path, mine))[:2]
    if not answer["why"] and stop.said.split(":")[0] in UNREADABLE:
        answer["note"] = f"Python can read this file now, so it has changed since the message. {AGAIN}"
    if not (answer["why"] and answer["why"]["values"]) and (where := pyerrors._spot(source, error, alone)):
        answer["look"] = _look(source, stop.said, *where)
    return at


def _typed_line(answer: dict, stop: Stop, frame: Frame) -> None:
    """`python -c "from generator.generate import *; print(make_players(2))"`: a line in the terminal that tries a function of a file."""
    answer["where"], row = "The line that you typed after `python -c`", " ".join(frame.code)
    if m := re.match(r"ModuleNotFoundError: No module named '([\w.]+)'", stop.said):
        top, *rest = m[1].split(".")
        if not rest and top not in FOLDERS and not (ROOT / top).is_dir():
            advice = _library(top, frame.path, None)
        elif not (ROOT / top).is_dir():
            advice = Advice(f"There's no folder `{top}` in your project yet.", "Compare its name in the file list of VS Code with the name in your line. Capital letters count, too.")
        elif not rest:
            advice = Advice(f"`{top}` is a folder of your project, but Python doesn't see it from here.", f"Your terminal stands in another folder. Go to the project folder, and run the line again: `cd \"{ROOT}\"`")
        else:
            advice = Advice(f"There's no file `{'/'.join([top, *rest])}.py` in your project.", "Is it saved under this name? Look at the list of files in VS Code.")
        answer["why"] = _why("Python", advice)
        return
    name = re.match(r"NameError: name '(\w+)' is not defined", stop.said)
    wanted = re.search(r"from ([\w.]+) import \*", row)
    if not name:
        answer["note"] = "This comes from the line that you typed, not from your file. Copy the line out of the task again, with both quotes."
        return
    if not wanted:          # Python 3.12 and older don't show the line
        answer["why"] = _why("Python", Advice(f"Python doesn't know `{name[1]}` here.", "Is the file with it saved? A white dot on its tab in VS Code means no: press **Ctrl+S**. If it is, look for a typing mistake in the name."))
        return
    file = ROOT.joinpath(*wanted[1].split(".")).with_suffix(".py")
    shown = file.relative_to(ROOT).as_posix()
    try:
        tree = ast.parse(file.read_text(encoding="utf-8"))
    except (OSError, ValueError, SyntaxError):
        tree = ast.Module([], [])
    known = [n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))] + [t.id for n in tree.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)]
    if name[1] in known:
        answer["note"] = f"`{name[1]}` is in `{shown}` now. {AGAIN}"
        return
    near = difflib.get_close_matches(name[1], known, 1, 0.8)
    answer["why"] = _why("Python", Advice(f"There's no `{name[1]}` in `{shown}`, the way it's saved now.", f"Do you mean `{near[0]}`?" if near else
                                          "Is the file saved? A white dot on its tab in VS Code means no: press **Ctrl+S**, and run the line again."))


def _look(source: str, said: str, line: int, spot: list[int] | None) -> dict | None:
    """A message doesn't show what was in the names. So this is a line that prints them: print(f"{stake=} {odds=}")."""
    if said.partition(":")[0].rpartition(".")[2] not in ("TypeError", "KeyError", "IndexError", "ValueError", "AttributeError", "ZeroDivisionError", "InvalidOperation", "ParserError"):
        return None
    try:
        tree = ast.parse(source)
    except SyntaxError:         # it's the wrong script
        return None
    stmt = max((n for n in ast.walk(tree) if isinstance(n, ast.stmt) and n.lineno <= line <= n.end_lineno), key=lambda n: (n.lineno, n.col_offset), default=None)
    parts = [stmt] if stmt and not hasattr(stmt, "body") else [getattr(stmt, "iter", None) or getattr(stmt, "test", None), *(i.context_expr for i in getattr(stmt, "items", []))]
    nodes = sorted((n for p in parts if p for n in ast.walk(p) if hasattr(n, "lineno")), key=lambda n: (n.lineno, n.col_offset))
    row = source.split("\n")[stmt.lineno - 1] if stmt else ""
    if not nodes or re.match(r"\s*(?:elif|while|else|except|finally|case|@|async def|def|class)\b", row) or isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return None
    names = [n for n in nodes if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)]
    called = {id(n.func) for n in nodes if isinstance(n, ast.Call)}
    inner = {x.id for n in nodes if isinstance(n, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)) for g in n.generators for x in ast.walk(g.target) if isinstance(x, ast.Name)}
    inner |= {a.arg for n in nodes if isinstance(n, ast.Lambda) for a in n.args.args}
    known = {(a.asname or a.name).partition(".")[0] for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
    known |= {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))} | set(dir(builtins)) | {"self", "cls"}
    inside = lambda n: not spot or (spot[0], spot[1]) <= (n.lineno, n.col_offset) and (n.end_lineno, n.end_col_offset) <= (spot[2], spot[3])        # noqa: E731
    found = list(dict.fromkeys(n.id for n in names if id(n) not in called and inside(n) and n.id not in inner | known))[:4]
    if not found:
        return None
    return {"line": stmt.lineno, "code": f"{row[:len(row) - len(row.lstrip())]}print(f\"{' '.join('{' + n + '=}' for n in found)}\")"}


def _signs(said: str, source: str, line: int) -> str:
    """Airflow and old versions of Python don't mark the place in the line with ^^^. If only one part of it can be meant, this does it."""
    try:
        nodes = [n for n in ast.walk(ast.parse(source)) if getattr(n, "lineno", 0) == getattr(n, "end_lineno", -1) == line]
    except SyntaxError:
        return ""
    kind, _, rest = said.partition(": ")
    if kind in ("KeyError", "IndexError"):
        found = [n for n in nodes if isinstance(n, ast.Subscript)]
        found = [n for n in found if isinstance(n.slice, ast.Constant) and repr(n.slice.value) == rest] or found
    elif kind == "ZeroDivisionError" or "unsupported operand" in rest:
        found = [n for n in nodes if isinstance(n, ast.BinOp)]
    elif m := re.search(r"has no attribute '(\w+)'", rest):
        found = [n for n in nodes if isinstance(n, ast.Attribute) and n.attr == m[1]]
    else:
        found = []
    if len(found) != 1:
        return ""
    row = source.split("\n")[line - 1].encode("utf-8")
    a, b = (_wide(row[:col].decode("utf-8", "ignore").lstrip()) for col in (found[0].col_offset, found[0].end_col_offset))
    return "    " + " " * a + "^" * (b - a)


def _spark(stop: Stop, source: str, frame: Frame) -> tuple[str, dict] | None:
    """An error of Spark. If its own rules don't know it, the line of the script is there at least."""
    words, advice, spot = sparkerrors.explain(stop.said, stop.more, source, frame.line, _queries)
    if not advice and not re.match(r"(?:pyspark|py4j)\.", stop.said):
        return None
    if not spot:
        rows = source.split("\n")
        start, row = sum(len(r) + 1 for r in rows[:frame.line - 1]), rows[frame.line - 1]
        spot = start + len(row) - len(row.lstrip()), start + len(row.rstrip())
    return words, _why("Spark", advice, source, spot)


def _own(frames: list[Frame]) -> tuple[Mine | None, int]:
    """The last place that is the player's own code. Everything behind it is inside of a library."""
    paths = {f.path: i for i, f in enumerate(frames)}           # a function that calls itself can be there a thousand times
    for path in sorted(paths, key=lambda p: -paths[p])[:300]:
        if mine := _find(path):
            return mine, paths[path]
    return None, next((i for i in range(len(frames) - 1, -1, -1) if not LIBRARY.search(frames[i].path) and not _ours(frames[i].path)), -1)


def _own_module(name: str, mine: Mine, kind: str) -> Advice | None:
    """`No module named 'pipelin'`: is it a file or a folder of the player's, and not a library?"""
    home = next(h for h in (SHOP.resolve(), ROOT.resolve()) if mine.file.is_relative_to(h))
    folders = [f for f in mine.file.parents if f.is_relative_to(home)]
    known = {f.stem: folder for folder in reversed(folders) for f in folder.iterdir() if (f.suffix == ".py" and f != mine.file or f.is_dir() and any(f.glob("*.py"))) and f.name[0] not in "._"}
    if name in known:
        start = known[name].relative_to(home).as_posix()
        where = "the project folder" if start == "." else f"the folder `{start}`"
        how = "python -m pytest" if kind == "pytest" else f"python -m {'.'.join(mine.file.relative_to(known[name]).with_suffix('').parts)}"
        return Advice(f"`{name}` is your own, but Python doesn't look in the place where it is.", f"Start it from {where}, and with `-m`: `{how}`.")
    near = difflib.get_close_matches(name, known, 1, 0.75)
    return Advice(f"Python can't find anything with the name `{name}`.", f"Do you mean `{near[0]}`?") if near else None


def _library(name: str, path: str, mine: Mine | None) -> Advice:
    """`No module named 'duckdb'`: there are many Pythons, and it's missing in one of them. The path of the script says in which one."""
    package, shop = pyerrors.PACKAGE.get(name, name), bool(mine and mine.file.is_relative_to(SHOP.resolve()))
    if path.startswith("/") and not Path(path).exists():
        return Advice(f"The library `{name}` isn't in the container that ran this script.",
                      f"A container has a Python of its own. Does its image come from a `Dockerfile` of yours? Then write `{package}` into the line with `pip install`, and build the image again.")
    if name in ("pyspark", "airflow"):
        return Advice(f"`{name}` isn't on your computer. It's only in the container of {name.removeprefix('py').title()}.", "So start the script in there, with the command from your task.")
    if name in (pyerrors.LIBRARIES if shop else COURSE):
        return Advice(f"The library `{name}` isn't installed in the Python that ran this script.",
                      "Does the line in your terminal start with `(.venv)`? If not, run `.\\.venv\\Scripts\\Activate.ps1` in the project folder, and start the script again. If it does, run `python -m pip install -r requirements.txt`" + (f", with a line for `{package}` in this file." if shop else "."))
    return pyerrors.not_installed(name)


def _seen(source: str, error: str, name: str, mine: Mine, stop: Stop) -> dict | None:
    """What the names in that line stood for. It asks the function that does it in the player's process, with the values that pytest has printed."""
    where = pyerrors._spot(source, error, name)
    if not where:
        return None
    line, spot = where
    places = [(spot[0], spot[2], spot[1], spot[3])] if spot else [(None,) * 4]
    code = SimpleNamespace(co_filename=str(mine.file), co_name="", co_varnames=(), co_positions=lambda: places)
    step = SimpleNamespace(tb_frame=SimpleNamespace(f_code=code, f_locals=stop.values, f_globals={}), tb_lineno=line, tb_lasti=0, tb_next=None)
    return pyerrors.remember(SimpleNamespace(__traceback__=step), mine.file.name)


def _half(lines: list[str], code: str, tables) -> dict | None:
    """Only the last line of a traceback, or everything but the last line."""
    if any(HEAD.match(line) or FRAME.match(line) for line in lines):
        return _answer("python", needs="more", note="The last line is missing, and it says what went wrong. Copy the text down to its end.")
    rows = [line for line in lines if line.strip()]
    if 0 < len(rows) <= 6 and (m := ERROR.match(rows[0])) and m["kind"] != "Error" and re.search(r"^(?:psycopg|_?duckdb)\.|(?:Error|Exception|Interrupt|Iteration)$", m["kind"]) and (m["rest"] or "." in m["kind"]):
        if (said := _inside(Stop([], rows[0], rows[1:]))) and (found := _database([("ERROR:  " if said.postgres else "") + m["rest"], *rows[1:]], code, tables)):
            return found            # a message of a database that came through Python
        if _away("\n".join(rows)):
            return None             # _database() knows it, and nobody needs the script for it
        return _answer("python", rows[0], needs="more", note="That's only the end of the message. The lines above it say in which line of your script it happened, so copy everything from `Traceback` on.")
    return None


# ---------------------------------------------------------------- a command that didn't even start

PACKAGES = ["faker", "psycopg", "python-dotenv", "duckdb", "pandas", "polars", "dbt-duckdb", "dbt-core", "pytest", "ruff", "boto3", "pyspark", "requests", "confluent-kafka", "apache-airflow",
            "sqlalchemy", "pyarrow", "numpy", "jupyter", "black", "fastapi", "uvicorn", "great-expectations"]


def _command(lines: list[str]) -> dict | None:
    """Python can't find the script, or pip can't find the package."""
    for line in lines:
        if m := re.search(r"can't open file '(.+?)': \[Errno 2\]", line):
            return _no_script(m[1].replace("\\\\", "\\"), m[0])
        if m := re.search(r"No matching distribution found for ([\w.-]+)", line):
            offers = re.search(r"\(from versions: (.+?)\)", "\n".join(lines))
            answer = _answer("pip", line.strip())
            if offers and offers[1] != "none":
                answer["why"] = _why("pip", Advice(f"The package `{m[1]}` exists, but not in the version that you want.", f"The newest one that fits your Python is `{offers[1].split(', ')[-1]}`."))
            else:
                near = difflib.get_close_matches(m[1].lower(), PACKAGES, 1, 0.7)
                answer["why"] = _why("pip", Advice(f"pip can't find a package with the name `{m[1]}`.", f"Do you mean `{near[0]}`?" if near and near[0] != m[1].lower() else "Look for a typing mistake, and for the internet connection. Some packages also aren't ready yet for a very new version of Python."))
            return answer
    return None


def _terraform(lines: list[str]) -> dict | None:
    """Terraform has stopped (task 11.T). It names the file without its folder, because it works in there."""
    if not (found := tferrors.read(lines)):
        return None
    answer = _answer("terraform", found.said, why=_why("Terraform", found.advice) if found.advice.what else None, how=found.how)
    if found.file:
        file = ROOT / "infra" / found.file.replace("\\", "/").split("/")[-1]
        _place(answer, f"infra/{file.name}", found.line)
        answer["open"] = f"{file.as_posix()}:{found.line}" if file.is_file() else ""
        answer["rows"] = {"what": found.said, "where": re.compile(rf"\bon {re.escape(found.file)} line {found.line}\b")}
    return answer


def _git(lines: list[str]) -> dict | None:
    """Git has stopped, or it didn't understand a command."""
    if found := giterrors.read(lines):
        return _answer("git", found.said, why=_why("Git", found.advice), how=found.how)
    return None


def _shell(lines: list[str]) -> dict | None:
    """Linux, Docker or the terminal of Windows couldn't do what a command wanted."""
    if not (found := shellerrors.read(lines)):
        return None
    who = {"linux": "Linux", "docker": "Docker", "windows": "Windows"}[found.kind]
    return _answer(found.kind, found.said, why=_why(who, found.advice), how=shellerrors.HOW["killed" if re.search(shellerrors.KILLED, found.said) else found.kind])


def _no_script(path: str, said: str) -> dict:
    """python practice/bett.py: is there one with nearly the same name, or in another folder?"""
    parts = [p for p in re.split(r"[\\/]+", path) if p]
    answer = _answer("python", said, how="Python didn't even start your script, because it can't find the file. So nothing in your code is wrong.")
    windows = re.match(r"[A-Za-z]:[\\/]", path)
    homes = [h for h in (ROOT.resolve(), SHOP.resolve()) if h.is_dir()]
    if windows:
        home = next((h for h in homes if Path(path).is_relative_to(h)), None)
        inside = Path(path).relative_to(home).parts if home else ()
    else:           # in a container, the project has another name
        home, inside = next(((h, tuple(parts[i:])) for i in range(len(parts)) for h in homes if h.joinpath(*parts[i:-1]).is_dir() and (i < len(parts) - 1 or h == homes[0])), (None, ()))
    if not home:
        answer["why"] = _why("Python", Advice(f"There's no file `{parts[-1]}` in the folder where Python looks for it.", "Compare the command with the name of the file, and with the folder that your terminal shows."))
        return answer
    shown = "/".join(inside)
    if home.joinpath(*inside).is_file():
        answer["note"] = f"`{shown}` is there now. {AGAIN}"
        return answer
    names = {}
    for folder, folders, files in os.walk(home):
        folders[:] = [f for f in folders if f[0] not in "._" and f not in ("node_modules", "venv") and not (home == homes[0] and Path(folder) == home and f in OURS)]
        names |= {(Path(folder) / f).relative_to(home).as_posix(): f for f in files if f.endswith(".py")}
    same = next((n for n, f in names.items() if f == parts[-1]), "")
    near = difflib.get_close_matches(shown, names, 1, 0.75)
    if same and windows and len(inside) > 1 and "/".join(inside[1:]) == same:
        fix = f"The file is `{same}`. Your terminal already stands in the folder `{inside[0]}`: go up with `cd ..`, and run it again."
    elif same:
        fix = f"The file is `{same}`, so write the whole way: `python {same}`."
    else:
        fix = f"Do you mean `{near[0]}`?" if near else "Is it saved under this name? Look at the list of files in VS Code."
    answer["why"] = _why("Python", Advice(f"There's no file `{shown}`.", fix))
    return answer


def _output(lines: list[str]) -> dict:
    """Airflow only says that a command failed. The last thing that the command itself wrote comes nearest to the reason."""
    end = next((i for i, line in enumerate(lines) if line.startswith("Command exited with return code")), len(lines))
    start = next((i for i in range(end - 1, -1, -1) if lines[i] == "Output:"), end)
    wrote = [line for line in lines[start + 1:end] if line.strip()]
    known = shellerrors.read(wrote[-1:])
    return _answer("airflow", wrote[-1].strip() if wrote else "Bash command failed", why=_why("Linux", known.advice) if known and known.kind == "linux" else None,
                   how="`Bash command failed` only says that your command stopped. The reason is in the lines above it, after `Output:`.")


# ---------------------------------------------------------------- databases

class Said(NamedTuple):
    """What a database says, without the words of the program around it."""
    text: str                   # PostgreSQL: the first line. DuckDB: everything but the place
    postgres: bool
    hint: str = ""
    row: tuple[int, str, int, int] | None = None        # LINE 3: the number, the text of the line, where the signs under it start, and how many they are
    position: int = 0           # DBeaver counts the letters from the start of the query
    query: str = ""             # a few messages show all of it
    detail: str = ""            # which value is there twice, or which table still needs this one


DUCK = re.compile(r"(?:SQL Error: java\.sql\.SQLException: )?(?P<kind>(?:Parser|Binder|Catalog|Conversion|Constraint|Invalid Input|Out of Range|IO|Dependency|Transaction|Permission|Not implemented) Error):\s*(?P<rest>.*)$")
POSTGRES = re.compile(r"(?P<sure>psql:.*?:\d+: |SQL Error(?: \[\w+\])?: )?(?:ERROR|FEHLER|ERREUR|ОШИБКА|ERRO|ERRORE|HATA):(?P<gap> +)(?P<rest>.+?)(?: at character (?P<at>\d+))?$")
OUTSIDE = re.compile(r"(?:IO|Permission) Error")         # a file is missing, or another program uses it. The query can't say more about that
OPEN = re.compile(r"SQL Error(?: \[\w+\])?: (?P<said>Unterminated [\w ]+? started at position (?P<at>\d+)) in SQL (?P<sql>.+?)\. Expected ", re.S)
NAMES = re.compile(r'"([^"\n]+)"|^column ([^"\s]+) does not exist|^function ([\w.]+)\(|^operator does not exist: .*?([^\w\s\[\]]+) |\bwith name ([^\s!]+) does not exist')
DETAIL = re.compile(r"\s*(?:DETAIL|Detail|DÉTAIL|Détail|DETALLE|Detalle|DETALHE|Detalhe|DETTAGLI|Dettaglio|ПОДРОБНОСТИ|Подробности) ?: *(.*)$")
HINT = re.compile(r"\s*(?:HINT|Hint|Hinweis|HINWEIS|Indice ?|ASTUCE|Подсказка|ПОДСКАЗКА): *(.*)$")


def _said(lines: list[str]) -> tuple[Said, int] | None:
    """The last message of a database in the text, and the number of its first line."""
    if m := OPEN.search("\n".join(lines)):
        first = "\n".join(lines).count("\n", 0, m.start())
        return Said(m["said"], True, position=int(m["at"]) + 1, query=m["sql"]), first
    for first in range(len(lines) - 1, -1, -1):
        if DUCK.match(lines[first].strip()) or POSTGRES.match(lines[first].strip()):
            said = _message(lines, first)
            sure = POSTGRES.match(lines[first].strip())
            # pip and Docker write ERROR: …, too. And if nobody could reach the database, it isn't about a query. So FATAL: … is never one
            if not said.postgres or not AWAY.search(said.text) and (sure["sure"] or len(sure["gap"]) > 1 or said.row or said.position or any(rule.search(said.text) for rule, _ in sqlerrors.RULES)):
                return said, first
    return None


def _message(lines: list[str], first: int) -> Said:
    """The message that starts in this line."""
    duck, post = DUCK.match(lines[first].strip()), POSTGRES.match(lines[first].strip())
    text = f"{duck['kind']}: {duck['rest']}" if duck else post["rest"]
    hint, place, position, query, detail = "", None, int(post["at"] or 0) if post and not duck else 0, "", ""
    for k in range(first + 1, min(len(lines), first + (200 if duck else 40))):          # DuckDB can list 50 functions before it shows the place
        row = lines[k]
        if m := re.match(r"\s*LINE (\d+): ?(.*)$", row):
            signs = lines[k + 1] if k + 1 < len(lines) else ""
            if "^" in signs and not signs.strip(" ^"):
                place = int(m[1]), m[2], signs.index("^") - m.start(2), signs.count("^")
            if duck:
                break
        elif PROMPT.match(row) or AFTER.match(row):
            break
        elif post and (m := re.match(r"STATEMENT:  (.*)$", row)):          # the database's own log shows the query, too
            rest = [r.removeprefix("\t") for r in lines[k + 1:next((n for n in range(k + 1, len(lines)) if not lines[n].startswith("\t")), len(lines))]]
            query = "\n".join([m[1], *rest])
            break
        elif m := HINT.match(row):
            hint = m[1]
        elif post and (m := DETAIL.match(row)):
            detail = m[1]
        elif detail and " depends on " in row:          # everything that still needs a table, one in each line
            detail += "\n" + row.strip()
        elif post and (m := re.match(r"\s*[^\W\d_]+ ?: (\d+)$", row)):
            position = int(m[1])
        elif duck and row.strip() and k < first + 40:
            text += ("" if text.endswith(": ") else "\n") + row.strip()
    return Said(text, bool(post), hint, place, position, query, detail)


def _advise(said: Said, sql: str, at: tuple[int, int] | None, tables) -> tuple[Advice | None, tuple[int, int] | None] | None:
    """Asks sqlerrors.py. It wants an error like the one of psycopg, or the text of DuckDB."""
    if said.postgres:
        return sqlerrors.advise(sql, SimpleNamespace(diag=SimpleNamespace(message_primary=said.text, message_hint=said.hint, message_detail=said.detail, statement_position=str(at[0] + 1) if at else None)), tables)
    text = said.text
    if at:
        n, start = sql.count("\n", 0, at[0]), sql.rfind("\n", 0, at[0]) + 1
        head = f"LINE {n + 1}: "
        text += f"\n\n{head}{sql[start:].split(chr(10))[0]}\n{' ' * (len(head) + _wide(sql[start:at[0]]))}{'^' * max(1, _wide(sql[at[0]:at[1]]))}"
    return sqlerrors.advise(sql, text)


def _wide(text: str) -> int:
    return sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


# Nobody reached the database, in the words of psycopg, DuckDB, psql and DBeaver. A text can be long, so every part has a limit.
AWAY = re.compile(r"connection to server|connection timeout expired|TCP/IP|(?:translate|resolve) host|UnknownHostException|password authentication failed|no password (?:was provided|supplied)|"
                  r"FATAL: +(?:database|role) |database system is|closed the connection unexpectedly|terminating connection due to")
SERVER = r"""connection to server at "(?P<host>[^"\s]{1,100})"(?: \([^()]{1,60}\))?, port (?P<port>\d{1,5}) failed: """
OFF = re.compile(SERVER + r"""(?:Connection refused|timeout expired|[^"]{0,200}?/1006[01]\))"""
                 r"""|(?<![\w.-])(?P<host2>[\w.-]{1,100}|\[[\da-f:]{2,45}\]):(?P<port2>\d{1,5})\b[^:]{5,250}?TCP/IP"""               # DBeaver, in every language
                 r"""|connection timeout expired(?:.{0,90}?host: '(?P<host3>[^'\s]{1,100})', port: (?P<port3>\d{1,5}))?""")
HERE = ("localhost", "127.0.0.1", "::1", "[::1]")
START = "Open **Docker Desktop**, and wait until it says *Engine running*. Then run `docker compose up -d` in the project folder, and try again."
SERVICES = "Is PostgreSQL installed on Windows, without Docker? Then open the program **Services**, and start it there."


def _away(text: str, path: str = "") -> Advice | None:
    """Nobody reached the database: it's switched off, or it says no to the login. After every restart of a computer, Docker is off, so this happens to everybody."""
    if not AWAY.search(text):
        return None
    text, env = re.sub(r"\s+", " ", text), read_env()
    inside = path.startswith("/opt/project")            # the container of Airflow
    if m := re.search(r"""could not translate host name "([^"]{1,100})"|failed to resolve host '([^']{1,100})'|UnknownHostException: (\S{1,100})""", text):
        host = m[1] or m[2] or m[3]
        if host != "db":
            return Advice(f"There's no computer with the name `{host}`.", "Look for a typing mistake in the address. Your own database is at `localhost`.")
        if inside:
            return Advice("The database isn't running. `db` is the name of its container, and only a running container has an address.",
                          "Start it in the project folder: `docker compose start db`. Airflow's next attempt will work then.")
        return Advice("`db` is an address inside of Docker. Your own computer doesn't know it.", "In a script that you start in the terminal, and in DBeaver, the address is `localhost`.") if re.match(r"[A-Za-z]:", path) else \
            Advice("`db` is an address inside of Docker, and nobody answers there.", "In Airflow, this means that the database is off: run `docker compose start db` in the project folder. In a script that you start yourself, the address is `localhost`.")
    if m := OFF.search(text):
        host, port = m["host"] or m["host2"] or m["host3"] or "", m["port"] or m["port2"] or m["port3"] or ""
        if inside and host in HERE:
            return Advice(f"Inside of a container, `{host}` is the container itself, and there's no database in it.",
                          "The database is another container, and its address is `db`. Two places say so, like in task 6.2: `POSTGRES_HOST: db` in `docker-compose.yml`, and `os.getenv(\"POSTGRES_HOST\", \"localhost\")` in the script. After a change in the first one, run `docker compose up -d`.")
        if host == "db" and port != "5432":
            return Advice(f"Nobody answers at `db`, port `{port}`. This number is only for your own computer. From one container to another, the database always has the port `5432`.",
                          "In `docker-compose.yml`, `POSTGRES_PORT: \"5432\"` must stand under `environment:` of Airflow, like in task 6.2. Add it, and run `docker compose up -d`.")
        if host == "db":            # if the container is off, it has no address. So this one runs
            return Advice("The container of the database runs, but the database in it isn't ready yet.",
                          "It needs a few seconds after a start, so Airflow's next attempt will probably work. If it stays like this, `docker compose logs db` shows the reason.")
        if port and host in HERE and port != (own := env.get("POSTGRES_PORT") or "5432"):
            return Advice(f"Nobody answers at `{host}`, port `{port}`.", f"Your database uses the port `{own}`" + (", like your `.env` says." if env.get("POSTGRES_PORT") else "."))
        where = f"Nobody answers at `{host}`, port `{port}`" if port else "Nobody answered in time"
        return Advice(f"{where}. So the database isn't running.", START if (ROOT / "docker-compose.yml").is_file() else f"{START} {SERVICES}")
    if m := re.search(r'password authentication failed for user "([^"]{1,100})"', text):
        own = env.get("POSTGRES_USER")
        repair = give_password(m[1] if re.fullmatch("[A-Za-z0-9_-]+", m[1]) else None)
        return Advice(f"The database is running, but it doesn't accept this password for the user `{m[1]}`.", f"In your `.env`, the user is `{own}`." if own and own != m[1] else
                      "Compare it with `POSTGRES_PASSWORD` in your `.env`. Is it the same? Then the database still has an older one: Postgres reads `.env` only when it starts for the first time. "
                      f"You don't know the old one anymore? Then {repair}.")
    if re.search(r"no password supplied|authentication, but no password was provided", text):
        return Advice("The database wants a password, and it didn't get one.", "DuckDB takes it from `PGPASSWORD`. So your script needs this line before `ATTACH`: `os.environ[\"PGPASSWORD\"] = os.environ[\"POSTGRES_PASSWORD\"]`."
                      if "Unable to connect to Postgres" in text else "Is there a `POSTGRES_PASSWORD` in your `.env`? And does the script call `load_dotenv()` before it connects?")
    if m := re.search(r'FATAL: (database|role) "([^"]{1,100})" does not exist', text):
        thing, own = ("database", env.get("POSTGRES_DB")) if m[1] == "database" else ("user", env.get("POSTGRES_USER"))
        return Advice(f"The database server is running, but it has no {thing} with the name `{m[2]}`.", f"In your `.env`, the name is `{own}`." if own and own != m[2] else
                      "Look for a typing mistake." if not own else "That's the name in your `.env`, but Postgres reads this file only when it starts for the first time. So it still has the name from before.")
    if re.search("database system is (?:starting up|not yet accepting)|" + SERVER + "server closed the connection unexpectedly", text):
        return Advice("The database is just starting.", "Wait a few seconds, and try again.")
    if "terminating connection due to administrator command" in text and "Attempting reset: Succeeded" in text:
        return Advice("Somebody has ended this connection, for example with `pg_terminate_backend`. An open transaction is gone, and nothing of it was saved.",
                      "`psql` has already connected again, so you can go on. Start your transaction once more from `BEGIN;`.")
    if re.search(r"server closed the connection unexpectedly|terminating connection due to administrator command", text):
        return Advice("The database stopped while your script was working with it.", "Was the container stopped or started again in this moment? Run `docker compose up -d` in the project folder, and then your script once more.")
    return None


def _database(lines: list[str], code: str, tables) -> dict | None:
    found = _said(lines)
    after = lines[found[1]:] if found else lines
    if away := _away("\n".join(after)):         # nothing came as far as a query
        return _answer("sql", next(line for line in after if AWAY.search(line)).strip(), why=_why("", away))
    if not found:
        return None
    said, first = found
    answer = _answer("sql", said.text.split("\n")[0])
    if OUTSIDE.match(said.text):
        return answer
    answer["rows"] |= {"where": re.compile(rf"^\s*LINE {said.row[0]}: " if said.row else rf"^\s*[^\W\d_]+ ?: {said.position}$"), "detail": said.detail.split("\n")[0], "hint": said.hint}
    if said.position:
        answer["where"] = f"Letter {said.position:,} of your query"
        answer["how"] = f"`{said.position}` counts the letters from the start of the query, with every space and every line end."
    for sql in (code, said.query, *_typed(lines[:first]), _alone(said)):
        if sql.strip() and (why := _query(sql, said, tables, sql is not code)):
            answer["why"], answer["where"] = why
            answer["note"] = ""
            return answer
        if sql and sql is code:
            if re.match(r"(?!operator|schema).*(?:does not exist|not found)", said.text) and _named(sql, said) and (why := _query(sql, said._replace(row=None, position=0), tables)):
                answer["why"], answer["where"] = why
                answer["note"] = "This isn't exactly the query of the message, because there, the word stands at another place. But here's only one like it."
                return answer
            answer["note"] = "This isn't the query of this message: at the place that it names, there's something else. Paste the one that you ran."
    if alone := _advise(said, "", None, tables):          # a table has refused a row, and the message says why
        return {**answer, "why": _why("", alone[0]), "note": ""}
    answer["needs"] = "query"
    if not code and (saved := _saved(said, tables)):
        answer["why"], mine = saved
        _place(answer, mine.name, answer["why"]["lines"][-1]["n"] if answer["why"]["lines"] else 0, mine)
        answer["note"] = f"The game found this query in `{mine.name}`. Did you run another one?"
    return answer


def _query(sql: str, said: Said, tables, alone: bool = False) -> tuple[dict, str] | None:
    """The explanation of a query, and its place in words. None if it isn't the one of the message.

    In the terminal, there can be other queries above it. `alone` leaves them out, and counts the lines like the message does."""
    best = None
    for a, b, at in _fits(sql, said):
        if at and a and not QUERY.match(sql[a:b]):          # the rest of a query, after a `;` in its middle
            a, at = 0, (a + at[0], a + at[1])
        if at and "at end of input" in said.text:           # DBeaver sends the query without its ;
            b = a + at[0]
        advice, place = _advise(said, sql[a:b], at, tables) or (None, None)
        if advice or at:
            why = _why("", advice, sql[a:b], place) if alone else _why("", advice, sql, (a + place[0], a + place[1]) if place else None)
            found = why, f"Line {why['lines'][-1]['n']} of your query" if why["lines"] else ""
            if place:
                return found
            best = best or found
    return best


LATER = re.compile(r'(?:Binder Error: )?Column "(\w+)" referenced that exists in the SELECT clause')          # SELECT event ->> name AS name. DuckDB names no place


def _saved(said: Said, tables) -> tuple[dict, Mine] | None:
    """The query, if it stands in one of the player's files of today, and the word at the place is the one in the message."""
    key = LATER.match(said.text)
    files = sorted((ROOT / "sql").glob("*.sql"), key=lambda f: -f.stat().st_mtime)[:20] if said.position or said.row or key else []
    for file in files:
        if key and not (file.stat().st_size < 50_000 and re.search(rf"->>?\s*{key[1]}\b", _text(file))):
            continue
        if time.time() - file.stat().st_mtime < 86_400 and file.stat().st_size < 50_000 and (found := _query(_text(file), said, tables)) and found[0]["what"]:
            return found[0], Mine(file, f"sql/{file.name}", "")
    return None


def _alone(said: Said) -> str:
    """The query, if the message shows all of it: LINE 1: SELECT … ;"""
    return said.row[1] if said.row and said.row[0] == 1 and QUERY.match(said.row[1]) and said.row[1].rstrip().endswith(";") else ""


def _typed(lines: list[str]) -> list[str]:
    """What stands above the message can be the query, maybe with the prompts of psql or DuckDB: everything, or only the last part of it."""
    if sum(map(len, lines := lines[-300:])) > 30_000:
        return []
    rows = [re.sub(r"^(?:\w+[=\-'\"(*][#>] |(?:memory )?D |[·‣] )", "", line) for line in lines]
    rows = [row for row in rows if not re.match(r"\.[a-z]+\b", row)]          # .read sql/a.sql is for DuckDB, and no part of a query
    starts = [i for i in range(len(rows) - 1, -1, -1) if QUERY.match(rows[i]) and not rows[i][:1].isspace()][:3]
    return ["\n".join(rows[i:]).strip("\n") for i in ([0] if starts or 0 < sum(1 for row in rows if row) < 40 else []) + starts]


def _statements(sql: str) -> Iterator[tuple[int, int]]:
    """Where a query can start and end: the whole text, and each part between two `;` or empty lines."""
    toks = tokens(sql)
    ends, words = [t.a for t in toks if t.text == ";"], [t.a for t in toks]
    word = lambda a: words[k] if (k := bisect.bisect_left(words, a)) < len(words) else a          # noqa: E731 - the first one after spaces and comments
    starts = [0, *(e + 1 for e in ends), *(m.end() for m in re.finditer(r"\n[ \t]*\n", sql))]
    most = 500_000          # letters. A long file with many empty lines would take too much time
    for a in dict.fromkeys([*(re.compile(r"\s*").match(sql, a).end() for a in starts), *map(word, starts), *starts]):
        if re.compile(r"[^ \n;]").search(sql, a) and most > 0:
            b = ends[k] + 1 if (k := bisect.bisect_left(ends, a)) < len(ends) else len(sql)
            most -= b - a
            yield a, b
    yield 0, len(sql)


def _fits(sql: str, said: Said) -> Iterator[tuple[int, int, tuple[int, int] | None]]:
    """The parts of the text that can be the query of the message, with the place in each. The best ones come first."""
    if not said.row and not said.position:
        yield from ((a, b, _named(sql[a:b], said)) for a, b in _statements(sql))
        return
    found = []
    for a, b in _statements(sql):
        part = sql[a:b]
        if said.row:            # in a script, the query often starts with an empty line, and nobody copies that. Then the numbers don't fit
            n = said.row[0] - 1
            places = [next((at for k in sorted(range(part.count("\n") + 1), key=lambda k: abs(k - n))[:200] if (at := _line(part, said, k))), None)]
        else:       # DBeaver counts a line end of Windows as two letters, and on the page, it's only one
            places = [(at, at) for size in (2, 1) if (at := _count(part, said.position - 1, size)) is not None]
        found += [(_word(part, at, said), a, b, at) for at in places if at]
    yield from ((a, b, at) for fits, a, b, at in sorted(found, key=lambda f: -f[0]) if fits)


def _count(sql: str, position: int, size: int) -> int | None:
    """The place after so many letters, if every line end is `size` letters long."""
    at = 0
    for i, letter in enumerate(sql):
        if at >= position:
            return i
        at += size if letter == "\n" else 1
    return len(sql) if at == position else None


def _word(sql: str, place: tuple[int, int], said: Said) -> int:
    """Does the word at this place fit the message? 3: it's exactly the name in the message. 2: yes. 1: it's possible. 0: no."""
    at = place[0]
    if "at end of input" in said.text:
        return 0 if sql[at:].strip(" \n;") else 2
    toks = tokens(sql)
    i = next((i for i, t in enumerate(toks) if t.a == at), None)
    if i is None:
        return 0
    if re.search(r'"(?: named in key does not exist| are not allowed)$', said.text):         # it names a column or the table, and the place is the rule
        return 2 * (toks[i].up in ("PRIMARY", "UNIQUE", "CONSTRAINT"))
    names = [n for m in NAMES.finditer(said.text.split("\n")[0]) for n in m.groups() if n]         # the lines below it have other names: Did you mean "bets"?
    if not names:
        here, after = toks[i].text, toks[i + 1].text if i + 1 < len(toks) else ""
        if here in (".", ",", ")", ";"):
            return 0
        if said.text.startswith("invalid input syntax for type json"):         # it points at the text that isn't JSON
            return 2 * (here[0] == "'")
        if said.text.startswith("SELECT *"):
            return 2 * (here == "*")
        if said.text.startswith("count(*) must"):
            return 2 * (after == "(" and toks[min(i + 2, len(toks) - 1)].text == ")")
        if re.match(r"(?:aggregate|window) function", said.text):          # the function, and it can stand in another part of the query
            return 2 * (after in ("(", "."))
        if clause := re.match(r"argument of (WHERE|HAVING|JOIN)", said.text):
            case = sqlerrors.Case(sql, "", None, None)
            behind = case.on(i) + 1
            alone = behind >= len(toks) or toks[behind].up not in ("=", "<", ">", "<=", ">=", "<>", "!=", "==", "=>", "=<", "::", "IN", "IS", "LIKE", "ILIKE", "BETWEEN")
            return 2 * (alone and case.clause(at) == {"JOIN": "ON"}.get(clause[1], clause[1]))
        return 1
    last = i
    while last + 2 < len(toks) and toks[last + 1].text == ".":
        last += 2
    marked = [t for t in toks if at <= t.a < place[1]]           # DuckDB marks `stake => 5`, and PostgreSQL only the first sign of `=>`
    words = {w for t in (toks[i], toks[last], *marked) for w in ((t.text[1:-1],) if t.text[0] in "\"'" else (t.text, t.text.lower()))}
    whole = "".join(t.text.strip('"') for t in toks[i:last + 1 if "at or near" not in said.text else i + 1]).lower()
    if re.match(r"column \w+\.\w+ does not exist", said.text):          # PostgreSQL points at the p of p.stake, and not at another stake
        return 3 * (whole in {n.lower() for n in names})
    if not any(n in words or n.rpartition(".")[2] in words or n.partition(".")[0] in words or "at or near" in said.text and toks[i].text.startswith(n) for n in names):
        return 0
    before = toks[i - 1].up if i else ""
    if sqlerrors._is_name(toks[i]) and (before == "AS" if "column" in said.text.lower() else "at or near" in said.text and before in {*sqlerrors.HANGING, "("}):
        return 1                # after AS, it's a new name, and after SELECT, every name is allowed. So there's probably a better place
    return 3 if whole in {n.lower() for n in names} else 2


def _named(sql: str, said: Said) -> tuple[int, int] | None:
    """The place, if the message has none, but a name that stands only once in the query."""
    for name in (n for m in NAMES.finditer(said.text.split("\n")[0]) for n in m.groups() if n):
        places = [(t.a, t.b) for t in tokens(sql) if t.text.strip("\"'").lower() == name.rpartition(".")[2].lower()]
        if len(places) == 1:
            return places[0]
    return None


# ---------------------------------------------------------------- a query that stands in a file

class Gap(NamedTuple):
    """A part of the file where the database saw something else: {day} in a script, {{ ref('stg_bets') }} in a model of dbt."""
    a: int
    b: int
    name: str = ""


class Text(NamedTuple):
    """A query in the player's file. Its gaps are filled up, so that every letter keeps its place."""
    text: str
    places: list[tuple[int, int]]       # where each letter stands in the file. For \n in a text, that's two signs
    gaps: list[Gap]
    node: ast.AST | None = None


LITERAL = re.compile(r"""([rRbBuUfF]{0,2})(\'\'\'|\"\"\"|'|")((?:\\.|(?!\2).)*)\2""", re.S)
LETTER = re.compile(r"\\(?:\n|x[\da-fA-F]{2}|u[\da-fA-F]{4}|U[\da-fA-F]{8}|N\{[^}]*\}|[0-7]{1,3}|.)|.", re.S)
JINJA = re.compile(r"\{\{.*?\}\}|\{%.*?%\}|\{#.*?#\}", re.S)


def _line(sql: str, said: Said, n: int, gaps: list[Gap] | tuple = ()) -> tuple[int, int] | None:
    """The place in line n of this text, if it's the line that the message shows. The message can cut a long line on both sides: ...text..."""
    _, shown, column, size = said.row
    rows = sql.split("\n")
    if n >= len(rows):
        return None
    if "at end of input" in said.text and not shown.strip():            # the query ends with an empty line, and that's the one it shows
        return len(sql), len(sql)
    start, row = sum(len(r) + 1 for r in rows[:n]), rows[n].replace("\t", " ")
    left, right = shown.startswith("..."), shown.endswith("...")
    text = shown[3 if left else 0:len(shown) - 3 if right else None].rstrip()
    at = sqlerrors._under(shown, column) - (3 if left else 0)
    end = at + (sqlerrors._under(shown, column + size) - sqlerrors._under(shown, column) if size > 1 else 0)
    here = [g for g in gaps if g.a < start + len(row) and g.b > start]
    if not here:
        begin = row.find(text) if left or right else 0 if row.rstrip(" ;") == text.rstrip(" ;") else -1
        return None if begin < 0 or at < 0 or not text.strip() else (start + begin + at, start + begin + end)
    rule, spans, k = "", [], 0
    for g in here:
        a, b = max(0, g.a - start), min(len(row), g.b - start)
        rule += f"({re.escape(row[k:a])})(" + (rf"[^\n]*?\b{re.escape(g.name)}\b\"?" if g.name else r"[^\n]*?") + ")"
        spans, k = [*spans, (k, a), (a, b)], b
    m = re.fullmatch(rule + f"({re.escape(row[k:].rstrip())})", text) if row.strip() and any(row[a:b].strip() for a, b in spans[::2]) or any(g.name for g in here) else None
    if not m:
        return None
    for i, (a, b) in enumerate([*spans, (k, len(row))]):
        if m.start(i + 1) <= at < m.end(i + 1) or at == m.end(i + 1) == len(text):
            return (start + a, start + b) if i % 2 else (start + a + at - m.start(i + 1), start + a + min(end, m.end(i + 1)) - m.start(i + 1))
    return None


def _explained(said: Said, texts: list[Text], rows: Callable[[Text], range], tables=None) -> tuple[Text, Advice | None, tuple[int, int] | None] | None:
    """The explanation of the first text that fits the message, and its place in the file."""
    best = None
    for t in texts:
        places = [at for n in rows(t) if (at := _line(t.text, said, n, t.gaps))] if said.row else [_named(t.text, said)]
        for at in places:
            found = _advise(said, t.text, at, tables)
            if not found:
                continue
            advice, place = found
            spot = (t.places[place[0]][0], t.places[max(place[0], place[1] - 1)][1]) if place else None
            if advice:
                return t, advice, spot
            best = best or (t, advice, spot)
    return best


# ---------------------------------------------------------------- … in a Python script

def _inside(stop: Stop) -> Said | None:
    """The message of the database, if it came from there."""
    kind, _, rest = stop.said.partition(": ")
    found = _said(["ERROR: " + rest, *stop.more]) if kind.startswith("psycopg") else _said([rest, *stop.more]) if "duckdb" in kind else None
    return found[0] if found else None


def _queries(source: str, line: int, only_used: bool = False) -> list[Text]:
    """The queries in a script. The one that this line uses comes first: it stands in the line, or behind a name in it."""
    tree = ast.parse(source)
    rows, starts = source.split("\n"), [0]
    for r in rows:
        starts.append(starts[-1] + len(r) + 1)
    place = lambda n, col: starts[n - 1] + len(rows[n - 1].encode("utf-8")[:col].decode("utf-8", "ignore"))       # noqa: E731
    parts = {id(v) for n in ast.walk(tree) if isinstance(n, ast.JoinedStr) for v in ast.walk(n) if v is not n}
    out = []
    for n in ast.walk(tree):
        if id(n) in parts or not (isinstance(n, ast.JoinedStr) or isinstance(n, ast.Constant) and isinstance(n.value, str)):
            continue
        a, b = place(n.lineno, n.col_offset), place(n.end_lineno, n.end_col_offset)
        text, places, gaps = "", [], []
        for m in LITERAL.finditer(source, a, b):
            holes = [g.span() for g in re.finditer(r"\{[^{}]*\}", m[3])] if "f" in m[1].lower() else []
            gaps += [Gap(len(text) + x, len(text) + y) for x, y in holes]
            for piece in (re.compile(".", re.S) if holes or "r" in m[1].lower() else LETTER).finditer(m[3]):
                letter = piece[0] if len(piece[0]) == 1 else ast.literal_eval(f"'{piece[0]}'")
                letter = "x" if any(x <= piece.start() < y for x, y in holes) else letter           # what stands in {day}? Here, it's only a word
                text, places = text + letter, places + [(m.start(3) + piece.start(), m.start(3) + piece.end())] * len(letter)
        if re.match(r"\s*\w+\s+\S", text):
            out.append(Text(text, [*places, (places[-1][1],) * 2], gaps, n))
    here = [n for n in ast.walk(tree) if isinstance(n, ast.stmt) and n.lineno <= line <= n.end_lineno]
    stmt = max(here, key=lambda n: (n.lineno, n.col_offset), default=None)
    names = {n.id for n in ast.walk(stmt) if isinstance(n, ast.Name)} if stmt else set()
    used = {id(x) for x in ast.walk(stmt)} if stmt else set()
    used |= {id(x) for n in ast.walk(tree) if isinstance(n, ast.Assign) and any(isinstance(y, ast.Name) and y.id in names for y in n.targets) for x in ast.walk(n.value)}
    out = [q for q in out if id(q.node) in used or QUERY.match(q.text) and not only_used]         # SELCT * FROM bets is a query, too, but only its place says so
    return sorted(out, key=lambda q: (id(q.node) not in used, not QUERY.match(q.text)))


def _query_in_script(said: Said, source: str, line: int, tables) -> dict | None:
    """The explanation with the lines of the script. The message counts the lines of the query, but the player looks at the file."""
    found = _explained(said, _queries(source, line)[:None if said.row else 1], lambda t: range(said.row[0] - 1, said.row[0]), tables)
    return _why("", found[1], source, found[2]) if found else None


# ---------------------------------------------------------------- pytest

PLACE = re.compile(r"(?P<path>(?:[A-Za-z]:)?[^\s:][^:\n]*?):(?P<line>\d+): ?(?P<rest>.*)$")


def _pytest(lines: list[str], code: str, tables) -> dict | None:
    heads = [i for i, line in enumerate(lines) if re.match(r"_{3,} .+ _{3,}$", line)]
    if not heads and not any(re.match(r"E {3,}\S", line) for line in lines):
        short = next((line for line in lines if re.match(r"(?:FAILED|ERROR) \S+\.py(?:::| |$)", line)), None)
        return _answer("pytest", short, needs="more", note="That's only the short list at the end. The part above it, under `FAILURES` or `ERRORS`, says more: copy that, too.") if short else None
    part = lines[heads[0] + 1 if heads else 0:heads[1] if len(heads) > 1 else None]
    part = part[:next((i for i, line in enumerate(part) if re.match(r"={3,}|-{3,} Captured ", line)), None)]
    stop = _failure(part)
    answer = _answer("pytest", stop.said, how="`E` marks the lines that say what went wrong. The file and the line stand next to them.")
    if len(heads) > 1:
        answer["how"] += f" {len(heads)} tests have a problem here. Start with the first one, because the others often have the same reason."
    if not (special := _only_pytest(stop, answer)):
        _tell(answer, stop, code, tables)
    elif special[0]:
        mine, at = _own(stop.frames)
        source = code or (mine.text if mine else "")
        rows, line = source.split("\n"), stop.frames[at].line if at >= 0 else 0
        if at >= 0:
            _place(answer, mine.name if mine else stop.frames[at].path.replace("\\", "/"), line, mine)
            answer["rows"]["where"] = re.compile(re.escape(stop.frames[at].path) + rf"(?::|, line ){line}\b")
        spot = None
        if 0 < line <= len(rows):
            before = sum(len(r) + 1 for r in rows[:line - 1])
            spot = before + len(rows[line - 1]) - len(rows[line - 1].lstrip()), before + len(rows[line - 1].rstrip())
        answer["why"] = _why("pytest", special[0], source, spot)
    return answer


def _failure(part: list[str]) -> Stop:
    """One test that failed, in the form of an error of Python."""
    frames, shown, error, values = [], [], [], {}
    for i, line in enumerate(part):
        after = part[i + 1] if i + 1 < len(part) else ""
        if line.startswith(">") and not re.match(r">\s+(?:available fixtures|use 'pytest)", line):
            shown = [" " + line[1:], *([after] if SIGNS.fullmatch(after) else [])]
        elif re.match(r"E(?:\s|$)", line):
            error.append(line[1:])
        elif (m := PLACE.match(line)) and not line[:1].isspace():
            if m["rest"].startswith("in "):
                k = next((n for n in range(i + 1, len(part)) if not part[n].startswith("    ")), len(part))
                shown = [row for row in part[i + 1:k] if row.strip() != "???"]
            frames.append(Frame(m["path"], int(m["line"]), m["rest"].removeprefix("in "), shown))
            shown = []
        elif re.match(r"_ _ _", line):
            values = {}
        elif m := re.match(r"file (.+), line (\d+)$", line):
            frames.append(Frame(m[1], int(m[2]), "", [after]))
        elif m := re.match(r">\s+available fixtures: (.+)$", line):
            values["fixtures"] = m[1].split(", ")
        elif re.match(r"[A-Za-z_]\w* += .", line):           # part = 1, whole = 0
            try:
                values |= {k.arg: ast.literal_eval(k.value) for k in ast.parse(f"f({line})").body[0].value.keywords}
            except (ValueError, SyntaxError, AttributeError, MemoryError, RecursionError):
                pass            # it isn't a simple value, or pytest has cut it
    error = textwrap.dedent("\n".join(error)).split("\n")
    if inner := _stops(error):              # Python can't read a file, so it's an error with a place of its own
        return Stop(frames + inner[-1].frames, inner[-1].said, inner[-1].more)
    return Stop(frames, error[0], error[1:], values)


def _only_pytest(stop: Stop, answer: dict) -> tuple[Advice | None] | None:
    """What only a test can say: an assert that isn't true, a missing error, or an unknown fixture."""
    if m := re.match(r"fixture '(\w+)' not found", stop.said):
        near = difflib.get_close_matches(m[1], [f for f in stop.values.get("fixtures", []) if not f.startswith("tmpdir")], 1, 0.6)
        return (Advice(f"pytest looks at the names in the round brackets of a test, and gives it something for each. It has nothing with the name `{m[1]}`.",
                       f"Do you mean `{near[0]}`?" if near else "For something of your own, write a function with this name, and `@pytest.fixture` above it."),)
    if m := re.match(r"Failed: DID NOT RAISE (.+)", stop.said):
        return (Advice(f"The test expects an error here ({_tick(m[1])}), but the code ran without one.", "Does the code really have to stop in this case? Then it needs a `raise`. If not, the test is wrong."),)
    if not re.match(r"(?:AssertionError\b|assert )", stop.said):
        return None
    rows = [stop.said.removeprefix("AssertionError: "), *(r.strip() for r in stop.more)]
    line = next((r for r in rows if r.startswith("assert ")), "")
    return (_not_true(line, rows, stop.frames[-1].code[0].strip() if stop.frames and stop.frames[-1].code else ""),)


def _tick(text: str) -> str:
    return pyerrors._tick(text)


def _not_true(line: str, rows: list[str], shown: str) -> Advice:
    """An assert that isn't true. pytest has filled in the values: assert 12.5 == 12.0."""
    decide = "One of the two is wrong, the code or the test. Work it out by hand for this small example, then you know which one."
    a = b = sign = None
    try:
        test = ast.parse(line).body[0].test
        if isinstance(test, ast.Compare) and len(test.ops) == 1:
            a, b = (ast.get_source_segment(line, x) for x in (test.left, test.comparators[0]))
            sign, left, right = test.ops[0], test.left, test.comparators[0]
    except (SyntaxError, AttributeError, IndexError):
        pass
    diff = next((m for r in rows if (m := re.match(r"At index (\d+) diff: (.+) != (.+)$", r))), None)
    if diff:
        return Advice(f"The entry with the index {diff[1]} is different{' (the first one)' if diff[1] == '0' else ''}. The code gives {_tick(diff[2])}, and the test wants {_tick(diff[3])}.", decide)
    if "Differing items:" in rows and (m := re.match(r"(\{.+\}) != (\{.+\})$", rows[rows.index("Differing items:") + 1])):
        return Advice(f"One key has another value. The code gives {_tick(m[1])}, and the test wants {_tick(m[2])}.", decide)
    if sign is None:
        value = line.removeprefix("assert ")
        if value in ("None", "False", "0", "[]", "{}", "''", "()"):
            return Advice(f"This gave `{value}`, and for `assert`, that means \"no\".", "Does the function have a `return`? Methods like `.sort()` change the list, and give nothing back." if value == "None" else decide)
        return Advice(f"This isn't true: {_tick(value)}." if line else "What stands after `assert` isn't true.", decide)
    if isinstance(sign, ast.Eq):
        values = [x.value if isinstance(x, ast.Constant) else None for x in (left, right)]
        if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in values) and abs(values[0] - values[1]) <= 1e-9 * max(map(abs, values)):
            return Advice("Both numbers are the same, only the last digit isn't. A computer can't store most numbers with decimals exactly.", f"Let pytest compare them: `== pytest.approx({b})`. The file needs `import pytest` for it.")
        if {type(v) for v in values} in ({str, int}, {str, float}) and str(values[0]) == str(values[1]):
            return Advice(f"{_tick(a if isinstance(values[0], str) else b)} is a text, and {_tick(b if isinstance(values[0], str) else a)} is a number. For Python, they're never the same.", "Turn one of them into the other: `float(…)`, `int(…)` or `str(…)`.")
        if "=" in shown and re.match(r"assert\s+(?:[\d.]+|(['\"]).*?\1|None|True|False)\s*==", shown):      # the test has the expected value on the left side
            a, b = b, a
        return Advice(f"The code gives {_tick(a)}, and the test wants {_tick(b)}.", decide)
    if isinstance(sign, (ast.In, ast.NotIn)):
        return Advice(f"{_tick(a)} {"isn't" if isinstance(sign, ast.In) else "is"} in {_tick(b)}.", decide)
    return Advice(f"This isn't true: {_tick(line.removeprefix('assert '))}.", decide)


# ---------------------------------------------------------------- dbt

MODEL = re.compile(r"\s*(?:\[?ERROR\]?: |(?:[A-Z]\w+ )?Error |Failure )in (?P<kind>\w+) (?P<name>\S+) \((?P<path>[^)\n]+)\)$")
NODE = re.compile(r"\s*\w+ '(?P<user>[^']+)' \((?P<path>[^)\n]+)\) depends on a (?P<kind>node|source) named '(?P<name>[^']+)' which was not found")
SETTINGS = re.compile(r"\s*(?:Snapshots must be configured with a 'strategy' and 'unique_key'|Invalid jinja expression: (?P<name>\w+)\s*$)")
ENTRY = re.compile(r"\s*Invalid (?P<kind>\w+) config given in FilePath\(searched_path='(?P<folder>[^']*)', relative_path='(?P<path>[^']*)'.*\) @ \w+: (?P<entry>\{.*\}) - (?P<said>at path \[(?P<at>[^\]]*)\]: (?P<says>.+))$")
TWICE = re.compile(r'\s*dbt found two \w+ with the name "(?P<name>[^"]+)"')
TARGET = re.compile(r"\s*The profile '(?P<profile>[^']+)' does not have a target named '(?P<name>[^']+)'")
EXPOSURE = ["name", "label", "type", "url", "maturity", "description", "owner", "depends_on", "config", "meta", "tags"]          # the words that an exposure can have


def _dbt(lines: list[str]) -> dict | None:
    for i, line in enumerate(lines):
        if m := NODE.match(line):
            return _no_node(m)
        if m := re.match(r"\s*Error reading \w+: (\S+\.yml) - ", line):
            return _yaml(m[1], lines[i:])
        if m := SETTINGS.match(line):
            return _settings(line.strip(), m["name"])
        if m := ENTRY.match(line):
            return _entry(m)
        if m := TWICE.match(line):
            return _twice(m, lines[i:])
        if m := TARGET.match(line):
            return _target(m, [name[1] for row in lines[i + 1:] if (name := re.match(r"\s*- (\S+)$", row))])
    heads = [(i, m) for i, line in enumerate(lines) if (m := MODEL.match(line))]
    if not heads:
        return None
    names = list(dict.fromkeys(m["name"] for _, m in heads))
    first, head = heads[0]
    last = next((i for i, m in heads if m["name"] != names[0]), len(lines))
    part = [line.strip() if line.strip().startswith("line ") else line for line in lines[first + 1:last] if not MODEL.match(line)]
    part = part[:next((i for i, line in enumerate(part) if re.match(r"\s*(?:compiled code at |Done\.|> in macro )", line)), None)]
    text = [line.strip() for line in part if line.strip()]
    mine = _find(head["path"]) or _find("models/" + head["path"])
    answer = _answer("dbt", text[0] if text else head[0].strip())
    answer["rows"]["where"] = head[0].strip()
    _place(answer, mine.name if mine else head["path"].replace("\\", "/"), 0, mine)
    more = f" There are {len(names)} errors in this text. Start with the first one, and run dbt again: the others can come from it." if len(names) > 1 else ""
    if m := re.match(r"Got ([\d,]+) results?, configured to fail", answer["said"]):
        code = next((line.split("compiled code at ")[1].strip() for line in lines[first:last] if "compiled code at " in line), "")
        answer["why"] = _why("dbt", Advice(f"This isn't a mistake in your SQL. The test found {m[1]} {'row that breaks' if m[1] == '1' else 'rows that break'} its rule.",
                                           f"Look at {'it' if m[1] == '1' else 'them'}: the query of the test is in {_tick('dbt/' + code.replace(chr(92), '/'))}. Run it in the warehouse." if code else "Look at the rows in the warehouse. Is the data wrong, or the rule?"))
    elif any("enforced contract" in line for line in text):
        answer["why"] = _contract(text)
    elif mine and mine.name.endswith(".sql"):
        answer["why"] = _model(part, mine, answer)
    elif mine and head["kind"] == "snapshot":
        answer["why"] = _snapshot(text[-1] if len(text) == 1 else " ".join(text), mine, answer)
    answer["how"] = (answer["how"] + more).strip()
    return answer


def _filled(model: str) -> Text:
    """The query of a model, with a table's name instead of {{ ref('…') }}. Every letter stays at its place."""
    gaps = []

    def fill(m: re.Match) -> str:
        names = re.findall(r"['\"]([\w.]+)['\"]", m[0]) if re.match(r"\{\{-?\s*(?:ref|source)\s*\(", m[0]) else []
        gaps.append(Gap(m.start(), m.end(), names[-1] if names else ""))
        word = ".".join(names) or ("" if re.match(r"\{[%#]|\{\{-?\s*config\b", m[0]) else "x")
        return "".join("\n" if c == "\n" else w for c, w in zip(m[0], word.ljust(len(m[0]))))

    text = JINJA.sub(fill, model)
    return Text(text, [(i, i + 1) for i in range(len(model) + 1)], gaps)


def _model(part: list[str], mine: Mine, answer: dict) -> dict | None:
    """An error in the query of a model. The database counts the lines of the SQL that dbt made out of it, and that has some more."""
    if number := next((int(m[1]) for line in part if (m := re.match(r"line (\d+)$", line))), 0):         # dbt couldn't even read the {{ … }}
        rows = mine.text.split("\n")
        if number > len(rows):
            return None
        start = sum(len(r) + 1 for r in rows[:number - 1])
        _place(answer, mine.name, number, mine)
        row = rows[number - 1]
        opened = re.search(r"\{\{[^{}]*\}?(?!\})(?=[^{}]*$)", row)
        advice = Advice("The `{{` isn't closed in the right way.", "It needs two brackets at its end: `}}`.") if opened else Advice("dbt can't read what stands between the `{{ }}` or `{% %}` in this line.", "Compare it with a model that works: two brackets on each side, and quotes around the names.")
        return _why("dbt", advice, mine.text, (start + (opened.start() if opened else len(row) - len(row.lstrip())), start + (opened.end() if opened else len(row))))
    found = _said(part)
    if not found:
        return None
    said, t = found[0], _filled(mine.text)
    if re.search(r'syntax error at or near ";"', said.text) and ";" in t.text:
        at = t.text.rindex(";")
        why = _why("", Advice("dbt puts your query into a statement of its own (`create view … as (…)`), so a `;` at its end stands in the middle.", "Delete the `;`."), mine.text, (at, at + 1))
    elif empty := _no_schema(said):         # nothing is wrong in this file, so it needs no place in it
        return _why("dbt", empty)
    elif hit := _explained(said, [t], lambda t: range(t.text.count("\n") + 1)) or _explained(_first(said), [t], lambda t: range(1)):
        why = _why("", _no_ref(said) or _no_comma(said, mine) or (hit[1] if hit[1] and hit[1].fix else _source_changed(said, mine) or hit[1]), mine.text, hit[2])
    else:
        if said.row:
            answer["note"] = f"The line in the message isn't in {answer['where']} any more, so the file has changed since then. Run dbt again, and paste the new message."
        return None
    if why["lines"]:
        n = why["lines"][-1]["n"]
        _place(answer, mine.name, n, mine)
        if said.row and said.row[0] != n:
            answer["how"] = f"`LINE {said.row[0]}` counts in the SQL that dbt made out of your file, and that has a few lines more. In your file, it's line {n}."
    return why


def _first(said: Said) -> Said:
    """The first line of a model. dbt writes some spaces in front of it: create view … as (    select …"""
    if not said.row:
        return said
    n, shown, column, size = said.row
    left = len(shown) - len(shown.lstrip(" "))
    return said._replace(row=(n, shown[left:], column - left, size))


def _no_schema(said: Said) -> Advice | None:
    """dbt looks for the app's tables in a file that doesn't have them. If there's no file with this name, dbt has just made a new one, and it's empty."""
    name = re.match(r'Catalog Error: Table with name "?([\w.]+)"? does not exist because schema "(\w+)" does not exist', said.text)
    place = re.search(r'"([^"]+)"\."[^"]+"\."[^"]+"', said.row[1]) if name and said.row else None
    if not place or place[1] == "warehouse":
        return None
    return Advice(f"dbt works in the file `{place[1]}.duckdb` now, and there's no schema `{name[2]}` in it. If the file wasn't there, dbt has just made a new one, and it's empty.",
                  f"Is `{place[1]}` the right name? It stands behind `path:` in `dbt/profiles.yml`. If it is, go to the project folder, and copy your warehouse first: `copy data\\warehouse.duckdb data\\{place[1]}.duckdb`.")


def _source_changed(said: Said, mine: Mine) -> Advice | None:
    """The column isn't in the app's table, and no other name is like it. So the mistake probably isn't in this file: somebody has changed the source."""
    m = re.match(r'Binder Error: (?:Referenced column "(?P<alone>\w+)" not found in FROM clause|Table "(?P<table>\w+)" does not have a column named "(?P<column>\w+)")', said.text)
    calls = re.findall(r"\{\{-?\s*(ref|source)\(([^)\n]*)\)\s*-?\}\}(?:\s+(?:as\s+)?(\w+))?", mine.text, re.I) if m else []
    read = [names for kind, names, alias in calls if kind == "source" and (alias.lower() == m["table"].lower() if m["table"] else len(calls) == 1)]
    if len(read) != 1:
        return None
    table, column = ".".join(re.findall(r"['\"](\w+)['\"]", read[0])), m["alone"] or m["column"]
    return Advice(f"The app's table `{table}` has no column `{column}`. Did this model work before? Then somebody has changed the table.",
                  f"Look at it in the warehouse: `DESCRIBE {table};`. Does the column have a new name now? Then write that one here, and give it the old name for everybody else: `new_name AS {column}`.")


def _models() -> list[str]:
    """Every name that works in {{ ref('…') }}."""
    files = [f.stem for folder, end in (("models", "sql"), ("seeds", "csv"), ("snapshots", "sql")) for f in (DBT / folder).rglob(f"*.{end}")]
    return files + [n for f in (DBT / "snapshots").rglob("*.yml") for n in re.findall(r"^\s*-\s+name:\s*['\"]?(\w+)", _text(f), re.M)]


def _sql_of(model: str) -> Mine | None:
    """The file of a model."""
    return next((_find("dbt/" + f.relative_to(DBT).as_posix()) for f in (DBT / "models").rglob(f"{model}.sql")), None)


def _no_comma(said: Said, mine: Mine) -> Advice | None:
    """registered_at updated_at, without a comma, in the model below: there, the second name becomes the new name of the first column."""
    column = re.match(r'Binder Error: Referenced column "(\w+)" not found', said.text)
    for model in re.findall(r"\bref\(\s*['\"](\w+)['\"]", mine.text) if column else []:
        below = _sql_of(model)
        if below and (m := re.search(rf"\b{column[1]}\s+(?!as\b|from\b)(\w+)(?=\s*(?:,|\bfrom\b))", below.text, re.I)):
            return Advice(f"`{model}` has no column `{column[1]}`. There's no comma after it, so `{m[1]}` is its new name there.", f"In `{below.name}`, put a comma between `{column[1]}` and `{m[1]}`.")
    return None


def _snapshot(text: str, mine: Mine, answer: dict) -> dict | None:
    """A snapshot in a YAML file. dbt writes its SQL, so only the names of the columns can be wrong."""
    column = re.search(r'Binder Error: Referenced column "(\w+)" not found', text)
    at = re.search(rf"^\s*(?:unique_key|updated_at|check_cols):[^\n]*?\b({column[1]})\b", mine.text, re.M) if column else None
    model = re.search(r"relation:\s*[\"']?ref\(\s*['\"](\w+)['\"]", mine.text)
    if not at or not model:
        return None
    below = _sql_of(model[1])
    if below and re.search(rf"\b{column[1]}\b", below.text):
        advice = Advice(f"The snapshot looks for the column `{column[1]}` in `{model[1]}`, and dbt didn't find it there.", f"Compare it with the names in `{below.name}`. Is there a comma after each column?")
    else:
        advice = Advice(f"The snapshot looks for the column `{column[1]}` in `{model[1]}`, and that model doesn't have it.", f"Add the column to `{below.name}`, if your source has it, or write the right name here." if below else "Add the column there, or write the right name here.")
    why = _why("dbt", advice, mine.text, at.span(1))
    _place(answer, mine.name, why["lines"][-1]["n"], mine)
    return why


def _settings(said: str, name: str | None) -> dict:
    """dbt stops while it reads the settings of a snapshot, and doesn't say in which file."""
    answer = _answer("dbt", said)
    files = [mine for f in sorted((DBT / "snapshots").rglob("*.yml")) if (mine := _find("dbt/" + f.relative_to(DBT).as_posix()))]
    at = None
    if name:
        mine, at = next(((f, m.span(1)) for f in files if (m := re.search(rf"^\s*relation:\s*({name})\s*$", f.text, re.M))), (None, None))
        advice = Advice(f"`{name}` is only a word here. dbt needs to know that it's a model.", f"Write `ref('{name}')`.")
    else:
        needs = {f: [w for w in ("strategy", "unique_key") if not re.search(rf"^\s*{w}:\s*\S", f.text, re.M)] for f in files}
        mine = next((f for f in files if needs[f]), files[0] if len(files) == 1 else None)
        config = re.search(r"^\s*(config:)", mine.text, re.M) if mine else None
        at = config.span(1) if config else None
        missing = needs[mine] if mine else []
        if missing:
            advice = Advice(f"The snapshot needs two settings, and {' and '.join(f'`{w}`' for w in missing)} {'are' if len(missing) > 1 else 'is'} missing.",
                            "Add under `config:`: " + " and ".join({"strategy": "`strategy: timestamp`", "unique_key": "`unique_key: player_id`, with the column that names a row"}[w] for w in missing) + ".")
        else:
            advice = Advice("dbt doesn't find the settings `strategy` and `unique_key` of the snapshot.", "They stand under `config:`, with more spaces at the start of the line than `config:` has.")
    answer["why"] = _why("dbt", advice, mine.text if mine and at else "", at if mine else None)
    if mine:
        _place(answer, mine.name, answer["why"]["lines"][-1]["n"] if answer["why"]["lines"] else 0, mine)
    return answer


def _no_ref(said: Said) -> Advice | None:
    """FROM stg_players, without {{ ref(…) }}: dbt can't know that it must build this one first."""
    name = re.match(r"Catalog Error: Table with name (\w+) does not exist", said.text)
    near = difflib.get_close_matches(name[1].lower(), _models(), 1, 0.7) if name else []
    if not near:
        return None
    same = near[0] == name[1].lower()
    return Advice(f"`{name[1]}` is a model of yours, but the database doesn't have it yet." if same else f"There's no table `{name[1]}`.",
                  f"{'' if same else f'Do you mean `{near[0]}`? '}Write `{{{{ ref('{near[0]}') }}}}`. Then dbt knows that it must build this model first.")


def _contract(text: list[str]) -> dict:
    """The model promises other columns or types than its query has."""
    rows = [[c.strip() for c in line.strip("|").split("|")] for line in text if line.startswith("|") and not re.match(r"\|\s*(?:-|column_name)", line)]
    says = []
    for name, has, wants, reason in (r for r in rows if len(r) == 4):
        says.append(f"`{name}` is {_tick(has)} in the query, and the contract says {_tick(wants)}" if "mismatch" in reason else
                    f"`{name}` is in the contract, but the query doesn't have it" if not has or "definition" in reason else f"the query has `{name}`, but the contract doesn't")
    what = "The contract of this model is a promise about its columns, and the query breaks it" + (": " + "; ".join(says[:3]) if says else "") + "."
    cast = next(((r[0], r[2]) for r in rows if len(r) == 4 and "mismatch" in r[3]), None)
    return _why("dbt", Advice(what, "Which one is right? Change `data_type` in the YAML file, or the query" + (f": `cast({cast[0]} as {cast[1].lower()}) as {cast[0]}`" if cast else "") + "."))


def _no_node(m: re.Match) -> dict:
    """A {{ ref('…') }} or {{ source('…') }} with a name that dbt doesn't know."""
    mine, name = _find(m["path"]), m["name"].rpartition(".")[2]
    answer = _answer("dbt", m[0].strip())
    _place(answer, mine.name if mine else m["path"], 0, mine)
    if m["kind"] == "node":
        known = _models()
        what = f"There's no model and no seed with the name `{name}`. A model has the name of its file, without `.sql`."
    else:
        known = [n for f in (DBT / "models").rglob("*.yml") for n in re.findall(r"^\s*-\s+name:\s*['\"]?([\w.]+)", _text(f).partition("sources:")[2], re.M)]
        what = f"In your sources, there's no table `{name}`. dbt only knows the ones that stand in the YAML file under `sources:`."
    near = difflib.get_close_matches(name, [k for k in known if k != name], 1, 0.6)
    calls = r"\b(?:ref|source)\([^)\n]*\)" if m["path"].endswith(".yml") else r"\{\{.*?\}\}"           # in a YAML file, they have no brackets around them
    at = next(((g.start(), g.end()) for g in re.finditer(calls, mine.text) if re.search(rf"['\"]{re.escape(name)}['\"]", g[0])), None) if mine else None
    if mine and not at:
        return {**answer, "note": f"`{name}` isn't in this file any more, so it has changed since the message. Run dbt again."}
    answer["why"] = _why("dbt", Advice(what, f"Do you mean `{near[0]}`?" if near else "Is the file there, and saved?" if m["kind"] == "node" else "Add it there, or use a name from the list."), mine.text if mine else "", at)
    if at:
        _place(answer, mine.name, answer["why"]["lines"][-1]["n"], mine)
    return answer


def _entry(m: re.Match) -> dict:
    """One entry of a YAML file, for example an exposure, has something that dbt doesn't expect."""
    mine = _find("dbt/" + re.sub(r"\\+", "/", f"{m['folder']}/{m['path']}"))
    called, keys, says = re.search(r"'name': '([^']+)'", m["entry"]), re.findall(r"'(\w+)'", m["at"]), m["says"].strip()
    name, key = called[1] if called else "", keys[-1] if keys else ""
    answer = _answer("dbt", m["said"])
    answer["rows"]["where"] = ""
    _place(answer, mine.name if mine else re.sub(r"\\+", "/", m["path"]), 0, mine)
    # the lines of this entry: from its name to the next line that starts as far left as its `-`
    start = re.search(rf"^( *)- +(name: *['\"]?{re.escape(name)}['\"]?) *$", mine.text, re.M) if mine and name else None
    end = re.search(rf"^ {{0,{len(start[1])}}}\S", mine.text[start.end():], re.M) if start else None
    block = mine.text[:start.end() + end.start() if end else None] if start else ""
    line = lambda word: re.compile(rf"^ *(?:- +)?({word}: *([^\n]*?)) *$", re.M).search(block, start.start()) if start else None         # noqa: E731
    at = (start.start(2), start.end(2)) if start else (0, 0)
    who = f"`{name}`" if name else "This entry"
    if need := re.match(r"'(\w+)' is a required property", says):
        advice = Advice(f"{who} has no `{need[1]}:`, and dbt can't do without it.", "Add it, with a `name:` in the line below: the person who has to know when something changes." if need[1] == "owner" else "Add it, like in the other entries.")
        gone = line(need[1])
    elif odd := re.match(r"Additional properties are not allowed \('(\w+)'", says):
        near = difflib.get_close_matches(odd[1], EXPOSURE, 1, 0.7) if m["kind"] == "exposures" else []
        advice = Advice(f"dbt doesn't know the word `{odd[1]}:` at this place.", f"Do you mean `{near[0]}:`?" if near else "Is it a typing mistake? Or does the line belong to something else? Then it needs other spaces at its start.")
        gone = not (found := line(odd[1]))
        at = found.span(1) if found else at
    elif one := re.match(r"(.+) is not one of \[(.+)\]$", says):
        value, words = one[1].strip("'\""), re.findall(r"'([^']+)'", one[2])
        near = difflib.get_close_matches(value.lower(), words, 1, 0.6)
        advice = Advice(f"dbt doesn't know `{value}` as a `{key}`.", (f"Do you mean `{near[0]}`? " if near else "") + f"It has to be one of these: {', '.join(f'`{w}`' for w in words)}.")
        gone = not (found := line(key)) or found[2].strip("'\"") != value
        at = found.span(1) if found else at
    elif kind := re.match(r"(.+) is not of type '(object|array)'$", says):
        value, found = kind[1].strip("'\""), line(key)
        below = "`name: Maya`" if key == "owner" else "its parts"
        advice = Advice(f"There's nothing below `{key}:`.", f"The lines that belong to it have to start further right than `{key}:`, with two more spaces.") if value == "None" else \
            Advice(f"`{key}:` is a list, even if there's only one thing in it.", f"Write each one in a line of its own below it, with a `-` in front: `- {value}`.") if kind[2] == "array" else \
            Advice(f"`{key}:` can't have its value in the same line.", f"Write {f'`name: {value}`' if key == 'owner' else below} in the line below, with two more spaces than `{key}:`.")
        gone = not found or found[2].strip("'\"") != ("" if value == "None" else value)
        if found and value == "None":           # is there something below it now, further right than the word itself?
            gone = gone or bool(re.match(rf"(?:\s*\n)+ {{{found.start(1) - block.rfind(chr(10), 0, found.start(1))},}}\S", block[found.end(1):]))
        at = found.span(1) if found else at
    else:
        advice, gone = Advice(f"dbt can't use {who[0].lower() + who[1:] if not name else who} like this: {says}.", "Compare it with the example, line by line, and look at the spaces, too."), False
    if mine and (not start or gone):
        return {**answer, "note": f"`{mine.name}` has changed since this message. Run dbt again."}
    answer["why"] = _why("dbt", advice, mine.text if mine else "", at if mine else None)
    if mine:
        _place(answer, mine.name, answer["why"]["lines"][-1]["n"], mine)
    return answer


def _twice(m: re.Match, part: list[str]) -> dict:
    """Two models, or two entries in a YAML file, with the same name."""
    answer, name = _answer("dbt", m[0].strip()), m["name"]
    paths = [p[1] for line in part if (p := re.match(rf"\s*- \w+\.\S+\.{re.escape(name)} \(([^)\n]+)\)$", line))]
    files = list({f.name: f for p in paths if (f := _find("dbt/" + p) or _find(p))}.values())
    answer["rows"]["where"] = f"({paths[0]})" if paths else ""
    fix = "Delete one of them, or give it another name."
    if len(set(paths)) > 1:
        shown = " and ".join(f"`{f.name}`" for f in files) if len(files) > 1 else " and ".join(f"`{p}`" for p in dict.fromkeys(paths))
        _place(answer, files[0].name if files else paths[0], 0, files[0] if files else None)
        answer["why"] = _why("dbt", Advice(f"There are two files for the name `{name}`: {shown}. The name of a model is the name of its file, so there can only be one.", fix))
        return answer
    advice = Advice(f"The name `{name}` is there twice, and every name can only be there once.", fix)
    mine = files[0] if files else None
    places = [x.span(1) for x in re.finditer(rf"^ *- +(name: *['\"]?{re.escape(name)}['\"]?) *$", mine.text, re.M)] if mine else []
    if mine and len(places) < 2:
        _place(answer, mine.name, 0, mine)
        return {**answer, "note": f"`{name}` is only there once now, so `{mine.name}` has changed since this message. Run dbt again."}
    answer["why"] = _why("dbt", advice, mine.text if mine else "", places[1] if mine else None)
    if mine or paths:
        _place(answer, mine.name if mine else paths[0], answer["why"]["lines"][-1]["n"] if mine else 0, mine)
    return answer


def _target(m: re.Match, known: list[str]) -> dict:
    """dbt build --target rehearsal, but profiles.yml has no such output, or it stands at the wrong place."""
    answer, name, mine = _answer("dbt", m[0].strip()), m["name"], _find("dbt/profiles.yml")
    text = mine.text if mine else ""
    near = difflib.get_close_matches(name, known, 1, 0.7)
    there = re.search(rf"^( *)({re.escape(name)}:) *$", text, re.M)
    right = next((r for k in known if (r := re.search(rf"^( *){re.escape(k)}: *$", text, re.M))), None)
    what = f"There's no output with the name `{name}` in your `dbt/profiles.yml`."
    if near:
        advice = Advice(what, f"Do you mean `{near[0]}`? The name behind `--target` must be the same as the one below `outputs:`.")
    elif there and right and len(there[1]) != len(right[1]):
        advice = Advice(f"`{name}:` is in your `dbt/profiles.yml`, but it starts in the wrong column. So dbt thinks that it belongs to something else.", f"It has to start exactly below `{right[0].strip()}`, with {len(right[1])} spaces in front of it. And the lines below it move with it.")
    elif there:
        return {**answer, "note": "`dbt/profiles.yml` has changed since this message. Run dbt again."}
    else:
        advice = Advice(what, f"Add it below `outputs:`, exactly below `{known[0]}:`, and save the file." if known else "Add it below `outputs:`, and save the file.")
    answer["why"] = _why("dbt", advice, text, there.span(2) if there and not near else None)
    if mine:
        _place(answer, mine.name, answer["why"]["lines"][-1]["n"] if answer["why"]["lines"] else 0, mine)
    return answer


def _yaml(path: str, part: list[str]) -> dict:
    """A YAML file that dbt can't read. The parser often gets lost some lines after the mistake."""
    mine = next((f for folder in ("models/", "snapshots/", "seeds/", "") if (f := _find(folder + path.replace("\\", "/")))), None)
    number = next((int(m[1]) for line in part if (m := re.search(r"near line (\d+)", line))), 0)
    said = next((part[i + 2].strip() for i, line in enumerate(part) if line.strip() == "Raw Error:" and i + 2 < len(part)), part[0].strip())
    answer = _answer("dbt", said)
    answer["rows"]["where"] = part[0].strip()
    _place(answer, mine.name if mine else path, number, mine)
    start = 0
    levels = _levels(mine.text.split("\n")[:number]) if mine else None
    for n, row in enumerate(mine.text.split("\n") if mine else [], 1):
        advice = None
        if m := re.match(r"\s*\t", row):
            advice = Advice("There's a tab at the start of this line, and YAML only allows spaces there.", "Delete it, and use the space bar. In VS Code, press Ctrl+Shift+P and choose *Convert Indentation to Spaces*.")
        elif m := re.match(r"\s*-(?=[A-Za-z])", row):
            advice = Advice("After the `-`, there must be a space.", f"`{row.strip().replace('-', '- ', 1)[:40]}`")
        elif (m := re.match(r"\s*[\w-]+:(?=[^\s:/])", row)) and not re.match(r"\s*[\w-]+://", row):
            advice = Advice("After the `:`, there must be a space.", f"`{row.strip().replace(':', ': ', 1)[:40]}`")
        elif levels and levels[0] == n:
            m = re.match(r"\s*\S+", row)
            advice = Advice("The number of spaces at the start of this line doesn't fit the lines above it. In YAML, the spaces say what belongs together.", f"Give it {levels[1]} spaces, like `{levels[2]}` has.")
        if advice:
            answer["why"] = _why("dbt", advice, mine.text, (start + len(m[0].rstrip("\t ")) - len(m[0].strip()) if m[0].strip() else start, start + m.end()))
            _place(answer, mine.name, n, mine)
            answer["how"] = f"dbt got lost near line {number}. The mistake is often a bit above that." if number and number != n else ""
            break
        start += len(row) + 1
    return answer


def _levels(rows: list[str]) -> tuple[int, int, str] | None:
    """The first line of a YAML file that starts between two levels: its number, the spaces that it needs, and a line that has them."""
    open_: list[tuple[int, str]] = []       # the levels that are open: where they start, and their first word
    dashes: set[int] = set()                # the ones that start with a `-`. There, every line needs its own `-`
    value = False                           # does the line before have its value already? Then nothing can stand under it
    for n, row in enumerate(rows, 1):
        m = re.match(r"( *)(- +)?([\w-]+:)?(.*)", row)
        if not row.strip() or row.lstrip().startswith("#"):
            continue
        spaces, dash, word, rest = len(m[1]), m[2] or "", m[3] or "", m[4].strip()
        closed = []
        while open_ and open_[-1][0] > spaces:
            closed.append(open_.pop())
            dashes.discard(closed[-1][0])
        if closed and not dash and spaces in dashes:
            return n, *closed[-1]
        if closed and (not open_ or open_[-1][0] < spaces):
            return n, *closed[-1]
        if not closed and value and word and open_ and open_[-1][0] < spaces:
            return n, *open_[-1]
        for start in (spaces, spaces + len(dash)):
            if not open_ or open_[-1][0] < start:
                open_.append((start, word or "- "))
                dashes |= {start} if dash and start == spaces else set()
        open_[-1] = (open_[-1][0], word or open_[-1][1])
        value = bool(word and rest and rest[0] not in "|>")
        if word and rest[:1] in ("|", ">"):
            return None                     # a text over several lines: its spaces are its own
    return None
