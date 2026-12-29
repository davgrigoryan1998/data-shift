"""Runs the player's three SQL files of task 4.N (money, net revenue, return to player): for the two pictures in the guide, and for the check.

Like visits.py: the game makes its own copy of the tables in the memory, so it never opens data/net_revenue.duckdb.
"""
from __future__ import annotations

from collections import Counter
from functools import lru_cache
from itertools import combinations

from .reports import Wrong, sandbox
from .tools import net_revenue as data
from .visits import ask, in_words, make_view, read

MONEY, NET, RTP = "sql/4.N_money.sql", "sql/4.N_ngr.sql", "sql/4.N_rtp.sql"
VIEWS = {MONEY: ("money", ("country", "month", "ggr", "bonuses", "fees")),
         NET: ("net_revenue", ("country", "month", "ggr", "bonuses", "fees", "tax", "ngr")),
         RTP: ("game_rtp", ("game", "rounds", "rtp", "promised"))}
# The right answers are made as tables with other names, next to the player's views
RIGHT_MONEY = """
    CREATE OR REPLACE TEMP TABLE right_money AS
    WITH parts AS (
        SELECT player_id, day, stake - payout AS ggr, stake, 0 AS used, 0 AS every_bonus, 0 AS fee, 0 AS moved FROM rounds
        UNION ALL SELECT player_id, day, 0, 0, CASE status WHEN 'used' THEN amount ELSE 0 END, amount, 0, 0 FROM bonuses
        UNION ALL SELECT player_id, day, 0, 0, 0, 0, fee, amount FROM payments)
    SELECT p.country, CAST(date_trunc('month', x.day) AS DATE) AS month, sum(ggr) AS ggr, sum(used) AS bonuses, sum(fee) AS fees,
           sum(stake) AS staked, sum(every_bonus) AS every_bonus, sum(moved) AS moved
    FROM parts AS x JOIN players AS p ON p.player_id = x.player_id GROUP BY ALL"""
RIGHT_NET = """
    CREATE OR REPLACE TEMP TABLE right_net AS
    WITH taxed AS (
        SELECT m.*, t.rate, round(greatest(m.ggr, 0) * t.rate, 2) AS tax
        FROM right_money AS m JOIN tax_rates AS t ON t.country = m.country AND m.month >= t.valid_from AND (m.month < t.valid_to OR t.valid_to IS NULL))
    SELECT *, ggr - bonuses - fees - tax AS ngr FROM taxed"""
RIGHT_RTP = """
    CREATE OR REPLACE TEMP TABLE right_rtp AS
    SELECT r.game, count(*) AS rounds, 100 * sum(r.payout) / sum(r.stake) AS rtp, g.promised, 100 * avg(r.payout / r.stake) AS by_round
    FROM rounds AS r JOIN games AS g ON g.game = r.game GROUP BY r.game, g.promised"""

NAMES = {9: "September", 10: "October", 11: "November"}
CENT = 0.011            # a view may round the tax, or not


def near(a, b, by: float = CENT) -> bool:
    return a is not None and b is not None and abs(float(a) - float(b)) <= by


def _numbers(rows: list[tuple], keys: int) -> list[tuple]:
    return [(*r[:keys], *(None if n is None else float(n) for n in r[keys:])) for r in rows]


def _cells(con, view: str, columns: tuple[str, ...]) -> list[tuple]:
    return _numbers(ask(con, f"SELECT CAST(country AS VARCHAR), CAST(month AS DATE), {', '.join(f'CAST({c} AS DOUBLE)' for c in columns)} FROM {view} ORDER BY 1, 2 LIMIT 5000"), 2)


def _place(key: tuple) -> str:
    return f"{key[0]} in {NAMES.get(key[1].month, key[1])}" if key[0] and key[1] else "a row without a country or a month"


