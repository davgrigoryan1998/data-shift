"""Reads the classes in the player's `pipelines/studio_fees.py` (task 2.C), for the family tree in the guide and for the check.

It only reads the text of the file, and never runs it: the page asks again whenever the player comes back to the window.
"""
from __future__ import annotations

import ast
import difflib
from typing import NamedTuple

from .paths import ROOT
from .tools import studio_files

SCRIPT = "pipelines/studio_fees.py"
RECORD, PARENT = "Round", "Studio"
CHILDREN = {"BlueKettle": "blue_kettle", "PaperLantern": "paper_lantern", "TinyComet": "tiny_comet", "OwlAndOak": "owl_and_oak"}
FIELDS = ("round_id", "stake", "win", "cancelled")


class Class(NamedTuple):
    parent: str             # the first name in the brackets, or nothing
    fields: list[tuple[str, str]]          # the lines `name: type` and `name = value`, right under the class: [("stake", "Decimal")]
    methods: list[str]
    lines: int              # how much code it is, without comments and empty lines
    data: bool              # with @dataclass
    asks_parent: list[str]  # the methods that call super()
    calls: dict[str, list[str]]             # which methods of the same object each method calls: {"fee": ["rounds"]}
    values: dict[str, str]  # {"name": "Blue Kettle", "share": "0.12"}


def _calls_super(f: ast.AST) -> bool:
    return any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "super" for n in ast.walk(f))


def _own_calls(f: ast.AST) -> list[str]:
    return [n.func.attr for n in ast.walk(f) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
            and isinstance(n.func.value, ast.Name) and n.func.value.id == "self"]


def _constant(node: ast.AST | None) -> str | None:
    """The text of `"Blue Kettle"`, `0.12` or `Decimal("0.12")`."""
    if isinstance(node, ast.Call) and len(node.args) == 1:
        node = node.args[0]
    return str(node.value) if isinstance(node, ast.Constant) else None


def _name(node: ast.AST) -> str:
    """dataclass, dataclasses.dataclass and dataclass(frozen=True) are all the same here."""
    node = node.func if isinstance(node, ast.Call) else node
    return node.attr if isinstance(node, ast.Attribute) else node.id if isinstance(node, ast.Name) else ""


def classes(source: str) -> dict[str, Class]:
    """Every class of the file, in its order. A SyntaxError goes to the one who asks."""
    rows, found = source.splitlines(), {}
    for c in ast.parse(source).body:
        if not isinstance(c, ast.ClassDef):
            continue
        fields = [(n.target.id, ast.unparse(n.annotation)) for n in c.body if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name)]
        fields += [(t.id, "") for n in c.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)]
        methods = [n for n in c.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
        values = {t.id: v for n in c.body if isinstance(n, (ast.Assign, ast.AnnAssign)) and (v := _constant(n.value)) is not None
                  for t in (n.targets if isinstance(n, ast.Assign) else [n.target]) if isinstance(t, ast.Name)}
        first = min([c.lineno, *(d.lineno for d in c.decorator_list)])
        found[c.name] = Class(_name(c.bases[0]) if c.bases else "", fields, [m.name for m in methods],
                              sum(1 for row in rows[first - 1:c.end_lineno] if row.strip() and not row.strip().startswith("#")),
                              any(_name(d) == "dataclass" for d in c.decorator_list), [m.name for m in methods if _calls_super(m)],
                              {m.name: _own_calls(m) for m in methods}, values)
    return found


def family() -> dict:
    """What the picture draws: the classes that the task asks for, and the file's syntax error, if it has one."""
    file = ROOT / SCRIPT
    if not file.is_file() or file.stat().st_size > 100_000:
        return {"classes": {}, "error": None}
    try:
        found = classes(file.read_text(encoding="utf-8-sig"))
    except SyntaxError as exc:
        return {"classes": {}, "error": f"Python can't read line {exc.lineno} of your file: {exc.msg}." if exc.lineno else f"Python can't read your file: {exc.msg}."}
    except (UnicodeDecodeError, ValueError):
        return {"classes": {}, "error": "The game can't read your file. Save it in VS Code with the encoding UTF-8."}
    wanted = [RECORD, PARENT, *CHILDREN]
    return {"error": None, "classes": {k: found[k]._asdict() for k in wanted if k in found},
            "others": [k for k in found if k not in wanted]}


# ------------------------------------------------------------------ the three old scripts, line by line

def stripes() -> list[list[dict]]:
    """The three scripts side by side. Every row has one line of each: {"text", "kind"}. The kinds: same (in all three), other (the same job
    in other words), fix (the repaired bug), hole (a script without the repair) and gap (nothing, and nothing is missing)."""
    texts = {k: v.rstrip("\n").split("\n") for k, v in studio_files.OLD.items()}
    keys = list(texts)
    most = max(texts, key=lambda k: len(texts[k]))
    rows = [{most: line} for line in texts[most]]
    for k in keys:
        if k == most:
            continue
        at = 0
        for i, line in _pairs(texts[most], texts[k]):
            if i is None:
                rows.insert(at, {k: line})
                at += 1
            else:
                rows[i][k] = line
                at = i + 1
    out = []
    for row in rows:
        same, fix = len(row) == len(keys) and len(set(row.values())) == 1, any("cancelled" in t or t.strip() == "continue" for t in row.values())
        out.append([{"text": row.get(k, ""), "kind": ("hole" if fix else "gap") if k not in row else "fix" if fix else "same" if same else "other"} for k in keys])
    return out


def _pairs(a: list[str], b: list[str]) -> list[tuple[int | None, str]]:
    """For each line of b its partner in a: the same line, or the one that looks most like it between two that are the same."""
    out: list[tuple[int | None, str]] = []
    for tag, a1, a2, b1, b2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        free = list(range(a1, a2))
        for line in b[b1:b2]:
            if tag == "equal":
                out.append((free.pop(0), line))
                continue
            near = max(free, key=lambda i: (difflib.SequenceMatcher(None, a[i], line).ratio(), -i), default=None)
            out.append((near, line))
            free = [i for i in free if near is not None and i > near]
    return out
