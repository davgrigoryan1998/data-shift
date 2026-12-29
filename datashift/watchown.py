"""Watch my script run: the film of watch.py, but for the script that the player has written.

The script runs in a process of its own, like in the checks: `python -m datashift.watchown <notes> <script>` writes the steps into the file <notes>.
An example of the guide does only what watch.py has a sentence for. A player's script can do anything, so here every line gets a sentence, a film has an
end even if the script has none, and an error is the last step of the film: {"error": true}.
"""
from __future__ import annotations

import ast
import json
import os
import sys
import tempfile
from pathlib import Path

from .watch import FILE, _Film, _short, _value

MOST_STEPS = 300
MOST_EVENTS = 200_000       # a loop on one line is one step, however often it runs


class _Screen:
    """Stands in for the terminal."""
    encoding = "utf-8"

    def __init__(self, film) -> None:
        self.film = film

    def write(self, text: str) -> int:
        self.film.screen = (self.film.screen + str(text))[-20_000:]
        return len(text)

    def flush(self) -> None:
        pass

    def isatty(self) -> bool:
        return False


class OwnFilm(_Film):
    def __init__(self, code: str, notes: str = "") -> None:
        super().__init__(code)
        self.notes, self.events, self.lost, self.error, self.shown, self.again = notes, 0, False, "", 0, False
        # Python also visits the lines in the middle of a long list. They belong to the line where the statement begins
        self.nodes, self.first = {}, {}
        for n in ast.walk(ast.parse(code)):
            if isinstance(n, ast.stmt):
                self.nodes[n.lineno] = n
                body = getattr(n, "body", None)
                for line in range(n.lineno, max(n.lineno + 1, body[0].lineno if body else n.end_lineno + 1)):
                    self.first[line] = n.lineno

    # ------------------------------------------------------------ running it
    def play(self, name: str) -> str:
        """Runs the script to its end. Returns how it ended: "done" or "error"."""
        program, terminal = compile(self.code, FILE, "exec", dont_inherit=True), sys.stdout
        sys.stdout = _Screen(self)
        sys.settrace(self.trace)
        try:
            exec(program, {"__name__": "__main__", "__file__": name})
        except Exception:
            return "error"
        except SystemExit:
            pass
        finally:
            sys.settrace(None)
            sys.stdout = terminal
        return "done"

    def write(self, end: str) -> None:
        if end == "long" and self.steps:
            self.steps[-1]["say"] += f" The film ends here, after {len(self.steps)} steps. The script itself goes on."
        Path(self.notes).write_text(json.dumps({"steps": self.steps, "end": end}), encoding="utf-8")

    def trace(self, frame, event, arg):
        name = frame.f_code.co_name
        if frame.f_code.co_filename != FILE or name.startswith("<") and name != "<module>":
            return None                                 # a library, a lambda, or a small loop in brackets: for the film, that's one step
        self.events += 1
        if self.notes and (len(self.steps) >= MOST_STEPS or self.events > MOST_EVENTS):
            self.write("long")
            os._exit(0)                                 # no `except` in the script can stop this
        if event == "exception":
            if not self.lost and self.running:
                self.lost, kind, said = True, arg[0].__name__, str(arg[1]).split("\n")[0].replace("`", "'")[:160]
                self.error = f"`{kind}{': ' + said if said else ''}`"
                self.finish(f"Here, Python stops: {self.error}.")
                self.steps[-1]["error"] = True
            return self.trace
        if self.lost:
            if event != "line":
                return self.trace                       # on the way out of the functions
            self.lost = False                           # the script goes on, so somebody has caught the error
            self.steps[-1].pop("error", None)
            self.steps[-1]["say"] = f"This line goes wrong: {self.error}. But there's an `except`, so the script goes on."
        if event == "line":
            line = self.first.get(frame.f_lineno)
            if line is None or self.running and self.running[0] is frame and self.running[1] == line:
                return self.trace                       # still the same statement
            self.finish(then=line)
            self.start(frame, line)
        elif event == "return" and name != "<module>" and not frame.f_code.co_flags & 0x20:      # 0x20: a generator
            caller = frame.f_back
            while caller and (caller.f_code.co_filename != FILE or caller.f_code.co_name.startswith("<") and caller.f_code.co_name != "<module>"):
                caller = caller.f_back
            line = self.first.get(caller.f_lineno) if caller else None
            no_return = self.running and not isinstance(self.nodes[self.running[1]], ast.Return)
            self.finish(back=arg)
            if line:
                if no_return and self.steps and not isinstance(self.nodes[line], ast.Expr):
                    self.steps[-1]["say"] += f" Here, `{name}` ends without a `return`, so it gives back `None`."
                self.start(caller, line, True)
        else:
            super().trace(frame, event, arg)
        return self.trace

    def start(self, frame, line: int, again: bool = False) -> None:
        from .watch import _names
        self.running, self.shown, self.again = (frame, line, _names(frame.f_locals), again), len(self.screen), again

    def method(self, name: str, me, frame) -> str:
        try:
            return super().method(name, me, frame)
        except Exception:                               # a kind of call that no guide has
            return f"This line calls `{name}`. Python jumps into it."

    # ------------------------------------------------------------ one sentence for every line
    def sentence(self, node, line, before, after, then, back) -> str:
        try:
            return self.more(node, line, before, after, then) or super().sentence(node, line, before, after, then, back) + self.facts(node, before)
        except Exception:                               # no sentence for this one yet: then at least what has changed
            self.part = None
            new = [f"`{k}` is now {_short(v)}" for k, v in after.items() if before.get(k) != v]
            return " and ".join([", ".join(new[:2]), new[2]] if len(new) == 3 else new[:2]) + "." if new else "Python runs this line."

    def more(self, node, line, before, after, then) -> str:
        """The sentences that no guide needs, or that can say more about a script that doesn't do what it should."""
        if isinstance(node, ast.Import):
            return f"`import` opens a toolbox: {', '.join(f'`{a.name}`' for a in node.names)}."
        if isinstance(node, ast.ImportFrom):
            return f"Python takes {', '.join(f'`{a.name}`' for a in node.names)} out of the toolbox `{node.module}`."
        if isinstance(node, (ast.If, ast.While)):
            question = ast.get_source_segment(self.code, node.test) or ""
            if "\n" in question or "`" in question:
                question = ast.unparse(node.test)
            asks = f"Is `{question}`?{self.facts(node.test, before)}"
            if isinstance(node, ast.While):
                self.skip -= set(range(node.lineno, node.end_lineno + 1))
                return f"{asks} **{'Yes' if then == node.body[0].lineno else 'No'}**, so the loop {'goes on' if then == node.body[0].lineno else 'ends'}."
            return asks + super().sentence(node, line, before, after, then, None).split("?", question.count("?") + 1)[-1]
        if isinstance(node, ast.For):
            inside = then is not None and node.body[0].lineno <= then <= node.body[-1].end_lineno
            if not inside and not self.rounds.get(line):
                self.at = None
                return "There's nothing to go through, so the lines in the loop never run."
            if inside and not isinstance(node.target, ast.Name):
                self.skip -= set(range(node.lineno, node.end_lineno + 1))
                n = self.rounds[line] = self.rounds.get(line, 0) + 1
                self.at = None
                return f"Round {n}: " + ", ".join(f"`{t.id}` is now {_short(after[t.id])}" for t in node.target.elts) + "."
        if isinstance(node, (ast.Break, ast.Return)):
            self.leave(line, isinstance(node, ast.Return))
            if isinstance(node, ast.Break):
                return "`break` ends the loop at once."
            if node.value is None:
                return "`return` ends the function, and gives nothing back."
        if isinstance(node, ast.Continue):
            return "`continue` jumps to the next round of the loop."
        if isinstance(node, ast.Try):
            return "Python tries the lines below. If one of them goes wrong, it jumps to an `except`."
        if isinstance(node, ast.Pass):
            return "`pass` does nothing. It only fills the place."
        target = node.targets[0] if isinstance(node, ast.Assign) else node.target if isinstance(node, ast.AugAssign) else None
        if isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name):
            return self.entry(node, target, before, after)
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and node.value.value is ...:
            return f"`{ast.unparse(node.targets[0])}` is still `...`. That's the place for your own code."
        if isinstance(node, ast.Expr):
            v = node.value
            if isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id == "print":
                new = self.screen[self.shown:].rstrip("\n")
                return f"`print` shows `{new}` in the terminal." if new.strip() and len(new) < 90 and "\n" not in new and "`" not in new else ""
            if isinstance(v, ast.Call) and self.again and before == after and not (isinstance(v.func, ast.Name) and v.func.id == "print"):
                return "The function has done its work, and nobody uses what it gives back."
            if isinstance(v, ast.Constant):
                return "A text for people. Python does nothing with it."
            if isinstance(v, ast.Compare):
                return "This line only asks a question, and does nothing with the answer." + (" To give a name a value, write one `=`, not two." if isinstance(v.ops[0], ast.Eq) else "")
            if isinstance(v, ast.Name):
                return (f"Nothing happens here. To call the function, write `{v.id}()`, with brackets." if v.id not in before else
                        f"Nothing happens here. To see the value, write `print({v.id})`.")
        return ""

    def leave(self, line: int, all_loops: bool) -> None:
        """The script jumps out of a loop, so the next time it starts with round 1 again."""
        around = [n for n in self.nodes.values() if isinstance(n, (ast.For, ast.While)) and n.lineno < line <= n.end_lineno]
        for n in around if all_loops else around[-1:]:
            self.rounds[n.lineno] = 0
        self.at = None

    def look(self, node, names: dict) -> dict | None:
        """The value of `bet`, `"won"`, `bets[0]`, `bet["stake"]` or `counts.get(status, 0)` at this moment. None for everything else: the film never guesses."""
        if isinstance(node, ast.Constant):
            return _value(node.value)
        if isinstance(node, ast.Name):
            return names.get(node.id)
        get = isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get" and 0 < len(node.args) < 3 and not node.keywords
        if not get and not isinstance(node, ast.Subscript):
            return None
        box, key = self.look(node.func.value if get else node.value, names), self.look(node.args[0] if get else node.slice, names)
        if not box or not key or "v" not in key or "of" in box:
            return None
        if "dict" in box:
            other = (self.look(node.args[1], names) if len(node.args) == 2 else {"v": "None"}) if get else None
            return dict(map(tuple, box["dict"])).get(key["v"], other)
        values = box.get("list") or box.get("tuple") or []
        return values[int(key["v"])] if key["v"].isdigit() and int(key["v"]) < len(values) else None

    def facts(self, node, names: dict) -> str:
        """The values that this line uses, if the sentence doesn't have them yet: " Here, `bet["status"]` is `"open"`." """
        if not isinstance(node, (ast.AugAssign, ast.expr)):
            return ""
        found: dict[str, str] = {}

        def visit(n) -> None:
            value = None if isinstance(n, ast.Constant) else self.look(n, names)
            if value and "v" in value:
                found[ast.get_source_segment(self.code, n) or ast.unparse(n)] = _short(value)
            elif not isinstance(n, (ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):      # they have names of their own
                for child in ast.iter_child_nodes(n):
                    visit(child)

        visit(node.value if isinstance(node, ast.AugAssign) else node)
        if not 0 < len(found) < 4 or any("`" in k or "\n" in k for k in found):
            return ""
        *first, last = [f"`{k}` is {v}" for k, v in found.items()]
        return " Here, " + (", ".join(first) + " and " if first else "") + last + "."

    def entry(self, node, target, before: dict, after: dict) -> str:
        """`stakes[player] = …`: which entry is it, what was in it, and what's in it now?"""
        name, key = target.value.id, self.look(target.slice, before)
        old, now = self.look(target, before), self.look(target, after)
        if not key or not now:
            return ""
        self.part = key["v"] if "dict" in after[name] else int(key["v"])
        changed = "gets a new entry: `" + key["v"] + "` is " + _short(now) if not old else ""
        return (f"`{name}` {changed}." if changed else f"In `{name}`, `{key['v']}` " + (f"was {_short(old)}, and now it's {_short(now)}." if old != now else f"is still {_short(now)}.")) + self.facts(node.value, before)

    def with_values(self, node, before: dict) -> str:
        """Only for sums with numbers and texts. In other lines, the values don't make anything clearer."""
        source = ast.get_source_segment(self.code, node) or ""
        names = [before.get(n.id, {}).get("v", "0") for n in ast.walk(node) if isinstance(n, ast.Name)]
        simple = all(v[:1] in '"-' or v[:1].isdigit() and not v[:10].count("-") for v in names)
        if not simple or not source.isascii() or "\n" in source or any(isinstance(n, (ast.comprehension, ast.Lambda)) for n in ast.walk(node)):
            return ""
        out = super().with_values(node, before)
        return out if len(out) < 160 and out.count("`") == 4 else ""


def film(name: str) -> dict:
    """The film of a script in the project folder: {"steps": […], "end": "done", "error" or "long"}. No steps: Python can't even begin,
    because of a SyntaxError. An empty dictionary: the script didn't come to an end in time."""
    from .checks import python_task
    with tempfile.TemporaryDirectory(prefix="datashift-", ignore_cleanup_errors=True) as folder:
        notes = Path(folder) / "film.json"
        python_task.run_python("-m", "datashift.watchown", str(notes), name, more={"PYTHONPATH": str(Path(__file__).parents[1])})
        try:
            return json.loads(notes.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}


def main(notes: str, name: str) -> None:
    sys.path = [str(Path(name).resolve().parent), *(p for p in sys.path[1:] if p != os.environ.get("PYTHONPATH"))]      # like `python <script>`
    sys.argv = [name]
    code = Path(name).read_text(encoding="utf-8-sig")
    try:
        own = OwnFilm(code, notes)
        compile(code, FILE, "exec", dont_inherit=True)
    except SyntaxError:
        Path(notes).write_text('{"steps": [], "end": "error"}', encoding="utf-8")
        return
    own.write(own.play(name))


if __name__ == "__main__":
    main(*sys.argv[1:3])
