"""Python errors that come from classes: a forgotten `self`, a missing `__init__`, a method without its round brackets.

This is a part of pyerrors.Stopped, which finds the place of an error. It only reads the player's code, so it sees the classes in one file."""
from __future__ import annotations

import ast
import builtins
import difflib
import re

from .sqlerrors import Advice, _list


def _article(word: str) -> str:
    return "an" if word[:1] in "AEIOU" else "a"


class WithClasses:
    """Every rule gives back an Advice, or None if the general rules in pyerrors.py say it better."""

    # ------------------------------------------------------------ the classes in the player's code
    @property
    def classes(self) -> dict[str, ast.ClassDef]:
        return {n.name: n for n in ast.walk(self.tree) if isinstance(n, ast.ClassDef)}

    def family(self, name: str) -> list[ast.ClassDef]:
        """The class and its parents, in the order in which Python asks them."""
        out, wait = [], [name]
        while wait:
            c = self.classes.get(wait.pop(0))
            if c is not None and c not in out:
                out.append(c)
                wait += [b.id for b in c.bases if isinstance(b, ast.Name)]
        return out

    @staticmethod
    def methods(c: ast.ClassDef) -> dict[str, ast.FunctionDef]:
        return {n.name: n for n in c.body if isinstance(n, ast.FunctionDef)}

    @staticmethod
    def typed(c: ast.ClassDef) -> list[str]:
        """The lines `stake: Decimal`."""
        return [n.target.id for n in c.body if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name)]

    def fields(self, c: ast.ClassDef) -> set[str]:
        plain = {t.id for n in c.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
        return plain | set(self.typed(c)) | {f for m in self.methods(c).values() for f in self.stored(m)}

    @staticmethod
    def stored(f: ast.FunctionDef) -> set[str]:
        """What a method keeps in the object: self.month = …"""
        return {n.attr for n in ast.walk(f) if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Store) and isinstance(n.value, ast.Name) and n.value.id == "self"}

    def around(self, n) -> ast.ClassDef | None:
        while n is not None and not isinstance(n, ast.ClassDef):
            n = self.up.get(n)
        return n

    def is_data(self, c: ast.ClassDef) -> bool:
        return any("dataclass" in ast.unparse(d) for d in c.decorator_list)

    def call(self) -> ast.Call | None:
        return self.node if isinstance(self.node, ast.Call) else next((n for n in ast.walk(self.stmt) if isinstance(n, ast.Call)), None) if self.stmt else None

    @staticmethod
    def head(f: ast.FunctionDef, first: str = "") -> str:
        """def fee(self): the way it should be."""
        return f"def {f.name}({', '.join([*([first] if first else []), *(a.arg for a in f.args.args)])}):"

    # ------------------------------------------------------------ NameError
    def own_name(self, n: str) -> Advice | None:
        """A name that belongs to an object, or to a class that comes later."""
        c, f = self.around(self.stmt), self.function()
        if n == "self":
            if f is not None and c is not None:
                return Advice(f"`self` has to stand in the round brackets after `def {f.name}`. Without that, the method doesn't know its object.", f"Write `{self.head(f, 'self')}`.")
            if c is not None:
                return Advice("This line stands right under `class`, and not in a method. There's no object yet, so there's no `self`, either.", "Move it into a method, or leave out `self.`.")
            return Advice("`self` only exists in the methods of a class.", "Here, write the name of your object.")
        if c is not None and f is not None:
            for k in self.family(c.name):
                if n in self.methods(k):
                    return Advice(f"`{n}` is a method of `{k.name}`. Python only finds it through the object.", f"Write `self.{n}(…)`.")
                if n in self.fields(k):
                    return Advice(f"`{n}` belongs to the object. Python only finds it through `self`.", f"Write `self.{n}`.")
            said = re.search(r"Did you mean: 'self\.(\w+)'", self.msg)
            if said:
                return Advice(f"`{n}` belongs to the object. Python only finds it through `self`.", f"Write `self.{said.group(1)}`.")
        later = self.classes.get(n)
        if later is not None and later.lineno > self.line:
            return Advice(f"The class `{n}` only starts in line {later.lineno}. Python reads from top to bottom, so it doesn't know it here yet.", "Move the class up, above this line.")
        owner = next((k.name for k in self.classes.values() if n in self.methods(k)), None)
        top = any(isinstance(x, ast.FunctionDef) and x.name == n for x in self.tree.body)
        if owner and not top and not self.gives(n):
            return Advice(f"`{n}` is a method of `{owner}`, so it needs an object in front of it.", f"Write `x.{n}(…)`, with the name of your object for `x`.")
        if n[:1].isupper() and n not in self.classes and n not in self.KNOWN:
            near = difflib.get_close_matches(n, self.classes, 1, 0.7)
            if near:
                return Advice(f"Python doesn't know the name `{n}`.", f"Do you mean your class `{near[0]}`?")
            if self.classes and hasattr(builtins, n.lower()):          # Python suggests round, but that isn't a class
                return Advice(f"Python doesn't know a class with the name `{n}`.", f"Is `class {n}:` in this file? If it's in a toolbox, import it first.")
        return None

    # ------------------------------------------------------------ making an object
    def no_values(self, name: str) -> Advice | None:
        """Round() takes no arguments: this class has no __init__ that Python can find."""
        c = self.classes.get(name)
        if c is None:
            return None
        family = self.family(name)
        nearly = next((m for k in family for m in self.methods(k) if m.strip("_") in ("init", "int", "inti") and m != "__int__" or m == "__int__"), None)
        if nearly:
            return Advice(f"Python looks for `__init__` when it makes an object, but here, the method is called `{nearly}`.", "Write `__init__`, with two underscores on each side.")
        if self.typed(c) and not self.is_data(c):
            return Advice(f"`{name}` has fields, but nothing that fills them in.", f"Write `@dataclass` in the line above `class {name}:`.")
        parent = next((k.name for k in self.classes.values() if k not in family and "__init__" in self.methods(k) and k.lineno < c.lineno), None)
        if parent and not c.bases:
            return Advice(f"`{name}` has no `__init__`, and no parent that has one.", f"Is it a child of `{parent}`? Then write `class {name}({parent}):`.")
        return Advice(f"`{name}` has no `__init__`, so it takes no values.", "Write one, or leave the round brackets empty.")

    def made(self, name: str, what: str, names: str) -> Advice | None:
        """Round.__init__() missing …, or an unexpected keyword."""
        c = self.classes.get(name)
        if c is None:
            return None
        call = self.call()
        if call is not None and isinstance(call.func, ast.Name) and c in self.family(call.func.id):
            name = call.func.id         # Python names the parent, because its __init__ is running. But the player has written the child
        if what == "missing":
            names = re.findall(r"'(\w+)'", names)
            said = f"{'one more value' if len(names) == 1 else f'{len(names)} more values'}: {_list(names)}"
            it = "it" if len(names) == 1 else "them"
            if call is not None and ast.unparse(call.func) == "super().__init__":
                return Advice(f"The `__init__` of the parent, `{name}`, needs {said}.", f"Hand {it} over: `super().__init__({', '.join(names)})`.")
            if call is not None and call.keywords:
                return Advice(f"`{name}(…)` needs {said}.", f"Write {it} in the round brackets, like the others: `{names[0]}=…`.")
            return Advice(f"`{name}(…)` needs {said}.", f"Write {it} in the round brackets, in the same order as " + (f"the fields of `{name}`." if self.is_data(c) else "after `def __init__`."))
        plain = next((n for n in c.body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == names for t in n.targets)), None)
        if plain is not None and self.is_data(c):
            return Advice(f"In `{name}`, `{names}` has no type, so `@dataclass` doesn't see a field there.", f"Write a colon in line {plain.lineno}: `{names}: {ast.unparse(plain.value)}`.", self.spot_of(plain))
        near = difflib.get_close_matches(names, self.typed(c), 1, 0.6)
        return Advice(f"`{name}` has no field `{names}`.", f"Do you mean `{near[0]}`?" if near else f"Its fields are {_list(self.typed(c))}.") if self.is_data(c) else None

    def missing_value(self, name: str, names: str) -> Advice | None:
        return self.made(name, "missing", names)

    def unknown_field(self, name: str, field: str) -> Advice | None:
        return self.made(name, "keyword", field)

    def not_ready(self, name: str, names: str) -> Advice | None:
        """Can't instantiate abstract class: a child has forgotten a method."""
        names, c = re.findall(r"'(\w+)'", names), self.classes.get(name)
        near = difflib.get_close_matches(names[0], self.methods(c), 1, 0.75) if c is not None else []
        return Advice(f"The parent says that every child needs its own {_list(names)}, and `{name}` has none.",
                      f"It has a `{near[0]}`. Is that a typing mistake?" if near else f"Write `def {names[0]}(self):` in `{name}`.")

    # ------------------------------------------------------------ calling a method
    def object_first(self, cls: str, f: str, *_) -> Advice | None:
        """fee() takes 0 positional arguments but 1 was given: the def has no self."""
        c = next((k for k in self.classes.values() if k.name == cls and f in self.methods(k)), None)
        if c is None:
            return self.too_many_fields(cls) if f == "__init__" else None           # @dataclass has written this __init__
        d = self.methods(c)[f]
        if d.decorator_list or d.args.args and d.args.args[0].arg in ("self", "cls"):
            return self.too_many_fields(cls) if f == "__init__" else None
        return Advice(f"Python always hands over the object as the first value, but `{f}` has no place for it.", f"Write `{self.head(d, 'self')}` in line {d.lineno}.")

    def too_many_fields(self, name: str) -> Advice | None:
        c, m = self.classes.get(name), re.search(r"takes (?:from \d+ to )?(\d+) .*? but (\d+)", self.msg)
        if c is None or not m:
            return None
        takes, got = int(m.group(1)) - 1, int(m.group(2)) - 1
        return Advice(f"`{name}(…)` takes {'no value' if not takes else 'one value' if takes == 1 else f'{takes} values'}, but here it gets {got}.",
                      f"Compare the round brackets with {f'the fields of `{name}`' if self.is_data(c) else 'the ones after `def __init__`'}. Is a comma too many here?")

    def on_class(self, cls: str, f: str) -> Advice | None:
        """fee() missing 1 required positional argument: 'self'"""
        if cls not in self.classes:
            return None
        call = self.call()
        who = self.src(call.func.value) if call is not None and isinstance(call.func, ast.Attribute) else ""
        if who in self.classes:
            return Advice(f"`{who}` is the class, and `{f}` needs an object of it.", f"Make one first, with round brackets: `{who}(…).{f}()`.")
        # somebody put the class itself into a list or a name, and forgot its brackets
        bare = next((n for n in ast.walk(self.tree) if isinstance(n, ast.Name) and n.id in self.classes and isinstance(self.up.get(n), (ast.List, ast.Tuple, ast.Assign, ast.Dict))), None)
        if bare is not None:
            return Advice(f"`{who or 'This'}` is the class `{bare.id}` itself, and not an object of it.", f"In line {bare.lineno}, make an object, with round brackets: `{bare.id}(…)`.")
        return Advice(f"`{who or 'This'}` is a class, and `{f}` needs an object of it.", "Look at the line that gives it its value: the round brackets after the class are missing.")

    # ------------------------------------------------------------ AttributeError
    def no_field(self, name: str, a: str) -> Advice | None:
        """'BlueKettle' object has no attribute 'month'"""
        family = self.family(name)
        if not family:
            return None
        lost = next((n for n in self.tree.body if isinstance(n, ast.FunctionDef) and n.name == a and n.args.args and n.args.args[0].arg == "self"), None)
        if lost is not None:
            above = [k for k in self.classes.values() if k.lineno < lost.lineno]
            return Advice(f"`{a}` doesn't belong to a class: its `def` in line {lost.lineno} starts at the left edge.",
                          f"Move the whole method four spaces to the right{f', under `class {above[-1].name}`' if above else ''}. In VS Code, mark its lines, and press **Tab**.", self.spot_of(lost.args.args[0]))
        inits = [k for k in family if "__init__" in self.methods(k)]
        if inits:
            first = self.methods(inits[0])["__init__"]
            waiting = next((k for k in inits[1:] if a in self.stored(self.methods(k)["__init__"])), None)
            if waiting is not None and "super()" not in ast.unparse(first):
                needs = ", ".join(x.arg for x in self.methods(waiting)["__init__"].args.args[1:])
                return Advice(f"`{inits[0].name}` has its own `__init__`, so the one of its parent doesn't run anymore. And that one makes `{a}`.",
                              f"Call it in the first line of your `__init__`: `super().__init__({needs})`.")
            for k in inits:
                d = self.methods(k)["__init__"]
                kept = next((n for n in ast.walk(d) if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == a for t in n.targets)), None)
                if kept is not None:
                    return Advice(f"In line {kept.lineno}, `{a}` is only a name inside of `__init__`. When it ends, the name is gone, and the object never gets it.",
                                  f"Write `self.{a} = {ast.unparse(kept.value)}`.", self.spot_of(kept))
                if a in [x.arg for x in d.args.args]:
                    return Advice(f"`__init__` gets a `{a}`, but it doesn't keep it.", f"Write `self.{a} = {a}` in `__init__`.")
        known = sorted({x for k in family for x in (*self.methods(k), *self.fields(k)) if not x.startswith("__")})
        said = re.search(r"Did you mean: '(\w+)'", self.msg)
        near = [said.group(1)] if said else difflib.get_close_matches(a, known, 1, 0.7)
        who = self.node.value if isinstance(self.node, ast.Attribute) else self.node.func.value if isinstance(self.node, ast.Call) and isinstance(self.node.func, ast.Attribute) else None
        this = f"{self.show(who, 'This')} is {_article(name)} `{name}`"
        if near:
            return Advice(f"{this}, and it has no `.{a}`.", f"Do you mean `.{near[0]}`?")
        other = next((k for k in self.classes.values() if k not in family and (a in self.methods(k) or a in self.fields(k))), None)
        if other is not None and not family[0].bases and other.lineno < family[0].lineno and not self.is_data(other):
            return Advice(f"{this}. `{a}` belongs to `{other.name}`, and `{name}` isn't a child of it.", f"Write `class {name}({other.name}):`.")
        if known:
            return Advice(f"{this}, and it has no `.{a}`. It has {_list(known[:6])}.", f"Is it a typing mistake? A new field is made in `__init__`: `self.{a} = …`." if not self.is_data(family[0]) else "Is it a typing mistake, or a field that's missing in the class?")
        return None

    def class_itself(self, name: str, a: str) -> Advice | None:
        """type object 'super' has no attribute 'fee'"""
        if name == "super":
            return Advice("`super` needs its round brackets. Only then, it's the parent.", f"Write `super().{a}(…)`." if not isinstance(self.up.get(self.node), ast.Call) or self.up[self.node].args else f"Write `super().{a}()`.")
        if name not in self.classes:
            return None
        if any(a in self.fields(k) for k in self.family(name)):
            return Advice(f"`{name}` is the class. Only an object of it has a `{a}`.", f"Make one first, with round brackets: `{name}(…)`.")
        near = difflib.get_close_matches(a, {x for k in self.family(name) for x in (*self.methods(k), *self.fields(k))}, 1, 0.7)
        return Advice(f"The class `{name}` has no `{a}`.", f"Do you mean `{near[0]}`?" if near else "Is there a typing mistake?")

    # ------------------------------------------------------------ forgotten brackets, `return` and `[…]`
    def with_point(self, t: str) -> Advice | None:
        """'Round' object is not subscriptable: r["stake"]"""
        n = self.node
        if t not in self.classes or not isinstance(n, ast.Subscript):
            return None
        key = n.slice.value if isinstance(n.slice, ast.Constant) and isinstance(n.slice.value, str) else ""
        return Advice(f"{self.show(n.value, 'This')} is {_article(t)} `{t}`, and not a dictionary. You get its fields with a point.", f"Write `{self.src(n.value) or 'x'}.{key or '…'}`.")

    def no_loop(self, t: str) -> Advice | None:
        """'Round' object is not iterable: a method with return and not yield."""
        n = self.stmt.iter if isinstance(self.stmt, ast.For) else self.node
        if t not in self.classes or not isinstance(n, ast.Call):
            return None
        name = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
        for d in ast.walk(self.tree):
            if isinstance(d, ast.FunctionDef) and d.name == name:
                end = next((r for loop in ast.walk(d) if isinstance(loop, (ast.For, ast.While)) for r in ast.walk(loop)
                            if isinstance(r, ast.Return) and isinstance(r.value, ast.Call) and ast.unparse(r.value.func) == t), None)
                if end is not None:
                    row = self.starts[end.lineno - 1] + end.col_offset
                    return Advice(f"`{name}` gives back only one `{t}`: `return` ends the method, although the loop isn't finished.", f"Write `yield` instead of `return` in line {end.lineno}.", (row, row + 6))
        return None

    def forgotten_yield(self, n) -> Advice | None:
        """`self.rounds()` is None: the method makes something, and nobody gets it."""
        if not isinstance(n, ast.Call) or not isinstance(n.func, ast.Attribute):
            return None
        for d in (m for c in self.classes.values() for name, m in self.methods(c).items() if name == n.func.attr):
            if any(isinstance(x, (ast.Return, ast.Yield, ast.YieldFrom)) for x in ast.walk(d)) or any(isinstance(x, ast.Raise) for x in d.body):
                continue
            made = next((x for x in ast.walk(d) if isinstance(x, ast.Expr) and isinstance(x.value, ast.Call) and ast.unparse(x.value.func) in self.classes), None)
            who = f"`{self.src(n) or d.name + '()'}` is `None`. That means \"nothing\"."
            if made is not None:
                f, row = ast.unparse(made.value.func), self.starts[made.lineno - 1] + made.col_offset
                return Advice(f"{who} The method makes {_article(f)} `{f}` in line {made.lineno}, but doesn't give it back.", f"Write `yield` before it: `yield {f}(…)`.", (row, row + len(f)))
            return Advice(f"{who} The method `{d.name}` in line {d.lineno} has no `return` and no `yield`.", "Give the result back with `return`, or every single one with `yield`.")
        return None

    def not_called(self, n) -> Advice | None:
        """A method without its round brackets, where a value should be."""
        if n is None:
            return None
        parts = n.args if isinstance(n, ast.Call) else [n]
        for x in parts:
            v = x if isinstance(x, ast.Attribute) else self.source_of(x) if isinstance(x, ast.Name) else None
            if isinstance(v, ast.Attribute) and any(v.attr in self.methods(k) for k in self.classes.values()):
                where = "" if v is x else f" in line {v.lineno}"
                return Advice(f"`{self.src(x) or v.attr}` is a method that hasn't done its work yet.", f"Write its round brackets{where}: `{self.src(v) or v.attr}()`.")
            if isinstance(x, ast.Call) and ast.unparse(x) == "super()":
                f = self.function()
                return Advice("`super()` alone is the parent, and not a value.", f"Say what the parent should do: `super().{f.name if f is not None else '…'}()`.")
        return None

    def small_name(self, f: str) -> Advice | None:
        """round(round_id=…) and not Round(…)"""
        own = next((c for c in self.classes if c.lower() == f and c != f), None)
        return Advice(f"`{f}` is a function of Python. Your class is called `{own}`, with a capital letter.", f"Write `{own}(…)`.") if own and self.call() is not None and self.call().keywords else None

    # ------------------------------------------------------------ dataclasses
    def field_order(self, without: str, before: str) -> Advice | None:
        node = next((n for c in self.classes.values() for n in c.body if isinstance(n, ast.AnnAssign) and getattr(n.target, "id", "") == before and n.value is not None), None)
        return Advice(f"`{before}` has a default value, and `{without}` comes after it without one. Then nobody knows which value belongs to which field.",
                      f"Move `{before}` to the end of the class, or give `{without}` a default value, too.", self.spot_of(node) if node is not None else None)

    def shared_default(self, kind: str, name: str) -> Advice | None:
        node = next((n for c in self.classes.values() for n in c.body if isinstance(n, ast.AnnAssign) and getattr(n.target, "id", "") == name), None)
        return Advice(f"All objects would share this one {'dictionary' if kind == 'dict' else kind}. When one of them changes it, it changes for everybody.",
                      f"Write `{name}: {kind} = field(default_factory={kind})`, and at the top `from dataclasses import dataclass, field`.", self.spot_of(node) if node is not None else None)

    def frozen(self, name: str) -> Advice | None:
        return Advice(f"This dataclass is `frozen`: nobody can change its `{name}` after the object is made.", f"Make a new object with the other value: `replace(x, {name}=…)`, from `dataclasses`. Or delete `frozen=True`.")

    # ------------------------------------------------------------ raise NotImplementedError
    def your_job(self) -> Advice | None:
        """The parent's method that only says: every child writes its own."""
        c, f = self.around(self.stmt), self.function()
        if c is None or f is None or "NotImplementedError" not in ast.unparse(self.stmt):
            return None
        children = [k for k in self.classes.values() if k is not c and c in self.family(k.name)]
        without = next((k for k in children if not any(f.name in self.methods(x) for x in self.family(k.name) if x is not c)), None)
        if without is not None:
            near = difflib.get_close_matches(f.name, self.methods(without), 1, 0.75)
            return Advice(f"`{without.name}` has no `{f.name}` of its own. So Python took the one of `{c.name}`, and that one only raises this error.",
                          f"It has a `{near[0]}`. Is that a typing mistake?" if near else f"Write `def {f.name}(self):` in `{without.name}`.")
        made = next((n for n in ast.walk(self.tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == c.name), None)
        if made is not None:
            return Advice(f"In line {made.lineno}, you make an object of `{c.name}` itself. But the parent only has the rules, and no `{f.name}`.",
                          f"Take one of its children, like `{children[0].name}(…)`." if children else f"Write a child with its own `{f.name}`, and make an object of that one.")
        return None


# They come before the general rules. A rule that gives back None leaves the error to them.
RULES = [(re.compile(rule, re.S), call) for rule, call in [
    (r"^NameError: name '(\w+)' is not defined", "own_name"),
    (r"^TypeError: (\w+)\(\) takes no arguments", "no_values"),
    (r"^TypeError: (\w+)\.__init__\(\) missing \d+ required (?:positional|keyword-only) arguments?: (.*)", "missing_value"),
    (r"^TypeError: (\w+)\.__init__\(\) got an unexpected keyword argument '(\w+)'", "unknown_field"),
    (r"^TypeError: (\w+)\.(\w+)\(\) takes (?:from \d+ to )?\d+ positional arguments? but \d+", "object_first"),
    (r"^TypeError: (\w+)\.(\w+)\(\) missing \d+ required positional arguments?: 'self'", "on_class"),
    (r"^TypeError: Can't instantiate abstract class (\w+) .*? methods? (.*)", "not_ready"),
    (r"^TypeError: (\w+)\(\) (?:takes at most \d+ keyword|got an unexpected keyword|missing required argument)", "small_name"),
    (r"^AttributeError: type object '(\w+)' has no attribute '(\w+)'", "class_itself"),
    (r"^AttributeError: '(\w+)' object has no attribute '(\w+)'", "no_field"),
    (r"^TypeError: '(\w+)' object is not subscriptable", "with_point"),
    (r"^TypeError: '(\w+)' object is not iterable", "no_loop"),
    (r"^TypeError: non-default argument '(\w+)' follows default argument '(\w+)'", "field_order"),
    (r"^ValueError: mutable default <class '(\w+)'> for field (\w+) is not allowed", "shared_default"),
    (r"^(?:dataclasses\.)?FrozenInstanceError: cannot (?:assign to|delete) field '(\w+)'", "frozen"),
]]
# The explanations that also hold when Python stops inside of its own dataclasses.
FAR = {"field_order", "shared_default", "frozen"}
