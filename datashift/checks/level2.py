"""Level 2 checks: Storage and file formats. A small data lake of files in data/lake/.

Files are read with pyarrow and DuckDB. The database is only read, as always.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import re
from decimal import Decimal
from pathlib import Path

from ..paths import ROOT
from . import sqlgrade
from .base import NotReady, Report, rows
from .level1 import _db, _no_password_in_code

LAKE = ROOT / "data" / "lake"
RAW_CSV = LAKE / "raw" / "bets.csv"
RAW_PARQUET = LAKE / "raw" / "bets.parquet"
BETS_DIR = LAKE / "bets"
FEED = ROOT / "inbox" / "spinforge_rounds_2026-11-29.jsonl"
FEED_OUT = LAKE / "provider_rounds.parquet"
BET_COLS = ["bet_id", "player_id", "game_id", "stake", "payout", "status", "placed_at", "settled_at", "updated_at"]
PART_RE = re.compile(r"^placed_month=(\d{4}-\d{2})$")


def _rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


def _mb(n: int) -> str:
    return f"{n / 1_000_000:.1f} MB" if n >= 100_000 else f"{n / 1000:.0f} KB"


def _same_money(a, b) -> bool:
    return abs(float(a or 0) - float(b or 0)) < 0.01


def _script(rep: Report, name: str) -> None:
    p = ROOT / "pipelines" / name
    rep.check(f"Script at `pipelines/{name}`", p.exists(), "" if p.exists() else "Create the script there")
    _no_password_in_code(rep, "pipelines")


def _duck(rep: Report):
    try:
        return sqlgrade.duck()
    except ImportError:
        rep.fail("DuckDB is installed", "Run: python -m pip install -r requirements.txt")
        return None


def _family(t) -> str:
    import pyarrow as pa
    if pa.types.is_integer(t):
        return "int"
    if pa.types.is_decimal(t):
        return "decimal"
    if pa.types.is_floating(t):
        return "float"
    if pa.types.is_timestamp(t):
        return "ts_tz" if t.tz else "ts"
    if pa.types.is_string(t) or pa.types.is_large_string(t) or pa.types.is_dictionary(t):
        return "string"
    return str(t)


def _check_types(rep: Report, schema, spec: dict[str, str], what: str) -> bool:
    """spec: column -> int | decimal | ts_tz | string. Money must be decimal and times must carry a time zone."""
    names = [n.lower() for n in schema.names]
    missing = [c for c in spec if c not in names]
    if not rep.check(f"{what} has the right columns", not missing,
                     f"Missing: {', '.join(missing)}" if missing else f"{len(names)} columns"):
        return False
    problems = []
    for c, want in spec.items():
        got = _family(schema.field(schema.names[names.index(c)]).type)
        if got == want:
            continue
        if want == "decimal" and got == "float":
            problems.append(f"{c} is a float. Money must be decimal, for example decimal(10,2)")
        elif want == "ts_tz" and got == "ts":
            problems.append(f"{c} has no time zone. Store it as a UTC timestamp")
        elif want == "ts_tz" and got == "string":
            problems.append(f"{c} is text. Store it as a real timestamp")
        else:
            problems.append(f"{c} is {got}, expected {want.replace('ts_tz', 'timestamp with time zone')}")
    rep.check(f"{what} uses real types (not just text)", not problems, "; ".join(problems) if problems else
              "Integers, decimals and UTC timestamps")
    return True


# ---------------------------------------------------------------- database side

def _db_totals(conn) -> dict:
    n, stake, payout, open_ = rows(conn, """
        SELECT count(*), coalesce(sum(stake), 0), coalesce(sum(payout), 0), count(*) FILTER (WHERE status = 'open')
        FROM bets""")[0]
    return {"count": n, "stake": stake, "payout": payout, "open": open_}


def _db_months(conn) -> dict[str, list]:
    """Month (UTC) -> [bets, stake, payout, cancelled]. The session time zone is UTC."""
    return {m: [n, float(s), float(p), c] for m, n, s, p, c in rows(conn, """
        SELECT to_char(placed_at, 'YYYY-MM'), count(*), sum(stake), sum(payout),
               count(*) FILTER (WHERE status = 'cancelled')
        FROM bets GROUP BY 1 ORDER BY 1""")}


# ---------------------------------------------------------------- 2.2 Export the bets

def export_files(ctx) -> Report:
    rep = Report()
    _script(rep, "export_bets.py")
    conn = _db(rep)
    if not conn:
        return rep
    with conn:
        db = _db_totals(conn)

    csv_size = 0
    if rep.check("CSV file at `data/lake/raw/bets.csv`", RAW_CSV.exists(),
                 "" if RAW_CSV.exists() else "Write it from pipelines/export_bets.py"):
        csv_size = RAW_CSV.stat().st_size
        with RAW_CSV.open(newline="", encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            header = [h.strip().lower() for h in next(reader, [])]
            if rep.check("The CSV has a header row with the bet columns", sorted(header) == sorted(BET_COLS),
                         "" if sorted(header) == sorted(BET_COLS) else
                         f"Expected: {', '.join(BET_COLS)}. Found: {', '.join(header[:12]) or 'nothing'}"):
                i_placed, i_settled = header.index("placed_at"), header.index("settled_at")
                n = empty_settled = 0
                bad_ts = None
                for row in reader:
                    n += 1
                    if len(row) <= max(i_placed, i_settled):
                        continue
                    if not row[i_settled].strip():
                        empty_settled += 1
                    if bad_ts is None and n <= 5000:
                        try:
                            t = dt.datetime.fromisoformat(row[i_placed].strip().replace("Z", "+00:00"))
                            if t.tzinfo is None:
                                bad_ts = row[i_placed]
                        except ValueError:
                            bad_ts = row[i_placed]
                rep.check("Every bet is in the CSV, exactly once", n == db["count"],
                          f"{n:,} rows" if n == db["count"] else f"{n:,} rows in the CSV, {db['count']:,} bets in the database")
                rep.check("Timestamps are ISO 8601 with a time zone", bad_ts is None,
                          "e.g. 2026-03-01T14:05:00+00:00" if bad_ts is None else
                          f"Found `{bad_ts}`. Write times like 2026-03-01T14:05:00+00:00, so nobody has to guess the time zone.")
                rep.check("Open bets have an empty settled_at (and nothing else does)", empty_settled == db["open"],
                          f"{empty_settled:,} empty, {db['open']:,} open bets" if empty_settled != db["open"] else
                          f"{empty_settled:,} open bets")

    pq_size = 0
    if rep.check("Parquet file at `data/lake/raw/bets.parquet`", RAW_PARQUET.exists(),
                 "" if RAW_PARQUET.exists() else "Write it from pipelines/export_bets.py"):
        import pyarrow.parquet as pq
        pq_size = RAW_PARQUET.stat().st_size
        try:
            schema = pq.read_schema(RAW_PARQUET)
        except Exception as exc:  # noqa: BLE001
            rep.fail("The Parquet file can be read", sqlgrade._first_line(exc))
            return rep
        if _check_types(rep, schema, {"bet_id": "int", "player_id": "int", "stake": "decimal", "payout": "decimal",
                                      "status": "string", "placed_at": "ts_tz"}, "The Parquet file"):
            con = _duck(rep)
            if con:
                with con:
                    n, stake, payout = con.execute(
                        "SELECT count(*), sum(stake), sum(payout) FROM read_parquet(?)", [RAW_PARQUET.as_posix()]).fetchall()[0]
                ok = n == db["count"] and _same_money(stake, db["stake"]) and _same_money(payout, db["payout"])
                rep.check("The Parquet file has the same bets and money as the database", ok,
                          f"{n:,} bets, stakes {float(stake or 0):,.2f}" if ok else
                          f"Parquet: {n:,} bets, stakes {float(stake or 0):,.2f}. Database: {db['count']:,} bets, "
                          f"stakes {float(db['stake']):,.2f}.")
    if csv_size and pq_size:
        ratio = csv_size / max(1, pq_size)
        rep.check("Parquet is smaller than CSV", ratio > 1,
                  f"CSV {_mb(csv_size)} → Parquet {_mb(pq_size)}: {ratio:.1f}× smaller")
    return rep


def export_size_ratio() -> float:
    """The answer to an in-game question in 2.2: how many times smaller the player's Parquet file is."""
    missing = [_rel(p) for p in (RAW_CSV, RAW_PARQUET) if not p.exists() or p.stat().st_size == 0]
    if missing:
        raise NotReady(f"First run your export: {' and '.join(missing)} {'are' if len(missing) > 1 else 'is'} missing. "
                       "Then compare the two files.")
    return RAW_CSV.stat().st_size / RAW_PARQUET.stat().st_size


