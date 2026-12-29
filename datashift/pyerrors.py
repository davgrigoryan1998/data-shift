"""An error of Python in plain words: the place in the player's own code, what's wrong there, and how to fix it.

It has one thing that Python's own message doesn't have: what the names in that line stood for at that moment. `remember` writes
them down in the player's process. The original message always stays on the page, too, because at work it's often all you get.

Code that Python can't even read is a guess, like in SQL. A guess is tried out first: the game repairs a copy of the code, and
asks Python if it can read more of it now. Nothing of that ever runs here, it's only read.
"""
from __future__ import annotations

import ast
import builtins
import difflib
import keyword
import re
import sys
import warnings

from . import classerrors, pandaserrors
from .sqlerrors import FINE, Advice, _lines, _list, _under

WORDS = {"str": "a text", "int": "a whole number", "float": "a number", "bool": "`True` or `False`", "list": "a list", "dict": "a dictionary", "tuple": "a tuple", "set": "a set",
         "NoneType": "`None`", "datetime": "a date with a time", "date": "a date", "timedelta": "a length of time", "Decimal": "an exact number (`Decimal`)", "function": "a function",
         "builtin_function_or_method": "a function", "method": "a function", "type": "a type", "module": "a toolbox", "generator": "a generator", "ellipsis": "only the dots"}
NUMBERS = {"int", "float", "bool", "Decimal"}
# Names that people use before they've imported them.
IMPORTS = {**{m: f"import {m}" for m in ("random", "json", "csv", "re", "os", "sys", "math", "time", "itertools", "collections", "statistics", "duckdb", "psycopg", "requests", "boto3")},
           **{n: f"from datetime import {n}" for n in ("datetime", "timedelta", "timezone", "date")}, **{n: f"from collections import {n}" for n in ("Counter", "defaultdict", "deque")},
           "Path": "from pathlib import Path", "Decimal": "from decimal import Decimal", "groupby": "from itertools import groupby", "pd": "import pandas as pd", "np": "import numpy as np",
           "dataclass": "from dataclasses import dataclass", "field": "from dataclasses import dataclass, field", "Iterator": "from collections.abc import Iterator",
           "ABC": "from abc import ABC, abstractmethod", "abstractmethod": "from abc import ABC, abstractmethod", "NamedTuple": "from typing import NamedTuple", "Enum": "from enum import Enum"}
PACKAGE = {"dotenv": "python-dotenv", "confluent_kafka": "confluent-kafka", "psycopg": '"psycopg[binary]"', "airflow": "apache-airflow", "yaml": "pyyaml", "dateutil": "python-dateutil", "bs4": "beautifulsoup4",
           "sklearn": "scikit-learn", "PIL": "pillow", "dbt": "dbt-duckdb"}         # pip knows them under another name
LIBRARIES = ("duckdb", "psycopg", "requests", "pandas", "boto3", "pyspark", "faker", "dotenv", "pyarrow", "confluent_kafka", "polars", "numpy", "pytest", "sqlalchemy", "fastapi", "uvicorn", "airflow", "dbt", "yaml",
             "httpx", "orjson", "ujson", "pytz", "dateutil", "bs4", "matplotlib", "openpyxl", "jupyter", "ruff")
OTHER_WORDS = {"true": "True", "TRUE": "True", "false": "False", "FALSE": "False", "null": "None", "NULL": "None", "none": "None", "nil": "None", "undefined": "None"}
# Methods that change a list or a dictionary, and give nothing back.
SILENT = {"sort", "append", "reverse", "extend", "insert", "remove", "clear", "update", "add", "shuffle"}
METHODS = {("list", "add"): "append", ("list", "push"): "append", ("set", "append"): "add", ("list", "removeAt"): "pop", ("str", "toUpperCase"): "upper", ("str", "toLowerCase"): "lower", ("str", "trim"): "strip"}
SIGNS = {"&&": ("and", "Write `and`."), "||": ("or", "Write `or`."), "===": ("==", "Python compares with `==`."), "=<": ("<=", "The `=` comes last: `<=`."), "=>": (">=", "The `=` comes last: `>=`."),
         "<>": ("!=", "\"Not the same\" is `!=`.")}
TERMINAL = re.compile(r"(?:PS [A-Z]:\\.*|\(\.venv\).*|(?:python3?|py|pip|git|docker|cd|dbt|mkdir)\s+(?![=.(\[,+\-*/]\s|in\b|=).+|\.\\\S.*)$")
WORD = re.compile(r"""(?P<skip>\#[^\n]*|[ \t]+|\\\n)|(?:[rbfuRBFU]{0,2})(?:'''.*?(?:'''|\Z)|\"\"\".*?(?:\"\"\"|\Z)|"(?:\\.|[^"\\\n])*"?|'(?:\\.|[^'\\\n])*'?)|\d[\w.]*|\w+"""
                  r"""|===|==|!=|<=|>=|=>|=<|<>|[-+*/%]=|\*\*|//|->|:=|&&|\|\||\+\+|\n|.""", re.S)


# ---------------------------------------------------------------- in the player's process

def remember(exc, file):
    """Where the player's code stopped, and what the names in that place stood for. It runs in the player's process, so it brings its own imports."""
    import ast
    import os
    tb, last = exc.__traceback__, None
    while tb is not None:
        if os.path.basename(tb.tb_frame.f_code.co_filename) == file:
            last = tb
        tb = tb.tb_next
    if last is None:
        return None
    frame, line = last.tb_frame, last.tb_lineno
    spots = list(frame.f_code.co_positions()) if hasattr(frame.f_code, "co_positions") else []
    spot = spots[last.tb_lasti // 2] if last.tb_lasti // 2 < len(spots) else (None,) * 4
    spot = [spot[0], spot[2], spot[1], spot[3]] if None not in spot else None

    def look(v, deep=0):
        if type(v) is str:
            text = v if len(v) <= 60 else v[:59] + "…"
            return f'"{text}"' if text.isprintable() and '"' not in text and "\\" not in text else repr(text)
        if v is ...:
            return "..."
        if type(v) in (list, tuple, set, dict) and v:
            if deep > 1:
                return "…"
            inside = ""
            for n, x in enumerate(v.items() if type(v) is dict else v):
                if len(inside) > 60:
                    inside += ", …"
                    break
                inside += (", " if n else "") + (f"{look(x[0], 2)}: {look(x[1], deep + 1)}" if type(v) is dict else look(x, deep + 1))
            inside += "," if type(v) is tuple and len(v) == 1 else ""
            return "[" + inside + "]" if type(v) is list else "(" + inside + ")" if type(v) is tuple else "{" + inside + "}"
        if type(v).__module__.split(".")[0] == "pandas" and hasattr(v, "shape"):          # a table would fill the page
            return f"{len(v):,} rows" + (": " + ", ".join(map(str, list(v.columns)[:12])) if hasattr(v, "columns") else "")
        try:
            text = repr(v)
        except Exception:
            return "…"
        return text if len(text) <= 80 else text[:79] + "…"

    with open(frame.f_code.co_filename, encoding="utf-8-sig") as f:
        source = f.read()
    here = [n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.stmt) and n.lineno <= line <= n.end_lineno]
    stmt = max(here, key=lambda n: (n.lineno, n.col_offset), default=None)
    parts = [] if stmt is None else [x for k in ("test", "iter", "items", "subject") for x in ([getattr(stmt, k)] if not isinstance(getattr(stmt, k, None), (list, type(None))) else getattr(stmt, k, None) or [])] \
        if hasattr(stmt, "body") else [stmt]

    class Unknown(Exception):
        pass

    # Since Python 3.12, the names in [… for bet in bets] are gone after an error. A `bet` from outside would be the wrong one.
    gone = {x.id for c in ast.walk(stmt or ast.Pass()) if isinstance(c, (ast.ListComp, ast.SetComp, ast.DictComp)) and frame.f_code.co_name not in ("<listcomp>", "<setcomp>", "<dictcomp>")
            for g in c.generators for x in ast.walk(g.target) if isinstance(x, ast.Name)}

    def value(n):
        if isinstance(n, ast.Constant):
            return n.value
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub) and isinstance(n.operand, ast.Constant):
            return -n.operand.value
        if isinstance(n, ast.Name) and n.id not in gone:
            if n.id in frame.f_locals:
                return frame.f_locals[n.id]
            if n.id not in frame.f_code.co_varnames and n.id in frame.f_globals:        # total += 5 in a function isn't the total outside
                return frame.f_globals[n.id]
        if isinstance(n, ast.Subscript) and not isinstance(n.slice, ast.Slice):
            box = value(n.value)
            if type(box) in (dict, list, tuple, str):       # nothing that runs code of its own
                return box[value(n.slice)]
        raise Unknown

    found, seen = [], set()

    def visit(n):
        if isinstance(n, (ast.Lambda, ast.GeneratorExp, ast.ListComp, ast.DictComp, ast.SetComp)) and not (spot and within(n, spot)):
            return
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and not isinstance(stmt, ast.AugAssign):
            return
        if isinstance(n, (ast.Name, ast.Subscript)):
            try:
                v = value(n)
            except Exception:
                v = Unknown
            name = ast.get_source_segment(source, n)
            if v is not Unknown and not callable(v) and type(v).__name__ != "module" and len(name) <= 60 and "\n" not in name:
                here = bool(spot and inside(n, spot))
                if name in seen:
                    old = next(f for f in found if f[1] == name)
                    old[0] = old[0] or here
                else:
                    seen.add(name)
                    size = len(v) if type(v) in (str, list, tuple, set, dict) else None
                    found.append([here, name, type(v).__name__, look(v), size, [look(k, 2) for k in list(v)[:40]] if type(v) is dict or type(v).__name__ == "DataFrame" else None])
                if isinstance(n, ast.Subscript):
                    if not isinstance(n.slice, ast.Constant):
                        visit(n.slice)
                    return
        for child in ast.iter_child_nodes(n):
            visit(child)

    def inside(n, spot):
        return (spot[0], spot[1]) <= (n.lineno, n.col_offset) and (n.end_lineno, n.end_col_offset) <= (spot[2], spot[3])

    def within(n, spot):
        return (n.lineno, n.col_offset) <= (spot[0], spot[1]) and (spot[2], spot[3]) <= (n.end_lineno, n.end_col_offset)

    for part in parts:
        visit(part)
    first = [f[1:] for f in found if f[0]]
    return {"line": line, "spot": spot, "values": (first or [f[1:] for f in found])[:5]}


# ---------------------------------------------------------------- helpers

