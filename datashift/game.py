"""Game state and rules: progress, unlocking, rewards. Saved to .datashift/save.json."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import threading
import traceback

from .checks import python_task
from .checks.base import NotReady, Report
from .content import COMPANY, LEVELS, MISSIONS, NPCS
from .content.oncall import ONCALL
from .content.places import ASKED
from .content.portfolio import PORTFOLIO
from .paths import BACKUP_DIR, ROOT, SAVE_DIR, SAVE_FILE
from . import blueprint, experiment, forget, frames, invites, lineage, locks, memory, mydata, parts, promo, reports, revenue, rules, streaks, studios, teamwork, visits, watchown, watchsql
from .watch import examples, film

LOCK = threading.RLock()

# Your job title grows with XP. Each level is worth about 700 XP, so every finished level is roughly one promotion.
RANKS = [
    (0, "Data Intern"), (150, "Junior Data Engineer"), (750, "Data Engineer"), (1450, "Data Engineer II"),
    (2600, "Senior Data Engineer"), (4000, "Staff Data Engineer"), (6000, "Principal Data Engineer"),
    (7600, "Data Architect"), (11500, "Head of Data"),
]
SKILLS = ["Foundations", "Tools", "SQL", "Python", "Storage", "Ingestion", "Modeling", "Reliability"]
START_COFFEE = 3

# Daily review (spaced repetition, Leitner boxes). A right answer moves a card up a box and pushes its next
# review further away. A wrong answer sends it back to box 1, due tomorrow.
REVIEW_DAYS = {1: 1, 2: 3, 3: 7, 4: 14, 5: 30}
REVIEW_PER_DAY = 10
REVIEW_XP = 2
MASTERED_BOX = 4
FREEZE_COST = 3   # coffee for one streak freeze, which covers one missed day
MAX_FREEZES = 2

ONCALL_XP = {1: 10, 2: 20, 3: 35}   # daily on-call challenge, by difficulty
INTERVIEW_SIZE = 6                  # questions in a mock interview
INTERVIEW_SECONDS = 45              # time per question


class GameError(Exception):
    pass


# ------------------------------------------------------------------ save file

def _new_review() -> dict:
    return {"cards": {}, "xp": 0, "streak": {"days": 0, "best": 0, "last": None, "freezes": 0},
            "today": {"date": None, "right": 0, "wrong": 0, "rewarded": False}}


def _new_oncall() -> dict:
    return {"date": None, "offered": [], "picked": None, "result": None, "solved": [], "xp": 0, "streak_days": 0}


def _new_interview() -> dict:
    return {"best": 0, "best_total": 0, "runs": 0, "last_date": None}


def _new_live() -> dict:
    """The interview practice (live.py): a record for each problem, the running clock, and the technical screens."""
    return {"problems": {}, "current": None, "screen": None, "screens": [], "xp": 0, "coffee_date": None,
            # rounds.py: the design round, and the player's own stories
            "design": {"current": None, "done": {}}, "talk": {"background": None, "stories": {}, "current": None, "rounds": [], "heard": {}}}


def _new_jobs() -> dict:
    """Real job ads (jobs.py). "read" and "applied" keep counting when an ad is deleted."""
    return {"ads": [], "next": 1, "years": None, "known": [], "read": 0, "applied": 0}


def _new_plan() -> dict:
    # hours: for a week, or None. first: what the plan promised. days: {day: seconds of work}. tasks: {task: seconds}.
    # steps: {task: the ticked steps}. last: {at, task}, the last sign of the player
    return {"hours": None, "first": None, "days": {}, "tasks": {}, "steps": {}, "last": None}


def _new_save() -> dict:
    return {"version": 1, "coffee": START_COFFEE, "completed": {}, "hints": {}, "fails": {},
            "quiz": {}, "puzzle": {}, "boss": {}, "clarify": {}, "questions": {}, "titles": [], "review": _new_review(),
            "oncall": _new_oncall(), "interview": _new_interview(), "live": _new_live(), "jobs": _new_jobs(), "plan": _new_plan(),
            "short": {},    # shortcut.py: {task: {"tries", "steps"}}, how the last try went for a task that isn't done yet
            "back": None}   # back.py: {"days", "at", "closed"}, when the player came back after a break


def _read_save(path) -> dict:
    """Read a save file, and fill in whatever an older version of the game didn't have yet."""
    s = {**_new_save(), **json.loads(path.read_text(encoding="utf-8"))}
    s["review"] = {**_new_review(), **s.get("review", {})}
    s["review"]["streak"] = {**_new_review()["streak"], **s["review"]["streak"]}
    s["oncall"] = {**_new_oncall(), **s.get("oncall", {})}
    s["interview"] = {**_new_interview(), **s.get("interview", {})}
    s["live"] = {**_new_live(), **s.get("live", {})}
    s["jobs"] = {**_new_jobs(), **s.get("jobs", {})}
    s["plan"] = {**_new_plan(), **s.get("plan", {})}
    return s


def _keep_own_things(s: dict, new: dict) -> dict:
    """What the player wrote or collected themselves isn't progress in the game: their stories, their job ads, and the hours
    that they've worked. They go with them into a new game, and into an old one that they bring back."""
    mine, there = s["live"]["talk"], new["live"]["talk"]
    there["background"] = mine["background"] or there["background"]
    for iid, x in mine["stories"].items():
        if x.get("texts"):
            there["stories"][iid] = {"texts": x["texts"], "ready": x["ready"], "paid": bool(there["stories"].get(iid, {}).get("paid"))}
    if s["jobs"] != _new_jobs():
        new["jobs"] = s["jobs"]
    days = new["plan"]["days"]
    for day, seconds in s["plan"]["days"].items():
        days[day] = max(seconds, days.get(day, 0))
    if s["plan"]["hours"]:
        new["plan"].update({"hours": s["plan"]["hours"], "first": None})     # the old promise was for another place in the course
    new["plan"]["last"] = None
    return new


def load() -> dict:
    if SAVE_FILE.exists():
        try:
            return _read_save(SAVE_FILE)
        except (OSError, ValueError):
            SAVE_FILE.replace(SAVE_FILE.with_suffix(".broken.json"))
    return _new_save()


def save(s: dict) -> None:
    SAVE_DIR.mkdir(exist_ok=True)
    tmp = SAVE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, indent=2), encoding="utf-8")
    tmp.replace(SAVE_FILE)


def _backups() -> list:
    """Backups of your progress, oldest first (the names are dates)."""
    return sorted(BACKUP_DIR.glob("save-*.json"))


def _back_up(s: dict) -> None:
    """Keep a copy of this progress, unless there's nothing in it yet."""
    if ({**s, "live": _new_live(), "jobs": _new_jobs(), "plan": _new_plan()} == _new_save()
            and {**_keep_own_things(s, _new_save()), "plan": s["plan"]} == s):
        return
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    path = BACKUP_DIR / f"save-{dt.datetime.now():%Y%m%d-%H%M%S-%f}.json"
    path.write_text(json.dumps(s, indent=2), encoding="utf-8")


def reset() -> dict:
    """Start again from zero. The old progress is backed up first: if that fails, nothing is reset."""
    with LOCK:
        s = load()
        try:
            _back_up(s)
        except OSError as exc:
            raise GameError(f"Your progress couldn't be backed up, so nothing was reset: {exc}") from exc
        save(_keep_own_things(s, _new_save()))
        return {"ok": True, "backup": _backup_info()}


def restore() -> dict:
    """Bring back the newest backup. The progress you have now takes its place, so you can switch back."""
    with LOCK:
        found = _backups()
        if not found:
            raise GameError("There's no backup to bring back.")
        try:
            old = _read_save(found[-1])
            now = load()
            _back_up(now)
            save(_keep_own_things(now, old))
            found[-1].unlink()
        except (OSError, ValueError) as exc:
            raise GameError(f"The backup couldn't be brought back: {exc}") from exc
        return {"ok": True, "tasks": len(old["completed"])}


def _backup_info() -> dict | None:
    """What the Career page says about the newest backup."""
    for path in _backups()[-1:]:
        try:
            s = _read_save(path)
            at = dt.datetime.strptime(path.stem, "save-%Y%m%d-%H%M%S-%f")
            return {"at": at.isoformat(timespec="seconds"), "tasks": len(s["completed"]), "xp": xp_total(s)}
        except (OSError, ValueError):
            return None
    return None


# ------------------------------------------------------------------ rules

