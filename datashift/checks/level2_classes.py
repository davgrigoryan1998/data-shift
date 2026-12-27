"""The check of task 2.C: one program with classes for all game studios.

It uses a copy of the player's `pipelines/studio_fees.py` in a temporary folder, with files for other months. The player's own files are only read."""
from __future__ import annotations

import ast
import csv
import json
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from .. import studios
from ..paths import ROOT
from ..tools import studio_files
from . import python_task
from .base import Report

SCRIPT, RESULT = studios.SCRIPT, "data/lake/studio_fees.csv"
COLUMNS = ["studio", "month", "fee"]
OTHER, BUSY, SECONDS = "2027-01", "2027-02", 30         # two months that the player has never seen. In BUSY, even Owl & Oak gets more than 500 euros
ROUNDS = {studio_files.MONTH: 900, OTHER: 1_500, BUSY: 12_000}
FIFTH = "Fog & Fern"

# A program of the game that uses the player's classes. What it finds goes into a file, because the player's own prints go to the screen.
PROGRAM = '''
import dataclasses, json, sys
from decimal import Decimal
sys.path.insert(0, "pipelines")
notes, what, *more = sys.argv[1:]
seen = {}

def tell(**new):
    seen.update(new)
    with open(notes, "w", encoding="utf-8") as f:
        json.dump(seen, f)

import studio_fees as mine
tell(imported=True)

def kind(v):
    return type(v).__name__

if what == "round":
    fields = getattr(mine.Round, "__dataclass_fields__", None) or {}
    missing = dataclasses.MISSING
    tell(fields=list(fields), needed=[k for k, f in fields.items() if f.default is missing and f.default_factory is missing])
    try:
        mine.Round("x-1", Decimal("1.00"), Decimal("0.00"))
        tell(forgotten="allowed")
    except TypeError as exc:
        tell(forgotten=str(exc))

if what == "fifth":
    class FogAndFern(mine.Studio):
        name = "Fog & Fern"
        share = Decimal("0.20")

        def rounds(self):
            for n, stake, win, cancelled in ROWS:
                yield mine.Round(round_id=n, stake=Decimal(stake), win=Decimal(win), cancelled=cancelled)

    ROWS = [("ff-1", "10.00", "0.00", False), ("ff-2", "5.00", "7.25", False), ("ff-3", "40.00", "0.00", True), ("ff-4", "2.31", "0.00", False)]
    fee = FogAndFern("2027-01").fee()
    tell(fee=str(fee), kind=kind(fee))

if what == "child":
    name, month = more
    studio = getattr(mine, name)(month)
    tell(name=str(getattr(studio, "name", "")), share=str(getattr(studio, "share", "")), is_child=isinstance(studio, mine.Studio))
    rounds = studio.rounds()
    tell(rounds=kind(rounds))
    rows = list(rounds)
    first = rows[0] if rows else None
    tell(count=len(rows), of=kind(first))
    if first is not None:
        tell(kinds={k: kind(getattr(first, k)) for k in ("stake", "win", "cancelled")}, value=repr(first.cancelled))
        tell(cancelled=sum(1 for r in rows if r.cancelled), ids=[str(rows[0].round_id), len({r.round_id for r in rows})])
        try:
            tell(stakes=str(sum((r.stake for r in rows if not r.cancelled), Decimal("0"))), wins=str(sum((r.win for r in rows if not r.cancelled), Decimal("0"))))
        except TypeError:
            pass            # they aren't numbers. `kinds` says it
    fee = studio.fee()
    tell(fee=str(fee), kind=kind(fee))
'''


class Try(NamedTuple):
    run: python_task.Run
    seen: dict