def _problem(code: str) -> SyntaxError | None:
    """What Python can't read in this code, or None. The code doesn't run."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            compile(code, "<player>", "exec", dont_inherit=True)
    except SyntaxError as exc:
        return exc
    except ValueError:          # a null byte
        return None
    return None


def _word(kind: str) -> str:
    return WORDS.get(kind, f"{'an' if kind[:1] in 'AEIOU' else 'a'} `{kind}`")


def _tick(text: str) -> str:
    return f"`{text.replace('`', chr(39))}`"


def _entries(n: int) -> str:
    return "one entry" if n == 1 else f"{n} entries"


class Token:
    def __init__(self, text: str, a: int, b: int) -> None:
        self.text, self.a, self.b = text, a, b


def _tokens(code: str) -> list[Token]:
    return [Token(m.group(), *m.span()) for m in WORD.finditer(code) if not m.group("skip")]


# ---------------------------------------------------------------- code that Python can't read

class Unreadable:
    def __init__(self, code: str, exc: SyntaxError) -> None:
        self.code, self.exc, self.msg = code, exc, exc.msg or ""
        self.rows = code.split("\n")
        self.n = min(max((exc.lineno or 1) - 1, 0), len(self.rows) - 1)
        self.start = sum(len(r) + 1 for r in self.rows[:self.n])
        self.row = self.rows[self.n]
        x = min(max((exc.offset or 1) - 1, 0), len(self.row))
        y = exc.end_offset - 1 if exc.end_lineno == exc.lineno and (exc.end_offset or 0) > (exc.offset or 0) else x + 1
        self.toks = _tokens(code)
        self.pos = self.start + x
        self.at = self._visible(self.pos, self.start + min(y, max(len(self.row), x + 1)))
        self.line = [t for t in self.toks if self.start <= t.a < self.start + len(self.row)]        # the words of the line

    def _visible(self, a: int, b: int) -> tuple[int, int]:
        """The end of a line can't be marked, so take the last word of it. A single sign becomes its whole word."""
        t = next((t for t in self.toks if t.a <= a < t.b and t.text != "\n"), None)
        if t:
            return (t.a if b - a <= 1 else a, max(b, t.b) if b - a <= 1 else b)
        before = [t for t in self.toks if t.b <= a and t.text != "\n"]
        return (before[-1].a, before[-1].b) if before else (a, b)

    @staticmethod
    def left(code: str) -> int:
        """How much of this code Python doesn't get to read, because it stops before it."""
        exc = _problem(code)
        if exc is None:
            return 0
        rows = code.split("\n")
        return sum(len(r) + 1 for r in rows[(exc.lineno or 1) - 1:]) - max((exc.offset or 1) - 1, 0)

    def good(self, code: str, almost: bool = False) -> bool:
        """If Python can read this copy. With `almost`, it's enough that it comes closer to the end than before."""
        left = self.left(code)
        return left == 0 or almost and left < len(self.code) + 1 - self.pos - 1

    def put(self, a: int, text: str, b: int) -> str:
        return self.code[:a] + text + self.code[b:]

    def opened(self, at: int) -> Token | None:
        """The last bracket that's still open at this place."""
        out = []
        for t in self.toks:
            if t.a >= at:
                break
            if t.text in ("(", "[", "{"):
                out.append(t)
            elif t.text in (")", "]", "}") and out:
                out.pop()
        return out[-1] if out else None

    def inside(self, at: int) -> str:
        t = self.opened(at)
        return t.text if t else ""

    def end(self, n: int) -> int:
        """Where a line ends, without a comment and spaces."""
        start = sum(len(r) + 1 for r in self.rows[:n])
        words = [t for t in self.toks if start <= t.a < start + len(self.rows[n])]
        return words[-1].b if words else start

    def advice(self) -> Advice:
        for rule, call in UNREADABLE:
            if (m := rule.search(self.msg)) and (said := getattr(self, call)(*m.groups())):
                return said
        return self.lost()

    def lost(self) -> Advice:
        a, b = self.at
        return Advice(f"Python understands everything before {_tick(self.code[a:b][:40].strip() or 'this place')}, and then it gets lost. So the mistake is here, or directly before it.")

    # ------------------------------------------------------------ lines that aren't Python
    def strange(self, *_) -> Advice | None:
        text, first, last = self.row.strip(), self.start + len(self.row) - len(self.row.lstrip()), self.end(self.n)
        line = (first, last)
        if TERMINAL.match(text):
            return Advice("This line is a command for the terminal. It isn't Python.", "Delete it here, and type it in the terminal.", line)
        if text.startswith((">>>", "```", "$ ")):
            return Advice(f"The `{text[:3].strip().replace('`', chr(39))}` at the start doesn't belong to the code. It only comes from the page that you copied it from.", "Delete it.", (first, first + 3))
        words = [t.text for t in self.line]
        if not words:
            return None
        w, after = words[0], self.code[self.line[0].b:]
        if w == "else" and words[1:2] == ["if"]:
            return Advice("In Python, \"else, if\" is one word.", "Write `elif`.", (self.line[0].a, self.line[1].b))
        if w in ("else", "elif", "except", "finally") and self.good(self.put(first, "if 1: pass\n" + self.row[:first - self.start] if w[0] == "e" and w != "except" else "try: pass\n" + self.row[:first - self.start], first), almost=True):
            partner = "try" if w in ("except", "finally") else "if"
            return Advice(f"This `{w}` has no `{partner}` that it belongs to.",
                          f"It stands directly after the lines of its `{partner}`, with the same number of spaces as the `{partner}` itself. Is there a line between them that starts further left?", (first, first + len(w)))
        if w in ("let", "var", "const", "int", "float", "string", "str", "double") and len(words) > 2 and words[2] == "=":
            return Advice(f"In Python, a name gets its value without a word like `{w}` before it.", f"Write `{words[1]} = …`.", (first, first + len(w)))
        if w in ("function", "func", "fun", "fn", "define") and self.good(self.put(first, "def" + after, len(self.code)), almost=True):
            return Advice(f"Python has no word `{w}`.", "A function starts with `def`.", (first, first + len(w)))
        if len(words) > 2 and words[2] == "=" and w.isidentifier() and words[1].isidentifier() and not keyword.iskeyword(w) and not keyword.iskeyword(words[1]):
            return Advice("A name can't have a space in it.", f"Write `{w}_{words[1]} = …`.", (first, self.line[1].b))
        if keyword.iskeyword(w) and words[1:2] == ["="] and w not in ("None", "True", "False"):
            return Advice(f"`{w}` is a word of Python itself, so nothing else can have this name.", f"Choose another name, for example `{w}_`.", (first, first + len(w)))
        if w == "for" and len(words) > 3 and words[2] != "in" and self.good(self.put(self.line[2].a, "in", self.line[2].b), almost=True):
            return Advice(f"After `for {words[1]}`, the word `in` must come, and not `{words[2]}`.", f"Write `for {words[1]} in …:`. For numbers, use `range`: `for {words[1]} in range(5):`.", (self.line[2].a, self.line[2].b))
        if "then" in words and w in ("if", "elif"):
            t = self.line[words.index("then")]
            if self.good(self.put(t.a, "" if self.code[t.b:t.b + 1] == ":" else ":", t.b), almost=True):
                return Advice("Python has no word `then`.", "Delete it. The line ends with a `:`.", (t.a, t.b))
        return None

    def sign(self, *_) -> Advice | None:
        """Signs from other languages."""
        i = next((i for i, t in enumerate(self.toks) if t.a <= self.pos < t.b), len(self.toks))
        for t in reversed(self.toks[max(0, i - 2):i + 1]):
            if t.text in SIGNS and self.good(self.put(t.a, SIGNS[t.text][0], t.b), almost=True):
                return Advice(f"Python has no sign `{t.text}`.", SIGNS[t.text][1], (t.a, t.b))
            if t.text == "!" and self.good(self.put(t.a, "not ", t.b), almost=True):
                return Advice("Python has no sign `!` for the opposite.", "Write `not`.", (t.a, t.b))
            if t.text == "++" and self.good(self.put(t.a, "+= 1", t.b), almost=True):
                name = self.line[0].text
                return Advice("Python has no `++`.", f"Write `{name} += 1`.", (t.a, t.b))
            if t.text in "$?" and self.good(self.put(t.a, "" if t.text == "$" else "None", t.b), almost=True):
                return Advice(f"The sign `{t.text}` means nothing in Python.", "Delete it." if t.text == "$" else "Write a value there.", (t.a, t.b))
            if t.text == "," and t.a > 0 and self.good(self.put(t.a, "", t.b), almost=True):
                return Advice("There's one comma too many here.", "Delete it.", (t.a, t.b))
        return None

    def typo(self, *_) -> Advice | None:
        """retrun, whlie, If: one of the words directly before the place, or the first one of the line."""
        near = [t for t in self.toks if t.b <= self.pos + 1 and t.text != "\n"][-3:] + [t for t in self.toks if t.a <= self.pos < t.b] + self.line[:1]
        tries = []
        for t in {t.a: t for t in near}.values():
            if not t.text.isidentifier() or keyword.iskeyword(t.text):
                continue
            words = [t.text.lower()] if keyword.iskeyword(t.text.lower()) else [t.text.capitalize()] if keyword.iskeyword(t.text.capitalize()) else difflib.get_close_matches(t.text.lower(), keyword.kwlist, 3, 0.6)
            tries += [(self.left(self.put(t.a, w, t.b)), t, w) for w in words if self.good(self.put(t.a, w, t.b), almost=True)]
        if not tries:
            return None
        _, t, w = min(tries, key=lambda x: x[0])        # fro b in x: "from" helps a little, but "for" repairs the line
        return Advice(f"Python has no word `{t.text}`." + (" Capital letters count." if t.text.lower() == w.lower() else ""), f"Write `{w}`.", (t.a, t.b))

    def ends(self, *_) -> Advice | None:
        """x = , or a + with nothing after it."""
        before = [t for t in self.toks if t.b <= self.pos and t.text != "\n"]
        if not before or self.code[before[-1].b:self.pos].strip(" \t"):
            return None
        t, here = before[-1], self.code[self.pos:self.pos + 1]
        if t.text in {"=", "+", "-", "*", "/", "==", "!=", "<", ">", "<=", ">=", "+=", "-=", "and", "or", "not", "in", "is", ".", "//", "%", "**"} and (here in ("", "\n", ":", ")", "]", "#", ",")) \
                and self.good(self.put(t.b, " x" if t.text != "." else "x", t.b), almost=True):
            return Advice(f"After `{t.text}`, something is missing.", "Write the name of what you want to use there." if t.text == "." else "Write the value that belongs there, or delete the sign." if not t.text.isalpha() else
                          f"Write the question that belongs there, or delete `{t.text}`.", (t.a, t.b))
        return None

    def between(self, *_) -> Advice | None:
        """Two values without anything between them."""
        toks = [t for t in self.toks if t.text != "\n" or not self.inside(t.a)]
        first = next((k for k, t in enumerate(toks) if t.a >= self.pos), 0)
        last = len(toks) - 1 if "comma" in self.msg else first
        for k in range(max(first, 1), min(last, first + 400) + 1):
            p, t = toks[k - 1], toks[k]
            if "\n" in (p.text, t.text) or not (p.text[-1].isalnum() or p.text[-1] in "\"')]}_") or not (t.text[0].isalnum() or t.text[0] in "\"'([{_"):
                continue
            key = p.text[0] in "\"'" and self.inside(t.a) == "{" and toks[k - 2].text in ("{", ",")
            if key and self.good(self.put(p.b, ":", p.b), almost=True):
                return Advice(f"Between the key `{p.text}` and its value, the `:` is missing.", f"Write `{p.text}: {t.text}`.", (p.a, t.b))
            if self.inside(t.a) and self.good(self.put(p.b, ",", p.b), almost=True):
                if "\n" in self.code[p.b:t.a]:
                    return Advice("At the end of this line, a comma is missing.", "In a list, there's a comma between two entries, also when every entry has its own line.", (p.a, p.b))
                return Advice(f"Before {_tick(t.text)}, a comma is missing.", "Between two things in brackets, there's always a comma. Or did you forget a sign, like `+`?", (p.a, t.b))
            if self.good(self.put(p.b, " +", p.b), almost=True):
                return Advice(f"Between {_tick(p.text)} and {_tick(t.text)}, something is missing.", "Is it a sign, like `+` or `=`? Or is it a text without its quotes?", (p.a, t.b))
        return None

    def forgotten(self, *_) -> Advice | None:
        """if (x == 1: - the bracket is still open when the line goes on."""
        t = self.opened(self.pos)
        if not t:
            return None
        close = {"(": ")", "[": "]", "{": "}"}[t.text]
        if self.code[self.pos:self.pos + 4] == "else" and t.text == "[":
            return Advice("Behind the `for … in …`, an `if` only picks values. It can't have an `else`.", "Write the whole question in front: `[a if … else b for x in …]`.")
        if self.code[self.pos:self.pos + 1] == ":" and self.good(self.put(self.pos, close, self.pos), almost=True):
            return Advice(f"This `{t.text}` is open, and nothing closes it.", f"Write the `{close}` before the `:`.", (t.a, t.b))
        return None

    def unknown(self, *_) -> Advice | None:
        return self.strange() or self.sign() or self.ends() or self.typo() or self.between() or self.forgotten()

    # ------------------------------------------------------------ what Python says itself
    def colon(self, *_) -> Advice | None:
        if self.line and self.line[0].text == "else" and self.line[1:2] and self.line[1].text == "if":
            return self.strange()
        if said := self.strange() or self.sign():
            return said
        if not self.line:
            return None
        end, w = self.end(self.n), self.line[0].text
        if self.good(self.put(end, ":", end), almost=True):
            return Advice(f"At the end of this line, the `:` is missing. A line that starts with `{w}` always ends with one.", "Write `:` at the end.", (self.line[-1].a, self.line[-1].b))
        return self.typo() or self.between()

    def open_bracket(self, sign: str) -> Advice:
        close = {"(": ")", "[": "]", "{": "}"}[sign]
        if self.code[self.pos:self.pos + 1] == "{" and self.inside_text(self.pos):
            return Advice("In this f-string, a `{` has no `}`.", "Write the `}` after the name.")
        for n in range(self.n, min(self.n + 12, len(self.rows))):
            end = self.end(n)
            before = end - 1 if self.code[end - 1:end] == ":" else end
            for at in dict.fromkeys([end, before]):
                if self.good(self.put(at, close, at)):
                    where = "at the end of the line" if n == self.n and at == end else "before the `:`" if at == before and n == self.n else f"at the end of line {n + 1}"
                    return Advice(f"This `{sign}` is open, and nothing closes it.", f"Write the `{close}` {where}.")
        return Advice(f"This `{sign}` is open, and nothing closes it.", f"Every `{sign}` needs its `{close}`. Python often notices it only in the next line.")

    def inside_text(self, at: int) -> bool:
        return any(t.a < at < t.b and t.text[-1] in "\"'" for t in self.toks)

    def closing(self, sign: str, opened: str = "") -> Advice:
        if opened:
            right = {"(": ")", "[": "]", "{": "}"}[opened]
            return Advice(f"The last open bracket is a `{opened}`, but here comes a `{sign}`.", f"Write `{right}` here, or before it.")
        return Advice(f"There's one `{sign}` too many here.", "Delete it, or write the one that opens it before.")

    def text_end(self, *_) -> Advice:
        t = next((t for t in self.toks if t.a <= self.pos < t.b), None)
        before = [x for x in self.line if x.b <= self.pos]
        if self.exc.msg.startswith("unterminated triple"):
            return Advice("A text with three quotes starts here, but the three quotes at its end are missing.", "Write them where the text ends.", (self.pos, self.pos + 3))
        # 'It's': the quote in the middle ends the text
        k = next((k for k in range(1, len(self.line)) if self.line[k - 1].text[-1:] == "'" and len(self.line[k - 1].text) > 1 and self.line[k - 1].b == self.line[k].a and self.line[k].text[0].isalpha()), None)
        if k is not None:
            return Advice(f"The quote before `{self.line[k].text}` ends the text too early.", "Put double quotes around the whole text. Then it can have a `'` inside.", (self.line[k - 1].a, self.line[k].b))
        rest = self.code[self.pos:self.start + len(self.row)]
        if before and rest in ("\"", "'", "\")", "')") and before[-1].text[0] in "\"'" and before[-1].b <= self.pos:
            return Advice(f"There's one `{rest[0]}` too many here.", "Delete it.", (self.pos, self.pos + 1))
        if rest[:1] in ("\"", "'") and before and not rest[1:].strip(") ],:"):
            return Advice("This quote starts a text, but nothing comes after it. So it's probably the end of a text, and the quote at the start is missing.", f"Write the first `{rest[0]}` where the text starts.", (self.pos, self.pos + 1))
        q = re.match(r"[rbfuRBFU]{0,2}([\"'])", rest)
        quote = q.group(1) if q else "\""
        other = "'" if quote == "\"" else "\""
        if rest.rstrip(")] ,:").endswith(other):
            return Advice(f"This text starts with `{quote}` and ends with `{other}`.", "Both must be the same.", (self.pos, self.start + len(self.row.rstrip())))
        return Advice("A text starts here, but there's no quote at its end.", f"Write the second `{quote}` where the text ends.", (t.a, t.b) if t else None)

    def f_string(self, *_) -> Advice:
        if "expecting '}'" in self.msg:
            t = next((t for t in reversed(self.line) if t.a <= self.pos), None)
            start = self.code.rfind("{", t.a if t else self.start, self.pos + 1)
            return Advice("In this f-string, a `{` has no `}`.", "Write the `}` after the name.", (start, start + 1) if start >= 0 else None)
        if "single '}'" in self.msg:
            return Advice("In this f-string, a `}` has no `{`.", "Write the `{` before the name. If you want to show a bracket, write it twice: `}}`.")
        return Advice("Between these brackets, there's nothing.", "Write the name whose value you want to see: `{stake}`.")

    def comma(self, *_) -> Advice | None:
        return self.strange() or self.sign() or self.between() or Advice("Something is missing between these two things.", "Is it a comma, a sign like `+`, or a quote?")

    def single_equal(self, *_) -> Advice | None:
        if self.inside(self.pos) == "{":
            t = next((t for t in self.toks if t.a >= self.pos and t.text == "="), None)
            if t and self.good(self.put(t.a, ":", t.b), almost=True):
                return Advice("In a dictionary, a `:` stands between the key and its value.", "Write `:` instead of `=`.", (t.a, t.b))
        w = self.line[0].text if self.line else ""
        if w in ("if", "elif", "while") or self.inside(self.pos):
            t = next((t for t in self.toks if t.a >= self.pos and t.text == "="), None)
            return Advice("A single `=` gives a name to a value. Here, you want to ask if two things are the same.", "Write `==`.", (t.a, t.b) if t else None)
        return self.left_side()

    def left_side(self, *_) -> Advice:
        i = next((i for i, t in enumerate(self.line) if t.text == "="), None)
        if i is None and self.row.split()[:1] == ["for"]:
            return Advice("After `for`, there must be a name, and this isn't one.", "Choose a name for one entry: `for bet in bets:`.")
        if i is None:
            return Advice("Python can't give a value to this.", "Only a name can get a value.")
        left, right = self.code[self.line[0].a:self.line[i].a].strip(), self.code[self.line[i].b:self.end(self.n)].strip()
        turned = f"Turn it around: `{right} = {left}`." if right.isidentifier() and len(left) < 40 else "Write the name on the left, and its value on the right: `money = stake * odds`."
        return Advice(f"On the left of `=`, there must be a name, and {_tick(left)} isn't one.", turned, (self.line[0].a, self.line[i].b))

    def old_print(self, name: str) -> Advice:
        return Advice(f"After `{name}`, the round brackets are missing.", f"Write `{name}(…)`, with everything that you want to show inside.")

    def character(self, sign: str, *_) -> Advice:
        if sign in FINE:
            a = self.pos
            b = next((i + 1 for i in range(a + 1, self.start + len(self.row)) if self.code[i] in FINE), a + 1)
            return Advice("Python doesn't know these quotes. Word, phones and web pages write them like that.", f"Type them again: `\"{self.code[a + 1:b - 1]}\"`." if b > a + 1 else "Type them again: `\"`.", (a, b))
        if sign in "–—−":
            return Advice("This isn't a minus. It's a longer line that only looks like one.", "Type it again: `-`.")
        return Advice(f"Python can't read the sign `{sign}` here.", "If it belongs to a text, the text needs quotes around it. If not, delete it.")

    def invisible(self, *_) -> Advice:
        a = self.pos
        return Advice("In this line, there's a sign that you can't see. It looks like a space, and it comes from a copied text.", "Delete the spaces in this line, and type them again.", self._visible(a, a + 1))

    def digit(self, *_) -> Advice:
        t = next((t for t in self.toks if t.a <= self.pos < t.b), None)
        text = t.text if t else self.code[self.pos:self.pos + 1]
        i = next((i for i, x in enumerate(self.line) if t and x.a == t.a), 0)
        if i == 0 or re.fullmatch(r"\d+[a-z_]\w*", text, re.I) and self.line[i - 1].text in ("(", ",", "+", "in"):
            return Advice(f"A name can't start with a digit, like in `{text}`.", "Start it with a letter.", (t.a, t.b) if t else None)
        return Advice(f"Python can't read `{text}` as a number.", "A number has only digits, and a point for the decimals: `12.50`. Leave out everything else, like `€`.", (t.a, t.b) if t else None)

    def zeros(self, *_) -> Advice:
        t = next((t for t in self.toks if t.a <= self.pos < t.b), None)
        text = t.text if t else ""
        return Advice("A whole number can't start with a 0.", f"Write `{text.lstrip('0') or '0'}`. If the 0 is important, like in a code or a phone number, it's a text: `\"{text}\"`." if text else "", (t.a, t.b) if t else None)

    def outside(self, word: str) -> Advice | None:
        if word == "yield":
            return Advice("`yield` only works in a function, and this line isn't in one.", "Is the `def` line missing above it? Or are there too few spaces at the start of this line?")
        if self.row[:1] == " ":
            return Advice(f"`{word}` only works in a {'function' if word == 'return' else 'loop'}, and this line isn't in one.", "Look at the lines above it: is one of them missing, or does one start too far left?")
        return Advice(f"`{word}` only works in a {'function' if word == 'return' else 'loop'}, and this line isn't in one.",
                      f"Does it belong to the {'function' if word == 'return' else 'loop'} above? Then it needs spaces at the start, like the other lines there.")

    # ------------------------------------------------------------ spaces at the start of a line
    def block(self, _kind: str, number: str) -> Advice:
        n = int(number) - 1
        w = (self.rows[n].split() or [""])[0].rstrip(":")
        a = self.start + len(self.row) - len(self.row.lstrip())
        if n == self.n or not self.row.strip():
            start = sum(len(r) + 1 for r in self.rows[:n]) + len(self.rows[n]) - len(self.rows[n].lstrip())
            return Advice(f"After this line, nothing belongs to the `{w}`.", "Write what should happen there in the next line, with four spaces at the start.", (start, self.end(n)))
        step = 2 if any(re.match(r"  \S", r) for r in self.rows) else 4        # some people write with two spaces
        deeper = len(self.rows[n]) - len(self.rows[n].lstrip()) + step
        steps, rest = divmod(deeper - (a - self.start), 4)
        tab = "" if rest or step != 4 or "\t" in self.row + self.rows[n] else f" In VS Code, press **Tab** {'once' if steps == 1 else 'twice' if steps == 2 else f'{steps} times'}."
        return Advice(f"This line comes directly after the `{w}` in line {n + 1}, so it must belong to it. But it doesn't start further right.",
                      f"Put {'four' if deeper == 4 else deeper} spaces at the start of this line.{tab}", (a, self.end(self.n)))

    def spaces(self, *_) -> Advice:
        a = self.start + len(self.row) - len(self.row.lstrip())
        here = len(self.row) - len(self.row.lstrip())
        above = next((r for r in reversed(self.rows[:self.n]) if r.strip()), "")
        before = len(above) - len(above.lstrip())
        if "unindent" in self.msg:
            widths = sorted({len(r) - len(r.lstrip()) for r in self.rows[:self.n] if r.strip()})
            near = min(widths, key=lambda w: abs(w - here))
            return Advice(f"This line starts with {_spaces(here)}, and no line above it starts like that.", f"Lines that belong together start with the same number of spaces. This one probably needs {_spaces(near)} at the start.", (a, self.end(self.n)))
        return Advice(f"This line starts with {_spaces(here)}, but the line above it with {_spaces(before)}. Only a line that ends with `:` starts something new.",
                      "Start both lines the same way." if above.rstrip()[-1:] != ":" else "", (a, self.end(self.n)))

    def tabs(self, *_) -> Advice:
        a = self.start + len(self.row) - len(self.row.lstrip())
        return Advice("Some lines start with spaces, and this one with a tab. They look the same, but Python sees a difference.", "Delete the empty space at the start of this line, and type four spaces.", (a, self.end(self.n)))

    # ------------------------------------------------------------ the rest
    def for_in(self, *_) -> Advice:
        return Advice("After `for` and the name, the word `in` must come.", "For example `for bet in bets`.")

    def tried(self, *_) -> Advice:
        return self.typo() or Advice("There's a `try` above, but it doesn't say what should happen after an error.", "Write `except …:` before this line, with the same number of spaces as the `try`.")

    def order_of_values(self, *_) -> Advice:
        return Advice("In the brackets of a function, values with a name (`a=1`) come last.", "Move this value to the front, or give it a name, too.",
                      next(((t.a, t.b) for t in reversed(self.toks) if t.b <= self.pos), None) if self.code[self.pos:self.pos + 1] == ")" else None)

    def default(self, *_) -> Advice:
        return Advice("In the brackets of `def`, names with a value of their own (`b=1`) come last.", "Change the order, or give this name a value, too.")

    def round_brackets(self, *_) -> Advice:
        t = self.line[1] if len(self.line) > 1 else None
        return Advice("After the name of a function, there are always round brackets, even when they're empty.", f"Write `def {t.text}():`." if t else "", (t.a, t.b) if t else None)

    def key(self, *_) -> Advice:
        if "expression" in self.msg:
            return Advice("This key has no value.", "Write its value after the `:`.")
        return Advice("In a dictionary, every key has a value, with a `:` between them.", "For example `{\"player\": \"anna\"}`. Without the `:`, there's only a key.")

    def path(self, *_) -> Advice:
        return Advice("In a text, a `\\` starts a special sign, so Python can't read the paths of Windows like this.", "Write the path with `/`: `\"C:/Users/…\"`. Or put an `r` before the quote: `r\"C:\\Users\\…\"`.")

    def backslash(self, *_) -> Advice:
        i = self.code.find("\\", self.start, self.start + len(self.row))
        return Advice("A `\\` in the code means \"the line goes on below\", so nothing can come after it.", "Dividing is `/`. And a path of Windows is a text, so it needs quotes.", (i, i + 1) if i >= 0 else None)

    def no_else(self, *_) -> Advice:
        return Advice("An `if` in the middle of a line also needs its `else`.", "Write both: `a if … else b`.")

    def names_missing(self, *_) -> Advice:
        return Advice("After `import`, a name is missing.", "Write what you want to take out of this toolbox.")

    def twice(self, name: str) -> Advice:
        return Advice(f"Two values of this function have the same name, `{name}`.", "Give each one its own name.")

    def constant(self, name: str) -> Advice:
        return Advice(f"`{name}` always means the same in Python, so it can't get another value.", "Choose another name.")