def _mission(mid: str) -> dict:
    m = MISSIONS.get(mid)
    if not m:
        raise GameError(f"No mission {mid}")
    return m


def _level_index(level_id: int) -> int:
    return next(i for i, l in enumerate(LEVELS) if l["id"] == level_id)


def _passed_by(s: dict, lvl: dict, m: dict) -> bool:
    """A task that was added to the game after this player went past it. It stays open, but it doesn't lock anything."""
    ms = lvl["missions"]
    return bool(m.get("added_later")) and any(x["id"] in s["completed"] for x in ms[ms.index(m) + 1:]
                                              if not x.get("added_later"))


def level_done(s: dict, lvl: dict) -> bool:
    return bool(lvl["missions"]) and all(m["id"] in s["completed"] or _passed_by(s, lvl, m) for m in lvl["missions"])


def level_unlocked(s: dict, idx: int) -> bool:
    lvl = LEVELS[idx]
    if lvl.get("sealed"):
        return False
    return idx == 0 or level_done(s, LEVELS[idx - 1])


def mission_unlocked(s: dict, m: dict) -> bool:
    idx = _level_index(m["level"])
    if not level_unlocked(s, idx):
        return False
    ms = LEVELS[idx]["missions"]
    pos = ms.index(m)
    return pos == 0 or ms[pos - 1]["id"] in s["completed"]


def xp_total(s: dict) -> int:
    return (sum(MISSIONS[mid]["xp"] for mid in s["completed"] if mid in MISSIONS)
            + s["review"].get("xp", 0) + s["oncall"].get("xp", 0) + s["live"].get("xp", 0))


def rank_of(xp: int) -> dict:
    i = max(k for k, (need, _) in enumerate(RANKS) if xp >= need)
    nxt = RANKS[i + 1] if i + 1 < len(RANKS) else None
    return {"index": i, "name": RANKS[i][1], "floor": RANKS[i][0],
            "next": {"name": nxt[1], "xp": nxt[0]} if nxt else None}


def _stars(s: dict, m: dict) -> int:
    mid = m["id"]
    # Asking the wrong questions about a vague request costs review stars, like hints do.
    hints = len(s["hints"].get(mid, [])) + s["clarify"].get(mid, {}).get("bad", 0)
    if m["type"] == "lore":
        lost = s["quiz"].get(mid, {}).get("wrong", 0) + hints
    elif m["type"] == "puzzle":
        lost = s["puzzle"].get(mid, {}).get("wrong", 0) + hints
    elif m["type"] == "boss":
        return max(1, s["boss"].get(mid, {}).get("hearts", 3) - hints)
    else:
        lost = hints
    return max(1, 3 - lost)


# ------------------------------------------------------------------ achievements

def _all_lore_done(s, level_id):
    return all(m["id"] in s["completed"] for m in LEVELS[_level_index(level_id)]["missions"] if m["type"] == "lore")


ACHIEVEMENTS = [
    {"id": "first-task", "name": "First task done", "desc": "Finish your first task.",
     "test": lambda s: len(s["completed"]) >= 1},
    {"id": "onboarded", "name": "Onboarded", "desc": "Finish onboarding.",
     "test": lambda s: level_done(s, LEVELS[0])},
    {"id": "flawless", "name": "Perfect review", "desc": "Get 3 stars on five tasks.",
     "test": lambda s: sum(1 for c in s["completed"].values() if c["stars"] == 3) >= 5},
    {"id": "never-give-up", "name": "Never give up", "desc": "Finish a task after failing the checks three times.",
     "test": lambda s: any(s["fails"].get(mid, 0) >= 3 for mid in s["completed"])},
    {"id": "bookworm", "name": "Bookworm", "desc": "Finish every lesson in Level 1.",
     "test": lambda s: _all_lore_done(s, 1)},
    {"id": "fanout", "name": "Fan-out hunter", "desc": "Fix Maya's revenue report.",
     "test": lambda s: "1.7" in s["completed"]},
    {"id": "windows", "name": "Window master", "desc": "Find the top players in every country.",
     "test": lambda s: "1.8" in s["completed"]},
    {"id": "incident", "name": "On call", "desc": "Solve your first incident.",
     "test": lambda s: "1.B" in s["completed"]},
    {"id": "trusted", "name": "Fully trusted", "desc": "Solve an incident without losing any trust.",
     "test": lambda s: any(MISSIONS[mid]["type"] == "boss" and s["boss"].get(mid, {}).get("hearts", 0) == 3
                           for mid in s["completed"] if mid in MISSIONS)},
    {"id": "self-made", "name": "Self-made", "desc": "Finish Level 1 without asking a senior for help.",
     "test": lambda s: level_done(s, LEVELS[1]) and not any(
         s["hints"].get(m["id"]) for m in LEVELS[1]["missions"])},
    {"id": "lake-builder", "name": "Lake builder", "desc": "Build a partitioned data lake.",
     "test": lambda s: "2.3" in s["completed"]},
    {"id": "feed-cleaner", "name": "Mess cleaner", "desc": "Clean the SpinForge feed: two schemas, duplicates and test rounds.",
     "test": lambda s: "2.6" in s["completed"]},
    {"id": "safe-rerun", "name": "Safe to re-run", "desc": "Make a pipeline idempotent and backfill one month.",
     "test": lambda s: "2.B" in s["completed"]},
    {"id": "first-warehouse", "name": "Warehouse keeper", "desc": "Load bets into your own warehouse, then keep it fresh incrementally.",
     "test": lambda s: "3.3" in s["completed"]},
    {"id": "guardian", "name": "Silent bug hunter", "desc": "Catch a silent data bug with reconciliation, and fix the pipeline.",
     "test": lambda s: "3.B" in s["completed"]},
    {"id": "cohorts", "name": "Retention analyst", "desc": "Build a cohort retention table.",
     "test": lambda s: "4.4" in s["completed"]},
    {"id": "cost-cutter", "name": "Cost cutter", "desc": "Make an expensive dashboard read a small mart instead.",
     "test": lambda s: "4.B" in s["completed"]},
    {"id": "star", "name": "Star builder", "desc": "Build a tested star schema with dbt.",
     "test": lambda s: "5.4" in s["completed"]},
    {"id": "contract", "name": "Contract keeper", "desc": "Catch a breaking source change with a test, and write a data contract.",
     "test": lambda s: "5.B" in s["completed"]},
    {"id": "autopilot", "name": "Autopilot", "desc": "Let Airflow run the whole pipeline on a schedule.",
     "test": lambda s: "6.3" in s["completed"]},
    {"id": "pager", "name": "Nobody sleeps through it", "desc": "Turn a silent failure into an alert, and recover the run.",
     "test": lambda s: "6.B" in s["completed"]},
    {"id": "launch", "name": "Launch night", "desc": "Explain two different numbers for the same night.",
     "test": lambda s: "8.B" in s["completed"]},
    {"id": "no-guide", "name": "No guide needed", "desc": "Build a pipeline of your own from nothing but a brief.",
     "test": lambda s: "9.3" in s["completed"]},
    {"id": "owner", "name": "Project owner", "desc": "Keep your own project alive when its source changes.",
     "test": lambda s: "9.B" in s["completed"]},
    {"id": "unmasked", "name": "Nobody fools you", "desc": "Write tests that catch all 20 impostors.",
     "test": lambda s: "10.4" in s["completed"]},
    {"id": "released", "name": "Live on the internet", "desc": "Let a robot test and publish your own page.",
     "test": lambda s: "10.6" in s["completed"]},
    {"id": "locksmith", "name": "Locksmith", "desc": "Make a key that opens exactly one door in the cloud.",
     "test": lambda s: "11.3" in s["completed"]},
    {"id": "fair-share", "name": "Fair share", "desc": "Find the Spark worker with a mountain on the table, and help.",
     "test": lambda s: "11.6" in s["completed"]},
    {"id": "good-manners", "name": "Good manners", "desc": "Write a script that waits politely when the other side is busy.",
     "test": lambda s: "12.3" in s["completed"]},
    {"id": "exactly-once", "name": "Not one lost, not one twice", "desc": "Build a consumer that doesn't care if you kill it.",
     "test": lambda s: "12.5" in s["completed"]},
    {"id": "graduate", "name": "Ready for the real thing", "desc": "Finish the whole course.",
     "test": lambda s: "12.B" in s["completed"]},
    {"id": "beat-the-clock", "name": "Beat the clock", "desc": "Solve 10 interview problems in time.",
     "test": lambda s: sum(bool(r.get("in_time")) for r in s["live"]["problems"].values()) >= 10},
    {"id": "offer", "name": "An offer on the table", "desc": "Solve all three problems of a technical screen.",
     "test": lambda s: any(x["right"] == x["total"] for x in s["live"]["screens"])},
    {"id": "architect", "name": "Clear picture", "desc": "Finish two design rounds with 85% or more.",
     "test": lambda s: sum((r.get("best") or 0) >= 85 for r in s["live"]["design"]["done"].values()) >= 2},
    {"id": "storyteller", "name": "Good stories", "desc": "Write six stories that are ready for an interview.",
     "test": lambda s: sum(bool(x.get("paid")) for x in s["live"]["talk"]["stories"].values()) >= 6},
    {"id": "scout", "name": "Market research", "desc": "Read five real job ads with the game.",
     "test": lambda s: s["jobs"]["read"] >= 5},
    {"id": "out-there", "name": "Out there", "desc": "Apply for a real job.",
     "test": lambda s: s["jobs"]["applied"] >= 1},
    {"id": "streak-3", "name": "Warming up", "desc": "Finish your daily review 3 days in a row.",
     "test": lambda s: s["review"]["streak"].get("best", 0) >= 3},
    {"id": "streak-7", "name": "A week of review", "desc": "Finish your daily review 7 days in a row.",
     "test": lambda s: s["review"]["streak"].get("best", 0) >= 7},
    {"id": "sharp-memory", "name": "Sharp memory", "desc": f"Master 20 review cards (box {MASTERED_BOX} or higher).",
     "test": lambda s: sum(1 for c in s["review"]["cards"].values() if c["box"] >= MASTERED_BOX) >= 20},
]


