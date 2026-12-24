"""What happens in Playline's app: every tap, search, bet and deposit (Level 11). Everything is made up.

    python -m datashift.tools.app_events          # February 2027: ten million events, as files in data/app
    python -m datashift.tools.app_events --live   # the incident: the live collector sends its tiny files to your lake
    python -m datashift.tools.app_events --late   # one more file, from phones that were offline

The first one only writes files on your computer. --live and --late write to your own cloud storage, below events_live/.
"""
from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..paths import ROOT

HOME = ROOT / "data" / "app"
ROWS = 10_000_000
PLAYERS = 120_000
PER_SESSION = 20
LIVE = "events_live"
LIVE_ROWS = 1_000_000
LIVE_DAYS = 14
LATE_DAY = "2027-03-05"
LATE = f"{LIVE}/day={LATE_DAY}/late-0001.parquet"


def events_sql(rows: int, first_day: str, days: int, first_id: int = 0) -> str:
    """SQL for app events. The same input always gives the same events, on every computer.

    Twenty events in a row belong to one visit. In four of ten visits nobody is logged in: then player_id is 0.
    """
    def pick(what: str, salt: int, out_of: int) -> str:
        return f"CAST(hash({what}, {salt}) % {out_of} AS BIGINT)"
    return f"""
        WITH line AS (SELECT i, i // {PER_SESSION} AS visit, i % {PER_SESSION} AS n FROM range({first_id}, {first_id + rows}) t(i)),
        dice AS (
            SELECT *, {pick('visit', 1, 100)} AS who, {pick('visit', 2, 1000000)} / 1e6 AS often,
                   {pick('visit', 3, days * 86400 - 6000)} AS start, 60 + {pick('visit', 4, 240)} AS pause, {pick('i', 5, 60)} AS wait,
                   {pick('i', 6, 100)} AS kind, {pick('i', 7, 100000)} AS much
            FROM line),
        placed AS (
            SELECT *, CAST(TIMESTAMP '{first_day}' + to_seconds(start + n * pause + wait) AS TIMESTAMP) AS event_time,
                   CASE WHEN who < 40 THEN 0 ELSE 1 + CAST(floor(pow(often, 1.35) * {PLAYERS}) AS INTEGER) END AS player_id
            FROM dice)
        SELECT i AS event_id, event_time, player_id,
               CASE WHEN player_id = 0 THEN CASE WHEN kind < 80 THEN 'page_view' ELSE 'search' END
                    WHEN kind < 45 THEN 'page_view' WHEN kind < 60 THEN 'search' WHEN kind < 95 THEN 'bet' ELSE 'deposit' END AS event_type,
               CASE WHEN player_id = 0 OR kind < 60 THEN NULL
                    WHEN kind < 95 THEN CAST(0.5 + much % 5000 / 100 AS DECIMAL(10, 2))
                    ELSE CAST(10 + much % 20000 / 100 AS DECIMAL(10, 2)) END AS amount,
               ['ios', 'android', 'web'][1 + visit % 3] AS device,
               '/' || ['home', 'casino', 'sports', 'live', 'promo'][1 + much % 5] || '/' || (much % 900) AS page,
               strftime(event_time, '%Y-%m-%d') AS day
        FROM placed"""


def players_sql() -> str:
    """The players, with personal data. That's why not everybody may read this file."""
    return f"""
        SELECT CAST(p AS INTEGER) AS player_id, 'player' || p || '@mail.example' AS email,
               DATE '1955-01-01' + CAST(hash(p, 21) % 18000 AS INTEGER) AS birth_date,
               ['MT', 'SE', 'DE', 'BR', 'FI', 'CA'][1 + CAST(hash(p, 22) % 6 AS INTEGER)] AS country,
               [90, 120, 150, 180, 240][1 + CAST(hash(p, 23) % 5 AS INTEGER)] AS break_after_minutes
        FROM range(1, {PLAYERS + 1}) t(p) ORDER BY p"""


def february(home: Path = HOME, rows: int = ROWS) -> list[Path]:
    """Write data/app/events/day=.../data_0.parquet and data/app/players/players.parquet."""
    import duckdb
    fresh = home.with_name(home.name + "-new")
    shutil.rmtree(fresh, ignore_errors=True)
    (fresh / "players").mkdir(parents=True)
    con = duckdb.connect()
    try:
        con.execute("SET preserve_insertion_order = false")
        con.execute(f"COPY ({events_sql(rows, '2027-02-01', 28)}) TO '{(fresh / 'events').as_posix()}' (FORMAT parquet, PARTITION_BY (day))")
        con.execute(f"COPY ({players_sql()}) TO '{(fresh / 'players' / 'players.parquet').as_posix()}' (FORMAT parquet)")
    finally:
        con.close()
    shutil.rmtree(home, ignore_errors=True)         # only now: if something went wrong above, the old files are still there
    fresh.rename(home)
    return sorted(home.rglob("*.parquet"))


