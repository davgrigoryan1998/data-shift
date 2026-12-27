"""Writes what task 4.R needs: `python -m datashift.tools.friend_invites`

data/invites.duckdb: the players of "Bring a friend" with the player who invited them, the devices on which they have logged in, and
the partners (streamers) who get paid for everybody in their tree.

Most of the invitations make trees. But until last spring, a player could enter a code weeks after they had joined, so some players have invited
each other in a circle. And some accounts share their devices. The file is always the same. `fill` also makes other players, for the check.
All of them are made up.
"""
from __future__ import annotations

import csv
import io
import random
import sys
import tempfile
from collections import defaultdict
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from ..paths import ROOT

FILE = "data/invites.duckdb"
FIRST = date(2026, 1, 2)
MOST = 10                                       # a device with more players than this belongs to nobody
TABLET = "dev-5ba7"                             # stands in a sports bar

# The players of the two pictures. player: who invited them
TREE = {2201: None, 2202: 2201, 2203: 2201, 2204: 2202, 2205: 2202, 2206: 2203, 2207: 2204, 2208: 2207}
ROUND = {2301: 2303, 2302: 2301, 2303: 2302, 2304: 2302, 2305: 2304, 2310: 2310}      # three in a circle, two below them, and one who has used their own code
RING = {2401: None, 2402: 2401, 2403: 2401, 2404: 2402, 2405: 2403, 2406: 2404, 2407: 2405, 2408: 2406}
FAMILY = {2501: None, 2502: 2501, 2503: None, 2504: None, 2505: None}
GUEST = {2601: None}
DEVICES = {
    "dev-1c40": (2401, 2402, 2403), "dev-2e91": (2403, 2404), "dev-77d3": (2404, 2405, 2406), "dev-90fa": (2406, 2407), "dev-c6b8": (2407, 2408),
    "dev-a312": (2501, 2502, 2503, 2504, 2505),
    TABLET: (2403, 2504, 2601),
}
PARTNERS = {3001: "NightOwl", 3002: "LuckyLena", 3003: "Spin Doctor"}


