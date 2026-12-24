"""The two rounds of an interview where nobody writes code: designing a pipeline, and talking about your own work.

Design: the player asks, chooses tables and parts, and defends them. Nothing says "right" or "wrong" before the end, like in a real
round, so the page never gets a fit or a reason while the clock is running. The cases are in content/design.py.

Experience: the player writes their stories once, and practises to tell them. The texts are personal. They stay in the save file on this
computer, which Git ignores, and they never go into the portfolio. The questions are in content/experience.py.
"""
from __future__ import annotations

import random
import re
import time

from . import game
from .content import MISSIONS
from .content import design as D
from .content import experience as E
from .content.interview import COMPANY_BY_ID
from .game import LOCK, GameError, load, save
from .live import _before, _company, _rewards, _screen

DESIGN_XP, DESIGN_GOOD_XP, GOOD = 30, 30, 70        # for the first time, and for the first time with GOOD percent
STORY_XP, TALK_XP = 15, 20                          # for a story that's ready, and for the first conversation at each company
PAUSE = 10 * 60                                     # seconds. A longer break between two clicks isn't thinking, it's lunch
MOST_TEXT = 3000                                    # characters in one part of a story
STAGES = ["ask", "tables", "pipeline", "then", "talk"]


def _spoken(seconds: int) -> str:
    return f"{seconds} seconds" if seconds < 60 else f"{seconds // 60}:{seconds % 60:02d} minutes"


def _today() -> str:
    return game._today().isoformat()


# ---------------------------------------------------------------- design: small helpers

def _case(cid: str) -> dict:
    if cid not in D.CASE:
        raise GameError("There's no such case.")
    return D.CASE[cid]


def _value(x, picks: dict):
    return x(picks) if callable(x) else x


def _decisions(case: dict) -> list[dict]:
    return case["tables"]["choices"] + case["slots"]


def _asked_next(case: dict, picks: dict) -> list[dict]:
    """The questions about this design. Some of them only make sense for some designs."""
    return [t for t in case["then"] if "when" not in t or t["when"](picks)]


def _fits(case: dict, run: dict) -> bool:
    """Is this saved round still possible? A newer version of the game can have other questions."""
    homes = {h for h, _ in case["tables"]["homes"]}
    options = {d["id"]: {o["id"] for o in d["options"]} for d in _decisions(case)}
    columns = {c for c, _, _ in case["tables"]["columns"]}
    return (all(0 <= i < len(case["questions"]) for i in run["asked"]) and all(v in options.get(k, ()) for k, v in run["picks"].items())
            and all(k in columns and v in homes for k, v in run["columns"].items())
            and (run["stage"] < 3 or set(run["picks"]) == set(options) and all(t["id"] not in run["then"] or 0 <= run["then"][t["id"]] < len(t["options"])
                                                                              for t in _asked_next(case, run["picks"]))))


def _running(s: dict) -> dict | None:
    r = s["live"]["design"]["current"]
    return r if r and r["case"] in D.CASE and _fits(D.CASE[r["case"]], r) else None


def _spent(r: dict) -> float:
    return r["spent"] + max(0.0, min(time.time() - r["seen"], PAUSE))


def _mixed(run: dict, key: str, things: list) -> list:
    """The same order as long as this round goes on, and another one the next time."""
    things = list(things)
    random.Random(f"{run['seed']}:{key}").shuffle(things)
    return things


# ---------------------------------------------------------------- design: what the page may know

def _phases() -> list[dict]:
    return [{"name": n, "text": t} for n, t in D.PHASES]


def _design_brief(s: dict, case: dict) -> dict:
    r = s["live"]["design"]["done"].get(case["id"], {})
    return {k: case[k] for k in ("id", "title", "what", "minutes", "level")} | {
        "company": _company(case["company"]), "times": r.get("times", 0), "best": r.get("best"), "date": r.get("date")}


