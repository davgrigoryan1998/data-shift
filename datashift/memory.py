"""Runs a script on a "server" with little memory, and writes down how much it needs from moment to moment (task 2.P).

The script is a normal process of this computer. When it wants more than the limit, it's killed from outside, like in a Docker container
or on a small Linux server. On Windows, a job object is the safety net: Windows itself never gives the script much more than that."""
from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from .paths import ROOT

MB = 2 ** 20
SERVER = 512            # MB, the memory of Playline's server for the night jobs
RUNS = "data/app_log/memory.json"      # the player's last runs, for the picture in the guide
KEEP = 8


class Run(NamedTuple):
    code: int
    out: str
    err: str
    killed: bool        # it wanted more memory than there is
    stopped: bool       # it took too long
    seconds: float
    peak: float         # MB
    points: list[tuple[float, float]]      # (seconds, MB)


# ------------------------------------------------------------------ how much memory does it have right now?

class _Posix:
    """Linux and macOS: ask for the process itself."""

    def start(self, args: list[str], env: dict, **more) -> subprocess.Popen:
        self.p = subprocess.Popen([sys.executable, *args], env=env, **more)
        return self.p

    def now(self) -> int:
        try:
            said = subprocess.run(["ps", "-o", "rss=", "-p", str(self.p.pid)], capture_output=True, text=True, timeout=5).stdout
            return int(said.strip() or 0) * 1024
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return 0

    def peak(self) -> int:
        return 0

    def close(self) -> None:
        pass


