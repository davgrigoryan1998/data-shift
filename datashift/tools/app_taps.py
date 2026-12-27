"""Makes the events of task 4.F: every tap in the Playline app, for one week. Run it from the project folder:

    python -m datashift.tools.app_taps

It writes one file, data/app_taps.duckdb, and nothing else. The numbers come from a fixed start, so everybody gets the same events.

What's special about them, like in a real app:
- A phone that gets no answer sends an event again. Then it's there twice, with the same event_id. Some events arrive hours later.
- The new version of the app (5.0) puts the player somewhere else (player.id instead of player_id), and it calls the last step of a deposit
  deposit_success instead of deposit_done. So a dashboard that only knows the old words says that nobody finishes a deposit.
- Not every visit starts with app_open. Often the app is still open from the visit before.
- There's a real problem, too: in 5.0 on Android, nearly nobody gets any further after choosing the card.
"""
from __future__ import annotations

import csv
import io
import json
import random
import sys
import tempfile
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path

from ..paths import ROOT

FILE = "data/app_taps.duckdb"
START, DAYS = datetime(2026, 12, 7), 7                  # Monday. The new version came out two days before
OLD, NEW = "4.9", "5.0"
GAMES = ("Dragon Gold", "Viking Reels", "Lucky Sevens", "Royal Roulette", "Blackjack Pro", "Premier League", "La Liga")
METHODS, WEIGHTS = ("card", "bank", "wallet"), (60, 25, 15)
PAUSE = timedelta(minutes=30)

# Five players for the picture in the guide, on Saturday evening. (minutes after 18:00, what happened)
EVENING = START + timedelta(days=5, hours=18)
LANES = {
    1004: (OLD, "ios", [(12, "app_open"), (15, "game_open"), (21, "bet_placed"), (27, "bet_placed"), (34, "bet_placed"), (171, "app_open"), (174, "deposit_open"), (175, "deposit_method"), (177, "deposit_confirm"), (178, "deposit_done"), (186, "bet_placed"), (195, "bet_placed")]),
    1019: (NEW, "ios", [(48, "app_open"), (52, "game_open"), (60, "bet_placed"), (90, "bet_placed"), (97, "bet_placed"), (118, "bet_placed")]),              # a pause of exactly 30 minutes
    1033: (OLD, "android", [(95, "app_open"), (101, "game_open"), (108, "bet_placed"), (139, "bet_placed"), (143, "game_open"), (155, "bet_placed")]),         # … and of 31
    1046: (NEW, "android", [(30, "app_open"), (33, "deposit_open"), (35, "deposit_method"), (37, "deposit_method"), (39, "deposit_method"), (42, "deposit_method")]),
    1052: (OLD, "ios", [(322, "app_open"), (329, "game_open"), (341, "bet_placed"), (352, "bet_placed"), (366, "bet_placed"), (379, "bet_placed")]),          # over midnight
}


def _event(rnd: random.Random, player: int, version: str, system: str, at: datetime, name: str, data: dict) -> dict:
    """One event, the way this version of the app writes it."""
    e = {"event_id": f"{rnd.getrandbits(40):010x}", "name": "deposit_success" if name == "deposit_done" and version == NEW else name, "at": f"{at:%Y-%m-%dT%H:%M:%SZ}"}
    e |= {"player": {"id": player, "language": ("en", "fi", "es", "sv", "en")[player % 5]}} if version == NEW else {"player_id": player}
    return e | {"app": {"version": version, "system": system}, "data": data}


def _deposit(rnd: random.Random, version: str, system: str) -> list[tuple[float, str, dict]]:
    """What somebody does who opens the page for deposits: (seconds after the tap before, name, data)."""
    steps: list[tuple[float, str, dict]] = [(rnd.uniform(5, 90), "deposit_open", {})]
    if rnd.random() > 0.88:
        return steps
    method, amount = rnd.choices(METHODS, WEIGHTS)[0], rnd.choice((10, 20, 20, 25, 50, 50, 100))
    steps.append((rnd.uniform(4, 40), "deposit_method", {"method": method}))
    if version == NEW and system == "android" and method == "card":
        while rnd.random() > 0.05:                      # the button doesn't work. So they tap again, or take another way to pay
            if rnd.random() < 0.38:
                if rnd.random() > 0.2:
                    return steps
                method = rnd.choice(METHODS[1:])
                steps.append((rnd.uniform(6, 50), "deposit_method", {"method": method}))
                break
            steps.append((rnd.uniform(2, 25), "deposit_method", {"method": method}))
    if rnd.random() > 0.92:
        return steps
    steps.append((rnd.uniform(6, 60), "deposit_confirm", {"method": method, "amount": amount}))
    if rnd.random() < 0.95:
        steps.append((rnd.uniform(1, 8), "deposit_done", {"method": method, "amount": amount}))
    return steps


