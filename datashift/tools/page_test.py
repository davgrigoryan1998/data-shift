"""Writes what task 4.A needs: `python -m datashift.tools.page_test`

data/page_test.duckdb: two weeks of an A/B test. Half of the players got the old start page (A), and the other half a new one (B). On old Android
phones, the new page stays white, so the app never says "I've shown it". These players are missing in the table `seen`, and in the first report.
The server's own list, `assigned`, has all of them.

The file is always the same. `fill` also makes other players, for the check. All of them are made up.
"""
from __future__ import annotations

import csv
import io
import random
import sys
import tempfile
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from ..paths import ROOT

FILE = "data/page_test.duckdb"
FIRST, LAST = date(2026, 11, 2), date(2026, 11, 15)       # the days on which the test took new players
RESTART = datetime(2026, 11, 5, 14, 0)                    # after it, the server had forgotten who has which page
WEEK = 7
OLD = "Android (old)"
SHARES = {"iPhone": 0.30, "Android": 0.28, OLD: 0.20, "Computer": 0.22}
CRASH = 0.92                                              # of the old phones in group B


class World(NamedTuple):
    players: list[tuple[int, str]]                        # (player, system)
    assigned: list[tuple[int, str, datetime]]             # (player, variant, opened_at): one row for every time that the app was opened
    seen: list[tuple[int, str, datetime]]                 # (player, variant, seen_at): one row for each player whose app has shown the page
    visits: list[tuple[int, date]]                        # (player, day)


GAME = {"seed": 22, "players": 9400, "rates": (0.466, 0.474, 0.22, 0.05)}       # who comes back: with A, with B, with A and with B on an old phone
OTHER = {"seed": 21, "players": 1500, "rates": (0.35, 0.55, 0.30, 0.10)}