def _live(con) -> None:
    """The live collector saves what it has every 15 minutes. When it isn't sure that a file arrived, it sends some events again."""
    con.execute(f"""CREATE TEMP TABLE live AS
        SELECT *, strftime(time_bucket(INTERVAL 15 MINUTES, event_time), '%H%M') AS slot FROM ({events_sql(LIVE_ROWS, '2027-03-01', LIVE_DAYS, ROWS)})""")
    con.execute("""CREATE TEMP TABLE sent AS
        SELECT day, slot, * EXCLUDE (day, slot) FROM live
        UNION ALL
        SELECT day, strftime(time_bucket(INTERVAL 15 MINUTES, event_time + INTERVAL 15 MINUTES), '%H%M'), * EXCLUDE (day, slot)
        FROM live WHERE hash(event_id, 31) % 100 = 0 AND slot < '2345'""")


def _files(con, folder: Path) -> list[Path]:
    con.execute(f"""COPY (SELECT * EXCLUDE (day, slot), 'day=' || day AS a, slot AS b FROM sent ORDER BY day, slot, event_id)
                    TO '{folder.as_posix()}' (FORMAT parquet, PARTITION_BY (a, b))""")
    return sorted(folder.rglob("*.parquet"))


def _late(con, file: Path) -> tuple[int, int]:
    """Events from phones that were offline: most of them are new, and some have arrived before."""
    con.execute(f"""COPY (
        SELECT * EXCLUDE (day) FROM ({events_sql(LIVE_ROWS, LATE_DAY, 1, 2 * ROWS)}) WHERE day = '{LATE_DAY}' AND event_id % 2000 = 0
        UNION ALL
        SELECT * EXCLUDE (day, slot) FROM live WHERE day = '{LATE_DAY}' AND event_id % 300 = 0) TO '{file.as_posix()}' (FORMAT parquet)""")
    return con.execute(f"SELECT count(*) FILTER (event_id >= {2 * ROWS}), count(*) FILTER (event_id < {2 * ROWS}) FROM read_parquet('{file.as_posix()}')").fetchone()


def to_lake(late: bool) -> str:
    import duckdb

    from .. import lake
    s3 = lake.client()
    try:
        there = lake.listing(s3, LIVE + "/")
    except Exception as exc:  # noqa: BLE001 - every problem with the lake gets a sentence that helps
        raise lake.NoLake(lake.why(exc)) from exc
    if late and not there:
        raise lake.NoLake("There are no live files in your lake yet. First run: `python -m datashift.tools.app_events --live`")
    con = duckdb.connect()
    try:
        with tempfile.TemporaryDirectory(prefix="datashift-live-", ignore_cleanup_errors=True) as tmp:
            folder = Path(tmp)
            _live(con)
            if late:
                new, again = _late(con, folder / "late.parquet")
                s3.upload_file(str(folder / "late.parquet"), lake.bucket(), LATE)
                return f"Sent {LATE}: {new:,} new events, and {again:,} that had arrived before."
            files = _files(con, folder)
            name = lambda f: f"{LIVE}/{f.parent.parent.name.removeprefix('a=').replace('%3D', '=')}/{f.parent.name.removeprefix('b=')}.parquet"  # noqa: E731
            with ThreadPoolExecutor(12) as pool:
                list(pool.map(lambda f: s3.put_object(Bucket=lake.bucket(), Key=name(f), Body=f.read_bytes()), files))
            size = sum(f.stat().st_size for f in files)
            return f"The live collector sent {len(files):,} files to {LIVE}/: {size / 1e6:.0f} MB together, {size / len(files) / 1000:.0f} KB each."
    finally:
        con.close()


def main() -> None:
    p = argparse.ArgumentParser(description="Make the events of Playline's app")
    p.add_argument("--live", action="store_true", help="the incident of Level 11: send thousands of tiny files to your lake")
    p.add_argument("--late", action="store_true", help="send one more file, with events that arrive late")
    a = p.parse_args()
    from ..lake import NoLake
    start = time.time()
    if a.live or a.late:
        try:
            print(to_lake(a.late))
        except NoLake as exc:
            sys.exit(str(exc).replace("`", "").replace("**", ""))
    else:
        free = shutil.disk_usage(ROOT).free
        if free < 2_000_000_000:
            sys.exit(f"Your disk has only {free / 1e9:.1f} GB left. This needs about 2 GB of free space.")
        print("Making ten million events. This takes up to a minute...")
        files = february()
        print(f"Wrote {len(files)} files to {HOME.relative_to(ROOT).as_posix()}: {sum(f.stat().st_size for f in files) / 1e6:.0f} MB")
    print(f"Done after {time.time() - start:.0f} seconds.")


if __name__ == "__main__":
    main()
