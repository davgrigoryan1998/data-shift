"""What Linux, Docker and the Windows terminal say when a command doesn't work, in plain words.

pasted.py asks here when no other tool has written the text. The messages in tests/shell.txt are real: they come from Bash 5.2,
from the `sh` of Debian, from Docker 29 and from Windows PowerShell 5.1.
"""
from __future__ import annotations

import difflib
import re
from typing import Callable, NamedTuple

from .sqlerrors import Advice

SERVER = "reports-01"
START = "python -m datashift.tools.old_server"
GO_IN = f"docker exec -it -u data {SERVER} bash"

LINUX = ("awk", "cat", "chmod", "chown", "cut", "df", "du", "find", "free", "grep", "gunzip", "gzip", "head", "kill", "less", "ls", "pgrep", "pkill", "ps", "sed", "sort", "stat",
         "su", "sudo", "tail", "top", "touch", "tr", "uniq", "wc", "which", "whoami", "xargs", "zcat", "zgrep", "bash", "cd", "cp", "date", "echo", "mkdir", "mv", "pwd", "rm", "sleep", "tar")
ONLY_THERE = set(LINUX) - {"cat", "cd", "cp", "echo", "kill", "ls", "mkdir", "mv", "ps", "pwd", "rm", "sleep", "sort", "tar"}         # PowerShell knows these, too
MINE = ("code", "dbt", "docker", "duckdb", "git", "pip", "python", "terraform", "winget", "wsl")
EDITORS = ("emacs", "nano", "vi", "vim")
CRLF_FIX = "Look at it: `head -1 {0} | cat -A` shows `^M` at the end. Repair it: `sed -i 's/\\r$//' {0}`. If the script comes from your computer, click **CRLF** at the bottom right of VS Code, choose **LF**, save it, and copy it again."

HOW = {
    "killed": "There's no traceback and no line number, because the program didn't stop by itself. So the lines before it only show how far it came.",
    "linux": "A message in Linux has parts with a `:` between them. First comes the program that speaks, then the thing that it's about, and at the end the reason.",
    "docker": "This is Docker on your own computer. Nothing on the server has said anything yet.",
    "windows": "This is the terminal of Windows. It didn't find a program with this name, so nothing has started.",
}


class Found(NamedTuple):
    kind: str           # linux, docker or windows
    said: str           # the line of the message
    advice: Advice


def _name(path: str) -> str:
    return path.removeprefix("./")


# ---------------------------------------------------------------- Linux

def _denied(m: re.Match) -> Advice:
    who, thing = m["who"], m["thing"]
    if re.search(r"\bcd$", who):
        return Advice(f"You may not go into the folder `{thing}`.", "It belongs to another user. `ls -ld` with its name shows whose it is, and what the others may do.")
    if re.fullmatch(r"\W*(?:/\S*/)?(?:ba|da)?sh(?:: (?:line )?\d+)?", who) and (thing.startswith("./") or thing.endswith((".sh", ".py"))):
        return Advice(f"You may not start `{_name(thing)}`: its rights have no `x`.", f"`ls -l` shows the rights. Add the missing one: `chmod +x {_name(thing)}`")
    return Advice(f"You may not open `{thing}` as this user.", "`whoami` says who you are, and `ls -l` shows who the owner is and what the others may do. Often this isn't a mistake: somebody wants it like that.")


def _missing_program(m: re.Match) -> Advice:
    thing = m["thing"]
    if thing.startswith(("$'\\r'", "\r")):
        return Advice("This script has Windows line ends: every line ends with an invisible letter too many.", CRLF_FIX.format(_script(m["who"]) or "script.sh"))
    if "/" in thing:            # sh says only `not found` for a file that's there
        return Advice(f"`{thing}` isn't there, or Linux can't find the program in its first line.", "Is the file there (`ls -l`)? Then it probably has Windows line ends. " + CRLF_FIX.format(_name(thing)))
    if thing in MINE:
        return Advice(f"There's no `{thing}` on this computer: you're on the server, and `{thing}` is on your own one.", "Open a second terminal with the **+** in VS Code, or come out with `exit`.")
    if thing in EDITORS:
        return Advice(f"There's no `{thing}` here. Many small servers have no editor.", "`cat` shows a file, and `sed -i` changes it. For a longer change, write the file on your own computer and copy it here.")
    near = difflib.get_close_matches(thing, LINUX, 1, 0.6)
    place = _script(m["who"])
    line = re.search(r"line (\d+)", m["who"])
    return Advice(f"There's no program with the name `{thing}` here" + (f". It's in line {line[1]} of `{place}`." if place and line else "."),
                  f"Do you mean `{near[0]}`?" if near and near[0] != thing else "Look for a typing mistake. If the name is right, the program isn't installed on this computer.")


def _script(who: str) -> str:
    m = re.match(r"(\S+\.sh)\b", who)
    return _name(m[1]) if m else ""