def _unlocked_achievements(s: dict) -> set[str]:
    return {a["id"] for a in ACHIEVEMENTS if a["test"](s)}


# ------------------------------------------------------------------ completing

def _complete(s: dict, m: dict, shown: dict | None = None) -> dict:
    """Mark a mission done and return the reward summary shown in the game.
    `shown` is for a player who took the short way and proved that they know it: what the colleague says to that."""
    from . import plan      # it needs this module, too
    minutes = plan.finished(s, m["id"])
    before_rank = rank_of(xp_total(s))["index"]
    before_ach = _unlocked_achievements(s)
    stars = _stars(s, m)
    s["completed"][m["id"]] = {"stars": stars, "at": dt.datetime.now().isoformat(timespec="seconds"), **({"shown": True} if shown else {})}
    s["coffee"] += m["coffee"]
    if m.get("reward_title") and m["reward_title"] not in s["titles"]:
        s["titles"].append(m["reward_title"])

    after = rank_of(xp_total(s))
    idx = _level_index(m["level"])
    level_cleared = level_done(s, LEVELS[idx])
    nxt = None
    ms = LEVELS[idx]["missions"]
    pos = ms.index(m)
    if pos + 1 < len(ms):
        nxt = ms[pos + 1]["id"]
    elif idx + 1 < len(LEVELS) and LEVELS[idx + 1]["missions"]:
        nxt = LEVELS[idx + 1]["missions"][0]["id"]
    new_ach = [a for a in ACHIEVEMENTS if a["id"] in _unlocked_achievements(s) - before_ach]
    return {
        "mission": m["id"], "title": m["title"], "stars": stars, "xp": m["xp"], "coffee": m["coffee"], "minutes": minutes,
        "rank_up": after["name"] if after["index"] > before_rank else None,
        "level_cleared": LEVELS[idx]["name"] if level_cleared else None,
        "codex": m.get("codex", {}).get("title"),
        "title_earned": m.get("reward_title"),
        "achievements": [{"id": a["id"], "name": a["name"], "desc": a["desc"]} for a in new_ach],
        "debrief": [shown] if shown else [_line(l) for l in m.get("debrief", [])],
        "next": nxt, "shown": bool(shown),
    }


def _run_check(fn, ctx) -> Report:
    try:
        return fn(ctx)
    except Exception as exc:  # noqa: BLE001 - a bug in a check must not crash the game
        traceback.print_exc()
        rep = Report()
        rep.fail("The checker stumbled", f"{exc.__class__.__name__}: {exc}")
        return rep


def _require_open(s: dict, m: dict) -> None:
    if not mission_unlocked(s, m):
        raise GameError("This task is still locked.")
    if m.get("clarify") and m["id"] not in s["clarify"] and m["id"] not in s["completed"]:
        raise GameError("Ask your questions about the request first.")


# ------------------------------------------------------------------ actions

def verify(mid: str) -> dict:
    with LOCK:
        s = load()
        m = _mission(mid)
        _require_open(s, m)
        if m["type"] == "boss":
            return _boss_strike(s, m)
        if "check" not in m:
            raise GameError("This mission has nothing to verify.")
        rep = _run_check(m["check"], {})
        if m.get("questions"):
            answered = s["questions"].get(mid, {}).get("answered", {})
            n = len(m["questions"])
            left = [q["id"] for q in m["questions"] if q["id"] not in answered]
            where = sorted({ASKED[mid][q] for q in left}) if mid in ASKED else []
            rep.check("You answered the questions about your work", not left,
                      f"All {n}" if not left else
                      f"{len(left)} of {n} still open. " + (f"Look at the end of step {' and step '.join(map(str, where))}." if where else
                      "They're in the **Questions** card, just above **Run checks**."))
        reward = None
        if rep.passed and mid not in s["completed"]:
            reward = _complete(s, m)
        elif not rep.passed:
            s["fails"][mid] = s["fails"].get(mid, 0) + 1
        elif s["completed"][mid].get("shown"):
            s["completed"][mid]["built"] = True     # the short way was enough, but now the real files are there, too
        save(s)
        return {"report": rep.to_dict(), "reward": reward}


def watch(mid: str, n: int) -> dict:
    """Example number n in the guide of a task, step by step: what Python does with every line, or the database with every part of a query."""
    m = _mission(mid)
    with LOCK:
        _require_open(load(), m)
    found = examples(m.get("body", ""))
    if not 0 <= n < len(found):
        raise GameError("There's no example with this number.")
    lang, code = found[n]
    return watchsql.watch(code, m.get("sample", "sample")) if lang == "sql" else {"steps": film(code)}


def memory_runs(mid: str) -> dict:
    """The player's last runs on the small server, for the picture in the guide of 2.P."""
    m = _mission(mid)
    if "```memory" not in m.get("body", ""):
        raise GameError("This task has no picture of the memory.")
    with LOCK:
        _require_open(load(), m)
    return {"limit": memory.SERVER, "runs": memory.runs()}


def report_players(mid: str) -> dict:
    """Which players are different in the old report and in the new one, for the picture in the guide of 4.D."""
    m = _mission(mid)
    if "```players" not in m.get("body", ""):
        raise GameError("This task has no picture with players.")
    with LOCK:
        _require_open(load(), m)
    return reports.picture()


def app_visits(mid: str) -> dict:
    """The evening of five players, their visits and the funnel, for the two pictures in the guide of 4.F."""
    m = _mission(mid)
    if "```visits" not in m.get("body", ""):
        raise GameError("This task has no picture with visits.")
    with LOCK:
        _require_open(load(), m)
    return visits.picture()


def day_streaks(mid: str) -> dict:
    """The days on which five players played, and the streaks that the player's files find, for the picture in the guide of 4.S."""
    m = _mission(mid)
    if "```streaks" not in m.get("body", ""):
        raise GameError("This task has no picture with streaks.")
    with LOCK:
        _require_open(load(), m)
    return streaks.picture()


def player_copies(mid: str) -> dict:
    """What each place still says about two players, for the pictures in the guide of 8.F."""
    m = _mission(mid)
    if "```forget" not in m.get("body", ""):
        raise GameError("This task has no picture with copies of the players.")
    with LOCK:
        _require_open(load(), m)
    return forget.picture()


def friend_invites(mid: str) -> dict:
    """Who invited whom and who shares a device, and what the player's files make of it, for the two pictures in the guide of 4.R."""
    m = _mission(mid)
    if "```invites" not in m.get("body", ""):
        raise GameError("This task has no picture with invitations.")
    with LOCK:
        _require_open(load(), m)
    return invites.picture()