def rows_wrong(rows: list[tuple], right: dict, view: str) -> str:
    """One row for each country and month?"""
    if not rows:
        return "The view has no rows."
    if odd := next((m for _, m, *_ in rows if m is not None and m.day != 1), None):
        return f"`month` is {odd:%d %B} in one of the rows. It should be the first day of the month, for all days of this month: `date_trunc('month', …)`."
    times = Counter(r[:2] for r in rows)
    if twice := next((k for k, n in sorted(times.items(), key=str) if n > 1), None):
        if view == "net_revenue":
            return (f"{_place(twice)} is there {times[twice]} times, because it has found {times[twice]} tax rates. `valid_to` is the first day on which a rate is no longer valid, "
                    "so the month has to be **before** it: `<`, and not `<=` or `BETWEEN`.")
        return f"{_place(twice)} is there {times[twice]} times. Only the country and the month belong after `GROUP BY`."
    lost = [k for k in right if k not in times]
    if lost and view == "money" and {k[0] for k in lost} == {data.LATE}:
        return (f"{_place(lost[0])} is missing. There were no rounds yet, but the bank already took fees. If your query starts with `rounds`, "
                "a country without rounds gets lost. In one long list with `UNION ALL`, it can't.")
    if lost and view == "net_revenue":
        if len(lost) == len(right) - 1:
            return "Only one row is left: the one whose tax rate has an end. A rate that's still valid has `NULL` in `valid_to`, and nothing is smaller than `NULL`. So you need an `OR t.valid_to IS NULL`."
        return f"{_place(lost[0])} is missing, because it has found no tax rate. Which dates does your condition compare?"
    if lost:
        return f"{_place(lost[0])} is missing. Every country and month with rounds, bonuses or payments needs a row."
    if extra := [k for k in times if k not in right]:
        return f"There's {_place(extra[0])} in the view, and it shouldn't be there."
    return ""


def money_wrong(con) -> str:
    """What's wrong with the player's view `money`, or an empty text."""
    con.execute(RIGHT_MONEY)
    want = {r[:2]: r[2:] for r in _cells(con, "right_money", ("ggr", "bonuses", "fees", "staked", "every_bonus", "moved"))}
    rows = _cells(con, *VIEWS[MONEY][:1], VIEWS[MONEY][1][2:])
    mine = {r[:2]: r[2:] for r in rows}
    # First of all, whatever else is wrong: were the three tables joined with each other? Then the GGR and the fees are both far too big
    whole = lambda of, i: sum(abs(of[k][i] or 0) for k in want if k in of)
    if whole(mine, 0) > 1.5 * whole(want, 0) and whole(mine, 2) > 1.5 * whole(want, 2) and any(not near(mine[k][2], want[k][5]) for k in mine if k in want):
        return "The numbers are far too big: rounds, bonuses and payments are counted several times. That happens when they're joined with each other. Write them under each other with `UNION ALL`, and join only `players`."
    if why := rows_wrong(rows, want, "money"):
        return why
    same = lambda i, j, sign=1: all(near(mine[k][i], sign * want[k][j]) for k in want)
    if all(same(i, i) for i in range(3)):
        return ""
    if same(1, 2) and same(2, 1):
        return "The bonuses are in the column `fees`, and the fees in `bonuses`. In a `UNION ALL`, only the place in the list counts, and not the name. So every `SELECT` needs the same order."
    if not same(0, 0):
        if same(0, 0, -1):
            return "`ggr` has the wrong sign. It's what stays with the casino: `stake - payout`."
        if same(0, 3):
            return "`ggr` is the sum of the stakes. What the players have won has to be taken away: `stake - payout`."
        return "`ggr` isn't right. It's `stake - payout` for the rounds, and 0 for the bonuses and the payments."
    if not same(1, 1):
        if same(1, 4):
            return "All bonuses are in there, also the ones that nobody has used. An open or expired bonus costs nothing. Only the status `'used'` counts."
        if not any(v[1] for v in mine.values()):
            return "`bonuses` is always 0. Does the second `SELECT` have the status `'used'` in its `WHERE`, and `amount` in the place of the bonus?"
        if same(1, 1, -1):
            return "`bonuses` is below 0. Let the costs be positive numbers here. You take them away in the next step."
        return "`bonuses` isn't right. It's the sum of `amount` for the bonuses with the status `'used'`."
    if same(2, 5):
        return "`fees` is the money that the players have moved. That isn't a cost. What the bank takes for it is in the column `fee`."
    if not any(v[2] for v in mine.values()):
        return "`fees` is always 0. The third `SELECT` needs `fee` in the last place."
    if same(2, 2, -1):
        return "`fees` is below 0. Let the costs be positive numbers here. You take them away in the next step."
    return "`fees` isn't right. It's the sum of `fee` for all payments, and 0 for the rounds and the bonuses."