# ---------------------------------------------------------------- 2.6 questions about the feed

def _feed_records() -> list[dict]:
    if not FEED.exists():
        raise NotReady("The file inbox/spinforge_rounds_2026-11-29.jsonl is missing. Restore it with `git checkout inbox`.")
    return [json.loads(line) for line in FEED.read_text(encoding="utf-8").splitlines() if line.strip()]


def feed_repeated_ids() -> int:
    """How many round_ids appear more than once in the feed."""
    seen: dict[str, int] = {}
    for r in _feed_records():
        seen[r["round_id"]] = seen.get(r["round_id"], 0) + 1
    return sum(1 for n in seen.values() if n > 1)


def feed_real_rounds() -> int:
    """How many rows the clean table should have: one per round_id, without the provider's test rounds."""
    return len({r["round_id"] for r in _feed_records() if not r.get("test")})


# ---------------------------------------------------------------- 2.3 Partition the lake

def listing() -> dict[str, list[int]]:
    """Every file under data/lake/bets: path -> [size, modified time]. Used to see what a run rewrote."""
    if not BETS_DIR.is_dir():
        return {}
    return {_rel(p): [p.stat().st_size, p.stat().st_mtime_ns] for p in sorted(BETS_DIR.rglob("*")) if p.is_file()}


