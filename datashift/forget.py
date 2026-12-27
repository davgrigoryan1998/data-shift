"""Looks into the copies of the players in data/forget (task 8.F): what is still known about somebody, and is everybody else still there?

For the picture in the guide, and for the check. It only reads. The player's script may be writing at the same moment, so the picture waits until
the files have been quiet for a while, and reads them again only when they've changed.
"""
from __future__ import annotations

import re
import time
from collections import Counter
from pathlib import Path
from typing import NamedTuple

from .paths import ROOT
from .tools import player_copies as data
from .tools.player_copies import NINA, PERSONAL, TUOMAS, World

QUIET = 1.5             # seconds
NAMES = {NINA: "Nina", TUOMAS: "Tuomas"}
APP, RAW, MART, LAKE, TICKETS, NEWS, ADS = "app", "raw", "mart", "lake", "tickets", "newsletter", "ad_partner"
PLACES = {
    APP: ("The app", "players", "the table `players` of the app"),
    RAW: ("Warehouse", "raw.players", "`raw.players` in the warehouse"),
    MART: ("Warehouse", "marts.best_players", "`marts.best_players` in the warehouse"),
    LAKE: ("Lake", "lake/players/", "the daily copies in `lake/players`"),
    TICKETS: ("Lake", "lake/tickets/", "the support tickets"),
    NEWS: ("Export", "newsletter.csv", "`newsletter.csv`"),
    ADS: ("Export", "ad_partner.csv", "`ad_partner.csv`"),
}


class Broken(Exception):
    """A place can't be read: the file is gone, or a table or a column has another name now."""


class Place(NamedTuple):
    lines: list[list[tuple[str, str]]]      # pieces of text. "pii" is still there, "gone" isn't, "id" and "" may stay
    left: int                               # how many rows still say something about this person


# ------------------------------------------------------------------ read

def _ask(path: Path, sql: str, columns: dict) -> list[dict]:
    import duckdb
    if not path.exists():
        raise Broken(f"`{path.name}` isn't there any more.")
    try:
        with duckdb.connect(str(path) if path.suffix == ".duckdb" else ":memory:", read_only=path.suffix == ".duckdb") as con:
            rows = con.execute(f"SELECT {', '.join(columns)} FROM {sql}").fetchall()
    except duckdb.IOException as exc:
        if "another process" in str(exc) or "lock" in str(exc).lower():
            raise Broken(f"`{path.name}` is open in another program, probably in a DuckDB terminal. Type `.quit` there.") from None
        raise Broken(f"`{path.name}` can't be read: {str(exc).splitlines()[0][:160]}") from None
    except duckdb.Error as exc:
        raise Broken(f"`{path.name}` isn't what it was: {str(exc).splitlines()[0][:160]}") from None
    return [dict(zip(columns, r)) for r in rows]


def snapshots(folder: Path) -> list[Path]:
    return sorted((folder / data.SNAPSHOTS).glob("*.parquet"))


def read(folder: Path) -> dict[str, list[dict] | str]:
    """All rows of each place, or a sentence that says why it can't be read. "lake" has the name of its file in every row."""
    t = data.TABLES
    csv = "read_csv('{}', header = true, all_varchar = true)"
    jobs = {
        APP: lambda: _ask(folder / data.APP, "players", t["players"]),
        "payments": lambda: _ask(folder / data.APP, "payments", t["payments"]),
        RAW: lambda: _ask(folder / data.WAREHOUSE, "raw.players", t["players"]),
        MART: lambda: _ask(folder / data.WAREHOUSE, "marts.best_players", t["best_players"]),
        LAKE: lambda: [{**r, "file": p.stem} for p in snapshots(folder) for r in _ask(p, f"'{p.as_posix()}'", t["players"])],
        TICKETS: lambda: _ask(folder / data.TICKETS, f"'{(folder / data.TICKETS).as_posix()}'", t["tickets"]),
        NEWS: lambda: _ask(folder / data.NEWSLETTER, csv.format((folder / data.NEWSLETTER).as_posix()), t["newsletter"]),
        ADS: lambda: _ask(folder / data.PARTNER, csv.format((folder / data.PARTNER).as_posix()), t["ad_partner"]),
    }
    out: dict[str, list[dict] | str] = {}
    for place, job in jobs.items():
        try:
            out[place] = job()
        except Broken as exc:
            out[place] = str(exc)
    return out


