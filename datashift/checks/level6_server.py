"""Checks of task 6.L: the old Linux server reports-01 (datashift/tools/old_server.py).

One look at the server says everything: a small script that only reads goes in through `docker exec`, and its answer comes back
as lines like `file 644 data 381 1766597000 export.sh`. Nothing on the server changes.
"""
from __future__ import annotations

import base64
import datetime as dt
import re
import subprocess

from ..paths import ROOT
from ..tools import old_server
from .base import Report

START = "python -m datashift.tools.old_server"
SCRIPT = "server/clean_logs.sh"
DAY = 86_400
BIG_ENOUGH = 500_000        # every log of the app has more than a million letters

LOOK = f"""cd {old_server.HOME} || exit 3
echo "now $(date +%s)"
echo "born $(cat {old_server.BORN})"
echo "full $(df --output=pcent /srv | tail -1 | tr -d ' %')"
for pid in $(pgrep -f 'bash .*trace\\.sh'); do echo "trace $pid"; done
find /proc/[0-9]*/fd -lname '/srv/*(deleted)' -printf 'held %l\\n' 2> /dev/null
find . -type f -printf 'file %m %u %s %T@ %P\\n'
awk -F';' '{{ n[$1]++ }} END {{ for (day in n) print "day", day, n[day] }}' incoming/bets.csv
for f in out/*.csv; do day=${{f#out/bets_}}; echo "out $(wc -l < "$f") $(grep -c "^${{day%.csv}};" "$f") $f"; done
for f in logs/app/*.gz; do gzip -tq "$f" 2> /dev/null && echo "zip $(gzip -l "$f" | awk 'NR == 2 {{ print $2 }}') $f"; done
for f in export.sh clean_logs.sh; do [ -f "$f" ] && echo "text $f $(base64 -w0 "$f")"; done
true
"""


def _look() -> dict[str, list[list[str]]] | None:
    """What's true on the server now: word -> the rest of its lines. None if there's no server."""
    try:
        if old_server.state() != "running":
            return None
        p = old_server.docker("exec", "-i", "-u", old_server.USER, old_server.NAME, "bash", "-s", data=LOOK.encode(), timeout=30)       # only the owner of a program sees its files
    except (OSError, subprocess.TimeoutExpired):
        return None
    if p.returncode:
        return None
    facts: dict[str, list[list[str]]] = {}
    for line in p.stdout.decode("utf-8", "replace").splitlines():
        word, _, rest = line.partition(" ")
        facts.setdefault(word, []).append(rest.split(" ", 4) if word == "file" else rest.split(" ", 2))
    return facts


def _mb(size: int) -> str:
    return f"{size / 1024 / 1024:.0f} MB"


def _and(things: list[str]) -> str:
    return things[0] if len(things) == 1 else ", ".join(things[:-1]) + " and " + things[-1]


def _code(text: str) -> str:
    """A script without its comments."""
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#") or line.startswith("#!"))


def _stops(text: str) -> int | None:
    """Where the script gets its `set -e`: the number of the line, from 0. None if it goes on after a mistake."""
    for n, line in enumerate(_code(text).splitlines()):
        if re.match(r"\s*set\s+(-\w*e|-o\s+errexit|-\w+\s+-\w*e)", line) or (n == 0 and re.match(r"#!\S+(\s+bash)?\s+-\w*e", line)):
            return n
    return None


def _starts(name: str, text: str, mode: int) -> str:
    """Why Linux can't start this script. '' if it can."""
    if not mode & 0o100:
        return f"Nobody may start it: its rights have no `x`. On the server: `chmod +x {name}`"
    if "\r" in text:
        return ("It still has Windows line ends, so Linux looks for a program that's called `bash` plus one invisible letter. " +
                (f"On the server: `sed -i 's/\\r$//' {name}`" if name == "export.sh" else
                 "In VS Code, click **CRLF** at the bottom right, choose **LF**, save the file, and copy it to the server again."))
    if not text.startswith("#!"):
        return "Its first line has to be `#!/bin/bash`, with nothing above it."
    return ""


def server(ctx) -> Report:
    """6.L: free the full disk, repair the nightly export, and write a script that keeps the logs small."""
    rep = Report()
    facts = _look()
    if not rep.check(f"The server `{old_server.NAME}` is running", facts is not None,
                     "" if facts else f"Start Docker Desktop, and then the server: `{START}`. After a restart of Docker, it's a new one, so your steps on it have to be done again."):
        return rep
    files = {f[4]: {"mode": int(f[0], 8), "owner": f[1], "size": int(f[2]), "time": float(f[3])} for f in facts.get("file", []) if len(f) == 5}
    text = {f[0]: base64.b64decode(f[1]).decode("utf-8", "replace") for f in facts.get("text", []) if len(f) == 2}
    _disk(rep, facts, files)
    _export(rep, facts, files, text)
    _key(rep, files)
    _cleaner(rep, files, text)
    _logs(rep, facts, files)
    return rep


