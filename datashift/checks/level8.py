"""Level 8 checks: Launch Day.

The role is checked with Postgres's own privilege functions, which only read. The marts and the page are compared
with the player's fact table, so they must agree with the warehouse as it is now.
"""
from __future__ import annotations

import datetime as dt
import html
import re

from ..paths import ROOT
from . import sqlgrade
from .base import Report, rows
from .level1 import _db
from .level3 import _wh
from .level5 import COUNTRIES, _depends, _manifest, _nodes, _project, _relation, _results, _tests
from .level7 import _build_ok, _by_id, _depends_on

ROLE_FILE = "sql/8.2_analyst_role.sql"
PAGE = ROOT / "data" / "reports" / "launch.html"
PAGE_DAYS = 14
PERSONAL = {"username", "email"}
SETTLED = "f.status IN ('won', 'lost')"
TIME_ZONES = {"Malta": "Europe/Malta", "Estonia": "Europe/Tallinn", "Finland": "Europe/Helsinki", "Ireland": "Europe/Dublin",
              "Germany": "Europe/Berlin", "Sweden": "Europe/Stockholm", "Spain": "Europe/Madrid", "Brazil": "America/Sao_Paulo"}


def _names(items) -> str:
    return ", ".join(sorted(items))


# ---------------------------------------------------------------- 8.2 Who may see what?

def analyst_role(ctx) -> Report:
    rep = Report()
    f = ROOT / ROLE_FILE
    kept = f.exists() and "grant" in f.read_text(encoding="utf-8-sig", errors="replace").lower()
    rep.check(f"The code for the role is in `{ROLE_FILE}`", kept,
              "" if kept else "Save your CREATE ROLE and GRANT lines in this file")
    conn = _db(rep)
    if not conn:
        return rep
    with conn:
        found = rows(conn, "SELECT rolsuper FROM pg_roles WHERE rolname = 'analyst'")
        if not rep.check("The role `analyst` exists", bool(found),
                         "" if found else "Run your file in DBeaver with Alt+X. It must be on the same database as your tables."):
            return rep
        if not rep.check("It isn't a superuser", not found[0][0],
                         "" if not found[0][0] else "A superuser may do everything. Run: ALTER ROLE analyst NOSUPERUSER;"):
            return rep
        cols = rows(conn, """SELECT table_name, column_name,
                                    has_column_privilege('analyst', format('%%I.%%I', table_schema, table_name), column_name, 'SELECT')
                             FROM information_schema.columns
                             WHERE table_schema = 'public' AND table_name IN ('bets', 'games', 'players', 'transactions')""")
        usage = rows(conn, "SELECT has_schema_privilege('analyst', 'public', 'USAGE')")[0][0]
        writes = {t for t, w in rows(conn, """
            SELECT tablename, has_table_privilege('analyst', format('%%I.%%I', schemaname, tablename), 'INSERT, UPDATE, DELETE, TRUNCATE')
                              OR has_any_column_privilege('analyst', format('%%I.%%I', schemaname, tablename), 'INSERT, UPDATE')
            FROM pg_tables WHERE schemaname = 'public'""") if w}
    can = {(t, c) for t, c, ok in cols if ok}
    every = {(t, c) for t, c, _ in cols}
    closed = {t for t, c in every - can if t in ("bets", "games")}
    rep.check("Analysts can read `bets` and `games`", usage and not closed,
              "" if usage and not closed else
              ("Add: GRANT USAGE ON SCHEMA public TO analyst;" if not usage else f"Not open: {_names(closed)}. Add GRANT SELECT for it."))
    need = {c for t, c in every if t == "players"} & {"player_id", "country", "signup_channel", "registered_at"}
    missing = {c for c in need if ("players", c) not in can}
    rep.check("They can read the useful columns of `players`", not missing,
              _names(need) if not missing else f"Not open: {_names(missing)}. Put them in the brackets of your GRANT for players.")
    leaked = {c for t, c in can if t == "players" and c in PERSONAL}
    rep.check("They can't see usernames or emails", not leaked,
              "username and email are locked" if not leaked else
              f"Open: {_names(leaked)}. First run REVOKE SELECT ON players FROM analyst; and then your GRANT with only the other columns.")
    money = any(t == "transactions" for t, _ in can)
    rep.check("They can't read `transactions`", not money,
              "" if not money else "Their work doesn't need it. Run: REVOKE SELECT ON transactions FROM analyst;")
    rep.check("They can't change anything", not writes,
              "read-only" if not writes else f"They can change {_names(writes)}. Give them only SELECT, and REVOKE the rest.")
    return rep


