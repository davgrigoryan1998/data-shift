"""Level 1 checks: The First Database. Playline's source system in Postgres."""
from __future__ import annotations

import re

from ..paths import ROOT
from . import sqlgrade
from .base import (DatabaseError, NotReady, Report, check_table, connect, find_native_postgres, foreign_keys, has_unique,
                   primary_key, read_env, rows, run, scalar)

COUNTRIES = {"Malta", "Estonia", "Finland", "Ireland", "Germany", "Sweden", "Spain", "Brazil"}


def _db(rep: Report):
    try:
        return connect()
    except DatabaseError as exc:
        rep.fail("Connect to the database", str(exc))
        rep.extra["no_harm"] = True  # a stopped database isn't a mistake: incidents don't take trust for it
        return None


# ---------------------------------------------------------------- 1.2 Set up the database

def setup_database(ctx) -> Report:
    rep = Report()
    compose = next((ROOT / n for n in ("docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml")
                    if (ROOT / n).exists()), None)
    native = None if compose else find_native_postgres()
    if compose:
        rep.check("Compose file in the project folder", True, compose.name)
        text = compose.read_text(encoding="utf-8", errors="replace")
        rep.check("It runs a postgres image", bool(re.search(r"image:\s*['\"]?postgres", text)),
                  "" if re.search(r"image:\s*['\"]?postgres", text) else "Add `image: postgres:16` to your service")
        rep.check("Data is saved in a volume", "/var/lib/postgresql/data" in text,
                  "" if "/var/lib/postgresql/data" in text else
                  "Mount a named volume at /var/lib/postgresql/data. Without it, your data is deleted with the container.")
    elif native:
        rep.check("PostgreSQL installed on this computer (Plan B, no Docker)", True,
                  f"{native}. No compose file needed on this path.")
    else:
        rep.fail("Compose file in the project folder",
                 "Create docker-compose.yml next to README.md. Without Docker, install PostgreSQL for Windows (task 0.2, Plan B).")

    env = read_env()
    if native:
        db = env.get("POSTGRES_DB", "")
        own = bool(db) and db.lower() not in {"postgres", "template0", "template1"}
        rep.check("Playline has its own database", own, db if own else
                  "Don't use the built-in 'postgres' database. Create one in DBeaver (`CREATE DATABASE playline;`) "
                  "and set POSTGRES_DB=playline in .env.")
    need = ["POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB"]
    missing = [k for k in need if not env.get(k)]
    rep.check("`.env` has the database settings", (ROOT / ".env").exists() and not missing,
              "Create .env in the project folder" if not (ROOT / ".env").exists() else
              (f"Missing or empty: {', '.join(missing)}" if missing else ", ".join(need)))
    pw = env.get("POSTGRES_PASSWORD", "")
    weak = {"postgres", "password", "admin", "123456", "12345678", "root", "secret", "qwerty",
            "change-me-to-something-long", "playline"}
    strong = len(pw) >= 8 and pw.lower() not in weak
    rep.check("The password is strong enough", strong,
              "" if strong else
              ("Change the example password from the task to your own" if pw.lower() == "change-me-to-something-long" else
               "Use at least 8 characters, and nothing like 'postgres' or 'password'"))

    code, _ = run(["git", "-C", str(ROOT), "check-ignore", "-q", ".env"])
    rep.check("Git ignores `.env`", code == 0, "" if code == 0 else "Add a line `.env` to .gitignore")
    code, _ = run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", ".env"])
    rep.check("`.env` isn't tracked by Git", code != 0, "" if code != 0 else
              "Git is tracking it! Run `git rm --cached .env`, commit, and change the password")

    conn = _db(rep)
    if conn:
        with conn:
            version = scalar(conn, "SHOW server_version")
        rep.check("Connect to the database", True, f"Connected. PostgreSQL {version}")

    return rep


# ---------------------------------------------------------------- 1.3 The first players

PLAYER_COLS = {"player_id": "int", "username": "text", "email": "text", "country": "text",
               "signup_channel": "text", "registered_at": "ts", "updated_at": "ts"}


def _no_password_in_code(rep: Report, folder: str = "generator") -> None:
    pw = read_env().get("POSTGRES_PASSWORD", "")
    files = list((ROOT / folder).glob("**/*.py"))
    leaked = [f.relative_to(ROOT).as_posix() for f in files
              if len(pw) >= 4 and pw in f.read_text(encoding="utf-8", errors="replace")]
    rep.check(f"No password written in the code in `{folder}/`", not leaked,
              f"The database password is in {', '.join(leaked)}. Read it from .env instead." if leaked else "")


