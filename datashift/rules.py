"""The rules that live in the player's database: triggers, a log, a procedure and a stored report. For the live picture and the check of task 3.F. It only reads."""
from __future__ import annotations

from .checks.base import DatabaseError, connect, rows, scalar
from .sees import Off, _counts

UPDATE, BEFORE, ROW = 16, 2, 1          # bits of pg_trigger.tgtype


def kind(conn, name: str) -> str | None:
    """'r' a table, 'v' a view, 'm' a materialized view, or None: it isn't there."""
    return scalar(conn, "SELECT relkind::text FROM pg_class WHERE oid = to_regclass(%s)", (name,))


def triggers(conn) -> list[dict]:
    """The triggers on `care.limits` that an UPDATE starts, in the order in which Postgres runs them: by name."""
    return [{"name": name, "function": function, "before": bool(t & BEFORE), "each": bool(t & ROW), "on": on != "D"} for name, function, t, on in rows(conn, """
        SELECT t.tgname, p.proname, t.tgtype::int, t.tgenabled::text FROM pg_trigger t JOIN pg_proc p ON p.oid = t.tgfoid
        WHERE t.tgrelid = to_regclass('care.limits') AND NOT t.tgisinternal ORDER BY t.tgname""") if t & UPDATE]


def unique(conn) -> bool:
    """Has the report a unique index for all its rows? Only then, it can be refreshed while others read it."""
    return bool(scalar(conn, "SELECT count(*) FROM pg_index WHERE indrelid = to_regclass('care.limit_report') AND indisunique AND indpred IS NULL", ()))


def log(conn, n: int = 4) -> dict | None:
    """The newest lines of the player's log. None: there's no such table, or it has other columns than in the guide."""
    have = {c for c, in rows(conn, "SELECT attname FROM pg_attribute WHERE attrelid = to_regclass('care.limit_changes') AND attnum > 0 AND NOT attisdropped")}
    if not {"change_id", "player_id", "old_limit", "new_limit", "changed_by"} <= have:
        return None
    return {"count": scalar(conn, "SELECT count(*) FROM care.limit_changes", ()),
            "last": [{"player": p, "old": float(a), "new": float(b), "who": who} for p, a, b, who in rows(
                conn, "SELECT player_id, old_limit, new_limit, changed_by FROM care.limit_changes ORDER BY change_id DESC LIMIT %s", (n,))]}


def report(conn) -> dict:
    """What the stored report says about the last days, and what the deposits say now."""
    k = kind(conn, "care.limit_report")
    now = {str(d): (n, float(e)) for d, n, e in rows(conn, "SELECT paid_on, count(DISTINCT player_id), sum(amount) FROM care.deposits WHERE status = 'paid' AND paid_on >= '2026-11-28' GROUP BY paid_on")}
    out = {"kind": k, "unique": unique(conn), "days": [], "note": ""}
    kept: dict[str, tuple] = {}
    if k == "m" and not scalar(conn, "SELECT relispopulated FROM pg_class WHERE oid = to_regclass('care.limit_report')", ()):
        out["note"] = "`care.limit_report` is empty. `REFRESH MATERIALIZED VIEW care.limit_report;` fills it."
    elif k:
        have = {c for c, in rows(conn, "SELECT attname FROM pg_attribute WHERE attrelid = to_regclass('care.limit_report') AND attnum > 0")}
        if {"day", "players", "euros"} <= have:
            kept = {str(d): (n, float(e)) for d, n, e in rows(conn, "SELECT day, players, euros FROM care.limit_report WHERE day >= '2026-11-28'")}
        else:
            out["note"] = "`care.limit_report` has other columns than in the guide. It needs `day`, `players`, `euros` and `at_limit`."
    out["days"] = [{"day": d, "now": now.get(d, (0, 0))[1], "kept": kept[d][1] if d in kept else None} for d in sorted(now.keys() | kept.keys())[-4:]]
    return out


def picture() -> dict:
    try:
        _counts()           # it says in a good sentence when the database is off, and it doesn't wait for a closed door every time
        with connect() as conn:
            if not kind(conn, "care.limits"):
                return {"error": "There's no schema `care` with limits in your database yet. Start with step 1."}
            return {"triggers": triggers(conn), "log": log(conn), "report": report(conn)}
    except Off as exc:
        return {"error": str(exc)}
    except DatabaseError:
        return {"error": "Your database is off. The lights above the guide say how to start it."}
    except Exception as exc:  # noqa: BLE001 - a picture must never stop the page
        return {"error": f"The game can't read your tables: {(str(exc).strip() or type(exc).__name__).splitlines()[0]}"}
