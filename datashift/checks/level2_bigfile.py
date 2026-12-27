"""The check of task 2.P: a log that's bigger than the memory of the server.

It runs copies of the player's `pipelines/app_crashes.py` on small logs of its own, in a temporary folder. The player's own files are only read."""
from __future__ import annotations

import ast
import csv
import gzip
import json
import re
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from .. import memory
from ..paths import ROOT
from ..tools import app_log
from . import python_task
from .base import Report

SCRIPT, RESULT = "pipelines/app_crashes.py", "data/lake/app_versions.csv"
COLUMNS = ["version", "starts", "crashes", "crashes_per_1000", "avg_start_ms"]
SECONDS = 60
# Logs that the player has never seen: another mix of versions, and one that never says how long a start takes.
OTHER_DAY = {"4.1.1": (55, 20, 1400, 0.5), "4.2.0": (35, 45, 900, 1), "4.3.0": (10, 30, 0, 0)}
SHORT, LONG = 60_000, 300_000
GROWS = 10              # MB. A generator needs the same memory for both, and a list of lines about 40 MB more


class Version(NamedTuple):
    starts: int
    crashes: int
    ms: int             # of all starts that say it
    timed: int          # how many starts say it

    @property
    def rate(self) -> float:
        return self.crashes / self.starts * 1000

    @property
    def average(self) -> float | None:
        return self.ms / self.timed if self.timed else None


@lru_cache(maxsize=4)
def _numbers(path: str, _changed: int, _size: int) -> dict[str, Version]:
    found: dict[str, list[int]] = {}
    with gzip.open(path, "rt", encoding="utf-8") as file:
        for line in file:
            if '"tap"' in line:         # nine of ten lines
                continue
            try:
                e = json.loads(line)
            except ValueError:
                continue
            v = found.setdefault(e["version"], [0, 0, 0, 0])
            if e["event"] == "start":
                v[0] += 1
                if "ms" in e:
                    v[2] += e["ms"]
                    v[3] += 1
            elif e["event"] == "crash":
                v[1] += 1
    return {name: Version(*v) for name, v in sorted(found.items()) if v[0]}


def numbers(path: Path) -> dict[str, Version]:
    """The right result for a log."""
    at = path.stat()
    return _numbers(str(path), at.st_mtime_ns, at.st_size)


# ------------------------------------------------------------------ the player's result

def _number(text: str) -> float | None:
    try:
        return float(text.strip().replace(",", "."))
    except ValueError:
        return None


def read_result(path: Path) -> tuple[list[dict[str, str]], str]:
    """The rows of the file, or what's wrong with it."""
    try:
        with path.open(newline="", encoding="utf-8-sig") as file:
            rows = [r for r in csv.reader(file) if any(cell.strip() for cell in r)]
    except (UnicodeDecodeError, csv.Error):
        return [], "It isn't a text file with commas. Write it like in step 6, with `encoding=\"utf-8\"`."
    head = [c.strip() for c in rows[0]] if rows else []
    missing = [c for c in COLUMNS if c not in head]
    if missing:
        return [], f"Its first line should be `{','.join(COLUMNS)}`. " + (f"Missing: {', '.join(f'`{c}`' for c in missing)}." if head else "The file is empty.")
    short = next((r for r in rows[1:] if len(r) != len(head)), None)
    if short:
        return [], f"The row `{','.join(short)}` has {len(short)} values, but there are {len(head)} columns."
    return [dict(zip(head, (c.strip() for c in r))) for r in rows[1:]], ""