def first_players(ctx) -> Report:
    rep = Report()
    gen = ROOT / "generator" / "generate.py"
    rep.check("Generator at `generator/generate.py`", gen.exists(), "" if gen.exists() else "Create the script there")
    _no_password_in_code(rep)
    conn = _db(rep)
    if not conn:
        return rep
    with conn:
        if not check_table(rep, conn, "players", PLAYER_COLS):
            return rep
        pk = primary_key(conn, "players") == ["player_id"]
        rep.check("`player_id` is the primary key", pk, "" if pk else "Add PRIMARY KEY to player_id")
        n = scalar(conn, "SELECT count(*) FROM players")
        rep.check("At least 1,000 players", n >= 1000, f"{n:,} players")
        for col in ("username", "email"):
            dup = scalar(conn, f"SELECT count(*) - count(DISTINCT {col}) FROM players")
            uq = has_unique(conn, "players", col)
            rep.check(f"Every {col} is unique, and the database enforces it", uq and dup == 0,
                      f"{dup} duplicates" if dup else ("" if uq else f"Add a UNIQUE constraint on {col}"))
        nulls = scalar(conn, "SELECT count(*) FROM players WHERE username IS NULL OR country IS NULL OR signup_channel IS NULL")
        rep.check("No empty usernames, countries or channels", nulls == 0, f"{nulls} rows with NULLs" if nulls else "")

        by_country = dict(rows(conn, "SELECT country, count(*) FROM players GROUP BY country"))
        bad = sorted(str(c) for c in by_country if c not in COUNTRIES)
        rep.check("Only Playline's eight countries", not bad and len(by_country) >= 6,
                  f"Unknown countries: {', '.join(bad[:5])}" if bad else f"{len(by_country)} countries used (need at least 6)")
        if by_country:
            ratio = max(by_country.values()) / max(1, min(by_country.values()))
            rep.check("Countries have different sizes", ratio >= 1.3,
                      f"The biggest country has {ratio:.1f}x more players than the smallest" if ratio >= 1.3 else
                      "Real markets are uneven. Make the biggest country at least 1.3x the smallest.")
        channels = scalar(conn, "SELECT count(DISTINCT signup_channel) FROM players")
        rep.check("At least 3 sign-up channels", channels >= 3, f"{channels} channels")

        future, span = rows(conn, """
            SELECT count(*) FILTER (WHERE registered_at > now()),
                   extract(day FROM max(registered_at) - min(registered_at))
            FROM players""")[0]
        rep.check("Sign-ups spread over a year or more, none in the future", future == 0 and (span or 0) >= 365,
                  f"{future} in the future" if future else f"Spread over {int(span or 0)} days")
        bad_upd = scalar(conn, "SELECT count(*) FROM players WHERE updated_at IS NULL OR updated_at < registered_at")
        rep.check("`updated_at` is never before `registered_at`", bad_upd == 0, f"{bad_upd} rows break this" if bad_upd else "")
    return rep


# ---------------------------------------------------------------- 1.5 Games, bets and payments

