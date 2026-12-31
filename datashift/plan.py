"""Your plan: how long the rest of the course takes with the time you have, and when you get where.

The plan has hours for a week, and no fixed days: every date is counted again from today, so nobody is ever "behind".
The game notices how long you work, from what you do on its pages (here), and only this computer knows it."""
from __future__ import annotations

import datetime as dt
import math
import re
import time

from . import back, game
from .content import LEVELS, MISSIONS
from .content.places import ASKED
from .content.shortcuts import SHORTCUTS
from .content.times import MINUTES
from .game import LOCK, GameError, load, save

PAUSE = 30 * 60          # seconds: after a longer break, a new session starts, and the break doesn't count
REVIEW = 0.9             # one tenth of the time goes to the daily review
MOST_HOURS = 20
PACE = (0.5, 2.5)        # your speed next to the guesses: one strange day shouldn't move every date
ENOUGH = 3               # finished tasks with a time, before your own speed counts
LAST = 10                # and only the newest ones: you get faster
GOOD = 60                # percent of a job ad, from where applying makes sense. The same number is in jobs.js
WEEKS = 8                # how many the page shows
STEP = re.compile(r"^## Step \d+\.", re.M)
STEPS = {mid: len(STEP.findall(m.get("body", ""))) for mid, m in MISSIONS.items()}


# ------------------------------------------------------------------ how long you work

def _count(s: dict) -> None:
    """The time since you last did something here belongs to today, and to the task that was open."""
    p, now = s["plan"], time.time()
    gap = round(now - p["last"]["at"]) if p["last"] else 0
    if 0 < gap <= PAUSE:
        day = game._today().isoformat()
        p["days"][day] = p["days"].get(day, 0) + gap
        if p["last"]["task"]:
            p["tasks"][p["last"]["task"]] = p["tasks"].get(p["last"]["task"], 0) + gap
    p["last"] = {"at": now, "task": p["last"]["task"] if p["last"] else None}


def here(mid: str | None = None) -> dict:
    """The player is here, and this task is open (or none)."""
    with LOCK:
        s = load()
        back.arrive(s)      # before the time of the last visit is overwritten
        _count(s)
        s["plan"]["last"] = {"at": time.time(), "task": mid if mid in MISSIONS and mid not in s["completed"] else None}
        save(s)
    return {"week": _week(s)}


def finished(s: dict, mid: str) -> int | None:
    """A task is done: how many minutes did it take? None if the game hasn't seen it."""
    if s["plan"]["last"]:
        _count(s)
        s["plan"]["last"]["task"] = None
    return round(s["plan"]["tasks"].get(mid, 0) / 60) or None


def steps(mid: str, done: list[int]) -> dict:
    """The steps of a guide that the player has ticked."""
    with LOCK:
        s = load()
        m = game._mission(mid)
        game._require_open(s, m)
        s["plan"]["steps"][mid] = sorted({n for n in done if 1 <= n <= STEPS[mid]})
        save(s)
    return {"time": of_task(s, m)}


# ------------------------------------------------------------------ how long the rest takes

def _measured(s: dict) -> list[dict]:
    """Finished tasks with their time, the newest first. A few minutes for an hour of work means that the game was closed.
    A short way says nothing about the speed of the player, so it doesn't count."""
    out = [{"id": mid, "title": MISSIONS[mid]["title"], "at": c["at"], "about": MINUTES[mid], "took": round(s["plan"]["tasks"][mid] / 60)}
           for mid, c in s["completed"].items() if mid in MISSIONS and not c.get("shown") and s["plan"]["tasks"].get(mid, 0) >= MINUTES[mid] * 60 * 0.2]
    return sorted(out, key=lambda x: x["at"], reverse=True)


def pace(s: dict) -> float:
    """Your time next to the guesses. 1.3 means that you need 1.3 times as long."""
    seen = _measured(s)[:LAST]
    if len(seen) < ENOUGH:
        return 1.0
    return min(PACE[1], max(PACE[0], sum(x["took"] for x in seen) / sum(x["about"] for x in seen)))


def behind(s: dict, mid: str) -> list[int]:
    """The steps that are really done: ticked, and no question in them is still open."""
    answered = s["questions"].get(mid, {}).get("answered", {})
    waiting = set() if mid in s["completed"] else {n for q, n in ASKED.get(mid, {}).items() if q not in answered}
    return [n for n in s["plan"]["steps"].get(mid) or [] if n not in waiting]


def _part(s: dict, m: dict) -> float:
    """How much of an open task is behind you, from 0 to 1."""
    mid = m["id"]
    if m["type"] == "boss":
        return s["boss"].get(mid, {}).get("phase", 0) / len(m["phases"])
    if "puzzle" in m:
        return s["puzzle"].get(mid, {}).get("round", 0) / len(m["puzzle"])
    return len(behind(s, mid)) / STEPS[mid] if STEPS[mid] else 0


