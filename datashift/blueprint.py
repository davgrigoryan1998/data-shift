"""The building plan of the player's server (task 11.T): what stands in infra/main.tf, what's really there, and what `terraform apply` would do about it.

The game asks Terraform itself, with `terraform plan`. That only looks. It also works on copies: the .tf files, the passwords and the state go into a
temporary folder that's deleted after a second, so nothing in the player's folder changes, and no lock is in the way of their own commands.
A plan has the passwords in it. They never leave this file.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Callable, NamedTuple

from . import tferrors
from .checks.base import find_program
from .paths import ROOT

INFRA = "infra"
MAIN = "infra/main.tf"
SECONDS = 60
INSTALL = "Terraform isn't on your computer yet. Install it in step 1."
KINDS = {"docker_volume": "disk", "docker_container": "server", "postgresql_database": "database", "postgresql_role": "person", "postgresql_grant": "right"}
WORDS = {"disk": "the disk", "server": "the server", "database": "the database", "person": "the user", "right": "the right"}
DATA = ("docker_volume", "postgresql_database")         # what's gone with them can't be built again
LOCK = threading.Lock()


class Plan(NamedTuple):
    data: dict | None           # what `terraform show -json` says, or None if there's no plan
    said: str                   # what Terraform wrote
    missing: str = ""           # why the game couldn't even ask


def main_file() -> str:
    try:
        return (ROOT / MAIN).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return ""


def _run(exe: str, folder: str, *args: str) -> tuple[int, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("TF_CLI_ARGS")} | {"TF_DATA_DIR": str(ROOT / INFRA / ".terraform"), "TF_IN_AUTOMATION": "1", "CHECKPOINT_DISABLE": "1"}
    try:
        p = subprocess.run([exe, f"-chdir={folder}", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=SECONDS, env=env, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return 1, "Error: Terraform didn't answer in time"
    except OSError as exc:
        return 1, f"Error: {exc}"
    return p.returncode, p.stdout if args[0] == "show" else p.stdout + p.stderr


def plan(change: Callable[[str], str] | None = None) -> Plan:
    """What Terraform would do now. `change` can change main.tf before that, only in the copy."""
    exe, home = find_program("terraform"), ROOT / INFRA
    if not exe:
        return Plan(None, "", INSTALL)
    if not main_file().strip():
        return Plan(None, "", "There's no file `infra/main.tf` yet.")
    if not (home / ".terraform" / "providers").is_dir():
        return Plan(None, "", f"Terraform doesn't have its providers yet. Run `{tferrors.INIT}`.")
    with tempfile.TemporaryDirectory(prefix="datashift-plan-", ignore_cleanup_errors=True) as tmp:
        try:
            for f in home.iterdir():
                if f.is_file() and (f.suffix in (".tf", ".tfvars", ".tfstate", ".hcl") or f.name.endswith((".tfvars.json", ".tf.json"))):
                    shutil.copy(f, tmp)
        except OSError:                 # on Windows, Terraform locks its state while it works
            return Plan(None, "", "Terraform is working at this moment. Come back when it's ready.")
        if change:
            (Path(tmp) / "main.tf").write_text(change(main_file()), encoding="utf-8")
        code, said = _run(exe, tmp, "plan", "-no-color", "-input=false", "-lock=false", "-out=the.plan")
        if code:
            return Plan(None, said)
        code, text = _run(exe, tmp, "show", "-json", "the.plan")
        try:
            return Plan(json.loads(text), said)
        except json.JSONDecodeError:
            return Plan(None, text or said)


# ---------------------------------------------------------------- what the plan means, in words

def _show(v) -> str:
    return "nothing" if v in (None, "", []) else ", ".join(map(str, v)) if isinstance(v, list) and all(isinstance(x, (str, int)) for x in v) else str(v) if isinstance(v, (str, int, float, bool)) else "…"


def _secret(mark, key: str) -> bool:
    """Terraform marks what's secret with `true`, also deep in lists: {"env": true, "ports": [{"ip": true}], "privileges": [false, false]}."""
    def any_(m) -> bool:
        return m is True or any(map(any_, m.values() if isinstance(m, dict) else m if isinstance(m, list) else ()))
    return mark is True or isinstance(mark, dict) and any_(mark.get(key))


