"""What's in the player's own database in Level 1, for the pictures in the guides of 1.3 and 1.5. It only reads.

1.3 has one table: how many players each country has, how they came, and when. 1.5 has four: the map with their foreign keys, one bet with its player
and its game, and what Playline keeps after 10 bets, after 100, and after all of them.
"""
from __future__ import annotations

from .checks.base import DatabaseError, connect, rows
from .sees import Off, _counts

# The columns that the pictures need. The player may have more of them.
NEEDS = {
    "players": ("player_id", "username", "country", "signup_channel", "registered_at"),
    "games": ("game_id", "name", "category", "min_stake"),
    "bets": ("bet_id", "player_id", "game_id", "stake", "payout", "status", "placed_at"),
    "transactions": ("transaction_id", "player_id"),
}
VIEWS = {"players": ("players",), "bets": ("players", "bets", "games", "transactions")}
MOST = 10               # countries or channels in the picture. The others would only be thin lines
AFTER = (10, 100, 1000, 10_000)
EVEN = 1.5              # the biggest country is less than this many times the smallest one: nobody would call that uneven


class NotYet(Exception):
    """Something is missing, and the sentence says what."""


def _look(view: str, read) -> dict:
    """Open the database, see that the tables are there, and read. `error` says what's wrong, in a sentence for the player."""
    tables = VIEWS[view]
    try:
        counts, _ = _counts(*tables)
        if gone := next((t for t in tables if counts[t] is None), None):
            raise NotYet(f"The table `{gone}` isn't in your database yet. Run your script first.")
        if empty := next((t for t in tables if not counts[t]), None):
            raise NotYet(f"The table `{empty}` is there, but it's empty. Run your script first.")
        with connect() as conn:
            have = _columns(conn, tables)
            for t in tables:
                if missing := next((c for c in NEEDS[t] if c not in have[t]), None):
                    raise NotYet(f"The table `{t}` has no column `{missing}`. Compare it with the table at the top of this page.")
            return read(conn, counts, have)
    except (Off, NotYet) as exc:
        return {"error": str(exc)}
    except DatabaseError:
        return {"error": "Your database is off. The lights above the guide say how to start it."}
    except Exception as exc:  # noqa: BLE001 - a picture must never stop the page
        return {"error": f"The game can't read your tables: {(str(exc).strip() or type(exc).__name__).splitlines()[0]}"}


def _columns(conn, tables) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {t: [] for t in tables}
    for t, name in rows(conn, """
            SELECT c.relname, a.attname FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid
            WHERE c.relnamespace = 'public'::regnamespace AND c.relkind = 'r' AND c.relname = ANY(%s) AND a.attnum > 0 AND NOT a.attisdropped
            ORDER BY c.relname, a.attnum""", (list(tables),)):
        out[t].append(name)
    return out


# ---------------------------------------------------------------- 1.3: the players

def _bars(conn, column: str) -> list[dict]:
    return [{"name": str(name), "n": n} for name, n in rows(conn, f"SELECT {column}, count(*) FROM players GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT {MOST}")]


def _months(conn) -> list[dict]:
    """Every month from the first sign-up to the last one, also a month without any."""
    return [{"name": name, "n": n} for name, n in rows(conn, """
        SELECT to_char(m, 'YYYY-MM'), count(p.player_id)
        FROM (SELECT generate_series(date_trunc('month', min(registered_at)), max(registered_at), interval '1 month') AS m FROM players) AS months
        LEFT JOIN players p ON p.registered_at >= m AND p.registered_at < m + interval '1 month'
        GROUP BY m ORDER BY m""")]


def _countries(found: list[dict]) -> str:
    if len(found) < 2:
        return f"All players are from {found[0]['name']}."
    first, last = found[0], found[-1]
    if first["n"] < EVEN * last["n"]:
        return "All countries are about the same size. Real markets never are: look at your `WEIGHTS`."
    return f"The biggest country is {first['name']} with {first['n']:,}, and the smallest one is {last['name']} with {last['n']:,}."


def _players(conn, counts, have) -> dict:
    countries = _bars(conn, "country")
    return {"rows": counts["players"], "countries": countries, "says": _countries(countries), "channels": _bars(conn, "signup_channel"), "months": _months(conn)}


# ---------------------------------------------------------------- 1.5: the bets

