"""The game sees your work, second part: four tasks of Level 3 that happen inside the database (3.E, 3.T, 3.P and 3.F).

Like in sees.py, it only looks. Every session is read-only, and it never stands in a line for long: when another window has a table for itself, the game gives up
after half a second and looks again later. What only an `EXPLAIN` shows leaves nothing behind, so these steps have no line here.
"""
from __future__ import annotations

import re
from typing import Callable

from . import locks, parts, rules
from .checks import level3, level3_locks, level3_parts, level3_rules
from .checks.base import DatabaseError, connect, rows, scalar
from .sees import BEFORE, KEPT, Off, See, _bare_sql, _counts, _file, _has, odd, once, wait
from .tools import wallets
from .tools.page_views import MONTHS


def _ask(look: Callable):
    """What the database says, or Off with a sentence for the player."""
    _counts()               # it says in a good sentence when the database is off, and it doesn't wait for a closed door every time
    try:
        with connect() as conn:
            conn.execute("SET lock_timeout = '500ms'")
            return look(conn)
    except DatabaseError:
        raise Off("Your database is off. The lights above the guide say how to start it.") from None
    except Exception:  # noqa: BLE001 - a program is making the tables new right now, or a window has one for itself
        raise Off("Your tables are being changed right now.") from None


def _sql(name: str) -> tuple[str, See | None]:
    text, problem = _file(name)
    return " ".join(_bare_sql(text).split()), problem


def _again(tool: str) -> str:
    return f"`python -m datashift.tools.{tool}` puts everything back to the beginning."


# ---------------------------------------------------------------- 3.E

def indexes() -> dict[int, See]:
    name = level3.INDEX_FILE
    text, problem = _file(name)
    written = level3._in_file(text)

    def look(conn) -> tuple[dict, dict]:
        return level3._indexes(conn), {n: int(used) for n, used in rows(conn, "SELECT indexrelname, idx_scan FROM pg_stat_user_indexes WHERE schemaname = 'public' AND relname = 'bets'")}
    try:
        (have, used), off = _ask(look), None
    except Off as exc:
        have, used, off = {}, {}, odd(str(exc))

    def step(good: str | None, why: str, in_file: bool, missing: See) -> See | None:
        """An index that must be in the database and in the file. None: it's in both."""
        if good:
            return None if in_file else problem._replace(text=f"`{good}` is in your database. Its line must also be in your file. {problem.text}") if problem else \
                wait(f"`{good}` is in your database, but its line isn't in `{name}` yet.")
        if problem or not in_file:
            return problem or missing
        return off or (wait("The line is in your file. Now run it in DBeaver, in your `playline` database.") if why.startswith(("Run the `CREATE", "Look at the `WHERE`")) else odd(why))

    page, why = level3._for_page(have)
    first = [cols[:2] for cols in written]
    out = {2: step(page, why, ["player_id", "placed_at"] in first,
                   odd("The two columns are the other way round. The list must be sorted by the player first: `(player_id, placed_at)`.") if ["placed_at", "player_id"] in first else
                   wait(f"`{name}` has no `CREATE INDEX` for the start page yet.")) or See(True, f"`{page}` is in your database, and its line is in your file.")}
    load, why = level3._for_load(have)
    out[4] = step(load, why, any(cols[0] == "updated_at" for cols in written), wait("There's no index for your load yet. Look at its `WHERE`: which column does it compare?")) or (
        See(True, f"`{load}` is there, and Postgres has used it {used[load]:,} {'time' if used[load] == 1 else 'times'}.") if used.get(load) else
        wait(f"`{load}` is there, and Postgres hasn't used it yet. Run the `EXPLAIN` again, and then your load."))
    extra = next((n for n, cols in have.items() if cols[0] == "status"), None)
    if extra:
        BEFORE["3.E status"] = True
    twins = level3._not_needed(have)
    out[5] = off or (wait(f"`{extra}` is there. Look at the plan, and then remove the index again.") if extra else odd(f"One index is too many. {twins[0]}") if twins else
                     See(True, "The index on `status` is gone again.") if BEFORE.get("3.E status") else
                     wait("There's no index on `status` at the moment. (You've already removed it? Then tick this step yourself.)"))
    return out


# ---------------------------------------------------------------- 3.T