def page_experiment(mid: str) -> dict:
    """The two halves of the A/B test, in the first report and in the player's files, for the pictures in the guide of 4.A."""
    m = _mission(mid)
    if "```abtest" not in m.get("body", ""):
        raise GameError("This task has no picture with an A/B test.")
    with LOCK:
        _require_open(load(), m)
    return experiment.picture()


def money_flow(mid: str) -> dict:
    """What's left of the GGR, and how far every game is from its promise, out of the player's files: for the two pictures in the guide of 4.N."""
    m = _mission(mid)
    if "```revenue" not in m.get("body", ""):
        raise GameError("This task has no picture with the money.")
    with LOCK:
        _require_open(load(), m)
    return revenue.picture()


def my_data(mid: str, one: bool = False) -> dict:
    """What's in the player's own database, or one row of it, for the picture in the guides of 1.3 and 1.5."""
    m = _mission(mid)
    if not (view := re.search(r"^```mydata\n(\w+)", m.get("body", ""), re.M)):
        raise GameError("This task has no picture of your database.")
    with LOCK:
        _require_open(load(), m)
    return (mydata.one if one else mydata.picture)(view[1])


def class_family(mid: str) -> dict:
    """The classes in the player's own file, for the family tree in the guide of 2.C."""
    m = _mission(mid)
    if "```family" not in m.get("body", ""):
        raise GameError("This task has no family tree.")
    with LOCK:
        _require_open(load(), m)
    return studios.family()


def script_tables(mid: str) -> dict:
    """What every line of Priya's script and of the player's own one does to the money, for the two pictures in the guide of 2.D. Both scripts really run, on copies."""
    m = _mission(mid)
    if "```frames" not in m.get("body", ""):
        raise GameError("This task has no picture of tables in a script.")
    with LOCK:
        _require_open(load(), m)
    return frames.picture()


def sees(mid: str) -> dict:
    """What the game sees of the player's work, for the steps of an open task (sees.py)."""
    from . import sees as eyes
    m = _mission(mid)
    if mid not in eyes.TASKS:
        raise GameError("The game doesn't look at the steps of this task.")
    with LOCK:
        s = load()
        _require_open(s, m)
    return eyes.look(mid)


def server_plan(mid: str) -> dict:
    """What Terraform would do with the player's own server, for the drawing in the guide of 11.T. It only asks for a plan, on copies of the files."""
    m = _mission(mid)
    if "```blueprint" not in m.get("body", ""):
        raise GameError("This task has no building plan.")
    with LOCK:
        _require_open(load(), m)
    return blueprint.picture()


def team_graph(mid: str) -> dict:
    """The commits in the repository that the player shares with Sam, for the graph in the guide of 3.G."""
    m = _mission(mid)
    if "```team" not in m.get("body", ""):
        raise GameError("This task has no picture of commits.")
    with LOCK:
        _require_open(load(), m)
    return teamwork.picture()


def open_windows(mid: str) -> dict:
    """Who has something open in the player's database, and who waits for whom, for the live picture in the guide of 3.T."""
    m = _mission(mid)
    if "```locks" not in m.get("body", ""):
        raise GameError("This task has no picture of locks.")
    with LOCK:
        _require_open(load(), m)
    return locks.picture()


def table_parts(mid: str) -> dict:
    """The parts of the player's table, and which of them a query opens, for the live picture in the guide of 3.P."""
    m = _mission(mid)
    if "```parts" not in m.get("body", ""):
        raise GameError("This task has no picture of parts.")
    with LOCK:
        _require_open(load(), m)
    return parts.picture()


def table_rules(mid: str) -> dict:
    """The triggers, the log and the stored report in the player's database, for the live pictures in the guide of 3.F."""
    m = _mission(mid)
    if "```rules" not in m.get("body", ""):
        raise GameError("This task has no picture of rules.")
    with LOCK:
        _require_open(load(), m)
    return rules.picture()


def table_map(mid: str, columns: bool = False) -> dict:
    """Who reads what in the player's dbt project, for the live pictures in the guide of 8.L. With columns: what happens if one of them changes."""
    m = _mission(mid)
    if "```lineage" not in m.get("body", ""):
        raise GameError("This task has no map of tables.")
    with LOCK:
        _require_open(load(), m)
    return lineage.columns() if columns else lineage.picture()


def promo_tables(mid: str) -> dict:
    """The player's own tables with their keys, and which accidents they refuse, for the map in the guide of 5.N."""
    m = _mission(mid)
    if "```tables" not in m.get("body", ""):
        raise GameError("This task has no map of tables.")
    with LOCK:
        _require_open(load(), m)
    return promo.picture()


def _own_file(name: str, what: str) -> str:
    """The text of a file that the player has written, for its film."""
    path = ROOT / name
    if not path.is_file():
        raise GameError(f"There's no file {name} yet. Save your {what} there first.")
    if path.stat().st_size > 20_000:
        raise GameError(f"That file is far too long for one {what}.")
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise GameError("The game can't read this file. Save it in VS Code with the encoding UTF-8.") from None


def watch_script(mid: str) -> dict:
    """The player's own Python script, line by line. It really runs, like in the checks. After an error, `why` explains it."""
    m = _mission(mid)
    if "script" not in m:
        raise GameError("The game can't play the script of this task.")
    with LOCK:
        _require_open(load(), m)
    name = m["script"]
    code = _own_file(name, "script")
    if not code.strip():
        raise GameError(f"{name} is empty. Did you save it with Ctrl+S?")
    out = {"python": code, **watchown.film(name)}
    if "end" not in out:
        raise GameError("Your script didn't come to an end, so the game stopped it. Is it waiting for something?")
    if out["end"] == "error":
        rep = Report()
        run = python_task.run_script(name)
        if run.code or run.stopped:         # if chance decides in the script, this run can be a better one
            rep.fail("", python_task.why(run, name))
            out["problem"] = {k: rep.items[0].get(k) for k in ("why", "detail")}
    return out


def watch_file(mid: str) -> dict:
    """The player's own query, from the file of the task, on the small example tables. It's read again every time."""
    m = _mission(mid)
    if not m.get("sql", {}).get("watch"):
        raise GameError("The game can't play the query of this task.")
    with LOCK:
        _require_open(load(), m)
    text = _own_file(m["sql"]["file"], "query")
    sql = text.strip()
    out = {"sql": sql, **watchsql.watch(sql, "sample")}
    for line in out.get("why", {}).get("lines", []):       # the page shows the line numbers of the file
        line["n"] += text[:len(text) - len(text.lstrip())].count("\n")
    return out


def _boss_strike(s: dict, m: dict) -> dict:
    mid = m["id"]
    b = s["boss"].setdefault(mid, {"phase": 0, "hearts": 3})
    phases = m["phases"]
    if b["phase"] >= len(phases) or phases[b["phase"]].get("quiz"):
        raise GameError("This phase is fought with answers, not strikes.")
    phase = phases[b["phase"]]
    rep = _run_check(phase["check"], b)
    hurt = False
    if rep.passed:
        if "mark" in rep.extra:
            b["mark"] = rep.extra["mark"]
        b["phase"] += 1
    else:
        s["fails"][mid] = s["fails"].get(mid, 0) + 1
        if phase.get("costs_heart") and not rep.extra.get("no_harm") and b["hearts"] > 0:
            b["hearts"] -= 1
            hurt = True
    save(s)
    return {"report": rep.to_dict(), "reward": None, "hurt": hurt}


def answer(mid: str, qid: str, choice: int) -> dict:
    with LOCK:
        s = load()
        m = _mission(mid)
        _require_open(s, m)
        q = next((q for q in m.get("quiz", []) if q["id"] == qid), None)
        if not q:
            raise GameError("No such question.")
        if m["type"] == "boss":
            b = s["boss"].setdefault(mid, {"phase": 0, "hearts": 3})
            if not phases_quiz_active(m, b):
                raise GameError("The riddles come after the strikes.")
            prog = b.setdefault("quiz", {"answered": []})
        else:
            prog = s["quiz"].setdefault(mid, {"answered": [], "wrong": 0})
        done_before = mid in s["completed"]
        correct = choice == q["answer"]
        hurt = False
        reward = None
        if correct:
            if qid not in prog["answered"]:
                prog["answered"].append(qid)
            if not done_before and all(x["id"] in prog["answered"] for x in m["quiz"]):
                if m["type"] == "boss":
                    s["boss"][mid]["phase"] = len(m["phases"])
                reward = _complete(s, m)
        elif not done_before:
            if m["type"] == "boss":
                b = s["boss"][mid]
                if b["hearts"] > 0:
                    b["hearts"] -= 1
                    hurt = True
            else:
                prog["wrong"] = prog.get("wrong", 0) + 1
        save(s)
        return {"correct": correct, "explain": q["explain"] if correct else None,
                "answer": q["answer"] if correct else None,
                "nudge": None if correct else q.get("nudge"), "hurt": hurt, "reward": reward}


