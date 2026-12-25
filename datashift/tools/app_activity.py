"""Simulate Playline's betting app working for a while, on YOUR database (Level 3).

The game's checks never write to your database. This tool does, on purpose and only when you run it,
so that your source system changes the way a real app's database does:

    python -m datashift.tools.app_activity              # new bets come in, open bets get settled
    python -m datashift.tools.app_activity --new 500 --settle 800
    python -m datashift.tools.app_activity --backdated  # Level 3 incident: settlements with old timestamps
    python -m datashift.tools.app_activity --moves      # Level 5: some players move to another country
    python -m datashift.tools.app_activity --country-codes  # Level 5 incident: sign-ups with country codes
    python -m datashift.tools.app_activity --jackpots   # Level 7: three real (but rare) 60x wins
    python -m datashift.tools.app_activity --clock-bug  # Level 7 incident: bets settled before they were placed

Normal activity sets updated_at to the time of the change, as a well-behaved app should.
--backdated imitates a buggy settlement service: it settles old open bets but writes the match's end time
(an old time) into settled_at AND updated_at. A pipeline that only reads "updated_at > last watermark"
will never see those changes.
"""
from __future__ import annotations

import argparse
import datetime as dt
import random
import sys

from ..checks.base import answers, conn_params
from ..paths import ROOT

WAREHOUSE = ROOT / "data" / "warehouse.duckdb"


def _connect():
    import psycopg
    p = conn_params()
    if not answers(p):
        raise ConnectionError(f"nothing answers on port {p['port']}. Start it first: with Docker, open Docker Desktop and "
                              "run `docker compose up -d`.")
    return psycopg.connect(**p, options="-c TimeZone=UTC")


def _identity(cur) -> str:
    """bet_id may be GENERATED ALWAYS AS IDENTITY. Then inserting our own ids needs OVERRIDING SYSTEM VALUE."""
    cur.execute("""SELECT identity_generation FROM information_schema.columns
                   WHERE table_schema = 'public' AND table_name = 'bets' AND column_name = 'bet_id'""")
    row = cur.fetchone()
    return " OVERRIDING SYSTEM VALUE" if row and row[0] == "ALWAYS" else ""


def _warehouse_watermark():
    """The newest watermark your warehouse has loaded, if there is one."""
    if not WAREHOUSE.exists():
        return None
    try:
        import duckdb
        con = duckdb.connect(str(WAREHOUSE), read_only=True)
        try:
            con.execute("SET TimeZone = 'UTC'")
            mark = con.execute("SELECT watermark FROM raw._loads ORDER BY loaded_at DESC LIMIT 1").fetchall()[0][0]
            if mark is not None and getattr(mark, "tzinfo", None) is None:
                mark = mark.replace(tzinfo=dt.timezone.utc)  # a plain timestamp: we treat it as UTC
            return mark
        finally:
            con.close()
    except Exception:  # noqa: BLE001 - no warehouse yet, or it's open in another program
        return None


def normal(cur, n_new: int, n_settle: int, rnd: random.Random) -> str:
    cur.execute("SELECT greatest(max(updated_at), max(placed_at)) + interval '1 hour', max(bet_id) FROM bets")
    base, max_id = cur.fetchone()
    cur.execute("SELECT player_id FROM players ORDER BY player_id")
    players = [r[0] for r in cur.fetchall()]
    cur.execute("SELECT game_id, min_stake FROM games ORDER BY game_id")
    games = cur.fetchall()
    if not players or not games:
        raise SystemExit("Your database needs players and games first (tasks 1.3 and 1.5).")

    # Open bets get settled: won or lost, with the settlement time as their last change.
    cur.execute("SELECT bet_id, stake FROM bets WHERE status = 'open' ORDER BY placed_at, bet_id LIMIT %s", (n_settle,))
    to_settle = cur.fetchall()
    settled = []
    for i, (bet_id, stake) in enumerate(to_settle):
        won = rnd.random() < 0.44
        payout = round(float(stake) * rnd.choice([1.8, 2.0, 2.2, 2.5]), 2) if won else 0
        settled.append(("won" if won else "lost", payout, i, bet_id))
    cur.executemany("""UPDATE bets SET status = %s, payout = %s,
                              settled_at = %s::timestamptz + make_interval(secs => %s * 7),
                              updated_at = %s::timestamptz + make_interval(secs => %s * 7)
                       WHERE bet_id = %s""",
                    [(st, pay, base, i, base, i, bid) for st, pay, i, bid in settled])

    # New bets arrive. They're open: nobody knows the result yet.
    rows = []
    for i in range(n_new):
        game_id, min_stake = rnd.choice(games)
        stake = max(float(min_stake), round(rnd.lognormvariate(1.0, 0.8), 2))
        rows.append((max_id + 1 + i, rnd.choice(players), game_id, stake, i))
    over = _identity(cur)
    cur.executemany(f"""INSERT INTO bets (bet_id, player_id, game_id, stake, payout, status, placed_at, settled_at, updated_at)
                        {over} VALUES (%s, %s, %s, %s, 0, 'open',
                                %s::timestamptz + interval '1 hour' + make_interval(secs => %s * 11), NULL,
                                %s::timestamptz + interval '1 hour' + make_interval(secs => %s * 11))""",
                    [(bid, pid, gid, st, base, i, base, i) for bid, pid, gid, st, i in rows])
    return f"{len(settled):,} open bets were settled and {len(rows):,} new bets were placed (around {base:%Y-%m-%d %H:%M} UTC)."


