"""Real job ads: the player pastes one, and the game says what they can show already, and what to say about the rest.

Everything happens here, with regular expressions and the lists in content/market.py. No ad ever leaves this computer: they stay in the
save file, next to the player's stories. Only the text is saved, so a newer version of the game reads old ads better.

Two rules. An ad has parts, and "nice to have" isn't "must". And a tool that the player hasn't used is never counted as known: at best,
there's an honest sentence about something close to it.
"""
from __future__ import annotations

import datetime as dt
import functools
import re

from . import game
from .content import LEVELS, MISSIONS
from .content import market as M
from .content.experience import ITEM
from .content.portfolio import PORTFOLIO
from .game import LOCK, GameError, load, save

LEAST_TEXT, MOST_TEXT, MOST_ADS = 80, 30_000, 200
ASK_AGAIN = 10                                      # days without an answer
WEIGHT = {"must": 3, "work": 2, "nice": 1}          # what they need, what they do all day, what they'd like
VALUE = {"show": 1.0, "near": 0.5}                  # everything else is 0
STATUS = [("saved", "Saved"), ("sent", "Applied"), ("talk", "Talking"), ("offer", "Offer"), ("closed", "Closed")]
ORDER = ["show", "near", "soon", "later", "new"]


# ---------------------------------------------------------------- reading: the names of tools

def _words(x: dict, key: str) -> list[tuple]:
    return [(re.compile(rf"(?<![\w-])(?:{x[key]})(?![\w])", re.I), x["id"], key == "wide")] if x.get(key) else []


_TOOLS = [w for x in M.SKILLS for key in ("find", "wide") for w in _words(x, key)]
_ABOUT = [w for x in M.ABOUT for w in _words(x, "find")]
_BETWEEN = [(re.compile(rf"(?<!\w)(?:{p})(?!\w)", re.I), means, ask) for p, means, ask in M.BETWEEN]


def _find(patterns: list, text: str) -> list[dict]:
    """Every name in the text. A longer name wins: "SQL Server" isn't SQL, and "AWS Glue" isn't everything from AWS."""
    all_ = [{"a": m.start(), "b": m.end(), "id": i, "wide": wide} for rx, i, wide in patterns for m in rx.finditer(text) if m.end() > m.start()]
    out, taken = [], bytearray(len(text))
    for x in sorted(all_, key=lambda x: (x["a"] - x["b"], x["wide"], x["a"])):
        if not any(taken[x["a"]:x["b"]]):
            taken[x["a"]:x["b"]] = b"x" * (x["b"] - x["a"])
            out.append(x)
    return sorted(out, key=lambda x: x["a"])


# ---------------------------------------------------------------- reading: the parts of an ad
# A heading is a short line of its own, or the words before a colon. Each expression has to fit the whole heading. Some words are Russian,
# because many ads in the region of the first player are.

_END = r"(?:\s*\([^)]*\))?\s*[!.…]?"
_HEADS = [(kind, re.compile(f"(?:{rx}){_END}", re.I)) for kind, rx in [
    ("nice", r"(?:some )?(?:nice|good|great|cool)[- ]to[- ]haves?(?: (?:skills|requirements|experience))?|nice[- ]to[- ]have.{0,25}"
             r"|(?:it |this |what |that )?(?:will|would|['’]ll|['’]d) be (?:considered )?(?:as )?(?:a |an )?(?:\w+ )?(?:plus|advantage|bonus|asset)(?: if you.{0,20})?"
             r"|(?:as )?(?:an? )?(?:big |huge |real )?(?:plus|plus(?:s)?es|bonus|bonus points?|bonus skills?|extra points?|advantages?)(?: (?:if|for).{0,30})?"
             r"|(?:preferred|desired|desirable|optional|additional)(?: (?:skills?|qualifications?|experience|requirements?|knowledge))*|even better if.{0,20}"
             r"|what (?:would|will) (?:make you|help you|set you).{0,30}|(?:будет |большим |станет )*плюсом(?: будет)?|желательно.{0,20}|преимущества?(?:ми)?(?: будет| будут)?"),
    ("offer", r"(?:what )?(?:we|the company|company|they)(?:['’]ll| can| will)? offers?(?: you)?|(?:our |the |your )?(?:benefits|perks)(?: (?:and|&) \w+)?|benefits.{0,20}"
              r"|why (?:join|work|you|us|we).{0,40}|why .{0,30}\?|what(?:['’]s| is) in it for you\??|what you(?:['’]ll| will| can)? (?:get|gain|receive|expect)(?! to).{0,20}"
              r"|(?:compensation|salary|pay)(?: .{0,30})?|(?:our |working |employment )?conditions(?: of work)?|we provide(?: you)?(?: with)?|how we work|(?:our |the )?(?:hiring|interview|recruitment|selection|application) (?:process|steps|stages)|how to apply"
              r"|(?:что )?(?:мы )?предлагаем|условия(?: работы)?|мы даем|мы даём"),
    ("work", r"(?:(?:key|main|your|job|core|the|primary|daily) )*(?:responsibilit(?:y|ies)|duties|tasks?|role|mission|job|position)(?: (?:and|&) \w+)?"
             r"|what you(?:['’]ll| will|['’]re going to)?(?: be)?(?: actually)? (?:do|doing|work on|working on|own|build)(?: .{0,25})?|what you(?:['’]ll| will) get to do"
             r"|(?:your |a |our )*(?:typical )?day[- ]to[- ]day(?: .{0,20})?|(?:(?:our|the|your|main|current|core) )*(?:day-to-day )?(?:tech(?:nology|nical)? ?)?(?:stack|technologies|tools?)(?: (?:we use|you.{0,20}))?"
             r"|about the (?:job|role|position|team|project)|(?:job|role|project|position) (?:description|overview|summary|purpose)|in this role.{0,30}|how you(?:['’]ll| will).{0,30}"
             r"|(?:основные |ваши )?(?:обязанности|задачи)|чем (?:предстоит|вы|нужно).{0,30}|что (?:предстоит|нужно) делать|(?:наш )?стек(?: технологий)?"),
    ("must", r"(?:(?:key|main|basic|minimum|required|mandatory|technical|job|core|essential|our|your|the|professional|general|hard|soft) )*"
             r"(?:requirements?|qualifications?|must[- ]haves?|skills?|skill ?sets?|profile|experience|competenc(?:y|ies)|expertise|knowledge)(?:(?: |, ?| ?& ?| ?/ ?)(?:and|requirements?|qualifications?|skills?|experience|knowledge|abilities|expertise))*"
             r"|what (?:you(?:['’]ll| will)? (?:bring|need|have)|we(?:['’]re| are)? (?:look(?:ing)? for|expect|need|require|want|value))(?: .{0,30})?|you(?:['’]ll)? (?:have|bring|are|need|must have|should have)"
             r"|who (?:you are|we(?:['’]re| are) looking for)|about you|(?:who )?(?:we(?:['’]re| are)) looking for(?: .{0,40})?|(?:our |the )?(?:ideal |perfect )?candidate(?: .{0,30})?|to (?:succeed|be successful).{0,40}|you might be.{0,30}|must[- ]haves?"
             r"|(?:основные |наши |обязательные )?требования(?: к .{0,20})?|(?:что )?(?:мы |для нас )?(?:ожидаем|ждем|ждём|важно)(?: от .{0,15})?|что (?:нужно|важно).{0,20}|необходимо|наши ожидания"),
    ("about", r"about(?: (?!you\b|the (?:job|role|position|team|project)).{2,40})|who we are|our (?:company|story|mission|values|culture|clients?|team)|(?:the )?company(?: (?:description|overview))?|equal opportunit.{0,40}|diversity.{0,40}|о (?:компании|нас)"),
]]
_LEADIN = re.compile(r"(?:requir|must|qualif|looking for|skill ?set|you (?:need|have|bring)|требован)", re.I)

