"""Game state and rules: progress, unlocking, rewards. Saved to .datashift/save.json."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import threading
import traceback

from .checks.base import Report
from .content import COMPANY, LEVELS, MISSIONS, NPCS
from .paths import SAVE_DIR, SAVE_FILE

LOCK = threading.RLock()

# Your job title grows with XP. Each level is worth about 700 XP, so every finished level is roughly one promotion.
RANKS = [
    (0, "Data Intern"), (150, "Junior Data Engineer"), (750, "Data Engineer"), (1450, "Data Engineer II"),
    (2600, "Senior Data Engineer"), (4000, "Staff Data Engineer"), (5400, "Head of Data"),
]
SKILLS = ["Foundations", "Tools", "SQL", "Storage", "Ingestion", "Modeling", "Reliability"]
START_COFFEE = 3

# Daily review (spaced repetition, Leitner boxes). A right answer moves a card up a box and pushes its next
# review further away. A wrong answer sends it back to box 1, due tomorrow.
REVIEW_DAYS = {1: 1, 2: 3, 3: 7, 4: 14, 5: 30}
REVIEW_PER_DAY = 10
REVIEW_XP = 2
MASTERED_BOX = 4


class GameError(Exception):
    pass


# ------------------------------------------------------------------ save file

def _new_review() -> dict:
    return {"cards": {}, "xp": 0, "streak": {"days": 0, "best": 0, "last": None},
            "today": {"date": None, "right": 0, "wrong": 0, "rewarded": False}}


def _new_save() -> dict:
    return {"version": 1, "coffee": START_COFFEE, "completed": {}, "hints": {}, "fails": {},
            "quiz": {}, "puzzle": {}, "boss": {}, "titles": [], "review": _new_review()}


def load() -> dict:
    if SAVE_FILE.exists():
        try:
            data = json.loads(SAVE_FILE.read_text(encoding="utf-8"))
            s = {**_new_save(), **data}
            s["review"] = {**_new_review(), **s.get("review", {})}
            return s
        except (OSError, ValueError):
            SAVE_FILE.replace(SAVE_FILE.with_suffix(".broken.json"))
    return _new_save()


def save(s: dict) -> None:
    SAVE_DIR.mkdir(exist_ok=True)
    tmp = SAVE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, indent=2), encoding="utf-8")
    tmp.replace(SAVE_FILE)


def reset() -> None:
    with LOCK:
        save(_new_save())


# ------------------------------------------------------------------ rules

def _mission(mid: str) -> dict:
    m = MISSIONS.get(mid)
    if not m:
        raise GameError(f"No mission {mid}")
    return m


def _level_index(level_id: int) -> int:
    return next(i for i, l in enumerate(LEVELS) if l["id"] == level_id)


def level_done(s: dict, lvl: dict) -> bool:
    return bool(lvl["missions"]) and all(m["id"] in s["completed"] for m in lvl["missions"])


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
    return sum(MISSIONS[mid]["xp"] for mid in s["completed"] if mid in MISSIONS) + s["review"].get("xp", 0)


def rank_of(xp: int) -> dict:
    i = max(k for k, (need, _) in enumerate(RANKS) if xp >= need)
    nxt = RANKS[i + 1] if i + 1 < len(RANKS) else None
    return {"index": i, "name": RANKS[i][1], "floor": RANKS[i][0],
            "next": {"name": nxt[1], "xp": nxt[0]} if nxt else None}


def _stars(s: dict, m: dict) -> int:
    mid = m["id"]
    hints = len(s["hints"].get(mid, []))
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

def _complete(s: dict, m: dict) -> dict:
    """Mark a mission done and return the reward summary shown in the game."""
    before_rank = rank_of(xp_total(s))["index"]
    before_ach = _unlocked_achievements(s)
    stars = _stars(s, m)
    s["completed"][m["id"]] = {"stars": stars, "at": dt.datetime.now().isoformat(timespec="seconds")}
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
        "mission": m["id"], "title": m["title"], "stars": stars, "xp": m["xp"], "coffee": m["coffee"],
        "rank_up": after["name"] if after["index"] > before_rank else None,
        "level_cleared": LEVELS[idx]["name"] if level_cleared else None,
        "codex": m.get("codex", {}).get("title"),
        "title_earned": m.get("reward_title"),
        "achievements": [{"name": a["name"], "desc": a["desc"]} for a in new_ach],
        "debrief": [_line(l) for l in m.get("debrief", [])],
        "next": nxt,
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
        raise GameError("This mission is still sealed.")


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
        reward = None
        if rep.passed and mid not in s["completed"]:
            reward = _complete(s, m)
        elif not rep.passed:
            s["fails"][mid] = s["fails"].get(mid, 0) + 1
        save(s)
        return {"report": rep.to_dict(), "reward": reward}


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
        t.update({"date": today, "right": 0, "wrong": 0, "rewarded": False})
    return t


def _queue(s: dict) -> list[str]:
    """Today's cards: due ones, oldest first, in a fixed daily shuffle, up to REVIEW_PER_DAY a day."""
    today = _today().isoformat()
    t = s["review"]["today"]
    answered = (t["right"] + t["wrong"]) if t.get("date") == today else 0
    due = [cid for cid, c in s["review"]["cards"].items() if c["due"] <= today and cid in CARDS]
    due.sort(key=lambda cid: (s["review"]["cards"][cid]["due"], hashlib.md5(f"{today}{cid}".encode()).hexdigest()))
    return due[:max(0, REVIEW_PER_DAY - answered)]