def backdated(cur, n: int, rnd: random.Random) -> str:
    mark = _warehouse_watermark()
    if mark is None:
        raise SystemExit("Load your warehouse first (task 3.2), and close any program that has data/warehouse.duckdb open.")
    cur.execute("""SELECT bet_id, stake, placed_at FROM bets
                   WHERE status = 'open' AND placed_at < %s - interval '1 hour'
                   ORDER BY bet_id LIMIT %s""", (mark, n))
    old = cur.fetchall()
    if not old:
        raise SystemExit("There are no old open bets to settle. Run the normal activity once, load, then try again.")
    out = []
    for bet_id, stake, placed_at in old:
        won = rnd.random() < 0.44
        payout = round(float(stake) * 2, 2) if won else 0
        # The bug: the match's end time (old) is written as the time of the change.
        end = min(placed_at + (mark - placed_at) / 2, placed_at + dt.timedelta(hours=2))
        out.append(("won" if won else "lost", payout, end, end, bet_id))
    cur.executemany("UPDATE bets SET status = %s, payout = %s, settled_at = %s, updated_at = %s WHERE bet_id = %s", out)
    return (f"The settlement service settled {len(out):,} old bets, but wrote old match times into updated_at "
            f"(all before your warehouse's watermark, {mark:%Y-%m-%d %H:%M} UTC).")


def _open_bets(cur, n: int) -> list[tuple]:
    cur.execute("SELECT bet_id, stake, placed_at FROM bets WHERE status = 'open' ORDER BY placed_at DESC, bet_id LIMIT %s", (n,))
    rows = cur.fetchall()
    if not rows:
        raise SystemExit("There are no open bets to settle. Run the normal activity once "
                         "(python -m datashift.tools.app_activity), then try again.")
    return rows


def _change_time(cur):
    cur.execute("SELECT greatest(max(updated_at), max(placed_at)) + interval '1 hour' FROM bets")
    return cur.fetchone()[0]


def jackpots(cur, n: int, rnd: random.Random) -> str:
    """Level 7: a few real jackpots. Rare and surprising, but not wrong: a check should warn, not stop."""
    base = _change_time(cur)
    rows = _open_bets(cur, n)
    cur.executemany("""UPDATE bets SET status = 'won', payout = round(stake * 60, 2),
                              settled_at = %s::timestamptz + make_interval(secs => %s * 7),
                              updated_at = %s::timestamptz + make_interval(secs => %s * 7)
                       WHERE bet_id = %s""",
                    [(base, i, base, i, bet_id) for i, (bet_id, _stake, _placed) in enumerate(rows)])
    return (f"{len(rows)} players hit a jackpot: their bets paid 60 times the stake "
            f"(bet ids {', '.join(str(r[0]) for r in rows)}).")


def clock_bug(cur, n: int, rnd: random.Random) -> str:
    """Level 7 incident: a settlement server with a wrong clock. The change time (updated_at) is right, so
    incremental loads see the rows, but settled_at is hours BEFORE placed_at."""
    base = _change_time(cur)
    rows = _open_bets(cur, n)
    out = []
    for i, (bet_id, stake, placed_at) in enumerate(rows):
        won = rnd.random() < 0.44
        payout = round(float(stake) * rnd.choice([1.8, 2.0, 2.2, 2.5]), 2) if won else 0
        wrong = placed_at - dt.timedelta(hours=rnd.randint(2, 30), minutes=rnd.randint(0, 59))
        out.append(("won" if won else "lost", payout, wrong, base, i, bet_id))
    cur.executemany("""UPDATE bets SET status = %s, payout = %s, settled_at = %s,
                              updated_at = %s::timestamptz + make_interval(secs => %s * 7)
                       WHERE bet_id = %s""", out)
    return (f"The new settlement server settled {len(out)} bets, but its clock was wrong: "
            "their settled_at is hours before their placed_at.")


