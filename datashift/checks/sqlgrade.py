"""Grade a SQL file from the repo by comparing its result with a reference query.

Postgres tasks run the player's file on their own database. Lake tasks (Level 2+) run it in DuckDB over the
player's Parquet files, and compare it with the same question answered from Postgres: the lake must agree
with the source.
"""
from __future__ import annotations

import datetime as dt
import re
from collections import Counter
from decimal import Decimal

from ..paths import ROOT
from ..sqlerrors import explain, tables_of
from .base import Report, DatabaseError, connect


def _norm(v):
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, (int, float, Decimal)):
        return round(float(v), 2)
    if isinstance(v, (dt.datetime, dt.date)):
        return v.isoformat()
    return str(v)


def _run(conn, sql: str):
    with conn.cursor() as cur:
        cur.execute(sql)
        if cur.description is None:
            raise ValueError("The last statement in the file doesn't return rows. It must be a SELECT.")
        cols = [d.name.lower() for d in cur.description]
        return cols, [tuple(_norm(v) for v in r) for r in cur.fetchall()]


def duck():
    """An in-memory DuckDB session that finds relative paths from the project folder and shows times in UTC."""
    import duckdb  # imported here so the game still starts if it's missing
    con = duckdb.connect()
    con.execute("SET TimeZone = 'UTC'")
    con.execute(f"SET file_search_path = '{ROOT.as_posix()}'")
    return con


def _run_duck(con, sql: str):
    res = con.execute(sql)
    if res.description is None:
        raise ValueError("The last statement in the file doesn't return rows. It must be a SELECT.")
    cols = [d[0].lower() for d in res.description]
    return cols, [tuple(_norm(v) for v in r) for r in res.fetchall()]


def _load(rep: Report, rel_path: str) -> str | None:
    path = ROOT / rel_path
    if not rep.check(f"Query file found at `{rel_path}`", path.exists(),
                     "" if path.exists() else "Save your query in this file (create the folder if needed), then verify again."):
        return None
    sql = path.read_text(encoding="utf-8-sig").rstrip()        # empty lines at the top stay, so that an error has the right line
    if not rep.check("The file has a query", bool(sql), "" if sql else "The file is empty."):
        return None
    return sql


def _first_line(exc: Exception) -> str:
    return str(exc).strip().splitlines()[0] if str(exc).strip() else exc.__class__.__name__


def _reference(rep: Report, reference: str):
    try:
        conn = connect()
    except DatabaseError as exc:
        rep.fail("Connect to the database", str(exc))
        return None
    with conn:
        try:
            return _run(conn, reference)
        except Exception as exc:  # noqa: BLE001
            rep.fail("Your tables are ready",
                     f"The expected answer couldn't run on your data, so a table or column from an earlier task is missing: {_first_line(exc)}")
            return None


def _close(want: list[tuple], have: list[tuple], ordered: bool = False, tol: float = 0.011) -> bool:
    """Equal, allowing a cent of difference in numbers. Two engines (Postgres and DuckDB) can round x.xx5 differently."""
    if len(want) != len(have):
        return False
    if not ordered:
        text_key = lambda r: tuple(str(v) for v in r if not isinstance(v, float))  # noqa: E731
        want, have = sorted(want, key=text_key), sorted(have, key=text_key)
    for a, b in zip(want, have):
        if len(a) != len(b):
            return False
        for x, y in zip(a, b):
            if isinstance(x, float) and isinstance(y, float):
                if abs(x - y) > tol:
                    return False
            elif x != y:
                return False
    return True


def _examples(values) -> str:
    """A few key values for a message, smallest first: 1, 10, 1234567 (not 1.0) or Brazil, Malta."""
    some = sorted(set(values), key=lambda v: (v is None, isinstance(v, str), 0 if v is None else v))[:4]
    return ", ".join("NULL" if v is None else str(int(v)) if isinstance(v, float) and v.is_integer() else str(v) for v in some)