def _disk(rep: Report, facts: dict, files: dict) -> None:
    trace, full = files.get("logs/trace.log"), int(facts["full"][0][0])
    pids = [t[0] for t in facts.get("trace", [])]
    if pids:
        why = f"`trace.sh` is still running, with the number {pids[0]}. " + (
            "You've removed its file, but the program still holds it. So `du` doesn't see the file anymore, and the disk stays full until the program ends. "
            if any("trace.log" in " ".join(h) for h in facts.get("held", [])) else "As long as it runs, it fills the disk again. ") + f"Stop it: `kill {pids[0]}`"
        rep.fail("The forgotten program has stopped", why)
    else:
        rep.check("The forgotten program has stopped", True)
    rep.check("The disk has space again", full < 80 and not trace, f"{full}% used" if full < 80 and not trace else
              f"`logs/trace.log` still takes {_mb(trace['size'])}. Nobody needs it anymore, so you can remove it." if trace else f"{full}% of the disk is used." + (" First stop the program." if pids else ""))


def _export(rep: Report, facts: dict, files: dict, text: dict) -> None:
    script = text.get("export.sh")
    if script is None:
        rep.fail("Cron can start `export.sh`", f"The file is gone. Get a new server: `{START} --new`")
    else:
        why = _starts("export.sh", script, files["export.sh"]["mode"])
        rep.check("Cron can start `export.sh`", not why, why)
        lines = _code(script).splitlines()
        stops, work = _stops(script), next((n for n, line in enumerate(lines) if "grep" in line), len(lines))
        rep.check("`export.sh` stops when something goes wrong", stops is not None and stops < work,
                  "It still goes on after a mistake, and says `done`. Put `set -euo pipefail` into its second line." if stops is None else
                  "" if stops < work else "`set -e` has to stand above the `grep`. It only counts for the lines after it.")

    days = {d[0]: int(d[1]) for d in facts.get("day", [])}
    out = {o[2]: (int(o[0]), int(o[1])) for o in facts.get("out", []) if len(o) == 3}
    wrong, foreign = [], []
    for day, bets in sorted(days.items()):
        name = f"out/bets_{day}.csv"
        lines, good = out.get(name, (None, 0))
        if lines is None:
            wrong.append(f"`{name}` is missing")
        elif lines == 0:
            wrong.append(f"`{name}` is empty")
        elif (lines, good) != (bets, bets):
            wrong.append(f"`{name}` has {lines:,} of {bets:,} bets" if lines < bets else f"`{name}` has {lines:,} lines, but that day had {bets:,} bets")
        if name in files and files[name]["owner"] != old_server.USER:
            foreign.append(name)
    empty = [n for n, (lines, _) in sorted(out.items()) if lines == 0 and n[9:-4] not in days]
    say = ""
    if wrong:
        day = re.search(r"\d{4}-\d\d-\d\d", wrong[0])[0]
        say = _and(wrong) + f". Run it again for {'each of these days' if len(wrong) > 1 else 'that day'}, for example `./export.sh {day}`."
        if " of " in wrong[0]:
            say += " A half file is the worst of them, because it looks like a good one."
    elif empty:
        say = f"`{empty[0]}` is empty: that's from your experiment. The bookkeeping would read it, too, so remove it: `rm {empty[0]}`"
    elif foreign:
        say = f"`{foreign[0]}` belongs to `{files[foreign[0]]['owner']}`. The export runs as `{old_server.USER}`, so it can't write there anymore. Always go in with `-u {old_server.USER}`. To repair it, in the VS Code terminal: `docker exec {old_server.NAME} chown -R {old_server.USER}:{old_server.USER} {old_server.HOME}`"
    rep.check("The bookkeeping has a complete file for every day", bool(days) and not say, say or f"{len(days)} days, {sum(days.values()):,} bets")


def _key(rep: Report, files: dict) -> None:
    key = files.get("config/bank.key")
    if not key:
        rep.fail("Only the owner can read `config/bank.key`", f"The key is gone. Get a new server: `{START} --new`")
        return
    rep.check("Only the owner can read `config/bank.key`", key["mode"] & 0o077 == 0 and bool(key["mode"] & 0o400),
              "" if key["mode"] & 0o077 == 0 and key["mode"] & 0o400 else
              "Now nobody can read it, and the export to the bank can't either: `chmod 600 config/bank.key`" if key["mode"] & 0o077 == 0 else
              f"Its rights are {key['mode']:o}, so other people on this server can {'read' if key['mode'] & 0o044 else 'use'} it: `chmod 600 config/bank.key`")