def moves(cur, n: int, rnd: random.Random) -> str:
    """Level 5: players who have placed bets already move to another country. The app overwrites the old one, like most apps do."""
    cur.execute("SELECT DISTINCT country FROM players WHERE length(country) > 2 ORDER BY country")
    countries = [r[0] for r in cur.fetchall()]
    cur.execute("""SELECT player_id, country FROM players
                   WHERE length(country) > 2 AND player_id IN (SELECT player_id FROM bets) ORDER BY player_id""")
    players = cur.fetchall()
    if len(countries) < 2 or not players:
        raise SystemExit("Your database needs players from at least two countries, with bets (tasks 1.3 and 1.5).")
    movers = rnd.sample(players, min(n, len(players)))
    # Later than every bet and every change before it, so each version of a player has its own time.
    cur.execute("""SELECT greatest((SELECT max(updated_at) FROM players), max(updated_at), max(placed_at)) + interval '1 hour' FROM bets""")
    base = cur.fetchone()[0]
    rows = [(rnd.choice([c for c in countries if c != old]), base, i, pid) for i, (pid, old) in enumerate(movers)]
    cur.executemany("""UPDATE players SET country = %s, updated_at = %s::timestamptz + make_interval(secs => %s * 7)
                       WHERE player_id = %s""", rows)
    (pid, old), new = movers[0], rows[0][0]
    return f"{len(rows)} players moved to another country, like player {pid}: from {old} to {new}."


def country_codes(cur, n: int, rnd: random.Random) -> str:
    """Level 5 incident: a new sign-up form saves two-letter country codes ("MT") instead of names ("Malta")."""
    cur.execute("SELECT max(player_id), greatest(max(registered_at), now()) FROM players")
    max_id, base = cur.fetchone()
    if max_id is None:
        raise SystemExit("Your database needs players first (task 1.3).")
    cur.execute("""SELECT identity_generation FROM information_schema.columns
                   WHERE table_schema = 'public' AND table_name = 'players' AND column_name = 'player_id'""")
    row = cur.fetchone()
    over = " OVERRIDING SYSTEM VALUE" if row and row[0] == "ALWAYS" else ""
    codes = ["MT", "MT", "EE", "FI", "IE", "DE", "SE", "ES", "BR"]
    rows = [(max_id + i, f"newplayer{max_id + i}", f"newplayer{max_id + i}@example.com", rnd.choice(codes),
             rnd.choice(["organic", "affiliate", "social_ads", "referral"]), i) for i in range(1, n + 1)]
    cur.executemany(f"""INSERT INTO players (player_id, username, email, country, signup_channel, registered_at, updated_at)
                        {over} VALUES (%s, %s, %s, %s, %s,
                                %s::timestamptz + make_interval(secs => %s * 60), %s::timestamptz + make_interval(secs => %s * 60))""",
                    [(pid, u, e, c, ch, base, i, base, i) for pid, u, e, c, ch, i in rows])
    return (f"{n} new players signed up with the new form. Their country is a two-letter code (like MT), "
            "not a name (like Malta).")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--new", type=int, default=300, help="new bets to place")
    ap.add_argument("--settle", type=int, default=400, help="open bets to settle")
    ap.add_argument("--backdated", action="store_true", help="Level 3 incident: settle bets with old timestamps")
    ap.add_argument("--moves", action="store_true", help="Level 5: 150 players move to another country")
    ap.add_argument("--country-codes", action="store_true", help="Level 5 incident: new players saved with country codes")
    ap.add_argument("--jackpots", action="store_true", help="Level 7: three open bets win 60 times the stake")
    ap.add_argument("--clock-bug", action="store_true", help="Level 7 incident: bets settled before they were placed")
    ap.add_argument("--seed", type=int, default=None)
    args = ap.parse_args()
    rnd = random.Random(args.seed)
    try:
        conn = _connect()
    except Exception as exc:  # noqa: BLE001
        sys.exit(f"Could not connect to your database: {str(exc).splitlines()[0]}")
    try:
        with conn, conn.cursor() as cur:  # one transaction: all of it happens, or none of it
            if args.backdated:
                msg = backdated(cur, 120, rnd)
            elif args.moves:
                msg = moves(cur, 150, rnd)
            elif args.country_codes:
                msg = country_codes(cur, 40, rnd)
            elif args.jackpots:
                msg = jackpots(cur, 3, rnd)
            elif args.clock_bug:
                msg = clock_bug(cur, 25, rnd)
            else:
                msg = normal(cur, args.new, args.settle, rnd)
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001 - explain, don't dump a traceback on a learner
        first = str(exc).strip().splitlines()[0] if str(exc).strip() else exc.__class__.__name__
        sys.exit("Nothing was changed. Your database refused the app's activity:\n  " + first +
                 "\nThe tool expects the tables from Level 1 (bets with bet_id, player_id, game_id, stake, payout, status, "
                 "placed_at, settled_at, updated_at). Extra NOT NULL columns without a default will block it.")
    print("Playline app activity done. " + msg)


if __name__ == "__main__":
    main()
