"""Level 3 checks: Moving Data. Bets flow from the app's Postgres into a DuckDB warehouse (data/warehouse.duckdb).

The warehouse is opened read-only, and the database is only read, as always. The only thing that changes the
source is the player running `python -m datashift.tools.app_activity` themselves.
"""
from __future__ import annotations

import datetime as dt
import json
import re

from ..paths import ROOT
from . import sqlgrade
from .base import Report, rows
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


# ---------------------------------------------------------------- 3.E Slow queries and indexes

INDEX_FILE = "sql/3.E_indexes.sql"
START_PAGE = "SELECT bet_id, placed_at, stake, status, payout FROM bets WHERE player_id = %s ORDER BY placed_at DESC LIMIT 5"
CHANGES = "SELECT * FROM bets WHERE updated_at > %s"


def _indexes(conn) -> dict[str, list[str]]:
    """The indexes of the table bets, with their columns in order. One that covers only a part of the table isn't in it, and a broken one either."""
    out: dict[str, list[str]] = {}
    for name, column in rows(conn, """
            SELECT i.relname, pg_get_indexdef(x.indexrelid, k.n::int, true)
            FROM pg_index x
            JOIN pg_class i ON i.oid = x.indexrelid
            JOIN pg_class t ON t.oid = x.indrelid
            JOIN pg_namespace s ON s.oid = t.relnamespace
            CROSS JOIN LATERAL generate_series(1, x.indnkeyatts) AS k(n)
            WHERE s.nspname = 'public' AND t.relname = 'bets' AND x.indisvalid AND x.indpred IS NULL
            ORDER BY i.relname, k.n"""):
        out.setdefault(name, []).append(column.strip('"').lower())
    return out


