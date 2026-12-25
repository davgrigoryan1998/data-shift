"""reports-01, the old Linux server that makes the files for the bookkeeping (task 6.L). Everything on it is made up.

    python -m datashift.tools.old_server          # start it. If it runs already, nothing changes
    python -m datashift.tools.old_server --new    # throw it away, and begin again with a new one

It's a container from the same Postgres image as your database: a small Linux computer without a network and with a disk of
48 MB. The trouble on it is real. The disk is really full, and a program that somebody forgot really keeps writing.
Nothing of it touches your project or your database. `docker stop reports-01` removes it.
"""
from __future__ import annotations

import argparse
import datetime as dt
import io
import random
import re
import subprocess
import sys
import tarfile

from ..paths import ROOT

NAME, USER, IMAGE = "reports-01", "data", "postgres:16"
HOME = "/srv/reports"
DISK = 48 * 1024 * 1024
BORN = "/etc/server-started"         # the second when the game made it. The checks count the age of the logs from here
LOG_DAYS, BET_DAYS = 20, 10          # yesterday is the newest one
KEEP = 7                             # days that a log stays readable, without gzip
PAGE = 4096

# service: how many lines of 1,000, how many of them are warnings and errors
SERVICES = {"games": (430, 0.006, 0.0035), "wallet": (210, 0.012, 0.0300), "login": (170, 0.060, 0.0150), "chat": (120, 0.010, 0.0060), "bonus": (70, 0.015, 0.0090)}
SAYS = {
    "games": ("round finished", "slow answer from the partner", "partner sent no result"),
    "wallet": ("balance read", "second try needed", "timeout after 3000 ms"),
    "login": ("player logged in", "wrong password", "too many tries, blocked for 15 minutes"),
    "chat": ("message sent", "message too long", "connection lost"),
    "bonus": ("bonus checked", "bonus ends today", "unknown bonus code"),
}

EXPORT = """#!/bin/bash
# The bets of one day for the bookkeeping. Cron starts it every night at 00:10.
# Sam: now you can also give it a day, like this: ./export.sh {day}
cd /srv/reports
day=${{1:-$(date -d yesterday +%F)}}
file=out/bets_$day.csv

echo "$(date '+%F %T') export for $day"
grep "^$day" incoming/bets.csv > $file
echo "$(date '+%F %T') done: $(wc -l < $file) bets"
"""

TRACE = """#!/bin/bash
# Writes down every call to the wallet, so I can find the timeouts. ONLY FOR FIVE MINUTES! Sam
exec >> /srv/reports/logs/trace.log 2> /dev/null
while true; do
    printf '%(%F %T)T TRACE wallet.balance player=%d ok\\n' $(printf -- '-1 %d ' {1000..2800})
    sleep 1
done
"""

CRON = """# minute hour day month weekday  user  command
10 0 * * *  data  /srv/reports/export.sh >> /var/log/reports/export.log 2>&1
"""

# Runs as root, once. The files come before it, as a tar archive
SETUP = f"""set -e
useradd --uid 1000 --create-home --shell /bin/bash {USER}
mkdir -p {HOME} /var/log/reports
tar -x -C / -f /tmp/files.tar && rm /tmp/files.tar
chown {USER}:{USER} {HOME}
date +%s > {BORN}
"""


# ---------------------------------------------------------------- what's on it

def _app_log(r: random.Random, day: dt.date, lines: int) -> bytes:
    names = list(SERVICES)
    out = []
    for i, name in enumerate(r.choices(names, [SERVICES[n][0] for n in names], k=lines)):
        second, luck = i * 86_400 // lines, r.random()
        _, warn, error = SERVICES[name]
        level = 2 if luck < error else 1 if luck < error + warn else 0
        out.append(f"{day} {second // 3600:02d}:{second // 60 % 60:02d}:{second % 60:02d} {('INFO', 'WARN', 'ERROR')[level]} {name} "
                   f"player={r.randrange(1, 50_000)} {SAYS[name][level]}, request {r.randrange(16 ** 12):012x}\n")
    return "".join(out).encode()


