"""The check of task 3.F: a log that writes itself, a rule that says no, a repaired procedure, and a stored report.

The player's own database is only read. If the three files really work, only a rehearsal can show. It takes place in a small empty database next to it, like in 3.T.
"""
from __future__ import annotations

from .. import rules
from ..paths import ROOT
from ..tools import limits
from .base import Report, rows, scalar
from .level1 import _db
from .level3_locks import NoStage, Stage, _left_open, run, statements

RULES, CLOSE, REPORT = "sql/3.F_rules.sql", "sql/3.F_close_day.sql", "sql/3.F_report.sql"
DAY, NEXT = limits.LAST_DAY, "2026-12-01"
AGAIN = "Run `python -m datashift.tools.limits` to start from the beginning"
OLD_TIME = "2026-08-01 12:00+00"
# (player, limit) and (player, amount, status, day). Player 1 reaches the limit on the first day, and 3 only with a deposit that failed
PLAYERS = [(1, 50), (2, 100), (3, 20)]
DEPOSITS = [(1, 30, "paid", DAY), (1, 20, "paid", DAY), (2, 40, "paid", DAY), (3, 20, "failed", DAY), (2, 15, "failed", DAY), (2, 100, "paid", "2026-11-29"), (3, 5, "paid", "2026-11-29")]
TOTALS = {DAY: {1: 50, 2: 40}, "2026-11-29": {2: 100, 3: 5}}
SHOWN = {DAY: (2, 90, 1), "2026-11-29": (2, 105, 1)}         # players, euros, at_limit


class Rehearsal(Stage):
    SETUP = "CREATE SCHEMA care;" + limits.CREATE

    def fill(self) -> None:
        with self.db.cursor() as cur:
            cur.executemany("INSERT INTO care.limits VALUES (%s, %s, %s)", [(p, euros, OLD_TIME) for p, euros in PLAYERS])
            cur.executemany("INSERT INTO care.deposits (player_id, amount, status, paid_on) VALUES (%s, %s, %s, %s)", DEPOSITS)

    def start(self) -> None:
        """The limits as at the beginning, and an empty log. The triggers don't see it."""
        self.db.execute("ALTER TABLE care.limits DISABLE TRIGGER USER")
        for p, euros in PLAYERS:
            self.db.execute("UPDATE care.limits SET daily_limit = %s, changed_at = %s WHERE player_id = %s", (euros, OLD_TIME, p))
        self.db.execute("ALTER TABLE care.limits ENABLE TRIGGER USER")
        if rules.log(self.db) is not None:
            self.db.execute("DELETE FROM care.limit_changes")

    def change(self, player: int, euros: int):
        """One UPDATE. Returns its error, or None."""
        first = run(self.db, [f"UPDATE care.limits SET daily_limit = {euros} WHERE player_id = {player}"])
        return first and first[1]

    def limit(self, player: int) -> float:
        return float(scalar(self.db, "SELECT daily_limit FROM care.limits WHERE player_id = %s", (player,)))

    def log(self) -> list[tuple]:
        return [(p, float(a), float(b)) for p, a, b in rows(self.db, "SELECT player_id, old_limit, new_limit FROM care.limit_changes ORDER BY change_id")]


def _first(exc) -> str:
    return str(exc).strip().splitlines()[0]


def _why(name: str, first) -> str:
    statement, exc = first
    start = " ".join(statement.split())
    return f"In `{name}`, this stops with an error: `{start[:80].replace('`', chr(39))}{'…' if len(start) > 80 else ''}`. Postgres says: {_first(exc)}"


def _text(rep: Report, name: str, label: str) -> str | None:
    path = ROOT / name
    text = path.read_text(encoding="utf-8-sig", errors="replace") if path.is_file() else ""
    ok = bool(statements(text))
    rep.check(label, ok, "" if ok else f"`{name}` is still empty. Did you save it? (**Ctrl+S**)" if path.is_file() else f"Create `{name}`")
    return text if ok else None


def _runs(rep: Report, stage: Stage, name: str, text: str, label: str) -> bool:
    first = run(stage.db, statements(text))
    open_ = _left_open(stage.db)
    return rep.check(label, not first and not open_, _why(name, first) if first else "There's a `BEGIN;` without a `COMMIT;` in it" if open_ else "")


# ---------------------------------------------------------------- the player's own database

