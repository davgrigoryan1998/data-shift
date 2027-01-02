"""Is everything running that a task needs? Docker, the database, Airflow, the lake and Kafka, and a warehouse file that nobody else holds.

After a restart of the computer, all of these are off, and the first command of a task fails with an error about something else.
So the page of a task looks first. It only looks: it asks a port, logs in to the database, reads a status. It never starts anything."""
from __future__ import annotations

import re
import socket
from concurrent.futures import ThreadPoolExecutor

from . import game
from .checks.base import DatabaseError, answers, conn_params, connect, find_native_postgres, run
from .paths import ROOT

# What has to run when a task begins. What a task starts itself isn't here: 12.4 needs Docker, and its own step 1 starts Kafka.
NEEDS = {
    "docker": "1.2 6.L 11.2 11.T 12.4",
    "db": "1.3 1.5 1.S1 1.S2 1.S3 1.G 1.7 1.8 1.B 2.2 2.3 2.4 2.B 3.2 3.3 3.E 3.T 3.P 3.F 3.4 3.B 4.2 4.3 4.4 4.B 5.N 5.H 5.B 6.2 6.3 6.4 6.B 7.2 7.3 7.4 7.B 8.2 12.5 12.6 12.B",
    "airflow": "6.3 6.4 6.B",
    "warehouse": "3.3 3.E 3.4 3.B 4.2 4.3 4.4 4.B 5.2 5.3 5.4 5.H 5.B 6.3 6.4 6.B 7.2 7.3 7.4 7.B 8.3 8.4 8.L 8.B",
    "lake": "11.3 11.4 11.5 11.6 11.B 12.6",
    "kafka": "12.5 12.6 12.B",
}
OF = {mid: [i for i, tasks in NEEDS.items() if mid in tasks.split()] for mid in game.MISSIONS}
NAMES = {"docker": "Docker Desktop", "db": "The database", "airflow": "Airflow", "warehouse": "The warehouse file", "lake": "The lake", "kafka": "Kafka"}
IN_DOCKER = ("db", "airflow", "lake", "kafka")
COMPOSE = ("docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml", "cloud/compose.yml", "stream/compose.yml")

DOCKER_FIRST = {"title": "Start Docker Desktop", "text": "Open **Docker Desktop** from the Windows Start menu, and wait until the bottom-left corner says *Engine running*. "
                                                         "After a restart of the computer it's often off. That's normal, and your data is safe."}
NO_LOGIN = "answers, but you can't log in"
SOON = "is starting"        # nothing to do, only to wait: the page looks again by itself


# ------------------------------------------------------------------ look at one thing: (is it on, what it's doing, what to do if that's special)

def _alive(port: int, wait: float = 0.5) -> bool | None:
    """True: something is there and waits for a question. False: nothing. None: Docker opened the door, but the program behind it isn't ready."""
    try:
        s = socket.create_connection(("127.0.0.1", port), timeout=0.8)
    except OSError:
        return False
    with s:
        s.settimeout(wait)
        try:
            return True if s.recv(1) else None
        except TimeoutError:
            return True
        except OSError:
            return None


def _port(port: int, slow: str = "It's starting. Give it half a minute."):
    def look():
        on = _alive(port)
        return on is True, f"answers on port {port}" if on else SOON if on is None else "off", slow if on is None else None
    return look


def _docker():
    code, out = run(["docker", "info", "--format", "{{.ServerVersion}}"], timeout=8)
    if code == 0 and re.match(r"\d", out):
        return True, f"engine {out}", None
    if code is None:
        return False, "not installed", "Install Docker Desktop first (task 0.2)."
    return (False, SOON, "Docker Desktop doesn't answer yet. If you've just opened it, wait until it says *Engine running*.") if code == -1 else (False, "off", None)


def _login(p: dict) -> str:
    """The password is wrong. Never "delete the database": later in the course, that costs everything. (The short form is base.give_password.)"""
    old = "Postgres refused your user name or password. Did you change `.env`? Postgres reads it only once: when it creates the database. After that, the old values stay active."
    if not _postgres_in(there := _services()) and find_native_postgres():
        return f"{old}\n\nWith PostgreSQL for Windows, `POSTGRES_PASSWORD` must be the password that you chose in its installer."
    return (f"{old} **So put the old values back into `.env`.**\n\nYou don't know the old password anymore? Write the one that you want into `.env`. Then give it to Postgres, too, "
            f"in the VS Code terminal:\n\n```\ndocker compose exec {_postgres_in(there) or 'db'} psql -U {p['user']} -d {p['dbname']} -c \"\\password\"\n```\n\n"
            "Type the same password twice (you see nothing while you type). Your tables stay.")