def phases_quiz_active(m: dict, b: dict) -> bool:
    phases = m["phases"]
    return b["phase"] < len(phases) and bool(phases[b["phase"]].get("quiz"))


def solve_puzzle(mid: str, round_idx: int, answers: dict[str, str]) -> dict:
    with LOCK:
        s = load()
        m = _mission(mid)
        _require_open(s, m)
        if m["type"] != "puzzle":
            raise GameError("Not a puzzle.")
        prog = s["puzzle"].setdefault(mid, {"round": 0, "wrong": 0})
        if round_idx != prog["round"] and mid not in s["completed"]:
            raise GameError("That round isn't the current one.")
        rnd = m["puzzle"][round_idx]
        results = {}
        for item in rnd["items"]:
            ok = answers.get(item["id"]) == item["answer"]
            results[item["id"]] = {"ok": ok, "explain": item["explain"] if ok else None}
        all_ok = all(r["ok"] for r in results.values())
        reward = None
        if mid not in s["completed"]:
            if all_ok:
                prog["round"] += 1
                if prog["round"] >= len(m["puzzle"]):
                    reward = _complete(s, m)
            else:
                prog["wrong"] += 1
        save(s)
        return {"all_ok": all_ok, "results": results, "reward": reward}


def buy_hint(mid: str, index: int) -> dict:
    with LOCK:
        s = load()
        m = _mission(mid)
        _require_open(s, m)
        owned = s["hints"].setdefault(mid, [])
        if index in owned:
            return {"ok": True}
        if index != len(owned) or index >= len(m.get("hints", [])):
            raise GameError("Buy the hints in order.")
        cost = m["hints"][index]["cost"]
        if s["coffee"] < cost:
            raise GameError(f"You need {cost} coffee for this hint, and you have {s['coffee']}. Finish a task to earn more.")
        s["coffee"] -= cost
        owned.append(index)
        save(s)
        return {"ok": True}


# ------------------------------------------------------------------ clarify the request

def clarify(mid: str, picks: list[str]) -> dict:
    """Before some tasks, a colleague's request is vague. The player picks which questions to ask."""
    with LOCK:
        s = load()
        m = _mission(mid)
        if not mission_unlocked(s, m):
            raise GameError("This task is still locked.")
        c = m.get("clarify")
        if not c:
            raise GameError("This task has no questions to ask.")
        if mid in s["clarify"] or mid in s["completed"]:
            raise GameError("You already asked your questions.")
        ids = {o["id"] for o in c["options"]}
        if len(set(picks)) != c["pick"] or not set(picks) <= ids:
            raise GameError(f"Choose exactly {c['pick']} questions.")
        bad = sum(1 for o in c["options"] if o["id"] in picks and not o["good"])
        s["clarify"][mid] = {"picked": list(picks), "bad": bad}
        save(s)
        return {"bad": bad}


def _clarify_public(s: dict, m: dict) -> dict:
    c = m["clarify"]
    state = s["clarify"].get(m["id"])
    done = state is not None or m["id"] in s["completed"]
    out = {"intro": c["intro"], "npc": c["npc"], "pick": c["pick"], "done": done,
           "options": [{"id": o["id"], "text": o["text"]} for o in c["options"]]}
    if done:
        picked = set(state["picked"]) if state else {o["id"] for o in c["options"] if o["good"]}
        out["answers"] = [{"id": o["id"], "text": o["text"], "good": o["good"], "asked": o["id"] in picked,
                           "reply": _line(o["reply"])} for o in c["options"] if o["id"] in picked or o["good"]]
        out["bad"] = state["bad"] if state else 0
    return out


# ------------------------------------------------------------------ questions about your own work
# Some tasks end with questions in the game instead of a notes file. A question is one of:
#   choice: pick one option ("answer" is its index)
#   multi:  tick every right option ("answer" is a list of indexes)
#   number: type a number. "answer" is fixed, or "answer_fn" reads it from the player's own files.
#           "tolerance" is relative (0.15 = within 15%); without it the number must be exact.
# Wrong answers cost nothing: the player reads why, and tries again.

def _parse_number(value) -> float | None:
    t = str(value).strip().replace("\u00a0", "").replace("\u202f", "").replace(" ", "").replace("_", "")
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", t):
        t = t.replace(",", "")      # 3,177 is three thousand
    else:
        t = t.replace(",", ".")     # 4,2 is four point two
    m = re.search(r"-?\d+(?:\.\d+)?", t)
    return float(m.group()) if m else None


def _question_result(q: dict, value) -> tuple[bool, str | None]:
    """(correct, why it's wrong). The why is only given when it helps without giving the answer away."""
    kind = q.get("kind", "choice")
    if kind == "multi":
        try:
            picked = {int(v) for v in value}
        except (TypeError, ValueError) as exc:
            raise GameError("Tick your answers first.") from exc
        if not picked:
            raise GameError("Tick your answers first.")
        want = set(q["answer"])
        if picked == want:
            return True, None
        missing, extra = len(want - picked), len(picked - want)
        parts = []
        if missing:
            parts.append(f"{missing} right answer{'s are' if missing > 1 else ' is'} not ticked yet")
        if extra:
            parts.append(f"{extra} of your ticks {'are' if extra > 1 else 'is'} wrong")
        return False, "Not yet: " + " and ".join(parts) + "."
    if kind == "number":
        got = _parse_number(value)
        if got is None:
            raise GameError("Type a number.")
        if "answer_fn" in q:
            try:
                want = float(q["answer_fn"]())
            except NotReady as exc:
                raise GameError(str(exc)) from exc
        else:
            want = float(q["answer"])
        ok = abs(got - want) <= max(q.get("tolerance", 0) * abs(want), 1e-9)
        return ok, None
    try:
        choice = int(value)
    except (TypeError, ValueError) as exc:
        raise GameError("Choose an answer.") from exc
    return choice == q["answer"], None


def answer_question(mid: str, qid: str, value) -> dict:
    with LOCK:
        s = load()
        m = _mission(mid)
        _require_open(s, m)
        q = next((q for q in m.get("questions", []) if q["id"] == qid), None)
        if not q:
            raise GameError("No such question.")
        ok, why = _question_result(q, value)
        prog = s["questions"].setdefault(mid, {"answered": {}, "wrong": 0})
        if ok:
            prog["answered"][qid] = value
        else:
            prog["wrong"] = prog.get("wrong", 0) + 1
        save(s)
        left = sum(1 for x in m["questions"] if x["id"] not in prog["answered"])
        return {"correct": ok, "why": why, "nudge": None if ok else q.get("nudge"),
                "explain": q["explain"] if ok else None, "left": left}


def _public_question(q: dict, given) -> dict:
    kind = q.get("kind", "choice")
    out = {"id": q["id"], "q": q["q"], "kind": kind}
    for k in ("shows", "options", "unit", "placeholder"):
        if k in q:
            out[k] = q[k]
    if given is not None:
        out["given"] = given
        out["explain"] = q["explain"]
        if kind != "number":
            out["answer"] = q["answer"]
    return out


# ------------------------------------------------------------------ daily review

def _today() -> dt.date:
    return dt.date.today()


def _all_cards() -> dict[str, dict]:
    """Every review card in the game: "mission:card" -> card (with its mission id)."""
    return {f"{m['id']}:{c['id']}": {**c, "mission": m["id"]}
            for lvl in LEVELS for m in lvl["missions"] for c in m.get("review", [])}


CARDS = _all_cards()


def _sync_cards(s: dict) -> None:
    """Unlock the cards of finished tasks. New cards are due today."""
    have = s["review"]["cards"]
    today = _today().isoformat()
    for cid, c in CARDS.items():
        if c["mission"] in s["completed"] and cid not in have:
            have[cid] = {"box": 0, "due": today, "right": 0, "wrong": 0}