def _own(rep: Report, conn) -> bool:
    there = rules.kind(conn, "care.limits") == "r" and rules.kind(conn, "care.deposits") == "r"
    if not there:
        rep.fail("The limits are in your database", "Run `python -m datashift.tools.limits` in the VS Code terminal")
        return False
    found = rules.triggers(conn)
    off = next((t["name"] for t in found if not t["on"]), None)
    after, before = any(not t["before"] for t in found), any(t["before"] for t in found)
    rep.check("Two triggers look after `care.limits`", before and after and not off, "" if before and after and not off else
              f"The trigger `{off}` is switched off. `ALTER TABLE care.limits ENABLE TRIGGER {off};` switches it on" if off else
              "There's none yet. Run your `sql/3.F_rules.sql` in DBeaver" if not found else
              "The one with `BEFORE UPDATE` is missing. It's the trigger of step 3" if after else "The one with `AFTER UPDATE` is missing. It's the trigger of step 2")
    seen = rules.log(conn)
    n = seen["count"] if seen else 0
    rep.check("The log has seen your changes", n > 0, f"{n} {'line' if n == 1 else 'lines'} in `care.limit_changes`" if n else
              "`care.limit_changes` is still empty. Change a limit in DBeaver, like in step 2" if seen else "There's no table `care.limit_changes` with the columns of step 2")
    got = {p: float(e) for p, e in rows(conn, "SELECT player_id, sum(euros) FROM care.daily_totals WHERE day = %s GROUP BY player_id", (DAY,))}
    lines = scalar(conn, "SELECT count(*) FROM care.daily_totals WHERE day = %s", (DAY,))
    right = {p: float(e) for p, e in rows(conn, "SELECT player_id, sum(amount) FROM care.deposits WHERE paid_on = %s AND status = 'paid' GROUP BY player_id", (DAY,))}
    rep.check("The totals of 30 November are right", got == right and lines == len(right), f"{lines:,} players" if got == right and lines == len(right) else
              f"There are none yet. Run `CALL care.close_day('{DAY}');`" if not lines else
              f"There are {lines:,} rows, and there should be {len(right):,}. Run your repaired procedure, and then `CALL care.close_day('{DAY}');`")
    _own_report(rep, conn)
    return True


def _own_report(rep: Report, conn) -> None:
    label = "The report is stored, and up to date"
    got = rules.report(conn)
    if got["kind"] != "m":
        rep.fail(label, "There's no materialized view `care.limit_report` yet" if not got["kind"] else
                 "`care.limit_report` is a normal view. It keeps the query, and not the result. Drop it (`DROP VIEW care.limit_report;`), and write `CREATE MATERIALIZED VIEW`" if got["kind"] == "v" else
                 "`care.limit_report` is a table. Nobody can refresh it. Drop it, and write `CREATE MATERIALIZED VIEW`")
        return
    if got["note"]:
        rep.fail(label, got["note"])
        return
    old = next((d for d in got["days"] if d["now"] != (d["kept"] or 0)), None)
    first = any(d["day"] == NEXT for d in got["days"])
    rep.check(label, not old and first, "" if not old and first else
              f"On {old['day']}, €{old['now']:,.2f} were paid in, and the report says €{old['kept'] or 0:,.2f}. Run the `REFRESH`" if old else "The deposit of player 7 from 1 December is missing. It's in step 5")
    rep.check("People can read it during a refresh", got["unique"], "" if got["unique"] else "`REFRESH … CONCURRENTLY` needs a unique index on the report. Which column is different in every row?")


# ---------------------------------------------------------------- the rehearsal

def _rules(rep: Report, stage: Rehearsal, text: str) -> None:
    if not _runs(rep, stage, RULES, text, f"`{RULES}` runs from the first line to the last one"):
        return
    label = "Every change of a limit gets one line in the log"
    if rules.log(stage.db) is None:
        rep.fail(label, f"After `{RULES}`, there's no table `care.limit_changes` with the columns of step 2")
        return
    stage.start()
    errors = [stage.change(1, 40), stage.change(2, 90)]
    got, want = stage.log(), [(1, 50.0, 40.0), (2, 100.0, 90.0)]
    ok = not any(errors) and got == want
    if not rep.check(label, ok, "" if ok else f"A lower limit must always work, but the game got an error: {_first(next(filter(None, errors)))}" if any(errors) else
                     "The game changed two limits, and the log is empty. Is the trigger of step 2 in the file?" if not got else
                     f"The game changed two limits, and the log has {len(got)} lines" if len(got) != 2 else
                     "Old and new are mixed up. `OLD` is the row before the change, and `NEW` is the row after it" if [(p, b, a) for p, a, b in got] == want else
                     f"Player 1 went from €50 to €40, and the log says: player {got[0][0]}, from €{got[0][1]:g} to €{got[0][2]:g}"):
        return
    stage.start()
    run(stage.db, ["UPDATE care.limits SET daily_limit = daily_limit"])
    same = len(stage.log())
    rep.check("An `UPDATE` that changes nothing writes nothing", not same, "" if not same else "The limits stayed the same, and the log has new lines. That's the job of `WHEN (OLD.daily_limit <> NEW.daily_limit)`")

    stage.start()
    stage.change(1, 40)
    error = stage.change(1, 500)
    moved = str(scalar(stage.db, "SELECT changed_at > now() - interval '1 hour' FROM care.limits WHERE player_id = 1", ())) == "True"
    no = error is not None and stage.limit(1) == 40
    if not rep.check("Nobody can raise a limit in the first 24 hours after a change", no, "" if no else
                     "The game lowered a limit and raised it a moment later. That worked, but it shouldn't. " + (
                         "`changed_at` still has the old time: is there `BEFORE UPDATE` in the trigger, and `NEW.changed_at := now();` in the program?" if not moved else
                         "Is the trigger `guard_limit` in the file, and does its program `RAISE EXCEPTION`?")):
        return
    lower = stage.change(1, 30)
    after = stage.change(2, 120)
    ok = not lower and not after and stage.limit(1) == 30 and stage.limit(2) == 120
    if not rep.check("Lowering always works, and raising works after 24 hours", ok, "" if ok else
                     f"The game lowered the same limit again, and got an error: {_first(lower)}" if lower else
                     f"The last change was months ago, and raising the limit still gave an error: {_first(after)}" if after else
                     "There was no error, but the new limit wasn't saved. Does the program end with `RETURN NEW;`?"):
        return
    again = run(stage.db, statements(text))
    _left_open(stage.db)
    rep.check("The file can run twice", not again, "" if not again else _why(RULES, again) + ". Did you write `CREATE OR REPLACE` and `IF NOT EXISTS`?")


