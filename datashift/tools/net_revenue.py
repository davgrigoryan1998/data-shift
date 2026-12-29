"""Writes what task 4.N needs: `python -m datashift.tools.net_revenue`

data/net_revenue.duckdb: three months of a casino in four countries. Every slot game promises how much of the stakes it pays back. One of them pays
every win twice when somebody plays for 10 euros, since an update on 1 November, and a few players in Malta have found out.
In September, there was no casino in Ireland yet, but players could already pay money in. In Germany, the tax goes up on 1 October.

The file is always the same. `fill` also makes other players, for the check. All players, games, promises and tax rates are made up.
"""
from __future__ import annotations

import csv
import io
import random
import sys
import tempfile
from datetime import date
from decimal import Decimal
from functools import lru_cache
from math import sqrt
from pathlib import Path
from typing import NamedTuple

from ..paths import ROOT

FILE = "data/net_revenue.duckdb"
MONTHS = (date(2026, 9, 1), date(2026, 10, 1), date(2026, 11, 1))
LAST_DAY = {9: 30, 10: 31, 11: 30}
COUNTRIES = {"Finland": 150, "Germany": 120, "Malta": 80, "Ireland": 9}       # how many players
LATE, OPENED = "Ireland", date(2026, 10, 1)                                   # the casino of this country opened on this day
# game: (what it promises to pay back, in percent, and its share of the rounds)
GAMES = {"Dragon Gold": ("96.0", 0.28), "Lucky Sevens": ("94.5", 0.20), "Viking Reels": ("95.0", 0.17), "Moon Mail": ("96.5", 0.144), "Seven Foxes": ("95.5", 0.10),
         "Lucky Lantern": ("94.0", 0.07), "Dragon Tea": ("95.0", 0.03), "Gold Kettle": ("96.0", 0.006)}
BROKEN, BROKEN_STAKE, UPDATE = "Viking Reels", 10, date(2026, 11, 1)
HUNTERS = 3                                                                   # players from Malta who have found out
STAKES = {1: 45, 2: 30, 5: 20, 10: 5}
PRIZES = {2: 0.15, 5: 0.065, 10: 0.01}                                        # times the stake: how often. The rest of the promise comes from rounds that give the stake back
# (country, rate, valid from, valid to: the first day on which it's no longer valid)
TAXES = (("Finland", "0.22", "2026-01-01", ""), ("Germany", "0.20", "2026-01-01", "2026-10-01"), ("Germany", "0.25", "2026-10-01", ""),
         ("Malta", "0.05", "2026-01-01", ""), ("Ireland", "0.20", "2026-01-01", ""))

GAME = {"seed": 41, "size": 1.0}
OTHER = {"seed": 5, "size": 0.4}


class World(NamedTuple):
    players: list[tuple]                # (player, country)
    rounds: list[tuple]                 # (player, day, game, stake, payout)
    bonuses: list[tuple]                # (player, day, amount, status)
    payments: list[tuple]               # (player, day, kind, amount, fee)


@lru_cache(maxsize=3)
def make(seed: int, size: float) -> World:
    rnd = random.Random(seed)
    names, shares = list(GAMES), [s for _, s in GAMES.values()]
    prizes = {}
    for name, (promised, _) in GAMES.items():
        back = float(promised) / 100 - sum(p * n for p, n in PRIZES.items())
        prizes[name] = ((0, 1, *PRIZES), (1 - back - sum(PRIZES.values()), back, *PRIZES.values()))
    players, rounds, bonuses, payments = [], [], [], []
    ids = iter(rnd.sample(range(3001, 5000), sum(COUNTRIES.values())))
    for country, many in COUNTRIES.items():
        for i in range(max(6, round(many * size))):
            player = next(ids)
            players.append((player, country))
            often = 30 + rnd.expovariate(1 / 45)
            for month in MONTHS:
                a_day = lambda: month.replace(day=rnd.randint(1, LAST_DAY[month.month]))
                open_ = country != LATE or month >= OPENED
                if open_:
                    n = max(1, round(often * rnd.uniform(0.6, 1.4)))
                    for game, stake in zip(rnd.choices(names, shares, k=n), rnd.choices(list(STAKES), list(STAKES.values()), k=n)):
                        rounds.append([player, a_day(), game, stake])
                    if country == "Malta" and i < HUNTERS and month >= UPDATE:
                        rounds += [[player, month.replace(day=rnd.randint(4, 30)), BROKEN, BROKEN_STAKE] for _ in range(round(60 * size + 30))]
                for _ in range(rnd.choices((0, 1, 2), (55, 35, 10))[0]):
                    bonuses.append((player, a_day(), rnd.choice((2, 5, 5, 10)), rnd.choices(("used", "expired", "open"), (50, 35, 15))[0] if open_ else "open"))
                for _ in range(rnd.choices((1, 2, 3, 4), (40, 30, 20, 10))[0]):
                    kind = "deposit" if not open_ or rnd.random() < 0.8 else "withdrawal"
                    amount = rnd.choice((10, 20, 20, 50, 100))
                    payments.append((player, a_day(), kind, amount, (Decimal(amount) * Decimal("0.012") + Decimal("0.10")).quantize(Decimal("0.01"))))
    for r in rounds:
        r.append(r[3] * rnd.choices(*prizes[r[2]])[0] * (2 if r[2] == BROKEN and r[3] == BROKEN_STAKE and r[1] >= UPDATE else 1))
    by_day = lambda rows: sorted(rows, key=lambda r: (r[1], r[0]))
    return World(sorted(players), by_day(map(tuple, rounds)), by_day(bonuses), by_day(payments))


