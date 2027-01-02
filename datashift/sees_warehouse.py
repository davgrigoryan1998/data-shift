"""The game sees your work, fourth part: the first tasks of Level 4 (4.2, 4.3 and 4.4).

The player's own warehouse stays closed, because two programs can't have it open at the same time. So the game tries a saved query on a few bets of its own, in the
memory. There, it knows every answer, and it can say what is missing. Only the checks say if the numbers of the real warehouse are right.
"""
from __future__ import annotations

import ast
import datetime as dt
import threading
from collections import defaultdict

from . import sqlerrors
from .paths import ROOT
from .sees import KEPT, WAREHOUSE, See, _all, _calls, _file, _function, _has, _newer, _starts, _todo, _tree, odd, once, wait

DIMS, ROLLING, COHORTS = "pipelines/ingest_dims.py", "sql/4.3_rolling.sql", "sql/4.4_cohorts.sql"
UTC = dt.timezone.utc
TABLES = """
CREATE SCHEMA raw;
CREATE TABLE raw.bets (bet_id BIGINT, player_id INTEGER, game_id INTEGER, stake DECIMAL(10,2), status VARCHAR, payout DECIMAL(10,2),
    placed_at TIMESTAMPTZ, settled_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, _loaded_at TIMESTAMPTZ, _batch_id VARCHAR);
CREATE TABLE raw.players (player_id INTEGER, username VARCHAR, country VARCHAR, signup_channel VARCHAR, registered_at TIMESTAMPTZ);
CREATE TABLE raw.games (game_id INTEGER, name VARCHAR, category VARCHAR, min_stake DECIMAL(10,2));
"""
SMALL = "Your query has run on a small table of the game's own."


# ---------------------------------------------------------------- 4.2

def dims() -> dict[int, See]:
    text, problem = _file(DIMS)
    tree, problem = (None, problem) if problem else _tree(text, "ingest_dims.py")
    if problem:
        return _all((1, 2), problem)
    code = " ".join(ast.unparse(tree).split())
    both = r"raw\.\{"           # one loop for both tables
    out = {1: _todo((_has(code, r"\bATTACH\b|import .*\bconnect\b|import ingest_bets"), wait(f"`{DIMS}` has no `connect()` yet. Copy it from `ingest_bets.py`.")),
                    (_has(code, rf"raw\.\"?players|{both}"), wait("Your script doesn't write `raw.players` yet.")),
                    (_has(code, rf"raw\.\"?games|{both}"), wait("`raw.players` is in your script. The same for `raw.games` is still missing.")),
                    (_has(code, r"CREATE OR REPLACE TABLE|\bDELETE FROM\b|\bTRUNCATE\b|\bDROP TABLE\b"), odd("Nothing replaces the old rows, so a second run stops with an error, or has every row twice. Write `CREATE OR REPLACE TABLE`.")),
                    (not _function(tree, "main") or _starts(tree), odd("`main()` is there, but nothing starts it. The last two lines are missing.")),
                    (_calls(tree, "print"), wait("Your script doesn't say how many rows it has loaded. `print` is missing."))) or See(True, "Your script has all its parts.")}
    out[2] = wait("First, your script needs all its parts.") if not out[1].done else wait("Your script is ready. Run it.") if not _newer(ROOT / WAREHOUSE, DIMS) else \
        once(wait("Your script has written into the warehouse. Did you run it twice, with the same numbers? Then tick this step yourself."))
    return out


# ---------------------------------------------------------------- a small warehouse in the memory

def _try(name: str, tables: dict[str, list[tuple]]) -> tuple[list[str], list[tuple], See | None]:
    """Run the player's file on the game's own rows: (its columns, its rows, what's wrong). The same file isn't tried twice."""
    text, problem = _file(name)
    if problem:
        return [], [], problem
    if KEPT.get(name, (None,))[0] != text:
        KEPT[name] = (text, _run(name, text, tables))
    return KEPT[name][1]


