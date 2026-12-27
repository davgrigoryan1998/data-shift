"""The check of task 4.S: days on the player's own clock, days in a row, and a calendar.

It runs copies of the player's three files in the memory, on the game's own bets. data/streaks.duckdb is never opened."""
from __future__ import annotations

from datetime import date

from .. import streaks, visits
from ..reports import Wrong, sandbox
from ..sqlerrors import explain
from ..streaks import CALENDAR, DAYS, OLD_DAYS, RIGHT, STREAKS, islands, run
from ..tools import streak_bets
from ..visits import ask
from .base import Report

OTHER = {"seed": 5, "players": 200, "lanes": False}
EVERY_DAY = "Every day is a day on the player's own clock"

# Single players for the view `streaks`, each with one thing that's easy to get wrong. player: (their days in October, what the check says)
RUNS = {
    1: ([5, 6, 7, 8], "Four days in a row are one streak. Do the days get a number in the order of the day?"),
    2: ([5, 6, 7, 9, 10], "When a day is missing, a new streak begins."),
    3: ([6, 7, 8, 9], "Four days in a row are one streak, also when other players have the same days."),
    4: ([20], "One single day is a streak of 1. Is there a condition that throws it out?"),
    5: ([30, 31, 32, 33], "A streak goes on into the next month."),
    6: ([4, 6, 8, 10], "Somebody who plays on every second day never has two days in a row."),
}


def _named(exc: Wrong, sql: str) -> dict | None:
    return explain(sql, exc.error, lambda: exc.tables or {}) if exc.error else None


def _day(n: int) -> date:
    return date.fromordinal(date(2026, 9, 30).toordinal() + n)


def days_wrong(con) -> str:
    """What's wrong with the player's view `player_days`, or an empty text. The right one is made next to it."""
    con.execute(RIGHT[DAYS].replace("VIEW player_days", "TEMP TABLE right_days"))
    con.execute(OLD_DAYS.replace("VIEW player_days", "TEMP TABLE utc_days"))
    kind = {name.lower(): t for name, t, *_ in ask(con, "DESCRIBE player_days")}["day"]
    if kind != "DATE":
        return f"`day` is {kind}, so there's still a time in it. `CAST(… AS DATE)` keeps only the day."
    ask(con, "CREATE TEMP TABLE theirs AS SELECT CAST(player_id AS INTEGER) AS player_id, day FROM player_days")
    rows, different, right = ask(con, "SELECT count(*), (SELECT count(*) FROM (SELECT DISTINCT player_id, day FROM theirs)), (SELECT count(*) FROM right_days) FROM theirs")[0]
    same = lambda table: not ask(con, f"SELECT 1 FROM ((FROM theirs EXCEPT FROM {table}) UNION ALL (FROM {table} EXCEPT FROM theirs)) LIMIT 1")
    if same("utc_days") and rows == different:
        return "These are still UTC days, like in the old job. Join `players` and `countries`, and take `c.time_zone` for `AT TIME ZONE`."
    if rows > different:
        return f"The view has {rows:,} rows for {different:,} days. Somebody who makes five bets on one day should be there once. `DISTINCT` after `SELECT` does that."
    if same("right_days"):
        return ""
    gone = ask(con, "SELECT p.country, count(DISTINCT p.player_id) FROM players AS p JOIN right_days AS r ON r.player_id = p.player_id WHERE p.player_id NOT IN (SELECT player_id FROM theirs WHERE player_id IS NOT NULL) GROUP BY 1 ORDER BY 2 DESC")
    if gone:
        return f"{sum(n for _, n in gone):,} players are missing, for example from {gone[0][0]}. Do the joins compare `player_id` with `player_id`, and `country` with `country`?"
    # Which players have wrong days, and only before or only after the change of the clocks?
    bad = ask(con, "SELECT p.country, count(*) FILTER (WHERE day < DATE '2026-10-25'), count(*) FILTER (WHERE day >= DATE '2026-10-25'), min(player_id), min(day) "
                   "FROM ((FROM theirs EXCEPT FROM right_days) UNION ALL (FROM right_days EXCEPT FROM theirs)) JOIN players AS p USING (player_id) GROUP BY 1 ORDER BY 2 + 3 DESC")
    if not bad:
        return f"The view has {different:,} days, and it should have {right:,}. Every row should come from `bets`."
    if not any(before for _, before, *_ in bad):
        return "Until 24 October, all days are right. After that, some of them are wrong, because the clocks have changed. Don't add the hours yourself. `AT TIME ZONE` knows what to do when it gets the name of the time zone."
    names = [c for c, *_ in bad]
    return f"The days of some players aren't right, for example from {names[0]}. " + (
        "Every country has its own time zone, and it's in the table `countries`." if len(names) < len(streak_bets.COUNTRIES) else "Is it `AT TIME ZONE c.time_zone`, straight after `b.placed_at`?")