def _sheet(case: dict, run: dict) -> dict:
    """The round so far, and only what the player has reached."""
    stage, asked = run["stage"], run["asked"]
    known = [q for i, q in enumerate(case["questions"]) if i in asked and q["note"]]
    missed = [q for i, q in enumerate(case["questions"]) if i not in asked and q["fit"] == 2] if stage else []
    out = {
        "stage": STAGES[stage], "ask": case["ask"], "seconds": round(_spent(run), 1), "most": D.ASKS,
        "questions": [{"i": i, "q": case["questions"][i]["q"], "asked": i in asked, "a": case["questions"][i]["a"] if i in asked else None}
                      for i in _mixed(run, "ask", range(len(case["questions"])))],
        "order": asked, "notes": [q["note"] for q in known], "missed": [q["note"] for q in missed],
        "tables": None, "slots": None, "then": None, "talk": None,
    }

    def options(d: dict) -> list[dict]:
        return [{k: o[k] for k in ("id", "text", "detail")} for o in _mixed(run, d["id"], d["options"])]

    if stage >= 1:
        t = case["tables"]
        out["tables"] = {"choices": [{"id": c["id"], "name": c["name"], "q": c["q"], "options": options(c), "pick": run["picks"].get(c["id"])} for c in t["choices"]],
                         "homes": [{"id": h, "name": n} for h, n in t["homes"]],
                         "columns": [{"name": c, "home": run["columns"].get(c)} for c, _, _ in _mixed(run, "columns", t["columns"])]}
    if stage >= 2:
        out["slots"] = [{"id": x["id"], "name": x["name"], "icon": x["icon"], "q": x["q"], "options": options(x), "pick": run["picks"].get(x["id"])} for x in case["slots"]]
    if stage >= 3:
        asked_now = _asked_next(case, run["picks"])
        done = [t for t in asked_now if t["id"] in run["then"]]
        out["then"] = {"total": len(asked_now), "questions": [
            {"id": t["id"], "q": t["q"], "pick": run["then"].get(t["id"]), "options": [{"i": i, "text": t["options"][i]["text"]} for i in _mixed(run, t["id"], range(len(t["options"])))]}
            for t in asked_now[:len(done) + 1]]}      # the next question comes after the answer to this one
    if stage >= 4:
        out["talk"] = [x or case["walk"] for x in D.TALK]
    return out


def _judged(name: str, options: list[dict], pick: int, picks: dict) -> dict:
    fits = [_value(o["fit"], picks) for o in options]
    mine = options[pick]
    return {"q": name, "yours": mine["text"], "fit": fits[pick], "why": _value(mine["why"], picks),
            "better": [{"text": o["text"], "why": _value(o["why"], picks)} for i, o in enumerate(options) if fits[i] == 2 and i != pick]}


def result(case: dict, run: dict) -> dict:
    """The notes of the interviewer: four parts, with points, and a reason for everything."""
    picks, questions = run["picks"], case["questions"]
    asked = [{"q": questions[i]["q"], "fit": questions[i]["fit"], "why": questions[i]["why"]} for i in run["asked"]]
    missed = [{"q": q["q"], "a": q["a"], "why": q["why"]} for i, q in enumerate(questions) if i not in run["asked"] and q["fit"] == 2]
    decide = {d["id"]: _judged(d["q"], d["options"], [o["id"] for o in d["options"]].index(picks[d["id"]]), picks) for d in _decisions(case)}
    names = dict(case["tables"]["homes"])
    columns = [{"name": c, "ok": run["columns"][c] == home, "yours": names[run["columns"][c]], "right": names[home], "why": why} for c, home, why in case["tables"]["columns"]]
    then = [_judged(t["q"], t["options"], run["then"][t["id"]], picks) for t in _asked_next(case, picks)]
    tables = [decide[c["id"]] for c in case["tables"]["choices"]]
    slots = [{**decide[x["id"]], "id": x["id"], "name": x["name"], "icon": x["icon"]} for x in case["slots"]]

    share = {
        "ask": sum(a["fit"] for a in asked) / (2 * D.ASKS),
        # one line of the main table is more important than one column
        "tables": (sum(3 * d["fit"] / 2 for d in tables) + sum(c["ok"] for c in columns)) / (3 * len(tables) + len(columns)),
        "pipeline": sum(d["fit"] for d in slots) / (2 * len(slots)),
        "then": sum(d["fit"] for d in then) / (2 * len(then)),
    }
    weight = {"ask": 15, "tables": 30, "pipeline": 30, "then": 25}
    percent = round(sum(share[k] * w for k, w in weight.items()))
    titles = {"ask": "Your questions", "tables": "Your tables", "pipeline": "Your pipeline", "then": "When something goes wrong"}
    return {
        "percent": percent, "verdict": next(v for least, v in D.VERDICTS if percent >= least),
        "areas": [{"id": k, "name": titles[k], "percent": round(share[k] * 100)} for k in weight],
        "asked": asked, "missed": missed, "tables": tables, "columns": columns, "slots": slots, "then": then,
        "ask": case["ask"], "good": case["good"], "talk": [x or case["walk"] for x in D.TALK],
    }


