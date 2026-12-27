"""Writes what task 4.S needs: `python -m datashift.tools.streak_bets`

data/streaks.duckdb: the bets from 1 October to 8 November 2026, the players with their countries, and the bonuses that the old job
has paid. The old job counts UTC days, so it doesn't see some of the streaks. On 25 October, the clocks in Europe go back by one hour.

The file is always the same. `fill` also makes other players, for the check. All players and bets are made up.
"""
from __future__ import annotations

import csv
import io
import random
import sys
import tempfile
from collections import defaultdict
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

from ..paths import ROOT

FILE = "data/streaks.duckdb"
FIRST, LAST = date(2026, 10, 1), date(2026, 11, 8)
DAYS = (LAST - FIRST).days + 1
BACK = datetime(2026, 10, 25, 1)        # in UTC. In this moment, the clocks go back everywhere in Europe
# country: (time zone, hours ahead of UTC in summer, how many players of 500)
COUNTRIES = {"Finland": ("Europe/Helsinki", 3, 215), "Germany": ("Europe/Berlin", 2, 160), "Malta": ("Europe/Malta", 2, 117), "Ireland": ("Europe/Dublin", 1, 8)}
NEEDED, AMOUNT = 7, 5                   # five euros for every seven days in a row


def _oct(*days_and_times: str) -> tuple[datetime, ...]:
    """"14 21:10" is 14 October. A day after the 31st is in November."""
    return tuple(datetime(2026, 9, 30) + timedelta(days=int(d), hours=int(t[:2]), minutes=int(t[3:])) for d, t in (x.split() for x in days_and_times))


# Five players for the picture. The times are on the clock of their own kitchen, and each of them has one thing that's easy to get wrong.
LANES = {
    2041: ("Finland", _oct("14 21:10", "15 00:40", "16 23:15", "17 20:05", "18 01:30", "19 22:45", "20 00:20", "21 21:30")),                # after midnight, it's still yesterday in UTC
    2077: ("Finland", _oct("21 20:15", "22 21:40", "23 22:05", "24 23:30", "25 23:30", "26 19:50", "27 21:20")),                              # +3 hours is right until the 24th
    2103: ("Malta", _oct("13 18:20", "13 18:40", "13 21:00", "14 19:10", "15 20:30", "15 20:45", "16 22:00", "17 21:15", "18 19:00", "18 23:50", "19 20:20")),       # more than one bet on a day
    2150: ("Germany", _oct("12 20:10", "13 21:00", "14 19:30", "15 20:45", "16 21:50", "17 18:30", "19 20:00", "20 21:10", "21 20:20", "22 19:45")),                  # six days, a break, four days
    2188: ("Ireland", _oct("26 20:00", "27 21:30", "28 19:15", "29 22:10", "30 20:40", "31 23:20", "32 18:30", "33 20:15")),                                         # into the next month
}


def to_utc(country: str, local: datetime) -> datetime:
    """From the clock in the kitchen to UTC. Without zoneinfo: on Windows, it needs a package of its own."""
    summer = COUNTRIES[country][1]
    winter = local - timedelta(hours=summer - 1)
    return winter if winter >= BACK else local - timedelta(hours=summer)


def make(seed: int, players: int, lanes: bool = True) -> tuple[list[tuple], list[tuple]]:
    """(players: id and country, bets: player and time in UTC)"""
    rnd = random.Random(seed)
    who: list[tuple[int, str]] = []
    bets: list[tuple[int, datetime]] = []
    ids = sorted(rnd.sample(range(3000, 3000 + players * 3), players))
    shares = [n for _, _, n in COUNTRIES.values()]
    left = [c for c, n in zip(COUNTRIES, shares) for _ in range(round(n * players / sum(shares)))]
    rnd.shuffle(left)
    for player, country in zip(ids, left):
        who.append((player, country))
        often = 0.35 if country == "Ireland" else rnd.choices((0.95, 0.8, 0.4, 0.12), (18, 22, 30, 30))[0]
        night = rnd.random() < 0.3
        for d in range(DAYS):
            if rnd.random() > often:
                continue
            day = datetime.combine(FIRST + timedelta(days=d), datetime.min.time())
            for _ in range(rnd.choices((1, 2, 3, 5), (50, 25, 15, 10))[0]):
                minute = rnd.randint(1, 175) if night and rnd.random() < 0.4 else rnd.randint(1200, 1439) if rnd.random() < 0.6 else rnd.randint(600, 1200)
                bets.append((player, to_utc(country, day + timedelta(minutes=minute, seconds=rnd.randint(0, 59)))))
    if lanes:
        for player, (country, times) in LANES.items():
            who.append((player, country))
            bets += [(player, to_utc(country, at)) for at in times]
    bets.sort(key=lambda b: (b[1], b[0]))
    return sorted(who), bets


