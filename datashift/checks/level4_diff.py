"""The check of task 4.D: a new report that has to be the same as the old one.

It runs copies of the player's two files in the memory, on the game's own bets. data/two_reports.duckdb is never opened."""
from __future__ import annotations

from .. import reports
from ..paths import ROOT
from ..reports import COMPARE, NEW, Wrong
from ..sqlerrors import explain, tables_of
from ..tools.two_reports import FILE, NOW, THEN
from .base import Report

OTHER_BETS = {"seed": 8, "players": 420, "cancelled": 0.06}
# Two small reports, with one kind of difference in each row. player: (what it is, old row, new row, what the check says if the view gets it wrong)
SAME = ("Malta", 3, 45, 20)
PAIR = {
    1: ("", SAME, SAME, "It shows players who are the same in both reports."),
    2: ("changed", SAME, ("Malta", 4, 45, 20), "It doesn't see it when only `bets` is different."),
    3: ("changed", SAME, ("Malta", 3, 46, 20), "It doesn't see it when only `staked` is different."),
    4: ("changed", SAME, ("Malta", 3, 45, 0), "It doesn't see it when only `paid_out` is different. Add a line for it to the `WHERE`."),
    5: ("changed", SAME, ("Spain", 3, 45, 20), "It doesn't see it when only the country is different. Add a line for it to the `WHERE`."),
    6: ("changed", ("unknown", 3, 45, 20), (None, 3, 45, 20), "It doesn't see it when the country is `NULL` in one of the reports. `<>` can't answer that, but `IS DISTINCT FROM` can."),
    7: ("changed", (None, 3, 45, 20), ("Malta", 3, 45, 20), "It doesn't see it when the country is `NULL` in one of the reports. `<>` can't answer that, but `IS DISTINCT FROM` can."),
    8: ("", (None, 3, 45, 20), (None, 3, 45, 20), "It shows players who are the same in both reports, if their country is `NULL` in both. `IS DISTINCT FROM` treats two `NULL` as equal."),
    9: ("missing", SAME, None, "It doesn't see players who are only in the old report. A `FULL JOIN` keeps them, and `n.player_id IS NULL` finds them."),
    10: ("extra", None, SAME, "It doesn't see players who are only in the new report. A `FULL JOIN` keeps them, and `o.player_id IS NULL` finds them."),
}


def _read(rep: Report, path: str, step: str) -> str:
    file = ROOT / path
    if not rep.check(f"Your file `{path}` is there", file.is_file(), "" if file.is_file() else f"Create it like in {step}."):
        return ""
    try:
        text = file.read_text(encoding="utf-8-sig").rstrip()
    except UnicodeDecodeError:
        rep.fail(f"`{path}` can be read", "Save it in VS Code with the encoding UTF-8.")
        return ""
    if not text.strip():
        rep.fail(f"`{path}` has a query", "The file is empty. Did you save it?")
    return text


def _row(rows: list[tuple] | None) -> str:
    if not rows:
        return "no row"
    if len(rows) > 1:
        return f"{len(rows)} rows"
    country, bets, staked, paid = rows[0]
    return f"country {country or 'NULL'}, {'no' if bets is None else f'{bets:.0f}'} bet{'' if bets == 1 else 's'}, {'NULL' if staked is None else f'{staked:.2f}'} staked and {'NULL' if paid is None else f'{paid:.2f}'} paid out"


def wrong_numbers(con, new: dict[int, list[tuple]]) -> str:
    """What's wrong with the player's report, in a few sentences. Empty if nothing is."""
    con.execute(f"CREATE TEMP TABLE right_one AS {NOW}")
    con.execute(f"CREATE TEMP TABLE same_as_old AS {THEN}")
    right, then = reports.report(con, "right_one"), reports.report(con, "same_as_old")
    wrong = reports.differences(right, new)
    if not wrong:
        return ""
    if new == then:
        return ("Your report is the same as the old one now, also for the three players of step 7. But their bets were cancelled on 2 December, and cancelled bets don't count. "
                "So here, the new report has to be different.")
    twice = next((p for p in wrong if len(new.get(p, [])) > 1), None)
    if twice is not None:
        return f"Player {twice} has {len(new[twice])} rows. There should be one row for each player."
    # The easiest one to understand: a player with few bets
    p = min(wrong, key=lambda p: ((right.get(p) or new[p])[0][1] or 0, p or 0))
    many = f"{len(wrong):,} players aren't right yet" if len(wrong) > 1 else "One player isn't right yet"
    return f"{many}. For example player {p}: the rules give {_row(right.get(p))}, and your report has {_row(new.get(p))}. Look at all bets of this player, like in step 5."


