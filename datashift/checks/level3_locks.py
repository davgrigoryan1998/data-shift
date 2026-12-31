"""The check of task 3.T: a job that pays bonuses into wallets. Each bonus exactly once, also after a crash, and with two jobs at the same time.

Only a rehearsal can show that. So the game makes a small empty database next to the player's one, runs the file there, and deletes it again.
From the player's own database, it only reads.
"""
from __future__ import annotations

import os
import random
import re
import threading
import time

from .. import locks, sqlerrors
from ..paths import ROOT
from ..tools import wallets
from .base import Report, answers, conn_params, rows
from .level1 import _db

FILE = "sql/3.T_pay_bonuses.sql"
START = {101: 10, 102: 20, 103: 30, 104: 40, 105: 50}
# (payout_id, account_id, amount, already paid). 102 waits for the same amount twice, and 104 gets nothing.
BONUSES = [(1, 103, 7, True), (2, 101, 5, False), (3, 102, 10, False), (4, 102, 10, False), (5, 103, 15, False), (6, 104, 8, True), (7, 105, 20, False)]
OLD_DAY = "2026-08-10 09:00+00"
RIGHT = {who: euros + sum(a for _, w, a, paid in BONUSES if w == who and not paid) for who, euros in START.items()}
LATE, LATE_FOR, LATE_EUROS = 99, 104, 3            # a bonus that arrives while the job is running
AGAIN = "Run `python -m datashift.tools.wallets` to start from the beginning, and then your file once"


class NoStage(Exception):
    """The game can't make its small database here. The text says why."""


class Stage:
    """A small database for the rehearsal. It lives for some seconds."""
    SETUP = "CREATE SCHEMA wallet;" + wallets.CREATE

    def __enter__(self) -> Stage:
        import psycopg
        self.p, self.name, self.open = conn_params(), f"datashift_check_{os.getpid()}_{random.randrange(10**6)}", []
        answers(self.p)          # it finds the address that works, so no connection waits for the other one
        try:
            self.admin = psycopg.connect(**self.p, autocommit=True)
        except psycopg.Error as exc:
            raise NoStage(str(exc).strip().splitlines()[0]) from exc
        try:
            self.admin.execute(f"CREATE DATABASE {self.name}")
            self.db = self.connect()
            self.db.execute(self.SETUP)
        except psycopg.Error as exc:
            self.__exit__()
            raise NoStage(str(exc).strip().splitlines()[0]) from exc
        return self

    def __exit__(self, *_exc) -> None:
        import psycopg
        for c in self.open:
            c.close()
        try:
            self.admin.execute(f"DROP DATABASE IF EXISTS {self.name} WITH (FORCE)")
        except psycopg.Error:
            pass
        self.admin.close()

    def connect(self):
        import psycopg
        conn = psycopg.connect(**{**self.p, "dbname": self.name}, autocommit=True, options="-c statement_timeout=8000")
        self.open.append(conn)
        return conn

    def fresh(self, *rules: str) -> None:
        """Everything as at the beginning. `rules` are constraints that make one statement of the job fail."""
        self.db.execute("DROP TABLE IF EXISTS wallet.payouts, wallet.accounts CASCADE;" + wallets.CREATE)
        with self.db.cursor() as cur:
            cur.executemany("INSERT INTO wallet.accounts VALUES (%s, %s, %s)", [(i, f"player_{i}", b) for i, b in START.items()])
            cur.executemany("INSERT INTO wallet.payouts VALUES (%s, %s, %s, '2026-08-03 09:00+00', %s)", [(n, w, a, OLD_DAY if paid else None) for n, w, a, paid in BONUSES])
        for rule in rules:
            self.db.execute(rule)

    def money(self) -> dict[int, float]:
        return {i: float(b) for i, b in rows(self.db, "SELECT account_id, balance FROM wallet.accounts")}

    def waiting(self) -> set[int]:
        return {i for i, in rows(self.db, "SELECT payout_id FROM wallet.payouts WHERE paid_at IS NULL")}