def listed(folder: Path) -> list[int] | str | None:
    """The numbers on the player's list. None: there's no list yet. A text says what's wrong with it."""
    import csv
    try:
        with (folder / data.LIST).open(newline="", encoding="utf-8-sig") as file:
            rows = list(csv.reader(file))
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError, csv.Error):
        return f"`{data.LIST}` can't be read."
    if not rows or "player_id" not in rows[0]:
        return f"The first line of `{data.LIST}` should be `player_id,forgotten_on`."
    at = rows[0].index("player_id")
    try:
        return [int(r[at]) for r in rows[1:] if r]
    except (ValueError, IndexError):
        return f"In `{data.LIST}`, every line under the first one starts with the number of a player."


# ------------------------------------------------------------------ one person

def pattern(person: dict) -> re.Pattern:
    """Their address and their number, however people write them."""
    found = [re.escape(person["email"])]
    if person["phone"]:
        code, number = person["phone"].split()
        found.append(rf"(?:(?:{code[1:]}|0)[ -]?)?" + "[ -]?".join(number))
    return re.compile(r"\b(?:" + "|".join(found) + r")\b", re.I)


def _cell(value, was) -> tuple[str, str]:
    """One personal detail: is it still the same as at the start?"""
    if was is None:
        return "–", ""
    return (str(value), "pii") if str(value).lower() == str(was).lower() else (str(was), "gone")


def _row(row: dict | None, was: dict, columns: tuple[str, ...], head: str) -> list[tuple[str, str]]:
    cells = [_cell(row and row[c], was[c]) for c in columns]
    return [(head, "id" if row else "gone"), *cells]


def _pieces(text: str, person: dict) -> list[str]:
    return pattern(person).split(text)


def _ticket(now: str | None, was: str, person: dict, own: bool) -> tuple[list[tuple[str, str]], bool]:
    """How a ticket looks now, and if it still says something about the person."""
    if own:
        still = bool(now) and any(len(p.strip()) > 12 and p.strip() in now for p in _pieces(was, person))
        return ([(now if still else was, "pii" if still else "gone")], still)
    now = now or ""
    still, parts, at = bool(pattern(person).search(now)), [], 0
    if still:
        for hit in pattern(person).finditer(now):
            parts += [(now[at:hit.start()], ""), (hit[0], "pii")]
            at = hit.end()
        return [*parts, (now[at:], "")], True
    hits = [m[0] for m in pattern(person).finditer(was)]
    for piece, hit in zip(_pieces(was, person), [*hits, ""]):
        parts += [(piece, ""), (hit, "gone")]
    return parts[:-1], False


def about(rows: dict, person: dict, w: World) -> dict[str, Place | str]:
    """What each place says about one person."""
    who, out = person["player_id"], {}
    for place in PLACES:
        got = rows[place]
        if isinstance(got, str):
            out[place] = got
            continue
        lines, left = [], 0
        if place in (APP, RAW, MART):
            was = person if place != MART else next((dict(zip(data.TABLES["best_players"], r)) for r in w.best_players if r[0] == who), None)
            row = next((r for r in got if r["player_id"] == who), None)
            lines = [_row(row, was, PERSONAL if place != MART else ("username",), str(who))] if was else []
        elif place == LAKE:
            mine = {r["file"]: r for r in got if r["player_id"] == who}
            days = sorted({*(str(d) for d in data.DAYS if d >= person["registered_on"]), *mine})
            lines = [[(d, "id"), *_row(mine.get(d), person, ("username", "email"), d)[1:]] for d in days]
        elif place == TICKETS:
            now = {r["ticket_id"]: r["text"] for r in got}
            for number, by, _, text in w.tickets:
                if by == who or pattern(person).search(text):
                    parts, still = _ticket(now.get(number), text, person, by == who)
                    lines.append(parts)
                    left += still
        elif place == NEWS:
            row = next((r for r in got if (r["email"] or "").strip().lower() == person["email"].lower()), None)
            was = next((r[0] for r in w.newsletter if r[0].lower() == person["email"].lower()), None)
            lines = [[_cell(row and row["email"], was)]] if was else []
        else:
            key = data.md5(person["email"])
            row = next((r for r in got if r["email_md5"] == key), None)
            lines = [[_cell(row and key, key)]]
        if place != TICKETS:
            left = sum(any(kind == "pii" for _, kind in line) for line in lines)
        out[place] = Place(lines, left)
    return out