def old_bonuses(bets: list[tuple[int, datetime]]) -> list[tuple]:
    """What the old job has paid. It takes the UTC day, and pays on every seventh day in a row."""
    days = defaultdict(set)
    for player, at in bets:
        days[player].add(at.date())
    out = []
    for player, played in days.items():
        run = 0
        for d in sorted(played):
            run = run + 1 if d - timedelta(days=1) in played else 1
            if run % NEEDED == 0:
                out.append((player, d, AMOUNT))
    return sorted(out, key=lambda b: (b[1], b[0]))


@lru_cache(maxsize=3)
def _files(seed: int, players: int, lanes: bool) -> dict[str, str]:
    """{table: its rows as CSV}"""
    who, bets = make(seed, players, lanes)
    out = {}
    for table, rows in (("players", who), ("countries", [(c, z) for c, (z, _, _) in COUNTRIES.items()]),
                        ("bets", [(600001 + i, p, f"{at:%Y-%m-%d %H:%M:%S}+00") for i, (p, at) in enumerate(bets)]),
                        ("bonuses", [(9001 + i, *b) for i, b in enumerate(old_bonuses(bets))])):
        text = io.StringIO(newline="")
        csv.writer(text).writerows(rows)
        out[table] = text.getvalue()
    return out


TABLES = """
    CREATE TABLE players (player_id INTEGER, country VARCHAR);
    CREATE TABLE countries (country VARCHAR, time_zone VARCHAR);
    CREATE TABLE bets (bet_id INTEGER, player_id INTEGER, placed_at TIMESTAMPTZ);
    CREATE TABLE bonuses (bonus_id INTEGER, player_id INTEGER, paid_on DATE, amount INTEGER);
"""


def fill(con, seed: int = 14, players: int = 500, lanes: bool = True) -> None:
    con.execute("SET TimeZone = 'UTC'")
    con.execute(TABLES)
    with tempfile.TemporaryDirectory() as folder:       # DuckDB reads a file a hundred times faster than single rows
        for table, text in _files(seed, players, lanes).items():
            if text:
                path = Path(folder) / f"{table}.csv"
                path.write_text(text, encoding="utf-8", newline="")
                con.execute(f"COPY {table} FROM '{path.as_posix()}' (FORMAT csv, HEADER false)")


def main() -> int:
    import duckdb
    path = ROOT / FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Writing the bets of 39 days to {FILE} …", flush=True)
    part = path.with_name(path.name + ".part")          # nobody finds half a file
    part.unlink(missing_ok=True)
    with duckdb.connect(str(part)) as con:
        fill(con)
        n = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("bets", "players", "countries", "bonuses")}
    try:
        part.replace(path)
        path.with_name(path.name + ".wal").unlink(missing_ok=True)      # from a terminal that was closed without .quit. It belongs to the old file
    except PermissionError:
        part.unlink()
        print("\nThe file is open in another program, probably in a DuckDB terminal. Type .quit there, and run this again.")
        return 1
    print(f"Done. These tables are in it:\n"
          f"  bets       {n['bets']:>7,} bets, from 1 October to 8 November\n"
          f"  players    {n['players']:>7,} players with their country\n"
          f"  countries  {n['countries']:>7,} countries with their time zone\n"
          f"  bonuses    {n['bonuses']:>7,} bonuses that the old job has paid")
    return 0


if __name__ == "__main__":
    sys.exit(main())