def bets_and_payments(ctx) -> Report:
    rep = Report()
    conn = _db(rep)
    if not conn:
        return rep
    with conn:
        if check_table(rep, conn, "games", {"game_id": "int", "name": "text", "category": "text", "min_stake": "numeric"}):
            n = scalar(conn, "SELECT count(*) FROM games")
            cats = scalar(conn, "SELECT count(DISTINCT category) FROM games")
            uq = has_unique(conn, "games", "name")
            rep.check("At least 20 games in 3+ categories, each name unique", n >= 20 and cats >= 3 and uq,
                      f"{n} games, {cats} categories" + ("" if uq else "; add a UNIQUE constraint on name"))

        bets_ok = check_table(rep, conn, "bets", {
            "bet_id": "int", "player_id": "int", "game_id": "int", "stake": "numeric", "payout": "numeric",
            "status": "text", "placed_at": "ts", "settled_at": "ts", "updated_at": "ts"})
        tx_ok = check_table(rep, conn, "transactions", {
            "transaction_id": "int", "player_id": "int", "amount": "numeric", "type": "text", "created_at": "ts"})

        if bets_ok:
            fks = foreign_keys(conn, "bets")
            ok = fks.get("player_id") == "players" and fks.get("game_id") == "games"
            rep.check("Bets point to players and games with foreign keys", ok, f"Found: {fks or 'none'}")
            pk = primary_key(conn, "bets") == ["bet_id"]
            rep.check("`bet_id` is the primary key", pk, "" if pk else "Add PRIMARY KEY to bet_id")
            n = scalar(conn, "SELECT count(*) FROM bets")
            rep.check("At least 100,000 bets", n >= 100_000, f"{n:,} bets")
            if n:
                stats = dict(rows(conn, "SELECT status, count(*) FROM bets GROUP BY status"))
                bad = sorted(str(s) for s in stats if s not in {"won", "lost", "open", "cancelled"})
                rep.check("Status is won, lost, open or cancelled, and all four appear",
                          not bad and len(stats) == 4, f"Unexpected: {', '.join(bad)}" if bad else str(stats))
                settled = (stats.get("won", 0) + stats.get("lost", 0)) / n
                rep.check("60–95% of bets are settled (won or lost)", 0.6 <= settled <= 0.95, f"{settled:.0%} settled")
                bad_stake = scalar(conn, """SELECT count(*) FROM bets b JOIN games g ON g.game_id = b.game_id
                                            WHERE b.stake <= 0 OR b.stake < g.min_stake""")
                rep.check("Every stake is positive and at least the game's min_stake", bad_stake == 0,
                          f"{bad_stake} bets break this" if bad_stake else "")
                bad_pay = scalar(conn, """SELECT count(*) FROM bets WHERE payout < 0
                                          OR (status = 'won' AND payout <= stake)
                                          OR (status <> 'won' AND payout <> 0)""")
                rep.check("Payouts make sense: won bets pay more than the stake, all others pay 0", bad_pay == 0,
                          f"{bad_pay} bets break this" if bad_pay else "")
                bad_settle = scalar(conn, """SELECT count(*) FROM bets
                                             WHERE (status = 'open') <> (settled_at IS NULL)
                                                OR settled_at < placed_at""")
                rep.check("Only open bets have no `settled_at`, and nothing settles before it's placed", bad_settle == 0,
                          f"{bad_settle} bets break this" if bad_settle else "")
                bad_upd = scalar(conn, """SELECT count(*) FROM bets WHERE updated_at IS NULL OR updated_at < placed_at
                                          OR (settled_at IS NOT NULL AND updated_at < settled_at)""")
                rep.check("`updated_at` is the latest change: never before `placed_at` or `settled_at`", bad_upd == 0,
                          f"{bad_upd} bets break this" if bad_upd else "")
                span = scalar(conn, "SELECT extract(day FROM max(placed_at) - min(placed_at)) FROM bets") or 0
                rep.check("Bets cover at least 300 days", span >= 300, f"{int(span)} days")
                early = scalar(conn, """SELECT count(*) FROM bets b JOIN players p ON p.player_id = b.player_id
                                        WHERE b.placed_at < p.registered_at""")
                rep.check("No bet is placed before its player signed up", early == 0,
                          f"{early:,} bets are too early. Calculate `placed` from the player's `registered` (step 3)." if early else "")
                margin = scalar(conn, """SELECT (sum(stake) - sum(payout)) / nullif(sum(stake), 0)
                                         FROM bets WHERE status IN ('won', 'lost')""")
                m = float(margin or 0)
                rep.check("The house keeps 2–20% of settled stakes", 0.02 <= m <= 0.20,
                          f"House margin is {m:.1%}" + ("" if 0.02 <= m <= 0.20 else
                                                         ". Real operators keep a small share. Adjust your payouts."))

        if tx_ok:
            fks = foreign_keys(conn, "transactions")
            ok = fks.get("player_id") == "players"
            rep.check("Transactions point to players with a foreign key", ok, "" if ok else f"Found: {fks or 'none'}")
            n = scalar(conn, "SELECT count(*) FROM transactions")
            types = {r[0] for r in rows(conn, "SELECT DISTINCT type FROM transactions")}
            bad_amt = scalar(conn, "SELECT count(*) FROM transactions WHERE amount <= 0")
            rep.check("At least 1,000 transactions: deposit, withdrawal or bonus, all with positive amounts",
                      n >= 1000 and bool(types) and types <= {"deposit", "withdrawal", "bonus"} and bad_amt == 0,
                      f"{n:,} transactions, types: {', '.join(sorted(map(str, types))) or 'none'}"
                      + (f", {bad_amt} with amount ≤ 0" if bad_amt else ""))
            early = scalar(conn, """SELECT count(*) FROM transactions t JOIN players p ON p.player_id = t.player_id
                                    WHERE t.created_at < p.registered_at""")
            rep.check("No transaction happens before its player signed up", early == 0,
                      f"{early:,} are too early. Calculate `created_at` from the player's `registered` (step 4)." if early else "")
    return rep