def _roll_day(s: dict) -> dict:
    t = s["review"]["today"]
    today = _today().isoformat()
    if t.get("date") != today:
        # Remember the streak as it was before today's answers move any due dates.
        t.update({"date": today, "right": 0, "wrong": 0, "rewarded": False, "streak_start": list(_streak_state(s))})
    return t


def _queue(s: dict) -> list[str]:
    """Today's cards: due ones, oldest first, in a fixed daily shuffle, up to REVIEW_PER_DAY a day."""
    today = _today().isoformat()
    t = s["review"]["today"]
    answered = (t["right"] + t["wrong"]) if t.get("date") == today else 0
    due = [cid for cid, c in s["review"]["cards"].items() if c["due"] <= today and cid in CARDS]
    # Cards you've seen before (especially ones you missed) come first; brand-new cards fill the rest of the day.
    due.sort(key=lambda cid: (s["review"]["cards"][cid]["box"] == 0, s["review"]["cards"][cid]["due"],
                              hashlib.md5(f"{today}{cid}".encode()).hexdigest()))
    return due[:max(0, REVIEW_PER_DAY - answered)]


def _streak_state(s: dict) -> tuple[int, int]:
    """(current streak, freezes it needs). The streak survives days with nothing to review. Days you skipped
    while cards were due break it, unless you have a streak freeze for each of those days."""
    st = s["review"]["streak"]
    if not st.get("last"):
        return 0, 0
    last = dt.date.fromisoformat(st["last"])
    yesterday = _today() - dt.timedelta(days=1)
    if last >= yesterday:
        return st["days"], 0
    due_days = {dt.date.fromisoformat(c["due"]) for c in s["review"]["cards"].values()}
    first_missed = min((d for d in due_days if last < d <= yesterday), default=None)
    if first_missed is None:
        return st["days"], 0
    missed = (yesterday - first_missed).days + 1
    return (st["days"], missed) if missed <= st.get("freezes", 0) else (0, 0)


def _streak_now(s: dict) -> int:
    return _streak_state(s)[0]


def buy_freeze() -> dict:
    with LOCK:
        s = load()
        st = s["review"]["streak"]
        if st.get("freezes", 0) >= MAX_FREEZES:
            raise GameError(f"You can hold at most {MAX_FREEZES} streak freezes.")
        if s["coffee"] < FREEZE_COST:
            raise GameError(f"A streak freeze costs {FREEZE_COST} coffee, and you have {s['coffee']}.")
        s["coffee"] -= FREEZE_COST
        st["freezes"] = st.get("freezes", 0) + 1
        save(s)
        return {"freezes": st["freezes"]}


def review_answer(cid: str, choice: int) -> dict:
    with LOCK:
        s = load()
        _sync_cards(s)
        t = _roll_day(s)
        if cid not in _queue(s):
            raise GameError("That card isn't due today.")
        card, state = CARDS[cid], s["review"]["cards"][cid]
        streak_before, freezes_needed = t.get("streak_start") or _streak_state(s)
        before_rank = rank_of(xp_total(s))["index"]
        before_ach = _unlocked_achievements(s)
        today = _today()
        correct = choice == card["answer"]
        if correct:
            state["box"] = min(max(state["box"] + 1, 2), 5)  # box 1 (tomorrow) is only for wrong answers
            state["right"] += 1
            t["right"] += 1
            s["review"]["xp"] += REVIEW_XP
        else:
            state["box"] = 1
            state["wrong"] += 1
            t["wrong"] += 1
        state["due"] = (today + dt.timedelta(days=REVIEW_DAYS[state["box"]])).isoformat()

        session = None
        if not _queue(s) and not t["rewarded"]:
            st = s["review"]["streak"]
            used = 0
            if st.get("last") != today.isoformat():
                if streak_before > 0:
                    st["days"] = streak_before + 1
                    used = freezes_needed
                    st["freezes"] = st.get("freezes", 0) - used
                else:
                    st["days"] = 1
                st["last"] = today.isoformat()
                st["best"] = max(st.get("best", 0), st["days"])
            coffee = 1 + (1 if t["wrong"] == 0 else 0)
            s["coffee"] += coffee
            t["rewarded"] = True
            session = {"right": t["right"], "wrong": t["wrong"], "coffee": coffee, "streak": st["days"],
                       "xp": t["right"] * REVIEW_XP, "freezes_used": used}
        after = rank_of(xp_total(s))
        new_ach = [a for a in ACHIEVEMENTS if a["id"] in _unlocked_achievements(s) - before_ach]
        save(s)
        return {"correct": correct, "answer": card["answer"], "explain": card["explain"], "box": state["box"],
                "next_days": REVIEW_DAYS[state["box"]], "xp": REVIEW_XP if correct else 0, "session": session,
                "rank_up": after["name"] if after["index"] > before_rank else None,
                "achievements": [{"id": a["id"], "name": a["name"], "desc": a["desc"]} for a in new_ach]}


def _shown_streak(s: dict) -> int:
    st, t = s["review"]["streak"], s["review"]["today"]
    if st.get("last") == _today().isoformat():
        return st["days"]
    if t.get("date") == _today().isoformat() and t.get("streak_start"):
        return t["streak_start"][0]
    return _streak_now(s)


def _review_payload(s: dict) -> dict:
    _sync_cards(s)
    t = s["review"]["today"]
    today = _today().isoformat()
    cards = s["review"]["cards"]
    queue = _queue(s)
    interview = [cid for cid, c in CARDS.items() if c.get("interview")]
    upcoming = sorted(c["due"] for c in cards.values() if c["due"] > today)
    return {
        "queue": [{"id": cid, "q": CARDS[cid]["q"], "options": CARDS[cid]["options"], "box": cards[cid]["box"],
                   "interview": bool(CARDS[cid].get("interview")), "mission": CARDS[cid]["mission"],
                   "mission_title": MISSIONS[CARDS[cid]["mission"]]["title"]} for cid in queue],
        "done_today": t.get("date") == today and t.get("rewarded", False),
        "today": {"right": t["right"], "wrong": t["wrong"]} if t.get("date") == today else {"right": 0, "wrong": 0},
        "streak": _shown_streak(s), "best": s["review"]["streak"].get("best", 0),
        "freezes": s["review"]["streak"].get("freezes", 0), "freeze_cost": FREEZE_COST, "max_freezes": MAX_FREEZES,
        "unlocked": len(cards), "total": len(CARDS),
        "mastered": sum(1 for c in cards.values() if c["box"] >= MASTERED_BOX),
        "boxes": [sum(1 for c in cards.values() if c["box"] == b) for b in range(6)],
        "interview_total": len(interview),
        "interview_ready": sum(1 for cid in interview if cards.get(cid, {}).get("box", 0) >= 3),
        "next_due": upcoming[0] if upcoming else None,
        "per_day": REVIEW_PER_DAY, "xp_per_card": REVIEW_XP,
    }


# ------------------------------------------------------------------ daily on-call challenge

ONCALL_BY_ID = {c["id"]: c for c in ONCALL}


def _oncall_day(s: dict) -> dict:
    """Each day, offer up to three unlocked, unsolved challenges, easiest to hardest. Pick one, one try."""
    o = s["oncall"]
    today = _today().isoformat()
    if o.get("date") != today:
        pool = [c for c in ONCALL if c["after"] in s["completed"] and c["id"] not in o["solved"]]
        pool.sort(key=lambda c: hashlib.md5(f"{today}{c['id']}".encode()).hexdigest())
        offer: list[dict] = []
        for d in (1, 2, 3):  # one of each difficulty when possible
            pick = next((c for c in pool if c["difficulty"] == d and c not in offer), None)
            if pick:
                offer.append(pick)
        offer += [c for c in pool if c not in offer][:3 - len(offer)]
        o.update({"date": today, "offered": [c["id"] for c in sorted(offer, key=lambda c: c["difficulty"])],
                  "picked": None, "result": None})
    return o


def oncall_pick(cid: str) -> dict:
    with LOCK:
        s = load()
        o = _oncall_day(s)
        if o["picked"]:
            raise GameError("You already took today's alert. Come back tomorrow.")
        if cid not in o["offered"]:
            raise GameError("That alert isn't on today's list.")
        o["picked"] = cid
        save(s)
        return {"ok": True}