def _days(rep: Report, sql: str) -> bool:
    for week in ({}, OTHER):
        try:
            with sandbox(lambda con: streak_bets.fill(con, **week)) as con:
                run(con, DAYS, sql)
                wrong = days_wrong(con)
        except Wrong as exc:
            return rep.fail(f"`{DAYS}` runs", str(exc), _named(exc, sql))
        if not week:
            if not rep.check(EVERY_DAY, not wrong, wrong or "Once for each day, in summer time and in winter time"):
                return False
        elif wrong:
            return rep.fail("It's also right for other players", "The game has other players, too. There, your view is wrong. Is there a number in it that only fits this file? " + wrong)
    return True


def _runs(con, only: int | None = None) -> None:
    con.execute("CREATE TABLE player_days (player_id INTEGER, day DATE)")
    rows = [(p, _day(d)) for p, (days, _) in RUNS.items() for d in days if only in (None, p)]
    con.executemany("INSERT INTO player_days VALUES (?, ?)", rows[::2] + rows[1::2])        # not in order, like in a real table


def _streaks(rep: Report, days: str, sql: str) -> bool:
    label = "Every streak is there, with its first day, its last day and its length"
    ask_streaks = "SELECT CAST(player_id AS INTEGER), CAST(first_day AS DATE), CAST(last_day AS DATE), CAST(days AS BIGINT) FROM streaks ORDER BY ALL"
    why = ""
    try:
        with sandbox(_runs) as con:
            run(con, STREAKS, sql)
            rows = ask(con, ask_streaks)
        found = {p: [r[1:] for r in rows if r[0] == p] for p in RUNS}
        for player, (theirs, says) in RUNS.items():
            right = [(_day(a), _day(b), b - a + 1) for a, b in islands(theirs)]
            if found[player] != right and not why:
                if [r[:2] for r in found[player]] == [r[:2] for r in right]:
                    why = "The first and the last days are right, but `days` isn't. It's the number of rows on the pile: `count(*)`."
                elif sum(r[3] or 0 for r in rows) == sum(len(d) for d, _ in RUNS.values()) and len(rows) == sum(len(d) for d, _ in RUNS.values()):
                    why = "Every day is a streak of its own. `island` should be the same for all days in a row: take the number away from the day, `day - n`. And the numbers have to start again for every player (`PARTITION BY player_id`)."
                else:
                    with sandbox(lambda con: _runs(con, player)) as con:            # is it right when nobody else is there?
                        run(con, STREAKS, sql)
                        alone = [r[1:] for r in ask(con, ask_streaks)] == right
                    why = "Every player has their own streaks. Does `PARTITION BY player_id` stand in the window, and is `player_id` in the `GROUP BY`, too?" if alone else says
        if not why:
            with sandbox(streak_bets.fill) as con:
                run(con, DAYS, days)
                run(con, STREAKS, sql)
                mine = ask(con, ask_streaks)
                con.execute(RIGHT[STREAKS].replace("VIEW streaks", "TEMP VIEW right_streaks"))
                right = ask(con, ask_streaks.replace("FROM streaks", "FROM right_streaks"))
            if mine != right:
                why = f"With the real bets, your view has {len(mine):,} streaks, and there are {len(right):,}. Is there a `WHERE` or a `HAVING` that throws some of them out?"
    except Wrong as exc:
        return rep.fail(f"`{STREAKS}` runs", str(exc), _named(exc, sql))
    return rep.check(label, not why, why or f"{len(right):,} streaks")