def net_wrong(con) -> str:
    """What's wrong with the player's view `net_revenue`, if `money` was right."""
    con.execute(RIGHT_MONEY)
    con.execute(RIGHT_NET)
    want = {r[:2]: r[2:] for r in _cells(con, "right_net", ("ggr", "bonuses", "fees", "tax", "ngr", "rate"))}
    rows = _cells(con, *VIEWS[NET][:1], VIEWS[NET][1][2:])
    if why := rows_wrong(rows, want, "net_revenue"):
        return why
    mine = {r[:2]: r[2:] for r in rows}
    for i, name in enumerate(("ggr", "bonuses", "fees")):
        if k := next((k for k in want if not near(mine[k][i], want[k][i])), None):
            return f"`{name}` isn't the same as in the view `money` any more, for example for {_place(k)}. Take this column as it is."
    bad = [k for k in want if not near(mine[k][3], want[k][3])]
    if bad:
        if all(want[k][0] < 0 for k in bad):
            k = bad[0]
            return (f"For {_place(k)}, the tax is {'empty' if mine[k][3] is None else f'{mine[k][3]:,.2f}'}. The players have won more than they lost there. "
                    "But the state doesn't pay you a tax back, so it's 0. `greatest(ggr, 0)` takes the bigger one of the two.")
        if all(k[0] == "Germany" for k in bad):
            return f"The tax for {_place(bad[0])} is {mine[bad[0]][3] or 0:,.2f}, and it should be {want[bad[0]][3]:,.2f}. Germany has two rates, and the month decides which one is valid."
        if all(near(mine[k][3], max(want[k][0] - want[k][1], 0) * want[k][5], 0.02) for k in want):
            return "You've taken the bonuses away before the tax. Some countries allow that, but here the tax is on the whole `ggr`."
        if all(near(mine[k][3], want[k][5]) for k in want):
            return "`tax` is only the rate. The tax is the `ggr`, multiplied by the rate."
        k = bad[0]
        return f"The tax for {_place(k)} should be {want[k][3]:,.2f}, and your view says {'nothing' if mine[k][3] is None else f'{mine[k][3]:,.2f}'}. It's `greatest(ggr, 0)`, multiplied by the rate of the country in this month."
    if all(near(mine[k][4], want[k][4], 0.02) for k in want):
        return ""
    costs = ("bonuses", "fees", "tax")
    for n in range(3):
        for some in combinations(range(3), n):
            if all(near(mine[k][4], want[k][0] - sum(want[k][1 + i] for i in some), 0.02) for k in want):
                return "In `ngr`, something still has to be taken away: " + " and ".join(f"`{costs[i]}`" for i in range(3) if i not in some) + "."
    k = next(k for k in want if not near(mine[k][4], want[k][4], 0.02))
    return f"`ngr` for {_place(k)} should be {want[k][4]:,.2f}, and your view says {'nothing' if mine[k][4] is None else f'{mine[k][4]:,.2f}'}. It's `ggr`, minus `bonuses`, minus `fees`, minus `tax`."


def games(con, sql: str) -> list[tuple]:
    make_view(con, RTP, sql, *VIEWS[RTP])
    return _numbers(ask(con, "SELECT CAST(game AS VARCHAR), CAST(rounds AS DOUBLE), CAST(rtp AS DOUBLE), CAST(promised AS DOUBLE) FROM game_rtp ORDER BY 1 LIMIT 1000"), 1)