def _spaces(n: int) -> str:
    return "no space" if n == 0 else "one space" if n == 1 else f"{n} spaces"


def not_installed(name: str) -> Advice:
    """Everybody can put a package on the internet, also under a name that's only a typing mistake. So nobody should install what the game doesn't know without looking."""
    how = f"with `(.venv)` at the start of the line: `python -m pip install {PACKAGE.get(name, name)}`."
    if name in LIBRARIES:
        return Advice(f"The library `{name}` isn't installed in this Python.", f"In the terminal, {how}")
    return Advice(f"Python can't find `{name}`. It isn't one of your files, and it isn't installed.", f"Look for a typing mistake first. Is it really the name of a library? Then install it in the terminal, {how}")


UNREADABLE = [(re.compile(rule), call) for rule, call in [
    (r"^expected ':'", "colon"),
    (r"^'(.)' was never closed", "open_bracket"),
    (r"^closing parenthesis '(.)' does not match opening parenthesis '(.)'", "closing"),
    (r"^unmatched '(.)'", "closing"),
    (r"^unterminated ", "text_end"),
    (r"^f-string: (?:expecting '}'|single '}'|valid expression required|empty expression)", "f_string"),
    (r"Perhaps you forgot a comma", "comma"),
    (r"Maybe you meant '=='", "single_equal"),
    (r"^cannot assign to (None|True|False|__debug__)$", "constant"),
    (r"^cannot assign to", "left_side"),
    (r"^Missing parentheses in call to '(\w+)'", "old_print"),
    (r"^invalid character '(.)'", "character"),
    (r"^invalid non-printable character", "invisible"),
    (r"^invalid (?:decimal|binary|octal|hexadecimal) literal", "digit"),
    (r"^leading zeros in decimal", "zeros"),
    (r"^'(return|break|yield)' outside", "outside"),
    (r"^'(continue)' not properly", "outside"),
    (r"^expected an indented block after (.*?) on line (\d+)", "block"),
    (r"^(?:unexpected indent|unindent does not match)", "spaces"),
    (r"^inconsistent use of tabs", "tabs"),
    (r"^expected 'except' or 'finally' block", "tried"),
    (r"^positional argument follows keyword", "order_of_values"),
    (r"^(?:parameter without a default|non-default argument) follows", "default"),
    (r"^expected '\('", "round_brackets"),
    (r"^duplicate argument '(\w+)'", "twice"),
    (r"^'in' expected after for", "for_in"),
    (r"dictionary key", "key"),
    (r"^\(unicode error\)", "path"),
    (r"^unexpected character after line continuation", "backslash"),
    (r"^expected 'else' after 'if' expression", "no_else"),
    (r"^Expected one or more names after 'import'", "names_missing"),
    (r"", "unknown"),
]]


