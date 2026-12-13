"""Level 3 checks: Moving Data. Bets flow from the app's Postgres into a DuckDB warehouse (data/warehouse.duckdb).

The warehouse is opened read-only, and the database is only read, as always. The only thing that changes the
source is the player running `python -m datashift.tools.app_activity` themselves.
"""
from __future__ import annotations

import datetime as dt
import json

from ..paths import ROOT
from . import sqlgrade
from .base import Report, rows, word_count
from .level1 import _db, _no_password_in_code

BET_COLS = ["bet_id", "player_id", "game_id", "stake", "payout", "status", "placed_at", "settled_at", "updated_at"]
LOAD_COLS = ["batch_id", "mode", "rows_loaded", "watermark", "loaded_at"]
RECONCILE = ROOT / "data" / "state" / "reconcile.json"
ACTIVITY = "python -m datashift.tools.app_activity"


# ---------------------------------------------------------------- both sides

def _pg_snapshot(conn) -> dict:
    n, uniq, stake, payout, max_upd = rows(conn, """
        SELECT count(*), count(DISTINCT bet_id), coalesce(sum(stake), 0), coalesce(sum(payout), 0), max(updated_at)
        FROM bets""")[0]
    status = dict(rows(conn, "SELECT status, count(*) FROM bets GROUP BY status"))
    return {"count": n, "unique": uniq, "stake": float(stake), "payout": float(payout), "status": status, "max_updated": max_upd}


def _pg_statuses(conn) -> dict[int, str]:
    return dict(rows(conn, "SELECT bet_id, status FROM bets"))


def _wh(rep: Report):
    try:
        return sqlgrade.open_warehouse()
    except ImportError:
        rep.fail("DuckDB is installed", "Run: python -m pip install -r requirements.txt")
    except RuntimeError as exc:
        rep.fail("Open your warehouse", str(exc))
        rep.extra["no_harm"] = True
    return None


def _wh_columns(con, schema: str, table: str) -> list[str]:
    return [r[0].lower() for r in con.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_schema = ? AND table_name = ? ORDER BY ordinal_position",
        [schema, table]).fetchall()]


def _wh_snapshot(con) -> dict:
    n, uniq, stake, payout, max_upd = con.execute("""
        SELECT count(*), count(DISTINCT bet_id), coalesce(sum(stake), 0), coalesce(sum(payout), 0), max(updated_at)
        FROM raw.bets""").fetchall()[0]
    status = dict(con.execute("SELECT status, count(*) FROM raw.bets GROUP BY status").fetchall())
    return {"count": n, "unique": uniq, "stake": float(stake), "payout": float(payout), "status": status, "max_updated": max_upd}


def _loads(con) -> list[dict]:
    got = con.execute("SELECT batch_id, mode, rows_loaded, watermark, loaded_at FROM raw._loads ORDER BY loaded_at, batch_id").fetchall()
    return [dict(zip(LOAD_COLS, r)) for r in got]


