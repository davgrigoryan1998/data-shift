"""What Git says when it stops, in plain words. pasted.py asks here.

Git writes much for one problem, and its last lines are mostly tips. So the rules look for the line that says what happened. The ones
under LATE only count if there's nothing better. The messages in tests/git.txt are real: they come from Git 2.56.
"""
from __future__ import annotations

import difflib
import re
from typing import Callable, NamedTuple

from .sqlerrors import Advice

WORDS = ("add", "blame", "branch", "checkout", "cherry-pick", "clone", "commit", "config", "diff", "fetch", "init", "log", "merge", "pull", "push", "rebase", "reflog", "remote", "reset",
         "restore", "revert", "show", "stash", "status", "switch", "tag")
HOW = {
    "waits": "Git has stopped in the middle and waits for you. Nothing is lost, and `git status` always says what comes next.",
    "safe": "Git has changed nothing. It says no because something would be lost otherwise.",
    "words": "Git didn't understand the command, so nothing has happened.",
    "place": "This is about where the repositories are. Your commits are safe.",
    "fine": "This isn't an error. Git only tells you where you are.",
}


class Found(NamedTuple):
    said: str
    advice: Advice
    how: str


Rule = tuple[str, str, Callable[[re.Match, list[str]], Advice]]


def _files(lines: list[str]) -> list[str]:
    """The files that Git names under a message, each in a line that begins with a tab."""
    return [f"`{x.strip()}`" for x in lines if re.match(r"\t|\s{4,}\S+$", x) and "." in x and " " not in x.strip()][:3]


def _overwritten(m: re.Match, lines: list[str]) -> Advice:
    names = ", ".join(_files(lines)) or "a file"
    if m["what"] == "untracked":
        return Advice(f"The others have added {names}, and you have a file with the same name that Git doesn't know yet.",
                      "Is yours important? Give it another name, or commit it first. Then do it again.")
    return Advice(f"You've changed {names}, but there's no commit of it yet. Now a new version would be written over it.",
                  "Commit your changes first. If they aren't ready: `git stash`, then your command again, and at the end `git stash pop`.")


def _rejected(m: re.Match, lines: list[str]) -> Advice:
    why = m["why"]
    if why == "stale info":
        return Advice("Somebody has pushed to this branch since your last `git fetch`. So `--force-with-lease` has just saved their work.", "Look at it first: `git fetch`, and then `git log HEAD..origin/main`.")
    if why == "protected branch hook declined" or "protected" in why:
        return Advice(f"Nobody may push to `{m['to']}` directly.", "Push a branch of your own (`git switch -c my-change`, `git push -u origin my-change`), and open a pull request.")
    if why not in ("fetch first", "non-fast-forward"):
        return Advice(f"The other side doesn't want this push: {why}.", "The lines with `remote:` above it mostly say why.")
    return Advice(f"The shared `{m['to']}` has commits that your copy doesn't have. Somebody was faster.",
                  "Bring them in with `git pull --no-edit`, run your tests, and push again. Don't use `--force`: it would throw away the work of the others.")


def _conflict(m: re.Match, lines: list[str]) -> Advice:
    if m["kind"] == "modify/delete":
        return Advice(f"One side has changed `{m['gone']}`, and the other side has deleted it.", f"Ask why it was deleted. To keep the file: `git add {m['gone']}`. To let it go: `git rm {m['gone']}`. Then `git commit --no-edit`.")
    name = m["name"] or "the file"
    if any("could not apply" in x.lower() for x in lines):
        return Advice(f"While Git was writing your commits again, it found a place in `{name}` that somebody else has changed, too.",
                      f"Write what both of you wanted, and remove the marks. Then `git add {name}`, and `git rebase --continue`. The way out: `git rebase --abort`.")
    if any("stash entry is kept" in x for x in lines):
        return Advice(f"`{name}` has changed since you put your work into the drawer.", f"Write what should be there, remove the marks, and `git add {name}`. Your stash is still there. When all is right: `git stash drop`.")
    return Advice(f"You and somebody else have changed the same lines in `{name}`. Git can't know which version is right.",
                  f"Open it, look for `<<<<<<<`, and write what **both** wanted. Remove the marks and test it. Then `git add {name}` and `git commit --no-edit`. The way out: `git merge --abort`.")


