"""The interview practice: one problem against the clock, or a whole technical screen at one company.

Everything is open from the start: somebody with an interview tomorrow doesn't have to finish the course first.
The clock runs on the server, so it goes on when the page is loaded again. The code itself stays in the browser until the player
runs or hands in something. The problems are in content/interview.py, and checks/livecode.py runs the answers.
"""
from __future__ import annotations

import datetime as dt
import random
import time

from . import game, watchsql
from .checks import livecode
from .content import MISSIONS
from .content.interview import COMPANIES, COMPANY_BY_ID, PROBLEM, PROBLEMS, STEPS
from .game import LOCK, GameError, load, save

XP = {1: 10, 2: 20, 3: 35}         # for the first time that a problem is solved, by level
REPEAT_XP = 5                      # for solving it again in time, on the day when it's due
SLOW_DAYS = 3                      # solved, but not in time: try again after this many days
IN_TIME_DAYS = (7, 21)             # solved in time: again after a week, then after three weeks, and then it's done
FORGET = 3 * 60 * 60               # seconds. A clock that somebody forgot yesterday doesn't count anymore
GRACE = 15                         # seconds after the end of a screen, for an answer that's on its way
MOST_CODE = 20_000                 # characters


# ---------------------------------------------------------------- small helpers

def _record(s: dict, pid: str) -> dict:
    return s["live"]["problems"].setdefault(pid, {"solved": 0, "best": None, "in_time": False, "due": None, "step": 0,
                                                  "seen": None, "answer": None, "screens": 0})


def _problem(pid: str) -> dict:
    if pid not in PROBLEM:
        raise GameError("There's no such problem.")
    return PROBLEM[pid]


def _running(s: dict) -> dict | None:
    """The practice problem whose clock is running, or nothing."""
    c = s["live"]["current"]
    return c if c and c["id"] in PROBLEM and 0 <= time.time() - c["started"] < FORGET else None


def _screen(s: dict) -> dict | None:
    c = s["live"]["screen"]
    return c if c and c["company"] in COMPANY_BY_ID and all(p in PROBLEM for p in c["problems"]) else None


def _open(s: dict, pid: str) -> dict:
    """Where this problem is open now: in the running practice, or in the screen. Both remember the questions and the tries."""
    c = _running(s)
    if c and c["id"] == pid:
        return c
    c = _screen(s)
    if c and pid in c["problems"]:
        return c
    raise GameError("The clock isn't running for this problem. Start it first.")


def _in(days: int) -> str:
    return (game._today() + dt.timedelta(days=days)).isoformat()


def _code(code: str) -> str:
    if len(code) > MOST_CODE:
        raise GameError("That's far too long for an answer.")
    return code


def _company(cid: str) -> dict:
    c = COMPANY_BY_ID[cid]
    return {k: c[k] for k in ("id", "name", "what", "who", "person", "role", "hello")}


def _due(s: dict) -> list[str]:
    today = game._today().isoformat()
    late = [(r["due"], pid) for pid, r in s["live"]["problems"].items() if pid in PROBLEM and r["due"] and r["due"] <= today]
    return [pid for _, pid in sorted(late)]


# ---------------------------------------------------------------- what the page shows

def _brief(s: dict, p: dict) -> dict:
    r = s["live"]["problems"].get(p["id"], {})
    done = bool(r.get("solved") or r.get("seen"))
    return {"id": p["id"], "kind": p["kind"], "company": p["company"], "title": p["title"], "minutes": p["minutes"], "level": p["level"],
            "xp": XP[p["level"]], "solved": r.get("solved", 0), "seen": bool(r.get("seen")), "best": r.get("best"), "in_time": r.get("in_time", False),
            "due": r.get("due"), "pattern": p["pattern"] if done else None}      # the pattern says half of the answer