def _lake_months(rep: Report) -> dict[str, list] | None:
    """Check the folder layout and read the lake. Returns month -> [bets, stake, payout, cancelled], or None."""
    if not rep.check("The lake folder `data/lake/bets/` exists", BETS_DIR.is_dir(),
                     "" if BETS_DIR.is_dir() else "Write it from pipelines/partition_bets.py"):
        return None
    parts = [d for d in BETS_DIR.iterdir() if d.is_dir()]
    bad_dirs = [d.name for d in parts if not PART_RE.match(d.name)]
    loose = [p.name for p in BETS_DIR.iterdir() if p.is_file()]
    files = [p for d in parts if PART_RE.match(d.name) for p in d.rglob("*.parquet")]
    ok = bool(parts) and not bad_dirs and not loose and bool(files)
    rep.check("One folder per month, named `placed_month=YYYY-MM`", ok,
              f"{len(parts)} month folders, {len(files)} Parquet files" if ok else
              (f"Unexpected folders: {', '.join(bad_dirs[:4])}" if bad_dirs else
               f"Files outside a month folder: {', '.join(loose[:4])}" if loose else "No Parquet files in month folders yet"))
    if not ok:
        return None

    con = _duck(rep)
    if not con:
        return None
    glob = (BETS_DIR / "*" / "**" / "*.parquet").as_posix()
    try:
        with con:
            got = con.execute("""
                SELECT filename, strftime(placed_at, '%Y-%m') AS m, count(*), sum(stake), sum(payout),
                       count(*) FILTER (WHERE status = 'cancelled')
                FROM read_parquet(?, filename = true, hive_partitioning = false, union_by_name = true)
                GROUP BY ALL""", [glob]).fetchall()
    except Exception as exc:  # noqa: BLE001
        rep.fail("The lake can be read", sqlgrade._first_line(exc) +
                 ". placed_at must be a timestamp, stake and payout decimals, and every file needs the same columns.")
        return None

    months: dict[str, list] = {}
    wrong_place = 0
    example = ""
    for filename, m, n, stake, payout, cancelled in got:
        folder = PART_RE.match(Path(filename).parent.name)
        folder_m = folder.group(1) if folder else Path(filename).parent.parent.name.split("=")[-1]
        if folder_m != m:
            wrong_place += n
            example = example or f"{n:,} bets from {m} are in placed_month={folder_m}"
        acc = months.setdefault(folder_m, [0, 0.0, 0.0, 0])
        acc[0] += n
        acc[1] += float(stake or 0)
        acc[2] += float(payout or 0)
        acc[3] += cancelled
    rep.check("Every bet is in its own month's folder (by placed_at, in UTC)", wrong_place == 0,
              "" if wrong_place == 0 else example + ". Use the UTC month of placed_at.")
    per_dir = {}
    for p in files:
        per_dir[p.parent] = per_dir.get(p.parent, 0) + 1
    most = max(per_dir.values())
    rep.check("No flood of tiny files", most <= 8,
              f"At most {most} file{'s' if most > 1 else ''} per month" if most <= 8 else
              f"One month has {most} files. Thousands of tiny files make every query slow. Write one file per month.")
    return months


