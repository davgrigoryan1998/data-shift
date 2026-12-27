"""Runs a script like on Playline's server for the night jobs, which has 512 MB of memory (task 2.P). From the project folder:

    python -m datashift.tools.run_512mb pipelines/app_crashes.py

It shows how much memory the script needs, and kills it if it wants more than the server has. It writes its measurements to
data/app_log/memory.json, for the picture in the game."""
from __future__ import annotations

import shutil
import sys
import threading
from pathlib import Path

from .. import memory
from ..paths import ROOT

WIDE = 32


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    if not argv or argv[0] in ("-h", "--help"):
        print("Which script? For example: python -m datashift.tools.run_512mb pipelines/app_crashes.py")
        return 2
    script = Path(argv[0])
    if not (ROOT / script).is_file():
        print(f"There's no file {argv[0]} in {ROOT}. Run this in the project folder, and check the name.")
        return 2
    live, lock, shown = sys.stdout.isatty(), threading.Lock(), [False]

    def clear() -> None:
        if shown[0]:
            sys.stdout.write("\r" + " " * (shutil.get_terminal_size().columns - 1) + "\r")
            shown[0] = False

    ends, quiet = [True], [True]

    def heard(_name: str, text: bytes) -> None:
        with lock:
            clear()
            sys.stdout.write(text.decode("utf-8", "replace").replace("\r\n", "\n"))
            sys.stdout.flush()
            ends[0], quiet[0] = text.endswith(b"\n"), False

    last = [0.0]

    def tick(t: float, mb: float) -> None:
        if not live or t - last[0] < 0.15:
            return
        last[0] = t
        with lock:
            if ends[0]:         # never into the middle of a line of the script
                full = min(WIDE, round(mb / memory.SERVER * WIDE))
                sys.stdout.write(f"\r   memory  {'█' * full}{'░' * (WIDE - full)}  {mb:4.0f} of {memory.SERVER} MB   {t:4.0f} s ")
                sys.stdout.flush()
                shown[0] = True

    print(f"The night server has {memory.SERVER} MB of memory. It runs: python {' '.join(argv)}\n")
    r = memory.run([str(script), *argv[1:]], heard=heard, tick=tick)
    clear()
    memory.remember(script.as_posix(), r)
    if not quiet[0]:
        print("" if ends[0] else "\n")
    if r.killed:
        print("Killed")
        print(f"\n✗ After {r.seconds:.0f} s, the script wanted more than {memory.SERVER} MB. The server has no more, so it stopped it from outside.")
        return 137
    if r.code:
        print(f"✗ The script ended after {r.seconds:.0f} s with exit code {r.code}, so something went wrong. Memory: {r.peak:.0f} MB at the highest point.")
        return r.code if 0 < r.code < 256 else 1
    print(f"✓ Done in {r.seconds:.0f} s. Memory: {r.peak:.0f} MB at the highest point, of {memory.SERVER} MB.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