def _bets(r: random.Random, day: dt.date) -> bytes:
    first = 3_000_000 + day.toordinal() % 1000 * 5_000
    return "".join(f"{day};{first + n};{r.randrange(1, 50_000)};{r.randrange(50, 9_000) / 100:.2f};{r.choice(('won', 'lost', 'lost'))}\n"
                   for n in range(r.randrange(3_600, 4_500))).encode()


def files(today: dt.date, seed: int = 6) -> list[tuple[str, bytes, int, dt.datetime]]:
    """Every file on the server: path, content, rights, and when it was changed last."""
    r = random.Random(seed)
    back = lambda n: today - dt.timedelta(days=n)                                                # noqa: E731
    at = lambda day, *t: dt.datetime.combine(day, dt.time(*t), dt.timezone.utc)                  # noqa: E731
    out, home = [], HOME.strip("/")
    for n in range(LOG_DAYS, 0, -1):
        out.append((f"{home}/logs/app/app-{back(n)}.log", _app_log(r, back(n), r.randrange(13_000, 15_000)), 0o644, at(back(n), 23, 59, 59)))
    bets = {n: _bets(r, back(n)) for n in range(BET_DAYS, 0, -1)}
    out.append((f"{home}/incoming/bets.csv", b"".join(bets.values()), 0o644, at(today, 0, 5)))

    # the nights: seven good ones, half a file, an empty one, and one without a file
    log = []
    for n, rows in bets.items():
        night, start = back(n - 1), f"{back(n - 1)} 00:10:0"
        if n == 1:
            log.append(f"/bin/sh: 1: {HOME}/export.sh: Permission denied\n")
            continue
        got = rows if n > 3 else rows[:9 * PAGE] if n == 3 else b""
        out.append((f"{home}/out/bets_{back(n)}.csv", got, 0o644, at(night, 0, 10, 2)))
        log += [f"{start}1 export for {back(n)}\n", "grep: write error: No space left on device\n" if n <= 3 else "", f"{start}2 done: {got.count(10)} bets\n"]
    out.append(("var/log/reports/export.log", "".join(log).encode(), 0o644, at(today, 0, 10, 1)))

    out.append((f"{home}/export.sh", EXPORT.format(day=back(9)).replace("\n", "\r\n").encode(), 0o644, at(back(1), 17, 42)))
    out.append((f"{home}/trace.sh", TRACE.encode(), 0o755, at(back(3), 11, 20)))
    out.append((f"{home}/config/bank.key", b"A made-up key. On a real server, whoever reads it can send files to the bank.\n", 0o644, at(back(200), 9, 0)))
    out.append(("etc/cron.d/reports", CRON.encode(), 0o644, at(back(200), 9, 5)))

    # What's left of the disk belongs to the trace. Its last part is written by the program itself
    used = sum(-(-len(data) // PAGE) * PAGE for path, data, *_ in out if path.startswith("srv/"))
    line = f"{back(3)} 11:20:07 TRACE wallet.balance player=1000 ok\n".encode()
    out.append((f"{home}/logs/trace.log", line * ((DISK - used - 60 * PAGE) // len(line)), 0o644, at(today, 0, 0)))
    return out


def archive(today: dt.date) -> bytes:
    box = io.BytesIO()
    with tarfile.open(fileobj=box, mode="w") as tar:
        def add(path: str, mode: int, when: dt.datetime, data: bytes | None = None) -> None:     # without data, it's a folder
            info = tarfile.TarInfo(path)
            info.mode, info.mtime = mode, int(when.timestamp())
            if not path.startswith("etc/"):
                info.uid = info.gid = 1000
                info.uname = info.gname = USER
            info.type, info.size = (tarfile.DIRTYPE, 0) if data is None else (tarfile.REGTYPE, len(data))
            tar.addfile(info, io.BytesIO(data or b""))

        made = {"srv", "srv/reports", "etc", "etc/cron.d", "var", "var/log"}
        for path, data, mode, when in files(today):
            parts = path.split("/")
            for n in range(1, len(parts)):
                if (folder := "/".join(parts[:n])) not in made:
                    made.add(folder)
                    add(folder, 0o755, when)
            add(path, mode, when, data)
    return box.getvalue()


# ---------------------------------------------------------------- start it

def docker(*args: str, data: bytes | None = None, timeout: int = 120) -> subprocess.CompletedProcess:
    from ..checks.base import find_program
    return subprocess.run([find_program("docker") or "docker", *args], input=data, capture_output=True, timeout=timeout)


def state() -> str:
    """'' if there's no such container, otherwise Docker's word for it, like 'running'."""
    p = docker("inspect", "--format", "{{.State.Status}}", NAME, timeout=25)
    return p.stdout.decode().strip() if p.returncode == 0 else ""


def _image() -> str:
    """The image of the player's own database, because it's on their computer already. The small `alpine` ones have no bash."""
    file = next((ROOT / n for n in ("docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml") if (ROOT / n).exists()), None)
    found = re.search(r"^\s*image:\s*[\"']?(postgres:[\w.-]+)", file.read_text(encoding="utf-8", errors="replace"), re.M) if file else None
    return found[1] if found and "alpine" not in found[1] else IMAGE


def start(today: dt.date | None = None) -> None:
    """Make the server, and wait until its disk is full."""
    today = today or dt.datetime.now(dt.timezone.utc).date()

    def do(*args: str, data: bytes | None = None) -> None:
        p = docker(*args, data=data, timeout=600)
        if p.returncode:
            raise RuntimeError((p.stderr or p.stdout).decode(errors="replace").strip())

    do("run", "-d", "--rm", "--init", "--name", NAME, "--hostname", NAME, "--network", "none", "--label", "datashift=6.L",
       "--tmpfs", f"/srv:size={DISK},exec,mode=755", "--entrypoint", "sleep", _image(), "infinity")
    try:
        do("exec", "-i", NAME, "bash", "-c", "cat > /tmp/files.tar", data=archive(today))
        do("exec", "-i", NAME, "bash", "-s", data=SETUP.encode())
        do("exec", "-d", "-u", USER, NAME, f"{HOME}/trace.sh")
        do("exec", NAME, "bash", "-c", "for i in {1..40}; do [ $(df --output=avail /srv | tail -1) -lt 40 ] && exit 0; sleep 0.25; done; echo 'The disk is not full' >&2; exit 1")
    except BaseException:
        docker("rm", "-f", "-v", NAME)     # a half server would only confuse
        raise


def main() -> int:
    p = argparse.ArgumentParser(prog="python -m datashift.tools.old_server", description="Start the old Linux server reports-01 (task 6.L).")
    p.add_argument("--new", action="store_true", help="throw the server away with everything that you did on it, and begin again")
    new = p.parse_args().new
    try:
        if docker("info", timeout=40).returncode:
            print("Docker doesn't answer. Start Docker Desktop, wait until it says \"Engine running\", and try again.")
            return 1
        now = state()
        if now and (new or now != "running"):
            docker("rm", "-f", "-v", NAME)
            now = ""
        if now:
            print(f"{NAME} is running already, with everything that you've done on it.")
        else:
            print(f"Starting {NAME} …")
            start()
            print(f"{NAME} is running.")
    except FileNotFoundError:
        print("Docker isn't installed on this computer (task 0.2).")
        return 1
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"That didn't work. Docker says: {exc}")
        return 1
    print(f"\nGo in:            docker exec -it -u {USER} {NAME} bash")
    print("Come out:         exit")
    print(f"Throw it away:    docker stop {NAME}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
