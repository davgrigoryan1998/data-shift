"""Makes the log of Playline's app for task 2.P: one day, two million lines, packed with gzip. Run it from the project folder:

    python -m datashift.tools.app_log

It writes one file, data/app_log/2026-11-30.jsonl.gz, and nothing else. The numbers come from a fixed start, so everybody gets the same day.
"""
from __future__ import annotations

import gzip
import random
import sys
import time
from collections.abc import Iterator
from itertools import islice
from pathlib import Path

from ..paths import ROOT

LOG = "data/app_log/2026-11-30.jsonl.gz"
LINES, CUT = 2_000_000, 37
SCREENS = ("home", "live", "football", "casino", "slip", "deposit", "history", "profile")
# version: its share of the traffic (%), crashes per 1,000 starts, how long a start takes (ms), and how often the app says how long
VERSIONS = {"4.0.3": (12, 6, 2400, 0.3), "4.1.0": (58, 5, 1500, 1), "4.1.1": (22, 4, 1450, 1), "4.2.0": (8, 31, 900, 1)}


def events(rnd: random.Random, n: int, versions: dict[str, tuple]) -> Iterator[str]:
    """About n events, in the order of the day."""
    pick = [v for v, (share, *_) in versions.items() for _ in range(share)]
    for i in range(n):
        second, version = i * 86_400 // n, pick[int(rnd.random() * 100)]
        head = f'{{"at": "2026-11-30T{second // 3600:02d}:{second // 60 % 60:02d}:{second % 60:02d}Z", "player_id": {int(rnd.random() * 20_000) + 1}, "version": "{version}", "event": '
        if rnd.random() < 0.9:
            yield f'{head}"tap", "screen": "{SCREENS[int(rnd.random() * 8)]}"}}'
            continue
        _, crashes, ms, says = versions[version]
        yield f'{head}"start", "ms": {int(ms * (0.6 + 0.8 * rnd.random()))}}}' if says == 1 or rnd.random() < says else f'{head}"start"}}'
        if rnd.random() * 1000 < crashes:
            yield f'{head}"crash", "screen": "{SCREENS[int(rnd.random() * 8)]}"}}'


def write(path: Path, lines: int = LINES, cut: int = CUT, seed: int = 7, versions: dict[str, tuple] = VERSIONS) -> list[int]:
    """Write a log. In `cut` of its lines, the log server stopped while it was writing. Returns the numbers of these lines."""
    rnd = random.Random(seed)
    broken = set(rnd.sample(range(lines // 2, lines), cut))       # late, so the first problem of the simple script is the memory
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")          # nobody finds half a file
    with gzip.open(part, "wt", encoding="utf-8", compresslevel=1, newline="\n") as f:
        for number, line in enumerate(islice(events(rnd, lines, versions), lines), 1):
            f.write((line[:20 + int(rnd.random() * 60)] if number in broken else line) + "\n")
    part.replace(path)
    return sorted(broken)


def main() -> None:
    begin = time.perf_counter()
    print(f"Writing one day of the app's log to {LOG} …", flush=True)
    write(ROOT / LOG)
    print(f"Done in {time.perf_counter() - begin:.0f} s: {LINES:,} lines, {(ROOT / LOG).stat().st_size / 1e6:.0f} MB. Unpacked, it would be about 210 MB.")


if __name__ == "__main__":
    sys.exit(main())