_OPTIONAL = re.compile(r"\b(?:(?:is|are|be|as|будет|станет)\s+)?(?:considered\s+)?(?:an?\s+)?(?:\w+\s+)?(?:\b(?<!surplus )(?<!\d )plus(?:es)?\b(?!\s*\d| years)|\ban? (?:\w+ )?(?:advantage|bonus|asset)\b|\bplus points?\b)"
                       r"|\bnice[- ]to[- ]have\b|\b(?:good|great)[- ]to[- ]have\b|\bprefer(?:red|ably)\b|\bdesirable\b|\bideally\b|\boptional(?:ly)?\b|\bnot (?:a must|mandatory|obligatory)\b|\bпреимуществ\w+|\bплюсом\b|\bжелательн\w+", re.I)
_NOT = re.compile(r"\b(?:not|no|isn['’]t|aren['’]t|never)\b(?:\s+\w+){0,3}?\s+(?:required|needed|necessary|expected)\b|\bno (?:need|prior|previous)\b|\bdon['’]t (?:need|require|worry|expect)\b|\bне (?:требуется|нужн\w+|обязательн\w+)", re.I)
_CUT = re.compile(r"(?<=[.!?;…])\s+(?=[^\s\w]*[A-ZА-ЯЁ0-9])|;\s*|\s*[•●▪◦‣⁃·✔✅]\s*|\s+[–—]\s+(?=[A-ZА-ЯЁ])")
_OR = re.compile(r"/|\\|\bor\b|\bили\b|\bи/или\b", re.I)
_ANY = re.compile(r"\bor (?:similar|equivalents?|comparable|other|another|any|alike)|\bsimilar\b|\bsuch as\b|\be\.? ?g\b|\bfor example\b|\blike\b|\b(?:one|any|some) of\b|\betc\b|\bor\b|\bили\b|\bнапример\b|\bаналог\w*", re.I)


def _head(line: str) -> tuple[str, int] | None:
    """(which part starts here, where its first words are), or None for a normal line."""
    a = re.match(r"[\W_]*", line).end()
    rest = line[a:]
    colon = rest.find(":")
    if 0 < colon <= 200:
        label, after = rest[:colon].strip(" *_#"), a + colon + 1
        if len(label) <= 70:
            for kind, rx in _HEADS:
                if rx.fullmatch(label):
                    return kind, after
        if not line[after:].strip() and _LEADIN.search(label):     # "… the following minimum required skills:"
            return "must", after
    label = rest.strip(" *_#")
    if label and len(label) <= 80:
        for kind, rx in _HEADS:
            if rx.fullmatch(label):
                return kind, len(line)
    return None


def _pieces(line: str, start: int) -> list[tuple[int, int]]:
    """Sentences and points, because "SQL is a must. dbt is a plus." is two wishes."""
    out, a = [], start
    for m in _CUT.finditer(line, start):
        out.append((a, m.start()))
        a = m.end()
    return [(x, y) for x, y in out + [(a, len(line))] if line[x:y].strip()]