# ---------------------------------------------------------------- code that stopped in the middle

class Stopped(classerrors.WithClasses, pandaserrors.WithTables):
    KNOWN = IMPORTS

    def __init__(self, code: str, kind: str, msg: str, line: int, spot: list[int] | None, values: list, practice: bool) -> None:
        self.code, self.kind, self.msg, self.line, self.practice = code, kind, msg, line, practice
        self.values = {name: {"type": t, "look": look, "n": n, "keys": keys} for name, t, look, n, keys in values}
        self.tree = ast.parse(code)
        self.up = {child: n for n in ast.walk(self.tree) for child in ast.iter_child_nodes(n)}
        self.starts = [0]
        self.rows = code.split("\n")
        for r in self.rows:
            self.starts.append(self.starts[-1] + len(r) + 1)
        here = [n for n in ast.walk(self.tree) if isinstance(n, ast.stmt) and n.lineno <= line <= n.end_lineno]
        self.stmt = max(here, key=lambda n: (n.lineno, n.col_offset), default=None)
        spot = spot if spot and spot[:2] != spot[2:] else None
        self.node = self._node(spot) or self.stmt
        self.spot = spot
        row = self.rows[line - 1] if line <= len(self.rows) else ""
        if spot:
            self.at = (self.place(spot[0], spot[1]), self.place(spot[2], spot[3]))
        else:
            self.at = (self.starts[line - 1] + len(row) - len(row.lstrip()), self.starts[line - 1] + len(row.rstrip()))

    def place(self, line: int, col: int) -> int:
        """Python counts the bytes of a line, and the page counts letters."""
        return self.starts[line - 1] + len(self.rows[line - 1].encode("utf-8")[:col].decode("utf-8", "ignore"))

    def _node(self, spot):
        if not spot:
            return None
        a, b = (spot[0], spot[1]), (spot[2], spot[3])
        around = [n for n in ast.walk(self.tree) if hasattr(n, "col_offset") and (n.lineno, n.col_offset) <= a and b <= (n.end_lineno, n.end_col_offset)]
        size = lambda n: (n.end_lineno - n.lineno, n.end_col_offset - n.col_offset if n.end_lineno == n.lineno else 0)      # noqa: E731
        return min(reversed(around), key=size, default=None)         # x() alone in a line is a statement and a call: take the call

    # ------------------------------------------------------------ what stands in the code
    def src(self, n, most: int = 50) -> str:
        text = " ".join((ast.get_source_segment(self.code, n) or "").split())
        return text if 0 < len(text) <= most else ""

    def show(self, n, other: str = "this part") -> str:
        return _tick(self.src(n)) if n is not None and self.src(n) else other

    def spot_of(self, n) -> tuple[int, int]:
        return self.place(n.lineno, n.col_offset), self.place(n.end_lineno, n.end_col_offset)

    def value(self, n) -> dict | None:
        return self.values.get(ast.get_source_segment(self.code, n) or "") if n is not None else None

    def type(self, n) -> str:
        """The type of a part of the code, as far as anybody can know it."""
        if isinstance(n, ast.Constant):
            return type(n.value).__name__
        if isinstance(n, ast.JoinedStr):
            return "str"
        if isinstance(n, (ast.List, ast.ListComp)):
            return "list"
        if isinstance(n, (ast.Dict, ast.DictComp)):
            return "dict"
        if isinstance(n, ast.Tuple):
            return "tuple"
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("int", "float", "str", "len", "input", "list", "dict", "sorted"):
            return {"len": "int", "input": "str", "sorted": "list"}.get(n.func.id, n.func.id)
        v = self.value(n)
        return v["type"] if v else ""

    def function(self, n=None):
        n = n or self.stmt
        while n is not None and not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            n = self.up.get(n)
        return n

    def gives(self, name: str) -> list:
        """The places that give this name a value: [(the statement, the function around it or None)]"""
        out = []
        for n in ast.walk(self.tree):
            if isinstance(n, ast.Name) and n.id == name and isinstance(n.ctx, ast.Store):
                s = n
                while s is not None and not isinstance(s, (ast.stmt, ast.comprehension)):
                    s = self.up.get(s)
                if isinstance(s, ast.stmt):
                    out.append((s, self.function(s)))
        return sorted(out, key=lambda x: x[0].lineno)

    def source_of(self, n):
        """The value that a name got the last time before this line: money = make(…) → the call."""
        if not isinstance(n, ast.Name):
            return n
        mine = [s for s, f in self.gives(n.id) if isinstance(s, ast.Assign) and s.lineno <= self.line and f in (None, self.function())]
        return mine[-1].value if mine else None

    # ------------------------------------------------------------ None
    def nothing(self, n, can: str) -> Advice:
        """Somebody works with None. The interesting part is where it comes from."""
        if (mine := self.forgotten_yield(n)) is not None:
            return mine
        if isinstance(n, ast.Constant):
            return Advice(f"`None` means \"nothing\", and {can}.", "Write the value that belongs there.")
        who, call = self.show(n, "This part"), self.source_of(n)
        what = f"{who[:1].upper() + who[1:]} is `None`. That means \"nothing\", and {can}."
        if isinstance(call, ast.Call):
            f = call.func
            name = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""
            if isinstance(f, ast.Attribute) and name in SILENT:
                box = self.src(call.args[0] if name == "shuffle" and call.args else f.value) or "it"
                if name == "sort" and not box.isidentifier():
                    return Advice(what, f"`.sort()` changes the list itself, and gives nothing back. `sorted(…)` gives you a new list: `{self.src(n) or 'x'} = sorted({box})`.")
                better = f" If you need a new list, write `sorted({box})`." if name == "sort" else ""
                return Advice(what, f"`.{name}()` changes `{box}` itself, and gives nothing back. So write {_tick(self.src(call) or f'{box}.{name}(…)')} alone in its line, and go on with `{box}`.{better}")
            if name == "print":
                return Advice(what, "`print()` only shows something, and gives nothing back. Give the value a name first, and show it after that.")
            if name == "get" and isinstance(f, ast.Attribute) and len(call.args) == 1:
                return Advice(what, f"`.get(…)` gives you `None` if the key isn't there. Say what it counts as then: `{self.src(f.value) or 'x'}.get({self.src(call.args[0]) or 'key'}, …)`.")
            mine = next((d for d in ast.walk(self.tree) if isinstance(d, ast.FunctionDef) and isinstance(f, ast.Name) and d.name == f.id), None)
            if mine:
                returns = [r for r in ast.walk(mine) if isinstance(r, ast.Return) and r.value is not None and self.function(r) is mine]
                return Advice(what, f"It comes from your function `{mine.name}`. " + ("Not every way through it ends with a `return`." if returns else "It has no `return`, so it gives nothing back."))
        name = self.src(n)
        return Advice(what, f"Look at the place where it gets its value. If `None` is possible in the data, ask first: `if {name} is not None:`." if name else "Look at the place where it comes from.")

    # ------------------------------------------------------------ NameError
    def name(self, n: str) -> Advice:
        said = re.search(r"Did you mean: '(\w+)'", self.msg)
        if n in OTHER_WORDS:
            right = OTHER_WORDS[n]
            return Advice(f"Python doesn't know the name `{n}`.", f"Here, it's called `{right}`{', with a capital letter' if n.lower() == right.lower() else ''}.")
        given, inside = self.gives(n), self.function()
        for d in ast.walk(self.tree):
            if isinstance(d, (ast.FunctionDef, ast.ClassDef)) and d.name == n and d.lineno > self.line:
                return Advice(f"The function `{n}` only starts in line {d.lineno}. Python reads from top to bottom, so it doesn't know it here yet.", "Write your functions at the top, and use them below.")
        outside = [s for s, f in given if f is None]
        if outside:
            s = outside[0]
            if s.lineno >= self.line and not inside:
                return Advice(f"`{n}` only gets a value in line {s.lineno}. Python reads from top to bottom, so it doesn't know it here yet." if s.lineno > self.line else
                              f"This line gives `{n}` its value, but it already needs one for that.", f"Give it a value before this line, for example `{n} = 0`." if s.lineno == self.line else "Move that line up, before this one.")
            return Advice(f"Line {s.lineno} gives `{n}` a value, but this time, Python didn't come to that line.", "Is it in an `if` or in a loop? Then give the name a first value before it.")
        others = [f for _, f in given if f is not inside]
        owner = others[0] if others else next((f for f in ast.walk(self.tree) if isinstance(f, ast.FunctionDef) and f is not inside and any(a.arg == n for a in [*f.args.args, *f.args.kwonlyargs])), None)
        if owner is not None:
            return Advice(f"`{n}` only exists inside of the function `{owner.name}`. Nobody else can see it.", f"Hand it over with `return {n}` at the end of the function, and give it a name here: `{n} = {owner.name}(…)`.")
        if n in IMPORTS:
            return Advice(f"`{n}` comes from a toolbox that isn't open yet.", f"Write `{IMPORTS[n]}` at the top of the file.")
        if said and difflib.SequenceMatcher(None, n.lower(), said.group(1).lower()).ratio() > 0.6:
            right = said.group(1)
            return Advice(f"Python doesn't know the name `{n}`.", f"Do you mean `{right}`?" + (" Capital letters count." if right.lower() == n.lower() else ""))
        node = next((x for x in ast.walk(self.stmt) if isinstance(x, ast.Name) and x.id == n), None) if self.stmt else None
        if node is not None and isinstance(self.up.get(node), (ast.Compare, ast.Subscript, ast.Call, ast.List, ast.Dict, ast.Assign, ast.Tuple)) and not (isinstance(self.up[node], ast.Call) and self.up[node].func is node):
            return Advice(f"Python doesn't know the name `{n}`.", f"If it's a text, it needs quotes: `\"{n}\"`. If it's a name, it must get a value before this line.")
        return Advice(f"Python doesn't know the name `{n}`.", "Is there a typing mistake? If not, it must get a value before this line.")

    def local(self, n: str) -> Advice:
        f = self.function()
        mine = [s for s, g in self.gives(n) if g is f]
        if f and any(g is None for _, g in self.gives(n)):
            return Advice(f"In a function, a line like `{n} = …` or `{n} += …` makes a new name that only lives there. It has nothing to do with the `{n}` outside, and it has no value yet.",
                          f"Give it a first value inside of `{f.name}`, for example `{n} = 0`. Or hand the value from outside over, in the brackets of the function.")
        earlier = [s for s in mine if s.lineno < self.line]
        if earlier:
            return Advice(f"Line {earlier[0].lineno} gives `{n}` a value, but this time, Python didn't come to that line.", f"Is it in an `if` or in a loop? Then give the name a first value before it, for example `{n} = 0`.")
        return Advice(f"`{n}` has no value yet.", f"Before you can add something to it, it needs a start: `{n} = 0`, before the loop.")

    # ------------------------------------------------------------ two values that don't fit together
    def sides(self):
        n = self.node
        if isinstance(n, ast.BinOp):
            return n.left, n.right
        if isinstance(n, ast.AugAssign):
            return n.target, n.value
        if isinstance(n, ast.Compare) and len(n.ops) == 1:
            return n.left, n.comparators[0]
        return None, None

    def two(self, sign: str, a: str, b: str) -> Advice:
        left, right = self.sides()
        a, b = a.rpartition(".")[2], b.rpartition(".")[2]
        sign = sign.split(" ")[0].rstrip("=") if sign not in ("<=", ">=", "==") else sign
        if left is None:
            box = self.node.args[0] if isinstance(self.node, ast.Call) and len(self.node.args) == 1 else None
            if "NoneType" in (a, b):
                if (empty := next((x for x in map(self.forgotten_yield, self.call().args if self.call() else ()) if x), None)) is not None:
                    return empty
                return Advice(f"In {self.show(box, 'this list')}, there's a `None` between the values.", "Leave it out, or say what it should count as: `x or 0`.")
            if "method" in (a, b) or "super" in (a, b):
                if (late := self.not_called(self.call())) is not None:
                    return late
            call = self.call()
            text = next((x for x in call.args if self.type(x) == "str"), None) if call is not None and len(call.args) > 1 else None
            if text is not None:
                return Advice(f"`{self.src(text) or 'One of them'}` is a text, and Python can't compare it with {_word(b if a == 'str' else a)}.", f"Turn it into a number first: `{'Decimal' if 'Decimal' in (a, b) else 'float'}({self.src(text) or 'x'})`.")
            if "str" in (a, b):
                return Advice(f"In {self.show(box, 'this list')}, there are texts" + (", and Python can't add them like numbers." if sign == "+" else " and other things. Python can't compare them."), "Turn the texts into numbers first: `float(x)`.")
            return Advice(f"Python can't {'compare' if sign[0] in '<>' else 'add'} {_word(a)} and {_word(b)}.", f"Look at the values in {self.show(box, 'this list')}." if box is not None else "")
        if "ellipsis" in (a, b):
            return self.dots()
        if a == "NoneType" or b == "NoneType":
            return self.nothing(left if a == "NoneType" else right, "nobody can calculate with it" if sign in "+-*/%" else "Python can't compare it")
        if "tuple" in (a, b):
            t = left if a == "tuple" else right
            v = self.source_of(t)
            if isinstance(v, ast.Tuple) and len(v.elts) == 2 and all(isinstance(e, ast.Constant) and type(e.value) is int for e in v.elts):
                x, y = (ast.get_source_segment(self.code, e) for e in v.elts)
                return Advice(f"{self.show(t)} isn't a number. In line {v.lineno}, the comma makes two numbers out of it, {x} and {y}.", f"Write the decimals with a point: `{x}.{y}`.")
        both = f"{self.show(left, 'The left side')} is {_word(a)}, and {self.show(right, 'the right side')} is {_word(b)}."
        if "str" in (a, b) and ({a, b} & NUMBERS or a == b):
            text, other = (left, right) if a == "str" else (right, left)
            v = self.value(text) or ({"look": f'"{text.value}"'} if isinstance(text, ast.Constant) and isinstance(text.value, str) else None)
            number = v and re.fullmatch(r'"\s*-?\d+([.,]\d+)?\s*"', v["look"])
            turn = "int" if number and not number.group(1) else "float"
            if a == b:
                return Advice(f"{both} Nobody can calculate with texts.", f"Turn both into numbers: `float({self.src(left) or 'x'}) {sign} float({self.src(right) or 'y'})`.")
            if "Decimal" in (a, b) or any(isinstance(n, ast.ImportFrom) and n.module == "decimal" for n in self.tree.body):
                turn = "Decimal"
            if (born := self._at_birth(text, f"{turn}(…)")):
                return Advice(f"{both} The type hint in the class doesn't change that: Python never checks it.", born)
            verb = "`+` can add two numbers or join two texts, but it can't mix them." if sign == "+" else "Python can't compare the two." if sign in ("<", ">", "<=", ">=") else "Nobody can calculate with a text."
            if sign == "+" and not number:
                f = self._f_string(left, right)
                return Advice(f"{both} {verb}", (f"An f-string can show both: `{f}`." if f else "An f-string can show both: `f\"{a} {b}\"`.") + (f" If {self.show(text)} should be a number, use `float({self.src(text)})`." if v is None and self.src(text) else ""))
            return Advice(f"{both} {verb}", f"Turn the text into a number: `{turn}({self.src(text) or 'x'})`." + (" But first, the comma must be a point: `.replace(\",\", \".\")`." if number and "," in v["look"] else ""))
        if a == "list" and sign == "+":
            return Advice(f"{both} With `+`, a list can only get another list.", f"To put one more thing at its end, write `{self.src(left) if isinstance(left, ast.Name) else 'x'}.append({self.src(right) or '…'})`.")
        if {a, b} & {"datetime", "date"} and {a, b} & {"int", "float"}:
            n = self.src(right if a in ("datetime", "date") else left) or "1"
            return Advice(f"{both} Python doesn't know if you mean days, hours or seconds.", f"Say it: `timedelta(days={n})`.")
        if {a, b} == {"Decimal", "float"}:
            f = left if a == "float" else right
            return Advice(f"{both} Python doesn't mix them, because a `float` isn't exact.", self._at_birth(f, "Decimal(str(…))") or f"Turn the {'first' if f is left else 'second'} one into an exact number: `Decimal(str({self.src(f) or 'x'}))`.")
        if {a, b} & {"function", "builtin_function_or_method", "method"}:
            f = left if "function" in a or a == "method" else right
            return Advice(f"{both}", f"To use a function, it needs its round brackets: `{self.src(f) or 'f'}(…)`.")
        if {a, b} == {"datetime", "date"} and sign in "<>=-":
            return Advice(f"{both} Python can't compare them.", "Make both the same: `.date()` takes the time away.")
        return Advice(f"{both} `{sign}` doesn't work with these two.", "Is one of them something else than you think? Look at its value.")

    def _at_birth(self, n, turn: str) -> str:
        """A field of the wrong type. The place to repair it is where the object is made."""
        if isinstance(n, ast.Attribute) and any(n.attr in self.typed(c) for c in self.classes.values()):
            name = next(c.name for c in self.classes.values() if n.attr in self.typed(c))
            return f"Turn it into a number where you make the `{name}`: `{n.attr}={turn}`."
        if isinstance(n, ast.Attribute):          # share = 0.15, right under `class`
            for s in (s for c in self.classes.values() for s in c.body if isinstance(s, ast.Assign) and isinstance(s.targets[0], ast.Name) and s.targets[0].id == n.attr):
                if isinstance(s.value, ast.Constant) and type(s.value.value) in (float, str):
                    return f"Write `{n.attr} = Decimal(\"{s.value.value}\")` in line {s.lineno}."
        return ""

    def _f_string(self, left, right) -> str:
        """"Total: " + total → f"Total: {total}\""""
        out = ""
        for n in (left, right):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and not set(n.value) & set("\"{}\\\n"):
                out += n.value
            elif isinstance(n, ast.Constant):
                out += self.src(n)
            elif self.src(n, 30) and "\"" not in self.src(n) and "'" not in self.src(n):
                out += "{" + self.src(n) + "}"
            else:
                return ""
        return f'f"{out}"'

    def join_text(self, a: str, b: str) -> Advice:
        return self.two("+", a, b)

    def repeat(self, b: str) -> Advice:
        left, right = self.sides()
        a = next((t for t in (self.type(left), self.type(right)) if t in ("str", "list", "tuple")), "str")
        return self.two("*", a, b) if self.type(left) == a or self.type(right) != a else self.two("*", b, a)

    def dots(self) -> Advice:
        return Advice("There's still a `...` in your code. It only holds the place for your own code.", "Replace it.")

    # ------------------------------------------------------------ round, square and no brackets
    def not_callable(self, t: str) -> Advice:
        f = self.node.func if isinstance(self.node, ast.Call) else None
        name = self.src(f) if f is not None else ""
        given = [s for s, _ in self.gives(name) if s.lineno <= self.line] if name else []
        if hasattr(builtins, name or " ") and given:
            return Advice(f"In line {given[-1].lineno}, you gave the name `{name}` to {_word(t)}. Since then, Python's own function `{name}()` is gone.", "Choose another name in that line.")
        if t in ("list", "dict", "tuple", "str") and isinstance(self.node, ast.Call) and self.node.args:
            place = self.src(self.node.args[0]) if t == "dict" or self.type(self.node.args[0]) == "int" else "0"
            return Advice(f"{self.show(f, 'This')} is {_word(t)}, not a function. Round brackets start a function.", f"To take something out, use square brackets: `{name or 'x'}[{place or '…'}]`.")
        if t == "module":
            two = isinstance(self.node, ast.Call) and len(self.node.args) == 2
            return Advice(f"`{name}` is the whole toolbox, not a function.", f"Say which tool you need: `{name}.{'randint' if two else name}({'…' if two else ''})`." if name in ("random", "time") else f"Say which tool you need, like `{name}.…()`, or take it out at the top: `from {name} import {name}`." if name in ("datetime", "copy", "glob") else f"Say which tool you need: `{name}.…()`.")
        if t in NUMBERS:
            return Advice(f"{self.show(f, 'This')} is {_word(t)}, not a function. Round brackets after it start a function.", "If you want to multiply, write the `*`. If not, is a comma missing before the bracket?")
        if t == "NoneType":
            return self.nothing(f, "nobody can call it like a function")
        return Advice(f"{self.show(f, 'This')} is {_word(t)}, not a function.", "Delete the round brackets after it.")

    def not_subscriptable(self, t: str) -> Advice:
        box = self.node.value if isinstance(self.node, ast.Subscript) else None
        inside = self.src(self.node.slice) if box is not None else ""
        if t == "NoneType":
            return self.nothing(box, "you can't take anything out of it")
        if "function" in t or t == "method":
            return Advice(f"{self.show(box, 'This')} is a function, and a function needs round brackets.", f"Write `{self.src(box) or 'f'}({inside or '…'})`.")
        if t == "generator":
            return Advice(f"{self.show(box, 'This')} is a generator: it gives back one value after the other, so nothing in it has a number.",
                          f"Go through it with a loop." + (f" For only the first value, there's `next({self.src(box) or 'x'})`." if inside == "0" else ""))
        if t in ("dict_keys", "dict_values", "dict_items", "set", "map", "filter", "zip"):
            return Advice(f"{self.show(box, 'This')} has no fixed places, so you can't take out a part with `[…]`.", f"Turn it into a list first: `list({self.src(box) or 'x'})[{inside or '0'}]`.")
        loop = self.loop_over(box)
        return Advice(f"{self.show(box, 'This')} is {_word(t)}, so there's nothing inside that you could take out with `[…]`.",
                      f"It's one entry of `{loop}`. Look at that list: what is really in it?" if loop else "Is it another name that you need here?")

    def loop_over(self, n) -> str:
        """The list that a name of a loop comes from: for bet in bets → bets"""
        if not isinstance(n, ast.Name):
            return ""
        s = self.stmt
        while s is not None:
            if isinstance(s, ast.For) and any(isinstance(x, ast.Name) and x.id == n.id for x in ast.walk(s.target)):
                return self.src(s.iter)
            s = self.up.get(s)
        return ""

    def index_type(self, box_type: str, t: str) -> Advice:
        n = self.node
        box, inside = (n.value, n.slice) if isinstance(n, ast.Subscript) else (None, None)
        name, key = self.src(box) if box is not None else "", self.src(inside) if inside is not None else ""
        if box_type == "string":
            loop = self.loop_over(box)
            if loop:
                return Advice(f"`{name}` is a text: one entry of `{loop}`. A text has letters, but no `[{key}]`.", f"If `{loop}` is a dictionary, the loop only gives you its keys. `.values()` gives you the values, and `.items()` both: `for key, value in {loop}.items():`.")
            return Advice(f"{self.show(box, 'This')} is a text. A text has letters with numbers from 0, but no `[{key or '…'}]`.", "Is it the text of a JSON file? Then turn it into a dictionary first: `json.loads(…)`. If not, you need another name here.")
        if t == "str":
            s, item = self.stmt, ""
            while s is not None:
                if isinstance(s, ast.For) and self.src(s.iter) == name and isinstance(s.target, ast.Name):
                    item = s.target.id
                s = self.up.get(s)
            if item:
                return Advice(f"`{name}` is the whole list, and a list only knows places: 0, 1, 2 and so on.", f"In the loop, one entry is called `{item}`. Write `{item}[{key}]`.")
            return Advice(f"{self.show(box, 'This')} is {_word(box_type)}, and it only knows places: 0, 1, 2 and so on.", f"Take one entry out first, and then its {_tick(key)}: `{name or 'x'}[0][{key}]`. For all of them, you need a loop.")
        if t == "float":
            return Advice(f"{_tick(key) if key else 'The number in the brackets'} has decimals, but the places of a list are whole numbers.", self._no_decimals(inside))
        if t == "tuple":
            return Advice("There's a comma in the square brackets, so Python looks for two things at once.", f"Take one step after the other: `{name or 'x'}[0][1]`.")
        if t == "NoneType":
            return self.nothing(inside, "it isn't a place in a list")
        return Advice(f"The places of a {box_type} are whole numbers, and {self.show(inside)} is {_word(t)}.", "In a loop `for bet in bets:`, `bet` is already the entry itself, not its number." if t == "dict" else "")

    # ------------------------------------------------------------ KeyError and IndexError
    def key(self, k: str) -> Advice:
        n = self.node if isinstance(self.node, ast.Subscript) else None
        box, name = (n.value, self.src(n.value)) if n is not None else (None, "")
        k = f'"{k[1:-1]}"' if re.fullmatch(r"'[^'\"]*'", k) else k
        if k == "Ellipsis":
            return self.dots()
        if n is not None and isinstance(n.slice, ast.Tuple) and len(n.slice.elts) == 1:
            return Advice("There's a comma after the key, and that makes something else out of it.", f"Delete the comma: `{name or 'x'}[{self.src(n.slice.elts[0])}]`.")
        if k.startswith("slice(") and n is not None:
            return Advice(f"`{name or 'This'}` is a dictionary, so its entries have no places, and `:` can't take out a part of it.", f"Its values as a list are `list({name or 'x'}.values())`.")
        if name.endswith("environ"):
            return Advice(f"There's no setting `{k.strip(chr(34))}`.", "Is it in your `.env`, and does the script read that file first?")
        v = self.value(box) if box is not None else None
        keys = v["keys"] if v and v["keys"] is not None else None
        what = f"{self.show(box, 'This dictionary')} has no key {_tick(k)}."
        what = what[0].upper() + what[1:]
        near = [x for x in keys or [] if x.lower() == k.lower()] or difflib.get_close_matches(k, keys or [], 1, 0.75)
        if near:
            return Advice(what, f"Do you mean {_tick(near[0])}?" + (" Capital letters count." if near[0].lower() == k.lower() else ""))
        inside, s = (self.src(n.slice) if n is not None else ""), self.stmt
        if n is not None and inside:
            again = isinstance(s, ast.AugAssign) and s.target is n
            if again or isinstance(s, ast.Assign) and any(ast.dump(t) == ast.dump(ast.Subscript(n.value, n.slice, ast.Store())) for t in s.targets):
                more = f" {type(s.op).__name__ == 'Add' and '+' or '…'} {self.src(s.value) or '…'}" if again else " + …"
                return Advice(f"{what} The first time, there's nothing yet that you could add to.", f"Start with 0 if it isn't there: `{name}[{inside}] = {name}.get({inside}, 0){more}`.")
            parent = self.up.get(n)
            if isinstance(parent, ast.Attribute) and parent.attr in ("append", "add", "extend"):
                return Advice(f"{what} The first time, there's no list yet that you could add to.", f"Make an empty one if it isn't there: `{name}.setdefault({inside}, []).append(…)`.")
        have = "" if keys is None else " It's empty." if not keys else " It has " + (", ".join(_tick(x) for x in keys[:6]) + " and more." if len(keys) > 6 else _list([x.replace("`", "'") for x in keys]) + ".")
        return Advice(what + have, f"Can it be missing in the data? Then ask first: `if {inside or 'key'} in {name or 'x'}:`. Or say what it counts as when it's not there: `{name or 'x'}.get({inside or 'key'}, …)`.")

    def index(self, *_) -> Advice:
        n = self.node if isinstance(self.node, ast.Subscript) else None
        if "pop" in self.msg:
            return Advice("The list is empty, so there's nothing to take out.", "Ask first: `if x:` means \"if there's something in it\".")
        if n is None:
            return Advice("The list is shorter than you think.", "Python counts from 0, so the last place is the length minus 1.")
        name, inside, v = self.src(n.value) or "x", self.src(n.slice), self.value(n.value)
        if "assignment" in self.msg:
            return Advice(f"This place doesn't exist in `{name}` yet, and a list doesn't grow by itself.", f"`{name}.append(…)` puts something at its end.")
        if v and v["n"] == 0:
            return Advice(f"`{name}` is empty, so there's nothing at any place.", f"Look at the lines that fill it. If it can be empty, ask first: `if {name}:`.")
        have = f"`{name}` has {_entries(v['n'])}. Python counts from 0, so the last one is `{name}[{v['n'] - 1}]`." if v and v["n"] else f"`{name}` has no place `{inside or '…'}`. Python counts from 0, so the last place is the length minus 1."
        if isinstance(n.slice, ast.BinOp) and isinstance(n.slice.op, ast.Add) and isinstance(n.slice.right, ast.Constant) and self.loop_over(n.slice.left):
            return Advice(have, f"In the last round, `{inside}` is too far. Stop earlier, for example with `range(len({name}) - {self.src(n.slice.right)})`.")
        return Advice(have, f"The last one is always `{name}[-1]`. And if you want all of them, `for entry in {name}:` never goes too far.")

    # ------------------------------------------------------------ AttributeError
    def attribute(self, t: str, a: str) -> Advice:
        n = self.node if isinstance(self.node, ast.Attribute) else self.node.func if isinstance(self.node, ast.Call) and isinstance(self.node.func, ast.Attribute) else None
        box = n.value if n is not None else None
        name = self.src(box) if box is not None else ""
        called = n is not None and isinstance(self.up.get(n), ast.Call) and self.up[n].func is n
        args = ", ".join(self.src(x) or "…" for x in self.up[n].args) if called else ""
        said = re.search(r"Did you mean: '(\w+)'", self.msg)
        near = [said.group(1)] if said else difflib.get_close_matches(a.lower(), [x for x in dir(getattr(builtins, t, None)) if x[0] != "_"], 1, 0.7) if hasattr(builtins, t) else []
        if t == "NoneType":
            return self.nothing(box, f"it has no `.{a}`")
        this = f"{self.show(box, 'This')} is {_word(t)}"
        if a in ("length", "size", "count", "len") and t in ("list", "str", "dict", "tuple", "set"):
            return Advice(f"{this}, and it has no `.{a}`.", f"Its length is `len({name or 'x'})`.")
        if (t, a) in METHODS:
            return Advice(f"{this}, and it has no `.{a}()`.", f"In Python, it's called `.{METHODS[t, a]}({args or '…'})`." if t != "str" else f"In Python, it's called `.{METHODS[t, a]}()`.")
        if a in ("sum", "min", "max", "sorted") and t in ("list", "tuple"):
            return Advice(f"{this}, and it has no `.{a}()`.", f"Write `{a}({name or 'x'})`.")
        if t == "dict":
            v = self.value(box) if box is not None else None
            if not called or v and f'"{a}"' in (v["keys"] or []):
                return Advice(f"{this}. You get its values with square brackets, not with a point.", f"Write `{name or 'x'}[\"{a}\"]`.")
            if a == "append":
                return Advice(f"{this}, and only a list has `.append()`.", f"A dictionary gets a new entry like this: `{name or 'x'}[key] = {args or 'value'}`.")
        if t == "list" and a in ("items", "keys", "values", "get"):
            return Advice(f"{this}, and only a dictionary has `.{a}()`.", f"In a list of dictionaries, take one entry first: `for x in {name or 'x'}:`, and then `x.{a}({args})`.")
        if a == "append":
            return Advice(f"{this}, and only a list has `.append()`.", f"Look at the line that gives {self.show(box, 'it')} its value. An empty list is `[]`.")
        if t in NUMBERS and a in dir(str):
            return Advice(f"{this}, and `.{a}()` only works with a text.", f"Leave it out, or turn the number into a text first: `str({name or 'x'})`.")
        if t == "str" and a in ("strftime", "date", "year", "month", "day", "isoformat", "hour", "timestamp"):
            return Advice(f"{this} that only looks like a date.", f"Turn it into a real one first: `datetime.fromisoformat({name or 'x'})`.")
        if near:
            return Advice(f"{this}, and it has no `.{a}`.", f"Do you mean `.{near[0]}`?")
        return Advice(f"{this}, and it has no `.{a}`.", "Is it really the value that you think? If yes, look for another way to do it.")

    def near(self, m: str, a: str) -> str:
        """The name in this toolbox that's almost the same. Python only suggests some of them."""
        said = re.search(r"Did you mean: '([\w.]+)'", self.msg)
        names = {x.lower(): x for x in dir(sys.modules.get(m)) if x[0] != "_"} if m in sys.modules else {}
        return said.group(1).rpartition(".")[2] if said else next((names[x] for x in difflib.get_close_matches(a.lower(), names, 1, 0.75)), "")

    def module(self, m: str, a: str) -> Advice:
        near = self.near(m, a)
        if m in ("datetime", "datetime.datetime") and a in ("now", "fromisoformat", "strptime", "utcnow", "today", "datetime", "timedelta", "timezone", "date"):
            return Advice(f"There are two things with the name `datetime`: the toolbox, and the date in it. Here, you have the {'date' if m != 'datetime' else 'toolbox'}.",
                          f"Take out what you need at the top: `from datetime import datetime{', ' + a if a in ('timedelta', 'timezone', 'date') else ''}`. Then write `{a if a in ('timedelta', 'timezone', 'date') else 'datetime' if a == 'datetime' else 'datetime.' + a}(…)`.")
        return Advice(f"The toolbox `{m}` has no `{a}`.", f"Do you mean `{near}`?" + (" Capital letters count." if near.lower() == a.lower() else "") if near else "Is there a typing mistake? If not, it may have another name in this version.")

    # ------------------------------------------------------------ values that Python can't turn into something else
    def no_int(self, text: str) -> Advice:
        inside = text[1:-1]
        if not inside.strip():
            return Advice("This text is empty, so there's no number in it.", "Say what should happen then, for example `int(x) if x else 0`.")
        if re.fullmatch(r"\s*-?\d+\.\d+\s*", inside):
            return Advice(f"{_tick(chr(34) + inside + chr(34))} has decimals, and `int()` only reads whole numbers.", "Use `float()`.")
        return Advice(f"{_tick(chr(34) + inside + chr(34))} isn't a whole number.", self._clean(inside))

    def no_float(self, text: str) -> Advice:
        inside = text[1:-1]
        if not inside.strip():
            return Advice("This text is empty, so there's no number in it.", "Say what should happen then, for example `float(x) if x else 0`.")
        if re.fullmatch(r"\s*-?\d+,\d+\s*", inside):
            return Advice(f"{_tick(chr(34) + inside + chr(34))} has a comma. Python writes decimals with a point.", "Change it first: `float(x.replace(\",\", \".\"))`.")
        return Advice(f"{_tick(chr(34) + inside + chr(34))} isn't a number.", self._clean(inside))

    def no_decimal(self, *_) -> Advice:
        """Decimal("7,55"). The message doesn't say which text it was, so look at the values."""
        call = self.node if isinstance(self.node, ast.Call) else None
        text = call.args[0] if call is not None and call.args else None
        v = self.value(text) if text is not None else None
        look = v["look"] if v else ast.unparse(text) if isinstance(text, ast.Constant) else ""
        name = self.src(text) or "x"
        if look and look[1:-1].strip():
            comma = re.fullmatch(r"\s*-?\d+,\d+\s*", look[1:-1])
            if comma and isinstance(text, ast.Constant):
                return Advice(f"{_tick(look)} has a comma. Python writes decimals with a point.", f"Write `Decimal(\"{look[1:-1].strip().replace(',', '.')}\")`.")
            return Advice(f"{_tick(look)} " + ("has a comma. Python writes decimals with a point." if comma else "isn't a number."),
                          f"Change it first: `Decimal({name}.replace(\",\", \".\"))`." if comma else self._clean(look[1:-1]))
        if look:
            return Advice("This text is empty, so there's no number in it.", f"Say what should happen then, for example `Decimal({name} or 0)`.")
        return Advice(f"`Decimal` can't read {self.show(text, 'this text')} as a number.", f"Look at it with `print({name})`. Is there a comma? Then write `Decimal({name}.replace(\",\", \".\"))`. Or is it empty?")

    @staticmethod
    def _clean(text: str) -> str:
        if re.search(r"\d", text) and re.search(r"[€$£% ]|[A-Z]{3}|,", text):
            return "Take out everything that isn't a digit first, for example with `.replace(\"€\", \"\")`."
        return "Is it the right column? In real data, there's sometimes a word where a number should be. Then you must decide what to do with it."

    def unpack(self, *_) -> Advice:
        want = re.search(r"expected (?:at least )?(\d+)", self.msg)
        got = re.search(r"got (\d+)", self.msg)
        s, loop = self.stmt, self.loop()
        names = loop.target if loop else s.targets[0] if isinstance(s, ast.Assign) else None
        n = want.group(1) if want else str(len(names.elts)) if isinstance(names, ast.Tuple) else "several"
        source = loop.iter if loop else s.value if isinstance(s, ast.Assign) else None
        got = got.group(1) if got else ""
        there = "there are more values" if "too many" in self.msg else "there's nothing" if got == "0" else "there's only one value" if got == "1" else f"there are only {got} values" if got else "there are fewer values"
        what = f"{'After `for`' if loop else 'On the left'}, {'there is one name' if n == '1' else f'there are {n} names'}, but {there} for {'it' if n == '1' else 'them'}."
        if loop is not None and isinstance(names, ast.Tuple) and self.src(source):
            box = self.src(source)
            v = self.value(source)
            if v and v["type"] == "dict" or not v and "too many" in self.msg and not isinstance(source, ast.Call):
                return Advice(what + (" A dictionary only gives its keys to a loop." if v else ""), f"`.items()` gives both parts of every entry: `for {self.src(names)} in {box}.items():`." + ("" if v else f" Is `{box}` a list? Then use one name for the entry."))
            return Advice(what, f"One entry of `{box}` has another number of parts. Use one name for it, look at it with `print`, and take out what you need. If you want to count the rounds, write `for {self.src(names)} in enumerate({box}):`.")
        return Advice(what, "Look at the value on the right with `print`: how many parts does it really have?")

    def loop(self):
        """The `for` that shares out its entries to names here: the statement, or the one inside of brackets."""
        if isinstance(self.stmt, (ast.For, ast.AsyncFor)):
            return self.stmt
        return next((c for c in ast.walk(self.stmt) if isinstance(c, ast.comprehension) and any(x is self.node for x in ast.walk(c.target))), None)

    def no_unpack(self, t: str) -> Advice:
        s, loop = self.stmt, self.loop()
        if t == "NoneType":
            return self.nothing(s.value if isinstance(s, ast.Assign) and not loop else None, "there's nothing that you could share out")
        if loop:
            box = self.src(loop.iter) or "x"
            return Advice(f"One entry of `{box}` is {_word(t)}, so it can't fill several names.", f"Use one name in the loop. If you want to count the rounds, write `for {self.src(loop.target)} in enumerate({box})`.")
        return Advice(f"On the left, there are several names, but on the right, there's only {_word(t)}.", "Use one name, or give back as many values as there are names.")

    def format(self, _sign: str, t: str) -> Advice:
        n = self.node
        inner = n.value if isinstance(n, ast.FormattedValue) else None
        if inner is None and isinstance(n, ast.JoinedStr):
            inner = next((v.value for v in n.values if isinstance(v, ast.FormattedValue) and v.format_spec is not None and (self.type(v.value) in ("", t))), None)
        name = self.src(inner) if inner is not None else ""
        if t == "NoneType":
            return self.nothing(inner, "it has no decimals")
        if t == "ellipsis":
            return self.dots()
        if t == "str":
            return Advice(f"{self.show(inner, 'This value')} is a text. Only a number can have decimals, like in `:.2f`.", f"Turn it into a number first: `{{float({name or 'x'}):.2f}}`. Better: do it at the place where it gets its value.")
        if t in ("method", "function") and (late := self.not_called(inner)) is not None:
            return late
        v = self.source_of(inner) if inner is not None else None
        if t == "tuple" and isinstance(v, ast.Tuple):
            return Advice(f"{self.show(inner)} is {_word(t)}: in line {v.lineno}, a comma makes several values out of it.", "Write decimals with a point: `12.50`.")
        return Advice(f"{self.show(inner, 'This value')} is {_word(t)}, and `:.2f` only works with one number.", "Take the number out of it first.")

    def no_json_text(self, *_) -> Advice:
        if "char 0)" in self.msg and ".gz" in self.code and "gzip" not in self.code:
            return self.letters("0x8b", "1")
        if "char 0)" in self.msg:
            return Advice("This text isn't JSON. It's empty, or something else stands at its start.", "Look at it with `print`. A page with an error message often comes back instead of the data.")
        if "double quotes" in self.msg:
            return Advice("This text isn't correct JSON.", "JSON only knows double quotes: `{\"player\": \"anna\"}`. And after the last entry, there's no comma.")
        return Advice("This text isn't correct JSON.", "Look at the place that Python names, for example with `print(text[:200])`. Is something missing there, or is the text cut off?")

    def date(self, *_) -> Advice:
        return Advice("The text and the pattern for the date don't look the same.", "Compare them sign by sign: `%Y` is the year with four digits, `%m` the month, `%d` the day, `%H:%M:%S` the time.")

    def iso(self, text: str) -> Advice:
        return Advice(f"Python can't read {_tick(text)} as a date.", "It must look like `2026-12-31` or `2026-12-31 18:30:00`. For everything else, there's `datetime.strptime(text, pattern)`.")

    def empty(self, f: str = "") -> Advice:
        n = self.node
        if not f:
            return Advice("There's nothing in this list, so there's nothing to choose from.", "Look at the lines that fill it.")
        if isinstance(n, ast.Call):
            f = self.src(n.func) or f
        return Advice(f"There's nothing in this list, so it has no `{f}()`.", f"Say what should come out then, for example `{f}(…, default=0)`. Or ask first if there's something in it.")

    def not_there(self, *_) -> Advice:
        return Advice("This value isn't in the list, so Python can't remove or find it.", "Ask first: `if x in …:`.")

    # ------------------------------------------------------------ functions
    def own(self, f: str) -> bool:
        return any(isinstance(n, ast.FunctionDef) and n.name == f for n in ast.walk(self.tree))

    def missing(self, f: str, names: str) -> Advice:
        names, f = re.findall(r"'(\w+)'", names), f.rpartition(".")[2]
        return Advice(f"`{f}()` needs {'one more value' if len(names) == 1 else f'{len(names)} more values'}: {_list(names)}.",
                      f"Write {'it' if len(names) == 1 else 'them'} in the round brackets" + (f", in the same order as after `def {f}`." if self.own(f) else "."))

    def too_many(self, f: str, takes: str, got: str) -> Advice:
        if re.search(r"(?<!<locals>)\.\w+$", f) and "positional" in self.msg:            # in a class, Python also counts `self`
            takes, got = re.sub(r"\d+", lambda m: str(int(m.group()) - 1), takes), str(int(got) - 1)
        f = f.rpartition(".")[2].strip("<>")
        few = int(got) < int({"one": 1, "no": 0}.get(takes, re.findall(r"\w+", takes)[-1 if "from" not in takes else 1]))
        takes = {"0": "no value", "1": "one value", "one": "one value", "no": "no value"}.get(takes, takes.replace("from ", "") + " values")
        if f in ("append", "add") and not few:
            return Advice(f"`.{f}()` takes one value, but here it gets {got}.", f"If they belong together, put brackets around them: `.{f}((a, b))`. If not, write one `.{f}()` for each of them.")
        if f == "lambda":
            return Advice(f"This `lambda` takes {takes}, but here it gets {got}.", "Between `lambda` and the `:`, there's one name for every value: `lambda bet: …`.")
        if few:
            return Advice(f"`{f}()` needs {takes}, but here it {f'only gets {got}' if int(got) else 'gets nothing'}.", "Write what's missing in the round brackets.")
        return Advice(f"`{f}()` takes {takes}, but here it gets {got}.", "Compare the round brackets here with the ones after `def`. Is a name missing there, or is a comma too many here?" if self.own(f) else "Is there a comma too many?")

    def weights(self, *_) -> Advice:
        return Advice("The two lists aren't equally long.", "Every value needs exactly one weight. Count both lists.")

    def keyword(self, f: str, name: str) -> Advice:
        said = re.search(r"Did you mean '(\w+)'", self.msg)
        return Advice(f"`{f}()` has nothing with the name `{name}`.", f"Do you mean `{said.group(1)}`?" if said else "Look up the names that it takes, or give it the value without a name.")

    def changes(self, t: str) -> Advice:
        n = self.stmt.targets[0] if isinstance(self.stmt, ast.Assign) else self.stmt.target if isinstance(self.stmt, ast.AugAssign) else None
        box = n.value if isinstance(n, ast.Subscript) else None
        if t == "NoneType":
            return self.nothing(box, "you can't put anything into it")
        if t in NUMBERS:
            return Advice(f"{self.show(box, 'This')} is {_word(t)}, and it has no parts that you could change.", "Is it another name that you need here?")
        return Advice(f"{self.show(box, 'This')} is {_word(t)}, and nobody can change a part of it.", "Make a new text: `.replace(old, new)`." if t == "str" else "If you want to change it, make it a list, with square brackets." if t == "tuple" else "Is it really the value that you think?")

    def unhashable(self, t: str) -> Advice:
        n = self.node
        k = n.slice if isinstance(n, ast.Subscript) else n.args[0] if isinstance(n, ast.Call) and n.args else n.left if isinstance(n, ast.Compare) else None
        name = self.src(k) if k is not None and self.type(k) == t else ""
        entry = isinstance(n, ast.Call) and self.src(n.func) in ("set", "frozenset", "dict", "Counter")
        name, k = ("", None) if entry else (name, k)
        what = f"{_tick(name) if name else 'One of the entries' if entry else 'This'} is {_word(t)}, and it can't be the key of a dictionary or an entry of a set. Only things that never change can."
        if t == "dict":
            keys = (self.value(k) or {}).get("keys") if name else None
            return Advice(what, f"Take one value out of it, for example `{name}[{keys[0]}]`." if keys else "Take one value out of it, for example its id.")
        return Advice(what, f"Make a tuple out of it: `tuple({name or 'x'})`." if t in ("list", "set") else "")

    def no_length(self, t: str) -> Advice:
        box = self.node.args[0] if isinstance(self.node, ast.Call) and self.node.args else None
        if t == "NoneType":
            return self.nothing(box, "it has no length")
        if t == "generator":
            return Advice(f"{self.show(box, 'This')} is a generator: it gives back one value after the other, so nobody knows yet how many will come.",
                          f"Count in the loop: `number = number + 1`. If it's only a few values, `len(list({self.src(box) or 'x'}))` works, too. But a list keeps all of them in the memory.")
        return Advice(f"{self.show(box, 'This')} is {_word(t)}, and it has no length.", f"Turn it into a list first: `len(list({self.src(box) or 'x'}))`." if t in ("map", "filter", "zip") else
                      f"`len()` counts the entries of a list, or the letters of a text: `len(str({self.src(box) or 'x'}))`." if t in NUMBERS else "")

    def not_iterable(self, t: str) -> Advice:
        n, s = self.node, self.stmt
        box = s.iter if isinstance(s, ast.For) and (n is s or n is s.iter) else n.comparators[-1] if isinstance(n, ast.Compare) else n.args[0] if isinstance(n, ast.Call) and n.args else n
        if t == "NoneType":
            return self.nothing(box, "there's nothing inside" if isinstance(n, ast.Compare) else "you can't go through it")
        if t in ("function", "builtin_function_or_method", "method"):
            return Advice(f"{self.show(box, 'This')} is a function, and it hasn't done its work yet.", f"Write its round brackets: `{self.src(box) or 'f'}()`.")
        if t in NUMBERS and (isinstance(s, ast.For) and box is s.iter or isinstance(self.up.get(box), ast.comprehension)):
            return Advice(f"{self.show(box, 'This')} is {_word(t)}, and a loop needs something with many entries.", f"To count, write `range({self.src(box) or 'n'})`.")
        if t in NUMBERS and isinstance(n, ast.Compare):
            return Advice(f"{self.show(box, 'This')} is {_word(t)}, so nothing can be inside of it.", "`in` looks into a list, a text or a dictionary. For two numbers, use `==`.")
        return Advice(f"{self.show(box, 'This')} is {_word(t)}, and here, Python needs something with many entries, like a list.", "One value alone needs square brackets: `[x]`." if t in NUMBERS else "")

    @staticmethod
    def _no_decimals(n) -> str:
        divides = n is not None and any(isinstance(x, ast.Div) for x in ast.walk(n))
        return "`/` always gives a number with decimals. `//` divides without them." if divides else "Leave the decimals out: `int(…)`."

    def slice(self, *_) -> Advice:
        n = self.node.slice if isinstance(self.node, ast.Subscript) else None
        parts = [x for x in (n.lower, n.upper, n.step) if x is not None] if isinstance(n, ast.Slice) else []
        box = next((x for x in parts if self.type(x) not in ("", "int", "NoneType") or any(isinstance(y, ast.Div) for y in ast.walk(x))), parts[0] if len(parts) == 1 else None)
        return Advice(f"On both sides of the `:`, there must be whole numbers{f', and {_tick(self.src(box))} is {_word(self.type(box)) if self.type(box) not in ("", "float") else "a number with decimals"}' if box is not None and self.src(box) else ''}.",
                      f"Turn it into one: `int({self.src(box)})`." if self.type(box) == "str" else self._no_decimals(box) if box is not None and self.type(box) in ("", "float") else "Look at both values.")

    def whole_number(self, t: str) -> Advice:
        args = self.node.args if isinstance(self.node, ast.Call) else []
        box = next((a for a in args if self.type(a) == t), args[0] if len(args) == 1 else None)
        name, loop = self.src(box) if box is not None else "", isinstance(self.node, ast.Call) and self.src(self.node.func) == "range"
        if t == "NoneType":
            return self.nothing(box, "Python needs a whole number here")
        what = f"{self.show(box, 'This')} is {_word(t)}, but here, Python needs a whole number."
        if t == "float":
            return Advice(what.replace("a number,", "a number with decimals,"), self._no_decimals(box))
        if t == "str":
            return Advice(what, f"Turn it into one: `int({name or 'x'})`.")
        return Advice(what, f"To go through its entries, you don't need `range`: `for entry in {name or 'x'}:`." if loop and t in ("list", "tuple", "dict", "set") else "")

    def real_number(self, t: str) -> Advice:
        if isinstance(self.node, ast.UnaryOp):
            return Advice(f"{self.show(self.node.operand, 'This')} is {_word(t)}, and a sign directly before it only works with a number.", "Is there one sign too many?")
        box = self.node.args[0] if isinstance(self.node, ast.Call) and self.node.args else None
        if t == "NoneType":
            return self.nothing(box, "there's no number in it")
        what = f"{self.show(box, 'This')} is {_word(t)}, but this function needs a number."
        return Advice(what, f"Turn it into one first: `float({self.src(box) or 'x'})`." if t == "str" else "Take one value out of it first." if t in ("list", "dict", "tuple") else "")

    def join(self, t: str) -> Advice:
        return Advice(f"`.join()` can only join texts, and one entry is {_word(t)}.", "Turn every entry into a text: `\", \".join(str(x) for x in …)`.")

    def no_json(self, t: str) -> Advice:
        return Advice(f"JSON has no {'dates' if t in ('datetime', 'date') else f'`{t}`'}.", "Turn it into a text first: `.isoformat()`. Or let JSON do it for everything that it doesn't know: `json.dumps(…, default=str)`." if t in ("datetime", "date") else
                      "Turn it into a list or a text first." if t == "set" else "Let JSON turn it into a text: `json.dumps(…, default=str)`.")

    # ------------------------------------------------------------ the rest
    def zero(self, *_) -> Advice:
        left, right = self.sides()
        a, b = self.src(left, 30) if left is not None else "", self.src(right, 30) if right is not None else ""
        return Advice(f"{_tick(b) if b else 'The number below'} is 0 here, and nobody can divide by 0.", f"Say what should come out then, for example `{a or 'a'} / {b or 'b'} if {b or 'b'} else 0`." if re.fullmatch(r"[\w.\[\]\"'()]*", b) else "Ask first if it's 0, and say what should come out then.")

    def itself(self, *_) -> Advice:
        f = self.function()
        calls = lambda n: any(isinstance(x, ast.Call) and self.src(x.func).rpartition(".")[2] == f.name for x in ast.walk(n))       # noqa: E731
        ends = f and any(isinstance(r, ast.Return) and not calls(r) for r in ast.walk(f)) and calls(f)
        return Advice(f"{f'`{f.name}` calls' if f else 'This function calls'} itself again and again. After about 1,000 times, Python stops it.",
                      "There's a `return` without another call. Do the values ever come there? If they do, it's only too far for Python, and a loop is better." if ends else
                      "It needs a case that gives back a result without calling itself.")

    def no_module(self, m: str) -> Advice:
        name = m.split(".")[0]
        near = difflib.get_close_matches(name, [*sys.stdlib_module_names, *LIBRARIES], 1, 0.75)
        if near and near[0] != name:
            return Advice(f"Python can't find a toolbox with the name `{m}`.", f"Do you mean `{near[0]}`?")
        advice = not_installed(name)
        return Advice(advice.what, advice.fix + " If you use a virtual environment of another project, the game's Python doesn't see it.")

    def no_import(self, a: str, m: str) -> Advice:
        near = self.near(m, a)
        return Advice(f"The toolbox `{m}` has no `{a}`.", f"Do you mean `{near}`?" + (" Capital letters count." if near.lower() == a.lower() else "") if near else "Is there a typing mistake? Capital letters count, too.")

    def no_file(self, path: str) -> Advice:
        if self.practice:
            return Advice(f"There's no file {_tick(path)}. This exercise runs in an empty folder.", "Work with the values that the function gets in its round brackets.")
        return Advice(f"There's no file {_tick(path)}.", "Python looks from the folder where you start the script, and that's the project folder. So the path starts there, like `practice/bets.csv`.")

    def next(self, *_) -> Advice:
        return Advice("`next()` looked for something, and there was nothing (left).", "Say what should come out then: `next(…, None)`.")

    def letters(self, byte: str = "", place: str = "") -> Advice:
        if (byte, place) == ("0x8b", "1"):          # every gzip file starts with 1f 8b
            return Advice("This file is packed with gzip, so there's no text in it that Python can read directly.", "Write `import gzip` at the top, and open it with `gzip.open(…, \"rt\", encoding=\"utf-8\")`.")
        return Advice("The file has letters that Python can't read in the usual way of Windows.", "Say how it's written: `open(…, encoding=\"utf-8\")`.")

    def memory(self, *_) -> Advice:
        return Advice("Python wanted more memory than there is.", "Something keeps too much at once, like a list, `.read()` or `sorted(…)`. Go through the data piece by piece, and keep only what you need, for example a number for each group.")

    def not_packed(self, *_) -> Advice:
        return Advice("This file isn't packed with gzip, although the script opens it like that.", "Is it already unpacked? Then a normal `open(…)` can read it. If not, the file is something else, or it's damaged.")

    def half_packed(self, *_) -> Advice:
        return Advice("The packed file stops in the middle.", "Somebody stopped the program that wrote it, or the download. Get the file again.")

    def bytes_text(self, *_) -> Advice:
        return Advice("One side here is a text, and the other one is **bytes**, like `b\"anna\"`. Python doesn't mix them.",
                      "Look at how the file is open: `gzip.open(path)` and `open(path, \"rb\")` read bytes. With `\"rt\"` and `encoding=\"utf-8\"`, you get text.")

    def raised(self) -> Advice | None:
        if isinstance(self.stmt, ast.Raise):
            return self.your_job() or Advice("Your own code stops here: that's what `raise` does.", "Look at the `if` above it. Is the data wrong, or the question?")
        if isinstance(self.stmt, ast.Assert):
            return Advice("Your own code stops here: what stands after `assert` isn't true.", "Look at the values. Is the data wrong, or the question?")
        return None