AB = ("Terminal A", "Terminal B")


def _wallets(conn) -> dict:
    if scalar(conn, "SELECT to_regclass('wallet.accounts') IS NOT NULL AND to_regclass('wallet.payouts') IS NOT NULL", ()) is not True:
        return {"there": False}
    found = locks.sessions(conn)
    locks.remember(found)
    purse = dict(rows(conn, "SELECT account_id, balance FROM wallet.accounts WHERE account_id IN (%s, %s)", (wallets.MIA, wallets.LEO)))
    out = {"there": True, "windows": found, "nameless": scalar(conn, "SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() AND application_name = 'psql'", ()),
           "mia": float(purse.get(wallets.MIA, 0)), "leo": float(purse.get(wallets.LEO, 0)),
           "deadlocks": scalar(conn, "SELECT deadlocks FROM pg_stat_database WHERE datname = current_database()", ()),
           "note": scalar(conn, "SELECT count(*) FROM pg_attribute WHERE attrelid = 'wallet.payouts'::regclass AND attname = 'note' AND NOT attisdropped", ()), "left": None, "sum": None}
    if (out["mia"], out["leo"]) == (100, 50):       # a fresh start: what happened in an earlier round doesn't count
        BEFORE["3.T deadlocks"] = out["deadlocks"]
        locks.SEEN.discard("broken")
    out["deadlocks"] -= min(BEFORE.get("3.T deadlocks", 0), out["deadlocks"])
    if not any(w["waits"] for w in found):          # never stand in a line that the player is looking at
        out["left"] = scalar(conn, "SELECT count(*) FROM wallet.payouts WHERE paid_at IS NULL", ())
        out["sum"] = float(scalar(conn, "SELECT sum(balance) FROM wallet.accounts WHERE account_id >= %s", (wallets.FIRST,)) or 0)
    return out


def _two_terminals(db: dict) -> See:
    names = [w["name"] for w in db["windows"] if w["name"] in AB]
    if twice := next((n for n in AB if names.count(n) > 1), None):
        return odd(f"Two windows have the name {twice[-1]}. Leave one of them with `\\q`, and start it with the other command.")
    if len(names) == 2:
        return See(True, "The wallets are there, and the game sees A and B.")
    if db["nameless"]:
        return odd("There's a `psql` without a name. Leave it with `\\q`, and start it with the whole command from this step: `PGAPPNAME` gives it its name.")
    if names:
        return wait(f"The game sees {names[0]}. {'Terminal B' if names[0] == AB[0] else 'Terminal A'} isn't there yet.")
    return wait("The wallets are there. Now open the two terminals: the game sees neither A nor B yet.")


def _payment(db: dict, open_: list[str], broken: str | None) -> See:
    mia, leo = db["mia"], db["leo"]
    if (mia, leo) == (100, 50):
        return wait("A has an open transaction, and for everybody else, Mia still has 100.00. Finish the payment in A, and then write `COMMIT;`." if open_ else
                    "Mia has 100.00 and Leo has 50.00, like at the beginning.")
    if (mia, leo) == (70, 50):
        return odd(f"Mia has 30 euros less, and Leo hasn't got them. So the first line was saved on its own: was there a `BEGIN;`? {_again('wallets')}")
    if (mia, leo) == (70, 80):
        if broken:
            return wait(f"The transaction of {broken} is broken. End it with `COMMIT;`, and read what Postgres answers.")
        if "broken" in locks.SEEN:
            return See(True, "Mia has 70.00 and Leo has 80.00, also after the payment that went wrong.")
        return wait("The payment is saved: Mia has 70.00 and Leo has 80.00. Now the second one, the one that goes wrong. (You've seen the `ROLLBACK` already? Then tick this step yourself.)")
    if leo == 80 and mia in (120, 50, 100, 30, 80):
        return See(True, "The payment is saved, and your wallets are already one step further.")
    if mia >= 570:
        return odd(f"Mia has {mia:.2f}, and nobody paid these 500 euros. So there was no `BEGIN;`, and each line was saved on its own. {_again('wallets')}")
    return odd(f"Mia has {mia:.2f} and Leo has {leo:.2f}. These numbers aren't in this guide. {_again('wallets')}")


