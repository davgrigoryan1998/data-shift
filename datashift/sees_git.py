"""The game sees your work, third part: the two repositories of task 3.G. Git is only asked, and only when something in the repositories has changed."""
from __future__ import annotations

from . import teamwork
from .checks.git_task import git
from .checks.level3_team import START, judge
from .sees import KEPT, See, odd, once, wait
from .tools.team_repo import BY_GAME, FIRST, HOME, NAME, REVENUE, SAM, SECOND, SHARED, WINS

GIT = HOME / ".git"
LOOK_AT = [GIT / n for n in ("HEAD", "index", "logs/HEAD", "MERGE_HEAD", "FETCH_HEAD", "packed-refs", "refs/heads/main", "refs/remotes/origin/main", "logs/refs/remotes/origin/main")] \
    + [SHARED / n for n in ("refs/heads/main", "packed-refs")] + [HOME / n for n in (REVENUE, BY_GAME, WINS)]


def _mark() -> tuple:
    def one(path):
        try:
            s = path.stat()
            return s.st_mtime_ns, s.st_size
        except OSError:
            return None
    return tuple(map(one, LOOK_AT))


def _text(name: str) -> str | None:
    try:
        return (HOME / name).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return None


def _lines(*args: str, at=HOME) -> list[str]:
    ok, out = git(*args, at=at)
    return out.splitlines() if ok else []


def _facts() -> dict:
    sam = [f"{SAM[1]} {title}" for title in (FIRST, SECOND)]
    here, known, shared = (_lines("log", ref, "--format=%ae %s", at=at) for ref, at in (("HEAD", HOME), ("refs/remotes/origin/main", HOME), ("main", SHARED)))
    diary = [line.partition(" ") for line in _lines("log", "-g", "--format=%H %gs")]
    wins = set(_lines("log", "--all", "--reflog", "--format=%H", "--", WINS))
    made = next((i for i, (sha, _, what) in enumerate(diary) if sha in wins and what.startswith("commit")), None)
    return {"own": any(teamwork.who(e) == "you" for e in _lines("log", "--all", "--full-history", "--no-merges", "--format=%ae", "--", REVENUE)),
            "fetched": sam[0] in known, "joined": sam[0] in here, "cents": sam[1] in here, "pushed": any(teamwork.who(line.split(" ")[0]) == "you" for line in shared),
            "gone": bool(shared) and sam[0] not in shared, "sam2": sam[1] in shared,
            "merging": (GIT / "MERGE_HEAD").exists() or (GIT / "rebase-merge").exists(), "unmerged": bool(_lines("ls-files", "--unmerged")),
            "dirty": {line.split(None, 1)[-1].strip('"') for line in _lines("status", "--porcelain", "--untracked-files=all")} if (GIT / "index").exists() else set(),
            "files": set(_lines("ls-tree", "-r", "--name-only", "HEAD")), "theirs": set(_lines("ls-tree", "-r", "--name-only", "main", at=SHARED)),
            "shared_game": _lines("rev-parse", "-q", "--verify", f"HEAD:{BY_GAME}") == _lines("rev-parse", "-q", "--verify", f"main:{BY_GAME}", at=SHARED),
            "made": made is not None, "lost": made is not None and any(what.startswith("reset:") for _, _, what in diary[:made])}


def _own_change(f: dict, text: str) -> See:
    if f["own"]:
        return See(True, "Your own change is in a commit.") if f["fetched"] or f["gone"] else \
            wait("Your change is in a commit, but only on your computer. Now try `git push`, and read what Git says.")
    mine = [r for r in teamwork.rules(text) if r["who"] == "you"]
    missing = [r["what"] for r in mine if not r["there"]]
    if missing:
        return wait(f"`{REVENUE}` has neither of your two lines yet." if len(missing) == 2 else f"One of your two lines is there. What's missing: {missing[0]}.")
    return wait("Both lines are saved. Look at them with `git diff`, and then commit them.")


def _merge(f: dict) -> See:
    if f["merging"]:
        return See(True, "Git has stopped in the middle of the merge, and now it waits for you.")
    if f["joined"]:
        return See(True, "Sam's change is in your copy, too.")
    if not f["own"]:
        return wait("First, your own change needs a commit.")
    return wait("You have Sam's commit now, but it isn't in your files yet. Read it, and then merge it.") if f["fetched"] else wait("Your copy doesn't know Sam's commit yet. `git fetch` brings it.")