def _optional(piece: str, hits: list[dict]) -> set[int]:
    """Which of the names in this piece are only nice to have. "SQL, dbt (a plus)" means dbt."""
    m = _OPTIONAL.search(re.sub(r"take advantage", "take_advantage", piece, flags=re.I))
    if not m:
        return set()
    for p in re.finditer(r"\([^()]*\)", piece):
        if p.start() < m.start() < p.end():
            inside = {i for i, h in enumerate(hits) if p.start() < h["a"] < p.end()}
            before = [i for i, h in enumerate(hits) if h["b"] <= p.start()]
            return inside or set(before[-1:])
    return set(range(len(hits)))


@functools.lru_cache(maxsize=MOST_ADS + 50)
def read(text: str) -> dict:
    """The lines of an ad, with every name that the game knows, and the part that each line belongs to."""
    lines, pieces, wants, mode, heads = [], [], [], None, set()
    for n, raw in enumerate(text.replace("\u00a0", " ").splitlines()):
        line, start = raw.rstrip(), 0
        head = _head(line)
        if head:
            mode, start = head
            heads.add(mode)
        marks = []
        for a, b in _pieces(line, start):
            inside = _head(line[a:b]) if a > start or not head else None      # "… Nice to have: Kafka. We offer: …" in one long line
            if inside and a + inside[1] < b:
                mode, a = inside[0], a + inside[1]
                heads.add(mode)
            piece = line[a:b]
            pieces.append({"text": piece.strip(" -–—*•\t"), "part": mode, "line": n})
            if _NOT.search(piece):
                continue
            hits = _find(_TOOLS, piece)
            maybe = _optional(piece, hits)
            for i, h in enumerate(hits):
                h.update(line=n, part="nice" if i in maybe else mode, word=piece[h["a"]:h["b"]])
            if mode not in ("offer", "about"):
                wants += _together(piece, hits)
                marks += [{"a": a + h["a"], "b": a + h["b"], "id": h["id"]} for h in hits]
        lines.append({"text": line, "head": bool(head), "part": mode, "marks": marks})
    # Text without a heading, or before the first one: if nothing else says "you need this", it does.
    unclear = "work" if "must" in heads else "must"
    for w in wants:
        w["part"] = w["part"] or unclear
    for x in pieces + lines:
        x["part"] = x["part"] or unclear
    return {"lines": lines, "pieces": pieces, "wants": _merge(wants)}


def _together(piece: str, hits: list[dict]) -> list[dict]:
    """Names that stand for the same wish: in "Airflow, Dagster or similar", one of the two is enough."""
    out = []
    families: dict[str, list] = {}
    for h in hits:
        families.setdefault(M.SKILL[h["id"]].get("family") or h["id"], []).append(h)
    for same in families.values():
        named = [h for h in same if not h["wide"]]
        use = named or same                                    # "a BI tool (Tableau)" asks for Tableau
        ids = list(dict.fromkeys(h["id"] for h in use))
        between = [piece[x["b"]:y["a"]] for x, y in zip(use, use[1:])]
        either = len(ids) > 2 or len(ids) == 2 and (any(_OR.search(t) for t in between) or _ANY.search(piece))
        for group in [ids] if either else [[i] for i in ids]:
            mine = [h for h in use if h["id"] in group]
            out.append({"ids": group, "part": min((h["part"] or "" for h in mine), key=lambda p: ["must", "work", "", "nice"].index(p)) or None,
                        "words": list(dict.fromkeys(h["word"] for h in mine))})
    return out


def _merge(wants: list[dict]) -> list[dict]:
    """One wish for each thing, however often the ad names it. "Must" is stronger than "nice", and "nice" says more than a list of tools."""
    out: list[dict] = []
    for w in wants:
        same = [x for x in out if set(x["ids"]) & set(w["ids"])]
        for x in same:
            out.remove(x)
        every = same + [w]
        parts = {x["part"] for x in every}
        out.append({"ids": list(dict.fromkeys(i for x in every for i in x["ids"])), "words": list(dict.fromkeys(t for x in every for t in x["words"])),
                    "part": next(p for p in ("must", "nice", "work") if p in parts)})
    return out


# ---------------------------------------------------------------- reading: place, years, languages, money

