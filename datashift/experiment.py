"""Runs the player's two SQL files of task 4.A (groups and results of an A/B test): for the pictures in the guide, and for the check.

Like visits.py: the game makes its own copy of the tables in the memory, so it never opens data/page_test.duckdb.
"""
from __future__ import annotations

from collections import Counter
from functools import lru_cache
from math import sqrt

from .reports import Wrong, sandbox
from .tools import page_test as data
from .visits import ask, in_words, make_view, read

GROUPS, RESULTS = "sql/4.A_groups.sql", "sql/4.A_results.sql"
VIEWS = {GROUPS: ("test_groups", ("player_id", "variant", "started_on")), RESULTS: ("results", ("player_id", "variant", "system", "came_back"))}
RIGHT = {
    GROUPS: """
        CREATE VIEW test_groups AS
        SELECT player_id, min(variant) AS variant, CAST(min(opened_at) AS DATE) AS started_on
        FROM assigned GROUP BY player_id HAVING count(DISTINCT variant) = 1""",
    RESULTS: """
        CREATE VIEW results AS
        SELECT g.player_id, g.variant, p.system, CASE WHEN count(v.day) > 0 THEN 1 ELSE 0 END AS came_back
        FROM test_groups AS g JOIN players AS p ON p.player_id = g.player_id
        LEFT JOIN visits AS v ON v.player_id = g.player_id AND v.day BETWEEN g.started_on + 1 AND g.started_on + 7
        GROUP BY g.player_id, g.variant, p.system""",
}
TOO_MUCH = 3                # a surprise like this comes from a fair coin about three times in 1,000 tests


def surprise(a: int, b: int) -> float:
    """How far two groups are from fifty-fifty. A fair coin nearly always stays below 2."""
    return abs(a - b) / sqrt(a + b) if a + b else 0.0


def groups(con, sql: str) -> list[tuple]:
    make_view(con, GROUPS, sql, *VIEWS[GROUPS])
    return ask(con, "SELECT CAST(player_id AS INTEGER), CAST(variant AS VARCHAR), CAST(started_on AS DATE) FROM test_groups ORDER BY ALL LIMIT 200000")


def results(con, sql: str) -> list[tuple]:
    make_view(con, RESULTS, sql, *VIEWS[RESULTS])
    return ask(con, "SELECT CAST(player_id AS INTEGER), CAST(variant AS VARCHAR), CAST(system AS VARCHAR), CAST(came_back AS INTEGER) FROM results ORDER BY ALL LIMIT 200000")


def groups_wrong(found: list[tuple], w: data.World) -> str:
    """What's wrong with the player's view `test_groups`, or an empty text."""
    right = data.groups(w)
    if not found:
        return "The view has no rows. Is the condition after `HAVING` ever true?"
    times = Counter(p for p, *_ in found)
    twice = next((p for p, n in times.items() if n > 1), None)
    if twice is not None:
        return f"Player {twice} is there {times[twice]} times. Everybody needs exactly one row, so only `player_id` belongs after `GROUP BY`."
    mine = {p: (v, day) for p, v, day in found}
    both = {p for p, _, _ in w.assigned} - set(right)
    if set(mine) <= both:
        return "Only the players who got both pages are left. It's the other way round: they have to go, so `count(DISTINCT variant)` should be 1."
    if set(mine) >= both and both:
        return f"{len(both)} players got A **and** B, because the server was started again on 5 November, and they're still in your view. `HAVING count(DISTINCT variant) = 1` keeps only the players with one page."
    lost = [p for p in right if p not in mine]
    if lost and all(p not in {q for q, _, _ in w.seen} for p in lost):
        return f"{len(lost)} players are missing. All of them are players who never saw the page. Your rows should come from `assigned`, the list of the server, and not from `seen`."
    if lost:
        rows = Counter(p for p, _, _ in w.assigned)
        if all(rows[p] > 1 for p in lost):
            return f"{len(lost)} players are missing: everybody who has opened the app more than once. Do you count rows? `count(DISTINCT variant)` counts how many **different** pages somebody got."
        return f"{len(lost)} players are missing, for example {lost[0]}. Everybody who always got the same page belongs into the view."
    if extra := [p for p in mine if p not in right]:
        return f"Player {extra[0]} shouldn't be there. `HAVING count(DISTINCT variant) = 1` keeps only the players who always got the same page."
    if wrong := next((p for p in right if mine[p][0] != right[p][0]), None):
        return f"Player {wrong} got page {right[wrong][0]}, and your view says {mine[wrong][0]}."
    if wrong := next((p for p in right if mine[p][1] != right[p][1]), None):
        return f"Player {wrong} opened the app for the first time on {right[wrong][1]:%d %B}, and your view says {mine[wrong][1]:%d %B}. The first day is the smallest one: `min(opened_at)`."
    return ""