def _try(folder: Path, n: int, *args: str) -> Try:
    notes = folder / f"notes-{n}.json"
    run = python_task.run_python("-c", PROGRAM, str(notes), *args, cwd=folder, seconds=SECONDS)
    try:
        return Try(run, json.loads(notes.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return Try(run, {})


@lru_cache(maxsize=1)
def november() -> dict[str, studio_files.Month]:
    """What the player's own files say. They're always the same."""
    with tempfile.TemporaryDirectory(prefix="datashift-", ignore_cleanup_errors=True) as tmp:
        return {key: studio_files.write(Path(tmp), key) for key in studio_files.STUDIOS}


def _euros(d: Decimal) -> str:
    return f"{d:,.2f}"


def _number(text: str) -> Decimal | None:
    try:
        return Decimal(text.strip())
    except InvalidOperation:
        return None


# ------------------------------------------------------------------ what's wrong

def _why(t: Try) -> str:
    """Why Python stopped. If it stopped in the game's own program, no line of the player's file is to blame, so look for the usual reason."""
    if "positional argument" in t.run.err and not t.run.stopped:
        for c in ast.walk(ast.parse((ROOT / SCRIPT).read_text(encoding="utf-8-sig"))):
            for m in c.body if isinstance(c, ast.ClassDef) else ():
                if isinstance(m, ast.FunctionDef) and not m.decorator_list and [a.arg for a in m.args.args][:1] != ["self"]:
                    return (f"In line {m.lineno}, the method `{m.name}` of `{c.name}` has no `self`. Python always hands over the object as the first value. "
                            f"Write `def {m.name}({', '.join(['self', *(a.arg for a in m.args.args)])}):`.")
    return python_task.why(t.run, SCRIPT)


FIELDS_FIRST = "First, `Round` needs exactly the four fields from step 2."


def _round(t: Try) -> str:
    seen = t.seen
    if "fields" not in seen:
        return _why(t)
    if not seen["fields"]:
        return "`Round` has no fields that Python knows. Is `@dataclass` above `class Round:`, and does every field have a type, like `stake: Decimal`?"
    missing = [f for f in studios.FIELDS if f not in seen["fields"]]
    if missing:
        return f"`Round` has no field {' and no field '.join(f'`{f}`' for f in missing)}. Use the four names from step 2, so that everybody calls the same thing the same."
    more = [f for f in seen["needed"] if f not in studios.FIELDS]
    if more:
        return f"`Round` also needs `{more[0]}`, but not every studio has that. Leave the field out, or give it a default value."
    if seen["forgotten"] == "allowed":
        return "The game made a `Round` without `cancelled`, and nobody complained. Leave out the default value: write `cancelled: bool`, and nothing behind it."
    return ""


def _fifth(t: Try) -> str:
    """The parent's own rules, with a studio of the game."""
    seen = t.seen
    if "fee" not in seen:
        return FIELDS_FIRST if "Round.__init__()" in t.run.err else _why(t)
    fee, right, wrong = _number(seen["fee"]), Decimal("2.01"), Decimal("10.01")
    if seen["kind"] == "NoneType":
        return "`fee` gives back nothing. Its last line should start with `return`."
    if fee == right and seen["kind"] == "Decimal":
        return ""
    if seen["kind"] != "Decimal":
        return f"`fee` gives back a `{seen['kind']}`, and not a `Decimal`. Money needs exact numbers: start with `lost = Decimal(\"0\")`."
    if fee == wrong:
        return "The game's studio had one cancelled round, and your `Studio` wants a fee for it. The rule belongs into `fee`: `if not r.cancelled:`."
    if fee is not None and round(fee, 2) == right:
        return f"`fee` gives back `{seen['fee']}`. Round it to two digits: `round(lost * self.share, 2)`."
    return (f"The game made a fifth studio with a share of 0.20. Its players lost 10.06 euros, so the fee is 2.01, but your `Studio` says {seen['fee']}. "
            "Add up `r.stake - r.win` for each round that isn't cancelled, and multiply the sum by `self.share`.")


def _child(name: str, t: Try, right: studio_files.Month, november_: studio_files.Month, parent_works: bool) -> str:
    """What's wrong with one of the four children, in one sentence. Empty if nothing is."""
    seen, key = t.seen, studios.CHILDREN[name]
    studio = studio_files.STUDIOS[key]
    if not seen.get("is_child", True):
        return f"`{name}` isn't a child of `Studio`. Write `class {name}(Studio):`."
    if "rounds" not in seen or "count" not in seen:
        if seen.get("rounds") == "NoneType":
            return "`rounds` gives back nothing. Use `yield Round(…)` inside the loop."
        if seen.get("rounds") == "Round":
            return "`rounds` gives back only the first round, and ends there. Write `yield` instead of `return`."
        return _why(t)
    if seen["name"] != studio.name:
        return (f"Its `name` is `{seen['name']}`. It should be `{studio.name}`." if seen["name"] else
                f"It has no name of its own. Write `name = \"{studio.name}\"` right under `class {name}(Studio):`.")
    if not seen["count"]:
        return "`rounds` gives back no rounds at all. Is the `yield` inside the loop?"
    if seen["of"] != "Round":
        return f"`rounds` should give back objects of `Round`, and not a `{seen['of']}`. Write `yield Round(…)`."
    if seen["count"] == november_.rounds != right.rounds:
        return f"The game asked for {OTHER}, but `{name}` still read the file of November. Put `self.month` into the name of the file, with an `f` before the text."
    if seen["count"] == right.rounds - right.cancelled:
        return "It leaves out the cancelled rounds. But that rule belongs into `Studio`, once for everybody. Here, give back every round, and only say if it's `cancelled`."
    if seen["count"] != right.rounds:
        return f"The game's file has {right.rounds:,} rounds, but `rounds` gives back {seen['count']:,}." + (" Is the `yield` inside the loop?" if seen["count"] == 1 else "")
    if "kinds" not in seen:
        return FIELDS_FIRST
    if seen["kinds"]["cancelled"] != "bool":
        return f"`cancelled` should be `True` or `False`, but it's `{seen['value']}`. Ask a question with `==`."
    bad = next((f for f in ("stake", "win") if seen["kinds"][f] != "Decimal"), None)
    if bad:
        return f"`{bad}` is a `{seen['kinds'][bad]}`, and not a `Decimal`. Put `Decimal(…)` around the text from the file."
    if seen["cancelled"] != right.cancelled:
        word = {"blue_kettle": "`cancelled` in the column `state`", "tiny_comet": "`VOID` in the column `status`", "owl_and_oak": "`refunded` in `result`",
                "paper_lantern": "`true` in `cancelled`"}[key]
        got = "none" if not seen["cancelled"] else "all" if seen["cancelled"] == right.rounds else f"{seen['cancelled']:,}"
        return f"In the game's file, {right.cancelled} rounds are cancelled, but your class says {got}. Look for {word}."
    if seen["ids"][1] != right.rounds:
        return "Every round has its own `round_id` in the file, but your rounds don't. Which column has the number of the round?"
    stakes, wins = Decimal(seen["stakes"]), Decimal(seen["wins"])
    for what, got, want in (("stake", stakes, right.stakes), ("win", wins, right.wins)):
        if got == want * 100:
            return f"`{what}` is 100 times too big. The file has cents: divide by 100."
        if got * 100 == want:
            return f"`{what}` is 100 times too small. This file has euros, and not cents."
    if (stakes, wins) == (right.wins, right.stakes):
        return "`stake` and `win` are the wrong way round."
    if stakes != right.stakes or wins != right.wins:
        what = "stake" if stakes != right.stakes else "win"
        return f"`{what}` isn't right. Which column of the file is it?"
    if Decimal(str(_number(seen["share"]) or 0)) != studio.share:
        return f"Its `share` is `{seen['share']}`. It should be `Decimal(\"{studio.share}\")`."
    if "fee" not in seen and parent_works:          # otherwise, the line about the parent already says why
        return _why(t)
    return ""


def _owl(little: Try, busy: Try, right: tuple[studio_files.Month, studio_files.Month]) -> str:
    """The rule that only one child has."""
    for t in (little, busy):
        if "fee" not in t.seen:
            return _why(t)
    low, high = (_number(t.seen["fee"]) for t in (little, busy))
    share = studio_files.STUDIOS["owl_and_oak"].share
    normal = round((right[0].stakes - right[0].wins) * share, 2)
    if (low, high) == (Decimal("500"), right[1].fee):
        return ""
    if (low, high) == (Decimal("500"), Decimal("500")):
        return f"In {BUSY}, their share is {_euros(right[1].fee)} euros, but your class still says 500. It's **at least** 500: take the bigger number with `max`."
    if low == normal and high == right[1].fee:
        return f"In {OTHER}, your class says {_euros(normal)} euros. But the contract says at least 500 euros a month. Give `OwlAndOak` its own `fee`, like in step 6."
    if low == normal and high == Decimal("500"):
        return "It takes the smaller number. `min` gives back the smaller one of two numbers, and `max` the bigger one."
    return f"In {OTHER}, it should be 500 euros, and in {BUSY} {_euros(right[1].fee)}. Your class says {little.seen['fee']} and {busy.seen['fee']}."


def _one_place(found: dict[str, studios.Class]) -> str:
    """The rule about the fee is only in the parent."""
    if studios.PARENT not in found:
        return "There's no class `Studio` yet. That's step 4."
    if "fee" not in found[studios.PARENT].methods:
        return "`Studio` has no method `fee`. Is it moved to the right, so that it belongs to the class?"
    own = [k for k in studios.CHILDREN if k in found and "fee" in found[k].methods]
    copied = [k for k in own if k != "OwlAndOak"]
    if copied:
        return f"`{copied[0]}` has a `fee` of its own. Delete it: the one of the parent does the same, and there's only one place to repair."
    if own and "fee" not in found["OwlAndOak"].asks_parent:
        return "`OwlAndOak` works out its fee without the parent. Ask it with `super().fee()`, and nobody has to copy the rule."
    missing = [k for k in studios.CHILDREN if k not in found]
    return f"There's no class {' and no class '.join(f'`{k}`' for k in missing)} yet." if missing else ""


def _result(path: Path) -> str:
    """What's wrong with the player's own file. Empty if nothing is."""
    if not path.is_file():
        return "The file isn't there yet. Run `python pipelines/studio_fees.py` (step 5)."
    try:
        with path.open(newline="", encoding="utf-8-sig") as file:
            rows = [[c.strip() for c in r] for r in csv.reader(file) if any(c.strip() for c in r)]
    except (UnicodeDecodeError, csv.Error):
        return "It isn't a text file with commas. Write it like in step 5, with `encoding=\"utf-8\"`."
    if not rows or rows[0] != COLUMNS:
        return f"Its first line should be `{','.join(COLUMNS)}`."
    right = {studio_files.STUDIOS[k].name: m for k, m in november().items()}
    got = {}
    for r in rows[1:]:
        if len(r) != len(COLUMNS):
            return f"The row `{','.join(r)}` has {len(r)} values, but there are {len(COLUMNS)} columns."
        if r[0] not in right:
            return f"There's no studio with the name `{r[0]}`."
        if r[0] in got:
            return f"`{r[0]}` is there twice. There should be one row for each studio."
        if r[1] != studio_files.MONTH:
            return f"The month of `{r[0]}` is `{r[1]}`, and not `{studio_files.MONTH}`."
        got[r[0]] = r[2]
    lost = [n for n in right if n not in got]
    if lost:
        return f"There's no row for {' and '.join(f'`{n}`' for n in lost)}. Is the class in the list in `main`? Then run the file again."
    for name, m in right.items():
        fee = _number(got[name])
        if fee != m.fee:
            why = (" That's the old number, with the cancelled rounds." if fee == m.wrong else
                   " That's less than the contract says. Do you run the file again after step 6?" if name == "Owl & Oak" and fee is not None and fee < m.fee else
                   " After a change in your script, run it again.")
            return f"`{name}` gets {_euros(m.fee)} euros for November, and not {got[name] or 'nothing'}.{why}"
    return ""


# ------------------------------------------------------------------ the check

def _folder(tmp: Path) -> dict[tuple[str, str], studio_files.Month]:
    """A project folder with the player's script, and files for three months that the player doesn't have."""
    (tmp / "pipelines").mkdir()
    for f in (ROOT / "pipelines").glob("*.py"):
        shutil.copy(f, tmp / "pipelines" / f.name)
    (tmp / "data" / "lake").mkdir(parents=True)
    return {(key, month): studio_files.write(tmp, key, month, rounds, seed=7) for key in studio_files.STUDIOS for month, rounds in ROUNDS.items()
            if month != BUSY or key == "owl_and_oak"}


def studio_fees(ctx) -> Report:
    """2.C: a dataclass, a parent with the rules, and four children that only read their own files."""
    rep = Report()
    files = [studio_files.path(k) for k in studio_files.STUDIOS]
    missing = [f for f in files if not (ROOT / f).is_file()]
    rep.check("The files of the four studios are there", not missing, f"`{missing[0]}` isn't there. Run `python -m datashift.tools.studio_files` (step 1)." if missing else "")
    path = python_task.find_script(rep, SCRIPT)
    if not path:
        return rep

    with tempfile.TemporaryDirectory(prefix="datashift-", ignore_cleanup_errors=True) as name:
        tmp = Path(name)
        try:
            right = _folder(tmp)
        except OSError as exc:
            rep.fail("Another program can use your classes", f"The game couldn't make a copy of your script: {exc}")
            return rep
        first = _try(tmp, 0, "nothing")
        ran = (tmp / RESULT).is_file()
        if not first.seen.get("imported"):
            rep.fail("Another program can use your classes", python_task.why(first.run, SCRIPT))
            return rep
        rep.check("Another program can use your classes", not ran, "The game only wanted to use your classes, but your whole program ran. "
                  "Does the last part of your file start with `if __name__ == \"__main__\":`?" if ran else "")
        found = studios.classes(path.read_text(encoding="utf-8-sig"))

        jobs = [("round",), ("fifth",), *(("child", k, OTHER) for k in studios.CHILDREN if k in found), *([("child", "OwlAndOak", BUSY)] if "OwlAndOak" in found else [])]
        jobs = [j for j in jobs if (j[0] != "round" or studios.RECORD in found) and (j[0] == "round" or {studios.RECORD, studios.PARENT} <= found.keys())]
        with ThreadPoolExecutor(4) as some:
            tries = dict(zip(jobs, some.map(lambda x: _try(tmp, x[0], *x[1]), enumerate(jobs, 1))))

    wrong = _round(tries[("round",)]) if studios.RECORD in found else "There's no class `Round` in your file. That's step 2."
    rep.check("Nobody can make a `Round` without `cancelled`", not wrong, wrong)
    if studios.RECORD not in found or studios.PARENT not in found:
        rep.fail("`Studio` works out the fee", "There's no class `Studio` in your file yet. That's step 4." if studios.RECORD in found else "First, it needs a `Round`.")
        return rep
    wrong = _fifth(tries[("fifth",)])
    parent_works = rep.check(f"`Studio` works out the fee, also for a fifth studio of the game ({FIFTH})", not wrong, wrong)
    for child, key in studios.CHILDREN.items():
        label = f"`{child}` reads its file, also for another month"
        if child not in found:
            rep.fail(label, f"There's no class `{child}` in your file yet. That's step {6 if child == 'OwlAndOak' else 5 if child != 'BlueKettle' else 4}.")
            continue
        t = tries[("child", child, OTHER)]
        wrong = _child(child, t, right[key, OTHER], right[key, studio_files.MONTH], parent_works)
        rep.check(label, not wrong, wrong)
        if child == "OwlAndOak" and not wrong and parent_works:
            wrong = _owl(t, tries[("child", child, BUSY)], (right[key, OTHER], right[key, BUSY]))
            rep.check("Owl & Oak gets at least 500 euros a month", not wrong, wrong)
    wrong = _one_place(found)
    rep.check("Every rule is in one place", not wrong, wrong)
    wrong = _result(ROOT / RESULT)
    rep.check(f"`{RESULT}` has the right fee for each studio", not wrong, wrong)
    left = [f"{studio_files.SCRIPTS}/{k}.py" for k in studio_files.OLD if (ROOT / studio_files.SCRIPTS / f"{k}.py").is_file()]
    rep.check("The old scripts are gone", not left, f"`{left[0]}` is still there. Your program does its job now, so delete the folder `{studio_files.SCRIPTS}` (step 7)." if left else "")
    return rep