def _lost_update(db: dict, open_: list[str], queue: list[dict]) -> See:
    mia = db["mia"]
    if db["leo"] != 80:
        return wait("First, Leo needs his 30 euros from step 2.")
    if mia == 80:
        return See(True, "Mia has 80.00, and this time, nothing is lost.")
    if queue:
        other = AB[0] if queue[0]["name"] == AB[1] else AB[1]
        return wait(f"{queue[0]['name']} waits for {other}. Write `COMMIT;` in {other[-1]}, and it goes on.")
    says = {70: "Mia has 70.00. Both windows need a `BEGIN;`, and then both read her balance." if len(open_) < 2 else "Both windows have read 70.00. Now both write their own number.",
            120: "Mia has 120.00, but only for a moment: B hasn't saved its number yet.",
            50: "Mia has 50.00, so the 50 euros that she won are lost. Now the repair: let the database calculate.",
            100: "Mia has 100.00: A has added its 50 euros. B still has to take its 20.",
            30: "Mia has 30.00: B has taken its 20 euros. A still has to add its 50."}
    return wait(says[mia]) if mia in says else odd(f"Mia has {mia:.2f}. This number isn't in this guide. {_again('wallets')}")


def _deadlock(db: dict, open_: list[str], queue: list[dict], broken: str | None) -> See:
    if db["deadlocks"] and not open_:
        return See(True, "There was a deadlock. Postgres stopped one window, and now nothing is open any more.")
    if db["deadlocks"] or broken:
        return wait(f"{broken or open_[0]} still has an open transaction. Write `ROLLBACK;` in both windows.")
    if queue:
        return wait(f"{queue[0]['name']} waits. Now the last line of the table, in the other window.")
    return wait("The game doesn't see a deadlock yet. It needs the six lines in exactly this order, and then up to ten seconds.")


def _dinner(db: dict, open_: list[str], queue: list[dict]) -> See:
    if db["note"]:
        return See(True, "`wallet.payouts` has its new column, and nobody waits.") if not queue else wait("The new column is there, but somebody still waits. Look at the picture.")
    if any(w["name"] not in AB for w in queue):
        return wait("DBeaver hangs, too. Press **Ctrl+C** in B, and it gets its rows.")
    if queue:
        return wait(f"{queue[0]['name']} waits. Now be the player, and ask for the payouts in DBeaver.")
    if open_:
        return wait(f"{open_[0]} has an open transaction. At the end of this step, it's gone, and `wallet.payouts` has a new column `note`.")
    return wait("`wallet.payouts` has no column `note` yet.")


def _bonuses(db: dict, open_: list[str]) -> See:
    text, problem = _file(level3_locks.FILE)
    if problem:
        return problem
    if gaps := _bare_sql(text).count("…"):
        return wait(f"`{level3_locks.FILE}` still has {'a gap' if gaps == 1 else f'{gaps} gaps'}: fill in each `…`.")
    if db["left"] is None:
        return wait("Somebody waits for a lock at the moment. Look at the picture.")
    start = sum(float(b) for i, _, b in wallets.accounts() if i >= wallets.FIRST)
    right = sum(wallets.right().values())
    if db["left"] and db["sum"] == start:
        return wait("Your file is ready. Test it in A, between `BEGIN;` and `ROLLBACK;`, and then send it to `psql`." if not open_ else f"{open_[0]} has an open transaction. Did you get {right:.2f}? Then write `ROLLBACK;`.")
    if db["left"]:
        return odd(f"{db['left']} bonuses are still waiting, but some wallets have already changed. {_again('wallets')}")
    if db["sum"] != right:
        return odd(f"Every bonus has a date now, but the wallets have {db['sum']:.2f} together, and it should be {right:.2f}. {_again('wallets')}")
    return wait(f"All bonuses are paid. Only {open_[0]} still has an open transaction: write `ROLLBACK;` in it.") if open_ else See(True, "All bonuses are paid, each of them exactly once.")