def _next(s: dict) -> dict | None:
    """What to practise now: what's due, then what the course has taught already, then the easy ones."""
    due = _due(s)
    if due:
        return {"id": due[0], "why": "due"}
    fresh = [p for p in PROBLEMS if not s["live"]["problems"].get(p["id"], {}).get("solved")]
    if not fresh:
        return None
    p = min(fresh, key=lambda p: (p["task"] not in s["completed"], p["level"], p["minutes"]))
    return {"id": p["id"], "why": "ready" if p["task"] in s["completed"] else "new"}


def _screen_public(s: dict) -> dict | None:
    c = _screen(s)
    if not c:
        return None
    return {"company": _company(c["company"]), "seconds": c["seconds"], "left": round(c["started"] + c["seconds"] - time.time(), 1),
            "problems": [{**_sheet(PROBLEM[pid]), "passed": pid in c["passed"], "tries": c["tries"].get(pid, 0),
                          "asks": _asks(PROBLEM[pid], c["asked"].get(pid, []))} for pid in c["problems"]]}


def overview() -> dict:
    with LOCK:
        s = load()
    c = _running(s)
    lists = {kind: [s["live"]["problems"].get(p["id"], {}) for p in PROBLEMS if p["kind"] == kind] for kind in ("sql", "python")}
    return {
        "problems": [_brief(s, p) for p in PROBLEMS],
        "companies": [_company(c["id"]) for c in COMPANIES],
        "next": _next(s), "due": _due(s),
        "current": {"id": c["id"], "seconds": round(time.time() - c["started"], 1)} if c else None,
        "screen": _screen_public(s),
        "screens": s["live"]["screens"][-8:][::-1],
        "totals": {k: {"solved": sum(bool(r.get("solved")) for r in rs), "in_time": sum(bool(r.get("in_time")) for r in rs), "total": len(rs)} for k, rs in lists.items()},
        "steps": [{"title": t, "text": x} for t, x in STEPS],
    }


def summary(s: dict) -> dict:
    """The few numbers that other pages need."""
    records = [(PROBLEM[pid], r) for pid, r in s["live"]["problems"].items() if pid in PROBLEM]
    return {"due": len(_due(s)), "total": len(PROBLEMS), "solved": sum(bool(r["solved"]) for _, r in records),
            "in_time": sum(bool(r["in_time"]) for _, r in records), "offers": sum(x["right"] == x["total"] for x in s["live"]["screens"]),
            "screens": len(s["live"]["screens"])}


def _sheet(p: dict) -> dict:
    """The sheet of paper on the table: the task, and nothing that helps."""
    return {"id": p["id"], "kind": p["kind"], "title": p["title"], "minutes": p["minutes"], "level": p["level"], "text": p["text"],
            "columns": p.get("columns"), "start": p.get("start", ""), "call": p.get("call"),
            "tables": livecode.tables(p["company"]) if p["kind"] == "sql" else None,
            "examples": livecode.examples(p["id"]) if p["kind"] == "python" else None}


def _asks(p: dict, asked: list[int], everything: bool = False) -> list[dict]:
    return [{"q": a["q"], "asked": i in asked, "a": a["a"] if everything or i in asked else None} for i, a in enumerate(p["asks"])]


def _debrief(s: dict, p: dict, asked: list[int]) -> dict:
    task = MISSIONS[p["task"]]
    return {"solution": p["solution"], "why": p["why"], "pattern": p["pattern"], "then": {"q": p["then"][0], "a": p["then"][1]},
            "task": {"id": task["id"], "title": task["title"], "done": task["id"] in s["completed"]},
            "asks": _asks(p, asked, everything=True), "answer": _record(s, p["id"])["answer"]}


def _public(s: dict, pid: str, asked: list[int] | None = None) -> dict:
    p, c = PROBLEM[pid], _running(s)
    brief = _brief(s, p)
    out = {**brief, "company": _company(p["company"]), "running": None, "sheet": None, "debrief": None}
    if c and c["id"] == pid:
        out.update(sheet=_sheet(p), asks=_asks(p, c["asked"]), running={"seconds": round(time.time() - c["started"], 1), "tries": c["tries"]})
    elif brief["solved"] or brief["seen"]:
        out.update(sheet=_sheet(p), debrief=_debrief(s, p, asked or []))
    return out