def _compare(rep: Report, ref, mine, expected_cols, ordered, key) -> None:
    ref_cols, ref_rows = ref
    cols, got = mine
    exp = [c.lower() for c in expected_cols]
    if not rep.check("Columns are named as asked", sorted(cols) == sorted(exp) and len(cols) == len(exp),
                     "" if sorted(cols) == sorted(exp) else f"Expected: {', '.join(exp)}. Yours: {', '.join(cols)}"):
        return
    # Put the player's columns in the expected order.
    idx = [cols.index(c) for c in exp]
    got = [tuple(r[i] for i in idx) for r in got]
    ref_idx = [ref_cols.index(c) for c in exp]
    ref_rows = [tuple(r[i] for i in ref_idx) for r in ref_rows]

    rep.check("Row count is right", len(got) == len(ref_rows),
              "" if len(got) == len(ref_rows) else f"Expected {len(ref_rows)} rows, yours returned {len(got)}.")

    want, have = Counter(ref_rows), Counter(got)
    same = want == have or _close(ref_rows, got)
    detail = ""
    if not same:
        wrong = sum((have - want).values())
        missing = want - have
        if not wrong:  # every row is right, but some aren't there
            n = sum(missing.values())
            detail = f"The rows you have are right, but {n:,} {'is' if n == 1 else 'are'} missing."
            if key and key in exp:
                detail += f" For example {key} = {_examples(r[exp.index(key)] for r in missing)}."
        else:
            detail = f"{wrong} of your rows don't match the expected result."
        if wrong and key and key in exp:
            k = exp.index(key)
            detail += f" Look at {key} = {_examples(r[k] for r in (have - want))}."
            # Name the columns that differ for those keys.
            ref_by_key = {r[k]: r for r in ref_rows}
            diff_cols = set()
            for r in (have - want):
                ref_r = ref_by_key.get(r[k])
                if ref_r:
                    diff_cols |= {exp[i] for i in range(len(exp)) if r[i] != ref_r[i]}
            if diff_cols:
                detail += f" Wrong values in: {', '.join(sorted(diff_cols))}."
    rep.check("Every value matches the expected result", same, detail)

    if ordered and same:
        in_order = got == ref_rows or _close(ref_rows, got, ordered=True)
        rep.check("Rows are in the right order", in_order,
                  "" if in_order else "The values are right but the order isn't. Check your ORDER BY.")


def grade(rel_path: str, reference: str, expected_cols: list[str], *, ordered: bool = False, key: str | None = None) -> Report:
    """Run the player's file on their Postgres database."""
    rep = Report()
    sql = _load(rep, rel_path)
    if sql is None:
        return rep
    ref = _reference(rep, reference)
    if ref is None:
        return rep
    try:
        conn = connect()
    except DatabaseError as exc:
        rep.fail("Connect to the database", str(exc))
        return rep
    with conn:
        try:
            mine = _run(conn, sql)
        except Exception as exc:  # noqa: BLE001
            rep.fail("Your query runs", _first_line(exc), explain(sql, exc, tables_of(conn)))
            return rep
    rep.check("Your query runs", True, f"{len(mine[1])} rows returned")
    _compare(rep, ref, mine, expected_cols, ordered, key)
    return rep


WAREHOUSE = ROOT / "data" / "warehouse.duckdb"


def _in_use(error: str) -> str:
    """Say who has the warehouse open, in the player's words. DuckDB names the program on the error's last line."""
    found = re.search(r"(?:already open|lock is held) in\s+(.+?) \(PID \d+\)", error)   # Windows, or Linux and Mac
    program = re.split(r"[\\/]", found.group(1))[-1].lower() if found else ""
    if program.startswith("dbeaver"):
        who = "DBeaver has your warehouse open. Right-click the connection there → Disconnect"
    elif program.startswith("duckdb"):
        who = "Your DuckDB terminal has the warehouse open. Type .quit there"
    elif program.startswith("python"):
        who = "One of your Python scripts is still working with the warehouse. Wait until it's finished"
    elif program.startswith(("dllhost", "com.docker", "vmmem")):   # how Windows sees a container that uses the file
        who = "Airflow (in Docker) is working with your warehouse. Wait until its run is finished, or switch the DAG off"
    else:
        who = "The warehouse is open in another program (DBeaver, a DuckDB terminal or a script). Close it there"
    return who + ", then run the checks again."