def _cleaner(rep: Report, files: dict, text: dict) -> None:
    file = ROOT / SCRIPT
    label = f"Your script `{SCRIPT}` does what Lena asked for"
    if not file.exists():
        rep.fail(label, "Create it in VS Code, in a new folder `server` in your project (step 6).")
        return
    mine = file.read_text(encoding="utf-8-sig", errors="replace").replace("\r\n", "\n")
    code = _code(mine).replace("\\\n", " ")
    find = re.search(r"\bfind\b.*", code)
    find = find[0] if find else ""
    age = re.search(r"-mtime\s+(\S+)", find)
    why = (
        "Its first line has to be `#!/bin/bash`." if not mine.startswith("#!") else
        "It has no `set -euo pipefail`. So after a mistake, it would go on." if _stops(mine) is None else
        "It deletes files. Lena wants to keep every log, only smaller." if re.search(r"\brm\b|-delete\b", code) else
        "It has no `find` yet. Try the command on the server first, and then put it into the script." if not find else
        "`find` has to look in `logs/app`." if "logs/app" not in code else
        "It looks for `logs/app` in the folder where it's started. Cron starts it in the home folder, and there's no `logs/app`. Put `cd /srv/reports` above the `find`."
        if not re.search(r"^\s*cd\s+[\"']?/srv/reports\b", code, re.M) and "/srv/reports/logs/app" not in code else
        "`find` needs `-mtime +7`, so it leaves the logs of the last days alone." if not age else
        f"`-mtime {age[1]}` means exactly {age[1]} days. For \"more than 7 days\", write `-mtime +7`." if age[1].isdigit() else
        f"Lena said 7 days, and your script says `-mtime {age[1]}`." if age[1] != f"+{old_server.KEEP}" else
        "Without `-name \"*.log\"`, it also finds the logs that are compressed already, and `gzip` complains about each of them." if not re.search(r"-name\s+[\"']?[\w*-]*\.log[\"']?(\s|$)", find) else
        "Without quotes around `*.log`, the shell itself puts names there before `find` starts. Write `-name \"*.log\"`." if not re.search(r"-name\s+[\"']", find) else
        "It finds the files, but it doesn't compress them. Add `-exec gzip {} +` at the end of the `find`." if "gzip" not in code else "")
    if not rep.check(label, not why, why):
        return
    there = text.get("clean_logs.sh")
    if there is None:
        why = f"It isn't there yet. In the VS Code terminal: `docker cp {SCRIPT} {old_server.NAME}:/tmp/`. Then on the server, in `{old_server.HOME}`: `cp /tmp/clean_logs.sh .`"
    else:
        why = _starts("clean_logs.sh", there, files["clean_logs.sh"]["mode"]) or (
            "" if there.replace("\r\n", "\n").strip() == mine.strip() else "The one on the server is another version than the one in your project. Copy it again.")
    rep.check("The same script is on the server, and it can start", not why, why)


def _logs(rep: Report, facts: dict, files: dict) -> None:
    now, born = (float(facts[k][0][0]) for k in ("now", "born"))
    first = dt.datetime.fromtimestamp(born, dt.timezone.utc).date()
    good = {z[1]: int(z[0]) for z in facts.get("zip", [])}
    old = lost = 0
    label, why = "The old logs are compressed, and none is lost", ""
    for n in range(1, old_server.LOG_DAYS + 1):
        name = f"logs/app/app-{first - dt.timedelta(days=n)}.log"
        plain, packed = files.get(name), files.get(name + ".gz")
        if not plain and not packed:
            lost += 1
            why = f"`{name}` is gone. `gzip` makes a file smaller, `rm` deletes it. There's no way back on this server, so get a new one: `{START} --new`"
            break
        if packed and good.get(name + ".gz", 0) < BIG_ENOUGH or plain and plain["size"] < BIG_ENOUGH and not packed:
            why = f"`{name}{'.gz' if packed else ''}` is broken: a part of the log is missing. Get a new server: `{START} --new`"
            break
        if plain and packed:
            why = why or f"`{name}` is there twice, with and without `.gz`. So the disk is fuller than before. Leave out the `-k` of `gzip`."
        elif plain and plain["time"] < born - (old_server.KEEP + 1) * DAY:
            old += 1
        elif packed and packed["time"] > now - old_server.KEEP * DAY:
            why = why or f"`{name}` is compressed, but it isn't older than {old_server.KEEP} days. On the server: `gunzip {name}.gz`"
    if not why and old:
        why = f"{old} logs are older than {old_server.KEEP} days, and still as big as before. Run your script on the server: `./clean_logs.sh`"
    rep.check(label, not why, why or f"{len(good)} logs are compressed now")