def problem(pid: str) -> dict:
    _problem(pid)
    with LOCK:
        return _public(load(), pid)


# ---------------------------------------------------------------- one problem against the clock

def start(pid: str) -> dict:
    _problem(pid)
    with LOCK:
        s = load()
        if _screen(s):
            raise GameError("Your technical screen is still going on. Finish it first.")
        s["live"]["current"] = {"id": pid, "started": time.time(), "asked": [], "tries": 0}
        save(s)
        return _public(s, pid)


def stop(pid: str) -> dict:
    """Put the problem away. Nothing is written down, and the solution stays a secret."""
    with LOCK:
        s = load()
        c = _running(s)
        if c and c["id"] == pid:
            s["live"]["current"] = None
            save(s)
        return _public(s, _problem(pid)["id"])


def ask(pid: str, n: int) -> dict:
    p = _problem(pid)
    if not 0 <= n < len(p["asks"]):
        raise GameError("There's no such question.")
    with LOCK:
        s = load()
        c = _open(s, pid)
        asked = c["asked"] if isinstance(c["asked"], list) else c["asked"].setdefault(pid, [])
        if n not in asked:
            asked.append(n)
            save(s)
    return {"a": p["asks"][n]["a"]}


def run(pid: str, code: str) -> dict:
    """The Run button. It changes nothing in the game. In a technical screen, an error is only the message of the database or of Python, like in a real one."""
    _problem(pid)
    out = livecode.try_out(pid, _code(code))
    if _on_screen(pid):
        for part in (out, *out.get("calls", [])):
            part.pop("why", None)
    return out


def _on_screen(pid: str) -> bool:
    with LOCK:
        screen = _screen(load())
    return bool(screen) and pid in screen["problems"]


def film(pid: str, code: str) -> dict:
    """What every part of the query does to the rows of the tables that the player sees."""
    p = livecode.PROBLEM[pid]
    if p["kind"] != "sql":
        raise GameError("Only SQL can be played like this.")
    return watchsql.watch(_code(code), p["company"])


def watch(pid: str, code: str) -> dict:
    """The film for the practice. In a technical screen, there's nobody who shows you your mistake."""
    _problem(pid)
    if _on_screen(pid):
        raise GameError("Not in a technical screen. After it, you can watch your answers.")
    return film(pid, code)


def _rewards(before: tuple[int, set], s: dict) -> dict:
    after = game.rank_of(game.xp_total(s))
    new = game._unlocked_achievements(s) - before[1]
    return {"rank_up": after["name"] if after["index"] > before[0] else None,
            "achievements": [{"id": a["id"], "name": a["name"], "desc": a["desc"]} for a in game.ACHIEVEMENTS if a["id"] in new]}


def _before(s: dict) -> tuple[int, set]:
    return game.rank_of(game.xp_total(s))["index"], game._unlocked_achievements(s)


def _solved(s: dict, p: dict, code: str, seconds: float | None) -> dict:
    """Write down that a problem is solved. `seconds` is None in a screen, where one clock runs for all problems."""
    r, today = _record(s, p["id"]), game._today().isoformat()
    r["answer"] = code
    if r["seen"] == today:       # typed from memory, a minute after reading the solution
        return {"counts": False, "xp": 0, "due": r["due"]}
    in_time = seconds is None or seconds <= p["minutes"] * 60
    first, due = not r["solved"], bool(r["due"]) and r["due"] <= today
    xp = XP[p["level"]] if first else REPEAT_XP if due and in_time else 0
    if first or due:             # practising more often than that is fine, but it doesn't move the date
        r["step"] = r["step"] + 1 if in_time else 0
        r["due"] = _in(SLOW_DAYS) if not in_time else _in(IN_TIME_DAYS[r["step"] - 1]) if r["step"] <= len(IN_TIME_DAYS) else None
    r["solved"] += 1
    r["seen"] = None
    r["in_time"] = r["in_time"] or in_time
    new_best = seconds is not None and (r["best"] is None or seconds < r["best"])
    if new_best:
        r["best"] = round(seconds)
    s["live"]["xp"] += xp
    return {"counts": True, "xp": xp, "in_time": in_time, "new_best": new_best and not first, "due": r["due"]}