_NUMBER = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "ten": 10}
_YEARS = re.compile(r"(?<![\d.,])(\d{1,2}|" + "|".join(_NUMBER) + r")\s*(?:\+|\s?(?:-|–|—|to)\s?\d{1,2}\s*\+?)?\s*(?:full )?(?:years?|yrs?|лет|года?)\b", re.I)
_HISTORY = re.compile(r"years? (?:in|on) the market|years? (?:ago|old)|(?:for|over|past|last|next) (?:the )?(?:more than |over |past |last |next )*\w+\+? years?|\bfounded\b|years? of (?:history|growth|success)|на рынке", re.I)
_WORKED = re.compile(r"experience|\bexp\b|hands[- ]on|work(?:ed|ing)|background|опыт|\bin (?:data|software|IT|QA|a similar)\b", re.I)
_LANGS = r"English|German|French|Polish|Spanish|Portuguese|Dutch|Italian|Ukrainian|Russian|Czech|Greek|Hebrew|Turkish|Swedish|Danish|Norwegian|Finnish|Hungarian|Romanian|Bulgarian|Armenian|Georgian|Английский|английск\w+"
_LEVELS = r"native|fluen\w+|proficien\w+|[ABC][12]\+?|upper[- ]?intermediate|intermediate|advanced|excellent|very good|strong|good|professional|working|свободн\w+"
_LANG = re.compile(rf"\b({_LANGS})\b", re.I)
_LANG_LEVEL = re.compile(rf"\b({_LEVELS})(?!\w)", re.I)
_CASH = r"(?:[$€£₽֏]|\b(?:USD|EUR|PLN|GBP|CHF|AMD|RUB)\b)"
_AMOUNT = r"\d{1,3}(?:[ ,.]\d{3})+|\d{2,7}"
_PAY = re.compile(rf"{_CASH}\s?(?:{_AMOUNT})\s?k?(?:\s?(?:-|–|—|to)\s?{_CASH}?\s?(?:{_AMOUNT})\s?k?)?|(?:{_AMOUNT})\s?k?(?:\s?(?:-|–|—|to)\s?(?:{_AMOUNT})\s?k?)?\s?(?:{_CASH}|zł|руб)", re.I)
_NOT_PAY = re.compile(r"budget|revenue|fund|raised|turnover|customers|million|billion|\bbn\b|\d\s?M\b|learning|equipment|allowance|voucher", re.I)

_FULL = re.compile(r"\b(?:fully|100 ?%|full|completely|entirely)[- ]remote|remote[- ]first|\bremote \(?(?:100 ?%|worldwide)|work(?:ing)? from anywhere|remotely from anywhere|полностью удал\w+", re.I)
_REMOTE = re.compile(r"\bremote(?:ly)?\b(?![- ](?:sources?|servers?|sites?|systems?|desktop|sensing|control|repositor\w+|data|devices?))|work(?:ing)? from home|\bWFH\b|home[- ]office|удал[её]нн\w+|удал[её]нк\w+", re.I)
_NO_REMOTE = re.compile(r"\b(?:no|not|isn['’]t|without|non)\b(?! (?:matter|office|commut\w+)\b)[^.,;:!?]{0,25}\bremote|\bremote\b[^.,;:]{0,20}(?:\bnot\b(?! only)|n['’]t\b)|\boffice[- ](?:only|based)|\bon-?site only|5 days (?:a|per) week in", re.I)
_HYBRID = re.compile(r"\bhybrid\b(?! (?:cloud|architectures?|tables?|data|search|solutions?))|гибрид\w*", re.I)
_DAYS = re.compile(r"\b(\d|one|two|three|four)(?:\s?(?:-|–|to)\s?\d)?\s*(?:x|days?|times?)\b[^.]{0,30}\b(?:office|on-?site)|\b(?:office|on-?site)\b[^.]{0,20}?\b(\d|one|two|three|four)(?:\s?(?:-|–|to)\s?\d)?\s*(?:x|days?|times?)\b", re.I)
_HOME_DAYS = re.compile(r"\b(?:home|remote(?:ly)?)\b[^.]{0,20}?\b([1-4]|one|two|three|four)\s*(?:x|days?|times?)\b|\b([1-4]|one|two|three|four) (?:remote days?|days? (?:remote|from home|at home|of home))", re.I)
_OFFICE = re.compile(r"\bon-?site\b|\bin[- ](?:(?:the |our )?office|person)\b|\bfrom (?:the|our) office\b|в офисе", re.I)
_LIMITS = re.compile(r"\b(?:based|located|resid(?:e|ing|ents?)|living|live) (?:in|within)\b|\b(?:within|only in|across|inside|from) (?:the )?(?:EU\b|EEA|European|Europe|CIS|EMEA|LATAM|US\b|USA|UK\b)|\bEU[- ](?:only|based|friendly|citizen\w*)|\btime[- ]?zones?\b|\b(?:CET|CEST|EET|GMT|UTC|EST|PST)\b|\brelocat\w+|\bright to work\b|\bwork (?:permit|authori[sz]ation|visa)|\bvisas?\b|\bcitizen\w*|часов\w+ пояс\w*|релокац\w+", re.I)
_DEGREE = re.compile(r"\b(?:bachelor|master)(?:['’]?s)?\b|\b(?:university |college |higher )?degree\b|\b(?:BSc|MSc|B\.S\.|M\.S\.)|\bhigher education\b|высшее образование", re.I)
_BEGINNER = re.compile(r"\bentry[- ]level\b|\bgraduates?\b|\bno (?:prior |previous |work )*experience (?:is )?(?:needed|required|necessary)|\binternship\b|без опыта", re.I)
_TITLE = re.compile(r"\b(?:engineer\w*|developer|analyst|architect|scientist|DWH|ETL|consultant|specialist|tester|QA)\b|инженер|разработчик|аналитик", re.I)
_RANK = [(re.compile(p, re.I), n, t) for p, n, t in [
    (r"\bintern(?:ship)?\b|\btrainee\b|\bworking student\b|стаж[её]р", "Trainee", 0), (r"\bjunior\b|\bjr\b|\bgraduate\b|\bentry[- ]level\b", "Junior", 1),
    (r"\bstaff\b|\bprincipal\b|\bhead\b|\barchitect\b|\bdirector\b", "Staff or higher", 5), (r"\blead\b|\bteam ?lead\b", "Lead", 4), (r"\bsenior\b|\bsr\b", "Senior", 3), (r"\bmiddle\b|\bmid(?:[- ]level)?\b|\bregular\b", "Middle", 2)]]