def _streak_now(s: dict) -> int:
    """The streak survives days with nothing to review. It breaks only if a card was due on a day you skipped."""
    st = s["review"]["streak"]
    if not st.get("last"):
        return 0
    last = dt.date.fromisoformat(st["last"])
    yesterday = _today() - dt.timedelta(days=1)
    if last >= yesterday:
        return st["days"]
    skipped = any(last < dt.date.fromisoformat(c["due"]) <= yesterday for c in s["review"]["cards"].values())
    return 0 if skipped else st["days"]


def review_answer(cid: str, choice: int) -> dict:
    with LOCK:
        s = load()
        _sync_cards(s)
        t = _roll_day(s)
        if cid not in _queue(s):
            raise GameError("That card isn't due today.")
        card, state = CARDS[cid], s["review"]["cards"][cid]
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
            alive = _streak_now(s) > 0
            if st.get("last") != today.isoformat():
                st["days"] = st["days"] + 1 if alive else 1
                st["last"] = today.isoformat()
                st["best"] = max(st.get("best", 0), st["days"])
            coffee = 1 + (1 if t["wrong"] == 0 else 0)
            s["coffee"] += coffee
            t["rewarded"] = True
            session = {"right": t["right"], "wrong": t["wrong"], "coffee": coffee, "streak": st["days"],
                       "xp": t["right"] * REVIEW_XP}
        after = rank_of(xp_total(s))
        new_ach = [a for a in ACHIEVEMENTS if a["id"] in _unlocked_achievements(s) - before_ach]
        save(s)
        return {"correct": correct, "answer": card["answer"], "explain": card["explain"], "box": state["box"],
                "next_days": REVIEW_DAYS[state["box"]], "xp": REVIEW_XP if correct else 0, "session": session,
                "rank_up": after["name"] if after["index"] > before_rank else None,
                "achievements": [{"name": a["name"], "desc": a["desc"]} for a in new_ach]}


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
        "streak": _streak_now(s), "best": s["review"]["streak"].get("best", 0),
        "unlocked": len(cards), "total": len(CARDS),
        "mastered": sum(1 for c in cards.values() if c["box"] >= MASTERED_BOX),
        "boxes": [sum(1 for c in cards.values() if c["box"] == b) for b in range(6)],
        "interview_total": len(interview),
        "interview_ready": sum(1 for cid in interview if cards.get(cid, {}).get("box", 0) >= 3),
        "next_due": upcoming[0] if upcoming else None,
        "per_day": REVIEW_PER_DAY, "xp_per_card": REVIEW_XP,
    }


# ------------------------------------------------------------------ what the browser sees

def _line(l) -> dict:
    npc, text = l
    return {"npc": npc, "text": text}


def _public_mission(s: dict, m: dict) -> dict:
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
    }
    if "sql" in m:
        out["sql"] = m["sql"]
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
    with LOCK:
        s = load()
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
            "missions": [_public_mission(s, m) for m in lvl["missions"]],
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
