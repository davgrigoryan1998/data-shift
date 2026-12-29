"""Shared helpers for mission checks.

A check never changes your data. It reads files, runs version commands,
and runs SELECT queries in read-only transactions.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from ..paths import ROOT


class NotReady(Exception):
    """An in-game question needs the player's own files or data, and they aren't there yet."""


class Reason(str):
    """The reason for an error as a sentence, together with its explanation from pyerrors.py.

    It behaves like every other text. A check can write something before or after it, and the page shows that around the explanation."""

    why: dict | None = None
    before = after = ""

    @classmethod
    def of(cls, text: str, why: dict | None, before: str = "", after: str = "") -> Reason:
        out = cls(before + text + after)
        out.text, out.why, out.before, out.after = text, why, before, after
        return out

    def __radd__(self, other: str) -> Reason:
        return Reason.of(self.text, self.why, other + self.before, self.after)

    def __add__(self, other: str) -> Reason:
        return Reason.of(self.text, self.why, self.before, self.after + other)


class Report:
    """A list of pass/fail lines shown in the game after you press Verify."""

    def __init__(self) -> None:
        self.items: list[dict] = []
        self.extra: dict = {}

    def check(self, label: str, ok: bool, detail: str = "") -> bool:
        self.items.append({"label": label, "ok": bool(ok), "detail": detail})
        if isinstance(detail, Reason):
            self.items[-1]["detail"] = str(detail)
            if detail.why and not ok:
                self.items[-1]["why"] = {**detail.why, "before": detail.before.strip(), "after": detail.after.strip().removeprefix(".").strip()}
        return bool(ok)

    def fail(self, label: str, detail: str = "", why: dict | None = None) -> bool:
        """`why` is the explanation of a database error, from sqlerrors.py. `detail` is then the original message."""
        self.check(label, False, detail)
        if why:
            self.items[-1]["why"] = why
        return False

    @property
    def passed(self) -> bool:
        return bool(self.items) and all(i["ok"] for i in self.items)

    def to_dict(self) -> dict:
        return {"passed": self.passed, "checks": self.items}


# ---------- files and commands ----------

def read_env() -> dict[str, str]:
    """Parse the repo's .env file (KEY=VALUE lines)."""
    env: dict[str, str] = {}
    f = ROOT / ".env"
    if not f.exists():
        return env
    for line in f.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        env[key.strip().removeprefix("export ").strip()] = value.strip().strip('"').strip("'")
    return env