def _learn(s: dict, case: dict, res: dict) -> list[dict]:
    """The tasks of the course that teach what didn't go well, weakest part first."""
    out: list[dict] = []
    for area in sorted(res["areas"], key=lambda a: a["percent"]):
        for mid in case["learn"][area["id"]] if area["percent"] < 75 else []:
            if mid not in [t["id"] for t in out]:
                out.append({"id": mid, "title": MISSIONS[mid]["title"], "done": mid in s["completed"], "for": area["name"]})
    return out[:4]


def _design_public(s: dict, case: dict) -> dict:
    out = {**_design_brief(s, case), "running": None, "result": None,
           "phases": _phases()}
    run, done = _running(s), s["live"]["design"]["done"].get(case["id"])
    if run and run["case"] == case["id"]:
        out["running"] = _sheet(case, run)
    elif done and _fits(case, done["last"]):
        res = result(case, done["last"])
        out["result"] = {**res, "seconds": done["last"]["seconds"], "learn": _learn(s, case, res)}
    return out


# ---------------------------------------------------------------- design: playing

def design(cid: str) -> dict:
    case = _case(cid)
    with LOCK:
        return _design_public(load(), case)


def design_start(cid: str) -> dict:
    case = _case(cid)
    with LOCK:
        s = load()
        if _screen(s):
            raise GameError("Your technical screen is still going on. Finish it first.")
        now = time.time()
        s["live"]["design"]["current"] = {"case": cid, "stage": 0, "asked": [], "picks": {}, "columns": {}, "then": {},
                                          "spent": 0.0, "seen": now, "seed": random.randrange(1_000_000)}
        save(s)
        return _design_public(s, case)


def design_stop(cid: str) -> dict:
    case = _case(cid)
    with LOCK:
        s = load()
        run = _running(s)
        if run and run["case"] == cid:
            s["live"]["design"]["current"] = None
            save(s)
        return _design_public(s, case)


def _step(s: dict, cid: str) -> dict:
    run = _running(s)
    if not run or run["case"] != cid:
        raise GameError("This round isn't going on anymore. Start it again.")
    run["spent"], run["seen"] = _spent(run), time.time()
    return run


