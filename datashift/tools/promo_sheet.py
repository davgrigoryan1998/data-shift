"""Writes the sheet of the bonus team into the player's own database, for task 5.N. Run it from the project folder:

    python -m datashift.tools.promo_sheet

It makes the schema `promo` with one table, `promo.sheet`, and it never touches another table. The bonuses, the campaigns and the mistakes in the
sheet are always the same. Only the names of the players and of the games come from the player's own tables. It can run again at any time:
then the sheet is as it was at the beginning.
"""
from __future__ import annotations

import datetime as dt
import random
import sys

BONUSES = 1840
PLAYERS, GAMES = 500, 10        # how many of the player's own rows the sheet uses
RENAMED, MOVED = "Welcome Week", dt.date(2026, 10, 1)
NEW_NAME, PLANNED, PLANNER = "First Week", "Winter Cup", "Julia Costa"      # step 8
LEFT, TAKES_OVER = "Omar Haddad", "Nina Sorel"
FORGOTTEN = 9                   # rows of Welcome Week that still have the manager from before
OLD_MAIL = "o.haddad@playline.example"

# name: its email now. In the sheet, max(manager) finds the wrong manager and min(manager_email) the wrong address, so only the newest row is right.
MANAGERS = {"Ada Moreau": "ada.moreau@playline.example", "Julia Costa": "julia.costa@playline.example", "Nina Sorel": "nina.sorel@playline.example",
            "Omar Haddad": "omar.haddad@playline.example", "Viktor Lind": "viktor.lind@playline.example"}

# campaign, manager, first day, last day, how many bonuses, how much, which games. (Goal Rush has the same game twice in its list.)
CAMPAIGNS = [
    ("Welcome Week", TAKES_OVER, "06-01", "11-30", 221, (10, 20), (0, 1, 3)),
    ("Jackpot June", "Julia Costa", "06-01", "06-30", 164, (5, 10), (1, 8)),
    ("Goal Rush", LEFT, "06-11", "11-29", 302, (5, 10, 15), (0, 4, 0)),
    ("Summer Spins", "Julia Costa", "07-01", "08-31", 287, (5, 10), (1, 5, 8, 9)),
    ("Tennis Fever", "Viktor Lind", "06-29", "09-13", 143, (10, 25), (2, 6)),
    ("Friday Free Bets", LEFT, "06-05", "11-27", 268, (5,), (0, 2, 4)),
    ("Lucky Hour", "Viktor Lind", "08-01", "11-30", 196, (5, 10), (3, 7)),
    ("Autumn Reload", TAKES_OVER, "09-14", "11-15", 121, (20, 50), (1, 3, 7)),
    ("Friends First", "Ada Moreau", "07-15", "11-30", 97, (15,), (0,)),
    ("Halloween Night", "Julia Costa", "10-31", "10-31", 40, (13,), (5, 9)),
    ("VIP Birthday", "Ada Moreau", "09-22", "09-22", 1, (100,), (3,)),
]
COLUMNS = ("bonus_id", "given_on", "player_id", "username", "campaign", "manager", "manager_email", "games", "amount")
CREATE = """CREATE TABLE promo.sheet (
    bonus_id integer, given_on date, player_id integer, username text, campaign text, manager text, manager_email text, games text, amount numeric(10,2)
)"""


def rows(players: list[tuple[int, str]], games: list[str]) -> list[tuple]:
    """All rows of the sheet. `players` are the first 500 of the app as (id, username), `games` ten names."""
    rnd = random.Random(26)
    day = lambda text: dt.date.fromisoformat("2026-" + text)            # noqa: E731
    given = []
    for name, manager, first, last, n, amounts, played in CAMPAIGNS:
        start, days = day(first), (day(last) - day(first)).days
        for _ in range(n):
            given.append((start + dt.timedelta(rnd.randint(0, days)), rnd.random(), name, manager, rnd.randrange(PLAYERS), rnd.choice(amounts), played))
    given.sort()
    # Somebody has given Welcome Week a new manager, "in all rows", but not in these. They're older ones, so the newest row is right.
    theirs = [i for i, g in enumerate(given) if g[2] == RENAMED]
    forgotten = set(rnd.sample(theirs[:-40], FORGOTTEN))
    out = []
    for i, (date, _, name, manager, who, amount, played) in enumerate(given):
        manager = LEFT if i in forgotten else manager
        player, username = players[who]
        # Some players have chosen another username since then. The sheet doesn't know that.
        username = username + "_old" if who % 41 == 7 and date < dt.date(2026, 9, 1) else username
        mail = OLD_MAIL if manager == LEFT and date < MOVED else MANAGERS[manager]
        out.append((i + 1, date, player, username, name, manager, mail, ", ".join(games[g] for g in played), amount))
    return out


def fill(cur) -> int:
    """Write the sheet with an open cursor. Returns the number of rows."""
    cur.execute("SELECT player_id, username FROM players ORDER BY player_id LIMIT %s", (PLAYERS,))
    players = cur.fetchall()
    # The lists have a comma between the games, so a game with a comma in its own name can't be in one.
    cur.execute("SELECT name FROM games WHERE position(',' in name) = 0 AND name = trim(name) ORDER BY game_id LIMIT %s", (GAMES,))
    games = [r[0] for r in cur.fetchall()]
    if len(players) < PLAYERS or len(games) < GAMES:
        raise SystemExit(f"The sheet needs at least {PLAYERS} players and {GAMES} games in your database (tasks 1.3 and 1.5). It has found {len(players)} and {len(games)}.")
    cur.execute("CREATE SCHEMA IF NOT EXISTS promo")
    cur.execute("SELECT column_name FROM information_schema.columns WHERE table_schema = 'promo' AND table_name = 'sheet' ORDER BY ordinal_position")
    there = tuple(r[0] for r in cur.fetchall())
    if there == COLUMNS:
        cur.execute("TRUNCATE promo.sheet")
    else:
        cur.execute("DROP TABLE IF EXISTS promo.sheet")
        cur.execute(CREATE)
    out = rows(players, games)
    with cur.copy("COPY promo.sheet FROM STDIN") as copy:
        for row in out:
            copy.write_row(row)
    return len(out)


def main() -> None:
    from .app_activity import _connect
    try:
        conn = _connect()
    except Exception as exc:  # noqa: BLE001 - one clear line, no traceback
        sys.exit(f"Could not connect to your database: {str(exc).splitlines()[0]}")
    print("Writing the sheet of the bonus team into your database …")
    try:
        with conn, conn.cursor() as cur:        # one transaction: all of it happens, or none of it
            n = fill(cur)
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        sys.exit(f"Nothing was changed. Your database said:\n  {str(exc).strip().splitlines()[0]}")
    print(f"Done. There's a new schema with one table:\n  promo.sheet    {n:,} bonuses from 1 June to 30 November 2026, in {len(COLUMNS)} columns")


if __name__ == "__main__":
    main()
