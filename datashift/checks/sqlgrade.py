"""Grade a SQL file from the repo by comparing its result with a reference query."""
from __future__ import annotations

import datetime as dt
from collections import Counter
from decimal import Decimal

from ..paths import ROOT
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


def grade(rel_path: str, reference: str, expected_cols: list[str], *, ordered: bool = False, key: str | None = None) -> Report:
    rep = Report()
    path = ROOT / rel_path
    if not rep.check(f"Query file found at `{rel_path}`", path.exists(),
                     "" if path.exists() else "Save your query in this file (create the folder if needed), then verify again."):
        return rep
    sql = path.read_text(encoding="utf-8-sig").strip()
    if not rep.check("The file has a query", bool(sql), "" if sql else "The file is empty."):
        return rep

    try:
        conn = connect()
    except DatabaseError as exc:
        rep.fail("Connect to the database", str(exc))
        return rep

    with conn:
        try:
            ref_cols, ref_rows = _run(conn, reference)
        except Exception as exc:  # noqa: BLE001
            rep.fail("Your tables are ready",
                     f"The expected answer couldn't run on your data, so a table or column from an earlier task is missing: {str(exc).splitlines()[0]}")
            return rep
        try:
            cols, got = _run(conn, sql)
        except Exception as exc:  # noqa: BLE001
            msg = str(exc).strip().splitlines()[0] if str(exc).strip() else exc.__class__.__name__
            rep.fail("Your query runs", msg)
            return rep
    rep.check("Your query runs", True, f"{len(got)} rows returned")

    exp = [c.lower() for c in expected_cols]
    if not rep.check("Columns are named as asked", sorted(cols) == sorted(exp) and len(cols) == len(exp),
                     "" if sorted(cols) == sorted(exp) else f"Expected: {', '.join(exp)}. Yours: {', '.join(cols)}"):
        return rep
    # Put the player's columns in the expected order.
    idx = [cols.index(c) for c in exp]
    got = [tuple(r[i] for i in idx) for r in got]
    ref_idx = [ref_cols.index(c) for c in exp]
    ref_rows = [tuple(r[i] for i in ref_idx) for r in ref_rows]

    rep.check("Row count is right", len(got) == len(ref_rows),
              "" if len(got) == len(ref_rows) else f"Expected {len(ref_rows)} rows, yours returned {len(got)}.")

    want, have = Counter(ref_rows), Counter(got)
    same = want == have
    detail = ""
    if not same:
        wrong = sum((have - want).values())
        detail = f"{wrong} of your rows don't match the expected result."
        if key and key in exp:
            k = exp.index(key)
            bad_keys = sorted({str(r[k]) for r in (have - want)})[:4]
            if bad_keys:
                detail += f" Look at {key} = {', '.join(bad_keys)}."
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
        rep.check("Rows are in the right order", got == ref_rows,
                  "" if got == ref_rows else "The values are right but the order isn't. Check your ORDER BY.")
    return rep
