"""Somebody changes something on the player's new server, by hand and late at night (task 11.T). From the project folder:

    python -m datashift.tools.late_change

It works only on the server that Terraform built from infra/main.tf, and it says that there was a change, but not which one."""
from __future__ import annotations

import subprocess
import sys

from .. import blueprint
from ..checks.base import find_program

SQL = "GRANT INSERT, DELETE ON ALL TABLES IN SCHEMA public TO {}"


def psql(server: str, database: str, sql: str, user: str = "postgres") -> tuple[int, str]:
    """Asks the server with the psql that's inside of it. There, nobody needs a password."""
    try:
        p = subprocess.run([find_program("docker") or "docker", "exec", server, "psql", "-X", "-v", "ON_ERROR_STOP=1", "-U", user, "-d", database, "-tA", "-F", "\t", "-c", sql],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return 1, "Docker doesn't answer"
    return p.returncode, (p.stdout if p.returncode == 0 else p.stderr or p.stdout).strip()


def names(p: dict) -> dict[str, str]:
    """{"server": "playline-reports-db", "database": "reports", …}: what's really there, from Terraform's memory."""
    found = {}
    for r in p.get("resource_changes", []):
        kind, before = blueprint.KINDS.get(r["type"]), r["change"].get("before")
        if kind and before and before.get("name"):
            found.setdefault(kind, before["name"])
        if kind == "right" and before:
            found["right"] = before.get("role") or ""
    return found


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    p = blueprint.plan()
    if p.data is None:
        print("Terraform has a problem with your file at this moment, so nobody can change anything.\n" + (p.missing or "Look at it with: terraform -chdir=infra plan").replace("`", ""))
        return 1
    has = names(p.data)
    if not {"server", "database", "person", "right"} <= set(has):
        print("Your server isn't ready for this yet. First finish step 4: the user priya, and her right to read.")
        return 1
    code, said = psql(has["server"], has["database"], SQL.format('"' + has["person"].replace('"', '""') + '"'))
    if code:
        print(f"This didn't work: {said}")
        return 1
    print("Tuesday, 23:47. Somebody has worked late, and has changed something on your server.\nIt was \"only for a moment\". Nobody remembers what it was.\n\nCan you find it?")
    return 0


if __name__ == "__main__":
    sys.exit(main())