# ---------------------------------------------------------------- the marts of 8.3 and 8.B

def _fact(con, rep: Report) -> tuple[str, str] | None:
    fct, dim = _relation(con, "fct_bets"), _relation(con, "dim_players")
    if fct and dim:
        return fct, dim
    rep.fail("Your star schema is in the warehouse", "fct_bets or dim_players wasn't found. Run `dbt build`.")
    return None


def _mart_matches(rep: Report, con, name: str, day: str, zone: str) -> bool:
    """Compare a mart, row by row, with the same numbers calculated here from the player's fact table."""
    fact = _fact(con, rep)
    rel = _relation(con, name)
    if not fact or not rep.check(f"dbt built `{name}` in your warehouse", bool(rel), "" if rel else "Run `dbt build`"):
        return False
    have = {r[0].lower() for r in con.execute(f"SELECT column_name FROM (DESCRIBE {rel})").fetchall()}
    want = [day, "country", "settled_bets", "turnover", "ggr"]
    if not rep.check(f"Its columns are {', '.join(want)}", set(want) <= have,
                     "" if set(want) <= have else f"Missing: {', '.join(c for c in want if c not in have)}"):
        return False
    private = have & PERSONAL
    rep.check("It has no personal data", not private, "" if not private else f"Remove {_names(private)}")
    reference = f"""SELECT CAST(f.settled_at AT TIME ZONE {zone} AS DATE), p.country, count(*), sum(f.stake), sum(f.stake - f.payout)
                    FROM {fact[0]} f JOIN {fact[1]} p USING (player_id) WHERE {SETTLED} GROUP BY 1, 2"""
    def table(sql: str) -> list[tuple]:
        return sorted((str(d)[:10], str(c), int(n), float(t or 0), float(g or 0)) for d, c, n, t, g in con.execute(sql).fetchall())
    mine, ref = table(f"SELECT {', '.join(want)} FROM {rel}"), table(reference)
    keys, ref_keys = {r[:2] for r in mine}, {r[:2] for r in ref}
    one = rep.check("One row for each day and country", len(mine) == len(keys) and keys == ref_keys,
                    f"{len(mine):,} rows" if len(mine) == len(keys) and keys == ref_keys else
                    (f"Some days and countries are there more than once ({len(mine):,} rows, but only {len(keys):,} different ones). Group by day and country."
                     if len(mine) != len(keys) else
                     f"Expected {len(ref_keys):,} rows, found {len(keys):,}. Only won and lost bets, and the right time zone for the day?"))
    if not one:
        return False
    wrong = {n for a, b in zip(mine, ref) for i, n in enumerate(want) if i > 1 and abs(a[i] - b[i]) > 0.011}
    return rep.check("Its numbers match your fact table", not wrong,
                     "" if not wrong else f"Different: {', '.join(c for c in want if c in wrong)}. "
                                          "Only settled bets? Is the time zone right?")


def _test_passed(rep: Report, m: dict, r: dict, models: tuple[str, ...], label: str, advice: str) -> None:
    """A singular test that reads all of these models, and passed in the last build."""
    res = _by_id(r)
    tests = [t for t in _tests(m) if not t.get("test_metadata") and all(_depends_on(t, x) for x in models)]
    good = [t for t in tests if (res.get(t["unique_id"]) or {}).get("status") == "pass"]
    rep.check(label, bool(good), f"{good[0]['name']}: PASS" if good else
              (f"{tests[0]['name']} didn't pass in the last build. Run `dbt build`, and read its line." if tests else advice))


