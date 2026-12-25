"""The setup doctor: looks at the player's whole setup and explains every problem in plain words, with the fix.

Like every check, it only reads: it runs version and status commands, reads files, and tries a read-only login.
"""
from __future__ import annotations

import json
import sys

from ..paths import ROOT
from .base import DatabaseError, answers, conn_params, connect, find_native_postgres, give_password, port_open, read_env, run
from .level0 import _find_dbeaver


def _item(name: str, ok: bool | None, detail: str, fix: str = "") -> dict:
    """ok: True (fine), False (a problem), None (not checked, because something before it failed)."""
    return {"name": name, "ok": ok, "detail": detail, "fix": "" if ok else fix}


def _db_problem(msg: str) -> tuple[str, str]:
    """Turn a Postgres connection error into a plain explanation and a fix."""
    low, p = msg.lower(), conn_params()
    if "password authentication failed" in low:
        return ("Postgres refused your user name or password.",
                "Postgres reads `.env` only once: when it creates the database. Did you change `.env` later? Then the old user name and password are still "
                f"active, so put them back. You don't know the old password anymore? Then {give_password()}. (With PostgreSQL for Windows, it's the password "
                "from its installer.)")
    if "does not exist" in low and "database" in low:
        return ("Postgres is running, but the database named in .env doesn't exist.",
                "Check `POSTGRES_DB` in `.env`. Is the name right? Then create the database: with Docker, run "
                f"`docker compose exec db createdb -U {p['user']} {p['dbname']}`. With PostgreSQL for Windows, run `CREATE DATABASE {p['dbname']};` in DBeaver.")
    if "role" in low and "does not exist" in low:
        return ("Postgres doesn't know the user name in .env.",
                "Check `POSTGRES_USER` in `.env`: it's the name that the database was created with. Postgres reads `.env` only once, so a new name in it changes nothing.")
    if "timeout" in low or "refused" in low or "could not connect" in low:
        return ("Nothing answered on the database port.",
                "Start the database: with Docker, `docker compose up -d`. With PostgreSQL for Windows, start the "
                "postgresql service in Services.")
    return (msg.splitlines()[0][:300], "Read the message above. The task's hints cover the most common problems.")