def _compare_months(rep: Report, lake: dict, db: dict, label: str = "The lake has every bet exactly once") -> bool:
    diffs = []
    for m in sorted(set(lake) | set(db)):
        a, b = lake.get(m), db.get(m)
        if a is None:
            diffs.append(f"{m} is missing from the lake")
        elif b is None:
            diffs.append(f"{m} is in the lake but has no bets in the database")
        elif a[0] != b[0] or a[3] != b[3] or not _same_money(a[1], b[1]) or not _same_money(a[2], b[2]):
            more = " (duplicates?)" if a[0] > b[0] else ""
            diffs.append(f"{m}: lake {a[0]:,} bets, database {b[0]:,}{more}" if a[0] != b[0] else
                         f"{m}: same count but different money or statuses. Is this month out of date?")
    ok = not diffs
    total = sum(v[0] for v in db.values())
    return rep.check(label, ok, f"{len(db)} months, {total:,} bets, same money as the database" if ok else
                     "; ".join(diffs[:3]) + (f"; and {len(diffs) - 3} more" if len(diffs) > 3 else ""))


def partitioned(ctx) -> Report:
    rep = Report()
    _script(rep, "partition_bets.py")
    conn = _db(rep)
    if not conn:
        return rep
    with conn:
        db = _db_months(conn)
    lake = _lake_months(rep)
    if lake is not None:
        _compare_months(rep, lake, db)
    return rep


# ---------------------------------------------------------------- 2.4 Query the lake

LAKE_MONTHLY_REF = """
SELECT to_char(placed_at, 'YYYY-MM') AS month,
       round(sum(stake - payout), 2) AS ggr,
       count(*) AS settled_bets,
       round(100 * sum(stake - payout) / sum(stake), 2) AS margin_pct
FROM bets
WHERE status IN ('won', 'lost')
GROUP BY 1
ORDER BY 1
"""


def lake_monthly(ctx) -> Report:
    return sqlgrade.grade_lake("sql/2.4_lake_monthly.sql", LAKE_MONTHLY_REF,
                               ["month", "ggr", "settled_bets", "margin_pct"], ordered=True, key="month")


# ---------------------------------------------------------------- 2.6 Clean the provider feed

def expected_feed() -> tuple[dict[str, tuple], set[str]]:
    """The correct cleaned feed: round_id -> (played_at UTC, player_id, game_code, stake cents, win cents), and the test round ids."""
    out: dict[str, tuple] = {}
    tests: set[str] = set()
    for line in FEED.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        rid = r["round_id"]
        if r.get("test"):
            tests.add(rid)
            continue
        if rid in out:
            continue
        ts = dt.datetime.fromisoformat(r["ts"].replace("Z", "+00:00")).astimezone(dt.timezone.utc)
        if r["schema_version"] == 1:
            pid, code = r["player"]["id"], r["game"]["code"]
            stake = int(Decimal(r["bet"]["amount"]) * 100)
            win = int(Decimal(r["win"]["amount"]) * 100) if r.get("win") else 0
        else:
            pid, code, stake, win = r["player_id"], r["game_code"], r["bet_cents"], r["win_cents"]
        out[rid] = (ts.strftime("%Y-%m-%dT%H:%M:%S"), pid, code, stake, win)
    return out, tests


