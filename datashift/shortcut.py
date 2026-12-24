"""The short way: "I know this already."

Six tasks in Level 1 teach Python and SQL from zero, about an hour each. A player who knows a topic solves one small problem instead,
and the task is done. If it doesn't work out, nothing is lost: the page names the steps of the guide that explain what was missing.
The problems are in content/shortcuts.py, and checks/livecode.py runs the answers."""
from __future__ import annotations

import re

from . import game, live
from .checks import livecode
from .content import NPCS
from .content.shortcuts import SHORTCUTS
from .game import LOCK, GameError, load, save

STEP = re.compile(r"^## Step (\d+)\. (.+)$", re.M)


def _pid(mid: str) -> str:
    return f"show-{mid}"


def _steps(m: dict, numbers) -> list[dict]:
    """The steps of the guide with these numbers, with their titles."""
    titles = {int(n): title for n, title in STEP.findall(m["body"])}
    return [{"n": n, "title": titles[n]} for n in sorted(set(numbers))]


def _way(s: dict, mid: str) -> dict:
    """The task, if the short way is open for it now."""
    m = game._mission(mid)
    if mid not in SHORTCUTS:
        raise GameError("There's no short way for this task.")
    if mid in s["completed"]:
        raise GameError("This task is done already.")
    game._require_open(s, m)
    return m


def public(s: dict, m: dict) -> dict | None:
    """What the page of a task needs to know about its short way. None if there isn't one, or if the player did the whole task."""
    p, done = SHORTCUTS.get(m["id"]), s["completed"].get(m["id"])
    if not p or (done and not done.get("shown")):
        return None
    last = s["short"].get(m["id"], {})
    return {"minutes": p["minutes"], "kind": p["kind"], "covers": p["covers"], "shown": bool(done), "built": game.built(s, m["id"]), "tries": last.get("tries", 0),
            "steps": _steps(m, last.get("steps", [])),
            **({"keep": p["keep"], "thanks": {"npc": p["npc"], "text": p["thanks"]}} if done else {})}


def page(mid: str) -> dict:
    """The problem, with everything that the player needs to solve it."""
    with LOCK:
        m = _way(load(), mid)
    p, who = SHORTCUTS[mid], NPCS[SHORTCUTS[mid]["npc"]]
    sheet = live._sheet({**livecode.PROBLEM[_pid(mid)], "title": m["title"], "level": 1})
    if sheet["tables"]:
        sheet["tables"] = sorted(sheet["tables"], key=lambda t: t["name"] != p["look"])     # the page opens the first one
    return {"id": mid, "sheet": sheet,
            "who": {"who": p["npc"], "person": who["name"], "role": who["role"], "name": "Playline"}}


def run(mid: str, code: str) -> dict:
    with LOCK:
        _way(load(), mid)
    return livecode.try_out(_pid(mid), live._code(code))


def watch(mid: str, code: str) -> dict:
    """The film of the query on the desk."""
    with LOCK:
        _way(load(), mid)
    return live.film(_pid(mid), code)


def submit(mid: str, code: str) -> dict:
    """Check the answer. When it's right, the task is done. When it isn't, the player hears which steps explain it."""
    with LOCK:
        _way(load(), mid)
    rep = livecode.grade(_pid(mid), live._code(code))      # it takes a moment, so the game isn't locked while it runs
    p = SHORTCUTS[mid]
    with LOCK:
        s = load()
        m = _way(s, mid)
        if rep.passed:
            s["short"].pop(mid, None)
            out = {"report": rep.to_dict(), "reward": game._complete(s, m, shown={"npc": p["npc"], "text": p["thanks"]}), "steps": []}
        else:
            wrong = {x["label"] for x in rep.items if not x["ok"]}
            steps = [a["step"] for a in p["asks"] if a["when"] in wrong]
            s["short"][mid] = {"tries": s["short"].get(mid, {}).get("tries", 0) + 1, "steps": sorted(set(steps))}
            out = {"report": rep.to_dict(), "reward": None, "steps": _steps(m, steps)}
        save(s)
    return out