def design_pick(cid: str, what: str, key: str, value: str | None) -> dict:
    """One click. A design can be changed until it's shown to the interviewer. Questions and answers can't be taken back."""
    case = _case(cid)
    with LOCK:
        s = load()
        run = _step(s, cid)
        stage = STAGES[run["stage"]]
        if what == "ask" and stage == "ask":
            i = int(key) if key.isdecimal() else -1
            if not 0 <= i < len(case["questions"]):
                raise GameError("There's no such question.")
            if i not in run["asked"]:
                if len(run["asked"]) >= D.ASKS:
                    raise GameError("There's no time for more questions.")
                run["asked"].append(i)
        elif what == "choice" and stage in ("tables", "pipeline"):
            now = case["tables"]["choices"] if stage == "tables" else case["slots"]
            if value not in [o["id"] for d in now if d["id"] == key for o in d["options"]]:
                raise GameError("There's no such answer.")
            run["picks"][key] = value
        elif what == "column" and stage == "tables":
            if key not in [c for c, _, _ in case["tables"]["columns"]] or value not in [None] + [h for h, _ in case["tables"]["homes"]]:
                raise GameError("There's no such column or table.")
            run["columns"].pop(key, None)
            if value:
                run["columns"][key] = value
        elif what == "then" and stage == "then":
            open_ = [t for t in _asked_next(case, run["picks"]) if t["id"] not in run["then"]]
            if not open_ or open_[0]["id"] != key or not (value or "").isdecimal() or int(value) >= len(open_[0]["options"]):
                raise GameError("There's no such answer.")
            run["then"][key] = int(value)
        else:
            raise GameError("That's not what you're talking about at the moment.")
        save(s)
        return _design_public(s, case)


def _still_open(case: dict, run: dict) -> str | None:
    stage = STAGES[run["stage"]]
    if stage == "ask" and not run["asked"]:
        return "Ask at least one question first. Nobody can build something that they know nothing about."
    if stage == "tables":
        if any(c["id"] not in run["picks"] for c in case["tables"]["choices"]):
            return "One of the two questions at the top is still open."
        n = len(case["tables"]["columns"]) - len(run["columns"])
        return f"{n} column{'s' if n > 1 else ''} still need{'' if n > 1 else 's'} a table." if n else None
    if stage == "pipeline":
        missing = [x["name"] for x in case["slots"] if x["id"] not in run["picks"]]
        return f"A part of your pipeline is missing: {', '.join(missing)}." if missing else None
    if stage == "then" and any(t["id"] not in run["then"] for t in _asked_next(case, run["picks"])):
        return "The interviewer is still waiting for an answer."
    return None


def design_next(cid: str) -> dict:
    """On to the next part. After the last one, the round is over, and the notes of the interviewer are on the table."""
    case = _case(cid)
    with LOCK:
        s = load()
        run = _step(s, cid)
        problem = _still_open(case, run)
        if problem:
            raise GameError(problem)
        if run["stage"] < len(STAGES) - 1:
            run["stage"] += 1
            save(s)
            return {**_design_public(s, case), "won": None}
        before, percent = _before(s), result(case, run)["percent"]
        done = s["live"]["design"]["done"].setdefault(cid, {"times": 0, "best": None, "good": False, "date": None, "last": None})
        xp = (DESIGN_XP if not done["times"] else 0) + (DESIGN_GOOD_XP if percent >= GOOD and not done["good"] else 0)
        new_best = done["best"] is not None and percent > done["best"]
        last = {k: run[k] for k in ("stage", "asked", "picks", "columns", "then")} | {"seconds": round(run["spent"])}
        done.update(times=done["times"] + 1, best=max(percent, done["best"] or 0), good=done["good"] or percent >= GOOD, date=_today(), last=last)
        s["live"]["design"]["current"] = None
        s["live"]["xp"] += xp
        save(s)
        return {**_design_public(s, case), "won": {"xp": xp, "new_best": new_best, **_rewards(before, s)}}


# ---------------------------------------------------------------- experience: what a computer can say about a story

_NUMBER = re.compile(r"\d|\b(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|fifty|hundreds?|thousands?|millions?|half|twice|double|dozens?|quarter)\b", re.I)
_ME = re.compile(r"\b(?:i|my|me|myself)\b(?!\.e)", re.I)
_WE = re.compile(r"\b(?:we|our|us|ourselves)\b", re.I)
_VERBS = {"built", "found", "wrote", "led", "made", "cut", "ran", "set", "taught", "kept", "brought", "took", "won", "drew", "grew", "sped", "put", "got", "gave", "rebuilt", "began", "chose", "drove"}