def find_program(name: str) -> str | None:
    """Where this program is, also when the player installed it a minute ago.

    The game's own PATH is from the moment it started. Windows keeps the current one in the registry.
    """
    found = shutil.which(name)
    if found or os.name != "nt":
        return found
    import winreg
    folders = []
    for root, key in ((winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                      (winreg.HKEY_CURRENT_USER, "Environment")):
        try:
            with winreg.OpenKey(root, key) as k:
                folders.append(os.path.expandvars(winreg.QueryValueEx(k, "Path")[0]))
        except OSError:
            continue
    return shutil.which(name, path=os.pathsep.join(folders))


def run(cmd: list[str], timeout: int = 15) -> tuple[int | None, str]:
    """Run a command and return (exit code, first line of output). None means not installed."""
    exe = find_program(cmd[0])
    if not exe:
        return None, "not found"
    try:
        p = subprocess.run([exe, *cmd[1:]], capture_output=True, text=True, timeout=timeout,
                           encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        return -1, "timed out"
    except OSError as exc:
        return None, str(exc)
    out = (p.stdout or "").strip() or (p.stderr or "").strip()
    return p.returncode, out.splitlines()[0] if out else ""


# ---------- database ----------

class DatabaseError(Exception):
    pass


def conn_params() -> dict:
    env = {**read_env()}
    user = env.get("POSTGRES_USER") or os.environ.get("POSTGRES_USER") or "postgres"
    return {
        "host": env.get("POSTGRES_HOST", "localhost"),
        "port": int(env.get("POSTGRES_PORT", "5432") or 5432),
        "user": user,
        "password": env.get("POSTGRES_PASSWORD", ""),
        "dbname": env.get("POSTGRES_DB") or user,
        "connect_timeout": 5,
    }


def give_password(user: str | None = None) -> str:
    """How to give Postgres the password from .env without losing a table. Inside its own container, Postgres doesn't ask for the old one."""
    p = conn_params()
    return (f"write the password that you want into `.env`, run `docker compose exec db psql -U {user or p['user']} -d {p['dbname']} -c \"\\password\"`, and type the same password "
            "twice (you see nothing while you type). Your tables stay")


def answers(p: dict) -> bool:
    """False if the database is on this computer and nothing answers on its port, so it's surely stopped.

    On Windows, psycopg doesn't notice a refused connection: it waits for the whole connect_timeout, once for each
    address of "localhost". So ask the port first, and put the address that answers into p: psycopg goes straight there.
    The order is the one that Windows gives to every program, so the game finds the same server as the player's scripts."""
    if p["host"] not in ("localhost", "127.0.0.1", "::1"):
        return True   # another computer: psycopg will find out
    hosts = ("::1", "127.0.0.1") if p["host"] == "localhost" else (p["host"],)
    p["hostaddr"] = next((h for h in hosts if port_open(h, p["port"], 0.6)), None)
    return p["hostaddr"] is not None


def connect():
    """Open a read-only connection to the player's Postgres database."""
    try:
        import psycopg
    except ImportError as exc:
        raise DatabaseError("The psycopg package is missing. Run: python -m pip install -r requirements.txt") from exc
    p = conn_params()
    # Session-wide settings: every statement is read-only, slow queries are cut off, times are shown in UTC.
    options = "-c default_transaction_read_only=on -c statement_timeout=30000 -c TimeZone=UTC"
    try:
        if not answers(p):
            raise ConnectionError("connection refused, nothing answers on this port")
        conn = psycopg.connect(**p, autocommit=True, options=options)
    except Exception as exc:  # noqa: BLE001 - we want a friendly message for every failure
        first = str(exc).strip().splitlines()[0] if str(exc).strip() else exc.__class__.__name__
        raise DatabaseError(
            f"Could not reach Postgres at {p['host']}:{p['port']} (database '{p['dbname']}', user '{p['user']}'): {first}. "
            "Is your database running? With Docker: start Docker Desktop and run `docker compose up -d`. "
            "With PostgreSQL installed on Windows: open Services and start the postgresql service."
        ) from exc
    return conn


def other_letters(name: str) -> str:
    """How to rename a folder or a file that's called `Practice` in the place of `practice`. Nothing if the name is right, or if it isn't there.

    Windows and macOS open it anyway, so every script runs. But `git add practice` leaves `Practice` out, without a word."""
    here = ROOT
    for part in Path(name).parts:
        try:
            there = os.listdir(here)
        except OSError:
            return ""
        if part not in there:
            wrong = next((n for n in there if n.casefold() == part.casefold()), None)
            if not wrong:
                return ""
            old = (here / wrong).relative_to(ROOT)
            command = f"cmd /c ren {old} {part}" if os.name == "nt" else f"mv {old.as_posix()} {(here / part).relative_to(ROOT).as_posix()}"
            return (f"The {'folder' if (here / wrong).is_dir() else 'file'} `{old.as_posix()}` must be called `{part}`, with the same small and capital letters. Your computer doesn't mind, "
                    f"but Git does, and would leave it out without a word. Rename it in the VS Code terminal: `{command}`")
        here = here / part
    return ""


def port_open(host: str, port: int, timeout: float = 1.5) -> bool:
    """True if something accepts TCP connections on host:port."""
    import socket
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def find_native_postgres() -> str | None:
    """Path to psql from a PostgreSQL installed directly on the computer (not in Docker), if any."""
    found = find_program("psql")
    if found:
        return found
    if os.name == "nt":
        for var in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)"):
            base = os.environ.get(var)
            if not base or not (Path(base) / "PostgreSQL").is_dir():
                continue
            for exe in sorted((Path(base) / "PostgreSQL").glob("*/bin/psql.exe"), reverse=True):
                return str(exe)
    else:
        for c in ("/usr/bin/psql", "/usr/local/bin/psql", "/opt/homebrew/bin/psql", "/Applications/Postgres.app"):
            if Path(c).exists():
                return c
    return None


def rows(conn, sql: str, params: tuple = ()) -> list[tuple]:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def scalar(conn, sql: str, params: tuple = ()):
    r = rows(conn, sql, params)
    return r[0][0] if r else None


def columns(conn, table: str) -> dict[str, str]:
    """Column name -> data type for a table in the public schema. Empty if the table doesn't exist."""
    return {name: dtype for name, dtype in rows(
        conn,
        "SELECT column_name, data_type FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = %s",
        (table,),
    )}


def primary_key(conn, table: str) -> list[str]:
    return [r[0] for r in rows(conn, """
        SELECT a.attname
        FROM pg_constraint c
        JOIN pg_class t ON t.oid = c.conrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace
        JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = ANY (c.conkey)
        WHERE c.contype = 'p' AND n.nspname = 'public' AND t.relname = %s
    """, (table,))]


def foreign_keys(conn, table: str) -> dict[str, str]:
    """Column -> referenced table, for single-column foreign keys."""
    return {col: ref for col, ref in rows(conn, """
        SELECT a.attname, rt.relname
        FROM pg_constraint c
        JOIN pg_class t ON t.oid = c.conrelid
        JOIN pg_class rt ON rt.oid = c.confrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace
        JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = ANY (c.conkey)
        WHERE c.contype = 'f' AND n.nspname = 'public' AND t.relname = %s
    """, (table,))}


def has_unique(conn, table: str, column: str) -> bool:
    return bool(rows(conn, """
        SELECT 1
        FROM pg_index i
        JOIN pg_class t ON t.oid = i.indrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace
        JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = ANY (i.indkey)
        WHERE n.nspname = 'public' AND t.relname = %s AND i.indisunique
          AND i.indnatts = 1 AND a.attname = %s
    """, (table, column)))


INT_TYPES = {"integer", "bigint", "smallint"}
TEXT_TYPES = {"text", "character varying", "character"}
TS_TYPES = {"timestamp with time zone", "timestamp without time zone"}
NUMERIC_TYPES = {"numeric"}

FAMILY = {"int": INT_TYPES, "text": TEXT_TYPES, "ts": TS_TYPES, "numeric": NUMERIC_TYPES}
FAMILY_NAME = {"int": "an integer type", "text": "text or varchar", "ts": "a timestamp (timestamptz is best)",
               "numeric": "numeric (never float for money)"}


def check_table(rep: Report, conn, table: str, spec: dict[str, str]) -> bool:
    """Check a table exists and has the columns in spec (name -> type family). Returns False if the table is missing."""
    cols = columns(conn, table)
    if not rep.check(f"Table `{table}` exists", bool(cols),
                     "" if cols else f"No table named {table} in the public schema."):
        return False
    missing = [c for c in spec if c not in cols]
    wrong = [f"{c} is {cols[c]}, expected {FAMILY_NAME[f]}" for c, f in spec.items()
             if c in cols and cols[c] not in FAMILY[f]]
    rep.check(f"`{table}` has the required columns",
              not missing and not wrong,
              "; ".join(([f"missing: {', '.join(missing)}"] if missing else []) + wrong))
    return not missing
