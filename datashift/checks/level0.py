"""Level 0 checks: are the data engineer's tools installed?"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from .base import Report, run


def _find_dbeaver() -> str | None:
    for name in ("dbeaver", "dbeaver-ce"):
        found = shutil.which(name)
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
    return None


def laptop_setup(ctx) -> Report:
    rep = Report()
    v = sys.version_info
    rep.check("Python 3.10 or newer", v >= (3, 10), f"Found Python {v.major}.{v.minor}.{v.micro}")

    code, out = run(["git", "--version"])
    rep.check("Git", code == 0, out if code == 0 else "Install Git from git-scm.com")

    code, out = run(["code", "--version"])
    rep.check("VS Code", code == 0, f"version {out}" if code == 0 else
              "Install VS Code, and tick 'Add to PATH' during setup")

    code, out = run(["docker", "--version"])
    if rep.check("Docker installed", code == 0, out if code == 0 else
                 "Install Docker Desktop: docs.docker.com/desktop/setup/install/windows-install"):
        code, out = run(["docker", "info", "--format", "{{.ServerVersion}}"], timeout=25)
        rep.check("Docker engine running", code == 0 and bool(out) and "error" not in out.lower(),
                  f"engine {out}" if code == 0 else
                  "Docker is installed but the engine isn't answering. Start Docker Desktop and wait for 'Engine running'.")
        code, out = run(["docker", "compose", "version"])
        rep.check("Docker Compose", code == 0, out if code == 0 else "Docker Compose v2 comes with Docker Desktop. Update Docker Desktop.")

    found = _find_dbeaver()
    rep.check("DBeaver", bool(found), found or "Install DBeaver Community from dbeaver.io/download with the default options")
    return rep