def _utc(t):
    if t is None:
        return None
    if isinstance(t, str):
        t = dt.datetime.fromisoformat(t.replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def _check_tables(rep: Report, con) -> bool:
    cols = _wh_columns(con, "raw", "bets")
    if not rep.check("Table `raw.bets` in the warehouse", bool(cols),
                     "" if cols else "Create a schema `raw` and load the bets into raw.bets"):
        return False
    missing = [c for c in BET_COLS + ["_loaded_at", "_batch_id"] if c not in cols]
    rep.check("`raw.bets` has the bet columns plus `_loaded_at` and `_batch_id`", not missing,
              "" if not missing else f"Missing: {', '.join(missing)}. The two extra columns say when and in which run each row arrived.")
    lcols = _wh_columns(con, "raw", "_loads")
    lmissing = [c for c in LOAD_COLS if c not in lcols]
    rep.check("A load log `raw._loads` (batch_id, mode, rows_loaded, watermark, loaded_at)", bool(lcols) and not lmissing,
              "" if lcols and not lmissing else
              ("Create raw._loads and add one row per run" if not lcols else f"Missing: {', '.join(lmissing)}"))
    return not missing and bool(lcols) and not lmissing


def _compare(rep: Report, pg: dict, wh: dict, label: str) -> bool:
    problems = []
    if wh["count"] != wh["unique"]:
        problems.append(f"{wh['count'] - wh['unique']:,} duplicate bet_ids in the warehouse. Update existing rows instead of adding them again")
    if wh["unique"] != pg["unique"]:
        problems.append(f"warehouse has {wh['unique']:,} bets, the app has {pg['unique']:,}")
    for s in sorted(set(pg["status"]) | set(wh["status"])):
        a, b = wh["status"].get(s, 0), pg["status"].get(s, 0)
        if a != b:
            problems.append(f"{s}: {a:,} in the warehouse, {b:,} in the app")
    if not problems and (abs(wh["stake"] - pg["stake"]) >= 0.01 or abs(wh["payout"] - pg["payout"]) >= 0.01):
        problems.append(f"the money differs: payouts {wh['payout']:,.2f} in the warehouse, {pg['payout']:,.2f} in the app")
    return rep.check(label, not problems,
                     f"{pg['count']:,} bets, same statuses and money" if not problems else "; ".join(problems[:3]))


def _script(rep: Report) -> None:
    p = ROOT / "pipelines" / "ingest_bets.py"
    rep.check("Script at `pipelines/ingest_bets.py`", p.exists(), "" if p.exists() else "Create it there")
    _no_password_in_code(rep, "pipelines")


def _both(rep: Report):
    """Snapshot the app and open the warehouse. Returns (pg snapshot, warehouse connection) or (None, None)."""
    conn = _db(rep)
    if not conn:
        return None, None
    with conn:
        pg = _pg_snapshot(conn)
    con = _wh(rep)
    return (pg, con) if con else (None, None)


# ---------------------------------------------------------------- 3.2 The first load

def full_load(ctx) -> Report:
    rep = Report()
    _script(rep)
    pg, con = _both(rep)
    if not con:
        return rep
    with con:
        if not _check_tables(rep, con):
            return rep
        loads = _loads(con)
        full = [l for l in loads if str(l["mode"]).lower() == "full"]
        rep.check("The load log has your full load", bool(full),
                  f"{len(loads)} run{'s' if len(loads) != 1 else ''} logged" if full else
                  "Add a row with mode = 'full' to raw._loads at the end of each full load")
        _compare(rep, pg, _wh_snapshot(con), "The warehouse has every bet, exactly as in the app")
        if full and full[-1]["watermark"] is not None:
            wm = _utc(full[-1]["watermark"])
            rep.check("The watermark is the newest `updated_at` you loaded", wm is not None,
                      f"Watermark: {wm:%Y-%m-%d %H:%M:%S} UTC")
        elif full:
            rep.fail("The watermark is the newest `updated_at` you loaded", "The watermark column is empty")
    n = word_count(ROOT / "notes" / "3.2-full-load.md")
    rep.check("Notes in `notes/3.2-full-load.md`", n >= 25,
              f"{n} words" if n >= 25 else f"{n} words so far. Why can't a full reload every hour work when bets grow to 500 million rows? (25+ words)")
    return rep


# ---------------------------------------------------------------- 3.3 Incremental loads

def incremental(ctx) -> Report:
    rep = Report()
    _script(rep)
    pg, con = _both(rep)
    if not con:
        return rep
    with con:
        if not _check_tables(rep, con):
            return rep
        loads = _loads(con)
        wh = _wh_snapshot(con)
        batches = con.execute("SELECT count(DISTINCT _batch_id) FROM raw.bets").fetchall()[0][0]
    first_full = next((l for l in loads if str(l["mode"]).lower() == "full"), None)
    incs = [l for l in loads if str(l["mode"]).lower() == "incremental"]
    activity = first_full and first_full["watermark"] and pg["max_updated"] and _utc(pg["max_updated"]) > _utc(first_full["watermark"])
    if not rep.check("The app has new activity since your full load", bool(activity),
                     "New and settled bets since then" if activity else f"Run `{ACTIVITY}` first, so there's something new to load"):
        rep.extra["no_harm"] = True
        return rep
    last = incs[-1] if incs else None
    rep.check("An incremental run is in the load log", bool(last),
              f"{len(incs)} incremental run{'s' if len(incs) != 1 else ''}" if last else
              "Run your script in incremental mode, and log it with mode = 'incremental'")
    if last:
        small = 0 < (last["rows_loaded"] or 0) < 0.5 * max(1, pg["count"])
        rep.check("The incremental run loaded only what changed", small,
                  f"{last['rows_loaded']:,} rows of {pg['count']:,}" if small else
                  (f"It loaded {last['rows_loaded'] or 0:,} rows. "
                   + ("Nothing? Did you run the app activity first?" if not last["rows_loaded"] else
                      "That's most of the table: an incremental run reads only rows with updated_at after the watermark.")))
        wm, newest = _utc(last["watermark"]), _utc(wh["max_updated"])
        same = wm is not None and newest is not None and abs((wm - newest).total_seconds()) < 1
        rep.check("The new watermark is the newest `updated_at` now in the warehouse", same,
                  f"{wm:%Y-%m-%d %H:%M:%S} UTC" if same else
                  f"Watermark {wm}, newest updated_at in raw.bets {newest}. Take the watermark from the data you loaded, not from the clock.")
    rep.check("Old rows keep their batch, changed rows get the new one", batches >= 2,
              f"{batches} batches in raw.bets" if batches >= 2 else
              "Every row has the same _batch_id. An incremental run should only touch the rows it loaded.")
    _compare(rep, pg, wh, "The warehouse matches the app again (no duplicates, statuses up to date)")
    return rep


# ---------------------------------------------------------------- 3.4 Daily numbers from the warehouse

DAILY_REF = """
WITH last AS (SELECT date_trunc('day', max(settled_at)) - interval '13 days' AS since FROM bets WHERE status IN ('won', 'lost'))
SELECT to_char(settled_at, 'YYYY-MM-DD') AS day, count(*) AS settled_bets, round(sum(stake - payout), 2) AS ggr
FROM bets CROSS JOIN last
WHERE status IN ('won', 'lost') AND settled_at >= last.since
GROUP BY 1
ORDER BY 1
"""


def daily_numbers(ctx) -> Report:
    return sqlgrade.grade_warehouse("sql/3.4_daily.sql", DAILY_REF, ["day", "settled_bets", "ggr"], ordered=True, key="day")


# ---------------------------------------------------------------- 3.B Incident: settled bets are missing

def _mismatches(conn, con) -> dict[int, tuple]:
    src = _pg_statuses(conn)
    dst = dict(con.execute("SELECT bet_id, status FROM raw.bets").fetchall())
    return {b: (dst.get(b), s) for b, s in src.items() if dst.get(b) != s}


def incident_confirm(ctx) -> Report:
    """Step 1: after the backdated settlements and a normal incremental run, the warehouse is wrong."""
    rep = Report()
    conn = _db(rep)
    if not conn:
        return rep
    con = _wh(rep)
    if not con:
        return rep
    with conn, con:
        loads = _loads(con)
        diff = _mismatches(conn, con)
    stale = {b: v for b, v in diff.items() if v[0] == "open" and v[1] in ("won", "lost")}
    if not rep.check("The warehouse disagrees with the app", bool(stale),
                     f"{len(stale):,} bets are settled in the app but still open in the warehouse" if stale else
                     f"No settled-but-open bets found. Run `{ACTIVITY} --backdated`, then your normal incremental load."):
        rep.extra["no_harm"] = True
        return rep
    last = loads[-1] if loads else None
    ran = last and str(last["mode"]).lower() == "incremental"
    if rep.check("Your last run was a normal incremental load", bool(ran),
                 "It ran, and still missed them" if ran else "Run your incremental load once more, then check"):
        rep.extra["mark"] = {"stale": len(stale), "at": dt.datetime.now(dt.timezone.utc).isoformat(), "loads": len(loads)}
    else:
        rep.extra["no_harm"] = True
    return rep


def _read_reconcile() -> dict | None:
    try:
        return json.loads(RECONCILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def incident_reconcile(ctx) -> Report:
    """Step 2: a reconciliation script notices the difference by itself."""
    rep = Report()
    mark = ctx.get("mark")
    if not rep.check("Step 1 is done", bool(mark), "" if mark else "Finish step 1 first"):
        rep.extra["no_harm"] = True
        return rep
    p = ROOT / "pipelines" / "reconcile.py"
    rep.check("Script at `pipelines/reconcile.py`", p.exists(), "" if p.exists() else "Create it there")
    _no_password_in_code(rep, "pipelines")
    data = _read_reconcile()
    if not rep.check("It wrote `data/state/reconcile.json`", data is not None,
                     "" if data is not None else "Write a JSON report there, for example {\"ok\": false, \"differences\": [...]}"):
        rep.extra["no_harm"] = True
        return rep
    fresh = RECONCILE.stat().st_mtime > dt.datetime.fromisoformat(mark["at"]).timestamp()
    rep.check("The report is newer than step 1", fresh, "" if fresh else "Run reconcile.py again now")
    rep.check("It has an `ok` flag (true or false)", isinstance(data.get("ok"), bool),
              "" if isinstance(data.get("ok"), bool) else "Add \"ok\": true when everything matches, false when it doesn't")
    rep.check("It caught the problem: ok is false", data.get("ok") is False,
              "Good: the alarm goes off" if data.get("ok") is False else
              "The warehouse is still wrong, but your report says ok. Compare statuses (or counts per status) and money, not only row counts.")
    if rep.passed:
        rep.extra["mark"] = {**mark, "reconcile_at": dt.datetime.now(dt.timezone.utc).isoformat()}
    return rep


def incident_repair(ctx) -> Report:
    """Step 3: an incremental run that re-checks rows that can still change, then a clean reconciliation."""
    rep = Report()
    mark = ctx.get("mark")
    if not rep.check("Step 2 is done", bool(mark and mark.get("reconcile_at")), "" if mark else "Finish step 2 first"):
        rep.extra["no_harm"] = True
        return rep
    pg, con = _both(rep)
    if not con:
        return rep
    with con:
        loads = _loads(con)
        wh = _wh_snapshot(con)
    new = loads[mark["loads"]:]
    if not rep.check("You ran your pipeline again", bool(new), f"{len(new)} new run{'s' if len(new) != 1 else ''}" if new else
                     "Run ingest_bets.py again after your fix"):
        rep.extra["no_harm"] = True
        return rep
    last = new[-1]
    not_full = str(last["mode"]).lower() != "full" and (last["rows_loaded"] or 0) < 0.5 * max(1, pg["count"])
    rep.check("The fix is part of the incremental run, not a full reload", not_full,
              f"{last['mode']}, {last['rows_loaded']:,} rows" if not_full else
              "A full reload hides the problem until next time. Make the incremental run also re-check bets that can still change.")
    _compare(rep, pg, wh, "The warehouse matches the app again")
    data = _read_reconcile()
    fresh = data is not None and RECONCILE.stat().st_mtime > dt.datetime.fromisoformat(mark["reconcile_at"]).timestamp()
    rep.check("A new reconciliation says ok", fresh and data.get("ok") is True,
              "ok: true" if fresh and data.get("ok") is True else "Run reconcile.py after the repair. It should now report ok: true.")
    return rep