def _visit(rnd: random.Random, version: str, system: str) -> list[tuple[float, str, dict]]:
    steps: list[tuple[float, str, dict]] = [(0, "app_open", {})] if rnd.random() < 0.7 else []       # often, the app was still open
    pays = rnd.randint(0, 3) if rnd.random() < 0.48 else -1
    for i in range(rnd.randint(1, 5)):
        if i == pays:
            steps += _deposit(rnd, version, system)
        r = rnd.random()
        wait = 1800 if r < 0.004 else rnd.uniform(900, 1799) if r < 0.03 else min(rnd.expovariate(1 / 150), 890) + 3
        if steps and wait > 300 and rnd.random() < 0.25:
            steps.append((wait, "app_open", {}))        # closed, and opened again in the same visit
            wait = rnd.uniform(3, 60)
        if rnd.random() < 0.45:
            steps.append((wait, "game_open", {"game": rnd.choice(GAMES)}))
        else:
            steps.append((wait, "bet_placed", {"game": rnd.choice(GAMES), "stake": rnd.choice((1, 2, 5, 5, 10, 20))}))
    return [(0, *steps[0][1:]), *steps[1:]]


def make(seed: int, players: int, lanes: bool = True) -> tuple[list[tuple[datetime, dict]], list[tuple]]:
    """(events with the time when they arrived, deposits from the payment provider)"""
    rnd = random.Random(seed)
    happened: list[tuple[datetime, dict]] = []
    paid: list[tuple[int, float, datetime]] = []

    def add(player: int, version: str, system: str, at: datetime, name: str, data: dict) -> None:
        happened.append((at, _event(rnd, player, version, system, at, name, data)))
        if name == "deposit_done":
            paid.append((player, data["amount"], at - timedelta(seconds=1)))

    for player in rnd.sample(range(1060, 1060 + players * 5 // 4), players):
        system = "android" if rnd.random() < 0.55 else "ios"
        updated = START + timedelta(days=rnd.uniform(-2, 11))
        at = START + timedelta(days=rnd.uniform(0, 3), hours=rnd.triangular(8, 24, 20) - 12)
        while at < START:
            at += timedelta(hours=3)
        at = at.replace(microsecond=0)
        while at < START + timedelta(days=DAYS):
            version = NEW if at > updated else OLD
            for wait, name, data in _visit(rnd, version, system):
                at += timedelta(seconds=round(wait))
                add(player, version, system, at, name, data)
            r = rnd.random()
            at += PAUSE + timedelta(seconds=1 if r < 0.004 else rnd.randint(30, 2400) if r < 0.1 else int(rnd.expovariate(1 / 172800)) + 5000)
    if lanes:
        for player, (version, system, steps) in LANES.items():
            for minute, name in steps:
                game = {"game": "Premier League"} if name == "game_open" else {"game": "Premier League", "stake": 5}
                add(player, version, system, EVENING + timedelta(minutes=minute), name,
                    {} if name in ("app_open", "deposit_open") else game if name in ("game_open", "bet_placed") else {"method": "card"} if name == "deposit_method" else {"method": "card", "amount": 20})
    arrived = []
    for at, event in happened:
        late = rnd.uniform(600, 21600) if rnd.random() < 0.02 else rnd.uniform(0, 3)
        arrived.append((at + timedelta(seconds=round(late)), event))
        if rnd.random() < 0.04:                         # no answer, so the phone sends it again
            arrived.append((at + timedelta(seconds=round(late + rnd.uniform(5, 90))), event))
    arrived.sort(key=lambda e: (e[0], e[1]["event_id"]))
    paid.sort(key=lambda p: (p[2], p[0]))
    return arrived, [(70001 + i, *p) for i, p in enumerate(paid)]


@lru_cache(maxsize=3)
def _files(seed: int, players: int, lanes: bool) -> dict[str, str]:
    """{table: its rows as CSV}. The check asks for the same week a few times."""
    events, paid = make(seed, players, lanes)
    out = {}
    for table, rows in (("raw_events", [(at, json.dumps(e)) for at, e in events]), ("payments", paid)):
        text = io.StringIO(newline="")
        csv.writer(text).writerows(rows)
        out[table] = text.getvalue()
    return out


def fill(con, seed: int = 24, players: int = 950, lanes: bool = True) -> None:
    """Make the two tables in a DuckDB connection. With 0 players and no lanes, they stay empty."""
    con.execute("CREATE TABLE raw_events (received_at TIMESTAMP, event JSON)")
    con.execute("CREATE TABLE payments (payment_id INTEGER, player_id INTEGER, amount DECIMAL(10,2), paid_at TIMESTAMP)")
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
    print(f"Writing a week of app events to {FILE} …", flush=True)
    part = path.with_name(path.name + ".part")          # nobody finds half a file
    part.unlink(missing_ok=True)
    with duckdb.connect(str(part)) as con:
        fill(con)
        n = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("raw_events", "payments")}
    try:
        part.replace(path)
        path.with_name(path.name + ".wal").unlink(missing_ok=True)      # from a terminal that was closed without .quit. It belongs to the old file
    except PermissionError:
        part.unlink()
        print("\nThe file is open in another program, probably in a DuckDB terminal. Type .quit there, and run this again.")
        return 1
    print(f"Done. These tables are in it:\n"
          f"  raw_events   {n['raw_events']:>7,} events from the app, 7 to 13 December, as JSON\n"
          f"  payments     {n['payments']:>7,} deposits that have arrived, from the payment provider")
    return 0


if __name__ == "__main__":
    sys.exit(main())