def _left(s: dict, m: dict, speed: float) -> float:
    if m["id"] in s["completed"]:
        return 0
    return max(5, MINUTES[m["id"]] * speed * (1 - 0.9 * _part(s, m)))


def _round(minutes: float) -> int:
    """Nobody can guess 43 minutes."""
    return int(max(5, round(minutes / 5) * 5) if minutes < 120 else round(minutes / 30) * 30)


def of_task(s: dict, m: dict, speed: float | None = None) -> dict:
    """What the page of a task says about its time."""
    mid = m["id"]
    speed = pace(s) if speed is None else speed
    done = mid in s["completed"]
    ticked = s["plan"]["steps"].get(mid)
    return {"about": _round(MINUTES[mid] * speed), "left": 0 if done else _round(_left(s, m, speed)), "ticked": ticked, "behind": behind(s, mid), "steps": STEPS[mid],
            "took": round(s["plan"]["tasks"].get(mid, 0) / 60) or None if done else None}


def _levels(s: dict) -> list[dict]:
    """For each level: the minutes that are left in it, and until its end from today."""
    speed, until, out = pace(s), 0.0, []
    for lvl in LEVELS:
        ms = [m for m in lvl["missions"] if not game._passed_by(s, lvl, m)]     # you may do these, but you don't have to
        left = sum(_left(s, m, speed) for m in ms)
        until += left
        out.append({"id": lvl["id"], "name": lvl["name"], "topic": lvl["topic"], "left": round(left), "until": round(until), "done": game.level_done(s, lvl)})
    return out


def _on(minutes: float, hours: float) -> str:
    """The day when this much work is done."""
    days = math.ceil(minutes / (hours * 60 * REVIEW) * 7)
    return (game._today() + dt.timedelta(days=days)).isoformat()


def _goal(s: dict) -> dict:
    """The level after which job ads start to fit: the player's own ads, or the ones of the study."""
    from . import jobs
    done, known = jobs._you(s)
    mine = jobs._wanted(s)
    road = (mine or jobs._market(done, known))["road"]
    first = next((x for x in road if x["pct"] >= GOOD), None)
    return {"level": first["level"] if first else None, "now": first is road[0], "mine": bool(mine)}


def _week(s: dict) -> dict:
    """Minutes for each day of this week, from Monday to Sunday."""
    today = game._today()
    monday = today - dt.timedelta(days=today.weekday())
    days = [round(s["plan"]["days"].get((monday + dt.timedelta(days=i)).isoformat(), 0) / 60) for i in range(7)]
    return {"days": days, "minutes": sum(days), "today": today.weekday()}


def _dates(s: dict, hours: int) -> dict:
    levels = _levels(s)
    ends = {x["id"]: _on(x["until"], hours) for x in levels if x["until"]}
    goal = _goal(s)
    return {"levels": ends, "goal": {**goal, "date": ends.get(goal["level"])}, "end": _on(levels[-1]["until"], hours)}


def summary(s: dict) -> dict:
    """For the home page, and for the dates on other pages."""
    hours = s["plan"]["hours"]
    return {"hours": hours, "left": round(sum(x["left"] for x in _levels(s))), "week": _week(s), **(_dates(s, hours) if hours else {})}


def _weeks(s: dict) -> list[dict]:
    """The last weeks, the oldest first. The last one is the week of today."""
    today = game._today()
    monday = today - dt.timedelta(days=today.weekday())
    out = []
    for back in range(WEEKS - 1, -1, -1):
        start = monday - dt.timedelta(weeks=back)
        out.append({"from": start.isoformat(), "minutes": round(sum(s["plan"]["days"].get((start + dt.timedelta(days=i)).isoformat(), 0) for i in range(7)) / 60)})
    return out


