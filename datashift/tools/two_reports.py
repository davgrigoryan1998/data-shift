"""Makes the two reports of task 4.D: the one from the old system, and the bets for the new one. Run it from the project folder:

    python -m datashift.tools.two_reports

It writes one file, data/two_reports.duckdb, and nothing else. The numbers come from a fixed start, so everybody gets the same reports.

The new report (ASSISTANT, the query in the guide) has four mistakes. Two of them make the total smaller and one makes it bigger, so the number
of players and the total look right. Three players stay different, even in the right report: their bets were cancelled after the old one was written.
"""
from __future__ import annotations

import csv
import random
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from ..paths import ROOT

FILE = "data/two_reports.duckdb"
WRITTEN = datetime(2026, 12, 1, 6)                      # when the old system made its report
START, END = datetime(2026, 11, 1), datetime(2026, 12, 1)
COUNTRIES = ("Malta", "Finland", "Spain", "Sweden", "Estonia", "Germany", "Ireland")
SLOTS, GAMES = ("Dragon Gold", "Viking Reels", "Lucky Sevens"), ("Premier League", "La Liga", "Wimbledon", "Royal Roulette", "Blackjack Pro")
STAKES = (1, 2, 5, 5, 10, 10, 20, 25, 50)
LATE = 3                                                # bets that were cancelled after the old report

RIGHT = """
    WITH all_bets AS (SELECT * FROM web_bets UNION ALL SELECT * FROM app_bets)
    SELECT b.player_id, coalesce(p.country, 'unknown') AS country, count(*) AS bets, sum(b.stake) AS staked, sum(b.payout) AS paid_out
    FROM all_bets b LEFT JOIN players p ON p.player_id = b.player_id
    WHERE b.placed_at >= '2026-11-01' AND b.placed_at < '2026-12-01' AND {valid}
    GROUP BY ALL"""
NOW = RIGHT.format(valid="b.status <> 'cancelled'")
THEN = RIGHT.format(valid=f"(b.status <> 'cancelled' OR b.changed_at > '{WRITTEN}')")

ASSISTANT = """\
-- One row for each player, November 2026. Written by Priya's AI assistant.
CREATE OR REPLACE TABLE new_report AS
WITH all_bets AS (
    SELECT * FROM web_bets
    UNION
    SELECT * FROM app_bets
)
SELECT b.player_id,
       p.country,
       count(*)      AS bets,
       sum(b.stake)  AS staked,
       sum(b.payout) AS paid_out
FROM all_bets b
JOIN players p ON p.player_id = b.player_id
WHERE b.placed_at BETWEEN '2026-11-01' AND '2026-11-30'
GROUP BY b.player_id, p.country;
"""