def two_windows() -> dict[int, See]:
    try:
        db = _ask(_wallets)
    except Off as exc:
        return {1: odd(str(exc))} | {n: once(odd(str(exc))) for n in (2, 3, 4, 5)} | {6: odd(str(exc))}
    if not db["there"]:
        none = wait("The wallets aren't in your database yet. The program in step 1 writes them.")
        return {n: once(none) for n in (1, 2, 3, 4, 5)} | {6: none}
    mine = [w for w in db["windows"] if w["name"] in AB]
    open_ = [w["name"] for w in mine if w["state"].startswith("idle in transaction") or w["waits"]]
    queue = [w for w in db["windows"] if w["waits"]]
    broken = next((w["name"] for w in mine if w["state"] == "idle in transaction (aborted)"), None)
    out = {1: _two_terminals(db), 2: _payment(db, open_, broken), 3: _lost_update(db, open_, queue), 4: _deadlock(db, open_, queue, broken), 5: _dinner(db, open_, queue)}
    return {n: s if s.done else once(s) for n, s in out.items()} | {6: _bonuses(db, open_)}


# ---------------------------------------------------------------- 3.P

def _views(conn) -> dict:
    there = scalar(conn, "SELECT to_regclass('log.page_views') IS NOT NULL", ())
    k = parts.kind(conn)
    # Counting a million rows takes a moment, so the game only does it again when something has been written
    mark = scalar(conn, "SELECT pg_current_wal_insert_lsn()::text", ())          # the place in Postgres' own log. It moves with every change
    if KEPT.get("3.P rows", (None,))[0] != (mark, there, k):
        old = rows(conn, "SELECT count(*), count(*) FILTER (WHERE viewed_at < '2026-02-01 00:00+00') FROM log.page_views")[0] if there else None
        per = dict(rows(conn, "SELECT c.relname, count(*) FROM log.views v JOIN pg_class c ON c.oid = v.tableoid GROUP BY 1")) if k == "p" else {}
        KEPT["3.P rows"] = ((mark, there, k), (old, per))
    old, per = KEPT["3.P rows"][1]
    return {"old": old, "kind": k, "split": parts.split_by(conn) if k == "p" else "", "parts": parts.found(conn) if k == "p" else [], "rows": per}


def _january(old) -> See:
    if not old:
        return once(wait("The page views aren't in your database yet. The program in step 1 writes them."))
    n, january = old
    later = sum(MONTHS.values()) - MONTHS["2026-01"]
    if n < later:
        return once(odd(f"There are only {n:,} rows left, so some of February is gone, too. Is the `+00` missing at the end of the time? {_again('page_views')}"))
    if january == MONTHS["2026-01"]:
        return once(wait(f"The {january:,} views of January are still there."))
    return once(odd(f"{january:,} views of January are still there. Is the `+00` missing at the end of the time? Run the `DELETE` again with it.")) if january else See(True, f"January is gone: {n:,} rows are left.")