def _real(s: dict, hours: int) -> dict | None:
    """What the last full weeks looked like, when they were clearly different from the plan."""
    days = s["plan"]["days"]
    if not days:
        return None
    today = game._today()
    monday = today - dt.timedelta(days=today.weekday())
    first = dt.date.fromisoformat(min(days))
    first += dt.timedelta(days=-first.weekday() % 7)        # the week in which you started was a short one
    n = min(4, (monday - first).days // 7)
    if n < 2:
        return None
    total = sum(sec for day, sec in days.items() if monday - dt.timedelta(weeks=n) <= dt.date.fromisoformat(day) < monday) / 60
    each = total / n
    if 0.75 * hours * 60 <= each <= 1.25 * hours * 60:
        return None
    fits = min(MOST_HOURS, max(1, round(each / 60)))
    left = _levels(s)[-1]["until"]
    return {"weeks": n, "minutes": round(each), "hours": fits, "end": _on(left, each / 60) if each >= 30 else None}


def _short(s: dict, hours: int) -> dict | None:
    """The short ways that are still there, and what they'd change for a player who knows all of these topics."""
    speed = pace(s)
    ways = [m for lvl in LEVELS for m in lvl["missions"] if m["id"] in SHORTCUTS and m["id"] not in s["completed"] and not game._passed_by(s, lvl, m)]
    saves = sum(max(0, _left(s, m, speed) - SHORTCUTS[m["id"]]["minutes"]) for m in ways)
    if not ways:
        return None
    level = ways[0]["level"]
    until = next(x["until"] for x in _levels(s) if x["id"] == level)
    return {"tasks": len(ways), "minutes": sum(SHORTCUTS[m["id"]]["minutes"] for m in ways), "saves": round(saves), "level": level,
            "topics": [name for kind, name in (("python", "Python"), ("sql", "SQL")) if any(SHORTCUTS[m["id"]]["kind"] == kind for m in ways)],
            "done": _on(until - saves, hours), "next": next((m["id"] for m in ways if game.mission_unlocked(s, m)), None)}


def page(hours: int | None = None) -> dict:
    """Everything on the page of the plan. With hours, it's a try: nothing is saved."""
    with LOCK:
        s = load()
    if hours is not None:
        _fair(hours)
    saved = s["plan"]["hours"]
    use = hours or saved or 5
    seen = _measured(s)
    dates = _dates(s, use)
    todo = round(sum(x["left"] for x in _levels(s)))
    first, moved = s["plan"]["first"], None
    if first and use == saved and todo:         # after the last task, nobody needs to hear that the plan has moved
        days = (dt.date.fromisoformat(dates["end"]) - dt.date.fromisoformat(first["end"])).days
        if abs(days) >= 4:
            moved = {**first, "days": days}
    return {"saved": saved, "hours": use, "most": MOST_HOURS, **dates, "floors": _levels(s), "left": todo,
            "short": _short(s, use), "week": _week(s), "weeks": _weeks(s), "real": _real(s, saved) if saved and use == saved and todo else None, "moved": moved,
            "speed": round(pace(s), 1) if len(seen) >= ENOUGH else None, "measured": seen[:5], "enough": ENOUGH}


def _fair(hours: int) -> None:
    if not 1 <= hours <= MOST_HOURS:
        raise GameError(f"Choose between 1 and {MOST_HOURS} hours a week.")


def choose(hours: int) -> dict:
    """This is the plan now. The game remembers what it promised today, so the page can say how far that has moved."""
    _fair(hours)
    with LOCK:
        s = load()
        s["plan"].update({"hours": hours, "first": {"day": game._today().isoformat(), "hours": hours, "end": _dates(s, hours)["end"]}})
        save(s)
    return page()


# ------------------------------------------------------------------ I have half an hour. What now?

def fit(minutes: int) -> list[dict]:
    """What fits into the time that the player has right now, in a good order."""
    if not 5 <= minutes <= 600:
        raise GameError("How much time do you have?")
    with LOCK:
        s = load()
    out, left, speed = [], minutes, pace(s)
    cards = len(game._review_payload(s)["queue"])
    if cards:
        t = max(2, math.ceil(cards / 2))
        out.append({"kind": "review", "title": "Daily review", "text": f"{cards} card{'s' if cards > 1 else ''}", "minutes": t})
        left -= t
    alert = game._oncall_payload(s)
    if (alert["offered"] or alert["picked"]) and not alert["done_today"] and left >= 5:
        out.append({"kind": "oncall", "title": "On call", "text": "One alert, one answer", "minutes": 5})
        left -= 5
    for lvl in LEVELS:
        for m in lvl["missions"]:
            if m["id"] in s["completed"] or game._passed_by(s, lvl, m) or left < 5:
                continue
            need = _left(s, m, speed)
            whole = need <= left * 1.1              # five minutes more don't stop anybody
            begun = _part(s, m) > 0
            out.append({"kind": "task", "id": m["id"], "type": m["type"], "title": m["title"], "text": _what(s, m, need, left, whole, begun), "minutes": _round(need) if whole else 5 * int(left // 5),
                        **({"short": SHORTCUTS[m["id"]]["minutes"]} if m["id"] in SHORTCUTS and not begun and game.mission_unlocked(s, m) else {})})
            left = left - need if whole else 0
    if left >= 15 and all(x["done"] for x in _levels(s)):       # the course is over, but the search for a job isn't
        screen = left >= 40
        out.append({"kind": "interview", "title": "Interview practice", "text": "A technical screen" if screen else "One problem in live coding", "minutes": 40 if screen else 15})
    return out


def _what(s: dict, m: dict, need: float, left: float, whole: bool, begun: bool) -> str:
    """The part of a task that fits: all of it, or some steps."""
    n, over = STEPS[m["id"]], behind(s, m["id"])
    todo = [i for i in range(1, n + 1) if i not in over]
    if whole:
        return "Finish it" if begun else "The whole task"
    if todo:
        part = todo[:max(1, int(len(todo) * left / need))]
        return f"Step {part[0]}" if len(part) == 1 else f"Steps {part[0]} to {part[-1]}"
    if m["type"] == "boss":
        return "The next part. You can stop between two parts" if begun else f"Start it. It has {len(m['phases'])} parts, and you can stop between them"
    return "Go on" if begun else "Start it, and finish it next time"
