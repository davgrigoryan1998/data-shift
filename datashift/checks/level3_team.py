"""Task 3.G: did both changes survive? The check reads the shared repository, because that's what the rest of the team gets.

Git is only asked, never told to do anything. The player's queries run on a few bets of the game's own, in the memory.
"""
from __future__ import annotations

import re
import sqlite3
import time

from .. import teamwork
from ..tools.team_repo import BY_GAME, COLUMNS, FIRST, HOME, NAME, REVENUE, SAM, SECOND, SHARED, WINS
from .base import Report
from .git_task import git

START = "python -m datashift.tools.team_repo"
ROWS = [dict(zip(COLUMNS, row)) for row in (         # stake and payout in cents
    (1, 11, "Malta", "Moon Mail", "lost", 0, 1000, 0), (2, 11, "Malta", "Lucky Reef", "won", 0, 500, 725), (3, 12, "Malta", "Moon Mail", "cancelled", 0, 4000, 0),
    (4, 13, "Finland", "Moon Mail", "lost", 0, 231, 0), (5, 14, "Finland", "Lucky Reef", "lost", 1, 30000, 0), (6, 15, "Finland", "Seven Foxes", "won", 0, 200, 150),
    (7, 14, "Malta", "Moon Mail", "cancelled", 1, 7000, 0), (8, 16, "Malta", "Seven Foxes", "lost", 0, 1650, 0))]


def _run(sql: str, cents: bool) -> tuple[list[dict], str]:
    """The player's query on the game's bets: (rows, what went wrong). It can only read."""
    db = sqlite3.connect(":memory:")
    try:
        db.execute("CREATE TABLE bets (bet_id INTEGER, player_id INTEGER, country TEXT, game TEXT, status TEXT, is_test INTEGER, stake REAL, payout REAL)")
        part = 1 if cents else 100
        db.executemany(f"INSERT INTO bets VALUES ({', '.join('?' * len(COLUMNS))})", [(*list(r.values())[:6], r["stake"] / part, r["payout"] / part) for r in ROWS])
        may = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}
        db.set_authorizer(lambda what, *_: sqlite3.SQLITE_OK if what in may else sqlite3.SQLITE_DENY)
        end = time.monotonic() + 3
        db.set_progress_handler(lambda: time.monotonic() > end, 10_000)
        got = db.execute(sql)
        if got.description is None:
            return [], "There's no query in the file."
        names = [c[0].lower() for c in got.description]
        return [dict(zip(names, row)) for row in got.fetchmany(1000)], ""
    except (sqlite3.Error, sqlite3.Warning, ValueError) as exc:
        return [], str(exc)
    finally:
        db.close()


def _right(key: str, cancelled: bool = False, tests: bool = False) -> dict[str, dict]:
    """What the query should give, or what it gives when a rule is missing."""
    out: dict[str, dict] = {}
    for r in ROWS:
        if (r["status"] != "cancelled" or cancelled) and (not r["is_test"] or tests):
            g = out.setdefault(r[key], {"bets": 0, "players": set(), "staked": 0, "revenue": 0})
            g["bets"] += 1
            g["players"].add(r["player_id"])
            g["staked"] += r["stake"] / 100
            g["revenue"] += (r["stake"] - r["payout"]) / 100
    return {k: {**g, "players": len(g["players"])} for k, g in out.items()}


def _same(rows: list[dict], key: str, right: dict[str, dict], columns: tuple[str, ...], times: float = 1) -> bool:
    got = {r.get(key): r for r in rows}
    if len(rows) != len(right) or set(got) != set(right):
        return False
    money = lambda c: times if c in ("staked", "revenue") else 1         # noqa: E731
    return all(isinstance(got[k].get(c), (int, float)) and abs(got[k][c] - right[k][c] * money(c)) < 0.006 for k in right for c in columns)


def _shared(name: str) -> str | None:
    """A file as the rest of the team gets it."""
    ok, text = git("show", f"main:{name}", at=SHARED)
    return text if ok else None


def _query(name: str, key: str, columns: tuple[str, ...], cents: bool, step: str) -> str:
    """What's wrong with a query in the shared repository. Empty if nothing is."""
    sql = _shared(name)
    if sql is None:
        here = (HOME / name).is_file()
        return f"The file is in your folder, but the shared repository doesn't have it. Commit it, then `git push` ({step})." if here else f"The file isn't there yet ({step})."
    return judge(sql, name, key, columns, cents)


def judge(sql: str, name: str, key: str, columns: tuple[str, ...], cents: bool) -> str:
    """What's wrong with the text of a query, wherever it comes from. Empty if nothing is."""
    if teamwork.places(sql):
        return "The marks of the conflict (`<<<<<<<`) are still in the file, and now Sam has them, too. Repair the file, commit it and push."
    rows, wrong = _run(sql, cents)
    if wrong:
        twice = len(re.findall(r"\bWHERE\b", re.sub(r"--.*", "", sql), re.I)) > 1
        return f"The database says `{wrong}`." + (" A query can have only one `WHERE`. Put the second rule behind it, with `AND`." if twice else " Run `python report.py` before you push.")
    missing = [c for c in (key, *columns) if rows and c not in rows[0]]
    if missing:
        whose = {"players": " That was Sam's.", "staked": " That was yours."}.get(missing[0], "")
        return f"The column `{missing[0]}` is missing.{whose}"
    if _same(rows, key, _right(key), columns):
        return ""
    if cents and _same(rows, key, _right(key), columns, 100):
        return "The amounts are 100 times too big. Since Sam's change, `bets.csv` has cents: divide by `100.0`."
    if _same(rows, key, _right(key), ("bets",) if "bets" in columns else ("revenue",)):
        return "The right bets are in it, but the money isn't right. Revenue is `sum(stake - payout)`" + (", divided by `100.0`." if cents else ".")
    for times in (1, 100) if cents else (1,):
        for cancelled, tests, says in ((True, False, "Cancelled bets still count. Sam's rule is lost." if name == REVENUE else "Cancelled bets still count."),
                                       (False, True, "Test players still count. Your own rule is lost." if name == REVENUE else "Test players still count."),
                                       (True, True, "Cancelled bets and test players still count. Both rules need an `AND` between them, and not an `OR`." if re.search(r"\bOR\b", sql, re.I) else
                                        "Cancelled bets and test players still count.")):
            if _same(rows, key, _right(key, cancelled, tests), columns, times):
                return says
    if re.search(r"\bOR\b", sql, re.I):
        return "With `OR`, a bet counts if only one of the two rules is right. Both have to be right: write `AND`."
    return "On a few bets of the game, the numbers aren't right. Does it leave out cancelled bets and test players, and nothing else?"