# ---------------------------------------------------------------- 1.S1 to 1.S3: the SQL warm-up

def _answer(sql: str):
    """An answer function for a question: runs `sql` on the player's own database and returns its single number."""
    def ask() -> float:
        try:
            conn = connect()
        except DatabaseError as exc:
            raise NotReady(str(exc)) from exc
        with conn:
            try:
                value = scalar(conn, sql)
            except Exception as exc:  # noqa: BLE001 - usually a missing table
                raise NotReady("The game couldn't work out the answer from your tables. Do the checks of task 1.5 "
                               f"still pass? ({str(exc).splitlines()[0]})") from exc
        if value is None:
            raise NotReady("Your tables have no rows for this question yet. Run your generator first (task 1.5).")
        return float(value)
    ask.sql = sql
    return ask


players_from_sweden = _answer("SELECT count(*) FROM players WHERE country = 'Sweden'")
bets_of_20_or_more = _answer("SELECT count(*) FROM bets WHERE stake >= 20")
wins_over_50 = _answer("SELECT count(*) FROM bets WHERE status = 'won' AND payout > 50")
biggest_stake = _answer("SELECT max(stake) FROM bets")
bets_not_settled = _answer("SELECT count(*) FROM bets WHERE settled_at IS NULL")
average_cancelled_stake = _answer("SELECT round(avg(stake), 2) FROM bets WHERE status = 'cancelled'")
countries_over_100 = _answer("""SELECT count(*) FROM (SELECT country FROM players GROUP BY country
                                                     HAVING count(*) > 100) big""")
players_without_deposits = _answer("""SELECT count(*) FROM players p WHERE NOT EXISTS (
    SELECT 1 FROM transactions t WHERE t.player_id = p.player_id AND t.type = 'deposit')""")


def warmup_ready(ctx) -> Report:
    """1.S1 has no file to check, only the questions. This makes sure they were asked about real data."""
    rep = Report()
    conn = _db(rep)
    if not conn:
        return rep
    with conn:
        for table in ("players", "games", "bets"):
            try:
                n = scalar(conn, f"SELECT count(*) FROM {table}")
            except Exception:  # noqa: BLE001 - the table doesn't exist
                n = 0
            rep.check(f"`{table}` has data to ask about", n > 0,
                      f"{n:,} rows" if n else "Run your generator again: python generator/generate.py (task 1.5)")
    return rep


BETS_BY_STATUS_REF = """
SELECT status, count(*) AS bets, round(sum(stake), 2) AS total_stake
FROM bets
GROUP BY status
ORDER BY bets DESC
"""


def bets_by_status(ctx) -> Report:
    return sqlgrade.grade("sql/1.S2_bets_by_status.sql", BETS_BY_STATUS_REF, ["status", "bets", "total_stake"],
                          ordered=True, key="status")


DEPOSITS_REF = """
WITH d AS (
    SELECT transaction_id, player_id, amount FROM transactions WHERE type = 'deposit'
)
SELECT p.player_id, p.username,
       count(d.transaction_id) AS deposits,
       round(coalesce(sum(d.amount), 0), 2) AS total_deposited
FROM players p
LEFT JOIN d ON d.player_id = p.player_id
GROUP BY p.player_id, p.username
"""


def deposits_per_player(ctx) -> Report:
    return sqlgrade.grade("sql/1.S3_deposits_per_player.sql", DEPOSITS_REF,
                          ["player_id", "username", "deposits", "total_deposited"], key="player_id")


# ---------------------------------------------------------------- 1.7 / 1.8 SQL

GGR_REF = """
WITH cutoff AS (
    SELECT max(placed_at) - interval '30 days' AS since FROM bets
),
recent AS (
    SELECT b.bet_id, b.player_id, b.stake - b.payout AS ggr
    FROM bets b CROSS JOIN cutoff
    WHERE b.status IN ('won', 'lost') AND b.placed_at > cutoff.since
)
SELECT p.country,
       round(coalesce(sum(r.ggr), 0), 2) AS ggr,
       count(r.bet_id) AS bet_count
FROM players p
LEFT JOIN recent r ON r.player_id = p.player_id
GROUP BY p.country
ORDER BY ggr DESC
"""


def revenue_report(ctx) -> Report:
    return sqlgrade.grade("sql/1.7_ggr.sql", GGR_REF, ["country", "ggr", "bet_count"], ordered=True, key="country")