def _plan(conn, sql: str, params: tuple) -> dict:
    """What Postgres does for this query: the names of its steps, the indexes that it uses, and the pages that it reads."""
    top = rows(conn, "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql, params)[0][0][0]["Plan"]
    steps, indexes, todo = [], [], [top]
    while todo:
        step = todo.pop()
        steps.append(step["Node Type"])
        indexes += [step["Index Name"]] if "Index Name" in step else []
        todo += step.get("Plans", [])
    return {"steps": steps, "indexes": indexes, "pages": top.get("Shared Hit Blocks", 0) + top.get("Shared Read Blocks", 0)}


def _sizes(conn) -> dict:
    """How many pages the table has, a player with many bets, and the time of the 200th newest change."""
    pages, player, since = rows(conn, """
        SELECT (SELECT pg_relation_size('bets') / 8192), (SELECT player_id FROM bets GROUP BY player_id ORDER BY count(*) DESC, player_id LIMIT 1),
               (SELECT updated_at FROM bets ORDER BY updated_at DESC OFFSET 199 LIMIT 1)""")[0]
    return {"pages": pages, "player": player, "since": since}


def _in_file(text: str) -> list[list[str]]:
    """The columns of every CREATE INDEX for bets in the player's file."""
    text = re.sub(r"--[^\n]*|/\*.*?\*/", " ", text, flags=re.S)
    found = re.findall(r'\bcreate\s+(?:unique\s+)?index\b[^;(]*?\bon\s+(?:only\s+)?(?:"?public"?\s*\.\s*)?"?bets"?\s*(?:using\s+btree\s*)?\(((?:[^()]|\([^()]*\))*)\)', text, re.I)
    return [[re.sub(r"\s+(?:asc|desc|nulls\s+(?:first|last))\b", "", c, flags=re.I).strip().strip('"').lower() for c in re.split(r",(?![^(]*\))", cols)] for cols in found]


def _for_page(indexes: dict[str, list[str]]) -> tuple[str | None, str]:
    """The index for the start page, or why there's none yet."""
    good = next((n for n, cols in indexes.items() if cols[:2] == ["player_id", "placed_at"]), None)
    if good:
        return good, ""
    for name, cols in indexes.items():
        if cols[:2] == ["placed_at", "player_id"]:
            return None, f"`{name}` is sorted by `placed_at` first, so the bets of one player are everywhere in it. Remove it with `DROP INDEX {name};`, and turn the two columns around: `(player_id, placed_at)`."
        if cols[0] == "player_id":
            return None, f"`{name}` starts with the player, but `placed_at` isn't its second column. So Postgres still has to sort all bets of the player. Remove it with `DROP INDEX {name};`, and create one on `(player_id, placed_at)`."
    return None, "Run the `CREATE INDEX` from step 2 in DBeaver, in your `playline` database."


def _for_load(indexes: dict[str, list[str]]) -> tuple[str | None, str]:
    """The index for the incremental load, or why there's none yet."""
    good = next((n for n, cols in indexes.items() if cols[0] == "updated_at"), None)
    if good:
        return good, ""
    for name, cols in indexes.items():
        again = f" (If the new one gets the same name, run `DROP INDEX {name};` first.)"            # IF NOT EXISTS would do nothing, and say nothing
        if "updated_at" in cols:
            return None, f"`{name}` has `updated_at`, but not as its first column. Your load asks for nothing else, so the list has to be sorted by it.{again}"
        if any("updated_at" in c for c in cols):
            return None, f"`{name}` is sorted by a calculation. Your load compares `updated_at` itself, so the index needs the column alone.{again}"
    return None, "Look at the `WHERE` of your load (step 4). Its column needs an index."


def _not_needed(indexes: dict[str, list[str]]) -> list[str]:
    """Indexes that only cost something: on the status, or with the same first columns as another one."""
    out = []
    for name, cols in indexes.items():
        if name.endswith("_pkey") or cols == ["bet_id"]:
            continue
        twin = next((n for n, other in indexes.items() if n != name and (other[:len(cols)] == cols) and (len(other) > len(cols) or n < name)), None)
        if cols[0] == "status":
            out.append(f"`{name}`: no query uses it. Remove it with `DROP INDEX {name};`")
        elif twin:
            out.append(f"`{name}`: `{twin}` can do the same. Remove one of them with `DROP INDEX {name};`")
    return out


def indexes(ctx) -> Report:
    """3.E: an index for the start page of the app, and one for the player's own load. Postgres itself says if it uses them."""
    rep = Report()
    f = ROOT / INDEX_FILE
    rep.check(f"File at `{INDEX_FILE}`", f.exists(), "" if f.exists() else "Create it there (step 2)")
    conn = _db(rep)
    if not conn:
        return rep
    with conn:
        have, size = _indexes(conn), _sizes(conn)
        page, why = _for_page(have)
        if rep.check("An index for the five newest bets of a player", page is not None, f"`{page}`" if page else why):
            got = _plan(conn, START_PAGE, (size["player"],))
            ok = page in got["indexes"] and "Sort" not in got["steps"]
            rep.check("Postgres uses it for the start page", ok, f"{got['pages']:,} pages instead of {size['pages']:,}" if ok else
                      "It still takes another way. Run `ANALYZE bets;` in DBeaver, so that Postgres counts the rows again.")
        load, why = _for_load(have)
        if rep.check("An index for the changed bets", load is not None, f"`{load}`" if load else why):
            got = _plan(conn, CHANGES, (size["since"],))
            ok = load in got["indexes"]
            rep.check("Postgres uses it for your load", ok, f"{got['pages']:,} pages instead of {size['pages']:,}, for the newest changes" if ok else
                      "It still takes another way. Run `ANALYZE bets;` in DBeaver, so that Postgres counts the rows again.")
        spare = _not_needed(have)
        if spare or page and load:
            rep.check("No index that nobody needs", not spare, " ".join(spare))
        pg = _pg_snapshot(conn)
    if f.exists():
        mine = _in_file(f.read_text(encoding="utf-8-sig"))
        away = [f"({', '.join(have[name])})" for name in (page, load) if name and have[name] not in mine]
        ok = not away and bool(page and load)
        rep.check("Your file creates both of them", ok, "" if ok else
                  f"There's no `CREATE INDEX … ON bets {away[0]}` in it. Without it, the next database is slow again." if away else "It needs one `CREATE INDEX` for each of the two.")
    con = _wh(rep)
    if not con:
        return rep
    with con:
        before = len(rep.items)
        if _check_tables(rep, con):
            del rep.items[before:]          # these lines are about Task 3.2, so they only help if something is missing
            _compare(rep, pg, _wh_snapshot(con), "Your load has fetched the newest changes")
            if not rep.items[-1]["ok"]:
                rep.items[-1]["detail"] += ". Run `python pipelines/ingest_bets.py --incremental`"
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