def submit(pid: str, code: str) -> dict:
    p = _problem(pid)
    _code(code)
    with LOCK:
        s = load()
        c = _running(s)
        if not c or c["id"] != pid:
            raise GameError("The clock isn't running for this problem. Start it first.")
        seconds, asked = time.time() - c["started"], list(c["asked"])
    rep = livecode.grade(pid, code, asked)      # this can take a few seconds, so nobody has to wait for the lock
    with LOCK:
        s = load()
        c = _running(s)
        if not c or c["id"] != pid:
            raise GameError("You put this problem away in the meantime.")
        out: dict = {"report": rep.to_dict(), "solved": None, "problem": None}
        if rep.passed:
            before = _before(s)
            out["solved"] = {"seconds": round(seconds), "tries": c["tries"] + 1, **_solved(s, p, code, seconds), **_rewards(before, s)}
            s["live"]["current"] = None
            out["problem"] = _public(s, pid, asked)
        else:
            c["tries"] += 1
        save(s)
        return out


def give_up(pid: str) -> dict:
    """Show the solution. The problem comes back tomorrow, because reading an answer isn't the same as finding it."""
    with LOCK:
        s = load()
        c = _running(s)
        if not c or c["id"] != _problem(pid)["id"]:
            raise GameError("The clock isn't running for this problem. Start it first.")
        _seen(s, pid)
        s["live"]["current"] = None
        save(s)
        return _public(s, pid, c["asked"])


def _seen(s: dict, pid: str) -> None:
    r = _record(s, pid)
    r["seen"], r["step"], r["due"] = game._today().isoformat(), 0, _in(1)


# ---------------------------------------------------------------- a technical screen: three problems, one clock

def _pick(s: dict, company: str) -> list[str]:
    """Two SQL problems and one in Python. The ones that the player doesn't know yet come first."""
    def best(kind: str, levels: tuple, but: str = "") -> str:
        def known(p):
            r = s["live"]["problems"].get(p["id"], {})
            return r.get("screens", 0), bool(r.get("solved") or r.get("seen")), random.random()
        return min((p for p in PROBLEMS if p["company"] == company and p["kind"] == kind and p["level"] in levels and p["id"] != but), key=known)["id"]

    hard = best("sql", (2, 3))
    return [best("sql", (1, 2), but=hard), hard, best("python", (1, 2, 3))]