def open_warehouse():
    """Open the player's DuckDB warehouse read-only. Raises RuntimeError with a friendly message."""
    import duckdb
    if not WAREHOUSE.exists():
        raise RuntimeError("data/warehouse.duckdb doesn't exist yet. Your ingestion script creates it.")
    try:
        con = duckdb.connect(str(WAREHOUSE), read_only=True)
    except Exception as exc:  # noqa: BLE001
        msg = _first_line(exc)
        if "lock" in msg.lower() or "being used" in msg.lower():
            raise RuntimeError(_in_use(str(exc))) from exc
        if "version number" in msg.lower():   # each DuckDB can read old files, but no files from a newer DuckDB
            raise RuntimeError("Your warehouse was written by a newer DuckDB than the one in this project's Python. In the "
                               "project folder, with `(.venv)` at the start of the line, run "
                               "`python -m pip install --upgrade duckdb`. Then start the game again.") from exc
        raise RuntimeError(f"Could not open data/warehouse.duckdb: {msg}") from exc
    con.execute("SET TimeZone = 'UTC'")
    con.execute(f"SET file_search_path = '{ROOT.as_posix()}'")
    return con


def grade_warehouse(rel_path: str, reference: str, expected_cols: list[str], *, ordered: bool = False,
                    key: str | None = None) -> Report:
    """Run the player's file on their DuckDB warehouse, and compare it with the reference answered by Postgres."""
    rep = Report()
    sql = _load(rep, rel_path)
    if sql is None:
        return rep
    reads_wh = bool(re.search(r"\b(raw|marts)\.", sql, re.I))
    if not rep.check("The query reads the warehouse tables", reads_wh,
                     "" if reads_wh else "Read your warehouse tables, e.g. FROM raw.bets"):
        return rep
    ref = _reference(rep, reference)
    if ref is None:
        return rep
    try:
        con = open_warehouse()
    except (ImportError, RuntimeError) as exc:
        rep.fail("Open your warehouse", str(exc))
        return rep
    try:
        mine = _run_duck(con, sql)
    except Exception as exc:  # noqa: BLE001
        rep.fail("Your query runs in the warehouse", _first_line(exc), explain(sql, exc, tables_of(con)))
        return rep
    finally:
        con.close()
    rep.check("Your query runs in the warehouse", True, f"{len(mine[1])} rows returned")
    _compare(rep, ref, mine, expected_cols, ordered, key)
    return rep


def grade_lake(rel_path: str, reference: str, expected_cols: list[str], *, ordered: bool = False,
               key: str | None = None) -> Report:
    """Run the player's file in DuckDB over the lake, and compare it with the reference answered by Postgres."""
    rep = Report()
    sql = _load(rep, rel_path)
    if sql is None:
        return rep
    reads_lake = bool(re.search(r"read_parquet|\.parquet|data/lake", sql, re.I))
    if not rep.check("The query reads the lake, not the database", reads_lake,
                     "" if reads_lake else "Read the Parquet files, e.g. FROM read_parquet('data/lake/bets/*/*.parquet', hive_partitioning = true)"):
        return rep
    ref = _reference(rep, reference)
    if ref is None:
        return rep
    try:
        con = duck()
    except ImportError:
        rep.fail("DuckDB is installed", "Run: python -m pip install -r requirements.txt")
        return rep
    try:
        mine = _run_duck(con, sql)
    except Exception as exc:  # noqa: BLE001
        rep.fail("Your query runs in DuckDB", _first_line(exc), explain(sql, exc))
        return rep
    finally:
        con.close()
    rep.check("Your query runs in DuckDB", True, f"{len(mine[1])} rows returned")
    _compare(rep, ref, mine, expected_cols, ordered, key)
    return rep
