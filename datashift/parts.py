"""The player's table of page views and its parts, one for each month: for the live picture and the check of task 3.P. It only reads."""
from __future__ import annotations

import datetime as dt
import json
import re

from .checks.base import DatabaseError, connect, rows, scalar
from .sees import Off, _counts
from .tools.page_views import after

OLD, NEW = "page_views", "views"
BOUNDS = re.compile(r"FOR VALUES FROM \('?([^')]+)'?\) TO \('?([^')]+)'?\)")
ASKS = (            # the button, the query, and what the picture says about it. {n} parts are open, {all} are there
    ("The last week of November", "SELECT count(*) FROM log.views WHERE viewed_at >= '2026-11-23 00:00+00' AND viewed_at < '2026-11-30 00:00+00'",
     "Postgres compares the two times with the dates of the parts. {n} of {all} can have the answer, so it never opens the others."),
    ("Everything from player 42", "SELECT count(*) FROM log.views WHERE player_id = 42",
     "There's no time in this question, and player 42 could be in every month. So Postgres opens {n} of {all} parts."),
    ("November, with a function", "SELECT count(*) FROM log.views WHERE to_char(viewed_at, 'YYYY-MM') = '2026-11'",
     "The question is about one month, and still Postgres opens {n} of {all} parts. It can't know what `to_char` makes out of `viewed_at` before it has read every row."),
)


def kind(conn) -> str | None:
    """What `log.views` is: 'p' (a table made of parts), 'r' (an ordinary one), something else, or None: it isn't there."""
    return scalar(conn, "SELECT relkind::text FROM pg_class WHERE oid = to_regclass('log.views')", ())


def split_by(conn) -> str:
    """For example `RANGE (viewed_at)`"""
    return scalar(conn, "SELECT pg_get_partkeydef(to_regclass('log.views'))", ()) or ""


def found(conn) -> list[dict]:
    """Every part: its name, the first moment that belongs to it, the first one that doesn't, and the month, if it's exactly one month in UTC. A DEFAULT part has none of them."""
    out = []
    for name, bounds, size, read_ in rows(conn, """
            SELECT c.relname, pg_get_expr(c.relpartbound, c.oid), pg_total_relation_size(c.oid), pg_relation_size(c.oid) FROM pg_inherits i JOIN pg_class c ON c.oid = i.inhrelid
            WHERE i.inhparent = to_regclass('log.views') ORDER BY c.relname"""):
        m = BOUNDS.match(bounds or "")
        a, b = (_moment(x) for x in m.groups()) if m else (None, None)
        month = a.strftime("%Y-%m") if a and b and (a.day, a.time()) == (1, dt.time()) and b == _moment(after(a.strftime("%Y-%m")) + "-01 00:00:00+00") else None
        out.append({"name": name, "from": a, "to": b, "month": month, "bytes": size, "table": read_, "default": bounds == "DEFAULT"})
    return sorted(out, key=lambda p: (p["from"] is None, p["from"] or dt.datetime.max.replace(tzinfo=dt.timezone.utc), p["name"]))


def _moment(text: str) -> dt.datetime | None:
    try:
        t = dt.datetime.fromisoformat(re.sub(r"([+-]\d\d)$", r"\1:00", text))
    except ValueError:          # MINVALUE and MAXVALUE
        return None
    return (t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)).astimezone(dt.timezone.utc)


def opened(plan) -> set[str]:
    """The tables that a plan reads."""
    if isinstance(plan, list):
        return set().union(*map(opened, plan)) if plan else set()
    if not isinstance(plan, dict):
        return set()
    return ({plan["Relation Name"]} if "Relation Name" in plan else set()) | opened(plan.get("Plans", [])) | opened(plan.get("Plan", []))


def _ask(conn, query: str) -> set[str]:
    plan = scalar(conn, "EXPLAIN (FORMAT JSON) " + query, ())
    return opened(json.loads(plan) if isinstance(plan, str) else plan)


def read(conn) -> dict:
    old = scalar(conn, "SELECT relkind::text FROM pg_class WHERE oid = to_regclass('log.page_views')", ())
    k = kind(conn)
    if not old and not k:
        return {"error": "There's no schema `log` with page views in your database yet. Start with step 1."}
    out = {"old": {"rows": scalar(conn, "SELECT count(*) FROM log.page_views", ()), "bytes": scalar(conn, "SELECT pg_total_relation_size('log.page_views')", ())} if old else None,
           "new": k == "p", "note": "", "parts": [], "asks": [], "next": ""}
    if k and k != "p":
        out["note"] = "`log.views` is an ordinary table, in one piece. Its `CREATE TABLE` has no `PARTITION BY RANGE (viewed_at)` at the end. Drop it, and make it again."
    if k != "p":
        return out
    parts = found(conn)
    count = dict(rows(conn, "SELECT c.relname, count(*) FROM log.views v JOIN pg_class c ON c.oid = v.tableoid GROUP BY 1"))
    out["parts"] = [{"name": p["name"], "month": p["month"], "rows": count.get(p["name"], 0), "bytes": p["bytes"], "table": p["table"], "default": p["default"]} for p in parts]
    if strange := next((p for p in parts if not p["month"] and not p["default"]), None):
        out["note"] = f"`log.{strange['name']}` isn't exactly one month in UTC. {_strange(strange)}"
    if months := [p["month"] for p in parts if p["month"]]:
        out["next"] = after(max(months))
        for label, query, says in ASKS:
            names = _ask(conn, query) & {p["name"] for p in parts}
            out["asks"].append({"label": label, "query": query.replace("FROM ", "\nFROM ", 1).replace(" WHERE ", "\nWHERE ", 1).replace(" AND ", "\n  AND "), "opens": sorted(names), "says": says.format(n=len(names), all=len(parts))})
    return out


def _strange(p: dict) -> str:
    if not p["from"] or not p["to"]:
        return "One of its ends is open."
    if (p["from"].minute, p["to"].minute) != (0, 0) or p["from"].hour or p["to"].hour:
        return f"It starts on {p['from']:%d.%m.%Y, %H:%M} UTC. Is the `+00` missing at the end of a time?"
    return f"It goes from {p['from']:%Y-%m-%d} to {p['to']:%Y-%m-%d}."


def picture() -> dict:
    try:
        _counts()           # it says in a good sentence when the database is off, and it doesn't wait for a closed door every time
        with connect() as conn:
            return read(conn)
    except Off as exc:
        return {"error": str(exc)}
    except DatabaseError:
        return {"error": "Your database is off. The lights above the guide say how to start it."}
    except Exception as exc:  # noqa: BLE001 - a picture must never stop the page
        return {"error": f"The game can't read your tables: {(str(exc).strip() or type(exc).__name__).splitlines()[0]}"}
