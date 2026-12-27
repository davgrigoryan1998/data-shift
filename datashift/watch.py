"""Watch it run: runs a short example from a guide and writes down every step, so the page can show it like a film.

Only the examples in the game's own guides run here, never the player's code. A step is one line that Python ran:
  line    the number of the line
  say     what it did, in one sentence (markdown)
  values  what every name stands for afterwards: [{"where": "", "names": [[name, value], …]}, {"where": "payout", "names": …}]
          The script itself comes first, then the function that runs now.
  new     the names that this line changed
  part    which part of a list or a dictionary it changed: 2, or '"won"'
  at      where a loop is in its list: ["stakes", 1]
  skip    the numbers of the lines that Python leaves out, because of an if
  screen  everything that was printed so far
A value is {"v": "12.5"}, {"list": [value, …]}, {"tuple": [value, …]} or {"dict": [['"won"', value], …]}.
"""
from __future__ import annotations

import ast
import inspect
import re
import sys
from functools import lru_cache

FILE = "<example>"


def examples(guide: str) -> list[tuple[str, str]]:
    """The code blocks of a guide that can be watched, ```python watch and ```sql watch: [(language, code)]"""
    return re.findall(r"^```(python|sql) watch\n(.*?)^```", guide, re.S | re.M)


def _text(v) -> str:
    """How the page writes a value. Text has double quotes, like in the guides."""
    return f'"{v}"' if isinstance(v, str) and '"' not in v and "\n" not in v else repr(v)


def _value(v) -> dict:
    if isinstance(v, (list, tuple)):
        return {"tuple" if isinstance(v, tuple) else "list": [_value(x) for x in v]}
    if isinstance(v, dict):
        return {"dict": [[_text(k), _value(x)] for k, x in v.items()]}
    return {"v": _text(v)}


def _names(space: dict) -> dict:
    """The names that hold data. Functions and Python's own names aren't shown."""
    return {k: _value(v) for k, v in space.items() if not k.startswith("__") and not callable(v)}


def _short(v: dict) -> str:
    """A value in a sentence."""
    if "v" in v:
        return f"`{v['v']}`"
    if "dict" in v:
        return "`{" + ", ".join(f"{k}: {_short(x).strip('`')}" for k, x in v["dict"]) + "}`"
    kind = "list" if "list" in v else "tuple"
    inside = ", ".join(_short(x).strip("`") for x in v[kind])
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
        lazy = frame.f_code.co_flags & inspect.CO_GENERATOR
        if event == "call" and lazy and frame in self.paused:
            self.paused.discard(frame)
            self.finish(f"The loop wants the next value. So `{function}` goes on, right after its `yield`.", called=frame)
        elif event == "call" and lazy:
            self.finish(f"The loop wants the first value, so Python jumps into `{function}`.", called=frame)
        elif event == "call" and function:
            given = ", ".join(f"`{k}` = {_short(v)}" for k, v in _names(frame.f_locals).items())
            self.finish(f"This line calls `{function}`. Python jumps into the function, with {given}.", called=frame)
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

    def finish(self, say: str = "", then: int | None = None, back=None, called=None) -> None:
        """The running line is done (or it called a function): write down what it did."""
        if not self.running:
            return
        frame, line, before, again = self.running
        self.running = None
        after = _names(frame.f_locals)
        node = self.nodes[line]
        say = say or self.sentence(node, line, before, after, then, back)
        new = [k for k, v in after.items() if before.get(k) != v or (self.at and isinstance(node, ast.For) and k == node.target.id)]
        if called:
            frame, new = called, list(_names(called.f_locals))
        values = []
        while frame and frame.f_code.co_filename == FILE:
            module = frame.f_code.co_name == "<module>"
            values.insert(0, {"where": "" if module else frame.f_code.co_name, "names": [list(x) for x in _names(frame.f_locals).items()]})
            frame = frame.f_back
        self.steps.append({"line": line, "say": ("Back in this line. " if again else "") + say, "values": values, "new": new,
                           "part": self.part, "at": self.at, "skip": sorted(self.skip), "screen": self.screen})
        self.part = None

    def sentence(self, node, line: int, before: dict, after: dict, then: int | None, back) -> str:
        if isinstance(node, ast.FunctionDef):
            return f"Python learns what `{node.name}` does. Nothing is calculated yet."
        if isinstance(node, ast.Return):
            return f"`return` sends {_short(_value(back))} back to the line that called."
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
            name, new = target.id, target.id not in before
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
            self.part = len(after[name]["list"]) - 1
            return f"`{name}` gets one more value at the end: {_short(after[name]['list'][-1])}."
        if call and isinstance(call.func, ast.Name) and call.func.id == "print":
            return "`print` shows it in the terminal."
        raise ValueError(f"No sentence for line {line} yet: {ast.unparse(node)}")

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