@lru_cache(maxsize=4)
def make(seed: int, players: int, rates: tuple[float, float, float, float]) -> World:
    rnd = random.Random(seed)
    ids = sorted(rnd.sample(range(5000, 5000 + players * 3), players))
    system = {p: rnd.choices(list(SHARES), list(SHARES.values()))[0] for p in ids}
    variant = {p: rnd.choice("AB") for p in ids}
    start = {p: FIRST + timedelta(days=min(int(rnd.expovariate(0.22)), (LAST - FIRST).days)) for p in ids}
    both = set(rnd.sample([p for p in ids if start[p] < RESTART.date()], players // 50))

    # Who comes back within a week. In each cell, it's exactly this share, so that the game's own chance doesn't play a part
    cells = defaultdict(list)
    for p in ids:
        cells[variant[p], system[p] == OLD].append(p)
    back = set(both)                                      # these were there before and after the restart
    for (v, old), them in cells.items():
        them = [p for p in them if p not in both]
        back.update(rnd.sample(them, round(len(them) * rates[2 * old + (v == "B")])))

    w = World([(p, system[p]) for p in ids], [], [], [])
    for p in ids:
        s = start[p]
        days = {s} | {s - timedelta(days=rnd.randint(1, 7)) for _ in range(rnd.choice((0, 0, 1, 2)))}
        if p in both:
            days.add(max(RESTART.date() + timedelta(days=1), s + timedelta(days=1)))
        if p in back:
            days |= {s + timedelta(days=rnd.randint(1, WEEK)) for _ in range(rnd.choice((1, 1, 2, 3)))}
        if rnd.random() < 0.25:                            # too late for this test
            days.add(s + timedelta(days=rnd.randint(WEEK + 1, WEEK + 3)))
        w.visits.extend((p, d) for d in sorted(days))
        other = "B" if variant[p] == "A" else "A"
        opened = [datetime.combine(d, time(rnd.randint(7, 23), rnd.randint(0, 59), rnd.randint(0, 59))) for d in sorted(days) if s <= d <= LAST for _ in range(rnd.choice((1, 1, 1, 2)))]
        opened.sort()
        if p in both and opened[0] > RESTART:
            opened[0] = RESTART - timedelta(hours=2)
        w.assigned.extend((p, other if p in both and at > RESTART else variant[p], at) for at in opened)
        if not (variant[p] == "B" and system[p] == OLD and rnd.random() < CRASH):
            w.seen.append((p, variant[p], opened[0] + timedelta(seconds=rnd.randint(1, 3))))
    w.assigned.sort(key=lambda r: r[2])
    w.seen.sort(key=lambda r: r[2])
    return w


def groups(w: World) -> dict[int, tuple[str, date]]:
    """{player: (variant, first day)}: everybody who got one page, and always the same."""
    pages, first = defaultdict(set), {}
    for p, v, at in w.assigned:
        pages[p].add(v)
        first[p] = min(first.get(p, at), at)
    return {p: (min(pages[p]), first[p].date()) for p in sorted(pages) if len(pages[p]) == 1}


def came_back(w: World, start: dict[int, date]) -> dict[int, int]:
    """{player: 1 if they were there again on one of the seven days after the first one, else 0}"""
    out = dict.fromkeys(start, 0)
    for p, d in w.visits:
        if p in out and 1 <= (d - start[p]).days <= WEEK:
            out[p] = 1
    return out


def first_report(w: World) -> list[tuple[str, int, float]]:
    """[(variant, players, how many percent came back)], the way the app's own statistics page counts: only the players who have seen the page."""
    back = came_back(w, {p: at.date() for p, _, at in w.seen})
    return [(v, len(them), round(100 * sum(back[p] for p in them) / len(them), 1)) for v in "AB" for them in [[p for p, x, _ in w.seen if x == v]]]


TABLES = """
    CREATE TABLE players (player_id INTEGER, system VARCHAR);
    CREATE TABLE assigned (player_id INTEGER, variant VARCHAR, opened_at TIMESTAMP);
    CREATE TABLE seen (player_id INTEGER, variant VARCHAR, seen_at TIMESTAMP);
    CREATE TABLE visits (player_id INTEGER, day DATE);
    CREATE TABLE first_report (variant VARCHAR, players INTEGER, came_back_percent DECIMAL(4,1));
"""


@lru_cache(maxsize=4)
def _files(seed: int, players: int, rates: tuple) -> dict[str, str]:
    w, out = make(seed, players, rates), {}
    for table, rows in (*w._asdict().items(), ("first_report", first_report(w))):
        text = io.StringIO(newline="")
        csv.writer(text).writerows(rows)
        out[table] = text.getvalue()
    return out


def fill(con, seed: int = GAME["seed"], players: int = GAME["players"], rates: tuple = GAME["rates"]) -> None:
    con.execute(TABLES)
    with tempfile.TemporaryDirectory() as folder:
        for table, text in _files(seed, players, rates).items():
            path = Path(folder) / f"{table}.csv"
            path.write_text(text, encoding="utf-8", newline="")
            con.execute(f"COPY {table} FROM '{path.as_posix()}' (FORMAT csv, HEADER false)")


def main() -> int:
    import duckdb
    path = ROOT / FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Writing two weeks of the test to {FILE} …", flush=True)
    part = path.with_name(path.name + ".part")          # nobody finds half a file
    part.unlink(missing_ok=True)
    with duckdb.connect(str(part)) as con:
        fill(con)
        n = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("first_report", "seen", "assigned", "players", "visits")}
    try:
        part.replace(path)
        path.with_name(path.name + ".wal").unlink(missing_ok=True)      # from a terminal that was closed without .quit. It belongs to the old file
    except PermissionError:
        part.unlink()
        print("\nThe file is open in another program, probably in a DuckDB terminal. Type .quit there, and run this again.")
        return 1
    print(f"Done. These tables are in it:\n"
          f"  first_report  {n['first_report']:>6,} rows: the numbers everybody is talking about\n"
          f"  seen          {n['seen']:>6,} players whose app has shown the start page\n"
          f"  assigned      {n['assigned']:>6,} rows: the page that the server chose, for each visit\n"
          f"  players       {n['players']:>6,} players, and what they play on\n"
          f"  visits        {n['visits']:>6,} rows: on which days they were there")
    return 0


if __name__ == "__main__":
    sys.exit(main())