def clean_feed(ctx) -> Report:
    rep = Report()
    _script(rep, "clean_feed.py")
    if not rep.check("The provider's file is in `inbox/`", FEED.exists(),
                     "" if FEED.exists() else "inbox/spinforge_rounds_2026-11-29.jsonl is missing. Restore it with git checkout."):
        return rep
    if not rep.check("Clean file at `data/lake/provider_rounds.parquet`", FEED_OUT.exists(),
                     "" if FEED_OUT.exists() else "Write it from pipelines/clean_feed.py"):
        return rep
    import pyarrow.parquet as pq
    try:
        schema = pq.read_schema(FEED_OUT)
    except Exception as exc:  # noqa: BLE001
        rep.fail("The Parquet file can be read", sqlgrade._first_line(exc))
        return rep
    if not _check_types(rep, schema, {"round_id": "string", "played_at": "ts_tz", "player_id": "int",
                                      "game_code": "string", "stake": "decimal", "win": "decimal",
                                      "schema_version": "int"}, "The clean file"):
        return rep
    con = _duck(rep)
    if not con:
        return rep
    with con:
        got = con.execute("""
            SELECT round_id, strftime(played_at, '%Y-%m-%dT%H:%M:%S'), player_id, game_code,
                   CAST(round(stake * 100) AS BIGINT), CAST(round(win * 100) AS BIGINT)
            FROM read_parquet(?)""", [FEED_OUT.as_posix()]).fetchall()
    want, tests = expected_feed()
    ids = [r[0] for r in got]
    dupes = len(ids) - len(set(ids))
    rep.check("Every round appears once (no re-sent duplicates)", dupes == 0,
              f"{len(ids):,} rows, all unique" if dupes == 0 else f"{dupes} duplicate rows. Keep one row per round_id.")
    leaked = len(tests & set(ids))
    rep.check("The provider's test rounds are removed", leaked == 0,
              f"{len(tests)} test rounds removed" if leaked == 0 else f"{leaked} test rounds are still there. They aren't real money.")
    missing = set(want) - set(ids)
    rep.check("Every real round is there, from both schema versions", not missing,
              f"{len(want):,} real rounds" if not missing else
              f"{len(missing):,} rounds are missing, e.g. {sorted(missing)[0]}. Did you read both versions of the format?")

    mine = {r[0]: r for r in got if r[0] in want}
    bad_time = [rid for rid, r in mine.items() if r[1] != want[rid][0]]
    bad_money = [rid for rid, r in mine.items() if (r[4], r[5]) != (want[rid][3], want[rid][4])]
    bad_ref = [rid for rid, r in mine.items() if (r[2], r[3]) != (want[rid][1], want[rid][2])]

    def ex(rid: str, field: str) -> str:
        w, r = want[rid], mine[rid]
        if field == "time":
            return f"{rid}: expected {w[0]}Z, yours {r[1]}Z"
        if field == "money":
            return f"{rid}: expected stake {w[3] / 100:.2f} and win {w[4] / 100:.2f}, yours {(r[4] or 0) / 100:.2f} and {(r[5] or 0) / 100:.2f}"
        return f"{rid}: expected player {w[1]} on {w[2]}, yours {r[2]} on {r[3]}"

    rep.check("Times are converted to UTC", not bad_time,
              "" if not bad_time else f"{len(bad_time):,} rounds have the wrong time. {ex(bad_time[0], 'time')}. "
              "Version 2 sends local time with an offset.")
    rep.check("Money is in euros (not cents), and lost rounds win 0", not bad_money,
              "" if not bad_money else f"{len(bad_money):,} rounds have the wrong money. {ex(bad_money[0], 'money')}.")
    rep.check("Player and game are filled in for every round", not bad_ref,
              "" if not bad_ref else f"{len(bad_ref):,} rounds are wrong. {ex(bad_ref[0], 'ref')}.")
    return rep


# ---------------------------------------------------------------- 2.B Incident: double money