def _short(text: str, most: int = 150) -> str:
    return text if len(text) <= most else text[:most].rsplit(" ", 1)[0] + "…"


def _years(pieces: list[dict]) -> int | None:
    out = []
    for p in pieces:
        if p["part"] in ("offer", "about", "nice") or _HISTORY.search(p["text"]) or not (p["part"] == "must" or _WORKED.search(p["text"])):
            continue
        for m in _YEARS.finditer(p["text"]):
            if not _optional(p["text"], [{"a": m.start(), "b": m.end()}]):
                n = m.group(1).lower()
                out.append(_NUMBER.get(n) or int(n))
    return max((n for n in out if n <= 20), default=None)


def _place(pieces: list[dict]) -> dict:
    texts = [p["text"] for p in pieces]
    has = lambda rx: next((m for t in texts for m in [rx.search(t)] if m), None)   # noqa: E731
    none, full, hybrid, days = has(_NO_REMOTE), has(_FULL), has(_HYBRID), has(_DAYS)
    remote, home = has(_REMOTE), has(_HOME_DAYS)
    if none:
        kind = "office" if not hybrid else "hybrid"
    elif full:
        kind = "remote"
    elif hybrid or days or home:
        kind = "hybrid"
    elif remote:
        kind = "remote"
    else:
        kind = "office" if has(_OFFICE) else None
    n = days and (days.group(1) or days.group(2)).lower()
    if not n and home and kind == "hybrid":
        h = (home.group(1) or home.group(2)).lower()
        n = str(5 - (_NUMBER.get(h) or int(h)))
    limits = list(dict.fromkeys(_short(t) for t in texts if _LIMITS.search(t)))[:3]
    where = none or full or hybrid or days or home or remote or (kind and has(_OFFICE))
    said = limits or ([_short(where.string)] if where and len(where.string.split()) > (2 if kind == "remote" else 1) else [])
    return {"kind": kind, "said": said, "both": bool(kind == "remote" and (hybrid or days)), "days": n and (_NUMBER.get(n) or int(n)), "limits": limits}


def _languages(pieces: list[dict]) -> list[str]:
    out = {}
    for p in pieces:
        if p["part"] == "offer" or re.search(r"\b(?:class(?:es)?|courses?|lessons?|speaking (?:countries|markets))\b", p["text"], re.I):
            continue
        for m in _LANG.finditer(p["text"]):
            levels = sorted(_LANG_LEVEL.finditer(p["text"]), key=lambda x: min(abs(x.start() - m.end()), abs(m.start() - x.end())) + (0 if re.match(r"[ABC][12]", x.group(1)) else 40))
            near = [x for x in levels if min(abs(x.start() - m.end()), abs(m.start() - x.end())) <= 45]
            if near or p["part"] in ("must", "nice"):
                name = "English" if m.group(1).lower().startswith("англ") else m.group(1).capitalize()
                level = near[0].group(1) if near else ""
                out.setdefault(name, name + (" " + (level.upper() if re.match(r"[ABC][12]", level, re.I) else level.lower()) if level else "") + (" (nice to have)" if p["part"] == "nice" or _OPTIONAL.search(p["text"]) else ""))
    return list(out.values())


def facts(text: str, title: str, ad: dict) -> dict:
    """What the ad says besides tools. None means that it says nothing, and that's a question for the first talk."""
    pieces = ad["pieces"]
    pay = next((m.group(0).strip() for p in pieces if not _NOT_PAY.search(p["text"]) for m in [_PAY.search(p["text"])] if m), None)
    years = _years(pieces)
    if years is None and any(_BEGINNER.search(p["text"]) for p in pieces if p["part"] not in ("about", "offer")):
        years = 0
    rank = next(({"name": n, "step": t} for rx, n, t in _RANK if rx.search(title)), None)
    degree = next((p for p in pieces if p["part"] not in ("about", "offer") and _DEGREE.search(p["text"]) and not _NOT.search(p["text"])), None)
    return {"place": _place(pieces), "years": years, "rank": rank, "languages": _languages(pieces), "pay": pay,
            "degree": degree and ("open" if degree["part"] == "nice" or re.search(r"\bor\b.{0,40}\b(?:experience|equivalent)|equivalent", degree["text"], re.I) or _OPTIONAL.search(degree["text"]) else "asked")}