def results_wrong(found: list[tuple], w: data.World) -> str:
    """What's wrong with the player's view `results`, if `test_groups` was right."""
    start = {p: day for p, (_, day) in data.groups(w).items()}
    right, mine = data.came_back(w, start), {p: back for p, _, _, back in found}
    if not found:
        return "The view has no rows. Every row should come from `test_groups`."
    if len(found) != len(mine):
        twice = next(p for p, n in Counter(p for p, *_ in found).items() if n > 1)
        return f"Player {twice} is there more than once. One row for each player: the days of the visits don't belong after `GROUP BY`."
    if bad := next((p for p, back in mine.items() if back not in (0, 1)), None):
        return f"For player {bad}, `came_back` is {'empty' if mine[bad] is None else mine[bad]}. It's a yes or a no, so it should be 1 or 0."
    lost = [p for p in right if p not in mine]
    if lost and not any(right[p] for p in lost):
        return f"{len(lost):,} players are missing: everybody who didn't come back. You need a `LEFT JOIN`, and the condition with the days belongs after its `ON`, not into a `WHERE`. Otherwise, it looks as if 100% come back."
    if lost:
        return f"{len(lost):,} players are missing, for example {lost[0]}. Everybody from `test_groups` belongs into the view."
    wrong = [p for p in right if mine.get(p) != right[p]]
    if not wrong:
        return "" if len(mine) == len(right) else "There are players in the view who aren't in `test_groups`."
    days = {p: [] for p in wrong}
    for p, d in w.visits:
        if p in days:
            days[p].append((d - start[p]).days)
    more = [p for p in wrong if mine[p]]
    # The first day comes first: everybody has it, so whoever counts it also counts the players with other wrong days
    for reason, says in ((lambda n: n == 0, "was only there on the first day, and that isn't coming back. The first day that counts is `g.started_on + 1`."),
                         (lambda n: n < 0, "was only there **before** the test began, and that says nothing about the page. The first day that counts is `g.started_on + 1`."),
                         (lambda n: n > data.WEEK, "came back only after more than seven days. The last day that counts is `g.started_on + 7`.")):
        if p := next((p for p in more if any(reason(n) for n in days[p]) and all(reason(n) or n == 0 for n in days[p])), None):
            return f"Your view says that player {p} came back. But this player {says}"
    p = next((p for p in wrong if not mine[p]), wrong[0])
    if not mine[p]:
        n = min(n for n in days[p] if 1 <= n <= data.WEEK)
        return f"Player {p} was there again {'on the next day' if n == 1 else f'{n} days after the first one'}, but your view says 0. The days from `g.started_on + 1` to `g.started_on + 7` count, both of them included."
    return f"Your view says that player {p} came back, and that isn't right. Only the days from `g.started_on + 1` to `g.started_on + 7` count."


def _count(pairs) -> dict:
    """{"A": {system: n}, "B": …}"""
    out: dict = {v: dict.fromkeys(data.SHARES, 0) for v in "AB"}
    for v, system in pairs:
        if v in out and system in out[v]:
            out[v][system] += 1
    return out


@lru_cache(maxsize=16)
def shown(groups_sql: str | None, results_sql: str | None) -> dict:
    """What the player's files say: how many players each half has, and how many of them came back."""
    out: dict = {"groups": None, "back": None, "error": None, "wrong": ""}
    if not groups_sql:
        return out
    w = data.make(**data.GAME)
    now, sql = GROUPS, groups_sql
    try:
        with sandbox(data.fill) as con:
            found, system = groups(con, groups_sql), dict(w.players)
            out["groups"], out["wrong"] = _count((v, system.get(p)) for p, v, _ in found), groups_wrong(found, w)
            if results_sql and not out["wrong"]:
                now, sql = RESULTS, results_sql
                found = results(con, results_sql)
                out["wrong"] = results_wrong(found, w)
                out["back"] = _count((v, s) for _, v, s, back in found if back == 1)
    except Wrong as exc:
        out["error"] = {"file": now, "text": in_words(now, sql, exc).replace("**", "")}
    out["wrong"] = out["wrong"].replace("**", "")
    return out


def picture() -> dict:
    """For the page: the groups of the first report, and what comes out of the player's files."""
    w = data.make(**data.GAME)
    system = dict(w.players)
    out = {"systems": list(data.SHARES), "old": data.OLD, "seen": _count((v, system[p]) for p, v, _ in w.seen),
           "first": {v: percent for v, _, percent in data.first_report(w)}}
    try:
        return {**out, **shown(read(GROUPS), read(RESULTS))}
    except Wrong as exc:
        return {**out, "groups": None, "back": None, "wrong": "", "error": {"file": "", "text": str(exc)}}
