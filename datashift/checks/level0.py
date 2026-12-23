"""Level 0 checks: are the data engineer's tools installed?"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from .base import Report, find_native_postgres, find_program, port_open, read_env, run


def _find_dbeaver() -> str | None:
    for name in ("dbeaver", "dbeaver-ce"):
        found = find_program(name)
        if found:
            return found
    candidates: list[Path] = []
    if os.name == "nt":
        for var in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            base = os.environ.get(var)
            if base:
                candidates += [Path(base) / "DBeaver" / "dbeaver.exe",
                               Path(base) / "Programs" / "DBeaver" / "dbeaver.exe",
                               Path(base) / "DBeaverCE" / "dbeaver.exe"]
    elif sys.platform == "darwin":
        candidates += [Path("/Applications/DBeaver.app"), Path.home() / "Applications" / "DBeaver.app"]
    else:
        candidates += [Path("/usr/bin/dbeaver"), Path("/usr/share/dbeaver-ce/dbeaver"), Path("/snap/bin/dbeaver-ce")]
    for c in candidates:
        if c.exists():
            return str(c)
    if os.name == "nt":
        # Microsoft Store installs live in a protected WindowsApps folder. Their per-user data folder shows they're installed.
        packages = Path(os.environ.get("LOCALAPPDATA", "")) / "Packages"
        if packages.is_dir():
            for p in packages.glob("DBeaverCorp.DBeaver*"):
                return f"Microsoft Store app ({p.name.split('_')[0]})"
    return None


PLAN_B = "If Docker can't run on this computer, use **Plan B** at the end of the description."


def _docker() -> dict:
    """What state Docker is in: missing, stopped (engine not answering), no-compose, or ready."""
    code, version = run(["docker", "--version"])
    if code != 0:
        return {"state": "missing"}
    code, engine = run(["docker", "info", "--format", "{{.ServerVersion}}"], timeout=25)
    if not (code == 0 and engine and "error" not in engine.lower()):
        return {"state": "stopped", "version": version}
    code, compose = run(["docker", "compose", "version"])
    return {"state": "ready" if code == 0 else "no-compose", "version": version, "engine": engine, "compose": compose}


def _database_engine(rep: Report) -> None:
    """Docker is the recommended way to run Postgres. PostgreSQL installed on Windows also counts."""
    d = _docker()
    if d["state"] == "ready":
        rep.check("Docker installed", True, d["version"])
        rep.check("Docker engine running", True, f"engine {d['engine']}")
        rep.check("Docker Compose", True, d["compose"])
        return

    native = find_native_postgres()
    if native:
        port = int(read_env().get("POSTGRES_PORT", "5432") or 5432)
        why = {"missing": "Docker isn't installed", "stopped": "Docker's engine isn't running",
               "no-compose": "Docker Compose is missing"}[d["state"]]
        rep.check("PostgreSQL installed on this computer", True,
                  f"{native}. {why}, and that's OK for now: you can use this PostgreSQL until Level 6.")
        up = port_open("localhost", port)
        rep.check(f"PostgreSQL server is running on port {port}", up, "Listening" if up else
                  "Open Services (Win+R → services.msc), find postgresql-x64-…, and press Start. "
                  "If you chose another port in the installer, add POSTGRES_PORT to .env.")
        return

    if d["state"] == "missing":
        rep.fail("Docker installed", "Install WSL 2, then Docker Desktop (steps 3 and 4). " + PLAN_B)
        return
    rep.check("Docker installed", True, d["version"])
    if d["state"] == "stopped":
        rep.fail("Docker engine running",
                 "Docker is installed but the engine isn't answering. Open Docker Desktop and wait until it says *Engine running*. " + PLAN_B)
    else:
        rep.fail("Docker Compose", "Docker Compose v2 comes with Docker Desktop. Update Docker Desktop.")


def laptop_setup(ctx) -> Report:
    rep = Report()
    v = sys.version_info
    rep.check("Python 3.10 or newer", v >= (3, 10), f"Found Python {v.major}.{v.minor}.{v.micro}")

    code, out = run(["git", "--version"])
    rep.check("Git", code == 0, out if code == 0 else "Install it from [git-scm.com](https://git-scm.com/install/windows) (step 2)")

    code, out = run(["code", "--version"])
    rep.check("VS Code", code == 0, f"version {out}" if code == 0 else
              "Install it from [code.visualstudio.com](https://code.visualstudio.com/download), and keep *Add to PATH* ticked (step 2)")

    _database_engine(rep)

    found = _find_dbeaver()
    rep.check("DBeaver", bool(found), found or "Install DBeaver Community from [dbeaver.io/download](https://dbeaver.io/download/) with the default options (step 5)")
    return rep