def statements(text: str) -> list[str]:
    """The file, cut at every `;` that isn't in a text, in a comment or between two `$$`."""
    inside = [m.span() for m in re.finditer(r"(\$\w*\$).*?\1", text, re.S)]
    ends = [t.a for t in sqlerrors.tokens(text) if t.text == ";" and not any(a < t.a < b for a, b in inside)]
    parts = [text[a:b] for a, b in zip([0, *(e + 1 for e in ends)], [*ends, len(text)])]
    return [p.strip() for p in parts if sqlerrors.tokens(p)]


def run(conn, sql: list[str]) -> tuple[str, Exception] | None:
    """Like psql: after an error, it goes on with the next statement. Returns the first error and its statement."""
    import psycopg
    first = None
    for s in sql:
        try:
            conn.execute(s)
        except psycopg.Error as exc:
            first = first or (s, exc)
            if conn.closed:
                break
    return first


def _left_open(conn) -> bool:
    """Is there a BEGIN without an end? When the file is over, Postgres throws such a transaction away, and so does this."""
    if conn.closed or not conn.info.transaction_status:
        return False
    conn.rollback()
    return True


def _word(s: str) -> str:
    toks = sqlerrors.tokens(s)
    return toks[0].up if toks else ""


def _ends(s: str) -> bool:
    return _word(s) in ("COMMIT", "END")


def _why_wrong(stage: Stage) -> str:
    """What the usual mistakes do with the five wallets."""
    got, left = stage.money(), stage.waiting()
    if got == START and not left:
        return "The bonuses have a date now, but no money arrived. Your job looks for the waiting ones after it has already marked them. Keep them with `RETURNING`"
    if got == START:
        return "No wallet has changed. Is there a `COMMIT;` at the end, and does your `UPDATE` find the bonuses without a `paid_at`?"
    if set(got) != set(START):
        return "Some wallets are gone, or there are new ones. The job must only change `balance`"
    if any(b == 0 or b < START[i] for i, b in got.items()):
        return "A wallet has less money than before. `balance` has to become the old balance plus the bonus"
    if got[104] > START[104] or got[103] in (37, 52):
        return "A bonus that was paid in August was paid again. Only the ones where `paid_at IS NULL` are waiting"
    if got[102] == START[102] + 10:
        return "A wallet with two bonuses got only one of them. `UPDATE … FROM` uses only one row for each wallet, so add up the bonuses first, with `sum` and `GROUP BY`"
    if left:
        return "The money is in the wallets, but some bonuses still have no date in `paid_at`"
    wrong = next(i for i in RIGHT if got[i] != RIGHT[i])
    return f"A wallet had €{START[wrong]}, and €{RIGHT[wrong] - START[wrong]} were waiting for it. After your job, it has €{got[wrong]:g}"


def _half(stage: Stage) -> str:
    """After a crash: what's half done? An empty text if nothing is."""
    got, left = stage.money(), stage.waiting()
    all_waiting = {n for n, _, _, paid in BONUSES if not paid}
    if got == START and left == all_waiting:
        return ""
    if got != START and left == all_waiting:
        return "The money was already in the wallets, but all bonuses were still waiting. So the next run pays them again"
    if got == START:
        return "The bonuses had a date in `paid_at`, but the money never arrived. No run will ever pay them"
    return "Some wallets and some bonuses had changed, and others hadn't"


def _crash(stage: Stage, sql: list[str]) -> str:
    # First the wallets make trouble, and then the bonuses
    for rule in ("ALTER TABLE wallet.accounts ADD CONSTRAINT crash CHECK (account_id <> 105 OR balance = 50)",
                 "ALTER TABLE wallet.payouts ADD CONSTRAINT crash CHECK (payout_id <> 7 OR paid_at IS NULL)"):
        stage.fresh(rule)
        conn = stage.connect()
        run(conn, sql)
        _left_open(conn)
        conn.close()
        if why := _half(stage):
            return why
    return ""


