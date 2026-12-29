"""Writes what task 2.D needs: `python -m datashift.tools.support_files`

- data/support/credits_2026-11.csv: the money that Support gave to unhappy players in one month, exported from their tool.
- data/support/players.csv: where each player lives. Who has moved is in there twice.
- pipelines/priya_goodwill.py: Priya's script. It has no error, and a wrong number.

The files are always the same. `write` also makes other months, for the check. All players and numbers are made up.
"""
from __future__ import annotations

import datetime as dt
import random
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple

from ..paths import ROOT

FOLDER = "data/support"
CREDITS, PLAYERS = f"{FOLDER}/credits_2026-11.csv", f"{FOLDER}/players.csv"
PRIYA = "pipelines/priya_goodwill.py"
PAGE = 250              # the tool exports page by page, and the last rows of a page come again on the next one
COUNTRIES = {"SE": 26, "MT": 20, "FI": 17, "ES": 13, "DE": 11, "NA": 7, "IE": 6, "EE": 5, "BR": 4}           # NA is Namibia. How often each one comes
AMOUNTS = {"5.00": 30, "10.00": 26, "7.50": 9, "12.50": 9, "15.00": 8, "20.00": 9, "2.99": 4, "50.00": 4, "120.00": 1}
REASONS = ("late payout", "game crashed", "bonus missing", "long wait", "login problem")
UNKNOWN = "unknown"

OLD = f'''import pandas as pd

credits = pd.read_csv("{CREDITS}", sep=";", decimal=",", thousands=".")
players = pd.read_csv("{PLAYERS}", sep=";")
both = credits.merge(players, on="player")
report = both.groupby("country")["amount"].sum()
print(report)
print("All together:", round(report.sum(), 2))
'''


class Credit(NamedTuple):
    number: str
    day: dt.date
    player: str             # empty: a guest who had no account yet
    reason: str
    amount: Decimal


class World(NamedTuple):
    """What the two files really say."""
    credits: list[Credit]                   # each one once
    again: list[Credit]                     # the rows that come a second time
    homes: dict[str, list[tuple[str, str]]]             # player: [(country, since)], the newest one is the last
    total: Decimal

    @property
    def players(self) -> int:
        return len(self.homes)


def _euros(d: Decimal) -> str:
    """1250.5 → 1.250,50, the way the tool writes it."""
    return f"{d:,.2f}".translate(str.maketrans(",.", ".,"))


def make(credits: int = 1_180, players: int = 860, moved: int = 41, guests: int = 34, gone: int = 5, seed: int = 2579) -> World:
    dice = random.Random(f"goodwill {seed}")
    first = dt.date(2024, 1, 1)
    numbers = sorted(dice.sample(range(1_200, 190_000), players + gone))
    dice.shuffle(numbers)
    ids = [f"{n:06}" for n in numbers]
    closed, ids = ids[:gone], ids[gone:]
    homes = {}
    for p in ids:
        home = dice.choices(list(COUNTRIES), COUNTRIES.values())[0]
        since = dt.date(2026, 10, 1) + dt.timedelta(dice.randrange(40)) if home == "NA" else first + dt.timedelta(dice.randrange(900))
        homes[p] = [(home, since.isoformat())]
    for p in [p for p in ids if homes[p][0][0] != "NA"][:moved]:
        old, since = homes[p][0]
        new = dice.choice([c for c in COUNTRIES if c not in (old, "NA")])
        homes[p].append((new, (dt.date.fromisoformat(since) + dt.timedelta(dice.randint(60, 200))).isoformat()))

    who = [""] * guests + closed + dice.choices(ids, k=credits - guests - gone)
    dice.shuffle(who)
    days = sorted(dice.randrange(30) for _ in range(credits))
    big = set(dice.sample(range(credits), 4))
    out = [Credit(f"C-{40_000 + n}", dt.date(2026, 11, 1) + dt.timedelta(days[n]), p, dice.choice(REASONS),
                  Decimal(dice.choice(("1250.00", "1000.00", "1105.40"))) if n in big and p in homes else Decimal(dice.choices(list(AMOUNTS), AMOUNTS.values())[0]))
           for n, p in enumerate(who)]
    again = [c for n in range(PAGE, credits, PAGE) for c in out[n - 11:n]]
    return World(out, again, homes, sum((c.amount for c in out), Decimal("0")))


def homes(world: World) -> list[tuple[str, str, str]]:
    """The rows of players.csv: (player, country, since). They're mixed, so the newest one of a player isn't always the last."""
    rows = sorted((since, p, home) for p, all_ in world.homes.items() for home, since in all_)
    random.Random("order").shuffle(rows)
    return [(p, home, since) for since, p, home in rows]


def write(folder: Path, world: World, total: Decimal | None = None) -> None:
    """The two files. `total` is the number in the last row, if it should be a wrong one."""
    line = lambda c: f"{c.number};{c.day:%d.%m.%Y};{c.player};{c.reason};{_euros(c.amount)}"           # noqa: E731
    rows, copies = ["credit;date;player;reason;amount"], {c.number for c in world.again}
    for n, c in enumerate(world.credits):
        if n and n % PAGE == 0:
            rows += [line(x) for x in world.credits[n - 11:n] if x.number in copies]
        rows.append(line(c))
    rows.append(f"TOTAL;;;;{_euros(world.total if total is None else total)}")
    (folder / FOLDER).mkdir(parents=True, exist_ok=True)
    (folder / CREDITS).write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    (folder / PLAYERS).write_text("player;country;since\n" + "".join(f"{p};{home};{since}\n" for p, home, since in homes(world)), encoding="utf-8", newline="\n")


def report(world: World) -> dict[str, tuple[int, Decimal]]:
    """The right answer: {country: (how many credits, how much money)}."""
    out: dict[str, tuple[int, Decimal]] = {}
    for c in world.credits:
        home = world.homes[c.player][-1][0] if c.player in world.homes else UNKNOWN
        n, money = out.get(home, (0, Decimal("0")))
        out[home] = (n + 1, money + c.amount)
    return out


def main() -> None:
    print("Writing Support's export for November 2026 …")
    write(ROOT, make())
    script = ROOT / PRIYA
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(OLD, encoding="utf-8", newline="\n")
    print("Done.")
    for name, what in ((CREDITS, "the money that Support gave to players"), (PLAYERS, "where each player lives"), (PRIYA, "Priya's script")):
        print(f"  {name:38}{what}")


if __name__ == "__main__":
    main()
