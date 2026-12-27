"""The check of task 4.F: app events in JSON, visits, and a funnel.

It runs copies of the player's three files in the memory, on the game's own events. data/app_taps.duckdb is never opened."""
from __future__ import annotations

import json
import random
from datetime import datetime, timedelta

from .. import visits
from ..reports import Wrong, sandbox
from ..sqlerrors import explain
from ..tools import app_taps
from ..visits import EVENTS, FUNNEL, RIGHT, STEPS, VISITS, ask, run
from .base import Report

OTHER = {"seed": 8, "players": 300, "lanes": False}
DAY = datetime(2026, 12, 9, 20)
# A few players, each with one thing that's easy to get wrong. player: (seconds after 20:00 for every event, the visits, what the check says)
PAUSES = {
    1: ((0, 600, 1200), 1, "Three events with ten minutes between them are one visit. Only an event after a long pause gets a 1. And does your limit have its unit, `'30 minutes'`?"),
    2: ((0, 60, 1860), 1, "A pause of exactly 30 minutes is still the same visit. Only **more than** 30 minutes start a new one."),
    3: ((0, 60, 1861), 2, "After a pause of 30 minutes and one second, a new visit starts. Compare the whole time, not only the minutes."),
    4: ((13200, 14100, 15000, 15900), 1, "A visit that goes on after midnight is still one visit. The day doesn't matter, only the pause."),
    5: ((0, 90000), 2, "The next day at nearly the same time is a new visit."),
    6: ((0, 0, 30), 1, "Two events in the same second belong to the same visit."),
    7: ((300, 900, 5000, 5100, 12000), 3, "Somebody with two long pauses has three visits."),
}


def _named(exc: Wrong, path: str, sql: str) -> dict | None:
    return explain(sql, exc.error, lambda: exc.tables or {}) if exc.error else None


def _pauses(con, apart: bool = False) -> None:
    """The players of PAUSES, instead of the big table: all on the same evening, or one after the other. The first event of everybody arrives last, because the phone had no network."""
    rnd, rows = random.Random(1), []
    for player, (seconds, _, _) in PAUSES.items():
        for i, s in enumerate(seconds):
            at = DAY + timedelta(seconds=s, days=player * 9 if apart else 0)
            event = app_taps._event(rnd, player, (app_taps.OLD, app_taps.NEW)[player % 2], "ios", at, "game_open", {"game": "La Liga"})
            rows.append((at + timedelta(days=2) if i == 0 else at, json.dumps(event)))
    con.execute("CREATE TABLE raw_events (received_at TIMESTAMP, event JSON)")
    con.execute("CREATE TABLE payments (payment_id INTEGER, player_id INTEGER, amount DECIMAL(10,2), paid_at TIMESTAMP)")
    con.executemany("INSERT INTO raw_events VALUES (?, ?)", sorted(rows))


