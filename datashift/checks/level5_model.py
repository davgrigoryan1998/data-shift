"""The check of task 5.N: the player has turned the sheet of the bonus team into four tables.

What's right comes from the sheet itself: the newest row of a campaign knows its manager, and the newest row of a manager knows the email.
The rules of the tables are read from the catalog (promo.py), so nothing is written to the player's database.
"""
from __future__ import annotations

import re

from .. import promo
from ..paths import ROOT
from ..tools.promo_sheet import BONUSES, NEW_NAME, PLANNED, PLANNER, RENAMED
from .base import Report, rows
from .level1 import _db

FILE = "sql/5.N_promo_tables.sql"
LIST = ("bonus_id", "given_on", "username", "campaign", "manager", "manager_email", "amount")


def _some(found: list, most: int = 3) -> str:
    return ", ".join(map(str, found[:most])) + (f" and {len(found) - most} more" if len(found) > most else "")


def _truth(conn) -> dict:
    """What the sheet says, after its own mistakes are repaired."""
    out = {"managers": {}, "campaigns": {}, "games": set(), "bonuses": {}}
    for bonus, day, player, campaign, manager, email, games, amount in rows(
            conn, "SELECT bonus_id, given_on, player_id, campaign, manager, manager_email, games, amount FROM promo.sheet ORDER BY given_on, bonus_id"):
        out["managers"][manager] = email            # the rows are in the order of their days, so the newest one wins
        out["campaigns"][campaign] = manager
        out["games"] |= {(campaign, g) for g in games.split(", ")}
        out["bonuses"][bonus] = (player, campaign, float(amount), day)
    return out


def _managers(rep: Report, conn, truth: dict) -> None:
    got = rows(conn, "SELECT name, email FROM promo.managers")
    names = [n for n, _ in got]
    why = ""
    if not got:
        why = "The table is empty. Fill it in step 5"
    elif twice := sorted({n for n in names if names.count(n) > 1 and n in truth["managers"]}):
        why = f"{_some(twice)} is in it {names.count(twice[0])} times. `DISTINCT` keeps two rows if only the email is different. You need one row for each manager"
    elif lost := [n for n in truth["managers"] if n not in names]:
        why = f"Missing: {_some(lost)}"
    elif old := [n for n, e in got if n in truth["managers"] and e != truth["managers"][n]]:
        why = f"{_some(old)} has an old email. In the sheet, the newest row is right"
    rep.check("Five managers, each with the newest email", not why, why)


def _campaigns(rep: Report, conn, truth: dict) -> None:
    got = [(RENAMED if n == NEW_NAME else n, m) for n, m in rows(conn, "SELECT c.name, m.name FROM promo.campaigns c LEFT JOIN promo.managers m USING (manager_id)")]
    names = [n for n, _ in got]
    why = ""
    if not got:
        why = "The table is empty. Fill it in step 5"
    elif twice := sorted({n for n in names if names.count(n) > 1}):
        why = f"There's more than one row for {_some(twice)}"
    elif lost := [n for n in truth["campaigns"] if n not in names]:
        why = f"Missing: {_some(lost)}"
    elif wrong := [(n, m) for n, m in got if n in truth["campaigns"] and m != truth["campaigns"][n]]:
        name, manager = wrong[0]
        why = f"{name} belongs to {manager or 'nobody'} in your table. In the newest row of the sheet, it belongs to somebody else"
    rep.check("Every campaign has the manager of its newest row", not why, why)


def _games(rep: Report, conn, truth: dict) -> None:
    got = {(RENAMED if c == NEW_NAME else c, g) for c, g in rows(
        conn, "SELECT c.name, g.name FROM promo.campaign_games x JOIN promo.campaigns c USING (campaign_id) JOIN public.games g USING (game_id)")}
    n = rows(conn, "SELECT count(*) FROM promo.campaign_games")[0][0]
    lost, extra = sorted(truth["games"] - got), sorted(p for p in got - truth["games"] if p[0] in truth["campaigns"])
    why = ""
    if not n:
        why = "The table is empty. Fill it in step 6"
    elif lost:
        why = f"{len(lost)} of {len(truth['games'])} pairs are missing, for example {lost[0][1]} in {lost[0][0]}"
    elif extra:
        why = f"{extra[0][1]} isn't in the list of {extra[0][0]}"
    elif n > len(got):
        why = f"{n} rows, but only {len(got)} different pairs"
    rep.check("Every campaign has its games, one row for each", not why, why or f"{len(truth['games'])} pairs")