def _body(sql: list[str]) -> tuple[list[str], list[str]]:
    """The job up to the moment before its last COMMIT, and what comes after that. Without BEGIN, it's one statement, and it gets one."""
    last = next((i for i in range(len(sql) - 1, -1, -1) if _ends(sql[i])), None)
    if last is None:
        return ["BEGIN", *sql], ["COMMIT"]
    return sql[:last], sql[last:]


def _together(stage: Stage, sql: list[str]) -> str:
    """The first job has done everything, but it hasn't said COMMIT yet. At this moment, a second one starts."""
    stage.fresh()
    a, b = stage.connect(), stage.connect()
    before, after = _body(sql)
    run(a, before)
    second = threading.Thread(target=lambda: (run(b, sql), _left_open(b)), daemon=True)
    second.start()
    end = time.monotonic() + 2
    while second.is_alive() and time.monotonic() < end and not rows(stage.db, "SELECT cardinality(pg_blocking_pids(%s))", (b.info.backend_pid,))[0][0]:
        time.sleep(0.02)
    run(a, after)
    second.join(10)
    a.close()
    b.close()
    got = stage.money()
    if any(got[i] > RIGHT[i] for i in RIGHT):
        return "The second job paid the same bonuses again. It had already chosen them before the first one was ready. Take the bonuses first, with an `UPDATE` that sets `paid_at`, and pay only what this `UPDATE` gives back with `RETURNING`"
    return "" if got == RIGHT and not stage.waiting() else "After both jobs, some bonuses weren't paid"


def _late(stage: Stage, sql: list[str]) -> str:
    """While the job is running, a new bonus arrives. It has to be paid, or it has to wait, but not get lost."""
    import psycopg
    for n in range(1, len(sql)):
        stage.fresh()
        conn = stage.connect()
        run(conn, sql[:n])
        stage.db.execute("SET lock_timeout = '300ms'")
        try:
            stage.db.execute("INSERT INTO wallet.payouts VALUES (%s, %s, %s, now(), NULL)", (LATE, LATE_FOR, LATE_EUROS))
            came = True
        except psycopg.errors.LockNotAvailable:
            came = False            # the job holds the table, so nothing can arrive now. That's fine, too
        finally:
            stage.db.execute("SET lock_timeout = 0")
        run(conn, sql[n:])
        _left_open(conn)
        conn.close()
        if came and (LATE in stage.waiting()) != (stage.money()[LATE_FOR] == START[LATE_FOR]):
            return "A new bonus arrived while your job was running. It got a date in `paid_at`, but no money. Pay exactly the bonuses that you mark, with `RETURNING`"
    return ""


def _rehearse(rep: Report, text: str) -> None:
    sql = statements(text)
    if any(p.startswith("\\") for p in sql):
        rep.fail("The file is only SQL", "Commands with a `\\` only work in `psql`. Leave only the SQL in the file")
        return
    with Stage() as stage:
        stage.fresh()
        conn = stage.connect()
        error, forgot = run(conn, sql), _left_open(conn)
        if error:
            s, exc = error
            rep.fail("The job runs without an error", str(exc).strip().splitlines()[0], sqlerrors.explain(s, exc, sqlerrors.tables_of(stage.db)))
            return
        if forgot:
            rep.fail("The job saves its work", "There's a `BEGIN`, but no `COMMIT;` after it. At the end of the file, Postgres throws everything away")
            return
        ok = stage.money() == RIGHT and not stage.waiting()
        if not rep.check("Every waiting bonus gets into its wallet, exactly once", ok, "" if ok else _why_wrong(stage)):
            return
        old = rows(stage.db, "SELECT count(*) FROM wallet.payouts WHERE payout_id IN (1, 6) AND paid_at = %s", (OLD_DAY,))[0][0]
        if old < 2:
            rep.fail("Old bonuses keep their date", "The job writes a new date into bonuses that were paid in August. Only change the ones where `paid_at IS NULL`")
            return
        run(conn, sql)
        _left_open(conn)
        ok = stage.money() == RIGHT
        if not rep.check("A second run pays nothing", ok, "" if ok else "After the second run, some wallets had more money. Which bonuses does your job take?"):
            return
        why = _crash(stage, sql)
        if not rep.check("A crash in the middle leaves nothing half done", not why,
                         why and why + ". Put everything between `BEGIN;` and `COMMIT;`, or do it in one statement"):
            return
        why = _together(stage, sql)
        if rep.check("Two jobs at the same time pay every bonus once", not why, why) and len(sql) > 1:
            why = _late(stage, sql)
            rep.check("A bonus that arrives in the middle doesn't get lost", not why, why)