T = r"'?([\w.]+?)'?"
STOPPED = [(re.compile(rule, re.S), call) for rule, call in [
    (r"^NameError: name '(\w+)' is not defined", "name"),
    (r"^UnboundLocalError: .*?variable '(\w+)'", "local"),
    (r"^NameError: .*?free variable '(\w+)'", "local"),
    (r"^TypeError: unsupported operand type\(s\) for (\S+)(?: or pow\(\)| or divmod\(\))?: '([\w.]+)' and '([\w.]+)'", "two"),
    (r"^TypeError: '(\S+)' not supported between instances of '([\w.]+)' and '([\w.]+)'", "two"),
    (r"^TypeError: can only concatenate (\w+) \(not \"([\w.]+)\"\) to ", "join_text"),
    (r"^TypeError: can't multiply sequence by non-int of type '([\w.]+)'", "repeat"),
    (r"^TypeError: '([\w.]+)' object is not callable", "not_callable"),
    (r"^TypeError: '([\w.]+)' object is not subscriptable", "not_subscriptable"),
    (r"^TypeError: (list|tuple|string|str) indices must be integers(?: or slices)?,? ?(?:not '?([\w.]+)'?)?", "index_type"),
    (r"^TypeError: '([\w.]+)' object does not support item assignment", "changes"),
    (r"^TypeError: .*?unhashable type: '([\w.]+)'", "unhashable"),
    (r"^TypeError: object of type '([\w.]+)' has no len", "no_length"),
    (r"^TypeError: cannot unpack non-iterable ([\w.]+) object", "no_unpack"),
    (r"^TypeError: '([\w.]+)' object is not (?:iterable|reversible|an iterator)", "not_iterable"),
    (r"^TypeError: argument of type '([\w.]+)' is not (?:iterable|a container)", "not_iterable"),
    (r"^TypeError: ([\w.<>]+)\(\) missing \d+ required (?:positional|keyword-only) arguments?: (.*)", "missing"),
    (r"^TypeError: ([\w.<>]+)\(\) takes ((?:from )?\d+(?: to \d+)?) positional arguments? but (\d+) ", "too_many"),
    (r"^TypeError: ([\w.<>]+)\(\) takes (?:exactly |at most |at least )?(one|no|\d+) arguments? \((\d+) given\)", "too_many"),
    (r"^TypeError: ([\w.<>]+) expected (?:exactly |at most |at least )?(\d+) arguments?, got (\d+)", "too_many"),
    (r"^ValueError: The number of weights does not match", "weights"),
    (r"^TypeError: ([\w.<>]+)\(\) got an unexpected keyword argument '(\w+)'", "keyword"),
    (r"^TypeError: (unsupported format string) passed to ([\w.]+)\.__format__", "format"),
    (r"^ValueError: Unknown format code '(.)' for object of type '([\w.]+)'", "format"),
    (r"^TypeError: (?:type (\w+) doesn't define __round__ method|must be real number, not (\w+)|(?:int|float)\(\) argument must be .*?, not '(\w+)'|bad operand type for (?:abs\(\)|unary .): '(\w+)')", "real_number"),
    (r"^TypeError: slice indices must be integers", "slice"),
    (r"^TypeError: ([\w.]+)\(\) missing required argument (.*?)(?: \(pos \d+\))?$", "missing"),
    (r"^TypeError: '([\w.]+)' object cannot be interpreted as an integer", "whole_number"),
    (r"^TypeError: sequence item \d+: expected str instance, (\w+) found", "join"),
    (r"^TypeError: Object of type (\w+) is not JSON serializable", "no_json"),
    (r"^KeyError: (.+)$", "key"),
    (r"^IndexError: ", "index"),
    (r"^AttributeError: (?:partially initialized )?module '([\w.]+)' has no attribute '(\w+)'", "module"),
    (r"^AttributeError: type object '([\w.]+)' has no attribute '(\w+)'", "module"),
    (r"^AttributeError: '([\w.]+)' object has no attribute '(\w+)'", "attribute"),
    (r"^ValueError: invalid literal for int\(\) with base 10: (.*)$", "no_int"),
    (r"^ValueError: could not convert string to float: (.*)$", "no_float"),
    (r"^(?:decimal\.)?InvalidOperation: \[<class 'decimal\.ConversionSyntax'>\]", "no_decimal"),
    (r"^ValueError: (?:too many|not enough) values to unpack", "unpack"),
    (r"^(?:json\.decoder\.)?JSONDecodeError: ", "no_json_text"),
    (r"^ValueError: time data .* does not match format|^ValueError: unconverted data remains", "date"),
    (r"^ValueError: Invalid isoformat string: '(.*)'", "iso"),
    (r"^ValueError: (?:(max|min)\(\) (?:iterable argument|arg) is (?:empty|an empty sequence))|^IndexError: Cannot choose from an empty", "empty"),
    (r"^ValueError: (?:list\.remove\(x\): x not in list|.* is not in list|substring not found)", "not_there"),
    (r"^ZeroDivisionError: ", "zero"),
    (r"^RecursionError: ", "itself"),
    (r"^ModuleNotFoundError: No module named '([\w.]+)'", "no_module"),
    (r"^ImportError: cannot import name '(\w+)' from '([\w.]+)'", "no_import"),
    (r"^FileNotFoundError: .*?: '(.*)'", "no_file"),
    (r"^StopIteration", "next"),
    (r"^UnicodeDecodeError: (?:'utf-8' codec can't decode byte (0x8b) in position (1):)?", "letters"),
    (r"^MemoryError", "memory"),
    (r"^(?:gzip\.)?BadGzipFile: ", "not_packed"),
    (r"^EOFError: Compressed file ended", "half_packed"),
    (r"^TypeError: (?:a bytes-like object is required, not 'str'|write\(\) argument must be str, not bytes)|^TypeError: .*?can't concat str to bytes", "bytes_text"),
]]