def _run(name: str, text: str, tables: dict[str, list[tuple]]) -> tuple[list[str], list[tuple], See | None]:
    import duckdb
    con = duckdb.connect()
    clock = threading.Timer(4, con.interrupt)
    try:
        con.execute("SET TimeZone = 'UTC'")
        con.execute(TABLES)
        for table, rows in tables.items():
            con.executemany(f"INSERT INTO raw.{table} VALUES ({', '.join('?' * len(rows[0]))})", rows)
        con.execute("SET enable_external_access = false")           # no files, no internet, and not the real warehouse
        clock.start()
        got = con.execute(text)
        columns = [c[0].lower() for c in got.description or ()]
        rows = got.fetchmany(5000) if columns else []
        if not columns or columns == ["success"] or columns == ["count"] and not _has(text, r"\bcount\b"):
            return [], [], odd(f"`{name}` is there, but at its end, there's no `SELECT`.")
        return columns, rows, None
    except Exception as exc:  # noqa: BLE001 - the player is in the middle of writing it
        why = sqlerrors.explain(text, exc) or {}
        first = (str(exc).strip() or type(exc).__name__).splitlines()[0]
        return [], [], odd(" ".join(x for x in (f"DuckDB can't run `{name}` yet: {first.rstrip('.').replace('`', chr(39))}.", why.get("what"), why.get("fix")) if x))
    finally:
        clock.cancel()
        con.close()


def _near(a, b, by: float = 0.011) -> bool:
    try:
        return a is not None and abs(float(a) - b) < by
    except (TypeError, ValueError):
        return False


def _rounded(rows: list[tuple], columns: list[int]) -> bool:
    return all(r[c] is None or abs(float(r[c]) * 100 - round(float(r[c]) * 100)) < 1e-6 for r in rows for c in columns)


# ---------------------------------------------------------------- 4.3

START = dt.date(2026, 10, 10)
DAYS = [START + dt.timedelta(days=i) for i in range(48) if i not in (9, 21, 22, 33, 40)]        # on five days, nothing was settled


def _rolling_bets() -> list[tuple]:
    out = []
    for i, day in enumerate(DAYS):
        for n, (status, stake, payout) in enumerate((("lost", 20 + i * 37 % 50, 0), ("won", 10, 12.5 + i * 13 % 30), ("void", 400, 400), ("open", 300, 0))):
            at = dt.datetime.combine(day, dt.time(23, 40) if n else dt.time(0, 10), UTC)
            out.append((len(out) + 1, 1, 1, stake, status, payout, at - dt.timedelta(hours=3), None if status == "open" else at, at, at, "small"))
    return out


def _days() -> dict[str, tuple[float, float, float]]:
    """{day: (its GGR, the average of 7 days, the average of 7 rows)}"""
    per: dict[dt.date, float] = defaultdict(float)
    for b in _rolling_bets():
        if b[4] in ("won", "lost"):
            per[b[7].date()] += b[3] - b[5]
    out = {}
    for i, day in enumerate(DAYS):
        week, rows = [per[d] for d in DAYS if dt.timedelta(0) <= day - d <= dt.timedelta(days=6)], [per[d] for d in DAYS[max(0, i - 6):i + 1]]
        out[str(day)] = per[day], sum(week) / len(week), sum(rows) / len(rows)
    return out


