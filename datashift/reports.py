"""Compares the two reports of task 4.D, player by player: for the picture in the guide, and for the check.

The bets come from datashift.tools.two_reports. They're always the same, so the game makes its own copy in the memory and runs the player's file
there. It never opens data/two_reports.duckdb, because that file is usually open in the player's DuckDB terminal. The copy has no way out: a file
that runs by itself, whenever the page is in front, must not be able to write anything or to read other files.
"""
from __future__ import annotations

import threading
from contextlib import contextmanager
from functools import lru_cache

from .paths import ROOT
from .sqlerrors import explain
from .tools import two_reports

NEW, COMPARE = "sql/4.D_new_report.sql", "sql/4.D_compare.sql"
COLUMNS = ("player_id", "country", "bets", "staked", "paid_out")
SECONDS = 10
MOST = 20_000               # more rows than this can't be one row for each player


class Wrong(Exception):
    """The player's file doesn't give a report. The message says why. `error`: what DuckDB said, `tables`: what it knew at that moment."""

    def __init__(self, text: str, error: Exception | None = None, tables: dict | None = None) -> None:
        super().__init__(text)
        self.error, self.tables = error, tables


def database(**bets):
    """The four tables of 4.D. two_reports.fill says what `bets` can be."""
    return sandbox(lambda con: two_reports.fill(con, **bets))


@contextmanager
def sandbox(fill):
    """A DuckDB connection in the memory, with a limit for the time. After `fill(con)` has made the tables, there's no way out of it."""
    import duckdb
    con = duckdb.connect(config={"memory_limit": "1GB", "threads": 2})
    over = threading.Event()
    timer = threading.Timer(SECONDS, lambda: (over.set(), con.interrupt()))
    try:
        fill(con)
        con.execute("SET TimeZone = 'UTC'")
        con.execute("SET enable_external_access = false")
        timer.start()
        yield con
    except duckdb.InterruptException:
        raise Wrong(f"It wasn't finished after {SECONDS} seconds. Is there a join without a condition?") from None
    finally:
        timer.cancel()
        con.close()


def tables(con) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for table, column in con.execute("SELECT table_name, column_name FROM information_schema.columns ORDER BY table_name, ordinal_position").fetchall():
        found.setdefault(table, []).append(column)
    return found


def report(con, table: str) -> dict[int, list[tuple]]:
    """{player: [(country, bets, staked, paid_out)]}. More than one row for a player is possible, and wrong."""
    out: dict[int, list[tuple]] = {}
    for player, country, bets, staked, paid in con.execute(f"SELECT {', '.join(COLUMNS)} FROM {table}").fetchall():
        out.setdefault(player, []).append((country, *(None if n is None else round(float(n), 2) for n in (bets, staked, paid))))
    return out


def run(con, sql: str) -> dict[int, list[tuple]]:
    """Run the player's file, and read the report that it has made."""
    import duckdb
    try:
        con.execute(sql)
    except duckdb.InterruptException:
        raise
    except duckdb.Error as exc:
        if "disabled by configuration" in str(exc) or "file system operations are disabled" in str(exc).lower():
            raise Wrong("This file only needs the tables `web_bets`, `app_bets` and `players`. It mustn't open other files.") from exc
        raise Wrong(str(exc).strip().splitlines()[0], exc, tables(con)) from exc
    have = tables(con).get("new_report")
    if not have:
        raise Wrong("It runs, but there's no table `new_report` after it. The query has to start with `CREATE OR REPLACE TABLE new_report AS`.")
    lost = [c for c in COLUMNS if c not in [h.lower() for h in have]]
    if lost:
        raise Wrong(f"The table `new_report` needs {'this column' if len(lost) == 1 else 'these columns'}, too: {', '.join(f'`{c}`' for c in lost)}.")
    n = con.execute("SELECT count(*) FROM new_report").fetchone()[0]
    if n > MOST:
        raise Wrong(f"The table `new_report` has {n:,} rows. It should have one for each player.")
    try:
        return report(con, "new_report")
    except (TypeError, ValueError):
        raise Wrong("`bets`, `staked` and `paid_out` have to be numbers.") from None


def differences(old: dict[int, list[tuple]], new: dict[int, list[tuple]]) -> dict[int, str]:
    """{player: "missing" in the new report, "extra" there, or "changed"}, only for the players who aren't the same."""
    return {p: "missing" if p not in new else "extra" if p not in old else "changed" for p in sorted({*old, *new}, key=lambda p: (p is None, p or 0)) if old.get(p) != new.get(p)}


@lru_cache(maxsize=8)
def compared(sql: str) -> dict:
    """For the page: one letter for each player (. the same, c changed, m missing, x extra), and the players in the same order."""
    try:
        with database() as con:
            new, old = run(con, sql), report(con, "old_report")
    except Wrong as exc:
        why = exc.error and explain(sql, exc.error, lambda: exc.tables or {})
        return {"error": " ".join(filter(None, (why["what"], why["fix"]))) if why else str(exc)}
    wrong = differences(old, new)
    players = sorted({*old, *new}, key=lambda p: (p is None, p or 0))
    return {"players": players, "marks": "".join({"changed": "c", "missing": "m", "extra": "x"}.get(wrong.get(p), ".") for p in players)}


def picture() -> dict:
    """The report of the assistant, and the one that the player's file makes now."""
    out = {"assistant": compared(two_reports.ASSISTANT), "own": None}
    path = ROOT / NEW
    if path.is_file() and path.stat().st_size < 20_000:
        try:
            out["own"] = {"at": path.stat().st_mtime, **compared(path.read_text(encoding="utf-8-sig"))}
        except UnicodeDecodeError:
            out["own"] = {"at": path.stat().st_mtime, "error": "The game can't read this file. Save it in VS Code with the encoding UTF-8."}
    return out