def words(text: str) -> int:
    return len(re.findall(r"[^\W_]+(?:['’.,%-][^\W_]+)*", text))


def review(item: dict, texts: dict) -> dict:
    """Only things that a computer really knows: what's missing, how long it takes to say it, who's in it, and if there's a number."""
    parts = {pid: texts.get(pid, "").strip() for pid, _, _ in item["parts"]}
    count = {pid: words(t) for pid, t in parts.items()}
    total, (least, most) = sum(count.values()), item["words"]
    seconds = round(total * 60 / E.WORDS_A_MINUTE)
    missing = [label for pid, label, _ in item["parts"] if count[pid] < 4]
    checks = [{"ok": not missing, "label": "Every part is there", "detail": "" if not missing else "Still open: " + " · ".join(missing)}]
    span = f"{round(least * 60 / E.WORDS_A_MINUTE / 5) * 5} seconds" if least < E.WORDS_A_MINUTE else "1 minute"
    checks.append({"ok": least <= total <= most, "label": "It has the right length", "detail": f"About {_spoken(seconds)} when you say it. " + (
        "" if least <= total <= most else f"That's short: they can't ask much about it. Aim for more than {span}." if total < least
        else "That's long. After two minutes, people stop listening. What can you leave out?")})
    if item["kind"] == "story":
        start = count["situation"] + count["task"]
        checks.append({"ok": total >= least and start <= 0.4 * total, "label": "It starts quickly",
                       "detail": "" if not total else f"{round(100 * start / total)}% of the words come before the first thing that you do." + ("" if start <= 0.4 * total else " Shorter, please: two or three sentences are enough.")})
        me, we = len(_ME.findall(parts["action"])), len(_WE.findall(parts["action"]))
        checks.append({"ok": me >= 2 and me >= we, "label": "It's about you", "detail": f"In your part, you say \"I\" {me} time{'' if me == 1 else 's'} and \"we\" {we} time{'' if we == 1 else 's'}."
                       + ("" if me >= 2 and me >= we else " They want to give the job to you, not to your team.")})
        checks.append({"ok": bool(_NUMBER.search(parts["result"])), "label": "The end has a number",
                       "detail": "" if _NUMBER.search(parts["result"]) else "How many, how long, how much? If you don't know it exactly, say \"about\"."})
    text, tips = " ".join(parts.values()), []
    for pattern, tip in E.SOFT:
        hit = re.search(pattern, text, re.I)
        if hit:
            tips.append({"word": hit.group(0), "text": tip})
    return {"checks": checks, "tips": tips[:3], "words": total, "seconds": seconds, "ready": all(c["ok"] for c in checks), "cv": _cv(texts.get("cv", "").strip()) if item["kind"] == "story" else None}


def _cv(line: str) -> dict | None:
    if not line:
        return None
    n, first = words(line), re.split(r"[^\w]", line.lower(), maxsplit=1)[0]
    if first in ("i", "we"):
        why = "In a CV, leave out \"I\" and start with the verb: Built, Found, Wrote."
    elif not (first.endswith("ed") or first in _VERBS):
        why = "Start with what you did: Built, Found, Wrote, Automated."
    elif not _NUMBER.search(line):
        why = "Add the result, with a number."
    elif n > 32:
        why = f"{n} words are too many for one line. Try it with 25."
    else:
        return {"ok": True, "text": "A good line. It says what you did, and what came out of it."}
    return {"ok": False, "text": why}


# ---------------------------------------------------------------- experience: the stories

def _talk(s: dict) -> dict:
    return s["live"]["talk"]


def _item(iid: str) -> dict:
    if iid not in E.ITEM:
        raise GameError("There's no such story.")
    return E.ITEM[iid]