def oncall_answer(cid: str, choice: int | None) -> dict:
    with LOCK:
        s = load()
        o = _oncall_day(s)
        if o["picked"] != cid or o["result"] is not None or choice is None:
            raise GameError("Pick today's alert first. You get one answer.")
        c = ONCALL_BY_ID[cid]
        before_rank = rank_of(xp_total(s))["index"]
        correct = choice == c["answer"]
        xp = ONCALL_XP[c["difficulty"]] if correct else 0
        coffee = 1 if correct else 0
        if correct:
            o["solved"].append(cid)
            o["xp"] = o.get("xp", 0) + xp
            s["coffee"] += coffee
        o["result"] = {"correct": correct, "choice": choice, "answer": c["answer"], "xp": xp, "coffee": coffee}
        after = rank_of(xp_total(s))
        save(s)
        return {**o["result"], "explain": c["explain"],
                "rank_up": after["name"] if after["index"] > before_rank else None}


def _oncall_payload(s: dict) -> dict:
    o = _oncall_day(s)
    unlocked = [c for c in ONCALL if c["after"] in s["completed"]]

    def brief(c):
        return {"id": c["id"], "title": c["title"], "npc": c["npc"], "difficulty": c["difficulty"],
                "xp": ONCALL_XP[c["difficulty"]]}

    picked = None
    if o["picked"]:
        c = ONCALL_BY_ID[o["picked"]]
        picked = {**brief(c), "text": c["text"], "options": c["options"]}
        if o["result"]:
            picked["result"] = {**o["result"], "explain": c["explain"]}
    return {"offered": [brief(ONCALL_BY_ID[i]) for i in o["offered"]], "picked": picked,
            "solved": len([i for i in o["solved"] if i in ONCALL_BY_ID]), "unlocked": len(unlocked), "total": len(ONCALL),
            "done_today": bool(o["result"])}


# ------------------------------------------------------------------ mock interview

def interview_start() -> dict:
    """Six questions from cards you've unlocked, interview questions first. Answers don't change your review boxes."""
    with LOCK:
        s = load()
        _sync_cards(s)
        have = [cid for cid in s["review"]["cards"] if cid in CARDS]
        if len(have) < 4:
            raise GameError("Finish a few more tasks first. An interview needs at least 4 unlocked review cards.")
        seed = hashlib.md5(f"{dt.datetime.now().isoformat()}".encode()).hexdigest()
        order = sorted(have, key=lambda cid: (not CARDS[cid].get("interview"), hashlib.md5(f"{seed}{cid}".encode()).hexdigest()))
        picked = order[:INTERVIEW_SIZE]
        s["interview"]["session"] = {"cards": picked, "answered": [], "right": 0}
        save(s)
        return {"seconds": INTERVIEW_SECONDS,
                "questions": [{"id": cid, "q": CARDS[cid]["q"], "options": CARDS[cid]["options"],
                               "interview": bool(CARDS[cid].get("interview"))} for cid in picked]}


def interview_answer(cid: str, choice: int) -> dict:
    """choice = -1 means time ran out."""
    with LOCK:
        s = load()
        sess = s["interview"].get("session")
        if not sess or cid not in sess["cards"] or cid in sess["answered"]:
            raise GameError("That question isn't part of this interview.")
        correct = choice == CARDS[cid]["answer"]
        sess["answered"].append(cid)
        sess["right"] += int(correct)
        save(s)
        return {"correct": correct, "answer": CARDS[cid]["answer"], "explain": CARDS[cid]["explain"]}


def interview_finish() -> dict:
    with LOCK:
        s = load()
        iv = s["interview"]
        sess = iv.pop("session", None)
        if not sess:
            raise GameError("No interview is running.")
        right, total = sess["right"], len(sess["cards"])
        today = _today().isoformat()
        coffee = 1 if right / total >= 0.7 and iv.get("last_date") != today else 0
        s["coffee"] += coffee
        new_best = right / total > (iv["best"] / iv["best_total"] if iv.get("best_total") else -1)
        if new_best:
            iv["best"], iv["best_total"] = right, total
        iv["runs"] += 1
        iv["last_date"] = today
        save(s)
        verdict = ("Offer! 🎉 You explained every idea clearly." if right == total else
                   "Strong interview. They'd invite you to the next round." if right / total >= 0.7 else
                   "Not yet. Review the ideas you missed and try again.")
        return {"right": right, "total": total, "coffee": coffee, "new_best": new_best, "verdict": verdict}


# ------------------------------------------------------------------ portfolio

def built(s: dict, mid: str) -> bool:
    """Done in the player's own project. A task that they only showed they know leaves no files, so it's not for the portfolio."""
    c = s["completed"].get(mid)
    return bool(c) and (not c.get("shown") or bool(c.get("built")))


def _portfolio_md(s: dict) -> str:
    xp = xp_total(s)
    lines = [
        "# My data engineering portfolio", "",
        "Everything here was built on my own computer with real tools, "
        "while working through **Data Shift**, a hands-on data engineering course set in a fictional online gaming company, Playline. "
        "Each task below was checked automatically against my real files and database.", "",
        f"- **Level reached:** {rank_of(xp)['name']} ({xp} XP)",
        f"- **Tasks done:** {len(s['completed'])} of {len(MISSIONS)}", "",
    ]
    for lvl in LEVELS:
        done = [m for m in lvl["missions"] if built(s, m["id"]) and PORTFOLIO.get(m["id"])]
        if not done:
            continue
        lines += [f"## {lvl['name']}", "", f"*{lvl['topic']}*", ""]
        if lvl["id"] == 10:
            from .checks.level10 import addresses
            lines += [f"**{name}:** <{url}>  " for name, url in addresses("10.6" in s["completed"])] + [""]
        for m in done:
            p = PORTFOLIO[m["id"]]
            files = [f for f in p.get("files", []) if (ROOT / f).exists()]
            links = ", ".join(f"[`{f}`]({f})" for f in files)
            lines.append(f"- **{p['title']}.** {p['text']}" + (f" Code: {links}." if links else ""))
        lines.append("")
    learned = [m["codex"]["title"] for lvl in LEVELS for m in lvl["missions"] if m.get("codex") and m["id"] in s["completed"]]
    if learned:
        lines += ["## Ideas I can explain", "", ", ".join(learned) + ".", ""]
    done = s["completed"]
    tools = ["Python", "Git", "VS Code"]
    if "1.2" in done:
        tools += ["PostgreSQL", "DBeaver"] + (["Docker Compose"] if (ROOT / "docker-compose.yml").exists() else [])
    if "1.7" in done:
        tools.append("SQL (joins, CTEs)")
    if "1.8" in done:
        tools.append("SQL window functions")
    if "2.2" in done:
        tools += ["DuckDB", "Parquet", "pyarrow"]
    if "2.6" in done:
        tools.append("JSON Lines")
    if "3.3" in done:
        tools.append("incremental loads (watermarks, MERGE)")
    if "5.2" in done:
        tools.append("dbt (models, tests, seeds)")
    if "6.2" in done:
        tools += ["Apache Airflow", "Docker"]
    if "7.2" in done:
        tools.append("data quality checks")
    if "8.2" in done:
        tools.append("PostgreSQL roles and access rights")
    if "9.4" in done:
        tools.append("fault injection")
    if "10.4" in done:
        tools.append("pytest")
    if "10.5" in done:
        tools.append("GitHub Actions (CI" + ("/CD)" if "10.6" in done else ")"))
    if "11.2" in done:
        tools.append("S3-compatible storage (boto3)")
    if "11.3" in done:
        tools.append("IAM policies")
    if "11.5" in done:
        tools.append("Apache Spark (PySpark, Spark SQL" + (", Structured Streaming)" if "12.6" in done else ")"))
    if "12.2" in done:
        tools.append("REST APIs (requests)")
    if "12.4" in done:
        tools.append("Apache Kafka")
    lines += ["## Tools", "", " · ".join(tools), "",
              f"*Written by Data Shift on {_today().isoformat()}. Run it again after new tasks to update this page.*", ""]
    return "\n".join(lines)


def write_portfolio() -> dict:
    with LOCK:
        s = load()
        if not any(PORTFOLIO.get(mid) and built(s, mid) for mid in s["completed"]):
            raise GameError("Finish a Build or SQL task first. Then there's something to show.")
        text = _portfolio_md(s)
        (ROOT / "PORTFOLIO.md").write_text(text, encoding="utf-8")
        return {"path": "PORTFOLIO.md", "text": text}


# ------------------------------------------------------------------ live company numbers