def make(seed: int, players: int, cast: bool = True) -> tuple[dict[int, int | None], list[tuple[int, str]]]:
    """({player: who invited them}, [(player, device)])"""
    rnd = random.Random(seed)
    who: dict[int, int | None] = {p: None for p in PARTNERS}
    ids = sorted(rnd.sample(range(3100, 3100 + players * 3), players))
    rnd.shuffle(ids)
    circles = [ids.pop() for _ in range(1)], [ids.pop() for _ in range(2)], [ids.pop() for _ in range(4)], [ids.pop() for _ in range(5)]
    tails = [ids.pop() for _ in range(9)]
    pool = [*PARTNERS] * 6                       # whoever is in here more often invites more friends
    for p in ids:
        if rnd.random() < 0.3:
            who[p] = None
        else:
            who[p] = rnd.choice(pool[-60:] if rnd.random() < 0.55 else pool)
        pool.append(p)
    for circle in circles:
        for a, b in zip(circle, circle[1:] + circle[:1]):
            who[b] = a
    below = [p for c in circles for p in c]
    for p in tails:
        who[p] = rnd.choice(below)
        below.append(p)

    logins: set[tuple[int, str]] = set()
    n = iter(rnd.sample(range(0x1000, 0xffff), players * 3))
    new = lambda: next(d for d in (f"dev-{x:04x}" for x in n) if d not in DEVICES)
    everybody = list(who)
    for p in everybody:
        for _ in range(rnd.choice((1, 1, 1, 2))):
            logins.add((p, new()))
    free = rnd.sample(everybody, len(everybody))
    for size in rnd.choices((2, 3, 4), (80, 15, 5), k=players // 16):          # couples and families
        device = new()
        logins.update((free.pop(), device) for _ in range(size))
    logins.update((p, TABLET if cast else "dev-0b0b") for p in rnd.sample(everybody, min(48, players // 6)))
    if cast:
        for part in (TREE, ROUND, RING, FAMILY, GUEST):
            who.update(part)
        logins.update((p, d) for d, them in DEVICES.items() for p in them)
        logins.update((p, new()) for part in (TREE, ROUND, GUEST) for p in part)
    return who, sorted(logins)


def levels(who: dict[int, int | None]) -> dict[int, tuple[int, int]]:
    """{player: (the player at the top of their tree, how many steps they're below them)}, only for the players who are in a tree."""
    below = defaultdict(list)
    for p, by in who.items():
        below[by].append(p)
    out, now = {}, [(p, p, 0) for p in below[None]]
    while now:
        out.update({p: (top, level) for top, p, level in now})
        now = [(top, q, level + 1) for top, p, level in now for q in below[p]]
    return out


def circles(who: dict[int, int | None]) -> dict[int, int]:
    """{player: the smallest number in their circle}, only for the players who come back to themselves."""
    out = {}
    for start in who:
        path, now = [start], who[start]
        while now is not None and now not in path:
            path.append(now)
            now = who[now]
        if now == start:
            out[start] = min(path)
    return out


def groups(logins: list[tuple[int, str]], most: int | None = MOST) -> dict[int, int]:
    """{player: the smallest number in their group}: everybody who's connected by devices, over as many steps as needed. Devices with more than `most` players don't count."""
    on, uses = defaultdict(set), defaultdict(set)
    for p, d in logins:
        on[d].add(p)
    for d, them in on.items():
        if most is None or len(them) <= most:
            for p in them:
                uses[p].add(d)
    out: dict[int, int] = {}
    for start in sorted(uses):
        now = [] if start in out else [start]
        while now:
            p = now.pop()
            if p not in out:
                out[p] = start
                now += [q for d in uses[p] for q in on[d]]
    return out


def joined(who: dict[int, int | None]) -> dict[int, date]:
    """Whoever invites somebody was there before. In a circle that can't be true for everybody, and that's how the circles can be seen in the data."""
    level = {p: n for p, (_, n) in levels(who).items()}
    return {p: FIRST + timedelta(days=min(level.get(p, 3) * 24 + (p * 7919) % 24, 300)) for p in who}


@lru_cache(maxsize=4)
def _files(seed: int, players: int, cast: bool) -> dict[str, str]:
    who, logins = make(seed, players, cast)
    day, out = joined(who), {}
    for table, rows in (("players", [(p, day[p], who[p]) for p in sorted(who)]), ("logins", logins), ("partners", list(PARTNERS.items()))):
        text = io.StringIO(newline="")
        csv.writer(text).writerows(rows)
        out[table] = text.getvalue()
    return out


TABLES = """
    CREATE TABLE players (player_id INTEGER, joined_on DATE, invited_by INTEGER);
    CREATE TABLE logins (player_id INTEGER, device VARCHAR);
    CREATE TABLE partners (player_id INTEGER, name VARCHAR);
"""


def fill(con, seed: int = 9, players: int = 1200, cast: bool = True) -> None:
    con.execute(TABLES)
    with tempfile.TemporaryDirectory() as folder:
        for table, text in _files(seed, players, cast).items():
            path = Path(folder) / f"{table}.csv"
            path.write_text(text, encoding="utf-8", newline="")
            con.execute(f"COPY {table} FROM '{path.as_posix()}' (FORMAT csv, HEADER false)")


def main() -> int:
    import duckdb
    path = ROOT / FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Writing the invitations to {FILE} …", flush=True)
    part = path.with_name(path.name + ".part")          # nobody finds half a file
    part.unlink(missing_ok=True)
    with duckdb.connect(str(part)) as con:
        fill(con)
        n = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("players", "logins", "partners")}
    try:
        part.replace(path)
        path.with_name(path.name + ".wal").unlink(missing_ok=True)      # from a terminal that was closed without .quit. It belongs to the old file
    except PermissionError:
        part.unlink()
        print("\nThe file is open in another program, probably in a DuckDB terminal. Type .quit there, and run this again.")
        return 1
    print(f"Done. These tables are in it:\n"
          f"  players     {n['players']:>6,} players, and who invited them\n"
          f"  logins      {n['logins']:>6,} rows: which player has used which device\n"
          f"  partners    {n['partners']:>6,} streamers who get paid for their tree")
    return 0


if __name__ == "__main__":
    sys.exit(main())