def _not_there(m: re.Match) -> Advice:
    thing = m["thing"].strip("'‘’\"`")
    what = f"There's no file or folder `{thing}`."
    if thing.startswith("/tmp/") and m["who"].startswith("cp"):
        return Advice(what, f"Has the file arrived? On your own computer, `docker cp` copies it: `docker cp server/{thing[5:]} {SERVER}:/tmp/`")
    if thing.startswith("/"):
        return Advice(what, "Compare it letter by letter, also large and small ones: for Linux, `Logs` and `logs` are two names. Write the beginning and press **Tab**, so Linux completes it.")
    return Advice(what, "A path without `/` at its beginning starts in the folder where you are. `pwd` shows this folder, and `ls` what's in it. Do you have to go somewhere else first, for example `cd /srv/reports`?")


KILLED = r"^(?:\S+: line \d+: +\d+ )?Killed\b|\bexit(?:ed with)? (?:code|status) 137\b|\bexit code:? 137\b|\bExited \(137\)"
RULES: list[tuple[str, Callable[[re.Match], Advice] | Advice]] = [
    (r"No space left on device$", Advice("The disk is full, so Linux couldn't write everything. A file that was written in this moment is probably only half there.",
                                         "`df -h` shows which disk it is, and `du -ah . | sort -h | tail` finds the largest files. Before you remove one, look if a program still writes to it.")),
    (KILLED, Advice(
        "The system stopped this program from outside, so it couldn't say anything itself. Almost always, the reason is the memory: the program wanted more than there is.",
        "Look for the place that keeps everything at once, like a list, `.read()` or `sorted(…)`. Go through the data piece by piece, for example with `yield` like in Task 2.P. If it really needs that much, give it more memory.")),
    (r"(?P<thing>\S+): (?:cannot execute: required file not found|\S+\^M: bad interpreter: No such file or directory)$",
     lambda m: Advice(f"`{_name(m['thing'])}` is there, but Linux can't find the program in its first line. Almost always, the script has Windows line ends.", CRLF_FIX.format(_name(m["thing"])))),
    (r"^(?P<who>\S+?)(?:: line \d+)?: (?:set: )?.*invalid option name", lambda m: Advice("This script has Windows line ends. So `pipefail` has an invisible letter at its end, and Bash doesn't know that word.", CRLF_FIX.format(_script(m["who"]) or "script.sh"))),
    (r"^(?P<who>.+?): (?P<thing>\S+): Permission denied$", _denied),
    (r"^(?P<who>\S+(?:: line \d+)?): (?P<thing>\S+): command not found$", _missing_program),
    (r"^(?P<who>(?:/bin/)?sh: \d+): (?P<thing>\S+): not found$", _missing_program),
    (r"(?P<thing>\w+): unbound variable$", lambda m: Advice(f"The script uses the variable `{m['thing']}`, but nobody has given it a value.",
                                                              "Look for a typing mistake in the name. The script stops here because of `set -u`. That's good: without it, Bash takes an empty text and goes on.")),
    (r"^rm: cannot remove '(?P<thing>.+)': Is a directory$", lambda m: Advice(f"`{m['thing']}` is a folder, and `rm` only removes files.", f"`rm -r` removes a folder with everything in it, and there's no way back. So look first: `ls -l {m['thing']}`")),
    (r"(?P<thing>\S+): Is a directory$", lambda m: Advice(f"`{m['thing']}` is a folder, and this command wants a file.", f"See what's in it: `ls -l {m['thing']}`")),
    (r"cd: (?P<thing>\S+): Not a directory$", lambda m: Advice(f"`{m['thing']}` is a file. You can only go into a folder.", f"Read it with `cat {m['thing']}`.")),
    (r"kill: \((?P<pid>\d+)\) - No such process$", lambda m: Advice(f"There's no program with the number {m['pid']}. Perhaps it has ended already.", "Look again: `ps aux | grep` and a part of its name. The number stands in the second column, and it's another one after each start.")),
    (r"kill: (?P<thing>\S+): arguments must be process or job IDs$", lambda m: Advice("`kill` wants the number of the program, and not its name.", f"Find it with `ps aux | grep {m['thing']}`: it stands in the second column.")),
    (r"kill: \((?P<pid>\d+)\) - Operation not permitted$", lambda m: Advice(f"The program {m['pid']} belongs to another user, so you can't stop it.", "`ps aux` shows the owner in the first column. Is it really the one that you mean? Each user can only stop their own programs.")),
    (r"'(?P<thing>[^']+)': Operation not permitted$", lambda m: Advice(f"`{m['thing']}` belongs to another user. Only the owner may change that.", "`ls -l` shows the owner in the third column. On a real server, you'd ask the admin, or use `sudo` if you're allowed to.")),
    (r"^find: missing argument to `-exec'$", Advice("`find` doesn't know where the command after `-exec` ends.", "Write a `+` at the end, with a space before it: `-exec gzip {} +`")),
    (r"^find: paths must precede expression: `(?P<thing>.+)'$", lambda m: Advice("The shell has replaced the `*` with real file names, before `find` started.", "Put the pattern between quotes, so that it arrives at `find` as you wrote it: `-name \"*.log\"`")),
    (r"^gzip: (?P<thing>\S+) already has \.gz suffix", lambda m: Advice(f"`{m['thing']}` is compressed already, so `gzip` leaves it as it is.", "Look only for the others: `find … -name \"*.log\"`")),
    (r"^gzip: (?P<thing>\S+) already exists;", lambda m: Advice(f"There's already a file `{m['thing']}`, and `gzip` doesn't want to write over it.", "Look at both with `ls -l`. Is the older one only a half file? Then remove it first.")),
    (r"^(?P<who>(?:\S+: )?(?:line \d+: )?[a-z]+): (?:cannot (?:open|access|stat|remove|create regular file) )?(?P<thing>['‘]?.+?['’]?)(?: for reading)?: No such file or directory$", _not_there),
]