def _bonuses(rep: Report, conn, truth: dict) -> None:
    got = {b: (p, RENAMED if c == NEW_NAME else c, float(a or 0), d) for b, p, c, a, d in rows(
        conn, "SELECT b.bonus_id, b.player_id, c.name, b.amount, b.given_on FROM promo.bonuses b LEFT JOIN promo.campaigns c USING (campaign_id)")}
    n, total = rows(conn, "SELECT count(*), coalesce(sum(amount), 0) FROM promo.bonuses")[0]
    right = truth["bonuses"]
    why = ""
    if not n:
        why = "The table is empty. Fill it in step 6"
    elif n > len(got):
        why = f"{n:,} rows, but only {len(got):,} different bonuses"
    elif lost := [b for b in right if b not in got]:
        why = f"{len(lost):,} bonuses are missing, for example number {lost[0]}. " + (
            "Did the join also ask for the manager? In old rows, the manager is another one" if all(right[b][1] == RENAMED for b in lost) else "Which join throws them away?")
    elif wrong := [b for b in right if got[b] != right[b]]:
        column = next(name for name, a, b in zip(("player", "campaign", "amount", "date"), got[wrong[0]], right[wrong[0]]) if a != b)
        why = f"{len(wrong):,} bonuses have another {column} than in the sheet, for example number {wrong[0]}"
    elif len(got) > len(right):
        why = f"There are {len(got) - len(right)} bonuses that aren't in the sheet"
    rep.check("All bonuses have arrived", not why, why or f"{n:,} bonuses, and €{total:,.0f}, like in the sheet")


def _list(rep: Report, conn, found: dict) -> None:
    label = "The bonus team has its list again: `promo.bonus_list`"
    if "bonus_list" not in found["views"]:
        rep.check(label, False, "It's a table, and a table is a second copy. Make a view of it (step 7)" if "bonus_list" in found["tables"] else "There's no view with this name yet (step 7)")
        return
    have = {r[0] for r in rows(conn, "SELECT a.attname::text FROM pg_attribute a WHERE a.attrelid = to_regclass('promo.bonus_list') AND a.attnum > 0 AND NOT a.attisdropped")}
    if lost := [c for c in LIST if c not in have]:
        rep.check(label, False, f"These columns are missing: {_some(lost, 7)}")
        return
    n, total = rows(conn, "SELECT count(*), coalesce(sum(amount), 0) FROM promo.bonus_list")[0]
    most, money = rows(conn, "SELECT count(*), coalesce(sum(amount), 0) FROM promo.bonuses")[0]
    wrong = rows(conn, """SELECT count(*) FROM (
        SELECT b.bonus_id, p.username, c.name, m.name, m.email, b.amount FROM promo.bonuses b JOIN public.players p USING (player_id)
        JOIN promo.campaigns c USING (campaign_id) JOIN promo.managers m USING (manager_id)
        EXCEPT SELECT bonus_id, username, campaign, manager, manager_email, amount FROM promo.bonus_list) x""")[0][0]
    why = ""
    if n > most:
        why = f"It has {n:,} rows, but there are {most:,} bonuses. Does a join bring each bonus once for every game?"
    elif n < most:
        why = f"It has {n:,} rows, but there are {most:,} bonuses. A join has thrown some away"
    elif wrong or total != money:
        why = f"{wrong:,} rows say something else than your four tables" if wrong else "The sum of the amounts isn't the same as in `bonuses`"
    rep.check(label, not why, why or f"{n:,} rows, and nothing is stored twice")