def _close(rep: Report, stage: Rehearsal, text: str) -> None:
    if not _runs(rep, stage, CLOSE, text, f"`{CLOSE}` runs without an error"):
        return
    call = [f"CALL care.close_day('{DAY}')"]
    stage.db.execute("DELETE FROM care.daily_totals")
    run(stage.db, ["CALL care.close_day('2026-11-29')"])
    first = run(stage.db, call)
    label = "The procedure counts only what was paid"
    if first:
        rep.fail(label, _why(CLOSE, first))
        return

    def totals() -> dict:
        out: dict = {}
        for day, p, euros in rows(stage.db, "SELECT day::text, player_id, euros FROM care.daily_totals ORDER BY 1, 2"):
            out.setdefault(day, []).append((p, float(euros)))
        return out

    want = {day: sorted((p, float(e)) for p, e in per.items()) for day, per in TOTALS.items()}
    got = totals()
    if not rep.check(label, got == want, "" if got == want else
                     "It wrote nothing for the day. Is the `INSERT` still there, after the `DELETE`?" if not got.get(DAY) else
                     "It deletes the other days, too. Only the rows of `the_day` may go" if not got.get("2026-11-29") else
                     "Deposits that failed are in the totals, too. Look at the column `status`" if any(p == 3 for p, _ in got[DAY]) or dict(got[DAY]).get(2) == 55 else
                     f"On a day with three paid deposits, player 1 paid €50 and player 2 paid €40. Your procedure says: {', '.join(f'player {p} €{e:g}' for p, e in got[DAY])}"):
        return
    again = run(stage.db, call)
    got = totals()
    rep.check("It can run twice", not again and got == want, "" if not again and got == want else _why(CLOSE, again) if again else
              "After the second run, the rows of the day are there twice. Delete them first, and then insert them")


def _report(rep: Report, stage: Rehearsal, text: str) -> None:
    if not _runs(rep, stage, REPORT, text, f"`{REPORT}` runs without an error"):
        return
    label = "The file makes the report with the right numbers"
    if rules.kind(stage.db, "care.limit_report") != "m":
        rep.fail(label, f"After `{REPORT}`, there's no materialized view `care.limit_report`")
        return
    try:
        got = {str(d): (n, float(e), a) for d, n, e, a in rows(stage.db, "SELECT day, players, euros, at_limit FROM care.limit_report")}
    except Exception as exc:  # noqa: BLE001 - other columns than in the guide
        rep.fail(label, f"It needs the columns `day`, `players`, `euros` and `at_limit`. Postgres says: {_first(exc)}")
        return
    bad = next((d for d in SHOWN if got.get(d) != SHOWN[d]), None)
    if not rep.check(label, not bad, "" if not bad else f"On a small test day, {SHOWN[bad][0]} players paid €{SHOWN[bad][1]}, and {SHOWN[bad][2]} of them reached the limit. " + (
            f"Your report says: {got[bad][0]} players, €{got[bad][1]:g}, and {got[bad][2]} at the limit" if bad in got else "Your report doesn't have this day")):
        return
    first = run(stage.db, ["REFRESH MATERIALIZED VIEW CONCURRENTLY care.limit_report"])
    rep.check("The unique index is in the file, too", not first, "" if not first else f"`REFRESH … CONCURRENTLY` doesn't work after `{REPORT}`. Put the `CREATE UNIQUE INDEX` at its end")


def rules_check(ctx) -> Report:
    rep = Report()
    conn = _db(rep)
    if not conn:
        return rep
    with conn:
        if not _own(rep, conn):
            return rep
    texts = [_text(rep, name, label) for name, label in (
        (RULES, f"The log and the rule are in `{RULES}`"), (CLOSE, f"The repaired procedure is in `{CLOSE}`"), (REPORT, f"The report is in `{REPORT}`"))]
    if not any(texts):
        return rep
    try:
        with Rehearsal() as stage:
            stage.fill()
            for text, test in zip(texts, (_rules, _close, _report)):
                if text:
                    test(rep, stage, text)
                    stage.start()           # the first one has changed the limits, and the report reads them
    except NoStage as exc:
        rep.fail("The game can try your files in a small empty database", f"It couldn't make one: {exc}")
    return rep
