"""The check of task 8.F: somebody wants to be forgotten.

It looks into the player's data/forget, and only reads there. Then it runs a copy of `pipelines/forget_player.py` in a temporary folder, on other
players: once with a file that can't be read, then as usual, and once more after a backup was put back."""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from .. import forget
from ..forget import APP, NAMES, PLACES, TICKETS
from ..paths import ROOT
from ..tools import player_copies as data
from ..tools.player_copies import OTHER_A, OTHER_B
from . import python_task
from .base import Report

SCRIPT = "pipelines/forget_player.py"
SECONDS = 40


def _left(rows: dict, people: list[dict], w: data.World) -> str:
    """What is still known about these people, in one sentence. Empty if it's nothing."""
    for p in people:
        for place, v in forget.about(rows, p, w).items():
            if isinstance(v, str):
                return v
            if v.left:
                name, said = NAMES.get(p["player_id"], f"player {p['player_id']}"), PLACES[place][2]
                more = _hint(place, v, p)
                return f"{said[0].upper()}{said[1:]} still {'know' if place in (forget.LAKE, TICKETS) else 'knows'} {name}. {more}".strip()
    return ""


def _hint(place: str, v: forget.Place, person: dict) -> str:
    still = [text for line in v.lines for text, kind in line if kind == "pii"]
    if place == TICKETS:
        return f"Look at this one: `{still[0][:120]}`" if len(still[0]) > 40 else f"In the text of another ticket, it says `{still[0]}`."
    if place == forget.NEWS:
        return f"The address is written like this there: `{still[0]}`."
    if place == forget.ADS:
        return "There's no address in it, but the MD5 of the address is as good as a name (step 5)."
    if place == forget.LAKE:
        return f"There's one file for each day, and {v.left} of {len(v.lines)} still have the details."
    return f"There's still `{still[0]}`."


def _own(rep: Report, folder: Path) -> None:
    w, rows = data.world(), forget.read(folder)
    people = [w.people[p] for p in NAMES]
    wrong = _left(rows, people, w)
    rep.check("Nina (4217) and Tuomas (2086) are forgotten, in every place", not wrong, wrong)
    lost = forget.others(rows, people, w)
    rep.check("Everybody else is still there, and so are the payments", not lost, next(iter(lost.values())) + " `python -m datashift.tools.player_copies` writes everything again, as at the start." if lost else "")
    on, label = forget.listed(folder), f"Both are on your list, `{data.FOLDER}/{data.LIST}`"
    if on is None or isinstance(on, str):
        rep.fail(label, on or "The list isn't there yet. That's step 8.")
        return
    text = (folder / data.LIST).read_text(encoding="utf-8-sig").lower()
    missing = [NAMES[p] for p in NAMES if p not in on]
    said = next((c for p in people for c in ("email", "username") if p[c].lower() in text), None)
    rep.check(label, not missing and not said, f"{' and '.join(missing)} {'is' if len(missing) == 1 else 'are'} missing. Run your script with the number again: that writes it down." if missing else
              f"Your list has the {said}, too. Then it's one more place that knows the player. The number is enough." if said else "")


def _run(folder: Path, *args: str) -> python_task.Run:
    return python_task.run_python(SCRIPT, *args, cwd=folder, seconds=SECONDS)


def _failed(run: python_task.Run, how: str) -> str:
    """Why this run didn't work. Empty if it did."""
    if run.code == 0 and not run.stopped:
        return ""
    return how + python_task.why(run, SCRIPT)


def forget_player(ctx) -> Report:
    """8.F: a script that forgets a player in every copy, keeps the payments, and does it again after a backup."""
    rep, own = Report(), ROOT / data.FOLDER
    there = (own / data.APP).exists()
    rep.check("The copies of the players are there", there, "" if there else "Run `python -m datashift.tools.player_copies` in the VS Code terminal, like in step 1.")
    path = python_task.find_script(rep, SCRIPT)
    if there:
        _own(rep, own)
    if not path:
        return rep

    w = data.world(5, 300, True)
    people = [w.people[OTHER_A], w.people[OTHER_B]]
    with tempfile.TemporaryDirectory(prefix="datashift-", ignore_cleanup_errors=True) as tmp:
        root, folder = Path(tmp), Path(tmp) / data.FOLDER
        shutil.copytree(ROOT / "pipelines", root / "pipelines", ignore=lambda d, names: [n for n in names if not n.endswith(".py")])
        folder.mkdir(parents=True)
        data.write(folder, w)

        # 1. The tickets can't be read
        tickets = folder / data.TICKETS
        good = tickets.read_bytes()
        tickets.write_bytes(b"this isn't a Parquet file")
        first = _run(root, str(OTHER_A))
        tickets.write_bytes(good)
        app = forget.read(folder)[APP]
        kept = not isinstance(app, str) and any(r["player_id"] == OTHER_A and r["email"] for r in app)

        # 2. As usual, for two other players
        label = "It also works for two other players"
        for p, how in ((people[0], ""), (people[1], "This player has no phone number. ")):
            if wrong := _failed(_run(root, str(p["player_id"])), how):
                rep.fail(label, wrong)
                return rep
        rows = forget.read(folder)
        lost = forget.others(rows, people, w)
        # If the app had already forgotten the first one, the rest can't be found any more, and that has a line of its own
        wrong = _left(rows, people if kept else people[1:], w)
        if not wrong and lost:
            wrong = next(iter(lost.values()))
        rep.check(label, not wrong, wrong or "one of them without a phone number")

        label = "If it breaks in the middle, you can run it again"
        if first.code == 0:
            rep.fail(label, "The game gave it a ticket file that can't be read, but your script says that all is well (exit code 0). Then nobody knows that something is left.")
        else:
            rep.check(label, kept, "" if kept else "The game gave it a ticket file that can't be read, so it stopped. But the app had already forgotten the player. "
                      "Now nobody knows which address to look for in the rest. Change the app at the very end, like in step 7.")

        # 3. The backup comes back
        label = "After a backup, it forgets everybody on the list again"
        data.restore(folder)
        run = _run(root)
        if run.code and "IndexError" in run.err and "argv" in run.err:
            rep.fail(label, "Without a number, your script stops with an `IndexError`. In step 8, it goes through your list then.")
        elif wrong := _failed(run, "Without a number: "):
            rep.fail(label, wrong)
        else:
            rows = forget.read(folder)
            wrong = _left(rows, people, w) or next(iter(forget.others(rows, people, w).values()), "")
            on = forget.listed(folder)
            if wrong and not isinstance(on, list):
                wrong = on or f"Your script doesn't write `{data.LIST}` yet. That's step 8."
            elif wrong and (missing := [str(p["player_id"]) for p in people if p["player_id"] not in on]):
                wrong = f"The list only has {', '.join(map(str, on)) or 'no numbers'}, and {' and '.join(missing)} {'is' if len(missing) == 1 else 'are'} missing. Every number that comes to your script belongs on it."
            rep.check(label, not wrong, wrong)
    return rep