def _guess(text: str) -> tuple[str, str]:
    """The name of the job and of the company, if the ad makes it easy. The player can change both."""
    lines = [x.strip(" -–—*•#\t") for x in text.splitlines() if x.strip()]
    first = [x if len(x) <= 100 else re.split(r"(?<=[.!?])\s", x)[0].rstrip(".") for x in lines[:12]]
    title = next((x for x in first if len(x) <= 100 and _TITLE.search(x) and not x.endswith((".", ":")) and not re.match(r"(?:we|our|you|the|as|this|in)\b", x, re.I) and not _head(x)), "")
    title = re.sub(r"\s*[(\[](?:[mfwdxhn]\s?[/|]\s?){1,3}[mfwdxhn][)\]]|\s*\(all genders\)", "", title, flags=re.I)      # "Data Engineer (m/f/d)"
    company = ""
    m = re.match(r"(.*?)\s+(?:at|@)\s+([A-ZА-Я][\w&.'’-]*(?: (?:& )?[A-ZА-Я][\w&.'’-]*){0,3})\s*$", title)
    if m:
        title, company = m.group(1), m.group(2)
    if not company:
        m = re.search(r"^(?:Company(?: name)?|Employer|Компания) ?: *([A-ZА-Я0-9][\w&.'’ -]{1,50}?)\s*$", text, re.M) or re.search(r"^(?:About|О компании) (?!Us\b|You\b|The\b)([A-ZА-Я][\w&.'’-]*(?: [A-ZА-Я][\w&.'’-]*){0,2})\s*$", text, re.M) or \
            re.search(r"^([A-ZА-Я][\w&.'’-]*(?: [A-Z][\w&.'’-]*){0,2}) is (?:looking|hiring|seeking|searching|an? |the |one of )", text, re.M)
        company = m.group(1) if m and m.group(1).lower() not in ("this", "it", "there", "what", "who", "our", "your", "here", "remote", "english") else ""
    return title[:100].strip(), company[:60].strip()


# ---------------------------------------------------------------- comparing it with the player

def _level(mid: str) -> int:
    return MISSIONS[mid]["level"] if isinstance(MISSIONS[mid].get("level"), int) else int(mid.split(".")[0])


def _state(sid: str, done: set, known: set) -> dict:
    """show: it's proved. near: something close is proved. soon: the course teaches it. later: something close comes in the course. new: neither."""
    x = M.SKILL[sid]
    if sid in known:
        return {"state": "show", "how": "job"}
    base = x if "tasks" in x else M.SKILL.get(x.get("like", ""))
    if base is None:
        return {"state": "new", "how": None}
    ready = base["id"] in known or all(t in done for t in base["tasks"])
    out = {"level": max(_level(t) for t in base["tasks"]), "how": "course", "started": any(t in done for t in base["tasks"])}
    if base is x:
        return {**out, "state": "show" if ready else "soon"}
    return {**out, "state": "near" if ready else "later"}


def _best(ids: list[str], done: set, known: set) -> tuple[str, dict]:
    """One of these is enough, so the best one counts."""
    return min(((i, _state(i, done, known)) for i in ids), key=lambda x: (ORDER.index(x[1]["state"]), x[1].get("level", 99)))


def _score(wants: list[dict], done: set, known: set) -> int:
    total = sum(WEIGHT[w["part"]] for w in wants)
    got = sum(WEIGHT[w["part"]] * VALUE.get(_best(w["ids"], done, known)[1]["state"], 0) for w in wants)
    return round(100 * got / total) if total else 0


def _row(want: dict, done: set, known: set) -> dict:
    best, state = _best(want["ids"], done, known)
    x = M.SKILL[best]
    base = x if "tasks" in x else M.SKILL.get(x.get("like", ""), {})
    out = {"id": best, "ids": want["ids"], "name": " or ".join(M.SKILL[i]["name"] for i in [best] + [i for i in want["ids"] if i != best][:2]), "part": want["part"], "words": want["words"][:4], **state,
           "tasks": [{"id": t, "title": MISSIONS[t]["title"], "done": t in done} for t in base.get("tasks", [])],
           "like": base.get("name") if base and base is not x else None, "say": x.get("say"), "what": x.get("what"), "start": x.get("start"), "mine": best in known}
    if best not in known and base and base["id"] in known and base is not x:
        out["say"] = f"I haven't worked with {x['name']} yet. I use {base['name']} at work, and the ideas behind both are the same."
        out["how"] = "job"
    return out


def _upto(done: set, level: int) -> set:
    return done | {m["id"] for lvl in LEVELS if lvl["id"] <= level for m in lvl["missions"]}


def _road(score, done: set) -> list[dict]:
    """How this looks today, and after each level that isn't finished yet."""
    out = [{"level": None, "name": "Today", "pct": score(done)}]
    for lvl in LEVELS:
        if any(m["id"] not in done for m in lvl["missions"]):
            out.append({"level": lvl["id"], "name": lvl["name"], "pct": score(_upto(done, lvl["id"]))})
    return out


def _verdict(pct: int, fact: dict, years: int | None, wants: list[dict]) -> dict:
    rank, need = (fact["rank"] or {}).get("step", 2), fact["years"]
    if not wants:
        return {"tone": "calm", "title": "No tools in this ad", "text": "Did you copy all of it? If yes, it's more about the company than about the work. Ask them what you'd do all day."}
    if rank >= 3 or (need or 0) >= 5:
        return {"tone": "calm", "title": "A map, not a target", "text": "This one is for somebody with more years in the job. Read what they do all day, and look for a job at the same company that asks for fewer."}
    if pct >= 60:
        if need and years is not None and need - years >= 2:
            return {"tone": "good", "title": "Apply, and talk about the work", "text": f"They ask for {need} years, and you have {years}. The number of years is a wish. What you can show is the stronger argument, so put it at the top of your CV."}
        if pct >= 95:
            return {"tone": "good", "title": "Apply today", "text": "You can show everything that they name. That's rare, so don't wait for a better day."}
        return {"tone": "good", "title": "Apply for this one", "text": "You can show most of what they need. Nobody has everything on a list like this, and they know it."}
    if pct >= 35:
        return {"tone": "gold", "title": "Worth a try", "text": "You can show a good part. If you like the company, apply, and be open about what's still missing. One talk with a company teaches you more than ten ads."}
    return {"tone": "calm", "title": "Not yet, and now you know why", "text": "Keep it as a goal. The steps below show after which level this ad starts to fit you."}