def _db():
    from .checks.doctor import _db_problem
    p = conn_params()
    if not answers(p):
        return False, "off", None
    try:
        connect().close()
    except DatabaseError as exc:
        said = str(exc)
        # Docker opens the door before Postgres is ready: then the connection is closed at once.
        if re.search(r"starting up|not yet accepting|shutting down|recovery|closed the connection|reset|abort|could not receive data", said):
            return False, SOON, "The database is starting. Give it some seconds."
        if "refused" in said:           # it went off between the two questions
            return False, "off", None
        if "password authentication failed" in said:
            return False, NO_LOGIN, _login(p)
        what, fix = _db_problem(said.split("): ", 1)[-1].split(". Is your database running?")[0])
        return False, NO_LOGIN, f"{what} {fix}"
    return True, f"answers on port {p['port']}", None


def _airflow():
    from .checks.level6 import _health, _status
    on = _alive(8080)
    if on is False:
        return False, "off", None
    health = _health()
    if health and all(_status(health, part) == "healthy" for part in ("metadatabase", "scheduler")):
        return True, "healthy", None
    return False, SOON, "Airflow is starting, and that takes about a minute. If it stays like this, read `docker compose logs airflow`."


def _warehouse():
    from .checks.sqlgrade import open_warehouse
    try:
        open_warehouse().close()
    except ImportError:
        return False, "can't be opened", "DuckDB is missing. In the VS Code terminal, with `(.venv)` at the start of the line, run `python -m pip install -r requirements.txt`."
    except RuntimeError as exc:
        return False, "can't be opened", str(exc)
    return True, "free", None


LOOK = {"docker": _docker, "db": _db, "airflow": _airflow, "warehouse": _warehouse, "lake": _port(9000), "kafka": _port(9092)}


# ------------------------------------------------------------------ and what to do

def _services() -> dict[str, str]:
    """The services in the player's compose files: {name: its lines}."""
    out: dict[str, str] = {}
    for name in COMPOSE:
        try:
            text = (ROOT / name).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError):
            continue
        part = re.search(r"^services:[^\n]*\n((?:[ \t#][^\n]*\n|\s*\n)*)", text.replace("\r", "") + "\n", re.M)
        blocks = re.split(r"^  ([\w.-]+):[ \t]*(?:#.*)?$", part[1], flags=re.M) if part else []
        out.update(zip(blocks[1::2], blocks[2::2]))
    return out


def _postgres_in(there: dict[str, str]) -> str:
    """The player's name for the service with Postgres. Airflow's own image can stand next to it, so the image decides."""
    return "db" if "db" in there else next((n for n, lines in there.items() if re.search(r"image:\s*['\"]?postgres", lines)), "")


def _up(missing: list[str], there: dict[str, str]) -> str:
    """One command for everything that's off. Later, the project has many services, and nobody needs all of them for one task."""
    names = [_postgres_in(there) if i == "db" else i if i in there else "" for i in missing]
    return "docker compose up -d" + (" " + " ".join(names) if all(names) and len(there) > len(names) else "")


def _how(off: dict[str, str | None]) -> list[dict]:
    steps = []
    stopped = [i for i, special in off.items() if i in IN_DOCKER and not special]
    there = _services() if stopped else {}
    if "db" in stopped and not _postgres_in(there) and find_native_postgres():
        stopped.remove("db")       # Plan B
        steps.append({"title": "Start PostgreSQL", "text": "Open the Windows app **Services**, find `postgresql` in the list, and click **Start**."})
    if "docker" in off:
        steps.append({**DOCKER_FIRST, "text": off["docker"]} if off["docker"] else DOCKER_FIRST)
    if stopped:
        on, _, special = _docker()
        if not on:
            steps.append({**DOCKER_FIRST, "text": special} if special else DOCKER_FIRST)
        if not there:
            steps.append({"title": "Find your `docker-compose.yml`", "text": "There's no `docker-compose.yml` in the project folder anymore. Is it in another folder, or has it another name? Task 1.2 shows what's in it."})
        else:
            names = [NAMES[i].replace("The ", "the ") for i in stopped]
            steps.append({"title": "Start " + " and ".join([", ".join(names[:-1]), names[-1]] if names[1:] else names), "text": "In VS Code, open a terminal in the project folder (**Terminal → New Terminal**), and type:\n\n```\n" + _up(stopped, there)
                          + "\n```\n\n*You should see* `Started` or `Running` next to " + ("its name." if len(stopped) == 1 else "their names.")})
    steps += [{"title": "Repair the login" if i == "db" and "starting" not in special else NAMES[i], "text": special} for i, special in off.items() if special and i != "docker"]
    return steps


def look(mid: str) -> dict:
    """What the task needs, with a light for each thing, and the steps that turn on what's off."""
    game._mission(mid)
    needs = OF[mid]
    if not needs:
        return {"things": [], "ok": True, "how": []}
    with ThreadPoolExecutor(len(needs)) as pool:
        found = dict(zip(needs, pool.map(lambda i: LOOK[i](), needs)))
    if mid == "1.2" and not found["docker"][0] and find_native_postgres():
        return {"things": [], "ok": True, "how": []}            # Plan B: this task works without Docker
    off = {i: special for i, (on, _, special) in found.items() if not on}
    return {"things": [{"id": i, "name": NAMES[i], "on": on, "now": now, "soon": now == SOON} for i, (on, now, _) in found.items()], "ok": not off, "how": _how(off) if off else []}