def company_stats() -> dict:
    """Playline's numbers, read from the player's own database: the dashboard on the roadmap.
    Read-only, like every check. If a table doesn't exist yet, that number is simply missing."""
    from .checks.base import DatabaseError, connect, rows
    out: dict = {"online": False}
    try:
        conn = connect()  # answers at once when nothing is listening
    except DatabaseError:
        return out
    out["online"] = True
    queries = {
        "players": "SELECT count(*) FROM players",
        "bets": "SELECT count(*) FROM bets",
        "margin": """SELECT 100 * (sum(stake) - sum(payout)) / nullif(sum(stake), 0) FROM bets WHERE status IN ('won', 'lost')""",
        "games": "SELECT count(*) FROM games",
    }
    with conn:
        for key, sql in queries.items():
            try:
                v = rows(conn, sql)[0][0]
                out[key] = round(float(v), 2) if v is not None else None
            except Exception:  # noqa: BLE001 - the table may not exist yet
                out[key] = None
        try:
            # The last 30 calendar days in UTC, up to the newest bet. A day without bets is a day with 0, not a missing day.
            out["days"] = [{"day": day, "ggr": round(float(ggr), 2), "bets": n} for day, ggr, n in rows(conn, """
                WITH daily AS (
                    SELECT (placed_at AT TIME ZONE 'UTC')::date AS day, count(*) AS bets,
                           sum(stake - payout) FILTER (WHERE status IN ('won', 'lost')) AS ggr
                    FROM bets WHERE placed_at > (SELECT max(placed_at) FROM bets) - interval '32 days' GROUP BY 1)
                SELECT (last_day - n)::text, coalesce(daily.ggr, 0), coalesce(daily.bets, 0)
                FROM (SELECT max(day) AS last_day FROM daily) AS newest CROSS JOIN generate_series(0, 29) AS n
                LEFT JOIN daily ON daily.day = last_day - n
                WHERE last_day IS NOT NULL ORDER BY n DESC""")]
        except Exception:  # noqa: BLE001 - no table bets yet
            out["days"] = []
    out["ggr_30d"] = round(sum(d["ggr"] for d in out["days"]), 2) if out["days"] else None   # the same days as the chart
    lake = ROOT / "data" / "lake"
    out["lake_mb"] = round(sum(p.stat().st_size for p in lake.rglob("*") if p.is_file()) / 1e6, 1) if lake.is_dir() else None
    return out


# ------------------------------------------------------------------ what the browser sees

def _line(l) -> dict:
    npc, text = l
    return {"npc": npc, "text": text}


def _public_mission(s: dict, m: dict, speed: float | None = None) -> dict:
    from . import plan, ready, sees as eyes, shortcut
    mid = m["id"]
    done = mid in s["completed"]
    owned = s["hints"].get(mid, [])
    out = {
        "id": mid, "type": m["type"], "title": m["title"], "skill": m["skill"], "xp": m["xp"], "coffee": m["coffee"],
        "level": m["level"],
        "status": "done" if done else ("open" if mission_unlocked(s, m) else "locked"),
        "stars": s["completed"].get(mid, {}).get("stars", 0),
        "story": [_line(l) for l in m.get("story", [])],
        "debrief": [_line(l) for l in m.get("debrief", [])],
        "body": m.get("body", ""),
        "objectives": m.get("objectives", []),
        "hints": [{"cost": h["cost"], "text": h["text"] if i in owned else None} for i, h in enumerate(m.get("hints", []))],
        "codex": m.get("codex", {}).get("title"),
        "fails": s["fails"].get(mid, 0),
        "time": plan.of_task(s, m, speed),
        "needs": ready.OF[mid],
        "sees": mid in eyes.TASKS,
    }
    short = shortcut.public(s, m)
    if short:
        out["short"] = short
        if short["shown"]:
            out["debrief"] = [short["thanks"]]
    if "sql" in m:
        out["sql"] = m["sql"]
    if "script" in m:
        out["script"] = m["script"]
    if m.get("clarify"):
        out["clarify"] = _clarify_public(s, m)
    if m.get("questions"):
        given = s["questions"].get(mid, {}).get("answered", {})
        out["questions"] = [_public_question(q, given.get(q["id"])) | {"step": ASKED.get(mid, {}).get(q["id"])} for q in m["questions"]]
    if "quiz" in m:
        if m["type"] == "boss":
            answered = s["boss"].get(mid, {}).get("quiz", {}).get("answered", [])
        else:
            answered = s["quiz"].get(mid, {}).get("answered", [])
        out["quiz"] = [{"id": q["id"], "q": q["q"], "options": q["options"],
                        **({"answer": q["answer"], "explain": q["explain"]} if q["id"] in answered or done else {})}
                       for q in m["quiz"]]
        out["quiz_wrong"] = s["quiz"].get(mid, {}).get("wrong", 0)
    if "puzzle" in m:
        prog = s["puzzle"].get(mid, {"round": 0, "wrong": 0})
        cur = len(m["puzzle"]) if done else prog["round"]
        out["puzzle"] = [{"title": r["title"], "categories": r["categories"], "solved": i < cur,
                          "items": [{"id": it["id"], "text": it["text"],
                                     **({"answer": it["answer"], "explain": it["explain"]} if i < cur else {})}
                                    for it in r["items"]]}
                         for i, r in enumerate(m["puzzle"])]
        out["puzzle_round"] = cur
    if m["type"] == "boss":
        b = s["boss"].get(mid, {"phase": 0, "hearts": 3})
        mark = b.get("mark") if isinstance(b.get("mark"), dict) else {}

        def fill(text: str) -> str:
            # Some steps depend on the player's own data, e.g. which month to backfill.
            for k in ("month", "start", "end"):
                text = text.replace("{{" + k + "}}", str(mark.get(k, "(shown after step 1)")))
            return text

        out["boss"] = {"phase": len(m["phases"]) if done else b["phase"], "hearts": b["hearts"],
                       "phases": [{"title": p["title"], "text": fill(p["text"]), "quiz": bool(p.get("quiz")),
                                   "costs_heart": bool(p.get("costs_heart"))} for p in m["phases"]]}
    return out


def payload() -> dict:
    from . import back, jobs, live, plan, rounds      # they need this module, too
    with LOCK:
        s = load()
    recap = back.state(s)       # first, because the review and the alerts below move on to the new day
    speed = plan.pace(s)
    xp = xp_total(s)
    skills = {k: 0 for k in SKILLS}
    for mid in s["completed"]:
        if mid in MISSIONS:
            skills[MISSIONS[mid]["skill"]] += MISSIONS[mid]["xp"]
    unlocked = _unlocked_achievements(s)
    levels = []
    for i, lvl in enumerate(LEVELS):
        levels.append({
            "id": lvl["id"], "name": lvl["name"], "topic": lvl["topic"], "book": lvl.get("book", ""),
            "blurb": lvl["blurb"], "stage": lvl.get("stage", ""), "sealed": bool(lvl.get("sealed")),
            "unlocked": level_unlocked(s, i), "done": level_done(s, lvl),
            "missions": [_public_mission(s, m, speed) for m in lvl["missions"]],
        })
    codex = [{"title": m["codex"]["title"], "mission": m["id"], "mission_title": m["title"],
              "text": m["codex"]["text"] if m["id"] in s["completed"] else None}
             for lvl in LEVELS for m in lvl["missions"] if m.get("codex")]
    return {
        "company": COMPANY,
        "npcs": NPCS,
        "levels": levels,
        "codex": codex,
        "review": _review_payload(s),
        "oncall": _oncall_payload(s),
        "interview": {k: s["interview"].get(k) for k in ("best", "best_total", "runs")},
        "live": {**live.summary(s), **rounds.summary(s)},
        "jobs": jobs.summary(s),
        "plan": plan.summary(s),
        "back": recap,
        "portfolio_exists": (ROOT / "PORTFOLIO.md").exists(),
        "backup": _backup_info(),
        "player": {
            "xp": xp, "coffee": s["coffee"], "rank": rank_of(xp), "ranks": [{"xp": x, "name": n} for x, n in RANKS],
            "stars": sum(c["stars"] for c in s["completed"].values()),
            "max_stars": 3 * len(MISSIONS),
            "missions_done": len(s["completed"]), "missions_total": len(MISSIONS),
            "skills": skills, "titles": s["titles"],
            "achievements": [{"id": a["id"], "name": a["name"], "desc": a["desc"], "on": a["id"] in unlocked}
                             for a in ACHIEVEMENTS],
        },
    }