def _changes(c: dict) -> list[dict]:
    """The arguments that would be different: [{"name", "was", "will"}]. A password only counts as "changed"."""
    was, will = c.get("before") or {}, c.get("after") or {}
    out = []
    for k in will:
        if was.get(k) == will[k] or (c.get("after_unknown") or {}).get(k) is True or will[k] is None and k not in ("restart", "name"):
            continue
        if _secret(c.get("before_sensitive"), k) or _secret(c.get("after_sensitive"), k):
            out.append({"name": k, "was": "secret", "will": "a new secret"})
        elif "…" not in (_show(was.get(k)), _show(will[k])):            # a block, like "volumes", is too long for one line
            out.append({"name": k, "was": _show(was.get(k)), "will": _show(will[k])})
    return out


def _ticks(names) -> str:
    names = [f"`{x}`" for x in names]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1] if names else ""


def _privileges(c: dict) -> tuple[list[str], list[str]]:
    was, will = set((c.get("before") or {}).get("privileges") or []), set((c.get("after") or {}).get("privileges") or [])
    return sorted(was - will), sorted(will - was)


def guarded(kind: str, name: str, text: str | None = None) -> bool:
    """Does this block have a guard against deleting? Only for the little lock in the picture: the check tries it."""
    m = re.search(rf'(?m)^resource\s+"{re.escape(kind)}"\s+"{re.escape(name)}"\s*{{(.*?)^}}', main_file() if text is None else text, re.S)
    return bool(m and re.search(r"(?m)^\s*prevent_destroy\s*=\s*true\b", m[1]))


def parts(p: dict) -> list[dict]:
    """Every resource, with what would happen to it: {"id", "kind", "name", "do", "bad", "say", "changes", "guard"}.

    do: "same", "new", "change", "replace", "delete", or "lost": Terraform says that it stays, but it's on the disk that would be deleted. bad: data would be gone."""
    drift = {r["address"] for r in p.get("resource_drift", [])}
    every = [r for r in p.get("resource_changes", []) if r.get("mode") == "managed"]
    doing = {r["address"]: r["change"]["actions"] for r in every}
    disk_goes = any("delete" in a for x, a in doing.items() if x.startswith("docker_volume."))
    out = []
    for r in every:
        c, kind = r["change"], KINDS.get(r["type"], "other")
        acts = c["actions"]
        do = "same" if acts in (["no-op"], ["read"]) else "replace" if len(acts) == 2 else {"create": "new", "update": "change", "delete": "delete"}[acts[0]]
        here = c.get("after") or c.get("before") or {}
        name = here.get("name") if kind != "right" else ""
        changes = _changes(c) if do in ("change", "replace") and kind != "right" else []            # the drawing shows the rights themselves
        bad = do in ("replace", "delete") and (r["type"] in DATA or kind == "server" and not here.get("volumes"))
        if do == "same" and disk_goes and kind in ("database", "person", "right"):
            do, bad = "lost", True
            say = "Terraform's plan doesn't say it, but this is on the disk. If the disk is deleted, it's gone, too."
        elif do == "same":
            say = "It's there, and it's exactly as your file says."
        elif do == "new":
            say = "It's only in your file so far. `apply` would build it."
        elif do == "change" and kind == "right":
            less, more = _privileges(c)
            who = _ticks([here.get("role") or "somebody"])
            if r["address"] in drift and less:
                say = f"Somebody has changed this by hand: {who} also has {_ticks(less)}, and your file doesn't say so. `apply` would take it away again."
            elif r["address"] in drift:
                say = f"Your file gives {who} {_ticks(more)}, but there's a table where it's missing. Mostly, the table is newer than the right. `apply` would add it."
            else:
                say = " ".join(x for x in (f"`apply` would give {who} {_ticks(more)}." if more else "", f"`apply` would take {_ticks(less)} away from {who}." if less else "") if x) or "`apply` would change it."
        elif do == "change":
            say = ("Somebody has changed this by hand. " if r["address"] in drift else "") + "`apply` would change it in its place. It isn't built again, so nothing gets lost."
        elif do == "replace" and r["type"] == "docker_volume":
            say = "The old disk would be deleted, and there would be a new, empty one. A disk can't get another name. So all tables would be gone."
        elif do == "replace" and kind == "server" and not bad:
            say = "The server would be deleted and built again, " + ("and its disk is deleted, too." if disk_goes else "with the same disk. The data is on the disk, so it stays. For some seconds, nobody can work.")
        elif do == "replace":
            say = "It would be deleted and built again." + (" Everything in it would be gone." if bad else "")
        elif do == "delete":
            say = "It's no longer in your file, so `apply` would delete it." + (" Everything in it would be gone." if bad else "")
        out.append({"id": r["address"], "kind": kind, "name": name or r["name"], "do": do, "bad": bad, "say": say, "changes": [x for x in changes if x["name"] != "env" or x["was"] == "secret"][:6],
                    "guard": guarded(r["type"], r["name"]), "more": _more(kind, c.get("after") if do != "delete" else c.get("before"), c.get("before"))})
    order = list(KINDS.values()) + ["other"]
    return sorted(out, key=lambda x: order.index(x["kind"]))