# ---------------------------------------------------------------- Docker and Windows

def _no_container(m: re.Match) -> Advice:
    if m["name"] == SERVER:
        return Advice(f"The server `{SERVER}` isn't running.", f"Start it: `{START}`. After a restart of Docker, it's a new one, and your work on it has to be done again.")
    near = difflib.get_close_matches(m["name"], [SERVER], 1, 0.7)
    return Advice(f"There's no container with the name `{m['name']}`.", f"Do you mean `{near[0]}`?" if near else "`docker ps` shows the names of the ones that are running.")


def _no_way(m: re.Match) -> Advice:
    if m["path"] and not m["path"].startswith("/srv"):
        return Advice(f"The container has no `{m['path']}`.", "Look for a typing mistake. `docker cp` doesn't make folders that are missing.")
    return Advice("`docker cp` can't reach this folder. `/srv` is a small disk of its own on this server, and `docker cp` doesn't see it.",
                  f"Copy the file to `/tmp` first: `docker cp server/clean_logs.sh {SERVER}:/tmp/`. Then take it from there on the server, with `cp`.")


DOCKER: list[tuple[str, Callable[[re.Match], Advice] | Advice]] = [
    (r"//\./pipe/docker|Cannot connect to the Docker daemon", Advice("Docker isn't running on your computer.", "Open **Docker Desktop**, wait until it says *Engine running*, and try again.")),
    (r"No such container: (?P<name>[\w.-]+)", _no_container),
    (r"[Cc]ontainer (?P<name>[\w.-]+) is not running", _no_container),
    (r"unable to find user (?P<name>\S+?):", lambda m: Advice(f"The server has no user with the name `{m['name']}`.", f"On `{SERVER}`, the user is `data`: `{GO_IN}`")),
    (r"Could not find the file (?P<path>\S+) in container|io: read/write on closed pipe", _no_way),
    (r"the input device is not a TTY", Advice("This terminal can't show what's inside of the container.", "It's probably Git Bash. Use the terminal in VS Code with **PowerShell**, or write `winpty` before the command.")),
    (r"GetFileAttributesEx (?P<path>.+?): The system cannot find the file specified", lambda m: Advice(f"There's no file `{re.split(r'[\\/]+', m['path'])[-1]}` on your own computer.", "Is your terminal in the project folder? And is the file saved under this name?")),
]
WINDOWS = re.compile(r"The term '(?P<a>[^']+)' is not recognized|^'(?P<b>[^']+)' is not recognized as an internal|Имя \"(?P<c>[^\"]+)\" не распознано")


def _windows(m: re.Match) -> Advice:
    name = m["a"] or m["b"] or m["c"]
    if name in ONLY_THERE or name.startswith("./") and name.endswith(".sh"):
        return Advice(f"This terminal is on your own computer, and `{name}` only works on Linux.", f"Go into the server first: `{GO_IN}`. Then the line begins with `data@{SERVER}`.")
    if name.split(".")[0] in MINE:
        return Advice(f"Windows can't find the program `{name}`.", "Did you install it a moment ago? Then close VS Code completely and open it again: a terminal only knows the programs that were there when it started.")
    near = difflib.get_close_matches(name, MINE, 1, 0.6)
    return Advice(f"Windows can't find a program with the name `{name}`.", f"Do you mean `{near[0]}`?" if near else "Look for a typing mistake. Did you copy a line that isn't a command, for example the result of one?")


# ---------------------------------------------------------------- all of them

def read(lines: list[str]) -> Found | None:
    """The last line that is a message of one of them. The lines before it are mostly the commands that worked."""
    for line in reversed([x.strip() for x in lines]):
        if not line or len(line) > 1000:
            continue
        if m := WINDOWS.search(line):
            return Found("windows", line, _windows(m))
        for kind, rules in (("docker", DOCKER), ("linux", RULES)):
            for rule, advice in rules:
                if m := re.search(rule, line):
                    return Found(kind, line, advice if isinstance(advice, Advice) else advice(m))
    return None
