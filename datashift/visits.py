"""Runs the player's three files of task 4.F (events, visits, funnel): for the two pictures in the guide, and for the check.

The events come from datashift.tools.app_taps. They're always the same, so the game makes its own copy in the memory and runs the files there.
It never opens data/app_taps.duckdb, because that file is usually open in the player's DuckDB terminal. The copy has no way out (reports.sandbox).
"""
from __future__ import annotations

from datetime import timedelta
from functools import lru_cache

from .paths import ROOT
from .reports import Wrong, sandbox, tables
from .sqlerrors import explain
from .tools import app_taps

EVENTS, VISITS, FUNNEL = "sql/4.F_events.sql", "sql/4.F_visits.sql", "sql/4.F_funnel.sql"
STEPS = ("opened", "chosen", "confirmed", "done")
# file: (the view that it makes, its columns)
VIEWS = {
    EVENTS: ("events", ("event_id", "player_id", "happened_at", "name", "version", "system", "method")),
    VISITS: ("numbered_events", ("event_id", "player_id", "happened_at", "name", "version", "visit")),
    FUNNEL: ("funnel", ("version", "visits", *STEPS)),
}
RIGHT = {
    EVENTS: """
        CREATE VIEW events AS
        SELECT DISTINCT event ->> 'event_id' AS event_id, CAST(coalesce(event ->> 'player_id', event -> 'player' ->> 'id') AS INTEGER) AS player_id,
               CAST(event ->> 'at' AS TIMESTAMP) AS happened_at, CASE event ->> 'name' WHEN 'deposit_success' THEN 'deposit_done' ELSE event ->> 'name' END AS name,
               event -> 'app' ->> 'version' AS version, event -> 'app' ->> 'system' AS system, event -> 'data' ->> 'method' AS method
        FROM raw_events""",
    VISITS: """
        CREATE VIEW numbered_events AS
        WITH with_previous AS (SELECT *, lag(happened_at) OVER (PARTITION BY player_id ORDER BY happened_at) AS previous_at FROM events),
             marked AS (SELECT *, CASE WHEN happened_at - previous_at <= INTERVAL 30 MINUTE THEN 0 ELSE 1 END AS is_new FROM with_previous)
        SELECT *, sum(is_new) OVER (PARTITION BY player_id ORDER BY happened_at) AS visit FROM marked""",
    FUNNEL: """
        CREATE VIEW funnel AS
        WITH visits AS (
            SELECT player_id, visit, version, bool_or(name = 'deposit_open') AS opened, bool_or(name = 'deposit_method') AS chosen,
                   bool_or(name = 'deposit_confirm') AS confirmed, bool_or(name = 'deposit_done') AS done
            FROM numbered_events GROUP BY player_id, visit, version)
        SELECT version, count(*) AS visits, count(*) FILTER (WHERE opened) AS opened, count(*) FILTER (WHERE chosen) AS chosen,
               count(*) FILTER (WHERE confirmed) AS confirmed, count(*) FILTER (WHERE done) AS done
        FROM visits GROUP BY version""",
}


def read(path: str) -> str | None:
    """The text of the player's file. None if it isn't there, or if there's nothing in it."""
    file = ROOT / path
    if not file.is_file() or file.stat().st_size > 50_000:
        return None
    try:
        return file.read_text(encoding="utf-8-sig").strip() or None
    except UnicodeDecodeError:
        raise Wrong(f"The game can't read `{path}`. Save it in VS Code with the encoding UTF-8.") from None


def run(con, path: str, sql: str) -> None:
    make_view(con, path, sql, *VIEWS[path])


