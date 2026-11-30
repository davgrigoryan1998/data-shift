"""Make inbox/spinforge_rounds_2026-11-29.jsonl: one day of casino rounds from a partner, with real-world mess.

The mess, on purpose (task 2.6 asks the player to clean it):
- At 13:00 UTC the provider switched from schema version 1 to version 2 without telling anyone.
  v1: nested objects, money as strings in euros, times in UTC with "Z", lost rounds have "win": null.
  v2: flat fields, money as integer cents, times in Malta local time with an offset (+01:00).
- About 3% of the lines are exact duplicates (the provider re-sends when it doesn't get an answer).
- Some rounds are the provider's own QA tests ("test": true). They are not real money.

Run from the project folder:  python -m datashift.tools.make_provider_feed
The output is deterministic: same code, same file.
"""
from __future__ import annotations

import datetime as dt
import json
import random
from pathlib import Path

from ..paths import ROOT

OUT = ROOT / "inbox" / "spinforge_rounds_2026-11-29.jsonl"
DAY = dt.datetime(2026, 11, 29, tzinfo=dt.timezone.utc)
SWITCH = DAY + dt.timedelta(hours=13)
MALTA = dt.timezone(dt.timedelta(hours=1))  # Malta is UTC+1 in winter
GAMES = [("dragon-gold", "Dragon Gold", 0.20), ("lucky-sevens", "Lucky Sevens", 0.10), ("viking-reels", "Viking Reels", 0.50),
         ("cosmic-gems", "Cosmic Gems", 0.20), ("royal-roulette", "Royal Roulette", 1.00), ("blackjack-pro", "Blackjack Pro", 1.00)]
COUNTRIES = ["MT", "EE", "FI", "IE", "DE", "SE", "ES", "BR"]


def make() -> list[str]:
    rnd = random.Random(20261129)
    players = [(rnd.randint(1, 5000), rnd.choices(COUNTRIES, weights=[30, 18, 14, 12, 10, 8, 5, 3])[0]) for _ in range(420)]
    times = sorted(DAY + dt.timedelta(seconds=rnd.randint(0, 86399)) for _ in range(3200))
    lines: list[str] = []
    for i, t in enumerate(times, start=1):
        pid, country = rnd.choice(players)
        code, name, min_stake = rnd.choices(GAMES, weights=[30, 22, 15, 15, 10, 8])[0]
        stake = max(min_stake, round(rnd.lognormvariate(0.3, 0.9), 1))
        stake = round(stake, 2)
        won = rnd.random() < 0.42
        win = round(stake * rnd.choice([1.5, 2, 2, 2.5, 3, 5, 10]), 2) if won else 0.0
        test = rnd.random() < 0.008
        if test:
            pid = rnd.choice([900001, 900002])
        rid = f"SF-20261129-{i:06d}"
        if t < SWITCH:
            rec = {"schema_version": 1, "round_id": rid, "ts": t.strftime("%Y-%m-%dT%H:%M:%SZ"),
                   "player": {"id": pid, "country": country}, "game": {"code": code, "name": name},
                   "bet": {"amount": f"{stake:.2f}", "currency": "EUR"},
                   "win": {"amount": f"{win:.2f}", "currency": "EUR"} if won else None}
        else:
            rec = {"schema_version": 2, "round_id": rid, "ts": t.astimezone(MALTA).isoformat(),
                   "player_id": pid, "game_code": code, "bet_cents": round(stake * 100), "win_cents": round(win * 100),
                   "currency": "EUR"}
        if test:
            rec["test"] = True
        lines.append(json.dumps(rec, separators=(",", ":")))
    # The provider re-sends some lines a little later in the file.
    out: list[str] = []
    for line in lines:
        out.append(line)
        if rnd.random() < 0.03:
            out.insert(max(0, len(out) - rnd.randint(0, 3)), line) if rnd.random() < 0.5 else out.append(line)
    return out


if __name__ == "__main__":
    OUT.parent.mkdir(exist_ok=True)
    data = make()
    OUT.write_text("\n".join(data) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {len(data)} lines to {OUT}")