def compare(rows: list[dict[str, str]], right: dict[str, Version]) -> str:
    """What's wrong with the result, in one sentence. Empty if nothing is."""
    names = [r["version"] for r in rows]
    twice = next((n for n in names if names.count(n) > 1), None)
    if twice:
        return f"`{twice}` is there twice. There should be one row for each version."
    lost = [n for n in right if n not in names]
    if lost:
        return f"There's no row for {' and '.join(f'`{n}`' for n in lost)}. The versions come from the log, so don't write their names into your script."
    more = [n for n in names if n not in right]
    if more:
        return f"`{more[0]}` isn't a version that somebody started on this day."
    for r in rows:
        name, v = r["version"], right[r["version"]]
        got = {c: _number(r[c]) for c in COLUMNS[1:]}
        if got["starts"] != v.starts:
            return (f"`{name}` has {v.starts:,} starts, and not {r['starts'] or 'nothing'}. "
                    + ("You count all its events. Only the ones with `\"event\": \"start\"` are starts." if (got["starts"] or 0) > 5 * v.starts else "Count the lines with the event `start`."))
        if got["crashes"] != v.crashes:
            return f"`{name}` has {v.crashes:,} crashes, and not {r['crashes'] or 'nothing'}. Count the lines with the event `crash`" + (
                ", and write 0 if there are none." if not v.crashes else ".")
        rate = got["crashes_per_1000"]
        if rate is None or abs(rate - v.rate) > 0.0051:
            why = ""
            if rate is not None and abs(rate - v.rate / 1000) < 0.006:
                why = " That's the crashes for **one** start: multiply it by 1,000."
            elif rate is not None and 0.07 < rate / (v.rate or 1) < 0.13:
                why = " Do you multiply by 100, or divide by all events? Divide the crashes by the **starts**, and multiply by 1,000."
            return f"`{name}` has {v.rate:.2f} crashes for every 1,000 starts, and not {r['crashes_per_1000'] or 'nothing'}.{why}"
        ms = got["avg_start_ms"]
        if v.average is None:
            if r["avg_start_ms"]:
                return f"No start of `{name}` says how long it took. So its `avg_start_ms` should be empty, and not `{r['avg_start_ms']}`."
        elif ms is None or abs(ms - v.average) > 1:
            why = " You divide by all starts, but some of them have no `ms`. Divide only by those that have one." if ms is not None and abs(ms - v.ms / v.starts) <= 1 else ""
            return f"A start of `{name}` takes {v.average:.0f} ms on average, and not {r['avg_start_ms'] or 'nothing'}.{why}"
    return ""


# ------------------------------------------------------------------ run a copy

class Try(NamedTuple):
    run: memory.Run
    result: Path
    right: dict[str, Version]
    broken: list[int]       # the numbers of the broken lines


def _try(folder: Path, lines: int, cut: int, seed: int) -> Try:
    shutil.copytree(ROOT / "pipelines", folder / "pipelines", ignore=lambda d, names: [n for n in names if not n.endswith(".py")])
    (folder / "data" / "lake").mkdir(parents=True)
    log = folder / app_log.LOG
    broken = app_log.write(log, lines, cut, seed, OTHER_DAY)
    return Try(memory.run([SCRIPT], cwd=folder, seconds=SECONDS), folder / RESULT, numbers(log), broken)


def _why(t: Try) -> str:
    """Why this run failed. Empty if it didn't."""
    r = t.run
    if r.killed:
        return f"It wanted more than {memory.SERVER} MB, so the server killed it. Something keeps all the lines: a list, `list(…)`, `sorted(…)` or `.read()`."
    if r.stopped:
        return f"It didn't come to an end within {SECONDS} seconds, so the game stopped it. Is there a loop that never ends?"
    if r.code == 0:
        return ""
    if "Traceback" not in r.err and "Error" not in r.err:
        return f"It ended with exit code {r.code}, although only {len(t.broken)} of its lines were broken. Compare the limit in step 7: `0.01` means 1%."
    return python_task.why(python_task.Run(r.code, r.out, r.err, False), SCRIPT)


def _has_yield(source: str) -> bool | None:
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return None
    return any(isinstance(n, (ast.Yield, ast.YieldFrom)) for f in ast.walk(tree) if isinstance(f, ast.FunctionDef) and f.name == "read_events" for n in ast.walk(f))


def _own_result(rep: Report, log: Path) -> None:
    label, path = f"`{RESULT}` has the right numbers", ROOT / RESULT
    if not path.is_file():
        rep.fail(label, "The file isn't there yet. Run your script on the small server (step 6).")
        return
    rows, wrong = read_result(path)
    wrong = wrong or compare(rows, numbers(log))
    rep.check(label, not wrong, wrong or f"{len(rows)} versions, and every number is right")


