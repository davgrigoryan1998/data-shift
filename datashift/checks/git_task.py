"""Task 1.G: read the player's Git history.

Every command here only reads. Nothing is staged, committed, switched or merged, and --no-optional-locks keeps Git
from even refreshing its index while the player works.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from ..paths import ROOT
from .base import Report, find_program, other_letters

REPORT = "sql/1.G_bets_by_country.sql"
GENERATOR = "generator/generate.py"
COMPOSE = ("docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml")


def git(*args: str, at: Path = ROOT) -> tuple[bool, str]:
    """Run a Git command that only reads, in the project folder (or in another repository). Returns (worked, its output or its error)."""
    exe = find_program("git")
    if not exe:
        return False, "Git isn't installed. Get it from [git-scm.com](https://git-scm.com/install/windows)"
    try:
        p = subprocess.run([exe, "--no-optional-locks", "-c", "core.quotepath=off", "-C", str(at), *args],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)
    return p.returncode == 0, (p.stdout if p.returncode == 0 else p.stderr).strip()


def _files(ref: str) -> set[str]:
    """Every file in a commit or branch, in small letters (empty when it doesn't exist)."""
    ok, out = git("ls-tree", "-r", "--name-only", ref)
    return set(out.lower().splitlines()) if ok else set()


def _any(*names: str) -> list[str]:
    """For Git: these files or folders, however their capital letters are written."""
    return [f":(icase){n}" for n in names]


def _add(names: list[str], then: str) -> str:
    """What to do with work that isn't in a commit yet. A folder with another capital letter comes first: `git add` would skip it."""
    rename = next(filter(None, map(other_letters, names)), "")
    return f"{rename}. Then {then[0].lower()}{then[1:]}" if rename else then


def _reflog() -> list[tuple[str, str]]:
    """What happened to HEAD on this computer, newest first: (commit, "merge my-idea: Fast-forward")."""
    ok, out = git("reflog", "show", "HEAD", "--format=%H %gs", "-n", "500")
    return [tuple(line.split(" ", 1)) for line in out.splitlines() if " " in line] if ok else []


def _merged_branch(log: list[tuple[str, str]]) -> str | None:
    """The branch whose merge brought in the report (or a change to it)."""
    for (new, what), (old, _) in zip(log, log[1:]):
        m = re.match(r"(?:merge (\S+)|pull\b[^:]*):", what)
        if m and git("diff", "--name-only", old, new, "--", *_any(REPORT))[1]:
            return m.group(1) or "a pull request"
    return None


def _came_from(log: list[tuple[str, str]], branch: str) -> str | None:
    """The main line, if the player is still on the branch they made for the report."""
    for _, what in log:
        m = re.match(r"checkout: moving from (\S+) to (\S+)$", what)
        if m:
            files = _files(m.group(1))
            return m.group(1) if m.group(2) == branch and GENERATOR in files and REPORT.lower() not in files else None
    return None


def saved_with_git(ctx) -> Report:
    rep = Report()
    ok, top = git("rev-parse", "--show-toplevel")
    here = ok and Path(top).resolve() == ROOT.resolve()
    if not rep.check("Your project folder is a Git repository", here,
                     "" if here else "The project folder has no Git history of its own. Open the VS Code terminal there, run "
                     "`git init`, and continue with step 2." if ok or "not a git repository" in top else top[:300]):
        return rep

    saved = _files("HEAD")
    compose = next((n for n in COMPOSE if (ROOT / n).exists()), None)
    mine = [f for f in (compose, GENERATOR, "sql/1.S2_bets_by_status.sql") if f and (f == GENERATOR or (ROOT / f).exists())]
    missing = [f for f in mine if f.lower() not in saved]
    rep.check("Your database setup, your generator and your reports are in a commit", not missing,
              ", ".join(mine) if not missing else
              f"Not in a commit yet: {', '.join(missing)}. " + _add(missing, f"Run `git add {' '.join(missing)}`, then `git commit -m \"…\"` (step 3)."))

    tracked = ".env" in saved or bool(git("ls-files", "--", ".env")[1])
    leaked = not tracked and bool(git("log", "--all", "--format=%h", "-n", "1", "--", ".env")[1])
    rep.check("`.env` isn't in Git", not tracked,
              "Git has your password! Run `git rm --cached .env`, make sure `.gitignore` has the line `.env`, and commit. "
              "Then change the password." if tracked else
              "An older commit still has it, so change that password before you push to GitHub." if leaked else "")

    ok, made = git("log", "--all", "--format=%H", "-n", "1", "--", *_any(REPORT))
    if not rep.check(f"Maya's report `{REPORT}` is in a commit", bool(ok and made),
                     "" if ok and made else
                     "The file is in your folder, but not in a commit. " + _add([REPORT], f"Run `git add {REPORT}`, then `git commit -m \"…\"` (step 5).")
                     if (ROOT / REPORT).exists() else "Make a branch, create the file there and commit it (step 5)."):
        return rep

    branch = git("branch", "--show-current")[1]
    log = _reflog()
    merged = _merged_branch(log)
    home = None if merged else _came_from(log, branch)
    done = bool(merged) and REPORT.lower() in saved and branch != merged
    if done:
        detail = f"{merged} → {branch or 'your main line'}"
    elif home:
        detail = f"You're still on the branch `{branch}`. Go back with `git switch {home}`, then run `git merge {branch}` (steps 6 and 7)."
    elif merged and branch == merged:
        detail = f"You're on the branch `{branch}` again. Go back to your main line with `git switch -`."
    elif REPORT.lower() not in saved:
        names = [b for b in git("branch", "--contains", made, "--format=%(refname:short)")[1].splitlines() if b != branch]
        detail = (f"The report is only on the branch `{names[0]}`. Run `git merge {names[0]}` (step 7)." if names else
                  "Your main line doesn't have the report. Do steps 5 to 7 again.")
    else:
        detail = (f"The report was saved directly on `{branch}`, without a branch. Practise it with a small change: "
                  "`git switch -c try/second-go`, change something in the report, `git add` and `git commit` it, then "
                  "`git switch -` and `git merge try/second-go`.")
    rep.check("The report was made on a branch and merged into your main line", done, detail)

    ok, waiting = git("status", "--porcelain", "--", *_any(*([compose] if compose else []), "generator", "practice", "sql"))
    names = [line.split(None, 1)[1].strip('"') for line in waiting.splitlines()] if ok else []
    rep.check("Nothing of yours is waiting to be saved", ok and not names,
              "" if ok and not names else
              f"Changed since your last commit: {', '.join(names[:4])}{'…' if len(names) > 4 else ''}. "
              + _add(["generator", "practice", "sql"], "Look with `git status` and `git diff`, then add and commit."))
    return rep
