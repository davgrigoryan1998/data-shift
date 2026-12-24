"""Playline's app on a match evening: it sends every bet to your Kafka, in the topic `bets` (Level 12). Everything is made up.

    python -m datashift.tools.live_bets first-half    # 19:00 to 19:45, in 45 seconds
    python -m datashift.tools.live_bets second-half   # 20:00 to 20:45
    python -m datashift.tools.live_bets extra-time    # 20:45 to 21:15, and some very late phones
    python -m datashift.tools.live_bets new-app       # the incident: Sunday, with a new version of the app

Every part has the same bets each time. Like many real apps, this one promises "at least once": when it isn't sure if a bet
arrived, it sends it again. Some phones have a bad connection, so their bets arrive some minutes late.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import random
import time
from typing import NamedTuple

from . import partner_api

TOPIC = "bets"
PER_MINUTE = 100
SECONDS_PER_MINUTE = 1.0            # one minute of the match takes one second


class Part(NamedTuple):
    start: dt.datetime
    minutes: int
    first_id: int


PARTS = {
    "first-half": Part(dt.datetime(2027, 3, 13, 19, 0), 45, 100_000),
    "second-half": Part(dt.datetime(2027, 3, 13, 20, 0), 45, 200_000),
    "extra-time": Part(dt.datetime(2027, 3, 13, 20, 45), 30, 300_000),
    "new-app": Part(dt.datetime(2027, 3, 14, 15, 0), 45, 400_000),
}
VERY_LATE = 7                       # bets of the first half that arrive in extra time
COMMAS, BROKEN = 0.03, 14           # in new-app: "12,50" as text, and messages that nobody can repair


class Message(NamedTuple):
    minute: float                   # when it arrives, in minutes after the start of this part
    key: str
    value: bytes


def _time(t: dt.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%S.") + f"{t.microsecond // 1000:03d}Z"


def _bet(r: random.Random, number: int, placed: dt.datetime, matches: list[dict]) -> dict:
    pick = r.choice(("home", "home", "draw", "away"))
    match = r.choice(matches)
    return {"bet_id": f"B-{number}", "player_id": 1 + int(5_000 * r.random() ** 1.6), "match_id": match["match_id"], "pick": pick,
            "stake": round(0.5 + min(500, r.expovariate(1 / 18)), 2), "odds": match["odds"][pick], "placed_at": _time(placed)}


def _pack(bet: dict) -> tuple[str, bytes]:
    return str(bet["player_id"]), json.dumps(bet).encode()


def messages(name: str) -> list[Message]:
    """All messages of one part, in the order in which they arrive. The same ones every time."""
    part = PARTS[name]
    r = random.Random(part.first_id)
    evening = partner_api.match_day(partner_api.morning())
    matches = [m for m in evening if m["status"] == "live"][:partner_api.TONIGHT]
    out: list[Message] = []
    for i in range(PER_MINUTE * part.minutes):
        minute = r.uniform(0, part.minutes)
        bet = _bet(r, part.first_id + i, part.start + dt.timedelta(minutes=minute), matches)
        arrives = minute + (r.uniform(1, 8) if r.random() < 0.01 else r.uniform(0, 0.05))      # one of 100 phones has a bad connection
        key, value = _pack(bet)
        if name == "new-app" and r.random() < COMMAS:
            value = json.dumps(bet | {"stake": f"{bet['stake']:.2f}".replace(".", ",")}).encode()
        out.append(Message(arrives, key, value))
        if r.random() < 0.01:                                       # "did that arrive? Let me send it again"
            out.append(Message(arrives + r.uniform(0.02, 0.5), key, value))
    if name == "extra-time":
        old = PARTS["first-half"]
        for i in range(VERY_LATE):
            bet = _bet(r, part.first_id + 90_000 + i, old.start + dt.timedelta(minutes=r.uniform(20, 25)), matches)
            out.append(Message(r.uniform(5, 25), *_pack(bet)))
    if name == "new-app":
        for i in range(BROKEN):
            bet = _bet(r, part.first_id + 90_000 + i, part.start + dt.timedelta(minutes=2 + 3 * i), matches)
            key, value = _pack(bet)
            if i % 3 == 0:
                value = value[:len(value) // 2]                     # the connection broke in the middle
            elif i % 3 == 1:
                value = json.dumps({k: v for k, v in bet.items() if k != "player_id"}).encode()
            else:
                value = json.dumps(bet | {"stake": None}).encode()
            out.append(Message(2 + 3 * i, key, value))
    return sorted(out, key=lambda m: m.minute)


def send(name: str, address: str, fast: bool = False, say=print) -> int:
    from confluent_kafka import Producer
    part, todo = PARTS[name], messages(name)
    producer = Producer({"bootstrap.servers": address, "linger.ms": 20, "log_level": 2, "message.timeout.ms": 15_000})
    lost: list[str] = []

    def arrived(error, _message) -> None:
        if error:
            lost.append(str(error))

    began, shown = time.monotonic(), 0
    for n, m in enumerate(todo, 1):
        if not fast:
            while (wait := began + m.minute * SECONDS_PER_MINUTE - time.monotonic()) > 0:
                producer.poll(min(wait, 0.1))
        producer.produce(TOPIC, key=m.key, value=m.value, on_delivery=arrived)
        producer.poll(0)
        if lost:
            break
        if not fast and int(m.minute) >= shown + 5:
            shown = int(m.minute) // 5 * 5
            say(f"  {part.start + dt.timedelta(minutes=shown):%H:%M}   {n:>6,} messages sent")
    producer.flush(20)
    if lost:
        raise SystemExit(f"\n  Kafka didn't take the bets: {lost[0]}\n")
    return len(todo)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m datashift.tools.live_bets", description="Send the bets of a match evening to your Kafka.")
    parser.add_argument("part", choices=list(PARTS))
    parser.add_argument("--fast", action="store_true", help="don't wait: send everything at once")
    args = parser.parse_args()
    from .. import stream
    try:
        found = stream.partitions(TOPIC)
    except stream.NoKafka as exc:
        raise SystemExit(f"\n  {exc}\n".replace("`", "")) from exc
    if not found:
        raise SystemExit("\n  Your Kafka has no topic with the name bets yet. Create it first (task 12.4, step 2).\n")
    part = PARTS[args.part]
    print(f"\n  {args.part}: {part.start:%A %d %B %Y, %H:%M} UTC. One minute takes one second. Stop with Ctrl+C.\n", flush=True)
    try:
        sent = send(args.part, stream.address(), args.fast, say=lambda text: print(text, flush=True))
    except KeyboardInterrupt:
        raise SystemExit("\n  Stopped. To get all bets, run it again: your pipeline should be able to live with bets that come twice.\n") from None
    print(f"\n  Done: {sent:,} messages in the topic {TOPIC}.\n")


if __name__ == "__main__":
    main()
