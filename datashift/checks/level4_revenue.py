"""The check of task 4.N: from the gross to the net gaming revenue, and what every game pays back.

It runs copies of the player's three SQL files in the memory, on the game's own rounds, and then on others. data/net_revenue.duckdb is never opened."""
from __future__ import annotations

from .. import revenue, visits
from ..reports import Wrong, sandbox
from ..revenue import MONEY, NET, RTP, VIEWS
from ..sqlerrors import explain
from ..tools import net_revenue as data
from ..visits import make_view
from .base import Report

OTHERS = "With these three months, it's right. But the game has others, too, and there it isn't. Is there a number, a name or a date in your file that only fits these? "


def _run(rep: Report, path: str, label: str, good: str, files: dict[str, str], look) -> bool:
    """Run the file (and `money` before it, if it needs that), with both sets of players. `look(con)` says what's wrong."""
    for world in (data.GAME, data.OTHER):
        try:
            with sandbox(lambda con: data.fill(con, **world)) as con:
                if path == NET:
                    make_view(con, MONEY, files[MONEY], *VIEWS[MONEY])
                if path != RTP:
                    make_view(con, path, files[path], *VIEWS[path])
                why = look(con)
        except Wrong as exc:
            return rep.fail(f"`{path}` runs", str(exc), explain(files[path], exc.error, lambda: exc.tables or {}) if exc.error else None)
        if why:
            return rep.fail(label, why if world is data.GAME else OTHERS + why)
    return rep.check(label, True, good)


def revenue_check(ctx) -> Report:
    rep = Report()
    there = (visits.ROOT / data.FILE).is_file()
    rep.check("The three months of the casino are there", there, "" if there else "Run `python -m datashift.tools.net_revenue` in the VS Code terminal, like in step 1.")
    files: dict[str, str] = {}
    for path, step in ((MONEY, "step 2"), (NET, "step 3"), (RTP, "step 4")):
        try:
            text = visits.read(path)
        except Wrong as exc:
            rep.fail(f"Your file `{path}` is there", str(exc))
            continue
        is_file = (visits.ROOT / path).is_file()
        if rep.check(f"Your file `{path}` is there", bool(text), "" if text else "The file is empty. Did you save it?" if is_file else f"Create it like in {step}."):
            files[path] = text
    if MONEY in files and _run(rep, MONEY, "Every country and month has its GGR, its bonuses and its fees", "Nothing is counted twice, and nothing is lost", files, revenue.money_wrong) and NET in files:
        _run(rep, NET, "What's left after the tax is right", "Each month with the rate of its time, and no tax on a loss", files, revenue.net_wrong)
    if RTP in files:
        _run(rep, RTP, "Every game has its RTP", "Calculated from the sums, and not from an average of percentages", files, lambda con: revenue.rtp_wrong(con, revenue.games(con, files[RTP])))
    return rep
