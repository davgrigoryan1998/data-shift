"""Runs the player's three files of task 4.S (days, streaks, calendar): for the picture in the guide, and for the check.

Like visits.py: the game makes its own copy of the tables in the memory, so it never opens data/streaks.duckdb.
"""
from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache

from .reports import Wrong, sandbox
from .tools import streak_bets
from .visits import ask, in_words, make_view, read

DAYS, STREAKS, CALENDAR = "sql/4.S_days.sql", "sql/4.S_streaks.sql", "sql/4.S_calendar.sql"
VIEWS = {DAYS: ("player_days", ("player_id", "day")), STREAKS: ("streaks", ("player_id", "first_day", "last_day", "days")), CALENDAR: ("calendar", ("day", "weekday", "hours"))}
RIGHT = {
    DAYS: """
        CREATE VIEW player_days AS
        SELECT DISTINCT b.player_id, CAST(b.placed_at AT TIME ZONE c.time_zone AS DATE) AS day
        FROM bets AS b JOIN players AS p ON p.player_id = b.player_id JOIN countries AS c ON c.country = p.country""",
    STREAKS: """
        CREATE VIEW streaks AS
        WITH numbered AS (SELECT player_id, day, day - CAST(row_number() OVER (PARTITION BY player_id ORDER BY day) AS INTEGER) AS island FROM player_days)
        SELECT player_id, min(day) AS first_day, max(day) AS last_day, count(*) AS days FROM numbered GROUP BY player_id, island""",
    CALENDAR: """
        CREATE VIEW calendar AS
        WITH all_days AS (SELECT CAST(d AS DATE) AS day FROM generate_series(DATE '2026-10-01', DATE '2026-11-08', INTERVAL '1 day') AS t(d))
        SELECT day, dayname(day) AS weekday,
               date_diff('hour', CAST(day AS TIMESTAMP) AT TIME ZONE 'Europe/Helsinki', CAST(day + 1 AS TIMESTAMP) AT TIME ZONE 'Europe/Helsinki') AS hours
        FROM all_days""",
}
# What the old job did
OLD_DAYS = "CREATE VIEW player_days AS SELECT DISTINCT player_id, CAST(placed_at AT TIME ZONE 'UTC' AS DATE) AS day FROM bets"
SHOWN = date(2026, 10, 12), 23          # the first day in the picture, and how many days it has


def run(con, path: str, sql: str) -> None:
    make_view(con, path, sql, *VIEWS[path])


def islands(days: list[int]) -> list[list[int]]:
    """[1, 2, 3, 7] → [[1, 3], [7, 7]]"""
    out: list[list[int]] = []
    for d in days:
        if out and out[-1][1] == d - 1:
            out[-1][1] = d
        else:
            out.append([d, d])
    return out


@lru_cache(maxsize=4)
def lanes() -> tuple:
    """The five players of the picture: (player, country, the days when they really played, counted from the first day of the picture)"""
    return tuple((player, country, tuple(sorted({(at.date() - SHOWN[0]).days for at in times}))) for player, (country, times) in streak_bets.LANES.items())


@lru_cache(maxsize=16)
def played(days: str | None, streaks: str | None) -> dict:
    """What comes out of the player's files for these five: {"mine": {player: [day, …]}, "streaks": {player: [[first, last, days], …]}, "error": {"file", "text"}}"""
    out: dict = {"mine": None, "streaks": None, "error": None}
    if not days:
        return out
    now, sql = DAYS, days
    ids = ", ".join(str(p) for p, *_ in lanes())
    count = lambda d: (d - SHOWN[0]).days
    try:
        with sandbox(streak_bets.fill) as con:
            run(con, DAYS, days)
            rows = ask(con, f"SELECT DISTINCT CAST(player_id AS INTEGER), CAST(day AS DATE) FROM player_days WHERE CAST(player_id AS INTEGER) IN ({ids}) AND day IS NOT NULL ORDER BY 1, 2")
            out["mine"] = {p: [count(d) for q, d in rows if q == p] for p, *_ in lanes()}
            if streaks:
                now, sql = STREAKS, streaks
                run(con, STREAKS, streaks)
                rows = ask(con, f"SELECT CAST(player_id AS INTEGER), CAST(first_day AS DATE), CAST(last_day AS DATE), CAST(days AS BIGINT) FROM streaks "
                                f"WHERE CAST(player_id AS INTEGER) IN ({ids}) AND first_day IS NOT NULL AND last_day IS NOT NULL ORDER BY 1, 2, 3 LIMIT 200")
                out["streaks"] = {p: [[count(a), count(b), n] for q, a, b, n in rows if q == p] for p, *_ in lanes()}
    except Wrong as exc:
        out["error"] = {"file": now, "text": in_words(now, sql, exc)}
    return out


def picture() -> dict:
    """For the page: which days five players really played, and what the player's files make of it now."""
    first, long = SHOWN
    out = {"days": [(first + timedelta(days=i)).isoformat() for i in range(long)],
           "players": [{"player": p, "country": c, "real": list(d), "streaks": [[a, b, b - a + 1] for a, b in islands(list(d))]} for p, c, d in lanes()]}
    try:
        files = read(DAYS), read(STREAKS)
    except Wrong as exc:
        return {**out, "mine": None, "streaks": None, "error": {"file": "", "text": str(exc)}}
    return {**out, **played(*files)}