def _calendar(rep: Report, sql: str) -> bool:
    label = "The calendar has every day, also the ones when nothing happened"
    try:
        with sandbox(lambda con: streak_bets.fill(con, players=0, lanes=False)) as con:       # it needs no bets
            run(con, CALENDAR, sql)
            mine = ask(con, "SELECT CAST(day AS DATE), CAST(weekday AS VARCHAR), CAST(hours AS BIGINT) FROM calendar ORDER BY 1")
            con.execute("DROP VIEW calendar")
            con.execute(RIGHT[CALENDAR])
            right = ask(con, "SELECT * FROM calendar ORDER BY 1")
    except Wrong as exc:
        return rep.fail(f"`{CALENDAR}` runs", str(exc), _named(exc, sql))
    have, want = [r[0] for r in mine], [r[0] for r in right]
    show = lambda d: f"{d.day} {d:%B}"
    why = ""
    if not have or None in have:
        why = "The view has no days, or some are empty. Does `generate_series` go from the first day to the last one, in steps of `INTERVAL '1 day'`?"
    elif len(have) != len(set(have)):
        why = "Some days are there twice. Every day needs exactly one row."
    elif have != want:
        lost = [d for d in want if d not in have]
        why = (f"{show(lost[0])} is missing. The calendar goes from 1 October to 8 November, with both of these days." if lost else
               f"The calendar goes on until {show(have[-1])}, but the last day should be 8 November." if have[-1] > want[-1] else f"The calendar starts on {show(have[0])}, but the first day should be 1 October.")
    elif bad := next((r for r, w in zip(mine, right) if r[1] != w[1]), None):
        why = f"For {show(bad[0])}, `weekday` is {'empty' if bad[1] is None else f'`{bad[1]}`'}. It should be the name of the day, like `{right[mine.index(bad)][1]}`: `dayname(day)`."
    elif bad := next((r for r, w in zip(mine, right) if r[2] != w[2]), None):
        why = f"{show(bad[0])} should have {right[mine.index(bad)][2]} hours, and your view says {bad[2]}. Count from midnight to midnight, on the clock in Helsinki."
    return rep.check(label, not why, why or f"{len(want)} days, and one of them has 25 hours")


def streaks_check(ctx) -> Report:
    rep = Report()
    there = (visits.ROOT / streak_bets.FILE).is_file()
    rep.check("The bets of the six weeks are there", there, "" if there else "Run `python -m datashift.tools.streak_bets` in the VS Code terminal, like in step 1.")
    files: dict[str, str] = {}
    for path, step in ((DAYS, "step 2"), (STREAKS, "step 3"), (CALENDAR, "step 5")):
        try:
            text = visits.read(path)
        except Wrong as exc:
            rep.fail(f"Your file `{path}` is there", str(exc))
            continue
        is_file = (visits.ROOT / path).is_file()
        if rep.check(f"Your file `{path}` is there", bool(text), "" if text else "The file is empty. Did you save it?" if is_file else f"Create it like in {step}."):
            files[path] = text
    if DAYS in files and _days(rep, files[DAYS]) and STREAKS in files:
        _streaks(rep, files[DAYS], files[STREAKS])
    if CALENDAR in files:
        _calendar(rep, files[CALENDAR])
    return rep