def _more(kind: str, here: dict | None, before: dict | None) -> dict:
    """What the drawing writes next to a part."""
    here = here or {}
    if kind == "server":
        port = next((x.get("external") for x in here.get("ports") or [] if x.get("external")), None)
        return {"port": port, "image": here.get("image"), "disk": bool(here.get("volumes"))}
    if kind == "right":
        return {"role": here.get("role"), "file": sorted(here.get("privileges") or []), "real": sorted((before or {}).get("privileges") or [])}
    return {}


def says(all_: list[dict]) -> dict:
    """One sentence about the whole plan: {"title", "bad", "text"}."""
    n = {do: [x for x in all_ if x["do"] == do] for do in ("same", "new", "change", "replace", "delete")}
    lost = [x for x in all_ if x["bad"]]
    if lost:
        return {"title": "Stop: this plan deletes data", "bad": True, "text": f"It's {WORDS.get(lost[0]['kind'], 'a part')} `{lost[0]['name']}`. In Terraform's own words, that's `forces replacement`, or `destroy`. Don't run `apply`."}
    if len(n["same"]) == len(all_):
        return {"title": "Your file and your server are the same", "bad": False, "text": "`apply` would have nothing to do. You can run it as often as you like."}
    add, change, gone = len(n["new"]) + len(n["replace"]), len(n["change"]), len(n["delete"]) + len(n["replace"])
    return {"title": f"Plan: {add} to add, {change} to change, {gone} to destroy", "bad": False, "text": "That's what `apply` would do. Press a part of the drawing to see more."}


def picture() -> dict:
    """For the drawing in the guide."""
    with LOCK:                  # the window can ask twice, and one Terraform is enough
        p = plan()
    if p.missing:
        return {"missing": p.missing}
    if p.data is None:
        found = tferrors.read(p.said.splitlines())
        if not found:
            return {"error": {"said": "Terraform stopped without a message that the game knows.", "what": "", "fix": f"Run `{tferrors.PLAN}` in your terminal, and read its last lines.", "guard": False}}
        return {"error": {"said": found.said[:300], "where": f"`{INFRA}/{found.file}`, line {found.line}" if found.file else "", "what": found.advice.what, "fix": found.advice.fix, "guard": found.said.startswith("Instance cannot be destroyed")}}
    all_ = parts(p.data)
    return {"parts": all_, "says": says(all_)} if all_ else {"missing": "There's no `resource` in your file yet."}
