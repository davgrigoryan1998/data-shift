"""The check of task 2.D: Support's report with pandas.

It runs a copy of the player's `pipelines/goodwill.py` in a temporary folder, on files of another month. The same mistakes always give the same wrong
numbers, so the game works out the report with every mistake, and sees which one it is."""
from __future__ import annotations

import csv
import io
import itertools
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal, InvalidOperation

from .. import frames
from ..paths import ROOT
from ..tools import support_files as files
from . import python_task
from .base import Report

SCRIPT, RESULT = frames.SCRIPT, frames.RESULT
COLUMNS = ["country", "credits", "amount"]
OTHER = {"credits": 640, "players": 380, "moved": 45, "guests": 23, "gone": 6, "seed": 11}

ONCE, NAMIBIA, HOME, KEPT = "Every credit counts once", "Namibia has a row of its own", "Every player has one country: the newest one", f"Credits without a country are in the report, as `{files.UNKNOWN}`"
MISTAKES = {
    "again": (ONCE, "Some credits count twice. The export repeats the last rows of each page, so take out the repeated rows with `.drop_duplicates()` (step 4)."),
    "total": (ONCE, "The row `TOTAL` counts like a credit. Take it out before you add anything up (step 4)."),
    "na": (NAMIBIA, f"The credits of Namibia are {{where}}. When pandas reads `{files.PLAYERS}`, it takes `NA` for \"nothing\". `keep_default_na=False` turns that off (step 5)."),
    "twice": (HOME, "Players who have moved are in the table twice, and so are their credits. Keep one row for each player, before the `merge` (step 5)."),
    "oldest": (HOME, "Players who have moved are in their old country. After sorting by `since`, the newest row is the last one: `keep=\"last\"` (step 5)."),
    "first": (HOME, "You keep one row for each player, but not always the newest one. Sort by `since` first (step 5)."),
    "last": (HOME, "You keep one row for each player, but not always the newest one. Sort by `since` first (step 5)."),
    "lost": (KEPT, "They are missing. `merge` needs `how=\"left\"`, and the empty countries need a name before the `groupby` (step 6)."),
    "inner": (KEPT, "They are missing. Without `how=\"left\"`, `merge` only keeps a credit if its player is in both tables (step 5)."),
}


def _number(text: str) -> Decimal | None:
    try:
        return Decimal(text.strip())
    except InvalidOperation:
        return None


def with_mistakes(world: files.World, wrong: set[str]) -> dict[str, tuple[int, Decimal]]:
    """The report of somebody who makes exactly these mistakes."""
    rows = [*world.credits, *(world.again if "again" in wrong else ())]
    if "total" in wrong:
        rows.append(files.Credit("TOTAL", world.credits[0].day, "", "", world.total))
    order: dict[str, list[str]] = {}
    for p, home, _ in files.homes(world):           # the way they stand in the file
        order.setdefault(p, []).append(home)
    out: dict[str, tuple[int, Decimal]] = {}
    for c in rows:
        mine = world.homes.get(c.player)
        places = [None] if not mine else [h for h, _ in mine] if "twice" in wrong else [mine[0][0]] if "oldest" in wrong else [order[c.player][0]] if "first" in wrong \
            else [order[c.player][-1]] if "last" in wrong else [mine[-1][0]]
        for home in places:
            if home is None or home == "NA" and "na" in wrong:
                if "lost" in wrong or home is None and "inner" in wrong:
                    continue
                home = files.UNKNOWN
            n, money = out.get(home, (0, Decimal("0")))
            out[home] = (n + 1, money + c.amount)
    return out


def _same(a: dict, b: dict) -> bool:
    return a.keys() == b.keys() and all(a[k][0] == b[k][0] and abs(a[k][1] - b[k][1]) < Decimal("0.005") for k in a)


def which(world: files.World, got: dict) -> set[str] | None:
    """The mistakes that lead to this report. None: it's something else."""
    homes = [(), ("twice",), ("oldest",), ("first",), ("last",)]
    others = [c for n in range(5) for c in itertools.combinations(("again", "total", "na", "lost", "inner"), n) if not {"lost", "inner"} <= set(c)]
    for wrong in sorted((set(a) | set(b) for a in homes for b in others), key=len):
        if _same(with_mistakes(world, wrong), got):
            return wrong
    return None


def read(text: str) -> tuple[dict[str, tuple[int, Decimal]], str]:
    """The report, and what's wrong with the form of the file."""
    rows = [[c.strip() for c in r] for r in csv.reader(io.StringIO(text)) if any(c.strip() for c in r)]
    if not rows:
        return {}, "The file is empty."
    if rows[0][:1] == [""]:
        return {}, "Its first column has no name. That's the index of pandas, the numbers on the left. Write `report.to_csv(…, index=False)`."
    if rows[0] != COLUMNS:
        return {}, f"Its first line is `{','.join(rows[0])[:80]}`. It should be `{','.join(COLUMNS)}`."
    out = {}
    for r in rows[1:]:
        n, money = (_number(r[1]), _number(r[2])) if len(r) == 3 else (None, None)
        if n is None or money is None or n != int(n):
            return {}, f"The row `{','.join(r)[:80]}` should be a country, a whole number and an amount."
        if r[0] in out:
            return {}, f"`{r[0] or 'nothing'}` is there twice. There should be one row for each country."
        if money != round(money, 2):
            return {}, f"The amount of `{r[0]}` is `{r[2]}`. Round it to two digits: `.round(2)`."
        out[r[0]] = (int(n), money)
    return out, ""