def diagnose() -> dict:
    items: list[dict] = []
    v = sys.version_info
    items.append(_item("Python 3.10 or newer", v >= (3, 10), f"Python {v.major}.{v.minor}.{v.micro}",
                       "Install Python 3.12 from python.org, and tick 'Add python.exe to PATH'."))
    code, out = run(["git", "--version"])
    items.append(_item("Git", code == 0, out if code == 0 else "Not found", "Install Git from git-scm.com, then restart the game."))

    # ---- the database engine: Docker, or PostgreSQL for Windows
    code, out = run(["docker", "--version"])
    docker = code == 0
    native = find_native_postgres()
    compose_file = next((ROOT / n for n in ("docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml")
                         if (ROOT / n).exists()), None)
    engine = False
    if docker:
        items.append(_item("Docker is installed", True, out))
        code, out = run(["docker", "info", "--format", "{{.ServerVersion}}"], timeout=25)
        engine = code == 0 and bool(out) and "error" not in out.lower()
        items.append(_item("Docker engine is running", engine, f"engine {out}" if engine else "Docker Desktop isn't running",
                           "Open Docker Desktop from the Start menu and wait until it says 'Engine running'. "
                           "If it shows a WSL error, run `wsl --update` in PowerShell as administrator, then restart Windows."))
    elif native:
        items.append(_item("PostgreSQL for Windows is installed (Plan B)", True, native))
    else:
        items.append(_item("A way to run Postgres", False, "Neither Docker nor PostgreSQL for Windows was found",
                           "Install Docker Desktop (task 0.2). If WSL or Docker won't work on this computer, install "
                           "PostgreSQL for Windows instead (task 0.2, Plan B)."))

    if docker or not native:
        items.append(_item("`docker-compose.yml` in the project folder", compose_file is not None,
                           compose_file.name if compose_file else "Not found",
                           "Create it next to README.md (task 1.2, step 3). The file name must be exactly docker-compose.yml."))
    if compose_file and engine:
        code, out = run(["docker", "compose", "-f", str(compose_file), "ps", "--format", "json"], timeout=25)
        running = False
        if code == 0 and out:
            try:
                rows = [json.loads(line) for line in out.splitlines() if line.strip().startswith("{")] if not out.strip().startswith("[") else json.loads(out)
                running = any(str(r.get("State", "")).lower() == "running" for r in rows)
            except ValueError:
                running = "running" in out.lower()
        items.append(_item("The database container is running", running, "running" if running else "not running",
                           "In the VS Code terminal, in the project folder, run `docker compose up -d`. "
                           "Then `docker compose logs db` should end with 'ready to accept connections'."))

    # ---- settings
    env_path = ROOT / ".env"
    env = read_env()
    need = ["POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB"]
    missing = [k for k in need if not env.get(k)]
    if not env_path.exists():
        hidden = (ROOT / ".env.txt").exists() or (ROOT / "env").exists()
        items.append(_item("`.env` with your database settings", False, "Not found",
                           ("Found `.env.txt` or `env` instead: Windows added or removed something. Rename it to exactly `.env`. "
                            if hidden else "") + "Create `.env` next to README.md (task 1.2, step 2)."))
    else:
        items.append(_item("`.env` with your database settings", not missing,
                           "user, password and database are set" if not missing else f"Missing: {', '.join(missing)}",
                           "Add the missing lines, exactly like task 1.2, step 2. No spaces around `=`."))

    # ---- the port and the login
    p = conn_params()
    local = p["host"] in ("localhost", "127.0.0.1", "::1")
    listening = answers(p) if local else port_open(p["host"], p["port"], 0.6)
    items.append(_item(f"Something answers on port {p['port']}", listening, "yes" if listening else "nothing is listening",
                       "Start the database (see above). If you use another port, set POSTGRES_PORT in .env and in "
                       "docker-compose.yml (for example \"5433:5432\")."))
    if listening and not missing:
        try:
            conn = connect()
            with conn:
                ver = conn.execute("SHOW server_version").fetchall()[0][0]
                tables = [r[0] for r in conn.execute(
                    "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' ORDER BY 1").fetchall()]
            items.append(_item("Log in to the database", True,
                               f"PostgreSQL {ver}, database '{p['dbname']}' as '{p['user']}'. "
                               + (f"Tables: {', '.join(tables)}" if tables else "No tables yet (task 1.3 creates them).")))
        except DatabaseError as exc:
            what, fix = _db_problem(str(exc))
            items.append(_item("Log in to the database", False, what, fix))
    else:
        items.append(_item("Log in to the database", None, "Skipped until the steps above are fixed"))

    # ---- tools and project files
    found = _find_dbeaver()
    items.append(_item("DBeaver", bool(found), found or "Not found",
                       "Install DBeaver Community from [dbeaver.io/download](https://dbeaver.io/download/) (or the Microsoft Store)."))
    code, _ = run(["git", "-C", str(ROOT), "check-ignore", "-q", ".env"])
    items.append(_item("Git ignores `.env`", code == 0, "yes" if code == 0 else "no",
                       "Open .gitignore and make sure it has a line that says exactly `.env`."))
    if (ROOT / "dbt").is_dir():
        code, out = run([sys.executable, "-m", "dbt.cli.main", "--version"], timeout=60)
        if code != 0:
            code, out = run(["dbt", "--version"], timeout=60)
        items.append(_item("dbt (Level 5)", code == 0, out if code == 0 else "Not found",
                           "With the project's Python active, run `python -m pip install dbt-duckdb`. A long-path error? See the frequent problems below."))
    if (ROOT / "airflow").is_dir():
        from .level6 import _health, _status
        up = port_open("localhost", 8080, 0.8)
        h = _health() if up else None
        healthy = bool(h) and _status(h, "metadatabase") == "healthy" and _status(h, "scheduler") == "healthy"
        items.append(_item("Airflow (Level 6) is running and healthy", healthy,
                           "http://localhost:8080, scheduler healthy" if healthy else
                           ("Nothing answers on port 8080" if not up else "Airflow answers, but isn't healthy yet"),
                           "Run `docker compose up -d --build`, wait a minute, then read `docker compose logs airflow` if it still fails."))
    if (ROOT / "data" / "warehouse.duckdb").exists():
        from .sqlgrade import open_warehouse   # it knows who has the file open, and says it in plain words
        fix = ""
        try:
            open_warehouse().close()
        except ImportError:
            fix = "DuckDB is missing. With the project's Python active, run `python -m pip install -r requirements.txt`."
        except RuntimeError as exc:
            fix = str(exc)
        items.append(_item("The warehouse file can be opened", not fix, "data/warehouse.duckdb", fix))

    problems = [i for i in items if i["ok"] is False]
    return {"items": items, "problems": len(problems),
            "summary": "Everything looks fine." if not problems else
            f"{len(problems)} thing{'s' if len(problems) > 1 else ''} to fix. Start with the first one: later problems often disappear with it."}