def _new_report(rep: Report, sql: str) -> bool:
    label = "The new report follows the rules, for every player"
    for bets in ({}, OTHER_BETS):
        try:
            with reports.database(**bets) as con:
                why = wrong_numbers(con, reports.run(con, sql))
        except Wrong as exc:
            return rep.fail("Your new report runs", str(exc), explain(sql, exc.error, lambda: exc.tables) if exc.error else None)
        if not bets:
            if not rep.check(label, not why, why or "1,214 players, and every number is right"):
                return False
        else:
            return rep.check("It's also right for other bets", not why, "" if not why else "The game has other players and other bets, with the same tables. There, your query gives wrong numbers. "
                             "Is there a player or a number in it that only fits this file? " + why.split(" Look at all bets")[0])
    return False


def _compare(rep: Report, sql: str) -> bool:
    import duckdb
    try:
        with reports.database(players=0) as con:
            con.execute("CREATE TABLE new_report AS FROM old_report")
            for table, side in (("old_report", 1), ("new_report", 2)):
                con.executemany(f"INSERT INTO {table} VALUES (?, ?, ?, ?, ?)", [(p, *row[side]) for p, row in PAIR.items() if row[side]])
            try:
                con.execute(sql)
                have = [c.lower() for c in reports.tables(con).get("differences", [])]
                if not have:
                    return rep.fail("The view `differences` finds every difference", "The file runs, but there's no view `differences` after it. It has to start with `CREATE OR REPLACE VIEW differences AS`.")
                lost = [c for c in ("player_id", "what") if c not in have]
                if lost:
                    return rep.fail("The view `differences` finds every difference", f"It has no column {' and no column '.join(f'`{c}`' for c in lost)}.")
                rows = con.execute("SELECT player_id, what FROM differences").fetchmany(1000)
            except duckdb.InterruptException:
                raise
            except duckdb.Error as exc:
                return rep.fail("Your comparison runs", str(exc).strip().splitlines()[0], explain(sql, exc, tables_of(con)))
    except Wrong as exc:
        return rep.fail("Your comparison runs", str(exc))
    found: dict = {}
    for player, what in rows:
        if player in found:
            return rep.fail("The view `differences` finds every difference", "It shows some players twice. The two reports belong together on `n.player_id = o.player_id`.")
        found[player] = str(what).strip().lower()
    if None in found:
        return rep.fail("The view `differences` finds every difference", "For some players, `player_id` is `NULL`. `coalesce(o.player_id, n.player_id)` takes the number from the side that has one.")
    why = next((text for p, (kind, _, _, text) in PAIR.items() if (p in found) != bool(kind)), "")
    if not rep.check("The view `differences` finds every difference", not why, why):
        return False
    bad = next(((found[p], kind) for p, (kind, *_) in PAIR.items() if kind and found[p] != kind), None)
    return rep.check("It says what's different", not bad, "" if not bad else f"It says `{bad[0]}` for a player who is `{bad[1]}`. "
                     "`missing` means: only in the old report. `extra`: only in the new one. `changed`: in both, with other values.")


def two_reports(ctx) -> Report:
    rep = Report()
    there = (ROOT / FILE).is_file()
    rep.check("Both reports are there", there, "" if there else "Run `python -m datashift.tools.two_reports` in the VS Code terminal, like in step 1.")
    sql = _read(rep, NEW, "step 2")
    if sql:
        _new_report(rep, sql)
    sql = _read(rep, COMPARE, "step 4")
    if sql:
        _compare(rep, sql)
    return rep