def daily_market(ctx) -> Report:
    rep = Report()
    if not _project(rep):
        return rep
    m = _manifest(rep)
    if not m:
        return rep
    if not rep.check("A model `mart_daily_market`", "mart_daily_market" in _nodes(m, "model"),
                     "" if "mart_daily_market" in _nodes(m, "model") else "Create dbt/models/marts/mart_daily_market.sql, then `dbt build`"):
        return rep
    r = _results(rep)
    if not r:
        return rep
    _build_ok(rep, r)
    _test_passed(rep, m, r, ("mart_daily_market", "fct_bets"), "A test compares its GGR with fct_bets",
                 "Create dbt/tests/daily_market_matches.sql (step 3), then `dbt build`")
    guarded = {(t.get("column_name") or "").lower() for t in _tests(m)
               if (t.get("test_metadata") or {}).get("name") == "not_null" and _depends_on(t, "mart_daily_market")}
    rep.check("`day` and `country` are tested with not_null", {"day", "country"} <= guarded,
              "" if {"day", "country"} <= guarded else "Add them to dbt/models/marts/_models.yml (step 3), then `dbt build`")
    con = _wh(rep)
    if con:
        with con:
            _mart_matches(rep, con, "mart_daily_market", "day", "'UTC'")
    return rep


# ---------------------------------------------------------------- 8.4 The launch page

