"""Who works in the player's database at this moment, who has an open transaction, and who waits for whom: for the live picture of task 3.T.

It only reads, and it only sees what every other window sees: changes that aren't committed yet stay invisible, also for the game.
"""
from __future__ import annotations

from .checks.base import DatabaseError, connect, rows
from .tools.wallets import LEO, MIA

# What a window does with a table, from the strongest lock to the weakest one
MODES = [("AccessExclusiveLock", "has {} for itself"), ("RowExclusiveLock", "has changed {}"), ("RowShareLock", "has reserved rows in {}"), ("AccessShareLock", "has read {}")]
MINE = ("A", "B")           # the two terminals of the guide
SEEN: set[str] = set()      # what was there for a moment, and leaves nothing behind. The line under the step (sees_tables.py) asks for it


def _name(app: str) -> str:
    app = app.strip()
    return f"Terminal {app}" if app in MINE else "DBeaver" if app.startswith("DBeaver") else app[:24] or "A program"


def sessions(conn) -> list[dict]:
    """Every window with something open, and the two terminals also without. The one that holds the others up comes first."""
    found = {pid: {"pid": pid, "name": _name(app), "state": state or "", "seconds": int(age or 0), "query": " ".join((query or "").split())[:160], "waits": list(dict.fromkeys(waits)), "holds": [], "wants": ""}
             for pid, app, state, age, query, waits in rows(conn, """
        SELECT pid, application_name, state, extract(epoch FROM clock_timestamp() - xact_start), left(query, 400), pg_blocking_pids(pid)
        FROM pg_stat_activity WHERE datname = current_database() AND backend_type = 'client backend' AND pid <> pg_backend_pid() ORDER BY backend_start, pid""")}
    locks: dict[tuple, dict] = {}
    for pid, table, mode, granted in rows(conn, """
            SELECT l.pid, c.relname, l.mode, l.granted FROM pg_locks l JOIN pg_class c ON c.oid = l.relation
            WHERE l.locktype = 'relation' AND c.relnamespace = to_regnamespace('wallet') AND c.relkind = 'r' ORDER BY c.relname"""):
        if pid in found:
            if granted:
                locks.setdefault((pid, table), set()).add(mode)
            elif mode == "AccessExclusiveLock":
                found[pid]["wants"] = f"wants `{table}` for itself"
    for (pid, table), modes in locks.items():
        found[pid]["holds"] += [says.format(f"`{table}`") for mode, says in MODES if mode in modes][:1]
    for s in found.values():
        s["waits"] = [p for p in s["waits"] if p in found]
        if s["waits"] and not s["wants"]:           # it has the table, but it stands in front of a locked row, so "has changed" isn't true yet
            s["holds"] = [h.replace("has changed", "wants a row in").replace("has reserved rows in", "wants a row in") for h in s["holds"]]
    held = {p for s in found.values() for p in s["waits"]}
    shown = [s for s in found.values() if s["name"].startswith("Terminal ") or s["waits"] or s["pid"] in held or s["holds"]]
    # First the ones that wait for nobody, and under each of them the ones that wait for it
    out: list[dict] = []

    def add(s: dict, depth: int) -> None:
        if s in out:
            return              # two that wait for each other: Postgres ends that after one second
        out.append({**s, "depth": depth})
        for other in shown:
            if s["pid"] in other["waits"] and all(other["pid"] != o["pid"] for o in out):
                add(other, depth + 1)
    for s in sorted(shown, key=lambda s: (bool(s["waits"]), s["name"], s["pid"])):
        if all(s["pid"] != o["pid"] for o in out):
            add(s, 0)
    return out


def remember(found: list[dict]) -> None:
    if any(s["state"] == "idle in transaction (aborted)" and s["name"] == "Terminal A" for s in found):
        SEEN.add("broken")


def says(found: list[dict]) -> dict:
    """One sentence about all of it: {"title", "bad", "text"}."""
    by = {s["pid"]: s for s in found}
    waiting = [s for s in found if s["waits"]]
    if waiting:
        first = next((s for s in found if not s["waits"] and any(s["pid"] in w["waits"] for w in waiting)), None)
        if not first:
            return {"title": "A deadlock", "bad": True, "text": "They wait for each other, so nobody can ever go on. After one second, Postgres stops one of them."}
        n = first["name"]
        if first["state"].startswith("idle in transaction"):
            crowd = f"{len(waiting)} windows wait" if len(waiting) > 1 else f"{waiting[0]['name']} waits"
            return {"title": f"{crowd} for {n}", "bad": True, "text": f"{n} doesn't do anything, but its transaction is still open. After `COMMIT;` or `ROLLBACK;` in {n}, the others go on."}
        return {"title": f"{waiting[0]['name']} waits for {by[waiting[0]['waits'][0]]['name']}", "bad": True, "text": f"{n} is still working. When it's ready, the others go on."}
    if broken := next((s for s in found if s["state"] == "idle in transaction (aborted)"), None):
        return {"title": f"The transaction of {broken['name']} is broken", "bad": True, "text": "There was an error, so Postgres will throw all of it away. Write `ROLLBACK;` to start again."}
    if still := [s for s in found if s["state"] == "idle in transaction"]:
        names = " and ".join(s["name"] for s in still[:3])
        changed = any(h.startswith("has changed") for s in still for h in s["holds"])
        return {"title": f"{names} {'have an open transaction' if len(still) > 1 else 'has an open transaction'}", "bad": False,
                "text": "The changes aren't saved yet, and nobody else can see them." if changed else "Nothing has changed yet, and nobody waits."}
    if not any(s["name"].startswith("Terminal ") for s in found):
        return {"title": "The two terminals come here", "bad": False, "text": "Open them like in step 1, and you see them here after a second."}
    return {"title": "Nothing is open", "bad": False, "text": "Everything is saved, and nobody waits."}


def picture() -> dict:
    try:
        with connect() as conn:
            conn.execute("SET lock_timeout = '700ms'")
            if rows(conn, "SELECT to_regclass('wallet.accounts')")[0][0] is None:
                return {"error": "The wallets aren't in your database yet. Start with the program above."}
            found = sessions(conn)
            remember(found)
            try:
                wallets = [{"owner": o, "balance": float(b)} for o, b in rows(conn, "SELECT owner, balance FROM wallet.accounts WHERE account_id IN (%s, %s) ORDER BY account_id", (MIA, LEO))]
            except Exception:  # noqa: BLE001 - somebody has the whole table for itself
                wallets = []
            return {"sessions": found, "wallets": wallets, "says": says(found)}
    except DatabaseError as exc:
        return {"error": str(exc).split(". Is your database running?")[0] + ". Is it running?"}
    except Exception as exc:  # noqa: BLE001 - a picture must never stop the page
        return {"error": f"The game can't read your database: {str(exc).strip().splitlines()[0]}"}