# The explanations that also hold when a toolbox stops, and not the player's own line.
FAR = {"no_json", "no_json_text", "date", "iso", "letters", "no_file", "weights", "empty", "itself", "whole_number", "memory", "not_packed", "half_packed", *classerrors.FAR}


# ---------------------------------------------------------------- for the checks and the practice

def _spot(code: str, error: str, file: str) -> tuple[int, list[int] | None] | None:
    """The last line of the player's file in a traceback, and the place that Python marks in it with ^^^."""
    lines = error.splitlines()
    here = [(i, int(m.group(1))) for i, line in enumerate(lines) if (m := re.match(r'\s*File "(?:[^"\n]*[\\/])?' + re.escape(file) + r'", line (\d+)', line))]
    if not here:
        return None
    i, n = here[-1]
    rows = code.split("\n")
    if not 0 < n <= len(rows):
        return None
    shown, signs = (lines[i + 1:i + 3] + ["", ""])[:2]
    if shown.startswith("    ") and shown.strip() != rows[n - 1].strip():
        return None             # this isn't the file that was running
    if not re.fullmatch(r"\s+[~^][~^ ]*", signs):
        return n, None
    lead, row = len(shown) - len(shown.lstrip()), rows[n - 1]
    move = len(row) - len(row.lstrip())
    marks = signs[lead:].rstrip()
    a, b = (_under(shown[lead:], x) + move for x in (len(marks) - len(marks.lstrip()), len(marks)))
    size = lambda x: len(row[:x].encode("utf-8"))       # noqa: E731
    return n, [n, size(a), n, size(b)]