def _item_public(s: dict, item: dict) -> dict:
    mine = _talk(s)["stories"].get(item["id"], {})
    job = _talk(s)["background"]
    return {**{k: item[k] for k in ("id", "kind", "icon", "title", "asked", "why", "example")}, "words": list(item["words"]),
            "parts": [{"id": p, "label": label, "text": t} for p, label, t in item["parts"]], "weak": {"text": item["weak"][0], "why": item["weak"][1]},
            "think": item["think"].get(job) if job else None, "cv_line": E.CV_LINE if item["kind"] == "story" else None,
            "texts": mine.get("texts", {}), "review": review(item, mine.get("texts", {}))}


def experience() -> dict:
    with LOCK:
        s = load()
    t = _talk(s)
    return {"backgrounds": [{"id": b, "name": n} for b, n, _ in E.BACKGROUNDS], "background": t["background"], "items": [_item_public(s, i) for i in E.ITEMS],
            "translate": [{"said": a, "better": b} for a, b in E.TRANSLATE.get(t["background"], [])],
            "companies": [_company(c) | {"best": max([r["good"] for r in t["rounds"] if r["company"] == c], default=None)} for c in COMPANY_BY_ID],
            "round": _round_public(s), "rounds": t["rounds"][-6:][::-1], "hello": E.HELLO}


def background(bid: str) -> dict:
    if bid not in [b for b, _, _ in E.BACKGROUNDS]:
        raise GameError("There's no such job on the list.")
    with LOCK:
        s = load()
        _talk(s)["background"] = bid
        save(s)
    return experience()


def write_story(iid: str, texts: dict[str, str]) -> dict:
    """Called while the player is typing, so it's quick, and it never complains about something unfinished."""
    item = _item(iid)
    allowed = [p for p, _, _ in item["parts"]] + (["cv"] if item["kind"] == "story" else [])
    clean = {k: texts[k] for k in allowed if texts.get(k, "").strip()}
    if any(len(t) > MOST_TEXT for t in clean.values()):
        raise GameError("That's far too long for one part of a story.")
    with LOCK:
        s = load()
        before, stories = _before(s), _talk(s)["stories"]
        old, rev, xp = stories.get(iid, {}), review(item, clean), 0
        if clean or old.get("paid"):
            stories[iid] = {"texts": clean, "ready": rev["ready"], "paid": bool(old.get("paid"))}
            if rev["ready"] and not old.get("paid"):
                stories[iid]["paid"], xp = True, STORY_XP
                s["live"]["xp"] += xp
        else:
            stories.pop(iid, None)
        save(s)
        return {"review": rev, "xp": xp, **_rewards(before, s)}


# ---------------------------------------------------------------- experience: the conversation

def _limits(kind: str) -> tuple[int, int]:
    return E.TIME[kind]


def _round(s: dict) -> dict | None:
    r = _talk(s)["current"]
    known = {"pitch": {None}, "why": {None}, "story": set(E.QUESTION), "remote": set(E.REMOTES)}
    return r if r and r["company"] in COMPANY_BY_ID and all(q in known.get(k, ()) for k, q in r["steps"]) else None


def _question(s: dict, kind: str, qid: str | None) -> dict:
    """What the interviewer says, and what they ask after the answer."""
    job = next((said for b, _, said in E.BACKGROUNDS if b == _talk(s)["background"]), "")
    if kind == "pitch":
        return {"q": "Let's start with you. Tell me about yourself.", "then": "Which part of your work do you like the most?", "listen": E.ITEM["pitch"]["why"]}
    if kind == "why":
        return {"q": (job + " " if job else "") + "Why do you want to become a data engineer?", "then": "And what will you miss about your old job?", "listen": E.ITEM["why"]["why"]}
    if kind == "story":
        _, q, _, listen, then = E.QUESTION[qid]
    else:
        _, q, listen, then = E.REMOTES[qid]
    return {"q": q, "then": then, "listen": listen}


