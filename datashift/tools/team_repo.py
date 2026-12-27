"""A small repository that you share with Sam, for task 3.G.

    python -m datashift.tools.team_repo          makes it: your copy is the folder night-report, next to data-shift
    python -m datashift.tools.team_repo sam      Sam pushes his next change
    python -m datashift.tools.team_repo again    starts from the beginning. Your old folder gets another name, and nothing is deleted

The place where both of you push to is a folder, too: data/night-report.git. So there's no account and no internet, but Git
works with it exactly like with GitHub. All players and bets are made up.
"""
from __future__ import annotations

import csv
import io
import os
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from ..checks.base import find_program
from ..paths import ROOT

NAME = "night-report"
HOME = ROOT.parent / NAME               # the player's copy
SHARED = ROOT / f"data/{NAME}.git"      # what GitHub is at work
REVENUE, BY_GAME, WINS = "queries/revenue.sql", "queries/by_game.sql", "queries/top_wins.sql"
COLUMNS = ("bet_id", "player_id", "country", "game", "status", "is_test", "stake", "payout")
SAM, LENA = ("Sam Okafor", "sam@playline.example"), ("Lena Novak", "lena@playline.example")
FIRST, SECOND = "Don't count cancelled bets", "Save all money in cents"         # Sam's two changes

README = """# Night report

The numbers that Maya and Daniel get every morning.

- `bets.csv`: a small sample of the bets of one night
- `queries/`: one SQL file for each table of the report
- `report.py`: runs all of them. Try it with `python report.py`
"""
SQL = """\
-- What did we win in each country? Players' bets, minus what we paid back.
WITH counted AS (
    SELECT *
    FROM bets
)
SELECT
    country,
    count(*) AS bets,
    sum(stake - payout) AS revenue
FROM counted
GROUP BY country
ORDER BY revenue DESC;
"""
REPORT = '''\
"""Runs every query in the folder queries, and prints the tables."""
import csv
import sqlite3
from pathlib import Path

here = Path(__file__).parent
db = sqlite3.connect(":memory:")        # a tiny database that's a part of Python
db.execute("CREATE TABLE bets (bet_id INTEGER, player_id INTEGER, country TEXT, game TEXT, status TEXT, is_test INTEGER, stake REAL, payout REAL)")
with open(here / "bets.csv", newline="", encoding="utf-8") as file:
    db.executemany("INSERT INTO bets VALUES (:bet_id, :player_id, :country, :game, :status, :is_test, :stake, :payout)", csv.DictReader(file))

for query in sorted((here / "queries").glob("*.sql")):
    print(f"--- {query.name}")
    result = db.execute(query.read_text(encoding="utf-8"))
    names = [column[0] for column in result.description]
    rows = result.fetchall()
    print("".join(f"{name:>16}" for name in names))
    for row in rows:
        print("".join(f"{value:>16,.2f}" if isinstance(value, float) else f"{str(value):>16}" for value in row))
    if "revenue" in names:
        print(f"Revenue in all: {sum(row[names.index('revenue')] for row in rows):,.2f} euros")
    print()
'''


def bets() -> list[dict]:
    """Always the same 400 bets."""
    rng = random.Random(20261239)
    players = [(1001 + n, rng.choices(("Malta", "Finland", "Estonia", "Ireland"), (5, 4, 2, 3))[0], n in (7, 21, 40)) for n in range(60)]
    rows = []
    for n in range(400):
        player, country, test = rng.choice(players)
        stake = rng.choice((0.5, 1, 2, 2.5, 5, 7.5, 10, 20)) * (20 if test else 1)
        status = rng.choices(("lost", "won", "cancelled"), (62, 30, 8))[0]
        payout = {"lost": 0, "won": round(stake * rng.choice((1.2, 1.5, 2, 2.4, 3)), 2), "cancelled": 0}[status]
        rows.append(dict(zip(COLUMNS, (50001 + n, player, country, rng.choice(("Dragon Gold", "Lucky Reef", "Moon Mail", "Seven Foxes")), status, int(test), stake, payout))))
    return rows


def sheet(rows: list[dict], cents: bool = False) -> str:
    out = io.StringIO()
    w = csv.DictWriter(out, COLUMNS, lineterminator="\n")
    w.writeheader()
    w.writerows({**r, **{k: round(r[k] * 100) if cents else f"{r[k]:.2f}" for k in ("stake", "payout")}} for r in rows)
    return out.getvalue()


def in_cents(sql: str) -> str:
    """Sam's repair of a query: every sum of money becomes euros again."""
    return re.sub(r"\bsum\(([^()]*\b(?:stake|payout)\b[^()]*)\)", r"sum(\1) / 100.0", sql, flags=re.I)


# ------------------------------------------------------------------ Git, for the people who aren't you

class Problem(Exception):
    """Something that the player can repair."""


