"""Watch it run: runs a short example from a guide and writes down every step, so the page can show it like a film.

Only the examples in the game's own guides run here. The player's own scripts have a process of their own, see watchown.py. A step is one line that Python ran:
  line    the number of the line
  say     what it did, in one sentence (markdown)
  values  what every name stands for afterwards: [{"where": "", "names": [[name, value], …]}, {"where": "payout", "names": …}]
          The script itself comes first, then the function that runs now.
  new     the names that this line changed
  part    which part of a list or a dictionary it changed: 2, or '"won"'
  at      where a loop is in its list: ["stakes", 1]
  skip    the numbers of the lines that Python leaves out, because of an if
  screen  everything that was printed so far
A long list only has its first and its last values: {"list": […], "index": [0, 1, …, 999], "of": 1000}, and a long dictionary too, without the index.
A value is {"v": "12.5"}, {"list": [value, …]}, {"tuple": [value, …]}, {"dict": [['"won"', value], …]}, or for an object of a class
{"obj": "Studio", "fields": [["name", value], …], "same": "kettle"}: `same` is another name for the very same object, which helps to understand `self`.
"""
from __future__ import annotations

import ast
import datetime as dt
import inspect
import re
import sys
from functools import lru_cache
from types import ModuleType

FILE = "<example>"
LONG = 60       # values in a list. More than this, and nobody can read it


def examples(guide: str) -> list[tuple[str, str]]:
    """The code blocks of a guide that can be watched, ```python watch and ```sql watch: [(language, code)]"""
    return re.findall(r"^```(python|sql) watch\n(.*?)^```", guide, re.S | re.M)


def _text(v) -> str:
    """How the page writes a value. Text has double quotes, like in the guides."""
    if v is ...:
        return "..."
    if isinstance(v, dt.datetime):
        return v.isoformat(" ", "seconds")
    if isinstance(v, (dt.date, dt.timedelta)):
        return str(v)
    text = f'"{v}"' if isinstance(v, str) and '"' not in v and "\n" not in v else repr(v)
    return text if len(text) <= 200 else text[:200] + "…"


def _is_object(v) -> bool:
    """An object of a class that the example itself has made."""
    return type(v).__module__ == "__main__"


def _owner(frame, me) -> str:
    """The class that the running method comes from: the one of the object, or a parent."""
    return next(c.__name__ for c in type(me).__mro__ if getattr(vars(c).get(frame.f_code.co_name), "__code__", None) is frame.f_code)


def _a(word: str) -> str:
    return f"{'an' if word[0] in 'AEIOU' else 'a'} `{word}`"


def _value(v, deep: int = 0) -> dict:
    if deep > 5:                # also a list that has itself as a value
        return {"v": "…"}
    if _is_object(v) and hasattr(v, "__dict__"):
        return {"obj": type(v).__name__, "fields": [[k, _value(x, deep + 1)] for k, x in vars(v).items()]}
    if isinstance(v, (list, tuple)):
        places = range(len(v)) if len(v) <= LONG else [*range(8), len(v) - 2, len(v) - 1]
        return {"tuple" if isinstance(v, tuple) else "list": [_value(v[i], deep + 1) for i in places], **({} if len(v) <= LONG else {"index": places, "of": len(v)})}
    if isinstance(v, dict):
        items = list(v.items())
        few = items if len(v) <= LONG else items[:8] + items[-2:]
        return {"dict": [[_text(k), _value(x, deep + 1)] for k, x in few], **({} if len(v) <= LONG else {"of": len(v)})}
    return {"v": _text(v)}


def _names(space: dict) -> dict:
    """The names that hold data. Functions and Python's own names aren't shown."""
    return {k: _value(v) for k, v in space.items() if not k.startswith("__") and not callable(v) and not isinstance(v, ModuleType)}


def _short(v: dict) -> str:
    """A value in a sentence."""
    text = _whole(v)
    return text if len(text) <= 100 or not text.startswith("`") else text[:98].rstrip() + "…`"