def _unknown_name(m: re.Match, lines: list[str]) -> Advice:
    name = m["name"]
    if re.match(r"HEAD~\d+$", name):
        return Advice(f"There's no `{name}`: the history isn't that long.", "`git log --oneline` shows how many commits there are.")
    if "origin" in name or "/" in name:
        near = difflib.get_close_matches(name, ["origin/main", "origin/master", "HEAD..origin/main"], 1, 0.75)
        if near and near[0] != name:
            return Advice(f"Git doesn't know the name `{name}`.", f"Do you mean `{near[0]}`? `git branch -a` shows all of them.")
        return Advice(f"Git doesn't know the name `{name}`.", "`git fetch` brings new branches of the others, and `git branch -a` shows all names.")
    if re.fullmatch(r"[0-9a-f]{5,40}", name):
        return Advice(f"This repository has no commit `{name}`.", "Did you copy it from a guide? Yours have other names. Look for yours with `git log --oneline` or `git reflog`.")
    return Advice(f"Git doesn't know a branch or a commit with the name `{name}`.", "`git branch -a` shows the branches, and `git log --oneline` the commits. Look for a typing mistake.")


def _path(m: re.Match, lines: list[str]) -> Advice:
    words = [w for line in lines if (w := re.match(r"error: pathspec '([^']+)' did not match", line))]
    if len(words) > 1 or words and "." not in m["name"] and "/" not in m["name"]:
        return Advice(f"Git takes `{m['name']}` for the name of a file.", "Is it a word of your message? A message with spaces needs quotes: `git commit -m \"Leave out test players\"`. Is it a branch? Then Git doesn't know it: `git branch -a`.")
    return Advice(f"There's no file `{m['name']}` here.", "Did you save it? `git status` shows the new files with their exact names. And is your terminal in the right folder?")


def _command(m: re.Match, lines: list[str]) -> Advice:
    near = difflib.get_close_matches(m["name"], WORDS, 1, 0.6)
    return Advice(f"Git has no command `{m['name']}`.", f"Do you mean `git {near[0]}`?" if near else "`git help` shows the ones that you need most.")


def say(what: str, fix: str) -> Callable[[re.Match, list[str]], Advice]:
    return lambda m, lines: Advice(what.format(**m.groupdict()), fix.format(**m.groupdict()))