def rtp_wrong(con, rows: list[tuple]) -> str:
    """What's wrong with the player's view `game_rtp`, or an empty text."""
    con.execute(RIGHT_RTP)
    want = {g: rest for g, *rest in _numbers(ask(con, "SELECT game, rounds, rtp, promised, by_round FROM right_rtp"), 1)}
    if not rows:
        return "The view has no rows."
    times = Counter(g for g, *_ in rows)
    if twice := next((g for g, n in times.items() if n > 1), None):
        return f"{twice} is there {times[twice]} times. Every game needs one row, so only `r.game` and `g.promised` belong after `GROUP BY`."
    if lost := [g for g in want if g not in times]:
        return f"{lost[0]} is missing. All {len(want)} games belong into the view, also the small ones."
    mine = {g: rest for g, *rest in rows}
    if g := next((g for g in want if not near(mine[g][0], want[g][0])), None):
        return f"{g} has {want[g][0]:,.0f} rounds, and your view says {mine[g][0] or 0:,.0f}. Every row of `rounds` is one round: `count(*)`."
    if any(not near(mine[g][2], want[g][2]) for g in want):
        return "`promised` should come from the table `games`, as it is."
    same = lambda i, by=0.051, turn=lambda x: x: all(near(mine[g][1], turn(want[g][i]), by) for g in want)
    if same(1):
        return ""
    if same(3):
        return ("You've calculated a percentage for every round, and then the average of them. But a round for 1 euro counts as much there as a round for 10 euros. "
                "Take the sums first, and divide them once: `sum(r.payout) / sum(r.stake)`.")
    if same(1, 0.0051, lambda x: x / 100):
        return "The numbers are right, but they aren't percent yet. Multiply by 100."
    if same(1, 0.051, lambda x: 100 - x):
        return "That's what the casino keeps (the house edge). RTP is the other part: what goes back to the players."
    if same(1, 0.051, lambda x: 10000 / x):
        return "It's the other way round: what was paid out, divided by what was staked."
    if same(1, 0.51):
        return "The numbers are rounded too much. Keep one digit after the point: `round(…, 1)`."
    g = next(g for g in want if not near(mine[g][1], want[g][1], 0.051))
    return f"{g} has paid back {want[g][1]:.1f}%, and your view says {'nothing' if mine[g][1] is None else f'{mine[g][1]:.1f}'}. It's all payouts together, divided by all stakes together, in percent."


@lru_cache(maxsize=16)
def shown_money(money: str | None, net: str | None) -> dict:
    """{"stage": 0 nothing yet, 1 money, 2 net revenue. "cells": {country: [[ggr, bonuses, fees, tax, ngr] for each month]}, "bad": what's wrong}"""
    out: dict = {"stage": 0, "bad": "", "error": False}
    now, sql = MONEY, money or ""
    with sandbox(data.fill) as con:
        con.execute(RIGHT_MONEY)
        rows = [(*r, None, None, None, None) for r in _cells(con, "right_money", ("ggr",))]
        try:
            if money:
                make_view(con, MONEY, money, *VIEWS[MONEY])
                out["stage"], out["bad"] = 1, money_wrong(con)
                rows = [(*r, None, None) for r in _cells(con, "money", ("ggr", "bonuses", "fees"))]
                if net and not out["bad"]:
                    now, sql = NET, net
                    make_view(con, NET, net, *VIEWS[NET])
                    found = _cells(con, "net_revenue", VIEWS[NET][1][2:])
                    out["bad"], out["stage"], rows = net_wrong(con), 2, found
        except Wrong as exc:
            out["error"], out["bad"] = True, f"`{now}`: " + in_words(now, sql, exc)
    out["bad"] = out["bad"].replace("**", "")
    by = {r[:2]: list(r[2:]) for r in rows}             # a row that's there twice is only drawn once. "bad" says it
    out["cells"] = {c: [by.get((c, m)) for m in data.MONTHS] for c in data.COUNTRIES}
    return out


@lru_cache(maxsize=16)
def shown_games(rtp: str | None) -> dict:
    """{"games": [[game, rounds, rtp, promised], …] or None, "bad": what's wrong}"""
    out: dict = {"games": None, "bad": "", "error": False}
    if rtp:
        try:
            with sandbox(data.fill) as con:
                rows = games(con, rtp)
                out["bad"] = rtp_wrong(con, rows).replace("**", "")
                out["games"] = [list(r) for r in rows[:20] if None not in r]
        except Wrong as exc:
            out.update(error=True, bad=f"`{RTP}`: " + in_words(RTP, rtp, exc).replace("**", ""))
    return out


def picture() -> dict:
    """For the page: where the money goes, and how far every game is from its promise, both out of the player's files."""
    out = {"months": [m.isoformat() for m in data.MONTHS], "band": data.band(1)}

    def safe(show, *paths):
        try:
            return show(*(read(p) for p in paths))
        except Wrong as exc:
            return {**show(*(None for _ in paths)), "error": True, "bad": str(exc)}
    return {**out, "money": safe(shown_money, MONEY, NET), "rtp": safe(shown_games, RTP)}