def months() -> dict[int, See]:
    build, problem = _sql(level3_parts.BUILD)
    pieces = len(re.findall(r"\bPARTITION OF\b", build, re.I))
    try:
        db, off = _ask(_views), None
    except Off as exc:
        db, off = {"old": None, "kind": None, "split": "", "parts": [], "rows": {}}, odd(str(exc))
    old, found, per = db["old"], db["parts"], db["rows"]
    have = [p["month"] for p in found if p["month"]]
    strange = next((p for p in found if not p["month"] and not p["default"]), None)
    out = {1: once(off) if off else See(True, f"The page views are there: {old[0]:,} rows.") if old else once(wait("There's no table `log.page_views` in your database yet.")),
           2: once(off) if off else _january(old)}

    table = off or (None if db["kind"] == "p" else odd("`log.views` is an ordinary table, in one piece. Is `PARTITION BY RANGE (viewed_at)` at its end? `DROP TABLE log.views;`, and make it again.") if db["kind"] else
                    wait("Your file is saved. Now run both pieces in DBeaver, one after the other."))
    if not table and db["split"].upper() != "RANGE (VIEWED_AT)":
        table = odd(f"`log.views` is split by `{db['split']}`, and it should be `RANGE (viewed_at)`. `DROP TABLE log.views;`, and make it again.")
    if not table and strange:
        table = odd(f"`log.{strange['name']}` isn't exactly one month in UTC. {parts._strange(strange)}")
    out[3] = problem or (wait("The table in your file isn't made of parts yet. `PARTITION BY RANGE` is missing.") if not _has(build, r"\bPARTITION BY RANGE\b") else
                         wait("The table is in your file. Below it, the part for February is missing.") if not pieces else
                         table or (See(True, f"`log.views` is there, with {'its first part' if len(found) == 1 else f'{len(found)} parts'}.") if found else
                                   wait("`log.views` is there, but it has no part yet. Run the second piece, too.")))

    want = [m for m in MONTHS if m != "2026-01"]
    missing = [m for m in want if m not in have]
    views = sum(per.values())
    all_ = sum(MONTHS[m] for m in want)
    late = bool(have) and have[0] > want[0] and views > 0          # parts are dropped only after the rows are in
    out[4] = once(out[3]) if not out[3].done else \
        wait(f"Your file has {pieces} {'part' if pieces == 1 else 'parts'}, and it needs ten. Paste the nine lines at its end.") if pieces < len(want) else \
        See(True, "Every view is in the part of its month.") if views == all_ and not missing or late else \
        wait(f"{len(missing)} {'month is' if len(missing) == 1 else 'months are'} still missing in your database. Select the nine lines in DBeaver, and press **Alt+X**.") if missing else \
        wait("All ten parts are there, and they're empty. Now bring the rows over.") if not views else \
        odd(f"Your parts have {views:,} views together, and it should be {all_:,}. `DROP TABLE log.views;` throws them away, and your file makes them again.")
    out[4] = out[4] if out[4].done else once(out[4])

    final = want[-6:]
    keep = level3_parts.KEEP
    if table or not views:
        out[6] = once(off or wait("First, the views must be in their parts."))
    elif have in (final, keep):
        out[6] = See(True, f"Six months are left, with {views:,} views.")
    elif lost := next((m for m in final if m not in have and not (m == level3_parts.OLDEST and keep[-1] in have)), None):
        out[6] = once(odd(f"{level3_parts._name(lost)} is gone, too, and this month should stay. Drop the whole table, run your file again from the top, and bring the rows over once more."))
    else:
        out[6] = once(wait(f"February is still there, together with {len(have) - 1} other months." if want[0] in have else f"February is gone. There are still {len(have)} months, and the rule allows six."))

    night, problem = _sql(level3_parts.NIGHT)
    december = next((p for p in found if p["month"] == keep[-1]), None)
    twice = _has(night, r"\bCREATE TABLE IF NOT EXISTS\b") and _has(night, r"\bDROP TABLE IF EXISTS\b")
    out[7] = problem or (wait("The line that makes December is missing in your file.") if not _has(night, r"\bPARTITION OF\b") else
                         wait("December is in your file. The line that drops the oldest month is still missing.") if not _has(night, r"\bDROP TABLE\b|\bDETACH PARTITION\b") else
                         wait("Both lines are there, but they can't run twice yet. Each of them needs its small addition.") if not twice else
                         table or (wait("Your file is saved. Now run both lines in DBeaver.") if not december else
                                   wait("December is there. One month is too old now, and it's still there.") if level3_parts.OLDEST in have else
                                   wait("December is there, and it's empty. Let player 42 try again.") if not per.get(december["name"]) else
                                   See(True, "December has its first view, and six months are left.") if have == keep else
                                   odd(f"There are {len(have)} months, and there should be six: July to December.")))
    return out


# ---------------------------------------------------------------- 3.F

def _care(conn) -> dict:
    if not rules.kind(conn, "care.limits"):
        return {"there": False}
    log = rules.log(conn)
    day = (level3_rules.DAY,)
    return {"there": True, "limit": {p: float(e) for p, e in rows(conn, "SELECT player_id, daily_limit FROM care.limits WHERE player_id IN (42, 77, 78)")},
            "functions": {n for n, in rows(conn, "SELECT p.proname FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'care'")},
            "triggers": rules.triggers(conn), "log": log["count"] if log else None,
            "logged": bool(log and scalar(conn, "SELECT count(*) FROM care.limit_changes WHERE player_id = 42 AND old_limit = 5000", ())),
            # A ROLLBACK takes the lines back, but not their numbers
            "numbers": scalar(conn, "SELECT pg_sequence_last_value(pg_get_serial_sequence('care.limit_changes', 'change_id')::regclass)", ()) or 0 if log else 0,
            "code": scalar(conn, "SELECT prosrc FROM pg_proc WHERE oid = to_regproc('care.close_day')", ()) or "",
            "totals": rows(conn, "SELECT count(*), coalesce(sum(euros), 0) FROM care.daily_totals WHERE day = %s", day)[0],
            "day": rows(conn, "SELECT count(DISTINCT player_id), count(DISTINCT player_id) FILTER (WHERE status = 'paid'), sum(amount) FILTER (WHERE status = 'paid') FROM care.deposits WHERE paid_on = %s", day)[0],
            "report": rules.report(conn)}