UNMERGED = say("There's still a conflict from before that nobody has solved.", "`git status` shows the files under `Unmerged paths`. Repair them, `git add` each of them, and then `git commit --no-edit`. The way out: `git merge --abort`.")
RULES: list[Rule] = [
    (r"^CONFLICT \((?P<kind>[^)]+)\): (?:Merge conflict in (?P<name>.+)|(?P<gone>\S+) deleted in .+|.+)$", "waits", _conflict),
    (r"^! \[(?:remote )?rejected\]\s+\S+ -> (?P<to>\S+) \((?P<why>.+)\)$", "safe", _rejected),
    (r"^error: (?:Your local changes to the following files|The following (?P<what>untracked) working tree files) would be overwritten by", "safe", _overwritten),
    (r"^error: (?:Merging|Pulling|Committing|Cherry-picking|Reverting) is not possible because you have unmerged files", "waits", UNMERGED),
    (r"^(?:fatal|error): You have not concluded your merge", "waits",
     say("The merge from before isn't finished: all places are solved, only its commit is missing.", "`git commit --no-edit` finishes it. Then do it again.")),
    (r"^fatal: cannot switch branch while (?P<what>\w+)", "waits", say("You're in the middle of something ({what}), so you can't go to another branch.", "Finish it first (`git status` says how), or go back with `git merge --abort`.")),
    (r"^fatal: There is no merge to abort", "fine", say("No merge is open, so there's nothing to go back from.", "Is it already finished? `git log --oneline --graph -5` shows it.")),
    (r"^fatal: Need to specify how to reconcile divergent branches", "safe",
     say("Both sides have new commits, and Git wants to know how to bring them together.", "`git pull --no-rebase --no-edit` makes a merge, like in task 3.G. To answer it for always: `git config pull.rebase false`.")),
    (r"^fatal: Not possible to fast-forward, aborting", "safe", say("Both sides have new commits, but Git may only move forward here (`--ff-only`).", "`git pull --no-rebase --no-edit` makes a merge.")),
    (r"^fatal: refusing to merge unrelated histories", "safe",
     say("These two repositories don't have one commit in common.", "This happens when GitHub has already made a README, and you started your own repository at home. Make sure that it's the right repository. Then `git pull origin main --allow-unrelated-histories` brings them together once.")),
    (r"^(?:error|fatal): pathspec '(?P<name>[^']+)' did not match", "words", _path),
    (r"^merge: (?P<name>\S+) - not something we can merge", "words", _unknown_name),
    (r"^fatal: ambiguous argument '(?P<name>[^']+)': unknown revision", "words", _unknown_name),
    (r"^fatal: (?:invalid reference|bad revision|Not a valid object name)[: ]+'?(?P<name>[^' ]+)'?", "words", _unknown_name),
    (r"^git: '(?P<name>[^']+)' is not a git command", "words", _command),
    (r"^fatal: [Tt]he current branch (?P<name>\S+) has no upstream branch", "place", say("The shared repository doesn't have your branch `{name}` yet.", "Send it there the first time with `git push -u origin {name}`. After that, `git push` is enough.")),
    (r"^fatal: a branch named '(?P<name>[^']+)' already exists", "safe", say("There's already a branch `{name}`.", "Go to it with `git switch {name}`, without `-c`. Or take another name.")),
    (r"^error: [Tt]he branch '(?P<name>[^']+)' is not fully merged", "safe",
     say("The branch `{name}` has commits that aren't in any other branch.", "Merge it first. If you really don't need them, `git branch -D {name}` with a big D deletes it.")),
    (r"^error: src refspec (?P<name>\S+) does not match any", "words", say("You have no branch `{name}` to push.", "`git branch` shows yours. If there's no branch at all, the first commit is still missing.")),
    (r"^fatal: not a git repository", "place", say("This folder doesn't belong to a Git repository.", "Look at the end of the line before your command: is this the right folder? `cd` brings you to the other one.")),
    (r"^fatal: detected dubious ownership in repository at '(?P<name>[^']+)'", "place", say("This folder belongs to another user of the computer, so Git is careful.", "If you trust it: `git config --global --add safe.directory \"{name}\"`.")),
    (r"^fatal: '(?P<name>[^']+)' does not appear to be a git repository", "place",
     say("Git doesn't find a shared repository under `{name}`.", "`git remote -v` shows the address behind every name. If it's wrong: `git remote set-url origin`, with the right address.")),
    (r"^fatal: repository '(?P<name>[^']+)' (?:not found|does not exist)", "place", say("There's no repository at `{name}`, or your account may not see it.", "Compare it with the address in your browser. If the repository is private, sign in with the right account.")),
    (r"^error: remote (?P<name>\S+) already exists", "place", say("This repository already has an address under the name `{name}`.", "`git remote -v` shows it. To change it: `git remote set-url {name}`, with the new address.")),
    (r"^\*\*\* Please tell me who you are", "safe",
     say("Git doesn't know yet whose name it should write into the commit.", "Once is enough: `git config --global user.name \"Your Name\"` and `git config --global user.email \"you@example.com\"`. Then commit again.")),
    (r"^fatal: Unable to create '.*index\.lock': File exists", "safe",
     say("Another Git command is still working in this repository. Maybe it's VS Code, or an open editor window.", "Wait a moment, and try again. If it stays like that, close VS Code, and then delete the file `.git/index.lock`.")),
    (r"^error: commit (?P<name>\w{7})\w* is a merge but no -m option was given", "words", say("`{name}` is a merge, so it has two parents. Git doesn't know which side should stay.", "`git revert -m 1 {name}` keeps the side of `main`.")),
    (r"^error: switch `(?P<name>\w+)' requires a value", "words", say("Something is missing after `-{name}`.", "A commit needs its message there, in quotes: `git commit -m \"Leave out test players\"`.")),
    (r"^You are in 'detached HEAD' state", "fine",
     say("You're looking at an old commit, and you aren't on a branch.", "Look around as long as you want. `git switch -` brings you back. If you want to keep commits from here: `git switch -c new-name`.")),
]
LATE: list[Rule] = [
    (r"^Automatic merge failed; fix conflicts", "waits", UNMERGED),
    (r"^error: failed to push some refs to", "safe", say("The push didn't work.", "The reason is a few lines above it. Paste that, too.")),
    (r"^fatal: Exiting because of an unresolved conflict", "waits", UNMERGED),
    (r"^nothing to commit, working tree clean", "fine", say("There's nothing new to save: your files are the same as in the last commit.", "Did you save the file in the editor? If the commit is already there, all is well: `git log --oneline -3`.")),
    (r"^no changes added to commit", "fine", say("You have changes, but you haven't said yet which ones belong into the commit.", "`git add`, with the name of the file. Then commit again.")),
]