# ------------------------------------------------------------------ everybody else

def _count(rows: list[tuple]) -> Counter:
    return Counter(tuple("" if v is None else str(v) for v in r) for r in rows)


def others(rows: dict, gone: list[dict], w: World) -> dict[str, str]:
    """{place: a sentence}, wherever somebody has lost something who shouldn't. `gone` are the people who may be missing or empty."""
    ids, out = {p["player_id"] for p in gone}, {}

    def compare(place: str, now: list[tuple], was: list[tuple], what: str) -> None:
        a, b = _count(was), _count(now)
        lost, new = sum((a - b).values()), sum((b - a).values())
        if lost and not now:
            out[place] = f"{PLACES[place][2][0].upper()}{PLACES[place][2][1:]}: nothing is in there any more."
        elif lost > new:
            out[place] = f"{PLACES[place][2][0].upper()}{PLACES[place][2][1:]}: {lost - new:,} {what if lost - new > 1 else what.removesuffix('s')} of other people {'are' if lost - new > 1 else 'is'} gone."
        elif new > lost:
            out[place] = f"{PLACES[place][2][0].upper()}{PLACES[place][2][1:]}: {new - lost:,} {what} are there that weren't there before. Is something written twice?"
        elif lost:
            out[place] = f"{PLACES[place][2][0].upper()}{PLACES[place][2][1:]}: {lost:,} {what if lost > 1 else what.removesuffix('s')} of other people {'have' if lost > 1 else 'has'} changed."

    ok = {k: v for k, v in rows.items() if not isinstance(v, str)}
    for place in (APP, RAW):
        if place in ok:
            compare(place, [tuple(r.values()) for r in ok[place] if r["player_id"] not in ids], [r for r in w.players if r[0] not in ids], "rows")
    if APP in ok:
        for p in gone:
            row = next((r for r in ok[APP] if r["player_id"] == p["player_id"]), None)
            if not row:
                out.setdefault(APP, f"The row of {p['player_id']} is gone from the app, but the payments still point to it. Empty the row with `UPDATE`, and don't delete it.")
            elif (row["country"], row["registered_on"]) != (p["country"], p["registered_on"]):
                out.setdefault(APP, f"In the app, the country and the day of the registration of {p['player_id']} should stay. They don't say who it was.")
    if "payments" in ok and _count([tuple(r.values()) for r in ok["payments"]]) != _count(w.payments):
        out["payments"] = "The payments of the app aren't complete any more. The law wants them for five years, so they stay, with the number of the player."
    if MART in ok:
        compare(MART, [tuple(r.values()) for r in ok[MART] if r["player_id"] not in ids], [r for r in w.best_players if r[0] not in ids], "rows")
    if LAKE in ok:
        files = {r["file"] for r in ok[LAKE]}
        was = [(*r, str(d)) for d in (*data.DAYS, *([data.AFTER] if str(data.AFTER) in files else [])) for r in w.players if r[0] not in ids and r[7] <= d]
        compare(LAKE, [tuple(r.values()) for r in ok[LAKE] if r["player_id"] not in ids], was, "rows")
    if TICKETS in ok:
        now, mine = {r["ticket_id"]: tuple(r.values()) for r in ok[TICKETS]}, []
        was = []
        for t in w.tickets:
            if t[1] in ids:
                now.pop(t[0], None)
                continue
            hits = [p for p in gone if pattern(p).search(t[3])]
            if hits and t[0] in now:                      # the words around the address have to stay
                text, at = now[t[0]][3] or "", 0
                for piece in _pieces(t[3], hits[0]):
                    word = piece.strip(" +(")
                    at = text.find(word, at) if at >= 0 else at
                if at >= 0:
                    now.pop(t[0])
                    continue
            was.append(t)
        mine = list(now.values())
        compare(TICKETS, mine, was, "tickets")
        lost = {t[0] for t in was if t[1] is None} - {r[0] for r in mine}
        if len(lost) > 5:
            out[TICKETS] = f"The tickets of people without an account are gone ({len(lost)}). Their `player_id` is empty, and `<>` is never true for an empty value. Use `CASE`, like in step 6, or `IS DISTINCT FROM`."
    emails = {p["email"].lower() for p in gone}
    if NEWS in ok:
        compare(NEWS, [tuple(r.values()) for r in ok[NEWS] if (r["email"] or "").lower() not in emails], [r for r in w.newsletter if r[0].lower() not in emails], "readers")
    if ADS in ok:
        keys = {data.md5(e) for e in emails}
        compare(ADS, [tuple(r.values()) for r in ok[ADS] if r["email_md5"] not in keys], [r for r in w.ad_partner if r[0] not in keys], "rows")
    return out