def rolling() -> dict[int, See]:
    columns, rows, problem = _try(ROLLING, {"bets": _rolling_bets()})
    if problem:
        return {3: problem, 4: problem}
    right, final = _days(), [str(d) for d in DAYS if d > DAYS[-1] - dt.timedelta(days=30)]
    if len(columns) < 3:
        return _all((3, 4), wait("Your query runs. Now it needs a third column, the moving average."))
    names = ["day", "ggr", "ggr_7d_avg"]
    at = [columns.index(n) if n in columns else i for i, n in enumerate(names)]
    days = [str(r[at[0]])[:10] for r in rows]
    if "None" in days:
        return _all((3, 4), odd(f"{SMALL} There's a row without a day. Bets that are still open have no `settled_at`, and they don't belong in this report."))
    if not rows or not set(days) <= set(right) or len(set(days)) != len(days):
        return _all((3, 4), odd(f"{SMALL} There should be one row for each day, with the day in the first column."))
    if not all(_near(r[at[1]], right[d][0]) for d, r in zip(days, rows)):
        return _all((3, 4), odd(f"{SMALL} The GGR of some days isn't right. It's the stakes minus the payouts, and only for bets that were won or lost."))
    wrong = [d for d, r in zip(days, rows) if not _near(r[at[2]], right[d][1])]
    if wrong:
        by_rows = all(_near(r[at[2]], right[d][2]) for d, r in zip(days, rows)) and len(days) == len(right)
        early = len(days) < len(right) and max(wrong) <= sorted(days)[min(6, len(days) - 1)]
        said = odd(f"{SMALL} After a day without bets, your average reaches back too far. Maya wants 7 calendar days, and not 7 rows.") if by_rows else \
            odd(f"{SMALL} Only the averages of the first days are wrong: the days before them are missing already. First calculate, and then filter.") if early else \
            odd(f"{SMALL} The average of {min(wrong)} isn't right. It should have this day in it, and the 6 days before.")
        return {3: said, 4: said}
    out = {3: See(True, "On the game's small table, every average is right.")}
    extra = len(days) - len(final)
    out[4] = _todo((not extra > 1, wait(f"The averages are right. Now keep the last 30 days: the game's small table has {len(right)} days, and your query still shows {len(days)}.")),
                   (sorted(days) == final, odd(f"{SMALL} It should show {len(final)} days, and it shows {len(days)}. The first day comes **after** the newest day − 30.")),
                   (columns == names, wait(f"The days are right. The columns should be called `{'`, `'.join(names)}`, and yours are `{'`, `'.join(columns)}`.")),
                   (_rounded(rows, at[1:]), wait("The numbers still have too many decimals. Round both of them to 2.")),
                   (all(isinstance(r[at[0]], str) and len(r[at[0]]) == 10 for r in rows), wait("The day is still a date. Turn it into text, like `2026-11-30`.")),
                   (days == sorted(days), odd("The days aren't in order. The oldest one comes first."))) or See(True, "On the game's small table, your query is right. **Run checks** tries it on your warehouse.")
    return out


# ---------------------------------------------------------------- 4.4

SIZES = {1: 4, 2: 6, 3: 3, 4: 5, 5: 7, 6: 3, 7: 2}      # players who signed up in each month of 2026. The newest bets are from August


def _people() -> tuple[list[tuple], list[tuple]]:
    players, bets = [], []
    for month, n in SIZES.items():
        for i in range(n):
            pid = len(players) + 1
            players.append((pid, f"player_{pid}", "Malta", "ads", dt.datetime(2026, month, 1 + 9 * (i % 3), 0 if i % 2 else 23, 30, tzinfo=UTC)))
            for m in range(month, 9):
                if i and (pid * 7 + m * 5) % 9 > 3 + (m - month):       # the first one of every month never places a bet
                    for day in (1, 15, 28)[:1 + (pid + m) % 3]:
                        at = dt.datetime(2026, m, day, 23, 30, tzinfo=UTC)
                        bets.append((len(bets) + 1, pid, 1, 5, "lost", 0, at, at, at, at, "small"))
    return players, bets


def _cohorts(players: list[tuple], bets: list[tuple]) -> dict[str, tuple[int, list[int]]]:
    """{month: (how many signed up, how many of them were active one, two and three months later)}"""
    active = {(b[1], b[6].month) for b in bets}
    return {f"2026-{m:02}": (n, [len({p[0] for p in players if p[4].month == m and (p[0], m + later) in active}) for later in (1, 2, 3)]) for m, n in SIZES.items()}


