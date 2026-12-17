"""Level 4 checks: The Data Warehouse. Advanced SQL and cheaper queries on the player's DuckDB warehouse."""
from __future__ import annotations

import re

from ..paths import ROOT
from . import sqlgrade
from .base import Report, rows, word_count
from .level1 import _db, _no_password_in_code
from .level3 import _wh

MART = ("marts", "daily_ggr")


# ---------------------------------------------------------------- the source side (replaced by a stand-in in tests)

def _pg_dims(conn) -> dict:
    return {
        "players": rows(conn, "SELECT count(*), count(DISTINCT player_id) FROM players")[0],
        "games": rows(conn, "SELECT count(*), count(DISTINCT game_id) FROM games")[0],
        "countries": dict(rows(conn, "SELECT country, count(*) FROM players GROUP BY 1")),
    }


def _pg_daily(conn) -> dict[str, tuple[int, float]]:
    return {d: (n, float(g)) for d, n, g in rows(conn, """
        SELECT to_char(settled_at, 'YYYY-MM-DD'), count(*), sum(stake - payout)
        FROM bets WHERE status IN ('won', 'lost') GROUP BY 1""")}


def _table_cols(con, schema: str, table: str) -> list[str]:
    return [r[0].lower() for r in con.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_schema = ? AND table_name = ?",
        [schema, table]).fetchall()]


# ---------------------------------------------------------------- 4.2 Players and games in the warehouse

def dims_loaded(ctx) -> Report:
    rep = Report()
    p = ROOT / "pipelines" / "ingest_dims.py"
    rep.check("Script at `pipelines/ingest_dims.py`", p.exists(), "" if p.exists() else "Create it there")
    _no_password_in_code(rep, "pipelines")
    conn = _db(rep)
    if not conn:
        return rep
    with conn:
        pg = _pg_dims(conn)
    con = _wh(rep)
    if not con:
        return rep
    with con:
        for table, key, cols in (("players", "player_id", ["player_id", "username", "country", "signup_channel", "registered_at"]),
                                 ("games", "game_id", ["game_id", "name", "category", "min_stake"])):
            have = _table_cols(con, "raw", table)
            if not rep.check(f"`raw.{table}` in the warehouse", bool(have), "" if have else f"Load {table} into raw.{table}"):
                continue
            missing = [c for c in cols if c not in have]
            rep.check(f"`raw.{table}` has the source's columns", not missing, "" if not missing else f"Missing: {', '.join(missing)}")
            n, uniq = con.execute(f"SELECT count(*), count(DISTINCT {key}) FROM raw.{table}").fetchall()[0]
            want = pg[table]
            rep.check(f"`raw.{table}` has every row, once", (n, uniq) == (want[0], want[0]),
                      f"{n:,} rows" if (n, uniq) == (want[0], want[0]) else
                      f"Warehouse: {n:,} rows ({n - uniq:,} duplicates), source: {want[0]:,}. A full reload replaces the table, it doesn't add to it.")
            if table == "players" and not missing:
                got = dict(con.execute("SELECT country, count(*) FROM raw.players GROUP BY 1").fetchall())
                rep.check("Players per country match the source", got == pg["countries"],
                          "" if got == pg["countries"] else "Some countries differ. Is the warehouse copy older than the source?")
    return rep


# ---------------------------------------------------------------- 4.3 / 4.4 advanced SQL

ROLLING_REF = """
WITH daily AS (
    SELECT settled_at::date AS d, sum(stake - payout) AS ggr
    FROM bets WHERE status IN ('won', 'lost') GROUP BY 1
),
w AS (
    SELECT d, ggr, avg(ggr) OVER (ORDER BY d RANGE BETWEEN INTERVAL '6 days' PRECEDING AND CURRENT ROW) AS avg7
    FROM daily
)
SELECT to_char(d, 'YYYY-MM-DD') AS day, round(ggr, 2) AS ggr, round(avg7, 2) AS ggr_7d_avg
FROM w
WHERE d > (SELECT max(d) FROM daily) - 30
ORDER BY d
"""

COHORT_REF = """
WITH p AS (SELECT player_id, date_trunc('month', registered_at) AS c FROM players),
b AS (SELECT DISTINCT player_id, date_trunc('month', placed_at) AS m FROM bets),
last AS (SELECT max(m) AS lm FROM b),
sizes AS (SELECT c, count(*) AS n FROM p GROUP BY c)
SELECT to_char(s.c, 'YYYY-MM') AS cohort, s.n AS players,
       round(100.0 * count(DISTINCT b.player_id) FILTER (WHERE b.m = s.c + interval '1 month') / s.n, 2) AS month_1_pct,
       round(100.0 * count(DISTINCT b.player_id) FILTER (WHERE b.m = s.c + interval '2 months') / s.n, 2) AS month_2_pct,
       round(100.0 * count(DISTINCT b.player_id) FILTER (WHERE b.m = s.c + interval '3 months') / s.n, 2) AS month_3_pct
FROM sizes s
JOIN p ON p.c = s.c
LEFT JOIN b ON b.player_id = p.player_id
CROSS JOIN last
WHERE s.c + interval '3 months' <= last.lm
GROUP BY s.c, s.n
ORDER BY s.c
"""


def rolling_ggr(ctx) -> Report:
    return sqlgrade.grade_warehouse("sql/4.3_rolling.sql", ROLLING_REF, ["day", "ggr", "ggr_7d_avg"], ordered=True, key="day")