def team_repo(ctx) -> Report:
    rep = Report()
    there = HOME.is_dir() and SHARED.is_dir()
    ok, top = git("rev-parse", "--show-toplevel", at=HOME) if there else (False, "")
    ok = ok and top.rstrip("/").endswith("/" + NAME)
    if not rep.check(f"Your copy `{NAME}` and the shared repository are there", ok, "" if ok else
                     f"The game looks for `{HOME}`. Run `{START}` in the project folder (step 1)." if not HOME.is_dir() else
                     f"The two don't belong together anymore. Start from the beginning with `{START} again`. It keeps your old folder."):
        return rep

    ok, log = git("log", "--all", "--full-history", "--no-merges", "--format=%ae", "--", REVENUE, at=HOME)
    own = any(teamwork.who(e) == "you" for e in log.splitlines())
    if not rep.check(f"You've changed `{REVENUE}` in a commit of your own", own, "" if own else "Change the file, then `git commit -am \"…\"` (step 2)."):
        return rep

    if git("rev-parse", "-q", "--verify", "MERGE_HEAD", at=HOME)[0]:
        left = [line.split("\t")[-1] for line in git("ls-files", "--unmerged", at=HOME)[1].splitlines()]         # git diff would write into the index
        rep.fail("No merge is waiting", f"Git still waits for you: `{left[0]}`. Repair it, then `git add {left[0]}` and `git commit --no-edit` (step 4)." if left else
                 "All places are solved. Finish the merge with `git commit --no-edit` (step 4).")
        return rep

    history = git("log", "main", "--format=%ae %s", at=SHARED)[1].splitlines()
    pushed = any(teamwork.who(line.split(" ")[0]) == "you" for line in history)
    first, second = (f"{SAM[1]} {title}" in history for title in (FIRST, SECOND))
    if not first:
        lost = next((line.split(" ")[0] for line in git("log", "--all", "--reflog", "--format=%h %ae %s", at=HOME)[1].splitlines() if line.endswith(f" {SAM[1]} {FIRST}")), None)
        rep.fail("Sam's work is still in the shared repository", "Sam's commit is gone. That happens with `git push --force`. " + (
            f"Your copy still knows it: `git merge {lost}`, and then `git push`, without `--force`." if lost else f"Start from the beginning: `{START} again`."))
        return rep
    rep.check("Sam's work is still in the shared repository", True)
    if not pushed:
        known = git("merge-base", "--is-ancestor", "refs/remotes/origin/main", "HEAD", at=HOME)[0] and git("log", "--format=%s", "HEAD", at=HOME)[1].splitlines().count(FIRST)
        rep.fail(f"The shared `{REVENUE}` has both changes", "You've merged, but nobody else can see it yet. Run `git push` (step 4)." if known else
                 "Your change isn't there yet. First bring Sam's change into your copy, with `git fetch` and `git merge origin/main` (step 3).")
        return rep
    wrong = _query(REVENUE, "country", ("bets", "players", "staked", "revenue"), second, "step 4")
    rep.check(f"The shared `{REVENUE}` has both changes", not wrong, wrong)

    if not rep.check("Sam's second change is there", second, "" if second else f"Run `{START} sam` in the window of `data-shift` (step 5)."):
        return rep
    wrong = _query(BY_GAME, "game", ("revenue",), True, "step 5")
    rep.check(f"The shared `{BY_GAME}` is right, although Git saw no conflict", not wrong, wrong)
    sql = _shared(WINS)
    wrong = _run(sql, True)[1] if sql else ""
    rep.check(f"`{WINS}` is back, and Maya gets it", bool(sql) and not wrong, f"The database says `{wrong}`." if wrong else "" if sql else
              f"The shared repository doesn't have `{WINS}`. " + ("It's in your folder: commit and push it." if (HOME / WINS).is_file() else "Find the lost commit with `git reflog`, merge it and push (step 6)."))

    waiting = git("status", "--porcelain", at=HOME)[1].splitlines()
    here, shared = git("rev-parse", "main", at=HOME)[1], git("rev-parse", "main", at=SHARED)[1]
    rep.check("Your copy and the shared repository are the same", not waiting and here == shared,
              f"Not in a commit yet: `{waiting[0].split(None, 1)[-1]}`." if waiting else "" if here == shared else
              "Your `main` has commits that nobody else can see. Run `git push`." if git("merge-base", "--is-ancestor", shared, "main", at=HOME)[0] else
              "Bring in what the others have done with `git pull --no-edit`, then `git push`.")
    return rep