def screen_start(company: str) -> dict:
    if company not in COMPANY_BY_ID:
        raise GameError("There's no such company.")
    with LOCK:
        s = load()
        if _screen(s):
            raise GameError("Your technical screen is still going on. Finish it first.")
        picked = _pick(s, company)
        minutes = sum(PROBLEM[p]["minutes"] for p in picked) * 1.1      # a little more, to read three tasks and to choose
        for pid in picked:
            _record(s, pid)["screens"] += 1
        s["live"]["current"] = None
        s["live"]["screen"] = {"company": company, "problems": picked, "started": time.time(), "seconds": int(-(-minutes // 5) * 5 * 60),
                               "asked": {}, "tries": {}, "passed": {}, "answers": {}}
        save(s)
        return _screen_public(s)


def screen_submit(pid: str, code: str) -> dict:
    """Like a real interviewer: they say if it works for the data on the screen. About the rest, they only say that something is wrong."""
    p = _problem(pid)
    _code(code)
    with LOCK:
        s = load()
        c = _screen(s)
        if not c or pid not in c["problems"]:
            raise GameError("There's no technical screen with this problem.")
        seconds = time.time() - c["started"]
        if seconds > c["seconds"] + GRACE:
            raise GameError("The time is over.")
        asked = c["asked"].get(pid, [])
    rep = livecode.grade(pid, code, asked)
    with LOCK:
        s = load()
        c = _screen(s)
        if not c or pid not in c["problems"]:
            raise GameError("The technical screen is over.")
        c["tries"][pid] = c["tries"].get(pid, 0) + 1
        if rep.passed:
            c["passed"][pid] = round(seconds)
            c["answers"][pid] = code
        save(s)
    checks, special = [{k: v for k, v in i.items() if k != "why"} for i in rep.items[:2]], rep.items[2:]     # nobody explains an error in a real one
    right = sum(i["ok"] for i in special)
    if special:
        checks = checks + [{"ok": right == len(special), "label": "The special cases", "detail": f"It works for {right} of {len(special)}."}]
    return {"passed": rep.passed, "all_passed": len(c["passed"]) == len(c["problems"]),
            "report": {"passed": rep.passed, "checks": checks}, "special": bool(special)}


VERDICTS = [
    "Thank you for your time. Today it wasn't enough, but now you know the problems. Read them again tomorrow, and come back.",
    "I liked how you solved the one that works. For this job, we need two. Look at the others, and try again next week.",
    "That was good. You're through to the next round, and I'll tell my team about you.",
    "All three! I don't see that often. We'd like to make you an offer.",
]


def screen_finish(answers: dict[str, str]) -> dict:
    """The end, because the player says so or because the time is over. What's in the editors now counts, too."""
    with LOCK:
        s = load()
        c = _screen(s)
        if not c:
            raise GameError("There's no technical screen going on.")
    reports = {}
    for pid in c["problems"]:
        code = answers.get(pid, "")
        if pid not in c["passed"] and code.strip() and code.strip() != PROBLEM[pid].get("start", "").strip():
            reports[pid] = livecode.grade(pid, _code(code), c["asked"].get(pid, []))
    with LOCK:
        s = load()
        c = _screen(s)
        if not c:
            raise GameError("There's no technical screen going on.")
        before, xp, results = _before(s), 0, []
        used = min(round(time.time() - c["started"]), c["seconds"])
        for pid in c["problems"]:
            p, rep, asked = PROBLEM[pid], reports.get(pid), c["asked"].get(pid, [])
            passed = pid in c["passed"] or bool(rep and rep.passed)
            if passed:
                xp += _solved(s, p, c["answers"].get(pid) or answers.get(pid, ""), None)["xp"]
            else:
                _record(s, pid)["answer"] = answers.get(pid) or None
                _seen(s, pid)
            results.append({**_brief(s, p), "passed": passed, "report": rep.to_dict() if rep and not passed else None, "sheet": _sheet(p),
                            "debrief": _debrief(s, p, asked)})
        right = sum(r["passed"] for r in results)
        today = game._today().isoformat()
        coffee = 1 if right >= 2 and s["live"]["coffee_date"] != today else 0
        if coffee:
            s["coffee"] += 1
            s["live"]["coffee_date"] = today
        s["live"]["screens"] = [*s["live"]["screens"], {"date": today, "company": c["company"], "right": right, "total": len(results), "seconds": used,
                                                        "limit": c["seconds"], "problems": [{"id": r["id"], "passed": r["passed"]} for r in results]}][-50:]
        s["live"]["screen"] = None
        save(s)
        return {"company": _company(c["company"]), "right": right, "total": len(results), "seconds": used, "limit": c["seconds"], "xp": xp, "coffee": coffee,
                "verdict": VERDICTS[right], "results": results, **_rewards(before, s)}