def _questions(fact: dict, text: str) -> list[dict]:
    out = [{"q": ask, "why": f"\"{m.group(0)}\": {means}"} for rx, means, ask in _BETWEEN for m in [rx.search(text)] if m]
    place, asks = fact["place"], {x["q"] for x in out}
    if not fact["pay"] and "What's the range for this role?" not in asks:
        out.append({"q": "What's the range for this role?", "why": "The ad doesn't name a number. It's normal to ask that in the first talk."})
    if place["kind"] is None:
        out.append({"q": "Can I work from home, and how many days?", "why": "The ad doesn't say where you'd work."})
    elif place["kind"] == "hybrid" and not place["days"]:
        out.append({"q": "How many days in the office, and who chooses them?", "why": "\"Hybrid\" can be one day a month, or four days a week."})
    elif place["kind"] == "remote" and not place["limits"]:
        out.append({"q": "From which countries can I work?", "why": "\"Remote\" often has a border, because of taxes and time zones."})
    return out[:5] + [{"q": q, "why": ""} for q in M.ALWAYS]


# ---------------------------------------------------------------- the save file

def _today() -> dt.date:
    return game._today()


def _mine(s: dict) -> dict:
    return s["jobs"]


def _ad(s: dict, n: int) -> dict:
    ad = next((a for a in _mine(s)["ads"] if a["id"] == n), None)
    if ad is None:
        raise GameError("This ad isn't here anymore.")
    return ad


def _wait(ad: dict) -> int | None:
    """Days without an answer, if that's too many."""
    if ad["status"] != "sent":
        return None
    days = (_today() - dt.date.fromisoformat(ad["changed"])).days
    return days if days >= ASK_AGAIN else None


def _you(s: dict) -> tuple[set, set]:
    return set(s["completed"]) & set(MISSIONS), set(_mine(s)["known"]) & set(M.SKILL)


def _brief(s: dict, ad: dict) -> dict:
    done, known = _you(s)
    r = read(ad["text"])
    f = facts(ad["text"], ad["title"], r)
    states = [_best(w["ids"], done, known)[1]["state"] for w in r["wants"]]
    return {k: ad[k] for k in ("id", "title", "company", "status", "added", "changed", "example")} | {
        "pct": _score(r["wants"], done, known), "show": states.count("show"), "near": states.count("near"), "total": len(states),
        "place": f["place"]["kind"], "days": f["place"]["days"], "years": f["years"], "wait": _wait(ad)}


def _wanted(s: dict) -> dict | None:
    """What the player's own ads ask for, counted. The example isn't a real ad."""
    done, known = _you(s)
    ads = [read(a["text"])["wants"] for a in _mine(s)["ads"] if not a["example"]]
    if not ads:
        return None
    count: dict[str, dict] = {}
    for wants in ads:
        for i, part in {i: w["part"] for w in wants for i in w["ids"]}.items():
            c = count.setdefault(i, {"ads": 0, "must": 0})
            c["ads"] += 1
            c["must"] += part == "must"
    top = sorted(count, key=lambda i: (-count[i]["ads"], -count[i]["must"], ORDER.index(_state(i, done, known)["state"]), M.SKILL[i]["name"]))[:14]
    full = [w for w in ads if w] or ads

    def score(d: set) -> int:
        return round(sum(_score(w, d, known) for w in full) / len(full))
    return {"ads": len(ads), "skills": [{"id": i, "name": M.SKILL[i]["name"], **count[i], **_state(i, done, known)} for i in top], "road": _road(score, done)}


def _market(done: set, known: set) -> dict:
    """The same picture for the ads of a whole month, for players who haven't saved any yet."""
    counted = [x for x in M.SKILLS if x["share"]]
    total = sum(x["share"] for x in counted)

    def score(d: set) -> int:
        return round(100 * sum(x["share"] * VALUE.get(_state(x["id"], d, known)["state"], 0) for x in counted) / total)
    top = sorted(counted, key=lambda x: (-x["share"], x["name"]))[:16]
    return {**M.STUDY, "skills": [{"id": x["id"], "name": x["name"], "share": x["share"], **_state(x["id"], done, known)} for x in top], "road": _road(score, done)}


def overview() -> dict:
    with LOCK:
        s = load()
    done, known = _you(s)
    return {"ads": [_brief(s, a) for a in reversed(_mine(s)["ads"])], "status": STATUS, "wanted": _wanted(s), "market": _market(done, known),
            "years": _mine(s)["years"],
            "ask": [{"id": i, "name": M.SKILL[i]["name"], "on": i in known, "more": i not in M.COMMON} for i in dict.fromkeys(
                [*M.COMMON, *(x["id"] for x in sorted(M.SKILLS, key=lambda x: -(x["share"] or 0)) if x["share"] or x["id"] in known)])]}


def view(n: int) -> dict:
    with LOCK:
        s = load()
    return _page(s, _ad(s, n))