def explain(code: str, error: str, file: str, seen: dict | None = None, practice: bool = False) -> dict | None:
    """What the page shows next to the original message: {"who", "said", "what", "fix", "lines", "values"}. None if there's nothing useful to say.

    `error` is the whole traceback, `file` the name of the player's file, and `seen` what `remember` wrote down in the player's process."""
    try:
        return _explain(code, error, file, seen, practice)
    except Exception:  # noqa: BLE001 - an explanation is a gift. If it breaks, the original message is still there
        return None


def _explain(code: str, error: str, file: str, seen: dict | None, practice: bool) -> dict | None:
    code = code.removeprefix("\ufeff").replace("\r\n", "\n")
    said = _last(error)
    kind = said.split(":")[0].rpartition(".")[2]
    values: list = []
    if kind in ("SyntaxError", "IndentationError", "TabError"):
        exc = _problem(code)
        if exc is None:         # it's in another file, or in a text that the code gave to Python
            return None
        case = Unreadable(code, exc)
        advice = case.advice()
    else:
        where = _spot(code, error, file)
        if seen:
            where = (seen["line"], seen["spot"])
        if not where or _problem(code):
            return None
        values = seen["values"] if seen else []
        case = Stopped(code, kind, said, *where, values, practice)
        advice = case.raised()
        files = re.findall(r'^\s*File "([^"\n]*)", line \d+', error, re.M)
        tables = pandaserrors.RULES if pandaserrors.PANDAS.search(error) or re.match(r"ValueError: The truth value of a (?:Series|DataFrame)", said) else []
        far = not re.search(r"(?:^|[\\/])" + re.escape(file) + "$", files[-1]) and "environ" not in code.split("\n")[where[0] - 1]
        for rule, call in tables + classerrors.RULES + STOPPED if advice is None else ():
            if (m := rule.search(said)) and (not far or call in FAR or hasattr(pandaserrors.WithTables, call)):
                advice = getattr(case, call)(*[g for g in m.groups() if g is not None])
                if advice is not None:
                    break
    at = advice.at if advice and advice.at else case.at
    return {"who": "Python", "said": said, "what": advice.what if advice else "", "fix": advice.fix if advice else "", "lines": _lines(code, *at),
            "values": [{"name": name, "is": look, "kind": _kind(t, n)} for name, t, look, n, _ in values if not look.startswith("<")]}


def _kind(t: str, n: int | None) -> str:
    """The word behind a value: a text, a list with 3 entries."""
    if t in ("list", "tuple", "set", "dict") and n is not None:
        return (_word(t) + ", and it's empty") if n == 0 else f"{_word(t)} with {_entries(n) if t != 'dict' else 'one key' if n == 1 else f'{n} keys'}"
    return t if t not in WORDS else "nothing" if t == "NoneType" else "an empty text" if t == "str" and n == 0 else "true or false" if t == "bool" else _word(t).replace("`", "")


def _last(error: str) -> str:
    """The line of a traceback that says what went wrong: the first one after the code."""
    lines = error.splitlines()
    code = max((i for i, line in enumerate(lines) if re.match(r'\s+File "', line)), default=-1)
    return next((line for line in lines[code + 1:] if re.match(r"[A-Za-z_][\w.]*(?:: |:?$)", line)), next((line for line in reversed(lines) if line.strip()), ""))