def _conflict(f: dict, text: str) -> See:
    if not f["merging"] and not f["joined"]:
        return wait("There's no merge open at the moment.")
    if n := teamwork.places(text):
        return wait(f"{'One place' if n == 1 else f'{n} places'} in `{REVENUE}` still {'has' if n == 1 else 'have'} marks.")
    if wrong := judge(text, REVENUE, "country", ("bets", "players", "staked", "revenue"), f["cents"]):
        return odd(f"There are no marks left in `{REVENUE}`, but something is wrong. {wrong}")
    if f["merging"]:
        return wait("The file is right. Now tell Git that it's ready, with `git add`.") if f["unmerged"] else wait("Git knows that the file is ready. Finish the merge with `git commit --no-edit`.")
    if REVENUE in f["dirty"]:
        return wait("Your repair is saved. It needs a commit, too.")
    return See(True, "The shared report has both rules and both new columns.") if f["pushed"] else wait("Your merge is finished, but only on your computer. Now push it.")


def _by_game(f: dict) -> See:
    text = _text(BY_GAME)
    if text is None or not text.strip():
        return wait(f"There's no `{BY_GAME}` in the folder `{NAME}` yet." if text is None else f"`{BY_GAME}` is there, but on your disk it's still empty.")
    wrong = judge(text, BY_GAME, "game", ("revenue",), f["cents"])
    saved = BY_GAME in f["files"] and BY_GAME not in f["dirty"]
    if f["cents"]:
        if wrong:           # what has happened here is the question of this step, so the game doesn't say it
            return wait("Sam's second change is in your copy. Compare the two sums of the report before you push.") if "100 times" in wrong else odd(wrong)
        if not saved:
            return wait("Both sums are the same again. Now commit your repair.")
        return See(True, "Your table shows euros again, and the others have it, too.") if f["shared_game"] else wait("Your repair is in a commit. Now push it.")
    if wrong:
        return odd(wrong)
    if not saved:
        return wait(f"`{BY_GAME}` gives the right numbers. Now commit it.")
    return wait("Sam has pushed something in the meantime. Get the news with `git pull --no-edit`.") if f["sam2"] else wait("Your table is in a commit. Now play Sam, in the window of `data-shift`.")


def _wins(f: dict) -> See:
    if WINS in f["theirs"]:
        return See(True, "The lost commit is back, and Maya has her table.") if f["lost"] else \
            wait("Maya has her table, but you haven't lost it yet, and that's what this step is about. (You don't want to? Then tick this step yourself.)")
    if WINS in f["files"]:
        return wait("Your commit is back. Now push it.") if f["lost"] else wait("The commit is there. Now throw it away, like in the guide.")
    if f["made"]:
        return wait("The commit isn't in your list any more, and the file is gone. Your reflog still knows its name.")
    return wait(f"`{WINS}` is saved. Now commit it.") if (HOME / WINS).is_file() else wait(f"There's no `{WINS}` yet.")


def team() -> dict[int, See]:
    if not HOME.is_dir() or not SHARED.is_dir() or not GIT.exists():
        none = wait("The night report isn't there yet. The program in step 1 makes it.") if not HOME.is_dir() else \
            odd(f"There's a folder `{NAME}`, but its shared repository is missing. `{START} again` starts from the beginning, and keeps your old folder.")
        return {n: once(none) for n in range(1, 6)} | {6: none}
    if KEPT.get("3.G", (None,))[0] != (mark := _mark()):
        f, text = _facts(), _text(REVENUE) or ""
        out = {1: See(True, f"Your copy is there: the folder `{NAME}`, next to `data-shift`."), 2: _own_change(f, text), 3: _merge(f), 4: _conflict(f, text), 5: _by_game(f), 6: _wins(f)}
        if f["gone"]:
            force = odd("Sam's commit is gone from the shared repository. That happens with `git push --force`. **Run checks** says how you get it back.")
            out = {n: s if n < 3 and s.done else force for n, s in out.items()}
        KEPT["3.G"] = (mark, {n: s if s.done or n == 6 else once(s) for n, s in out.items()})
    return KEPT["3.G"][1]