def _shows(text: str, value: float) -> bool:
    """Is this amount on the page, rounded to a whole number up or down, with or without cents?"""
    near = {int(value // 1), int(value // 1) + 1}
    found = re.findall(r"-?€?\s?-?\d[\d,]*(?:\.\d+)?", text)
    for x in found:
        n = float(re.sub(r"[^\d.]", "", x)) * (-1 if "-" in x else 1)
        if n in near or abs(n - value) < 0.011:
            return True
    return False


def launch_page(ctx) -> Report:
    rep = Report()
    script = ROOT / "pipelines" / "launch_page.py"
    if not rep.check("Script at `pipelines/launch_page.py`", script.exists(), "" if script.exists() else "Create it there"):
        return rep
    uses = "mart_daily_market" in script.read_text(encoding="utf-8-sig", errors="replace")
    rep.check("It reads the mart, not the raw tables", uses, "" if uses else "Ask `mart_daily_market`. The logic stays in dbt.")
    if not rep.check("The page is at `data/reports/launch.html`", PAGE.exists(),
                     "" if PAGE.exists() else "Run `python pipelines/launch_page.py` in the project folder"):
        return rep
    source = PAGE.read_text(encoding="utf-8-sig", errors="replace")
    text = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(style|script)\b.*?</\1>", " ", source)))
    con = _wh(rep)
    if not con:
        return rep
    with con:
        rel = _relation(con, "mart_daily_market")
        newest = con.execute(f"SELECT max(day) FROM {rel}").fetchall()[0][0] if rel else None
        if not rep.check("`mart_daily_market` has data", newest is not None, "" if newest else "Finish task 8.3 first"):
            return rep
        last = newest - dt.timedelta(days=1)
        first = last - dt.timedelta(days=PAGE_DAYS - 1)
        markets = con.execute(f"SELECT country, sum(settled_bets), sum(turnover), sum(ggr) FROM {rel} WHERE day BETWEEN ? AND ? GROUP BY 1",
                              [first, last]).fetchall()
    dated = last.isoformat() in text
    rep.check("It says until when the data goes", dated,
              f"until {last}, the last full day" if dated else
              f"The last full day in your mart is {last}, and the page doesn't show this date. Run the script again."
              + (f" Is {newest} on the page? That day isn't over yet." if newest.isoformat() in text else ""))
    gone = [c for c, *_ in markets if c not in text]
    rep.check(f"All {len(markets)} markets are on the page", not gone, "" if not gone else f"Missing: {_names(gone)}")
    total = float(sum(g for *_, g in markets))
    turnover = float(sum(t for _, _, t, _ in markets))
    for name, value in (("GGR", total), ("turnover", turnover)):
        ok = _shows(text, value)
        rep.check(f"The total {name} matches your mart", ok, f"€{value:,.0f}" if ok else
                  f"For {first} to {last}, it should be €{value:,.0f}. Do both queries use the same 14 days?")
    wrong = [c for c, _, t, g in markets if c in text and not (_shows(text, float(t)) and _shows(text, float(g)))]
    rep.check("Every market has its own numbers", not wrong, "" if not wrong else f"Check the turnover and GGR of {_names(wrong)}")
    private = re.search(r"[\w.+-]+@[\w-]+\.\w+", text)
    rep.check("There are no email addresses on it", not private, "" if not private else "The page goes to the whole company. Take them out.")
    return rep


# ---------------------------------------------------------------- 8.B Incident: two numbers for one night

def _brazil(con, fact: tuple[str, str]) -> tuple[int, int]:
    return con.execute(f"""
        SELECT count(*), count(*) FILTER (WHERE CAST(f.settled_at AT TIME ZONE 'UTC' AS DATE)
                                             <> CAST(f.settled_at AT TIME ZONE 'America/Sao_Paulo' AS DATE))
        FROM {fact[0]} f JOIN {fact[1]} p USING (player_id) WHERE p.country = 'Brazil' AND {SETTLED}""").fetchall()[0]


def incident_prove(ctx) -> Report:
    """Step 1: how many of Brazil's bets have another day in São Paulo than in UTC?"""
    rep = Report()
    rep.extra["no_harm"] = True
    sql = sqlgrade._load(rep, "sql/8.B_brazil_days.sql")
    con = _wh(rep) if sql else None
    if not con:
        return rep
    with con:
        fact = _fact(con, rep)
        if not fact:
            return rep
        bets, other = _brazil(con, fact)
        try:
            cols, got = sqlgrade._run_duck(con, sql)
        except Exception as exc:  # noqa: BLE001 - whatever is wrong with the player's query
            rep.fail("Your query runs in the warehouse", sqlgrade._first_line(exc), sqlgrade.explain(sql, exc, sqlgrade.tables_of(con)))
            return rep
    if not rep.check("It returns one row with `bets` and `other_day`", len(got) == 1 and {"bets", "other_day"} <= set(cols),
                     "" if len(got) == 1 and {"bets", "other_day"} <= set(cols) else f"Found {len(got)} rows with: {', '.join(cols)}"):
        return rep
    mine = dict(zip(cols, got[0]))
    rep.check("`bets` counts Brazil's settled bets", mine["bets"] == bets,
              f"{bets:,}" if mine["bets"] == bets else "Only players from Brazil, and only the status won or lost?")
    ok = rep.check("`other_day` counts the bets with two different days", mine["other_day"] == other,
                   f"{other:,}: about one in {round(bets / other)}" if other and mine["other_day"] == other else
                   "" if mine["other_day"] == other else "Compare the date in 'UTC' with the date in 'America/Sao_Paulo'")
    if ok and rep.passed:
        rep.extra["mark"] = {"other_day": other}
    return rep


def incident_local_days(ctx) -> Report:
    """Step 2: a second mart with each market's own day, from a seed of time zones, and nothing lost."""
    rep = Report()
    if not ctx.get("mark"):
        rep.fail("Step 1 is done", "Finish step 1 first")
        rep.extra["no_harm"] = True
        return rep
    if not _project(rep):
        return rep
    m = _manifest(rep)
    if not m:
        return rep
    models = _nodes(m, "model")
    has_seed = "market_timezones" in _nodes(m, "seed")
    rep.check("A seed `market_timezones`", has_seed, "" if has_seed else "Create dbt/seeds/market_timezones.csv, then `dbt build`")
    if not rep.check("A model `mart_market_day`", "mart_market_day" in models,
                     "" if "mart_market_day" in models else "Create dbt/models/marts/mart_market_day.sql, then `dbt build`"):
        return rep
    joined = any(d.endswith(".market_timezones") for d in _depends(m, models["mart_market_day"], "seed."))
    rep.check("The model takes the time zones from the seed", joined,
              "" if joined else "Join `{{ ref('market_timezones') }}` on the country")
    kept = "mart_daily_market" in models
    rep.check("Finance still has its table with UTC days", kept, "" if kept else "Keep mart_daily_market.sql. Finance uses it.")
    r = _results(rep)
    if not r:
        return rep
    _build_ok(rep, r)
    _test_passed(rep, m, r, ("mart_market_day", "mart_daily_market"), "A test proves that both marts have the same totals",
                 "Create dbt/tests/market_days_match.sql, then `dbt build`")
    con = _wh(rep)
    if con:
        with con:
            zones = " ".join(f"WHEN '{c}' THEN '{z}'" for c, z in TIME_ZONES.items())
            _mart_matches(rep, con, "mart_market_day", "market_day", f"(CASE p.country {zones} END)")
    return rep


assert set(TIME_ZONES) == COUNTRIES
