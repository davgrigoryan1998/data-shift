"""MatchFeed, the partner that sells football matches and odds to Playline (Level 12). Everything is made up.

    python -m datashift.tools.partner_api               # a quiet morning
    python -m datashift.tools.partner_api --match-day   # Saturday evening: many changes, and the API is busy

It's a small web server on your own computer, http://127.0.0.1:8770, and it behaves like the real ones: it wants a key, it gives
you its data in pages, and when too many questions come at once, it says no. Its documentation is at /docs.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import math
import random
import secrets
import socket
import time
from collections import deque
from pathlib import Path
from typing import Annotated, Callable, NamedTuple

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field

from ..paths import ROOT

PORT = 8770
KEY_FILE = ROOT / "data" / "feed" / "partner_key.txt"      # what the partner knows. The player's copy is in .env
MORNING = dt.datetime(2027, 3, 13, 12, 0)                  # Saturday
EVENING = dt.datetime(2027, 3, 13, 19, 0)                  # 24 matches start at the same time
MATCHES, NEW, TONIGHT = 1_234, 21, 24
BIGGEST_PAGE = 100

LEAGUES = ("Northern League", "Copa del Sol", "Lakeside Premier", "Island Cup", "Alpine Division", "Harbour League")
TOWNS = ("Riverton", "Port Alder", "Saltwick", "Montebello", "Greyhaven", "Lindqvist", "Santa Brisa", "Oakmoor", "Vesterby", "Calderon", "Ironbridge",
         "Maple Falls", "Novara Bay", "Kestrel", "Thornfield", "Duneside", "Alta Vista", "Winterhold", "Copperhill", "Marisol")
KINDS = ("United", "City", "Rovers", "Athletic", "Wanderers", "FC")


# ---------------------------------------------------------------- the data

def _z(t: dt.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _odds(r: random.Random) -> dict:
    home = round(r.uniform(1.2, 5.5), 2)
    return {"home": home, "draw": round(r.uniform(2.8, 4.6), 2), "away": round(max(1.15, 6.4 - home + r.uniform(-0.6, 0.9)), 2)}


def _match(r: random.Random, n: int, starts: dt.datetime, status: str, updated: dt.datetime) -> dict:
    home, away = r.sample(TOWNS, 2)
    score = None if status in ("scheduled", "cancelled") else {"home": min(r.randrange(5), r.randrange(6)), "away": min(r.randrange(5), r.randrange(5))}
    return {"match_id": f"M-{n:05d}", "league": r.choice(LEAGUES), "home": f"{home} {r.choice(KINDS)}", "away": f"{away} {r.choice(KINDS)}",
            "starts_at": _z(starts), "status": status, "score": score, "odds": _odds(r), "updated_at": _z(updated)}


def morning(count: int = MATCHES, seed: int = 12) -> list[dict]:
    """What the partner knows on Saturday at noon. The same list every time."""
    r = random.Random(seed)
    out = []
    for n in range(1, count + 1):
        if n <= TONIGHT:
            starts, status = EVENING, "scheduled"
        else:
            starts = MORNING + dt.timedelta(minutes=15 * r.randrange(-14 * 96, 14 * 96))
            age = MORNING - starts
            status = "cancelled" if r.random() < 0.012 else "scheduled" if age < dt.timedelta(0) else "live" if age < dt.timedelta(hours=2) else "finished"
        # Real systems save many rows in the same second, so some matches have exactly the same time.
        if status == "finished":
            updated = starts + dt.timedelta(minutes=108, seconds=10 * r.randrange(60))
        elif status == "live":
            updated = MORNING - dt.timedelta(seconds=10 * r.randrange(1, 60))
        else:
            updated = min(MORNING, starts) - dt.timedelta(seconds=10 * r.randrange(1, 40_000))
        out.append(_match(r, n, starts, status, updated))
    return out


def match_day(before: list[dict], seed: int = 13) -> list[dict]:
    """Some hours later: tonight's matches are live, many odds are different, and there are new matches."""
    r = random.Random(seed)
    out = [dict(m) for m in before]
    open_ones = [m for m in out if m["status"] in ("scheduled", "live")]
    tonight = [m for m in open_ones if m["starts_at"] == _z(EVENING)]
    others = [m for m in open_ones if m["starts_at"] != _z(EVENING)]
    for m in tonight + r.sample(others, min(len(others), 288)):
        m["odds"] = _odds(r)
        m["updated_at"] = _z(MORNING + dt.timedelta(seconds=5 * r.randrange(1, 5_000)))
        if m["starts_at"] == _z(EVENING):
            m["status"], m["score"] = "live", {"home": 0, "away": 0}
        elif m["status"] == "live":
            m["status"], m["score"] = "finished", {"home": r.randrange(4), "away": r.randrange(4)}
    for n in range(len(before) + 1, len(before) + NEW + 1):
        out.append(_match(r, n, EVENING + dt.timedelta(days=r.randrange(1, 15)), "scheduled", MORNING + dt.timedelta(seconds=5 * r.randrange(1, 5_000))))
    return out