def _log_step(sql: str, problem: See | None, db: dict, off: See | None) -> See:
    if problem:
        return problem
    for what, pattern in (("table for the log", r"CREATE TABLE (?:IF NOT EXISTS )?care\.limit_changes"), ("function `care.log_limit`", r"FUNCTION care\.log_limit"), ("trigger `log_limit`", r"TRIGGER log_limit")):
        if not _has(sql, pattern):
            return wait(f"The {what} is still missing in `{level3_rules.RULES}`.")
    if off:
        return off
    mine = next((t for t in db["triggers"] if t["function"] == "log_limit"), None)
    if db["log"] is None:
        return wait("Your file is saved. Now run its three pieces in DBeaver. The table comes first.")
    if "log_limit" not in db["functions"]:
        return wait("The table for the log is in your database. Now run the function, from its first line to `$$;`.")
    if not mine:
        return wait("The function is in your database, but nobody calls it yet. Run the trigger, too.")
    if mine["before"] or not mine["each"]:
        return odd("Your trigger runs before the change is saved. For the log, it should be `AFTER UPDATE`." if mine["before"] else "In your trigger, `FOR EACH ROW` is missing, so it doesn't know `OLD` and `NEW`.")
    if not db["log"]:
        return wait("The trigger works from now on. Give player 42 the right limit back, and look at the log.")
    if db["log"] >= 5000:
        return odd(f"The log has {db['log']:,} lines, so the change of all limits was saved. Was there a `BEGIN;` before it, and a `ROLLBACK;` after it? {_again('limits')} Then run your file again.")
    if db["numbers"] < 5000:
        return wait(f"The log has {db['log']} {'line' if db['log'] == 1 else 'lines'}. Now try the four lines that change many rows at once.")
    return See(True, "Your log writes itself, and the `ROLLBACK` has taken 5,000 lines back.")


def _guard_step(sql: str, problem: See | None, db: dict, off: See | None) -> See:
    if problem:
        return problem
    if not _has(sql, r"FUNCTION care\.guard_limit"):
        return wait("The function `care.guard_limit` is still missing in your file.")
    if not _has(sql, r"TRIGGER guard_limit"):
        return wait("The function is in your file. Below it, your own trigger is missing.")
    if off:
        return off
    mine = next((t for t in db["triggers"] if t["function"] == "guard_limit"), None)
    if "guard_limit" not in db["functions"] or not mine:
        return wait("Your file is saved. Now run the trigger in DBeaver, too." if "guard_limit" in db["functions"] else "Your file is saved. Now run the function and the trigger in DBeaver.")
    if not mine["before"]:
        return odd("Your trigger runs after the row is saved, and then it's too late to change it. Write `BEFORE UPDATE`, and run it again.")
    if not mine["each"]:
        return odd("In your trigger, `FOR EACH ROW` is missing, so it doesn't know `OLD` and `NEW`.")
    first, second = db["limit"].get(77), db["limit"].get(78)
    if first == 500:
        return odd("Player 77 has a limit of 500, so nobody said no. Was the limit lowered to 20 after the trigger was there? Try both lines again.")
    if first != 20:
        return wait(f"The rule is in your database. Player 77 has a limit of {first:g}. Now lower it to 20.")
    return See(True, "Player 77 still has 20, and player 78 has 80. Your rule works.") if second == 80 else wait("Player 77 has 20 now. Try to raise it to 500, and then raise the limit of player 78 to 80.")


def _body(text: str) -> str:
    """The program between the two `$$`, in one line."""
    m = re.search(r"(\$\w*\$)(.*?)\1", text, re.S)
    return " ".join((m[2] if m else "").split())


