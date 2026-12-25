"""Coming back after a break: what you did, and where you stopped.

Two or more days away, and the start page begins with a recap: your last tasks, with the important words covered (recap.py), and the
place where you go on. It stays for this visit: until you finish a task, close it, or half a day has passed."""
from __future__ import annotations

import datetime as dt
import re
import time

from . import game
from .content import MISSIONS
from .content.recap import RECAP

AWAY = 2                # days without a sign of the player
VISIT = 12 * 3600       # seconds that one visit lasts, at most
SHOWN = 3               # tasks in the recap


def _last(s: dict) -> dt.date | None:
    """The day of the last sign of the player. An older save only knows the days of the tasks, the cards and the alerts."""
    if s["plan"]["last"]:
        return dt.date.fromtimestamp(s["plan"]["last"]["at"])
    days = [c["at"][:10] for c in s["completed"].values()] + [s["review"]["today"]["date"], s["review"]["streak"]["last"], s["oncall"]["date"], s["interview"]["last_date"]]
    days = [d for d in days if re.fullmatch(r"\d{4}-\d\d-\d\d", d or "")]
    return dt.date.fromisoformat(max(days)) if days else None


def _away(s: dict) -> int:
    """How many days the player was away, or 0 if that's no break."""
    last = _last(s)
    days = (dt.date.fromtimestamp(time.time()) - last).days if last else 0
    return days if days >= AWAY and s["completed"] else 0


def arrive(s: dict) -> None:
    """The player does something on a page. After a break, a new visit starts."""
    if days := _away(s):
        s["back"] = {"days": days, "at": time.time(), "closed": False}


def _visit(s: dict) -> dict | None:
    """The page asks for the game before the player has done anything on it, so the break may not be in the save yet."""
    if days := _away(s):
        return {"days": days, "at": time.time(), "closed": False}
    return s["back"]


def _done_since(s: dict, at: float) -> bool:
    return any(c["at"] >= dt.datetime.fromtimestamp(at).isoformat(timespec="seconds") for c in s["completed"].values())


def _line(mid: str, done: dict) -> dict:
    m = MISSIONS[mid]
    # Who only showed that they know it, didn't build it.
    text = f"You showed that you know this already: **{m['title']}**." if done.get("shown") else RECAP[mid]
    return {"id": mid, "title": m["title"], "type": m["type"], "level": m["level"], "npc": next((who for who, _ in m.get("story", []) if who not in ("you", "system")), "lena"),
            "day": done["at"][:10], "text": text}


def state(s: dict) -> dict | None:
    """What the start page shows: None if there was no break."""
    v = _visit(s)
    if not v or v["closed"] or time.time() - v["at"] > VISIT or _done_since(s, v["at"]):
        return None
    if all(mid in s["completed"] for mid in MISSIONS):
        return None         # nothing to go on with
    done = sorted(((mid, c) for mid, c in s["completed"].items() if mid in MISSIONS), key=lambda x: x[1]["at"])
    return {"days": v["days"], "tasks": [_line(mid, c) for mid, c in done[-SHOWN:]]}


def close() -> dict:
    with game.LOCK:
        s = game.load()
        s["back"] = {**(_visit(s) or {"days": 0, "at": time.time()}), "closed": True}
        if _away(s):        # the player is here now, so the next page doesn't open the recap again
            s["plan"]["last"] = {"at": time.time(), "task": None}
        game.save(s)
    return {"closed": True}