def events_wrong(con) -> list[tuple[str, str]]:
    """What's wrong with the player's view `events`: [(which line of the check, why)]. The right one is made next to it."""
    con.execute(RIGHT[EVENTS].replace("VIEW events", "TEMP TABLE right_events"))
    types = {name.lower(): kind for name, kind, *_ in ask(con, "DESCRIBE events")}
    out: list[tuple[str, str]] = []
    if not types["happened_at"].startswith("TIMESTAMP"):
        return [("rest", f"`happened_at` is {types['happened_at']}, not a time. With `CAST(… AS TIMESTAMP)`, the database can work out how long a pause was.")]
    ask(con, "CREATE TEMP TABLE theirs AS SELECT CAST(event_id AS VARCHAR) AS event_id, CAST(player_id AS VARCHAR) AS player_id, happened_at, CAST(name AS VARCHAR) AS name, "
             "CAST(version AS VARCHAR) AS version, CAST(system AS VARCHAR) AS system, CAST(method AS VARCHAR) AS method FROM events")
    rows, ids, right = ask(con, "SELECT count(*), count(DISTINCT event_id), (SELECT count(*) FROM right_events) FROM theirs")[0]
    if ask(con, "SELECT count(*) FROM theirs WHERE event_id LIKE '\"%'")[0][0]:
        return [("rest", "The values still have quotation marks around them. `->` gives a piece of JSON, and `->>` gives text. The last arrow has to be `->>`.")]
    if not ids:
        return [("once", "`event_id` is empty in every row. How is the key written in the JSON?")]
    if ids > right:
        return [("once", f"The view has {ids - right:,} events that the app has never sent. Every row should come from `raw_events`.")]
    if ids < right:
        out.append(("once", f"{right - ids:,} events are missing. Is there a `WHERE` that throws them out?"))
    elif rows > ids:
        out.append(("once", f"The view has {rows:,} rows for {ids:,} events, so some of them are there twice. The phone sends an event again when it gets no answer. One word after `SELECT` throws away the repeated rows."
                    if rows <= right * 1.2 else f"The view has {rows:,} rows for {ids:,} events. Is there a join that repeats them?"))
    both = "FROM theirs t JOIN right_events r USING (event_id) WHERE "
    lost = dict(ask(con, f"SELECT r.version, count(*) {both} t.player_id IS NULL GROUP BY 1 ORDER BY 1"))
    if lost:
        v, n = next(iter(lost.items()))
        out.append(("player", f"{n:,} events from version {v} have no player. Look at one of them: under which key is the player there? `coalesce(a, b)` takes the first value that isn't `NULL`."))
    elif n := ask(con, f"SELECT count(*) {both} t.player_id <> CAST(r.player_id AS VARCHAR)")[0][0]:
        out.append(("player", f"{n:,} events have another player than in the JSON."))
    if n := ask(con, f"SELECT count(*) {both} t.name = 'deposit_success'")[0][0]:
        out.append(("name", f"In {n:,} events, the last step of a deposit is still called `deposit_success`. Give it the same name as in the old version: `deposit_done`."))
    elif row := ask(con, f"SELECT r.name, t.name {both} t.name IS DISTINCT FROM r.name LIMIT 1"):
        out.append(("name", f"An event with the name `{row[0][0]}` has {'no name' if row[0][1] is None else f'the name `{row[0][1]}`'} in your view."))
    for column, where in (("happened_at", "the key `at`. `received_at` is the time when it arrived, and that can be hours later"), ("version", "`app`, and there `version`"), ("system", "`app`, and there `system`"),
                          ("method", "`data`, and there `method`")):
        if row := ask(con, f"SELECT t.event_id, CAST(t.{column} AS VARCHAR), CAST(r.{column} AS VARCHAR) {both} t.{column} IS DISTINCT FROM r.{column} ORDER BY 1 LIMIT 1"):
            event, have, want = row[0]
            out.append(("rest", f"`{column}` isn't right yet. In event `{event}`, it should be {f'`{want}`' if want else 'empty'}, and your view has {f'`{have}`' if have else 'nothing'} there. It comes from {where}."))
            break
    return out


LINES = {"once": "`events` has every event, and only once", "player": "Every event has its player, in both versions of the app", "name": "The same step has the same name in both versions",
         "rest": "The other columns are right"}


def _events(rep: Report, sql: str) -> bool:
    for events in ({}, OTHER):
        try:
            with sandbox(lambda con: app_taps.fill(con, **events)) as con:
                run(con, EVENTS, sql)
                wrong = dict(reversed(events_wrong(con)))
        except Wrong as exc:
            return rep.fail(f"`{EVENTS}` runs", str(exc), _named(exc, EVENTS, sql))
        if not events:
            for key, label in LINES.items():
                rep.check(label, key not in wrong, wrong.get(key, ""))
            if wrong:
                return False
        elif wrong:
            return rep.fail("It's also right for another week", "The game has a second week, with other players. There, your view is wrong. Is there a number in it that only fits this file? " + next(iter(wrong.values())))
    return True


def _visits(rep: Report, events: str, sql: str) -> bool:
    label = "A new visit starts after a pause of more than 30 minutes"
    try:
        both = []
        for apart in (True, False):
            with sandbox(lambda con: _pauses(con, apart)) as con:
                run(con, EVENTS, events)
                run(con, VISITS, sql)
                rows = ask(con, "SELECT CAST(player_id AS INTEGER), count(*), count(DISTINCT visit), count(visit) FROM numbered_events GROUP BY 1")
                order = ask(con, "SELECT count(*) FROM (SELECT visit < lag(visit) OVER (PARTITION BY player_id ORDER BY happened_at) AS back FROM numbered_events) WHERE back")[0][0]
                both.append({p: (n, v, has) for p, n, v, has in rows})
        found, together = both
        if sum(n for n, _, _ in found.values()) != sum(len(s) for s, _, _ in PAUSES.values()):
            return rep.fail(label, "`numbered_events` should have one row for each event, exactly like `events`. A window function (`OVER`) keeps all rows, so there's no `WHERE` and no `GROUP BY` in it.")
        if any(has < n for n, _, has in found.values()):
            return rep.fail(label, "For some events, `visit` is `NULL`. The first event of a player has no event before it, so `lag` gives `NULL` there. It has to count as a new visit, too.")
        right = {p: v for p, (_, v, _) in PAUSES.items()}
        if all(v == 1 for _, v, _ in found.values()):
            return rep.fail(label, "Every player has only one visit. Does the 1 come after a long pause? And is there an `ORDER BY` in the window of the running total? Without it, all rows get the same sum.")
        why = next((PAUSES[p][2] for p in PAUSES if found.get(p, (0, 0, 0))[1] != right[p]), "")
        if not why and any(together.get(p, (0, 0, 0))[1] != right[p] for p in PAUSES):
            why = "When two players use the app at the same time, their visits get mixed up. Both windows need a `PARTITION BY player_id`: the one with `lag`, and the running total."
        with sandbox(app_taps.fill) as con:
            run(con, EVENTS, events)
            run(con, VISITS, sql)
            con.execute((RIGHT[VISITS]).replace("VIEW numbered_events", "TEMP TABLE right_visits"))
            n, want = ask(con, "SELECT (SELECT count(*) FROM (SELECT DISTINCT player_id, visit FROM numbered_events)), (SELECT count(*) FROM (SELECT DISTINCT player_id, visit FROM right_visits))")[0]
    except Wrong as exc:
        return rep.fail(f"`{VISITS}` runs", str(exc), _named(exc, VISITS, sql))
    if order:
        why = why or "The number of the visit should grow with the time: first visit 1, then visit 2."
    if not why and n != want:
        why = f"In the week of the app, your file finds {n:,} visits, and there are {want:,}."
    return rep.check(label, not why, why or f"{want:,} visits, and every pause is right")


