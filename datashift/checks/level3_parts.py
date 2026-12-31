"""The check of task 3.P: a table with one part for each month, and a file that makes the next month and drops the oldest one.

The player's own database is only read. If the two files really work, also twice, only a rehearsal can show. It takes place in a small empty database
next to it, the same way as in 3.T.
"""
from __future__ import annotations

from .. import parts as table
from ..paths import ROOT
from ..tools import page_views
from ..tools.page_views import MONTHS, after
from .base import Report, rows, scalar
from .level1 import _db
from .level3_locks import NoStage, Stage, _left_open, run, statements

BUILD, NIGHT = "sql/3.P_views.sql", "sql/3.P_new_month.sql"
KEEP = ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12"]
OLDEST, NEWEST = "2026-06", KEEP[-1]
AGAIN = "Run `python -m datashift.tools.page_views` to start from the beginning, and go on with step 2"


class Rehearsal(Stage):
    SETUP = "CREATE SCHEMA log;" + page_views.CREATE


def _months(found: list[dict]) -> list[str]:
    return [p["month"] for p in found if p["month"]]


def _name(month: str) -> str:
    return f"`log.views_{month.replace('-', '_')}`"


def _text(rep: Report, name: str, label: str) -> str | None:
    path = ROOT / name
    text = path.read_text(encoding="utf-8-sig", errors="replace") if path.is_file() else ""
    ok = bool(statements(text))
    rep.check(label, ok, "" if ok else f"`{name}` is still empty" if path.is_file() else f"Create `{name}`")
    return text if ok else None


def _own_table(rep: Report, conn) -> None:
    k = table.kind(conn)
    split = table.split_by(conn) if k == "p" else ""
    good = split.upper() == "RANGE (VIEWED_AT)"
    if not rep.check("`log.views` is split by the time of the view", good, "" if good else
                     "There's no table `log.views` in your database. Go on with step 3" if not k else
                     f"It's split by `{split}`, and it should be `RANGE (viewed_at)`" if k == "p" else
                     "`log.views` is an ordinary table. Drop it, and make it again with `PARTITION BY RANGE (viewed_at)`"):
        return
    found = table.found(conn)
    strange = next((p for p in found if not p["month"] and not p["default"]), None)
    rep.check("Every part is exactly one month in UTC", bool(found) and not strange,
              f"`log.{strange['name']}`: {table._strange(strange)}" if strange else "" if found else "The table has no parts yet. Run the lines of step 4")
    if not found or strange:
        return
    months = _months(found)
    old, missing = [m for m in months if m < KEEP[0]], [m for m in KEEP if m not in months]
    rep.check("There are six months: July to December", not old and not missing,
              "" if not old and not missing else
              (f"{_name(NEWEST)} isn't there yet. Run your file of step 7" if missing == [NEWEST] else f"{_name(missing[0])} is missing. {AGAIN}") if missing else
              f"{_name(old[0])} is too old. It's 1 December now, so only July to December may stay")
    count = {name: n for name, n in rows(conn, "SELECT c.relname, count(*) FROM log.views v JOIN pg_class c ON c.oid = v.tableoid GROUP BY 1")}
    per = {p["month"]: count.get(p["name"], 0) for p in found if p["month"]}
    wrong = next((m for m in KEEP[:-1] if m in per and per[m] != MONTHS[m]), None)
    first = NEWEST in per and not per[NEWEST]
    lost = "" if not wrong else ("The parts are still empty. Bring the rows over with the `INSERT` of step 4" if not any(per.values()) else
                                 f"{_name(wrong)} has {per[wrong]:,} views, and it should be {MONTHS[wrong]:,}. {AGAIN}")
    rep.check("Every view is in the part of its month", not wrong and not first,
              lost or ("The view of player 42 from 1 December is missing. Run the `INSERT` of step 7 again" if first else f"{sum(per.values()):,} views"))


def _why(name: str, first) -> str:
    statement, exc = first
    line = str(exc).strip().splitlines()[0]
    start = " ".join(statement.split())
    return f"In `{name}`, this stops with an error: `{start[:90].replace('`', chr(39))}{'…' if len(start) > 90 else ''}`. Postgres says: {line}"


def _rehearse(rep: Report, build: str, night: str | None) -> None:
    with Rehearsal() as stage:
        first = run(stage.db, statements(build))
        open_ = _left_open(stage.db)
        months = _months(table.found(stage.db)) if table.kind(stage.db) == "p" else []
        need = [m for m in MONTHS if m >= OLDEST]
        missing = [m for m in need if m not in months]
        ok = not first and not open_ and not missing
        if not rep.check(f"`{BUILD}` builds the table from the first line to the last one", ok,
                         "" if ok else _why(BUILD, first) if first else "There's a `BEGIN` without a `COMMIT` in it" if open_ else
                         "It doesn't build `log.views` with its parts" if not months else f"The part for {missing[0]} isn't in the file. Your database has it, so copy its line into the file"):
            return
        if night is None:
            return
        if NEWEST in months:        # the player has written December into the first file, too. The night starts without it
            stage.db.execute("DROP TABLE log." + next(p["name"] for p in table.found(stage.db) if p["month"] == NEWEST))
        stage.db.execute("INSERT INTO log.views SELECT n, 1, 'home', timestamptz '2026-05-15 12:00+00' + n * interval '1 month' FROM generate_series(1, 6) AS n")
        first = run(stage.db, statements(night))
        open_ = _left_open(stage.db)
        left = _months(table.found(stage.db)) if table.kind(stage.db) == "p" else []
        lost = [m for m in KEEP[:-1] if m not in left]
        views = scalar(stage.db, "SELECT count(*) FROM log.views WHERE viewed_at >= '2026-07-01 00:00+00'", ()) if left else 0
        ok = not first and not open_ and NEWEST in left and OLDEST not in left and not lost and views == 5
        if not rep.check(f"`{NIGHT}` makes December and drops June", ok,
                         "" if ok else _why(NIGHT, first) if first else "There's a `BEGIN` without a `COMMIT` in it" if open_ else
                         f"It also drops {_name(lost[0])}, and that month must stay" if lost else
                         _december(table.found(stage.db)) if NEWEST not in left else
                         f"{_name(OLDEST)} is still there. In December, it's older than five months" if OLDEST in left else "Some views of the other months are gone. The file should only drop June"):
            return
        again = run(stage.db, statements(night))
        same = _months(table.found(stage.db)) == left
        rep.check("The file can run twice", not again and same, "" if not again and same else
                  _why(NIGHT, again) + ". Did you write `IF NOT EXISTS` and `IF EXISTS`?" if again else "After the second run, there are other parts than after the first one")


def _december(found: list[dict]) -> str:
    strange = next((p for p in found if not p["month"] and not p["default"]), None)
    return f"`log.{strange['name']}` isn't December in UTC. {table._strange(strange)}" if strange else "There's no part for December after it"


def parts(ctx) -> Report:
    rep = Report()
    conn = _db(rep)
    if not conn:
        return rep
    with conn:
        _own_table(rep, conn)
    build = _text(rep, BUILD, f"The lines that build the table are in `{BUILD}`")
    night = _text(rep, NIGHT, f"The lines for a new month are in `{NIGHT}`")
    if build is None:
        return rep
    try:
        _rehearse(rep, build, night)
    except NoStage as exc:
        rep.fail("The game can try your files in a small empty database", f"It couldn't make one: {exc}")
    return rep