def _changes(rep: Report, conn) -> None:
    got = dict(rows(conn, "SELECT c.name, m.name FROM promo.campaigns c LEFT JOIN promo.managers m USING (manager_id)"))
    rep.check(f"{RENAMED} is called {NEW_NAME} now", NEW_NAME in got and RENAMED not in got,
              "" if NEW_NAME in got and RENAMED not in got else "Both names are in the table. It should be one campaign with a new name, so use `UPDATE`" if NEW_NAME in got else f"There's no campaign with the name {NEW_NAME} yet (step 8)")
    rep.check(f"{PLANNED} is planned, before anybody has got a bonus", got.get(PLANNED) == PLANNER,
              "" if got.get(PLANNED) == PLANNER else f"It belongs to {got[PLANNED] or 'nobody'}, and it should be {PLANNER}" if PLANNED in got else f"There's no campaign with the name {PLANNED} yet (step 8)")


def _file(rep: Report) -> None:
    path = ROOT / FILE
    try:
        sql = re.sub(r"--[^\n]*|/\*.*?\*/", " ", path.read_text(encoding="utf-8-sig"), flags=re.S).lower()
    except (OSError, UnicodeDecodeError):
        rep.check(f"Everything stands in `{FILE}`", False, "Create it there (step 4)")
        return
    lost = [f"`{what}`" for what, find in ([(f"CREATE TABLE promo.{t}", rf"create\s+table\s+(?:if\s+not\s+exists\s+)?promo\.{t}\b") for t in promo.TABLES]
                                           + [(f"INSERT INTO promo.{t}", rf"insert\s+into\s+promo\.{t}\b") for t in promo.TABLES]
                                           + [("the view promo.bonus_list", r"view\s+promo\.bonus_list\b"), (PLANNED, re.escape(PLANNED.lower()))]) if not re.search(find, sql)]
    rep.check(f"Everything stands in `{FILE}`", not lost, f"Missing: {_some(lost)}. With this file, anybody can build the tables again" if lost else "")


def promo_tables(ctx) -> Report:
    rep = Report()
    conn = _db(rep)
    if not conn:
        return rep
    with conn:
        found = promo.read(conn)
        sheet = {c["name"] for c in found["tables"].get("sheet", {"columns": []})["columns"]}
        n = rows(conn, "SELECT count(*) FROM promo.sheet")[0][0] if sheet >= {c for c, _, _ in promo.HOMES} else 0
        if not rep.check("The sheet is in your database", n == BONUSES, "" if n == BONUSES else (
                f"It has {n:,} rows, and it should have {BONUSES:,}. " if n else "") + "Run `python -m datashift.tools.promo_sheet` in the VS Code terminal"):
            return rep
        lost = []
        for table, columns in promo.TABLES.items():
            have = {c["name"] for c in found["tables"].get(table, {"columns": []})["columns"]}
            if not have:
                lost.append(f"`promo.{table}`")
            elif missing := [c for c in columns if c not in have]:
                lost.append(f"in `promo.{table}`: {_some(missing, 5)}")
        if not rep.check("The four tables are there, with the columns from the guide", not lost, f"Missing: {'; '.join(lost)}" if lost else ""):
            return rep
        tried = promo.accidents(conn, found)
        happens = [a for a in tried if a["state"] != "safe"]
        rep.check("None of the eight accidents can happen", not happens, happens and f"{happens[0]['title']}? `{happens[0]['table']}` takes it. {happens[0]['why']}" + (
                      f" The map in step 3 shows {'one more' if len(happens) == 2 else f'{len(happens) - 1} more'}." if len(happens) > 1 else "") or "")
        strict, twice = promo.too_strict(found), promo.copies(found)
        rep.check("An ordinary day still works", not strict, " ".join(strict[:2]))
        rep.check("Every fact has only one place", not twice, f"{_some(twice)} is a copy of something that stands in another table. Leave it out, and join when you need it" if twice else "")
        truth = _truth(conn)
        _managers(rep, conn, truth)
        _campaigns(rep, conn, truth)
        _games(rep, conn, truth)
        _bonuses(rep, conn, truth)
        _list(rep, conn, found)
        _changes(rep, conn)
    _file(rep)
    return rep