# ---------------------------------------------------------------- the server

class Seen(NamedTuple):
    """One question that somebody asked. The game reads these lines when it tries a player's script."""
    at: float
    path: str
    params: dict
    status: int


class No(NamedTuple):
    status: int
    error: str
    message: str
    headers: dict[str, str] = {}


class Busy:
    """At most `most` questions in `seconds`. And now and then, the server has a problem of its own: at the second question of every
    visit, for example. After a quiet moment, a new visit begins. So every script meets both problems, no matter what ran before it."""
    QUIET = 10.0

    def __init__(self, most: int = 3, seconds: float = 4.0, broken: tuple[int, ...] = (2, 8)):
        self.most, self.seconds, self.broken = most, seconds, broken
        self.last = 0.0
        self.times: deque[float] = deque()
        self.count = 0

    def __call__(self, request: Request) -> No | None:
        now = time.monotonic()
        if now - self.last > self.QUIET:
            self.count = 0
        self.last = now
        while self.times and now - self.times[0] > self.seconds:
            self.times.popleft()
        if len(self.times) >= self.most:
            wait = max(1, math.ceil(self.seconds - (now - self.times[0])))
            return No(429, "too_many_requests", f"Slow down, please. Ask again in {wait} seconds.", {"Retry-After": str(wait)})
        self.times.append(now)
        self.count += 1
        if self.count in self.broken:
            return No(503, "unavailable", "We have a problem. Please try again later.")
        return None


class Score(BaseModel):
    home: int
    away: int


class Odds(BaseModel):
    home: float
    draw: float
    away: float


class Match(BaseModel):
    match_id: str = Field(examples=["M-00042"])
    league: str
    home: str
    away: str
    starts_at: str = Field(description="UTC", examples=["2027-03-13T19:00:00Z"])
    status: str = Field(description="scheduled, live, finished or cancelled")
    score: Score | None
    odds: Odds
    updated_at: str = Field(description="When this match changed for the last time. UTC", examples=["2027-03-13T11:58:40Z"])


class Page(BaseModel):
    data: list[Match]
    next_cursor: str | None = Field(description="Send this back as `cursor` to get the next page. It's `null` on the last page.")


ABOUT = """Football matches and odds. Ask with **GET**, and you get JSON.

**Your key:** send it with every question, in the header `X-API-Key`. On this page, click **Authorize** and paste it.

**Pages:** one answer has at most 100 matches. If there are more, `next_cursor` has a value.

**When we say no:** `401` no key, or a wrong one · `404` no such match · `422` a wrong parameter ·
`429` too many questions: wait as many seconds as the header `Retry-After` says · `500` and `503` our problem: try again later."""


