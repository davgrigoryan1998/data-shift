"""Shared test helpers: a fake source database in DuckDB, and patches that point the checks at it."""
from __future__ import annotations

import shutil
from pathlib import Path

import duckdb

from datashift.paths import ROOT

REPO = Path(__file__).resolve().parent.parent


def fresh_root(*dirs: str) -> Path:
    """Empty the temporary project folder (keeping nothing), copy the partner feed in, and create folders."""
    for p in ROOT.iterdir():
        shutil.rmtree(p) if p.is_dir() else p.unlink()
    shutil.copytree(REPO / "inbox", ROOT / "inbox")
    for d in dirs:
        (ROOT / d).mkdir(parents=True, exist_ok=True)
    return ROOT


def make_source(n: int = 20000) -> duckdb.DuckDBPyConnection:
    """A Playline bets table like the one Level 1 asks for: about a year of bets, mostly settled, some open."""
    src = duckdb.connect()
    src.execute("SET TimeZone = 'UTC'")
    src.execute(f"""
        CREATE TABLE bets AS
        SELECT i AS bet_id, 1 + (i * 7) % 900 AS player_id, 1 + i % 20 AS game_id,
               CAST(1 + (i % 50) * 0.5 AS DECIMAL(10,2)) AS stake,
               CAST(0 AS DECIMAL(10,2)) AS payout,
               CASE WHEN i % 5 = 0 THEN 'won' WHEN i % 7 = 0 THEN 'open' WHEN i % 23 = 0 THEN 'cancelled' ELSE 'lost' END AS status,
               TIMESTAMPTZ '2025-11-01 00:00:00+00' + to_seconds(i * 1571) AS placed_at
        FROM range(1, {n} + 1) t(i)""")
    src.execute("ALTER TABLE bets ADD COLUMN settled_at TIMESTAMPTZ")
    src.execute("ALTER TABLE bets ADD COLUMN updated_at TIMESTAMPTZ")
    src.execute("""UPDATE bets SET payout = CASE WHEN status = 'won' THEN stake * 2 ELSE 0 END,
                   settled_at = CASE WHEN status = 'open' THEN NULL ELSE placed_at + INTERVAL 2 HOUR END,
                   updated_at = CASE WHEN status = 'open' THEN placed_at ELSE placed_at + INTERVAL 2 HOUR END""")
    return src


class FakeConn:
    """Stands in for a psycopg connection in checks that only use it as a context manager."""

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def pg_to_duck(sql: str) -> str:
    """The few Postgres-only bits of the reference queries, in DuckDB dialect."""
    import re
    sql = re.sub(r"to_char\(([\w.]+), 'YYYY-MM-DD'\)", r"strftime(\1, '%Y-%m-%d')", sql)
    return re.sub(r"to_char\(([\w.]+), 'YYYY-MM'\)", r"strftime(\1, '%Y-%m')", sql)


def add_players(src, n: int = 900) -> None:
    """A players table to go with make_source(): ids 1..n, registered over two years, three countries."""
    src.execute(f"""
        CREATE TABLE players AS
        SELECT i AS player_id, 'user' || i AS username, 'user' || i || '@example.com' AS email,
               CASE i % 3 WHEN 0 THEN 'Malta' WHEN 1 THEN 'Estonia' ELSE 'Brazil' END AS country,
               CASE i % 2 WHEN 0 THEN 'organic' ELSE 'affiliate' END AS signup_channel,
               TIMESTAMPTZ '2024-11-01 00:00:00+00' + to_seconds(i * 70000) AS registered_at,
               TIMESTAMPTZ '2024-11-01 00:00:00+00' + to_seconds(i * 70000) AS updated_at
        FROM range(1, {n} + 1) t(i)""")
    src.execute("""CREATE TABLE games AS SELECT i AS game_id, 'Game ' || i AS name,
                   CASE WHEN i % 2 = 0 THEN 'slots' ELSE 'football' END AS category, CAST(0.10 AS DECIMAL(10,2)) AS min_stake
                   FROM range(1, 21) t(i)""")


def arrow(con, sql: str):
    res = con.execute(sql)
    return res.fetch_arrow_table() if hasattr(res, "fetch_arrow_table") else res.to_arrow_table()


def run_in_root(con, sql: str) -> None:
    """Run SQL with relative paths resolved from the temporary project folder, like a player's script would."""
    import os
    cwd = os.getcwd()
    os.chdir(ROOT)
    try:
        con.execute(sql)
    finally:
        os.chdir(cwd)