def _whole(v: dict) -> str:
    if "v" in v:
        return "`" + v["v"].replace("`", "'") + "`"
    if "obj" in v:
        return _a(v["obj"])
    if "dict" in v:
        return "`{" + ", ".join(f"{k}: {_whole(x).strip('`')}" for k, x in v["dict"]) + "}`"
    kind = "list" if "list" in v else "tuple"
    inside = ", ".join(("…, " if "of" in v and i == len(v[kind]) - 2 else "") + _whole(x).strip("`") for i, x in enumerate(v[kind]))
    return f"`[{inside}]`" if kind == "list" else f"`({inside})`"


class _Film:
    def __init__(self, code: str) -> None:
        self.code = code
        self.nodes = {n.lineno: n for n in ast.walk(ast.parse(code)) if isinstance(n, ast.stmt)}
        self.steps: list[dict] = []
        self.screen = ""
        self.running = None      # the line that runs now: (its frame, its number, its names before, is it finished after a call?)
        self.rounds: dict[int, int] = {}
        self.at = self.part = None
        self.skip: set[int] = set()
        self.paused: set = set()        # generators that wait after a yield

    def show(self, *values, sep: str = " ", end: str = "\n") -> None:
        """Stands in for print()."""
        self.screen += sep.join(str(v) for v in values) + end

    def run(self) -> list[dict]:
        old = sys.gettrace()
        program = compile(self.code, FILE, "exec")
        sys.settrace(self.trace)
        try:
            exec(program, {"__name__": "__main__", "print": self.show})
        finally:
            sys.settrace(old)
        return self.steps

    def trace(self, frame, event, arg):
        if frame.f_code.co_filename != FILE:
            return None
        function = "" if frame.f_code.co_name == "<module>" else frame.f_code.co_name
        if function and not frame.f_code.co_flags & inspect.CO_OPTIMIZED:
            return None             # the lines of a class run once, when Python reads it. For the film, that's one step
        lazy = frame.f_code.co_flags & inspect.CO_GENERATOR
        if event == "call" and lazy and frame in self.paused:
            self.paused.discard(frame)
            self.finish(f"The loop wants the next value. So `{function}` goes on, right after its `yield`.", called=frame)
        elif event == "call" and lazy:
            self.finish(f"The loop wants the first value, so Python jumps into `{function}`.", called=frame)
        elif event == "call" and function and _is_object(me := frame.f_locals.get("self")):
            self.finish(self.method(function, me, frame), called=frame)
        elif event == "call" and function:
            given = ", ".join(f"`{k}` = {_short(v)}" for k, v in _names(frame.f_locals).items())
            self.finish(f"This line calls `{function}`. Python jumps into the function{f', with {given}' if given else ''}.", called=frame)
        elif event == "line":
            self.finish(then=frame.f_lineno)
            self.running = (frame, frame.f_lineno, _names(frame.f_locals), False)
        elif event == "return":
            if lazy and self.running and isinstance(self.nodes[self.running[1]], ast.Expr) and arg is not None:
                self.paused.add(frame)
            self.finish(back=arg)
            if function:         # the line that called isn't finished yet: it still has to use the result
                caller = frame.f_back
                self.running = (caller, caller.f_lineno, _names(caller.f_locals), True)
        return self.trace

    def method(self, name: str, me, frame) -> str:
        """Python jumps into a method. Whose is it, and what's `self` there?"""
        cls = type(me).__name__
        given = ", ".join(f"`{k}` = {_short(v)}" for k, v in _names(frame.f_locals).items() if k != "self")
        owner = _owner(frame, me)
        if name == "__init__":
            return f"Python makes a new, empty `{cls}`, and jumps into its `__init__`. In there, the new object has the name `self`{f', and {given}' if given else ''}."
        call = next((n for n in ast.walk(self.nodes[self.running[1]]) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == name), None)
        who = ast.unparse(call.func.value) if call else "It"
        if who == "super()":
            return f"`super()` means the parent. So Python jumps into the `{name}` of `{owner}`. `self` stays the same object."
        found = (f"`{who}` is {_a(cls)}, so Python jumps into the `{name}` of `{cls}`." if owner == cls else
                 f"`{who}` is {_a(cls)}. `{cls}` has no `{name}` of its own, so Python takes the one of its parent, `{owner}`.")
        return found + (f" There, `self` is `{who}`" + (f", and {given}." if given else ".") if who != "self" else " `self` is still the same object.")

    def finish(self, say: str = "", then: int | None = None, back=None, called=None) -> None:
        """The running line is done (or it called a function): write down what it did."""
        if not self.running:
            return
        frame, line, before, again = self.running
        self.running = None
        after = _names(frame.f_locals)
        node = self.nodes[line]
        say = say or self.sentence(node, line, before, after, then, back)
        new = [k for k, v in after.items() if before.get(k) != v or (self.at and isinstance(node, ast.For) and k == getattr(node.target, "id", None))]
        if called:
            frame, new = called, list(_names(called.f_locals))
        values, frames = [], []
        while frame and frame.f_code.co_filename == FILE:
            frames.insert(0, frame)
            frame = frame.f_back
        known: dict[int, str] = {}          # the first name of each object
        for frame in frames:
            module, names, me = frame.f_code.co_name == "<module>", _names(frame.f_locals), frame.f_locals.get("self")
            for k, v in names.items():
                if "obj" in v:
                    if (first := known.setdefault(id(frame.f_locals[k]), k)) != k:
                        v["same"] = first
            values.append({"where": "" if module else (_owner(frame, me) + "." if _is_object(me) else "") + frame.f_code.co_name, "names": [list(x) for x in names.items()]})
        self.steps.append({"line": line, "say": ("Back in this line. " if again else "") + say, "values": values, "new": new,
                           "part": self.part, "at": self.at, "skip": sorted(self.skip), "screen": self.screen})
        self.part = None

    def sentence(self, node, line: int, before: dict, after: dict, then: int | None, back) -> str:
        if isinstance(node, ast.FunctionDef):
            return f"Python learns what `{node.name}` does. Nothing is calculated yet."
        if isinstance(node, ast.ClassDef):
            parent = ast.unparse(node.bases[0]) if node.bases else ""
            return (f"Python learns what {_a(node.name)} is. It's a child of `{parent}`, so it can do everything that a `{parent}` can." if parent else
                    f"Python learns what {_a(node.name)} is, and what it can do. There isn't one yet.")
        if isinstance(node, ast.Return):
            source, filled = ast.get_source_segment(self.code, node.value), self.with_fields(node.value, before)
            return (f"`{source}` is `{filled}`. " if filled != source else "") + f"`return` sends {_short(_value(back))} back to the line that called."
        if isinstance(node, ast.If):
            question = ast.get_source_segment(self.code, node.test)
            yes = then == node.body[0].lineno
            if yes and node.orelse:
                self.skip.update(range(node.body[-1].end_lineno + 1, node.orelse[-1].end_lineno + 1))
            elif not yes:
                self.skip.update(range(node.body[0].lineno, node.body[-1].end_lineno + 1))
            below = "the line" if len(node.body) == 1 else "the lines"
            return (f"Is `{question}`? **Yes**, so {below} under it {'runs' if len(node.body) == 1 else 'run'}." if yes else
                    f"Is `{question}`? **No**, so Python skips {below} under it.")
        if isinstance(node, ast.For):
            self.skip -= set(range(node.lineno, node.end_lineno + 1))     # a new round starts fresh
            if then is None or not node.body[0].lineno <= then <= node.body[-1].end_lineno:
                self.rounds[line], self.at = 0, None
                return "That was the last one, so the loop ends."
            n = self.rounds[line] = self.rounds.get(line, 0) + 1
            self.at = [node.iter.id, n - 1] if isinstance(node.iter, ast.Name) else None
            name = node.target.id
            return f"Round {n}: `{name}` is now {_short(after[name])}."
        if isinstance(node, (ast.Assign, ast.AugAssign)):
            target = node.targets[0] if isinstance(node, ast.Assign) else node.target
            if isinstance(target, ast.Subscript):          # counts["won"] = 1
                name = target.value.id
                old, now = dict(map(tuple_of, before[name]["dict"])), dict(map(tuple_of, after[name]["dict"]))
                key = self.part = next(k for k in now if old.get(k) != now[k])
                v = node.value
                if isinstance(v, ast.BinOp) and isinstance(v.left, ast.Call) and getattr(v.left.func, "attr", "") == "get":
                    plus = ast.unparse(v.right)            # counts.get(status, 0) + 1
                    return (f"There's no `{key}` in `{name}` yet, so `.get` gives `{ast.unparse(v.left.args[1])}`. Plus {plus}: the new entry is {_short(now[key])}."
                            if key not in old else f"`.get` finds {_short(old[key])} for `{key}`. Plus {plus}: now it's {_short(now[key])}.")
                return f"In `{name}`, `{key}` is now {_short(now[key])}."
            if isinstance(target, ast.Attribute):          # self.name = name
                self.part = target.attr
                value = dict(map(tuple_of, after[target.value.id]["fields"]))[target.attr]
                return f"The object gets a field: its `{target.attr}` is {_short(value)}."
            name, new = target.id, target.id not in before
            if "obj" in after[name]:
                return f"The new object is ready, and it gets the name `{name}`."
            worked_out = self.with_values(node.value, before) if isinstance(node, ast.Assign) else ""
            if worked_out:
                return f"{worked_out}, so {'the new name ' if new else ''}`{name}` is {'' if new else 'now '}{_short(after[name])}."
            return (f"A new name: `{name}` is {_short(after[name])}." if new else
                    f"`{name}` was {_short(before[name])}, and now it's {_short(after[name])}.")
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Yield):
            if then is None:
                return f"`yield` hands {_short(_value(back))} to the loop, and the function **pauses** here."
            return "The function goes on here."
        call = node.value if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) else None
        if call and isinstance(call.func, ast.Attribute) and call.func.attr == "append":
            name = call.func.value.id
            self.part = after[name].get("of", len(after[name]["list"])) - 1
            return f"`{name}` gets one more value at the end: {_short(after[name]['list'][-1])}."
        if call and isinstance(call.func, ast.Name) and call.func.id == "print":
            return "`print` shows it in the terminal."
        raise ValueError(f"No sentence for line {line} yet: {ast.unparse(node)}")

    def with_fields(self, node, before: dict) -> str:
        """`lost * self.share` with the values in it: `1000 * 0.12`. Only for a line that asks an object for a field."""
        source = filled = ast.get_source_segment(self.code, node)
        fields = {(k, f): x["v"] for k, v in before.items() if "obj" in v for f, x in v["fields"] if "v" in x}
        wanted = [n for n in ast.walk(node) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and (n.value.id, n.attr) in fields]
        if not wanted or isinstance(node, ast.Attribute):
            return source
        places = [(n.col_offset, n.end_col_offset, fields[n.value.id, n.attr]) for n in wanted]
        inside = [a.value for a in wanted]
        places += [(n.col_offset, n.end_col_offset, before[n.id]["v"]) for n in ast.walk(node) if isinstance(n, ast.Name) and n not in inside and "v" in before.get(n.id, {})]
        for a, b, v in sorted(places, reverse=True):
            filled = filled[:a - node.col_offset] + v + filled[b - node.col_offset:]
        return filled

    def with_values(self, node, before: dict) -> str:
        """A calculation with the values in it: "`stake * odds` is `12.5 * 2.4`". Nothing if the line only names a value."""
        names = [n for n in ast.walk(node) if isinstance(n, ast.Name) and "v" in before.get(n.id, {})]
        if not names or isinstance(node, ast.Name) or any(isinstance(n, ast.JoinedStr) for n in ast.walk(node)):
            return ""                                      # Python 3.10 and 3.11 don't say where a name in an f-string is
        source = filled = ast.get_source_segment(self.code, node)
        for n in sorted(names, key=lambda n: n.col_offset, reverse=True):
            at = n.col_offset - node.col_offset
            filled = filled[:at] + before[n.id]["v"] + filled[at + len(n.id):]
        return f"`{source}` is `{filled}`"


def tuple_of(pair: list) -> tuple:
    return pair[0], pair[1]


@lru_cache(maxsize=64)
def film(code: str) -> list[dict]:
    return _Film(code).run()