def make_app(matches: list[dict], key: str, mood: Callable[[Request], No | None] | None = None, biggest: int = BIGGEST_PAGE) -> FastAPI:
    app = FastAPI(title="MatchFeed API", version="1.0", description=ABOUT, redoc_url=None)
    app.state.seen = seen = []
    app.state.matches = matches
    header = APIKeyHeader(name="X-API-Key", auto_error=False)

    @app.exception_handler(HTTPException)
    async def refuse(_request: Request, exc: HTTPException):
        return JSONResponse(exc.detail, status_code=exc.status_code, headers=exc.headers)

    @app.middleware("http")
    async def listen(request: Request, call_next):
        no = mood(request) if mood and request.url.path.startswith("/v1/matches") else None
        answer = JSONResponse({"error": no.error, "message": no.message}, no.status, no.headers) if no else await call_next(request)
        if request.url.path.startswith("/v1/"):
            seen.append(Seen(time.monotonic(), request.url.path, dict(request.query_params), answer.status_code))
        return answer

    def with_key(given: str | None = Depends(header)) -> None:
        if not given:
            raise HTTPException(401, {"error": "no_key", "message": "Send your key in the header X-API-Key."})
        if not secrets.compare_digest(given.encode(), key.encode()):
            raise HTTPException(401, {"error": "wrong_key", "message": "We don't know this key."})

    @app.get("/v1/status", summary="Is MatchFeed awake? (no key needed)", tags=["Start here"])
    def status() -> dict:
        return {"status": "ok"}

    @app.get("/v1/matches", summary="All matches, the oldest change first", tags=["Matches"], dependencies=[Depends(with_key)], response_model=Page)
    def list_matches(limit: Annotated[int, Query(ge=1, le=100, description="How many matches on one page")] = 50,
                     cursor: Annotated[str | None, Query(description="From `next_cursor` of the page before")] = None,
                     updated_since: Annotated[str | None, Query(description="Only matches that changed at this time or later, like `2027-03-13T12:00:00Z`")] = None):
        after = None
        if cursor:
            try:
                after = tuple(base64.urlsafe_b64decode(cursor.encode()).decode().split("|"))
                assert len(after) == 2
            except (ValueError, AssertionError):
                raise HTTPException(422, {"error": "wrong_cursor", "message": "This isn't a cursor from us."}) from None
        since = None
        if updated_since:
            try:
                t = dt.datetime.fromisoformat(updated_since)
            except ValueError:
                raise HTTPException(422, {"error": "wrong_time", "message": "updated_since must look like 2027-03-13T12:00:00Z"}) from None
            since = _z(t.astimezone(dt.timezone.utc) if t.tzinfo else t)
        rows = sorted(app.state.matches, key=lambda m: (m["updated_at"], m["match_id"]))
        rows = [m for m in rows if (not since or m["updated_at"] >= since) and (not after or (m["updated_at"], m["match_id"]) > after)]
        size = min(limit, biggest)
        page = rows[:size]
        more = len(rows) > size
        return {"data": page, "next_cursor": base64.urlsafe_b64encode(f"{page[-1]['updated_at']}|{page[-1]['match_id']}".encode()).decode() if more else None}

    @app.get("/v1/matches/{match_id}", summary="One match", tags=["Matches"], dependencies=[Depends(with_key)], response_model=Match)
    def one_match(match_id: str):
        found = next((m for m in app.state.matches if m["match_id"] == match_id), None)
        if not found:
            raise HTTPException(404, {"error": "not_found", "message": f"There's no match {match_id}."})
        return found

    return app


def my_key(file: Path = KEY_FILE) -> str:
    """The key that the partner made for Playline. It's made once, at the first start."""
    if not file.exists():
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("mf-" + secrets.token_hex(12), encoding="utf-8")
    return file.read_text(encoding="utf-8").strip()


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m datashift.tools.partner_api", description="Start MatchFeed, the partner's API.")
    parser.add_argument("--match-day", action="store_true", help="Saturday evening: many changes, and a busy server")
    args = parser.parse_args()
    import uvicorn
    with socket.socket() as s:
        s.settimeout(0.5)
        if s.connect_ex(("127.0.0.1", PORT)) == 0:
            raise SystemExit(f"\n  Something answers at http://127.0.0.1:{PORT} already. Is MatchFeed running in another terminal?\n  Stop it there with Ctrl+C first.\n")
    matches = match_day(morning()) if args.match_day else morning()
    print(f"\n  MatchFeed is running{' (match day!)' if args.match_day else ''}. Stop it with Ctrl+C.\n\n"
          f"  Documentation:  http://127.0.0.1:{PORT}/docs\n  Your API key:   {my_key()}\n", flush=True)
    uvicorn.run(make_app(matches, my_key(), Busy() if args.match_day else None), host="127.0.0.1", port=PORT, log_level="info", access_log=True)


if __name__ == "__main__":
    main()