def cohorts(ctx) -> Report:
    return sqlgrade.grade_warehouse("sql/4.4_cohorts.sql", COHORT_REF,
                                    ["cohort", "players", "month_1_pct", "month_2_pct", "month_3_pct"], ordered=True, key="cohort")


# ---------------------------------------------------------------- 4.B Incident: the expensive dashboard

def _mart(rep: Report, con) -> dict[str, tuple[int, float]] | None:
    cols = _table_cols(con, *MART)
    if not rep.check("A table `marts.daily_ggr` in the warehouse", bool(cols),
                     "" if cols else "Create the schema `marts` and build the table from raw.bets"):
        return None
    missing = [c for c in ("day", "settled_bets", "ggr") if c not in cols]
    if not rep.check("It has the columns day, settled_bets and ggr", not missing, "" if not missing else f"Missing: {', '.join(missing)}"):
        return None
    got = con.execute("SELECT CAST(day AS VARCHAR), settled_bets, ggr FROM marts.daily_ggr").fetchall()
    return {str(d)[:10]: (int(n or 0), float(g or 0)) for d, n, g in got}


def _compare_mart(rep: Report, mart: dict, pg: dict, label: str) -> bool:
    diff = [d for d in sorted(set(mart) | set(pg))
            if d not in mart or d not in pg or mart[d][0] != pg[d][0] or abs(mart[d][1] - pg[d][1]) > 0.011]
    newest_mart, newest_pg = (max(mart) if mart else None), (max(pg) if pg else None)
    detail = (f"{len(pg)} days, newest {newest_pg}" if not diff else
              (f"The mart ends on {newest_mart}, the source on {newest_pg}: rebuild it after every load."
               if newest_mart != newest_pg else f"{len(diff)} days differ, e.g. {diff[0]}"))
    return rep.check(label, not diff, detail)


def mart_built(ctx) -> Report:
    rep = Report()
    p = ROOT / "pipelines" / "build_marts.py"
    rep.check("Script at `pipelines/build_marts.py`", p.exists(), "" if p.exists() else "Create it there")
    conn = _db(rep)
    if not conn:
        return rep
    with conn:
        pg = _pg_daily(conn)
    con = _wh(rep)
    if not con:
        return rep
    with con:
        mart = _mart(rep, con)
    if mart is not None and _compare_mart(rep, mart, pg, "One row per day, same numbers as the source"):
        rep.extra["mark"] = {"days": len(pg), "settled": sum(v[0] for v in pg.values())}
    return rep


def _plan_tables(con, sql: str) -> set[str]:
    """Which tables a query scans, from DuckDB's own query plan."""
    statements = [s for s in sql.split(";") if s.strip()]
    plan = "\n".join(r[-1] for r in con.execute("EXPLAIN " + statements[-1]).fetchall())
    return {m.lower() for m in re.findall(r"(?:Table|Table Name)\s*:\s*([A-Za-z_][\w.]*)", plan)} | \
           ({"bets"} if re.search(r"\bbets\b", plan) else set())


def dashboard_on_mart(ctx) -> Report:
    rep = sqlgrade.grade_warehouse("sql/4.B_dashboard.sql", ROLLING_REF, ["day", "ggr", "ggr_7d_avg"], ordered=True, key="day")
    path = ROOT / "sql" / "4.B_dashboard.sql"
    if not path.exists():
        rep.extra["no_harm"] = True
        return rep
    try:
        con = sqlgrade.open_warehouse()
    except (ImportError, RuntimeError) as exc:
        rep.fail("Open your warehouse", str(exc))
        rep.extra["no_harm"] = True
        return rep
    try:
        tables = _plan_tables(con, path.read_text(encoding="utf-8-sig"))
    except Exception as exc:  # noqa: BLE001
        rep.fail("Read the query plan", sqlgrade._first_line(exc))
        return rep
    finally:
        con.close()
    cheap = "bets" not in {t.split(".")[-1] for t in tables} and any("daily_ggr" in t for t in tables)
    rep.check("The dashboard reads the small mart, not raw.bets", cheap,
              f"Scans: {', '.join(sorted(tables))}" if cheap else
              f"The plan scans: {', '.join(sorted(tables)) or 'nothing'}. Read marts.daily_ggr instead of raw.bets.")
    return rep


def mart_fresh(ctx) -> Report:
    rep = Report()
    mark = ctx.get("mark")
    if not rep.check("Step 1 is done", bool(mark), "" if mark else "Finish step 1 first"):
        rep.extra["no_harm"] = True
        return rep
    conn = _db(rep)
    if not conn:
        return rep
    with conn:
        pg = _pg_daily(conn)
    settled = sum(v[0] for v in pg.values())
    newer = settled > mark.get("settled", settled)
    if not rep.check("The app has settled new bets since step 1", newer,
                     f"{settled - mark.get('settled', 0):,} new settlements" if newer else
                     "Run `python -m datashift.tools.app_activity`, then your incremental load"):
        rep.extra["no_harm"] = True
        return rep
    con = _wh(rep)
    if not con:
        return rep
    with con:
        mart = _mart(rep, con)
    if mart is not None:
        _compare_mart(rep, mart, pg, "The mart includes the new day, with the same numbers as the source")
    n = word_count(ROOT / "notes" / "4.B-dashboard.md")
    rep.check("Notes in `notes/4.B-dashboard.md`", n >= 30,
              f"{n} words" if n >= 30 else f"{n} words so far. Explain why the new dashboard is cheaper, and what keeps the mart fresh (30+ words).")
    return rep