def _round_public(s: dict) -> dict | None:
    r = _round(s)
    if not r:
        return None
    at, stories = len(r["results"]), _talk(s)["stories"]
    out = {"company": _company(r["company"]), "at": at, "total": len(r["steps"]) + 1, "good": [x["good"] for x in r["results"]]}
    if at == len(r["steps"]):
        back = _mix_back(r)
        return out | {"kind": "back", "q": "Thank you! That's all from my side. Do you have any questions for me?", "picks": E.BACK_PICKS, "options": [{"i": i, "text": E.BACK[i][0]} for i in back]}
    kind, qid = r["steps"][at]
    q = _question(s, kind, qid)
    told = {x["story"] for x in r["results"] if x["story"]}
    return out | {"kind": kind, "q": q["q"], "then": q["then"], "ticks": E.TICKS[kind], "least": _limits(kind)[0], "most": _limits(kind)[1],
                  "stories": [{"id": i, "title": E.ITEM[i]["title"], "icon": E.ITEM[i]["icon"], "written": bool(stories.get(i, {}).get("texts")), "told": i in told} for i in E.STORIES] if kind == "story" else None}


def _mix_back(r: dict) -> list[int]:
    order = list(range(len(E.BACK)))
    random.Random(r["seed"]).shuffle(order)
    return order


def _pick_questions(s: dict) -> list[str]:
    """Three questions about different things. The ones that the player has heard the least come first."""
    heard, out, topics = _talk(s)["heard"], [], set()
    for q in sorted(E.QUESTIONS, key=lambda q: (heard.get(q[0], 0), random.random())):
        if q[2][0] not in topics and len(out) < 3:
            out.append(q[0])
            topics.add(q[2][0])
    return out


def round_start(company: str) -> dict:
    if company not in COMPANY_BY_ID:
        raise GameError("There's no such company.")
    with LOCK:
        s = load()
        if _screen(s):
            raise GameError("Your technical screen is still going on. Finish it first.")
        t, picked = _talk(s), _pick_questions(s)
        for q in picked:
            t["heard"][q] = t["heard"].get(q, 0) + 1
        remote = min(E.REMOTE, key=lambda r: (t["heard"].get(r[0], 0), random.random()))[0]
        t["heard"][remote] = t["heard"].get(remote, 0) + 1
        t["current"] = {"company": company, "seed": random.randrange(1_000_000), "results": [],
                        "steps": [["pitch", None], ["why", None], *[["story", q] for q in picked], ["remote", remote]]}
        save(s)
        return _round_public(s)


def round_stop() -> dict:
    with LOCK:
        s = load()
        _talk(s)["current"] = None
        save(s)
    return experience()


def _ready(s: dict, iid: str) -> bool:
    return bool(_talk(s)["stories"].get(iid, {}).get("ready"))


def _names(ids: list[str]) -> str:
    return " or ".join(f"\"{E.ITEM[i]['title']}\"" for i in ids)


def _feedback(s: dict, r: dict, story: str | None, seconds: int, ticks: list[bool]) -> dict:
    kind, qid = r["steps"][len(r["results"])]
    q, (least, most), points, good = _question(s, kind, qid), _limits(kind), [], True
    if kind == "story":
        fits = E.QUESTION[qid][2]
        if story is None:
            points.append({"ok": None, "text": f"You told a story that isn't written down yet. For this question, {_names(fits)} is a good place for it."})
        elif any(x["story"] == story for x in r["results"]):
            good = False
            points.append({"ok": False, "text": "They've already heard this story today. Have at least three different ones ready."})
        elif story in fits:
            points.append({"ok": True, "text": "This story fits the question."})
        else:
            good = False
            points.append({"ok": False, "text": f"This story answers another question. {_names(fits)} would be closer."})
    said = f"You talked for {_spoken(seconds)}. "
    in_time = least <= seconds <= most
    points.append({"ok": in_time, "text": said + ("That's a good length." if in_time else "That's short. Take them with you: what did you do first, and what after that?" if seconds < least
                                                  else "That's long. Leave out half of the beginning, and stop after the result.")})
    done, names = [bool(x) for x in ticks], E.TICKS[kind]
    for ok, name in zip(done, names):
        points.append({"ok": ok, "text": name})
    # What helps the most for this question: a story that fits and isn't ready yet, or the one that was told.
    work_on = kind if kind in E.ITEM else None
    if kind == "story":
        work_on = next((i for i in fits if not _ready(s, i)), story if story in fits else fits[0])
    return {"kind": kind, "q": q["q"], "story": story if kind == "story" else None, "seconds": seconds, "good": good and in_time and sum(done) >= 2, "points": points, "listen": q["listen"], "work_on": work_on}