def band(rounds: int, game: str = BROKEN) -> float:
    """How far a healthy game can be from its promise after so many rounds, in points. Only about 3 of 1,000 games get further away by chance."""
    promise = float(GAMES[game][0]) / 100
    spread = sqrt(promise - sum(n * p for p, n in PRIZES.items()) + sum(n * p * p for p, n in PRIZES.items()) - promise ** 2)
    total = sum(STAKES.values())
    uneven = sqrt(sum(n * s * s for s, n in STAKES.items()) / total) / (sum(n * s for s, n in STAKES.items()) / total)      # one round for 10 euros weighs as much as ten small ones
    return 300 * spread * uneven / sqrt(rounds)


@lru_cache(maxsize=3)
def _files(seed: int, size: float) -> dict[str, str]:
    """{table: its rows as CSV}"""
    w, out = make(seed, size), {}
    numbered = lambda first, rows: ((first + i, *r) for i, r in enumerate(rows))
    for table, rows in (("players", w.players), ("rounds", numbered(1, w.rounds)), ("bonuses", numbered(70001, w.bonuses)), ("payments", numbered(40001, w.payments)),
                        ("tax_rates", TAXES), ("games", ((g, p) for g, (p, _) in GAMES.items()))):
        text = io.StringIO(newline="")
        csv.writer(text).writerows(rows)
        out[table] = text.getvalue()
    return out


TABLES = """
    CREATE TABLE players (player_id INTEGER, country VARCHAR);
    CREATE TABLE rounds (round_id INTEGER, player_id INTEGER, day DATE, game VARCHAR, stake DECIMAL(10,2), payout DECIMAL(10,2));
    CREATE TABLE bonuses (bonus_id INTEGER, player_id INTEGER, day DATE, amount DECIMAL(10,2), status VARCHAR);
    CREATE TABLE payments (payment_id INTEGER, player_id INTEGER, day DATE, kind VARCHAR, amount DECIMAL(10,2), fee DECIMAL(10,2));
    CREATE TABLE tax_rates (country VARCHAR, rate DECIMAL(4,2), valid_from DATE, valid_to DATE);
    CREATE TABLE games (game VARCHAR, promised DECIMAL(4,1));
"""


def fill(con, seed: int = GAME["seed"], size: float = GAME["size"]) -> None:
    con.execute(TABLES)
    with tempfile.TemporaryDirectory() as folder:       # DuckDB reads a file a hundred times faster than single rows
        for table, text in _files(seed, size).items():
            path = Path(folder) / f"{table}.csv"
            path.write_text(text, encoding="utf-8", newline="")
            con.execute(f"COPY {table} FROM '{path.as_posix()}' (FORMAT csv, HEADER false)")


def main() -> int:
    import duckdb
    path = ROOT / FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Writing three months of the casino to {FILE} …", flush=True)
    part = path.with_name(path.name + ".part")          # nobody finds half a file
    part.unlink(missing_ok=True)
    with duckdb.connect(str(part)) as con:
        fill(con)
        n = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("rounds", "players", "bonuses", "payments", "tax_rates", "games")}
    try:
        part.replace(path)
        path.with_name(path.name + ".wal").unlink(missing_ok=True)      # from a terminal that was closed without .quit. It belongs to the old file
    except PermissionError:
        part.unlink()
        print("\nThe file is open in another program, probably in a DuckDB terminal. Type .quit there, and run this again.")
        return 1
    print(f"Done. These tables are in it:\n"
          f"  rounds     {n['rounds']:>7,} rounds of slot games, from September to November\n"
          f"  players    {n['players']:>7,} players with their country\n"
          f"  bonuses    {n['bonuses']:>7,} bonuses, used or not\n"
          f"  payments   {n['payments']:>7,} payments, and the fee that the bank took for each\n"
          f"  tax_rates  {n['tax_rates']:>7,} tax rates, and from when to when they're valid\n"
          f"  games      {n['games']:>7,} games, and how much each one promises to pay back")
    return 0


if __name__ == "__main__":
    sys.exit(main())