class _Windows:
    """A job object: a box for the script, with a limit and one number for its memory."""

    class _Limits(ctypes.Structure):        # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
        _fields_ = [("times", ctypes.c_int64 * 2), ("flags", ctypes.c_uint32), ("sizes", ctypes.c_size_t * 2), ("processes", ctypes.c_uint32),
                    ("affinity", ctypes.c_size_t), ("priority", ctypes.c_uint32 * 2), ("io", ctypes.c_uint64 * 6), ("one", ctypes.c_size_t),
                    ("all", ctypes.c_size_t), ("peak_one", ctypes.c_size_t), ("peak_all", ctypes.c_size_t)]

    class _Now(ctypes.Structure):           # JOBOBJECT_LIMIT_VIOLATION_INFORMATION
        _fields_ = [("flags", ctypes.c_uint32 * 2), ("io", ctypes.c_uint64 * 4), ("time", ctypes.c_int64 * 2), ("memory", ctypes.c_uint64),
                    ("limit", ctypes.c_uint64), ("rate", ctypes.c_uint32 * 2)]

    def __init__(self, most: int) -> None:
        self.k = ctypes.WinDLL("kernel32", use_last_error=True)
        self.k.CreateJobObjectW.restype = ctypes.c_void_p
        self.k.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        for f in (self.k.SetInformationJobObject, self.k.QueryInformationJobObject):
            f.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p][:4 if f is self.k.SetInformationJobObject else 5]
        self.k.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        self.k.CloseHandle.argtypes = [ctypes.c_void_p]
        self.job = self.k.CreateJobObjectW(None, None)
        limits = self._Limits(flags=0x200 | 0x2000, all=most)       # a limit for the whole job, and nobody survives when it's closed
        if not self.job or not self.k.SetInformationJobObject(self.job, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
            raise OSError("Windows can't limit the memory of a program here")

    def start(self, args: list[str], env: dict, **more) -> subprocess.Popen:
        # The python.exe of a .venv only starts the real one, and that one would leave the job. So start the real one, the same way as it does.
        p = subprocess.Popen([getattr(sys, "_base_executable", sys.executable), *args], env={**env, "__PYVENV_LAUNCHER__": sys.executable},
                             creationflags=0x4, **more)              # it waits until it's in its box
        handle = ctypes.c_void_p(int(p._handle))
        if not self.k.AssignProcessToJobObject(self.job, handle):
            p.kill()
            raise OSError("Windows can't limit the memory of a program here")
        ctypes.WinDLL("ntdll").NtResumeProcess(handle)
        return p

    def _ask(self, what: int, box: ctypes.Structure):
        self.k.QueryInformationJobObject(self.job, what, ctypes.byref(box), ctypes.sizeof(box), None)
        return box

    def now(self) -> int:
        return self._ask(13, self._Now()).memory

    def peak(self) -> int:
        return self._ask(9, self._Limits()).peak_all

    def close(self) -> None:
        self.k.CloseHandle(self.job)


# ------------------------------------------------------------------ run it

def run(args: list[str], cwd: Path | None = None, limit: int = SERVER, seconds: float = 600,
        heard: Callable[[str, bytes], None] = lambda name, text: None, tick: Callable[[float, float], None] = lambda t, mb: None) -> Run:
    """Run the project's Python with these arguments. `heard` gets every piece of text at once, and `tick` the time and the memory."""
    meter = _Windows((limit + 128) * MB) if os.name == "nt" else _Posix()
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1", "PYTHON_COLORS": "0", "NO_COLOR": "1"}
    texts = {"out": bytearray(), "err": bytearray()}

    def read(name: str, stream) -> None:
        text = texts[name]
        while chunk := stream.read1(65536):
            text += chunk
            if len(text) > 2 * MB:          # a script that prints without an end: keep the beginning, and the newest part
                del text[MB:-MB // 2]
            heard(name, chunk)

    try:
        begin = time.perf_counter()
        p = meter.start(args, env, cwd=cwd or ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        readers = [threading.Thread(target=read, args=pair, daemon=True) for pair in (("out", p.stdout), ("err", p.stderr))]
        for r in readers:
            r.start()
        points, killed, stopped = [(0.0, 0.0)], False, False
        while p.poll() is None:
            t, mb = time.perf_counter() - begin, meter.now() / MB
            if mb and t - points[-1][0] >= max(0.1, t / 100):         # up to a few hundred points, also for a long run
                points.append((round(t, 2), round(mb, 1)))
            tick(t, mb)
            killed, stopped = mb > limit, t > seconds
            if killed or stopped:
                points.append((round(t, 2), float(limit) if killed else round(mb, 1)))
                p.kill()
                p.wait()
                break
            time.sleep(0.02)
        took = time.perf_counter() - begin
        for r, stream in zip(readers, (p.stdout, p.stderr)):
            r.join(2)
            if not r.is_alive():
                stream.close()
        most = float(limit) if killed else min(float(limit), max(meter.peak() / MB, *(mb for _, mb in points)))
        if not killed and took - points[-1][0] > 0.05:
            points.append((round(took, 2), points[-1][1]))
    finally:
        meter.close()
    out, err = (bytes(texts[k]).decode("utf-8", "replace").replace("\r\n", "\n") for k in ("out", "err"))
    return Run(p.returncode, out, err, killed, stopped, round(took, 2), round(most, 1), points)


# ------------------------------------------------------------------ the player's last runs

def runs() -> list[dict]:
    """[{"script", "at", "ok", "killed", "seconds", "peak", "points"}], the newest one last."""
    try:
        found = json.loads((ROOT / RUNS).read_text(encoding="utf-8"))
        return [r for r in found if {"script", "at", "ok", "killed", "seconds", "peak", "points"} <= set(r)]
    except (OSError, ValueError, TypeError):
        return []


def remember(script: str, r: Run) -> None:
    file = ROOT / RUNS
    file.parent.mkdir(parents=True, exist_ok=True)
    new = {"script": script, "at": time.time(), "ok": r.code == 0 and not r.killed, "killed": r.killed, "seconds": r.seconds, "peak": r.peak, "points": r.points}
    file.write_text(json.dumps([*runs(), new][-KEEP:]), encoding="utf-8")