def _month_bounds(m: str) -> tuple[str, str]:
    y, mo = map(int, m.split("-"))
    nxt = f"{y + (mo == 12)}-{1 if mo == 12 else mo + 1:02d}"
    return f"{m}-01 00:00:00+00", f"{nxt}-01 00:00:00+00"


def incident_match(ctx) -> Report:
    """Step 1: the lake must agree with the database. Saves which files exist and picks the month to fix later."""
    rep = Report()
    conn = _db(rep)
    if not conn:
        return rep
    with conn:
        db = _db_months(conn)
    lake = _lake_months(rep)
    if lake is None:
        rep.extra["no_harm"] = True
        return rep
    if _compare_months(rep, lake, db, "The lake matches the database again"):
        months = sorted(db)
        target = months[-2] if len(months) >= 2 else months[-1]
        start, end = _month_bounds(target)
        rep.extra["mark"] = {"files": listing(), "db": db, "month": target, "start": start, "end": end}
    return rep


def incident_rerun(ctx) -> Report:
    """Step 2: run the partition script again. Files must be rewritten, and nothing may be counted twice."""
    rep = Report()
    mark = ctx.get("mark")
    if not rep.check("Step 1 is done", bool(mark), "" if mark else "Finish step 1 first"):
        rep.extra["no_harm"] = True
        return rep
    now = listing()
    if not rep.check("The script ran again", now != mark["files"],
                     f"{len(now)} files written" if now != mark["files"] else
                     "Nothing in data/lake/bets changed since step 1. Run pipelines/partition_bets.py again, then check."):
        rep.extra["no_harm"] = True
        return rep
    conn = _db(rep)
    if not conn:
        return rep
    with conn:
        db = _db_months(conn)
    lake = _lake_months(rep)
    if lake is not None and _compare_months(rep, lake, db, "After a second run, every bet is still counted once"):
        rep.extra["mark"] = {**mark, "files": now, "db": db}
    return rep


def incident_backfill(ctx) -> Report:
    """Step 3: after Sam's fix to one month, rewrite only that month."""
    rep = Report()
    mark = ctx.get("mark")
    if not rep.check("Step 2 is done", bool(mark), "" if mark else "Finish step 2 first"):
        rep.extra["no_harm"] = True
        return rep
    m = mark["month"]
    conn = _db(rep)
    if not conn:
        return rep
    with conn:
        db = _db_months(conn)
    before, after = mark["db"].get(m, [0, 0, 0, 0]), db.get(m, [0, 0, 0, 0])
    if not rep.check(f"Sam's fix is in the database ({m})", after[3] > before[3],
                     f"{after[3] - before[3]:,} bets cancelled" if after[3] > before[3] else
                     "No new cancelled bets in that month yet. Run Sam's UPDATE in DBeaver first."):
        rep.extra["no_harm"] = True
        return rep

    now = listing()
    prefix = f"data/lake/bets/placed_month={m}/"
    others_before = {k: v for k, v in mark["files"].items() if not k.startswith(prefix)}
    others_now = {k: v for k, v in now.items() if not k.startswith(prefix)}
    touched = sorted({k.split("/")[3] for k in set(others_before) ^ set(others_now)} |
                     {k.split("/")[3] for k in others_now if k in others_before and others_now[k] != others_before[k]})
    month_before = {k: v for k, v in mark["files"].items() if k.startswith(prefix)}
    month_now = {k: v for k, v in now.items() if k.startswith(prefix)}
    if not rep.check(f"The {m} folder was rewritten", month_now != month_before,
                     "New files" if month_now != month_before else
                     f"placed_month={m} hasn't changed. Run your script with --month {m}."):
        rep.extra["no_harm"] = True
        return rep
    rep.check("Every other month was left alone", not touched,
              f"{len(others_now)} files in other months untouched" if not touched else
              f"{len(touched)} other month folders changed too ({', '.join(t.split('=')[-1] for t in touched[:3])}…). "
              "A backfill should rewrite only the month that changed: faster, cheaper and safer.")
    lake = _lake_months(rep)
    if lake is not None:
        _compare_months(rep, lake, db, "The lake matches the fixed database")
    return rep