def round_answer(story: str | None, seconds: int, ticks: list[bool], picks: list[int]) -> dict:
    with LOCK:
        s = load()
        r = _round(s)
        if not r:
            raise GameError("This conversation is over. Start a new one.")
        if len(r["results"]) == len(r["steps"]):
            return _round_end(s, r, picks)
        kind = r["steps"][len(r["results"])][0]
        if story is not None and story not in E.STORIES or len(ticks) != len(E.TICKS[kind]):
            raise GameError("There's no such story.")
        said = _feedback(s, r, story, max(0, min(int(seconds), 3600)), ticks)
        r["results"].append(said)
        save(s)
        return {"said": said, "round": _round_public(s), "end": None}


def _round_end(s: dict, r: dict, picks: list[int]) -> dict:
    picks = list(dict.fromkeys(picks))
    if len(picks) != E.BACK_PICKS or any(not 0 <= i < len(E.BACK) for i in picks):
        raise GameError(f"Choose {E.BACK_PICKS} questions.")
    t, before = _talk(s), _before(s)
    good, total, seconds = sum(x["good"] for x in r["results"]), len(r["results"]), sum(x["seconds"] for x in r["results"])
    xp = 0 if any(x["company"] == r["company"] for x in t["rounds"]) else TALK_XP
    s["live"]["xp"] += xp
    t["rounds"] = [*t["rounds"], {"date": _today(), "company": r["company"], "good": good, "total": total, "seconds": seconds}][-50:]
    t["current"] = None
    save(s)
    weak = [x["work_on"] for x in r["results"] if not x["good"] and x.get("work_on")]
    return {"said": None, "round": None, "end": {
        "work_on": next((i for i in weak if not _ready(s, i)), weak[0] if weak else None),
        "company": _company(r["company"]), "good": good, "total": total, "seconds": seconds, "xp": xp, "verdict": next(v for least, v in E.VERDICTS if good >= least), "results": r["results"],
        "back": [{"q": E.BACK[i][0], "fit": E.BACK[i][1], "why": E.BACK[i][2]} for i in picks], "more_back": [q for i, (q, fit, _) in enumerate(E.BACK) if fit == 2 and i not in picks], **_rewards(before, s)}}


# ---------------------------------------------------------------- for the other pages

def overview() -> dict:
    with LOCK:
        s = load()
    run, r, t = _running(s), _round(s), _talk(s)
    return {"designs": [_design_brief(s, c) for c in D.CASES], "phases": _phases(), "design": run and {"id": run["case"], "title": D.CASE[run["case"]]["title"]},
            "stories": {"ready": sum(_ready(s, i) for i in E.ITEM), "total": len(E.ITEMS), "started": sum(bool(x.get("texts")) for x in t["stories"].values())},
            "talks": len(t["rounds"]), "talk": r and {"company": COMPANY_BY_ID[r["company"]]["name"]}}


def summary(s: dict) -> dict:
    """The few numbers for the Career page."""
    done = s["live"]["design"]["done"]
    return {"designs": sum(bool(done.get(c, {}).get("good")) for c in D.CASE), "designs_total": len(D.CASES),
            "stories": sum(_ready(s, i) for i in E.ITEM), "stories_total": len(E.ITEMS), "talks": len(_talk(s)["rounds"])}