def _page(s: dict, ad: dict) -> dict:
    done, known = _you(s)
    r = read(ad["text"])
    f = facts(ad["text"], ad["title"], r)
    rows = [_row(w, done, known) for w in r["wants"]]
    rows.sort(key=lambda x: (["must", "work", "nice"].index(x["part"]), ORDER.index(x["state"]), x.get("level", 99)))
    pct = _score(r["wants"], done, known)
    asked = {h["id"] for p in r["pieces"] if p["part"] not in ("offer", "about") for h in _find(_ABOUT, p["text"])}
    stories = s["live"]["talk"]["stories"]
    about = [{"id": x["id"], "name": x["name"], "text": x["text"], "stories": [{"id": i, "title": ITEM[i]["title"], "ready": bool(stories.get(i, {}).get("ready"))} for i in x["stories"]]}
             for x in M.ABOUT if x["id"] in asked]
    lines = list(dict.fromkeys(PORTFOLIO[t]["text"] for x in rows if x["state"] == "show" and x["how"] == "course" for t in reversed([t["id"] for t in x["tasks"]]) if t in PORTFOLIO and game.built(s, t)))
    return {**{k: ad[k] for k in ("id", "title", "company", "url", "status", "added", "changed", "example")}, "wait": _wait(ad), "statuses": STATUS,
            "lines": [{k: x[k] for k in ("text", "head", "marks")} for x in r["lines"]], "facts": f, "years": _mine(s)["years"], "rows": rows, "pct": pct,
            "verdict": _verdict(pct, f, _mine(s)["years"], r["wants"]), "about": about, "questions": _questions(f, ad["text"]), "cv": lines[:6],
            "road": _road(lambda d: _score(r["wants"], d, known), done)}


def _tidy(text: str) -> str:
    """What a browser copies, without the empty space of a web page."""
    text = re.sub(r"[^\S\n]+", " ", re.sub(r"\r\n?|[\u2028\u2029]", "\n", text))
    return re.sub(r"\n{3,}", "\n\n", re.sub(r" ?\n ?", "\n", text)).strip()


def add(text: str, example: bool = False) -> dict:
    """Read an ad and keep it. The same ad twice is one ad."""
    text = M.EXAMPLE if example else _tidy(text)
    if len(text) < LEAST_TEXT:
        raise GameError("That's too short for a job ad. Copy all of it: the tasks, what they ask for, and what they offer.")
    if len(text) > MOST_TEXT:
        raise GameError("That's longer than any job ad. Did you copy the whole page? Mark only the ad, and copy that.")
    if not read(text)["wants"]:
        raise GameError("There's no tool in this text that the game knows, not even SQL. Did you copy the right part?")
    with LOCK:
        s = load()
        ads = _mine(s)["ads"]
        old = next((a for a in ads if a["text"] == text), None)
        if old:
            return {"id": old["id"], "old": True, "achievements": []}
        if len(ads) >= MOST_ADS:
            raise GameError(f"You have {MOST_ADS} ads here. Delete some old ones first.")
        before = game._unlocked_achievements(s)
        title, company = _guess(text)
        day = _today().isoformat()
        n = _mine(s)["next"]
        ad = {"id": n, "text": text, "title": title, "company": company, "url": "", "status": "saved", "added": day, "changed": day, "example": example}
        _page(s, ad)        # an ad that the game can't show never gets into the save file, where it would stop the whole list
        ads.append(ad)
        _mine(s)["next"] = n + 1
        _mine(s)["read"] += not example
        save(s)
        return {"id": n, "old": False, "achievements": _new(s, before)}


def _new(s: dict, before: set) -> list[dict]:
    return [{"id": a["id"], "name": a["name"], "desc": a["desc"]} for a in game.ACHIEVEMENTS if a["id"] in game._unlocked_achievements(s) - before]


def change(n: int, title: str | None = None, company: str | None = None, url: str | None = None, status: str | None = None) -> dict:
    with LOCK:
        s = load()
        ad, before = _ad(s, n), game._unlocked_achievements(s)
        if url is not None:
            url = url.strip()
            if url and not re.fullmatch(r"https?://[^\s\"'<>]{3,1000}", url):
                raise GameError("The address has to start with https:// (copy it from the browser).")
            ad["url"] = url
        if title is not None:
            ad["title"] = title.strip()[:100]
        if company is not None:
            ad["company"] = company.strip()[:60]
        if status is not None and status != ad["status"]:
            if status not in dict(STATUS):
                raise GameError("There's no such step.")
            ad["status"], ad["changed"] = status, _today().isoformat()
            _mine(s)["applied"] += status == "sent" and not ad["example"]
        save(s)
        new = _new(s, before)
    return {**view(n), "achievements": new}


def delete(n: int) -> dict:
    with LOCK:
        s = load()
        _mine(s)["ads"].remove(_ad(s, n))
        save(s)
    return overview()


def you(years: int | None = None, skill: str | None = None, on: bool = True) -> dict:
    """What the player brings from a job: the years with data, and tools that they use there."""
    with LOCK:
        s = load()
        if years is not None:
            if not 0 <= years <= 40:
                raise GameError("How many years is that?")
            _mine(s)["years"] = years
        if skill is not None:
            if skill not in M.SKILL:
                raise GameError("The game doesn't know this skill.")
            _mine(s)["known"] = [i for i in _mine(s)["known"] if i != skill] + ([skill] if on else [])
        save(s)
    return overview()


def summary(s: dict) -> dict:
    """The few numbers for the Career page."""
    ads = [a for a in _mine(s)["ads"] if not a["example"]]
    return {"ads": len(ads), "sent": sum(a["status"] != "saved" for a in ads), "waiting": sum(_wait(a) is not None for a in ads)}