def _funnel(rep: Report, events: str, numbered: str, sql: str) -> bool:
    label = "The funnel counts visits, step by step"
    for week in ({}, OTHER):
        try:
            with sandbox(lambda con: app_taps.fill(con, **week)) as con:
                run(con, EVENTS, events)
                run(con, VISITS, numbered)
                run(con, FUNNEL, sql)
                columns = ("visits", *STEPS)
                rows = ask(con, f"SELECT CAST(version AS VARCHAR), {', '.join(f'CAST({c} AS BIGINT)' for c in columns)} FROM funnel ORDER BY 1")
                taps = {(v, s): n for v, s, n in ask(con, "SELECT version, name, count(*) FROM numbered_events GROUP BY ALL")}
                con.execute("DROP VIEW funnel")
                con.execute("DROP VIEW numbered_events")
                con.execute(RIGHT[VISITS])
                con.execute(RIGHT[FUNNEL])
                right = ask(con, "SELECT * FROM funnel ORDER BY 1")
        except Wrong as exc:
            return rep.fail(f"`{FUNNEL}` runs", str(exc), _named(exc, FUNNEL, sql))
        why = ""
        if [r[0] for r in rows] != [r[0] for r in right]:
            why = f"There should be one row for each version of the app, so {len(right)} rows. Your view has {len(rows)}."
        else:
            names = dict(zip(STEPS, ("deposit_open", "deposit_method", "deposit_confirm", "deposit_done")))
            for mine, good in zip(rows, right):
                for c, have, want in zip(columns, mine[1:], good[1:]):
                    if have != want and not why:
                        why = f"In version {good[0]}, `{c}` should be {want:,}, and your view has {'nothing' if have is None else f'{have:,}'}."
                        if c in names and have == taps.get((good[0], names[c])):
                            why += " That's the number of taps. Somebody who taps three times in one visit counts once."
                        elif c in names:
                            why += f" It's the number of visits with at least one `{names[c]}`."
                        else:
                            why += " It's the number of all visits, also the ones without a deposit."
        if not week:
            if not rep.check(label, not why, why):
                return False
        elif why:
            return rep.fail("The funnel is also right for another week", "The game has a second week, with other players. " + why)
    return True


def app_visits(ctx) -> Report:
    rep = Report()
    there = (visits.ROOT / app_taps.FILE).is_file()
    rep.check("The events of the app are there", there, "" if there else "Run `python -m datashift.tools.app_taps` in the VS Code terminal, like in step 1.")
    files: dict[str, str] = {}
    for path, step in ((EVENTS, "step 2"), (VISITS, "step 4"), (FUNNEL, "step 5")):
        try:
            text = visits.read(path)
        except Wrong as exc:
            rep.fail(f"Your file `{path}` is there", str(exc))
            continue
        is_file = (visits.ROOT / path).is_file()
        if rep.check(f"Your file `{path}` is there", bool(text), "" if text else "The file is empty. Did you save it?" if is_file else f"Create it like in {step}."):
            files[path] = text
    if EVENTS in files and _events(rep, files[EVENTS]) and VISITS in files and _visits(rep, files[EVENTS], files[VISITS]) and FUNNEL in files:
        _funnel(rep, files[EVENTS], files[VISITS], files[FUNNEL])
    return rep