def git(at: Path, *args: str, who: tuple[str, str] = LENA) -> str:
    exe = find_program("git")
    if not exe:
        raise Problem("Git isn't installed. Get it from https://git-scm.com/install/windows")
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") or k in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM")}
    for part in ("AUTHOR", "COMMITTER"):
        env |= {f"GIT_{part}_NAME": who[0], f"GIT_{part}_EMAIL": who[1]}
    p = subprocess.run([exe, "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=.nothing", "-C", str(at), *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=60)
    if p.returncode:
        raise Problem(f"Git says: {(p.stderr or p.stdout).strip()}")
    return p.stdout.strip()


def _commit(work: Path, who: tuple[str, str], message: str, files: dict[str, str]) -> None:
    for name, text in files.items():
        (work / name).parent.mkdir(parents=True, exist_ok=True)
        (work / name).write_text(text, encoding="utf-8", newline="\n")
    git(work, "add", *files)
    git(work, "commit", "-q", "-m", message, who=who)


def _sams_copy(tmp: str) -> Path:
    git(Path(tmp), "clone", "-q", str(SHARED), "sam")
    return Path(tmp) / "sam"


def has(text: str) -> bool:
    """Is a commit with this title of Sam's in the shared repository?"""
    return f"{SAM[1]} {text}" in git(SHARED, "log", "main", "--format=%ae %s").splitlines()


def make() -> None:
    """The shared repository, the player's copy, and then Sam's first change. So the player's copy is already old, and doesn't know it."""
    if HOME.exists():
        raise Problem(f"The folder {NAME} is already there, next to data-shift. Go on in it, or start from the beginning with: python -m datashift.tools.team_repo again")
    if SHARED.exists():
        _aside(SHARED)
    SHARED.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="datashift-", ignore_cleanup_errors=True) as tmp:
        git(Path(tmp), "init", "-q", "--bare", "-b", "main", str(SHARED))
        work = _sams_copy(tmp)
        git(work, "symbolic-ref", "HEAD", "refs/heads/main")
        _commit(work, LENA, "Start the night report", {".gitattributes": "* text=auto eol=lf\n", "README.md": README, "bets.csv": sheet(bets())})
        _commit(work, SAM, "Print every query as a table", {"report.py": REPORT})
        _commit(work, LENA, "Add revenue by country", {REVENUE: SQL})
        git(work, "push", "-q", "origin", "main")
        git(HOME.parent, "clone", "-q", str(SHARED), NAME)
        git(HOME, "config", "pull.rebase", "false")
        _commit(work, SAM, FIRST, {REVENUE: SQL.replace("    FROM bets\n", "    FROM bets\n    WHERE status <> 'cancelled'\n")
                                   .replace("AS bets,\n", "AS bets,\n    count(DISTINCT player_id) AS players,\n")})
        git(work, "push", "-q", "origin", "main")


def sam() -> None:
    """Sam's second change. It touches other lines than the player's, so Git will merge it without a word."""
    if not SHARED.exists():
        raise Problem("There's no shared repository yet. Start with: python -m datashift.tools.team_repo")
    if has(SECOND):
        raise Problem("Sam has already pushed this change. Go on with step 5.")
    others = [line for line in git(SHARED, "log", "main", "--format=%ae").splitlines() if line not in (SAM[1], LENA[1])]
    if not has(FIRST) or not others:
        raise Problem("Sam is waiting for you: your first change isn't in the shared repository yet. Finish step 4, with git push.")
    with tempfile.TemporaryDirectory(prefix="datashift-", ignore_cleanup_errors=True) as tmp:
        work = _sams_copy(tmp)
        text = (work / REVENUE).read_text(encoding="utf-8")
        if re.search(r"^(<{7}|>{7}|={7})", text, re.M):
            raise Problem(f"{REVENUE} still has the marks of a conflict in it, and you've pushed them. Repair the file, commit it, and push again.")
        _commit(work, SAM, SECOND, {"bets.csv": sheet(bets(), cents=True), REVENUE: in_cents(text)})
        git(work, "push", "-q", "origin", "main")


def _aside(folder: Path) -> Path:
    """Give an old folder another name. Nothing is deleted."""
    n = next(n for n in range(1, 1000) if not folder.with_name(f"{folder.stem}-old-{n}{folder.suffix}").exists())
    new = folder.with_name(f"{folder.stem}-old-{n}{folder.suffix}")
    try:
        folder.rename(new)
    except OSError:
        raise Problem(f"Windows can't rename the folder {folder.name}, because a program uses it. Close the VS Code window and the terminals that are open in it, and try again.") from None
    return new


def main(*args: str) -> int:
    what = args[0] if args else ""
    try:
        if what == "sam":
            sam()
            print(f'Sam has pushed a change: "{SECOND}"\nYour copy doesn\'t know it yet.')
        elif what in ("", "again"):
            if what and HOME.exists():
                print(f"Your old folder is now called {_aside(HOME).name}.")
            make()
            print(f"Done.\n  {NAME}/{'':10}your copy, in {HOME.parent}\n  data/{NAME}.git  the shared repository. At work, that's GitHub")
        else:
            raise Problem(f"I don't know {what!r}. Write sam, again, or nothing.")
    except Problem as exc:
        print(exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