def _warnings(t: Try) -> str:
    said = [line for line in (t.run.err + "\n" + t.run.out).splitlines()]
    silent = [n for n in t.broken if not any(re.search(rf"(?<![\d,]){n}(?![\d,])|(?<![\d,]){n:,}(?![\d,])", line) for line in said)]
    if silent:
        return (f"Line {silent[0]} of the game's log is broken, but your script doesn't say so. Log every broken line with its number, like in step 5."
                if len(silent) == len(t.broken) else f"Line {silent[0]} is broken, too, but your script only tells about the others.")
    if not any("WARNING" in line for line in said):
        return "The numbers are there, but not the word `WARNING`. Use `logging.warning(…)`, and `%(levelname)s` in the format."
    return ""


def _too_many(t: Try) -> str:
    r = t.run
    share = f"{len(t.broken) / 2_000:.0%} of its lines are broken"
    if r.killed or r.stopped or (r.code and ("Traceback" in r.err)):
        return _why(t)
    if t.result.is_file():
        return f"{share}, but your script still wrote a result. The `if` from step 7 has to stand after the loop, and before the file is written."
    if r.code == 0:
        return f"{share}. There's no result, and that's right, but the exit code is 0. So no other program notices it: use `sys.exit(1)`."
    if "ERROR" not in r.err + r.out:
        return "It stops without a result, but nobody knows why. Log the reason with `logging.error(…)`."
    return ""


def big_file(ctx) -> Report:
    """2.P: a generator that needs no memory, tells about broken lines, and stops if there are too many."""
    rep = Report()
    log = ROOT / app_log.LOG
    rep.check("The log of the app is there", log.is_file(), "" if log.is_file() else "Run `python -m datashift.tools.app_log` (step 1).")
    path = python_task.find_script(rep, SCRIPT)
    if not path:
        return rep
    source = path.read_text(encoding="utf-8-sig", errors="replace")
    lazy = _has_yield(source)
    if lazy is not None:
        rep.check("`read_events` gives back one event after the other", lazy, "" if lazy else "There's no `yield` in a function `read_events`. Look at step 4.")
    if log.is_file():
        _own_result(rep, log)

    with tempfile.TemporaryDirectory(prefix="datashift-", ignore_cleanup_errors=True) as tmp:
        label = "It also works for another day, with a new version"
        try:
            day = _try(Path(tmp) / "day", SHORT, 3, 11)
        except OSError as exc:
            rep.fail(label, f"The game couldn't run your script: {exc}")
            return rep
        wrong = _why(day)
        if wrong:
            rep.fail(label, wrong)
            return rep
        if not day.result.is_file() and Path(RESULT).name not in source:
            rep.fail(label, f"Your script doesn't write `{RESULT}` yet. That's step 6.")
            return rep
        if not day.result.is_file():
            rep.fail(label, f"The game runs a copy of your script in another folder, and there, it wrote no `{RESULT}`. "
                            "Is there a full path in it, like `C:\\…`? Write it from the project folder, like in step 6.")
            return rep
        rows, wrong = read_result(day.result)
        rep.check(label, not (wrong or compare(rows, day.right)), wrong or compare(rows, day.right))
        wrong = _warnings(day)
        rep.check("It tells about each broken line", not wrong, wrong)

        label = "The memory stays the same when the log gets longer"
        with ThreadPoolExecutor(2) as both:
            waits = [both.submit(_try, Path(tmp) / name, *how) for name, how in (("long", (LONG, 3, 12)), ("broken", (2_000, 60, 13)))]
            long, broken = (w.result() for w in waits)
        wrong = _why(long)
        if not wrong and long.run.peak - day.run.peak > GROWS:
            wrong = (f"{SHORT:,} lines need {day.run.peak:.0f} MB, and {LONG:,} lines need {long.run.peak:.0f} MB. So something still keeps the lines: "
                     "a list, `list(…)`, `sorted(…)`, `.read()` or `.readlines()`.")
        rep.check(label, not wrong, wrong or f"{day.run.peak:.0f} MB for {SHORT:,} lines, and {long.run.peak:.0f} MB for {LONG:,}")

        wrong = _too_many(broken)
        rep.check("With too many broken lines, it stops without a result", not wrong, wrong)
    return rep