def bets(seed: int, players: int, cancelled: float) -> tuple[list[tuple], list[list], list[list]]:
    """(players, bets of the website, bets of the app). A bet: player, game, stake, payout, status, placed at, changed at."""
    rnd = random.Random(seed)
    ids = sorted(rnd.sample(range(1001, 1001 + players * 5 // 4), players))
    names: dict[int, str | None] = {i: rnd.choice(COUNTRIES) for i in ids}
    web: list[list] = []
    app: list[list] = []

    def place(player: int, at: datetime, status: str | None = None, game: str | None = None) -> list:
        stake = rnd.choice(STAKES)
        status = status or ("cancelled" if rnd.random() < cancelled else "won" if rnd.random() < 0.36 else "lost")
        payout = stake if status == "cancelled" else round(stake * (1.2 + 2.4 * rnd.random()), 1) if status == "won" else 0
        row = [player, game or rnd.choice(GAMES + SLOTS), stake, payout, status, at, at + timedelta(seconds=rnd.randint(20, 9000))]
        (web if (player * 7 + (rnd.random() < 0.1)) % 5 < 2 else app).append(row)
        return row

    def some(first: datetime, days: float) -> datetime:
        return (first + timedelta(days=days * rnd.random())).replace(microsecond=0)

    special = rnd.sample(ids, players // 12)            # a few players with a story of their own
    take = iter(special)
    for i in ids:
        if i not in special:
            for _ in range(1 + min(int(rnd.expovariate(1 / 10)), 45)):
                place(i, some(START, 30))
            for _ in range(rnd.randint(0, 2)):          # October and December are in the tables, too
                place(i, some(START - timedelta(days=6), 6) if rnd.random() < 0.6 else some(END, 4))
    for _ in range(players // 170):                     # the account is gone, but its bets aren't
        i = next(take)
        names.pop(i)
        for _ in range(rnd.randint(2, 6)):
            place(i, some(START, 28), "lost" if rnd.random() < 0.6 else "won")
    for _ in range(players // 190):                     # nobody knows the country
        i = next(take)
        names[i] = None
        for _ in range(rnd.randint(2, 6)):
            place(i, some(START, 28), "lost" if rnd.random() < 0.6 else "won")
    for _ in range(players // 140):                     # only here on the last day
        i = next(take)
        for _ in range(rnd.randint(1, 3)):
            place(i, some(END - timedelta(hours=23), 0.9), "lost" if rnd.random() < 0.6 else "won")
    for _ in range(LATE):                               # cancelled after the old report was written
        i = next(take)
        for _ in range(rnd.randint(3, 6)):
            place(i, some(START, 28), "lost" if rnd.random() < 0.6 else "won")
        late = place(i, some(START + timedelta(days=20), 8), "cancelled", "Premier League")
        late[6] = datetime(2026, 12, 2, 9, rnd.randint(10, 50), rnd.randint(0, 59))
    for at in (START, END, END):                        # exactly at midnight
        i = next(take)
        for _ in range(rnd.randint(2, 4)):
            place(i, some(START, 28), "lost")
        place(i, at, "lost")
    for _ in range(players // 25):                      # somebody taps twice in the same second. Both count
        twin = rnd.choice(app)
        if START <= twin[5] < END - timedelta(days=1) and twin[4] != "cancelled":
            twin[1] = rnd.choice(SLOTS)
            app.append(list(twin))
    lost = _only_in(web + app, names)
    for _ in range(lost):                               # only cancelled bets. So the new report has as many players as the old one
        i = next(take, None)
        if i is not None:
            for _ in range(rnd.randint(1, 2)):
                place(i, some(START, 28), "cancelled")
    for table in (web, app):
        table.sort(key=lambda r: (r[5], r[0]))
    return sorted(names.items()), web, app


def _only_in(every: list[list], names: dict) -> int:
    """How many more players the old report has."""
    old = {r[0] for r in every if START <= r[5] < END and (r[4] != "cancelled" or r[6] > WRITTEN)}
    new = {r[0] for r in every if START <= r[5] <= END - timedelta(days=1) and r[0] in names}
    return len(old) - len(new)


def fill(con, seed: int = 45, players: int = 1300, cancelled: float = 0.039) -> None:
    """Make the four tables in a DuckDB connection. With 0 players, they stay empty."""
    names, web, app = bets(seed, players, cancelled) if players else ([], [], [])
    con.execute("CREATE TABLE players (player_id INTEGER PRIMARY KEY, country VARCHAR)")
    for table in ("web_bets", "app_bets"):
        con.execute(f"CREATE TABLE {table} (player_id INTEGER, game VARCHAR, stake DECIMAL(10,2), payout DECIMAL(10,2), status VARCHAR, placed_at TIMESTAMP, changed_at TIMESTAMP)")
    with tempfile.TemporaryDirectory() as folder:       # DuckDB reads a file a hundred times faster than single rows
        for table, rows in (("players", names), ("web_bets", web), ("app_bets", app)) if players else ():
            path = Path(folder) / f"{table}.csv"
            with open(path, "w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerows(["" if v is None else v for v in r] for r in rows)
            con.execute(f"COPY {table} FROM '{path.as_posix()}' (HEADER false, NULLSTR '')")
    con.execute(f"CREATE TABLE old_report AS {THEN} ORDER BY player_id")


def main() -> int:
    import duckdb
    path = ROOT / FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Writing both reports to {FILE} …", flush=True)
    part = path.with_name(path.name + ".part")          # nobody finds half a file
    part.unlink(missing_ok=True)
    with duckdb.connect(str(part)) as con:
        fill(con)
        n = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("old_report", "web_bets", "app_bets", "players")}
    try:
        part.replace(path)
        path.with_name(path.name + ".wal").unlink(missing_ok=True)      # from a terminal that was closed without .quit. It belongs to the old file
    except PermissionError:
        part.unlink()
        print("\nThe file is open in another program, probably in a DuckDB terminal. Type .quit there, and run this again.")
        return 1
    print(f"Done. These tables are in it:\n"
          f"  old_report   {n['old_report']:>7,} players, from the old system, written on 1 December at 06:00\n"
          f"  web_bets     {n['web_bets']:>7,} bets from the website\n"
          f"  app_bets     {n['app_bets']:>7,} bets from the app\n"
          f"  players      {n['players']:>7,} players with their country")
    return 0


if __name__ == "__main__":
    sys.exit(main())