def cohorts() -> dict[int, See]:
    players, bets = _people()
    columns, rows, problem = _try(COHORTS, {"players": players, "bets": bets})
    if problem:
        return {4: problem, 5: problem}
    right = _cohorts(players, bets)
    final = [m for m in right if int(m[-2:]) + 3 <= max(b[6].month for b in bets)]
    names = ["cohort", "players", "month_1_pct", "month_2_pct", "month_3_pct"]
    if len(columns) < 3:
        return _all((4, 5), wait("Your query runs. It needs a column for the players who came back."))
    at = [columns.index(n) if n in columns else i for i, n in enumerate(names[:len(columns)])]
    months = [str(r[at[0]])[:7] for r in rows]
    if not rows or not set(months) <= set(right) or len(set(months)) != len(months):
        return _all((4, 5), odd(f"{SMALL} There should be one row for each month, with the month in the first column."))
    lost = next((m for m, r in zip(months, rows) if not _near(r[at[1]], right[m][0])), None)
    if lost:
        n = next(r[at[1]] for m, r in zip(months, rows) if m == lost)
        fewer = isinstance(n, int) and n < right[lost][0]
        return _all((4, 5), odd(f"{SMALL} In {lost}, {right[lost][0]} players signed up, and your query counts {n}. " + (
            "Somebody who never placed a bet still belongs to the cohort: that's the job of `LEFT JOIN`." if fewer else "Each player counts once: `count(DISTINCT …)`.")))

    def good(column: int, percent: bool) -> bool:
        return all(_near(r[at[column]], right[m][1][column - 2] * (100 / right[m][0] if percent else 1)) for m, r in zip(months, rows))
    there = range(2, min(len(columns), 5))
    percent = [good(c, True) for c in there]
    counts = [good(c, False) for c in there]
    if not (percent[0] or counts[0]):
        m, r = next((m, r) for m, r in zip(months, rows) if not _near(r[at[2]], right[m][1][0]) and not _near(r[at[2]], right[m][1][0] * 100 / right[m][0]))
        return _all((4, 5), odd(f"{SMALL} In {m}, {right[m][1][0]} of {right[m][0]} players were back one month later, and your query says {float(r[at[2]] or 0):g}."))
    out = {4: See(True, "On the game's small table, the query counts the right players.")}
    bad = next((c - 1 for c, a, b in zip(there, percent, counts) if not a and not b), None)
    young = [m for m in months if m not in final]
    out[5] = _todo((len(columns) >= 5, wait(f"Month 1 is there. {'Months 2 and 3 are' if len(columns) == 3 else 'Month 3 is'} still missing.")),
                   (not bad, odd(f"{SMALL} The numbers of month {bad} aren't right. Is it `INTERVAL {bad} MONTH` there?")),
                   (all(percent), wait("The counts are right. Now turn all three into percentages of `players`.")),
                   (_rounded(rows, at[2:]), wait("The percentages are right. Now round them to 2 decimals.")),
                   (columns == names, wait(f"The numbers are right. The columns should be called `{'`, `'.join(names)}`.")),
                   (all(isinstance(r[at[0]], str) and len(r[at[0]]) == 7 for r in rows), wait("The cohort is still a date. Turn it into text, like `2026-05`.")),
                   (not young, wait(f"Nearly ready. {len(young)} {'cohort is' if len(young) == 1 else 'cohorts are'} still too young for a month 3, and should be left out.")),
                   (months == final, odd("The cohorts aren't in order. The oldest one comes first." if sorted(months) == final else
                                          f"{SMALL} Your filter leaves out too much: {len(final)} cohorts are old enough, and only {len(months)} are left."))) \
        or See(True, "On the game's small table, your query is right. **Run checks** tries it on your warehouse.")
    return out