def marks(lines: list[str]) -> Advice | None:
    """A program stumbles over a file that still has the marks of a conflict in it."""
    text = "\n".join(lines)
    sql = re.search(r"syntax error at or near \"(?:<{2,}|>{2,}|={3,})\"|near \"(?:<<|>>)\": syntax error", text)
    python = re.search(r"SyntaxError|IndentationError", text) and re.search(r"^\s*(?:<{7} \S|>{7} \S|={7}$)", text, re.M)
    if not sql and not python:
        return None
    return Advice("The marks of a merge conflict are still in this file.", "Look for `<<<<<<<`, `=======` and `>>>>>>>`. Between them stand your version and the one of the others. Write what both wanted, and remove all lines with marks.")


def sqlite(said: str) -> Advice | None:
    """The little database in Python that report.py of task 3.G uses."""
    if not (m := re.search(r"sqlite3\.\w+: (.+)$", said)):
        return None
    where = " In task 3.G, the last line with `---` above the error says in which file."
    if m2 := re.match(r"near \"(.+?)\": syntax error", m[1]):
        if m2[1].upper() == "WHERE":
            return Advice("There's a `WHERE` at a place where none can be. Mostly, it's the second one.", "A query has only one `WHERE`. Put the second rule behind the first one, with `AND`." + where)
        return Advice(f"The database didn't expect `{m2[1]}` at this place.", "Look at the end of the line before it. Is there a comma missing, or one too many?" + where)
    if m2 := re.match(r"no such column: (\S+)", m[1]):
        return Advice(f"There's no column `{m2[1]}` in these tables.", "Look for a typing mistake. The first line of `bets.csv` has the names of all columns." + where)
    if m2 := re.match(r"no such table: (\S+)", m[1]):
        return Advice(f"There's no table `{m2[1]}`.", "The night report has only one table: `bets`." + where if m2[1] not in ("counted",) else "`counted` is the name of the first part of the query, `WITH counted AS (…)`. Is it still there?" + where)
    return None


def read(lines: list[str]) -> Found | None:
    """The last message in the text. A tip of Git after it doesn't count."""
    for rules in (RULES, LATE):
        for line in reversed(lines):
            text = line.strip()
            if text and len(text) < 1000:
                for rule, how, advice in rules:
                    if m := re.search(rule, text):
                        return Found(text, advice(m, lines), HOW[how])
    return None