# ------------------------------------------------------------------ for the page

_last: dict = {"mark": None, "rows": None, "folder": ""}


def _mark(folder: Path) -> tuple | None:
    """Which files there are, and when they were written. None: somebody is writing just now."""
    files = [folder / n for n in (data.APP, data.WAREHOUSE, data.TICKETS, data.NEWSLETTER, data.PARTNER, data.LIST)] + snapshots(folder)
    mark = []
    for f in files:
        try:
            s = f.stat()
        except OSError:
            continue
        mark.append((f.name, s.st_mtime_ns, s.st_size))
    newest = max((m[1] for m in mark), default=0) / 1e9
    return None if 0 <= time.time() - newest < QUIET else (str(folder), *mark)


def _names(places: list[str]) -> str:
    said = [PLACES[p][2] for p in places]
    return said[0] if len(said) == 1 else f"{', '.join(said[:-1])} and {said[-1]}"


def _say(who: int, places: dict, lost: dict[str, str], on_list, back: bool) -> tuple[str, str, bool | None]:
    """The two sentences below the picture. The last value: is something wrong? None: nothing has happened yet."""
    name = NAMES[who]
    broken = [v for v in places.values() if isinstance(v, str)]
    if broken:
        return "One of the files can't be read", broken[0], True
    if lost:
        return "Somebody else has lost something", f"{next(iter(lost.values()))} `python -m datashift.tools.player_copies` writes everything again, as at the start.", True
    left, clean = [p for p in (*PLACES, APP)[1:] if places[p].left], [p for p, v in places.items() if not v.left]
    if back and left:
        return f"{name} is back", f"The backup and the night's load have brought the details back, to {len(left)} places. Now your script has to go through your list.", True
    if not clean:
        return f"All seven places know {name}", "The bright words say who it is. When your script has deleted them, there's only a bar.", None
    if left:
        return f"{'One place still knows' if len(left) == 1 else f'{len(left)} places still know'} {name}", f"Next: {_names(left)}.", None
    if isinstance(on_list, list) and who in on_list:
        return f"{name} is forgotten", "Only the number, the country and the payments are left. And if a backup brings the details back, your list knows it.", False
    return f"{name} is forgotten, for now", "The backup still has every detail. In step 8, your list makes sure that nobody comes back with it.", False


def picture() -> dict:
    """For the page: what each place says about Nina and Tuomas now. "busy" means that the page should ask again in a moment."""
    folder = ROOT / data.FOLDER
    if not (folder / data.APP).exists():
        return {"ready": False}
    mark = _mark(folder)
    if mark is not None and mark != _last["mark"]:
        rows = read(folder)
        _last.update(mark=mark if not any(isinstance(v, str) for v in rows.values()) else None, rows=rows, folder=str(folder))
    rows = _last["rows"]
    if rows is None or not _last["folder"] == str(folder):
        return {"ready": True, "busy": True}
    w = data.world()
    on_list, back = listed(folder), (folder / data.SNAPSHOTS / f"{data.AFTER}.parquet").exists()
    people, everybody = {}, [w.people[p] for p in NAMES]
    seen = {p: about(rows, w.people[p], w) for p in NAMES}
    # Who isn't touched yet still counts as somebody who shouldn't lose anything
    gone = [w.people[p] for p in NAMES if any(not isinstance(v, str) and not v.left for v in seen[p].values())]
    lost = others(rows, gone or everybody, w)
    for p, name in NAMES.items():
        title, note, bad = _say(p, seen[p], lost, on_list, back)
        people[p] = {"name": name, "title": title, "note": note, "bad": bad, "places": [
            {"id": k, "where": PLACES[k][0], "what": PLACES[k][1], **({"error": v} if isinstance(v, str) else {"lines": v.lines, "left": v.left})}
            for k, v in seen[p].items()]}
    return {"ready": True, "people": people, "listed": [p for p in NAMES if isinstance(on_list, list) and p in on_list], "back": back, "busy": mark is None}
