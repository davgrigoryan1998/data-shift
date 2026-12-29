"""The check of task 4.A: did the new start page work?

It runs copies of the player's two SQL files in the memory, on the game's own players, and a copy of the script in a temporary folder, on results
where the answer is known. data/page_test.duckdb is never opened."""
from __future__ import annotations

import re
import shutil
import tempfile
from pathlib import Path

from .. import experiment, visits
from ..experiment import GROUPS, RESULTS, RIGHT
from ..paths import ROOT
from ..reports import Wrong, sandbox
from ..sqlerrors import explain
from ..tools import page_test as data
from . import python_task
from .base import Report

SCRIPT = "pipelines/shuffle_test.py"
SECONDS = 40
OTHERS = "With these players, it's right. But the game has other players, too, and there it isn't. Is there a number in your file that only fits these? "

# Tests with a known answer. The rows: (variant, on an old phone?, players, how many came back)
WORSE = (("A", False, 400, 200), ("B", False, 390, 195), ("A", True, 110, 100), ("B", True, 120, 5))      # only the old phones make a difference
BETTER = (("A", False, 300, 90), ("B", False, 420, 230), ("A", True, 60, 30), ("B", True, 60, 30))         # and here it's everybody else


def _named(exc: Wrong, sql: str) -> dict | None:
    return explain(sql, exc.error, lambda: exc.tables or {}) if exc.error else None


def _groups(rep: Report, sql: str) -> bool:
    label = "Every player has one row, with their page and their first day"
    for players in (data.GAME, data.OTHER):
        w = data.make(**players)
        try:
            with sandbox(lambda con: data.fill(con, **players)) as con:
                found = experiment.groups(con, sql)
        except Wrong as exc:
            return rep.fail(f"`{GROUPS}` runs", str(exc), _named(exc, sql))
        if why := experiment.groups_wrong(found, w):
            return rep.fail(label, why if players is data.GAME else OTHERS + why)
        if players is data.GAME:
            n = [sum(v == x for _, v, _ in found) for x in "AB"]
    return rep.check(label, True, f"{n[0]:,} with the old page and {n[1]:,} with the new one: that's a fair coin")


def _results(rep: Report, sql: str) -> None:
    """The game's own `test_groups` stands below the player's `results`, so a mistake in the first file doesn't come up again."""
    label = "You know who came back within a week, and who didn't"
    for players in (data.GAME, data.OTHER):
        w = data.make(**players)
        try:
            with sandbox(lambda con: (data.fill(con, **players), con.execute(RIGHT[GROUPS]))) as con:
                found = experiment.results(con, sql)
        except Wrong as exc:
            rep.fail(f"`{RESULTS}` runs", str(exc), _named(exc, sql))
            return
        if why := experiment.results_wrong(found, w):
            rep.fail(label, why if players is data.GAME else OTHERS + why)
            return
    rep.check(label, True, f"{len(data.groups(data.make(**data.GAME))):,} players, and everybody has a 1 or a 0")


def _play(folder: Path, cells: tuple) -> tuple[python_task.Run, list[int]]:
    """Run the script on these results. Returns the numbers in front of "of 1,000" that it prints."""
    import duckdb
    path = folder / data.FILE
    path.unlink(missing_ok=True)
    with duckdb.connect(str(path)) as con:
        con.execute("CREATE TABLE results (player_id INTEGER, variant VARCHAR, system VARCHAR, came_back INTEGER)")
        for variant, old, players, back in cells:
            con.execute("INSERT INTO results SELECT (SELECT count(*) FROM results) + i, $1, $2, CASE WHEN i <= $4 THEN 1 ELSE 0 END FROM range(1, $3 + 1) AS t(i)",
                        [variant, data.OLD if old else "iPhone", players, back])
    run = python_task.run_python(SCRIPT, cwd=folder, seconds=SECONDS)
    return run, [int(n.replace(",", "")) for n in re.findall(r"(\d[\d,]*) of 1,?000", run.out)]


def _shuffle(rep: Report) -> None:
    if not python_task.find_script(rep, SCRIPT):
        return
    runs, label = "Your script runs", "It can tell a real difference from chance"
    with tempfile.TemporaryDirectory(prefix="datashift-", ignore_cleanup_errors=True) as tmp:
        folder = Path(tmp)
        shutil.copytree(ROOT / "pipelines", folder / "pipelines", ignore=lambda d, names: [n for n in names if not n.endswith(".py")])
        (folder / data.FILE).parent.mkdir()
        found = []
        for cells in (WORSE, BETTER):
            run, numbers = _play(folder, cells)
            if run.code or run.stopped:
                rep.fail(runs, python_task.why(run, SCRIPT))
                return
            if len(numbers) != 2:
                rep.fail(runs, "It should print two lines, one for everybody and one without the old phones, and in each of them a number like `12 of 1,000`. "
                               + (f"The game found {len(numbers)}." if numbers else "The game found none."))
                return
            found.append(numbers)
    rep.check(runs, True)
    (all_1, rest_1), (all_2, rest_2) = found
    why = ""
    if min(all_1, all_2, rest_2) >= 990:
        why = "It says that every shuffle is as big as the real difference, even when the real one is huge. Is `random.shuffle(everybody)` inside the loop, and do the new groups come from `everybody`?"
    elif all_1 > 100:
        why = f"In one of the game's tests, B is much **worse**, and no shuffle comes near it. But your script says {all_1} of 1,000. A big minus is a big difference, too: compare without the sign, with `abs(…)`."
    elif rest_1 < 300 and all_1 < 100:
        why = (f"In one of the game's tests, only the old phones make a difference. Without them, both pages are the same, so nearly every shuffle is as big. But your script says {rest_1} of 1,000. "
               "Does the second line leave out `Android (old)`? And is every player in exactly one of the two new groups: `everybody[:len(a)]` and `everybody[len(a):]`?")
    elif max(all_2, rest_2) > 100:
        why = f"In one of the game's tests, B is much better, and no shuffle comes near it. But your script says {max(all_2, rest_2)} of 1,000. Are the two new groups as big as the old ones: `everybody[:len(a)]` and `everybody[len(a):]`?"
    rep.check(label, not why, why or "The game has tried it on two tests where the answer is known")


def experiment_check(ctx) -> Report:
    rep = Report()
    there = (visits.ROOT / data.FILE).is_file()
    rep.check("The two weeks of the test are there", there, "" if there else "Run `python -m datashift.tools.page_test` in the VS Code terminal, like in step 1.")
    for path, step, look in ((GROUPS, "step 3", _groups), (RESULTS, "step 4", _results)):
        try:
            text = visits.read(path)
        except Wrong as exc:
            rep.fail(f"Your file `{path}` is there", str(exc))
            continue
        is_file = (visits.ROOT / path).is_file()
        if rep.check(f"Your file `{path}` is there", bool(text), "" if text else "The file is empty. Did you save it?" if is_file else f"Create it like in {step}."):
            look(rep, text)
    _shuffle(rep)
    return rep