TOP_PLAYERS_REF = """
WITH totals AS (
    SELECT p.country, p.player_id, p.username, sum(b.stake) AS turnover
    FROM players p
    JOIN bets b ON b.player_id = p.player_id
    WHERE b.status IN ('won', 'lost')
    GROUP BY p.country, p.player_id, p.username
),
ranked AS (
    SELECT *,
           100 * turnover / sum(turnover) OVER (PARTITION BY country) AS share,
           row_number() OVER (PARTITION BY country ORDER BY turnover DESC, player_id) AS rank_in_country
    FROM totals
)
SELECT country, player_id, username, round(turnover, 2) AS turnover,
       round(share, 2) AS share_pct, rank_in_country
FROM ranked
WHERE rank_in_country <= 3
"""


highest_share = _answer(f"SELECT max(share_pct) FROM ({TOP_PLAYERS_REF}) top")


def top_players(ctx) -> Report:
    return sqlgrade.grade("sql/1.8_top_players.sql", TOP_PLAYERS_REF,
                          ["country", "player_id", "username", "turnover", "share_pct", "rank_in_country"],
                          key="player_id")


# ---------------------------------------------------------------- 1.B Incident: different data every run

FINGERPRINT = {
    "players": "SELECT count(*), md5(coalesce(string_agg(concat_ws('|', player_id, username, email, country, signup_channel, registered_at), E'\\n' ORDER BY player_id), '')) FROM players",
    "games": "SELECT count(*), md5(coalesce(string_agg(concat_ws('|', game_id, name, category, min_stake), E'\\n' ORDER BY game_id), '')) FROM games",
    "bets": "SELECT count(*), md5(coalesce(string_agg(concat_ws('|', bet_id, player_id, game_id, stake, payout, status, placed_at, settled_at), E'\\n' ORDER BY bet_id), '')) FROM bets",
}


def _fingerprint(conn) -> dict[str, list]:
    return {t: list(rows(conn, q)[0]) for t, q in FINGERPRINT.items()}


def snapshot(ctx) -> Report:
    rep = Report()
    gen = ROOT / "generator" / "generate.py"
    text = gen.read_text(encoding="utf-8", errors="replace") if gen.exists() else ""
    rep.check("The generator has a `--seed` option", "--seed" in text,
              "" if "--seed" in text else "Add argparse options --seed, --players and --bets to generator/generate.py")
    conn = _db(rep)
    if not conn:
        return rep
    with conn:
        try:
            fp = _fingerprint(conn)
        except Exception as exc:  # noqa: BLE001
            rep.fail("Read the tables", str(exc).splitlines()[0])
            return rep
    rep.check("At least 5,000 players", fp["players"][0] >= 5000, f"{fp['players'][0]:,}")
    rep.check("At least 100,000 bets", fp["bets"][0] >= 100_000, f"{fp['bets'][0]:,}")
    if rep.passed:
        rep.extra["mark"] = fp
        rep.check("Snapshot saved", True, "Fingerprint: " + ", ".join(f"{t} {v[1][:8]}" for t, v in fp.items()))
    return rep


def same_seed(ctx) -> Report:
    rep = Report()
    mark = ctx.get("mark")
    if not rep.check("A snapshot exists", bool(mark), "" if mark else "Finish step 1 first"):
        rep.extra["no_harm"] = True
        return rep
    conn = _db(rep)
    if not conn:
        return rep
    with conn:
        fp = _fingerprint(conn)
    for t in FINGERPRINT:
        before, now = mark[t], fp[t]
        if before[0] != now[0]:
            detail = f"{before[0]:,} rows before, {now[0]:,} now."
            if now[0] > before[0]:
                detail += " The script added rows instead of replacing them."
        elif before[1] != now[1]:
            detail = "Same number of rows, but different data. Something isn't controlled by the seed."
        else:
            detail = "Identical"
        rep.check(f"`{t}` is exactly the same", before == now, detail)
    return rep


def new_seed(ctx) -> Report:
    rep = Report()
    mark = ctx.get("mark")
    if not rep.check("A snapshot exists", bool(mark), "" if mark else "Finish step 1 first"):
        rep.extra["no_harm"] = True
        return rep
    conn = _db(rep)
    if not conn:
        return rep
    with conn:
        fp = _fingerprint(conn)
    for t in ("players", "bets"):
        changed = fp[t][1] != mark[t][1]
        rep.check(f"`{t}` changed with the new seed", changed,
                  "Different data" if changed else
                  "Same data as before. Did you use a different --seed, and does the script really use it?")
    return rep