def make_view(con, path: str, sql: str, view: str, columns: tuple[str, ...]) -> None:
    """Run one of the player's files, and see that its view is there, with all columns."""
    import duckdb
    try:
        con.execute(sql)
    except duckdb.InterruptException:
        raise
    except duckdb.Error as exc:
        if "disabled by configuration" in str(exc) or "file system operations are disabled" in str(exc).lower():
            raise Wrong(f"`{path}` only needs the tables and views of this task. It mustn't open other files.") from exc
        raise Wrong(str(exc).strip().splitlines()[0], exc, tables(con)) from exc
    have = tables(con).get(view)
    if not have:
        raise Wrong(f"`{path}` runs, but there's no view `{view}` after it. It has to start with `CREATE OR REPLACE VIEW {view} AS`.")
    lost = [c for c in columns if c not in [h.lower() for h in have]]
    if lost:
        raise Wrong(f"The view `{view}` needs {'this column' if len(lost) == 1 else 'these columns'}, too: {', '.join(f'`{c}`' for c in lost)}.")


def ask(con, sql: str) -> list[tuple]:
    """A view only runs when somebody asks it, so some errors in the player's file come this late."""
    import duckdb
    try:
        return con.execute(sql).fetchall()
    except duckdb.InterruptException:
        raise
    except duckdb.Error as exc:
        raise Wrong(str(exc).strip().splitlines()[0], exc, tables(con)) from exc


def in_words(path: str, sql: str, exc: Wrong) -> str:
    """Why a file doesn't run, in plain words."""
    why = exc.error and explain(sql, exc.error, lambda: exc.tables or {})
    return " ".join(filter(None, (why["what"], why["fix"]))) if why else str(exc)


@lru_cache(maxsize=4)
def evening() -> tuple:
    """What the five players of the picture really did: ((player, ((minute, name), …)), …)"""
    return tuple((player, tuple(steps)) for player, (_, _, steps) in app_taps.LANES.items())


@lru_cache(maxsize=16)
def played(events: str | None, visits: str | None, funnel: str | None) -> dict:
    """What comes out of the player's files: {"visits": {player: [[first minute, last minute], …]}, "funnel": [[version, visits, opened, …], …], "error": {"file", "text"}}"""
    out: dict = {"visits": None, "funnel": None, "error": None}
    now, sql = EVENTS, events or ""
    if not events:
        return out
    try:
        with sandbox(app_taps.fill) as con:
            run(con, EVENTS, events)
            ask(con, "SELECT count(happened_at), count(player_id) FROM events")
            if visits:
                now, sql = VISITS, visits
                run(con, VISITS, visits)
                ids = ", ".join(map(str, app_taps.LANES))
                start = app_taps.EVENING
                rows = ask(con, f"SELECT CAST(player_id AS INTEGER), visit, min(CAST(happened_at AS TIMESTAMP)), max(CAST(happened_at AS TIMESTAMP)) FROM numbered_events "
                                f"WHERE CAST(player_id AS INTEGER) IN ({ids}) AND CAST(happened_at AS TIMESTAMP) BETWEEN '{start}' AND '{start + timedelta(hours=8)}' GROUP BY ALL ORDER BY 1, 3")
                out["visits"] = {p: [[round((a - start).total_seconds() / 60), round((b - start).total_seconds() / 60)] for q, _, a, b in rows if q == p] for p in app_taps.LANES}
            if visits and funnel:
                now, sql = FUNNEL, funnel
                run(con, FUNNEL, funnel)
                rows = ask(con, f"SELECT CAST(version AS VARCHAR), {', '.join(f'CAST({c} AS BIGINT)' for c in ('visits', *STEPS))} FROM funnel ORDER BY 1 LIMIT 4")
                out["funnel"] = [list(r) for r in rows]
    except Wrong as exc:
        out["error"] = {"file": now, "text": in_words(now, sql, exc)}
    return out


def picture() -> dict:
    """For the page: the evening of five players, and what the player's files make of it now."""
    out = {"evening": [{"player": p, "steps": [list(s) for s in steps]} for p, steps in evening()]}
    try:
        files = [read(path) for path in VIEWS]
    except Wrong as exc:
        return {**out, "visits": None, "funnel": None, "error": {"file": "", "text": str(exc)}}
    return {**out, **played(*files)}