def _close_step(db: dict, off: See | None) -> See:
    text, problem = _file(level3_rules.CLOSE)
    sql = _bare_sql(text)
    if off:
        return off if not problem else problem if problem.odd else off
    (lines, euros), (all_, paid, right) = db["totals"], db["day"]
    code = _bare_sql(db["code"])
    mine = " ".join(code.split()) != " ".join(_bare_sql(_viktor()).split())
    if lines == paid and euros == right:
        if problem:
            return problem
        return See(True, f"{lines:,} rows and €{euros:,.0f}: your procedure is right.") if _body(text) == " ".join(db["code"].split()) else \
            odd("The totals are right, but the procedure in your database isn't the one in your file. Run your file once more.")
    if not mine:
        if not problem and _has(" ".join(sql.split()), r"\bDELETE\b"):
            return wait("Your file is saved. Now run it in DBeaver: your database still has Viktor's version.")
        if lines <= all_:
            return wait("There are no totals for 30 November yet. Call Viktor's procedure." if not lines else f"Viktor's procedure has run once: {lines:,} rows. Now call it a second time.")
        if problem and problem.odd:
            return problem
        return wait(f"{lines:,} rows: everything is there twice. Now repair the procedure in `{level3_rules.CLOSE}`." if problem else "Your file doesn't delete anything yet. That's the first of the two repairs.")
    if not lines:
        return wait("Your own procedure is in the database. Now call it.")
    if lines == all_ and not _has(code, r"\bstatus\b"):
        return odd(f"It can run twice now, but {lines:,} rows are too many: some of these deposits never arrived.")
    return wait(f"Your own procedure is in the database. Now call it: there are still {lines:,} rows for 30 November.")


def _viktor() -> str:
    from .tools.limits import PROCEDURE
    return PROCEDURE.split("$$")[1]


def _report_step(db: dict, off: See | None) -> See:
    sql, problem = _sql(level3_rules.REPORT)
    if problem:
        return problem
    if not _has(sql, r"CREATE MATERIALIZED VIEW (?:IF NOT EXISTS )?care\.limit_report"):
        return odd(f"`{level3_rules.REPORT}` should begin with `CREATE MATERIALIZED VIEW care.limit_report AS`.")
    if not _has(sql, r"\bSELECT\b"):
        return wait("The first line is there. Now put the whole query behind it.")
    if off:
        return off
    got = db["report"]
    if got["kind"] != "m":
        return wait("Your file is saved. Now run it in DBeaver.") if not got["kind"] else \
            odd("`care.limit_report` is a normal view, so it runs the query every time. `DROP VIEW care.limit_report;`, and make it again with the word `MATERIALIZED`." if got["kind"] == "v" else
                "`care.limit_report` is a table, and nobody can refresh it. Drop it, and run your file.")
    if got["note"]:
        return odd(got["note"])
    new = next((d for d in got["days"] if d["day"] == level3_rules.NEXT), None)
    if not new:
        return wait("The report is stored. Now it's 1 December: let player 7 pay something in.")
    if new["kept"] != new["now"]:
        return wait("Player 7 has paid on 1 December, and the report doesn't know it yet. Bring it up to date.")
    if not got["unique"]:
        return wait("The report is up to date. Now the last part: it needs a unique index.")
    return See(True, "The report is up to date, and people can read it during a `REFRESH`.") if _has(sql, r"CREATE UNIQUE INDEX") else wait("The unique index is in your database, but its line isn't in your file yet.")


def limits_() -> dict[int, See]:
    try:
        db, off = _ask(_care), None
    except Off as exc:
        db, off = {}, odd(str(exc))
    if not off and not db["there"]:
        off = wait("The limits aren't in your database yet. The program in step 1 writes them.")
    sql, problem = _sql(level3_rules.RULES)
    out = {1: off or (See(True, "Player 42 has a limit of 5,000, and nobody knows who did it.") if db["limit"].get(42) == 5000 else
                      See(True, "Player 42 had a limit of 5,000 for some time. Your own log says so.") if db["logged"] else
                      wait(f"The limits are there, and player 42 has {db['limit'].get(42, 0):g}. Now change it to 5,000.")),
           2: _log_step(sql, problem, db, off), 3: _guard_step(sql, problem, db, off), 4: _close_step(db, off)}
    return {n: s if s.done else once(s) for n, s in out.items()} | {5: _report_step(db, off)}