def _odd_name(got: dict, right: dict) -> str:
    """The row for the credits without a country has another name."""
    more, less = got.keys() - right.keys(), right.keys() - got.keys()
    if less == {files.UNKNOWN} and len(more) == 1 and got[name := next(iter(more))][0] == right[files.UNKNOWN][0]:
        return f"Their row is called `{name}`. Call it `{files.UNKNOWN}`." if name else f"Their row has no name. Give it one with `.fillna(\"{files.UNKNOWN}\")` (step 6)."
    return ""


def _different(got: dict, right: dict) -> str:
    for k, (n, money) in right.items():
        if k not in got:
            return f"There's no row for `{k}`."
        if got[k][0] != n:
            return f"`{k}` should have {n:,} credits, and not {got[k][0]:,}."
        if abs(got[k][1] - money) >= Decimal("0.005"):
            return f"`{k}` should have {money:,.2f} euros, and not {got[k][1]:,.2f}."
    return f"There's a row `{next(iter(got.keys() - right.keys()), '')}` that shouldn't be there."


def _first_bad(steps: list[dict], total: Decimal) -> str:
    """Where the money goes wrong, in the words of the picture in the guide."""
    s = next((s for s in frames.told(steps, float(total)) if s["bad"]), None)
    return f" Look at line {s['line']}. {s['say']}" if s else ""


def goodwill(ctx) -> Report:
    """2.D: the money that Support gave away, for each country."""
    rep = Report()
    missing = [f for f in (files.CREDITS, files.PLAYERS) if not (ROOT / f).is_file()]
    rep.check("Support's files are there", not missing, f"`{missing[0]}` isn't there. Run `python -m datashift.tools.support_files` (step 1)." if missing else "")
    if not rep.check("pandas is installed", frames.ready(), "" if frames.ready() else frames.MISSING + " (step 1)."):
        return rep
    path = python_task.find_script(rep, SCRIPT)
    if not path:
        return rep

    world = files.make(**OTHER)
    right, broken = files.report(world), world.total + 100
    try:
        with ThreadPoolExecutor(2) as two:
            good, bad = two.map(lambda t: frames.follow(SCRIPT, world=world, total=t), (None, broken))
    except (OSError, UnicodeDecodeError) as exc:
        rep.fail("It runs on another month, too", f"The game couldn't make a copy of your script: {exc}")
        return rep
    label = "It runs on another month, too"
    if good["result"] is None or good["end"] != "done":
        if good["own_stop"]:
            rep.fail(label, f"On the game's files, your own check stops it, because the total isn't right yet.{_first_bad(good['steps'], world.total)}")
        else:
            rep.fail(label, good["why"] or f"It ends without an error, but it doesn't write `{RESULT}` (step 6).")
        return rep
    got, form = read(good["result"])
    if not rep.check(label, not form, form):
        return rep

    odd, wrong = _odd_name(got, right), which(world, got)
    if odd:
        renamed = {(files.UNKNOWN if k not in right else k): v for k, v in got.items()}
        wrong = which(world, renamed)
    if wrong is None:
        rep.fail("Every country has the right numbers", _different(got, right))
    else:
        for line in (ONCE, NAMIBIA, HOME, KEPT):
            says = [text.format(where="missing" if "lost" in wrong else f"in the row `{files.UNKNOWN}`") for k, (at, text) in MISTAKES.items() if k in wrong and at == line]
            if line == KEPT and odd:
                says.append(odd)
            rep.check(line, not says, " ".join(says))
    late = bad["result"] is not None
    stopped = bad["end"] in ("error", "exit")
    rep.check("If the total isn't right, there's no report", stopped and not late,
              "" if stopped and not late else "The game put a wrong total into the last row. Your script stopped, but only after it had written the report. Check first, then write (step 6)." if stopped else
              "The game put a wrong total into the last row, and your script wrote a report anyway. Compare your sum with the total, and stop with `raise` (step 6).")

    label, mine = f"`{RESULT}` is right", ROOT / RESULT
    if not mine.is_file():
        rep.fail(label, f"The file isn't there yet. Run `python {SCRIPT}`.")
        return rep
    try:
        got, form = read(mine.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError):
        got, form = {}, "It isn't a text file. Write it like in step 6."
    real = files.report(files.make())
    rep.check(label, not form and _same(got, real), form or ("" if _same(got, real) else f"{_different(got, real)} After a change in your script, run it again."))
    return rep
