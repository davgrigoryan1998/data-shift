"""The commits in the player's team repository (task 3.G), for the graph in the guide. It only reads, and every number comes from Git."""
from __future__ import annotations

import re

from .checks.git_task import git
from .tools.team_repo import FIRST, HOME, LENA, REVENUE, SAM, SHARED

MOST = 14           # commits in the graph
RULES = (           # what both of them wanted from revenue.sql: whose wish, in words, how it looks in the file
    ("sam", "no cancelled bets", re.compile(r"\bstatus\s*(?:<>|!=)\s*'cancelled'|\bstatus\s+(?:NOT\s+)?IN\s*\(|\bstatus\s*=\s*'(?:won|lost)'", re.I)),
    ("you", "no test players", re.compile(r"\bis_test\s*(?:=|<>|!=|<|IS)\s*(?:NOT\s+)?\d|\bNOT\s+is_test\b", re.I)),
    ("sam", "the column players", re.compile(r"\bAS\s+players\b", re.I)),
    ("you", "the column staked", re.compile(r"\bAS\s+staked\b", re.I)),
)
MARK = re.compile(r"^(?:<{7}|={7}|>{7})(?: |\r?$)", re.M)


def who(email: str) -> str:
    return {SAM[1]: "sam", LENA[1]: "lena"}.get(email, "you")


def rules(sql: str) -> list[dict]:
    """Which wishes are in the file? While it still has the marks of a conflict, nothing is decided."""
    text = re.sub(r"--.*", "", sql)
    return [{"who": w, "what": what, "there": bool(rule.search(text))} for w, what, rule in RULES]


def places(sql: str) -> int:
    """How many places of a conflict are still open."""
    return len(re.findall(r"^<{7}", sql, re.M)) or bool(MARK.search(sql))


def picture() -> dict:
    """{there, commits: newest first, unknown: what the shared repository has and this copy doesn't know yet, open, merging, rules, gone}"""
    out = {"there": False, "commits": [], "unknown": [], "merging": False, "open": 0, "rules": [], "gone": False, "ahead": 0, "behind": 0, "joined": False}
    ok, top = git("rev-parse", "--show-toplevel", at=HOME) if HOME.is_dir() and SHARED.is_dir() else (False, "")
    if not ok or not top.rstrip("/").endswith(HOME.name):
        return out
    out["there"] = True
    line = "%h%x1f%p%x1f%ae%x1f%s%x1f%D%x1f."          # the point at the end: git() takes away what looks empty
    ok, log = git("log", "--branches", "--remotes", "HEAD", "--topo-order", f"--format={line}", "-n", str(MOST), at=HOME)
    for row in log.splitlines() if ok else ():
        sha, parents, email, title, names, _ = row.split("\x1f")
        refs = [n.removeprefix("HEAD -> ") for n in names.split(", ") if n and n not in ("origin/HEAD", "HEAD")]
        out["commits"].append({"id": sha, "parents": parents.split(), "who": who(email), "title": re.sub(r"^(Merge branch '[^']+') of .+", r"\1", title), "refs": refs, "here": names.split(", ")[0].startswith("HEAD")})

    mine, shared = git("rev-parse", "-q", "--verify", "refs/remotes/origin/main", at=HOME)[1], git("rev-parse", "-q", "--verify", "main", at=SHARED)[1]
    if shared and mine != shared:
        known = git("cat-file", "-e", shared, at=HOME)[0]
        ok, new = git("log", "--format=%ae%x1f%s", "-n", "5", f"{mine}..{shared}", at=SHARED) if mine else (False, "")
        if ok and not known:
            out["unknown"] = [dict(zip(("who", "title"), (who(r.split("\x1f")[0]), r.split("\x1f")[1]))) for r in new.splitlines()]
    ok, log = git("log", "main", "--format=%ae %s", at=SHARED)
    out["gone"] = ok and f"{SAM[1]} {FIRST}" not in log.splitlines()
    ok, both = git("rev-list", "--left-right", "--count", "HEAD...refs/remotes/origin/main", at=HOME)
    if ok:
        out["ahead"], out["behind"] = map(int, both.split())
    out["merging"] = git("rev-parse", "-q", "--verify", "MERGE_HEAD", at=HOME)[0]
    out["joined"] = out["merging"] or f"{SAM[1]} {FIRST}" in git("log", "HEAD", "--format=%ae %s", at=HOME)[1].splitlines()      # both wishes meet in this file
    try:
        text = (HOME / REVENUE).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return out
    out["open"], out["rules"] = places(text), rules(text)
    return out
