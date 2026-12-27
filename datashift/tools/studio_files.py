"""Writes what task 2.C needs: `python -m datashift.tools.studio_files`

- data/studios/: the rounds of four game studios for one month. Every studio has its own format.
- pipelines/studios/: three scripts that somebody has copied from each other. Two of them pay for rounds that were cancelled.

The files are always the same. `write` also makes other months, for the check. All names and numbers are made up.
"""
from __future__ import annotations

import json
import random
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple

from ..paths import ROOT

MONTH = "2026-11"
FILES, SCRIPTS = "data/studios", "pipelines/studios"
STAKES = ("0.50", "1.00", "2.00", "2.50", "5.00", "7.55", "10.00", "20.00", "25.00")
GAMES = ("dragon-tea", "lucky-lantern", "moon-mail", "seven-foxes", "gold-kettle")


class Studio(NamedTuple):
    name: str
    share: Decimal          # what the studio gets of the money that players lose in its games
    end: str                # of its files
    head: str               # the first line, if it's a table
    cancelled: float        # how many rounds are cancelled
    rounds: int = 20_000    # in one month
    least: Decimal = Decimal("0")          # the contract says: at least this much


STUDIOS = {
    "blue_kettle": Studio("Blue Kettle", Decimal("0.12"), "csv", "round_id,player,game,bet_cents,win_cents,state", 0.021),
    "paper_lantern": Studio("Paper Lantern", Decimal("0.10"), "jsonl", "", 0.018),
    "tiny_comet": Studio("Tiny Comet", Decimal("0.15"), "csv", "round;player;game;bet;payout;status", 0.026),
    "owl_and_oak": Studio("Owl & Oak", Decimal("0.08"), "jsonl", "", 0.015, 4_000, Decimal("500")),          # new: its games came online in the last week
}


def path(key: str, month: str = MONTH) -> str:
    return f"{FILES}/{key}_{month}.{STUDIOS[key].end}"


def _line(key: str, n: int, player: int, game: str, stake: Decimal, win: Decimal, cancelled: bool) -> str:
    if key == "blue_kettle":
        return f"bk-{n},{player},{game},{stake * 100:.0f},{win * 100:.0f},{'cancelled' if cancelled else 'done'}"
    if key == "tiny_comet":
        return ";".join((f"TC{n}", str(player), game, f"{stake:.2f}".replace(".", ","), f"{win:.2f}".replace(".", ","), "VOID" if cancelled else "OK"))
    if key == "paper_lantern":
        return json.dumps({"id": f"pl-{n}", "player": player, "game": game, "stake": f"{stake:.2f}", "win": f"{win:.2f}", "cancelled": cancelled})
    return json.dumps({"no": f"oo-{n}", "player": player, "game": game, "paid_in": int(stake * 100), "paid_out": int(win * 100),
                       "result": "refunded" if cancelled else "won" if win else "lost"})


class Month(NamedTuple):
    """What the file of one studio really says."""
    rounds: int
    cancelled: int
    stakes: Decimal         # of the rounds that count
    wins: Decimal
    returned: Decimal       # the stakes of the cancelled rounds
    fee: Decimal            # what we pay
    wrong: Decimal          # what we pay if the cancelled rounds count, too


def write(folder: Path, key: str, month: str = MONTH, rounds: int = 0, seed: int = 0) -> Month:
    studio, dice = STUDIOS[key], random.Random(f"{key} {month} {seed}")
    rows = [studio.head] if studio.head else []
    stakes = wins = returned = Decimal("0")
    lost, rounds = 0, rounds or studio.rounds
    for n in range(1, rounds + 1):
        stake = Decimal(dice.choice(STAKES))
        luck, cancelled = dice.random(), dice.random() < studio.cancelled
        win = Decimal("0") if cancelled or luck > 0.44 else stake * 2 if luck > 0.03 else (stake * Decimal("3.1")).quantize(Decimal("0.01"))
        if cancelled:
            lost += 1
            returned += stake
        else:
            stakes += stake
            wins += win
        rows.append(_line(key, n, dice.randint(1001, 1990), dice.choice(GAMES), stake, win, cancelled))
    file = folder / path(key, month)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    fee = lambda money: max(round(money * studio.share, 2), studio.least)          # noqa: E731
    return Month(rounds, lost, stakes, wins, returned, fee(stakes - wins), fee(stakes + returned - wins))


# ------------------------------------------------------------------ the three scripts

def _script(name: str, module: str, key: str, share: str, open_: str, loop: str) -> str:
    return f'''"""What we pay to {name} for one month."""
import {module}
from decimal import Decimal

FILE = "{path(key)}"
SHARE = Decimal("{share}")         # of what the players lose in its games


def main():
    lost = Decimal("0")
    with open(FILE, {open_}encoding="utf-8") as file:
{loop}
            lost += stake - win
    fee = round(lost * SHARE, 2)
    print(f"{name} gets {{fee:,}} euros")


if __name__ == "__main__":
    main()
'''


OLD = {
    "blue_kettle": _script("Blue Kettle", "csv", "blue_kettle", "0.12", 'newline="", ', '''\
        for row in csv.DictReader(file):
            stake = Decimal(row["bet_cents"]) / 100
            win = Decimal(row["win_cents"]) / 100'''),
    "paper_lantern": _script("Paper Lantern", "json", "paper_lantern", "0.10", "", '''\
        for line in file:
            row = json.loads(line)
            if row["cancelled"]:        # the player got the money back
                continue
            stake = Decimal(row["stake"])
            win = Decimal(row["win"])'''),
    "tiny_comet": _script("Tiny Comet", "csv", "tiny_comet", "0.15", 'newline="", ', '''\
        for row in csv.DictReader(file, delimiter=";"):
            stake = Decimal(row["bet"].replace(",", "."))
            win = Decimal(row["payout"].replace(",", "."))'''),
}


def main() -> None:
    print("Writing the rounds of four game studios for November 2026 …")
    for key in STUDIOS:
        write(ROOT, key)
    folder = ROOT / SCRIPTS
    folder.mkdir(parents=True, exist_ok=True)
    for key, text in OLD.items():
        (folder / f"{key}.py").write_text(text, encoding="utf-8")
    print(f"Done.\n  {FILES + '/':20}one file for each studio\n  {SCRIPTS + '/':20}3 scripts: {', '.join(f'{k}.py' for k in OLD)}")


if __name__ == "__main__":
    main()