def _map(conn, counts, have) -> list[dict]:
    """The four tables with their primary and foreign keys, in the order of the picture."""
    keys, to = {}, {}
    for t, kind, cols, target in rows(conn, """
            SELECT c.relname, k.contype::text, ARRAY(SELECT a.attname::text FROM pg_attribute a WHERE a.attrelid = c.oid AND a.attnum = ANY(k.conkey)), t.relname
            FROM pg_constraint k JOIN pg_class c ON c.oid = k.conrelid LEFT JOIN pg_class t ON t.oid = k.confrelid
            WHERE c.relnamespace = 'public'::regnamespace AND c.relname = ANY(%s) AND k.contype IN ('p', 'f')""", (list(have),)):
        if kind == "p":
            keys[t] = cols
        elif len(cols) == 1:
            to[t, cols[0]] = target
    return [{"name": t, "app": False, "rows": counts[t], "columns": [{"name": c, "key": c in keys.get(t, ()), "to": to.get((t, c)), "copy": False} for c in have[t]]} for t in VIEWS["bets"]]


def _kept(conn) -> list[dict]:
    """What Playline keeps of 100 euros, after the first bets and after all of them. Only won and lost bets count, like in the query of the guide."""
    parts = "".join(f", sum(stake) FILTER (WHERE n <= {n}), sum(payout) FILTER (WHERE n <= {n})" for n in AFTER)
    total, stake, payout, *some = rows(conn, f"""
        SELECT count(*), sum(stake), sum(payout){parts}
        FROM (SELECT row_number() OVER (ORDER BY bet_id) AS n, stake, payout FROM bets WHERE status IN ('won', 'lost')) AS done""")[0]
    out = [{"bets": n, "pct": _pct(some[2 * i], some[2 * i + 1])} for i, n in enumerate(AFTER) if n < total]
    return [*out, {"bets": total, "pct": _pct(stake, payout)}] if total else []


def _pct(stake, payout) -> float:
    return round(float(100 * (stake - payout) / stake), 1)


def _bets(conn, counts, have) -> dict:
    return {"tables": _map(conn, counts, have), "kept": _kept(conn)}


def picture(view: str) -> dict:
    return _look(view, {"players": _players, "bets": _bets}[view])


# ---------------------------------------------------------------- one row, chosen by chance

def _day(moment) -> str:
    return f"{moment.day} {moment:%B %Y}"


def _story(bet: dict, player: dict, game: dict) -> str:
    start = f"{player['username']} from {player['country']} put €{bet['stake']:.2f} on {game['name']}"
    if bet["status"] == "won":
        won = bet["payout"] - bet["stake"]
        return f"{start}, and won. €{bet['payout']:.2f} went back, so Playline lost €{won:.2f} here." if won > 0 else f"{start}, and won."
    if bet["status"] == "lost":
        return f"{start}, and lost. Playline keeps the €{bet['stake']:.2f}."
    if bet["status"] == "open":
        return f"{start}. Nobody knows the result yet, so `payout` is still 0."
    return f"{start}, but the bet was cancelled. The stake goes back."


def _shown(value) -> str:
    return f"{value:%Y-%m-%d %H:%M}" if hasattr(value, "hour") else str(value)


def _one_player(conn, counts, have) -> dict:
    names = NEEDS["players"]
    row = dict(zip(names, rows(conn, f"SELECT {', '.join(names)} FROM players ORDER BY random() LIMIT 1")[0]))
    return {"says": f"{row['username']} is from {row['country']}, and signed up on {_day(row['registered_at'])}.", "player": [[c, _shown(row[c])] for c in names]}


def _one_bet(conn, counts, have) -> dict:
    """The number of a bet comes first, so Postgres doesn't have to sort 100,000 of them. A LEFT JOIN, because without foreign keys there may be nobody."""
    cards = {"bet": ("bets", "b", NEEDS["bets"]), "player": ("players", "p", ("player_id", "username", "country")), "game": ("games", "g", ("game_id", "name", "category"))}
    wanted = [f"{short}.{c}" for _, short, cols in cards.values() for c in cols]
    values = iter(rows(conn, f"""
        SELECT {', '.join(wanted)}
        FROM (SELECT * FROM bets OFFSET floor(random() * %s)::int LIMIT 1) AS b
        LEFT JOIN players p ON p.player_id = b.player_id LEFT JOIN games g ON g.game_id = b.game_id""", (counts["bets"],))[0])
    found = {name: {c: next(values) for c in cols} for name, (_, _, cols) in cards.items()}
    if lost := next((n for n in ("player", "game") if found[n][n + "_id"] is None), None):
        raise NotYet(f"Bet {found['bet']['bet_id']} points to a {lost} {'who' if lost == 'player' else 'that'} doesn't exist. Is the foreign key missing?")
    return {"says": _story(**found), **{name: [[c, _shown(v)] for c, v in card.items()] for name, card in found.items()}}


def one(view: str) -> dict:
    return _look(view, {"players": _one_player, "bets": _one_bet}[view])