def _really(rep: Report, conn) -> None:
    """The player's own wallets, after the job."""
    import psycopg
    label = "In your database, all bonuses are paid, and every wallet is right"
    try:
        conn.execute("SET lock_timeout = '3s'")
        got = {i: float(b) for i, b in rows(conn, "SELECT account_id, balance FROM wallet.accounts WHERE account_id >= %s", (wallets.FIRST,))}
        left, total = rows(conn, "SELECT count(*) FILTER (WHERE paid_at IS NULL), count(*) FROM wallet.payouts")[0]
    except psycopg.errors.LockNotAvailable:
        rep.fail(label, "Another window has these tables for itself. Look at the picture in the guide: who holds the others up?")
        return
    right = wallets.right()
    start = {i: float(b) for i, _, b in wallets.accounts() if i >= wallets.FIRST}
    wrong = [i for i in right if got.get(i) != right[i]]
    if got == start and left:
        why = f"{left} bonuses are still waiting. Run your file in one of the terminals"
    elif left:
        why = f"{left} bonuses are still waiting, but some wallets have already changed. {AGAIN}"
    elif total != len(wallets.payouts()):
        why = f"There are {total} bonuses, and there should be {len(wallets.payouts())}. {AGAIN}"
    elif wrong:
        more = sum(got.get(i, 0) > right[i] for i in wrong)
        what = "have too much money" if more == len(wrong) else "have too little money" if not more else "have the wrong balance"
        why = f"{len(wrong)} wallets {what}, for example `player_{wrong[0]}`: €{got.get(wrong[0], 0):.2f}, and right is €{right[wrong[0]]:.2f}. {AGAIN}"
    else:
        why = ""
    rep.check(label, not why, why or f"{wallets.WITH_BONUS} wallets have got their bonuses")


def wallets_check(ctx) -> Report:
    rep = Report()
    conn = _db(rep)
    if conn is None:
        return rep
    with conn:
        if rows(conn, "SELECT to_regclass('wallet.accounts') IS NOT NULL AND to_regclass('wallet.payouts') IS NOT NULL")[0][0] is not True:
            rep.fail("The wallets are in your database", "Run `python -m datashift.tools.wallets` in the VS Code terminal")
            return rep
        path = ROOT / FILE
        text = path.read_text(encoding="utf-8-sig", errors="replace") if path.exists() else ""
        if not statements(text):
            rep.fail(f"`{FILE}` has your job", "The file isn't there yet. Create it in step 6" if not path.exists() else "The file is empty. Did you save it? (**Ctrl+S**)")
        else:
            try:
                _rehearse(rep, text)
            except NoStage as exc:
                rep.fail("The game rehearses your job in a small database of its own", f"It couldn't make one. Postgres said: {exc}")
        _really(rep, conn)
        busy = [s for s in locks.sessions(conn) if s["state"].startswith("idle in transaction") and s["holds"]]
        names = " and ".join(dict.fromkeys(s["name"] for s in busy))
        rep.check("No window has left a transaction open", not busy,
                  f"{names} still {'has' if len(busy) == 1 else 'have'} an open transaction with these tables. Write `COMMIT;` or `ROLLBACK;` in it" if busy else "")
    return rep
