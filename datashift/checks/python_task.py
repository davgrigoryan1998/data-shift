"""Tasks 1.P1 to 1.P3: the player's first Python scripts.

Only these checks, the one of task 2.P, the ones of Levels 9 to 12 and the film in watchown.py run the player's own code. It runs like in the terminal: in a process of its own,
with the project's Python. The game stops it after a few seconds, so a loop that never ends can't block it.
"""
from __future__ import annotations

import ast
import datetime as dt
import inspect
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from typing import NamedTuple

from .. import pyerrors
from ..paths import ROOT
from .base import Reason, Report
from .level1 import COUNTRIES

BET, BETS, PLAYERS = "practice/bet.py", "practice/bets.py", "practice/players.py"
SECONDS = 6            # a practice script needs far less than one second
COLOURS = r"\x1b\[[\d;]*m"
MOST = 500_000         # characters. A script that prints more than this is in a loop that never ends


# ---------------------------------------------------------------- running a script

class Run(NamedTuple):
    code: int          # 0 means that Python reached the end of the script
    out: str
    err: str
    stopped: bool      # the game had to stop it
    source: str = ""             # what was running, if it isn't the player's own file
    seen: dict | None = None     # where it stopped, and the values at that moment (pyerrors.remember)


def run_python(*args: str, cwd: Path | None = None, seconds: float | None = None, exe: Path | None = None, more: dict[str, str] | None = None) -> Run:
    """Run the project's Python in the project folder (or in `cwd`), the way the player does it. `exe` is another project's Python.
    `more` are extra environment variables."""
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1",   # no __pycache__ in the player's folders
           "PYTHON_COLORS": "0", "NO_COLOR": "1",    # and no colour codes in the text of an error
           **(more or {})}
    p = subprocess.Popen([str(exe or sys.executable), *args], cwd=cwd or ROOT, env=env, stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    texts: dict[str, bytes] = {"out": b"", "err": b""}
    flood = threading.Event()

    def read(name: str, stream) -> None:
        while chunk := stream.read1(65536):
            if len(texts[name]) < MOST:
                texts[name] += chunk
            elif not flood.is_set():
                flood.set()
                p.kill()

    readers = [threading.Thread(target=read, args=pair, daemon=True) for pair in (("out", p.stdout), ("err", p.stderr))]
    for r in readers:
        r.start()
    stopped = False
    try:
        p.wait(seconds or SECONDS)
    except subprocess.TimeoutExpired:
        stopped = True
        p.kill()
        p.wait()
    for r, stream in zip(readers, (p.stdout, p.stderr)):
        r.join(2)
        if not r.is_alive():
            stream.close()
    out, err = (texts[k].decode("utf-8", "replace").replace("\r\n", "\n") for k in ("out", "err"))
    return Run(p.returncode, out, err, stopped or flood.is_set())


# Runs a script once more, and writes down the values at the moment of the error. The arguments: where to write them, the name of the
# player's file, and then the same ones as before.
WITH_VALUES = "import json, os, sys, traceback\n\n" + inspect.getsource(pyerrors.remember) + '''
notes, file, first, *rest = sys.argv[1:]
if first == "-c":       # a program of the game that uses the player's file
    code, name, sys.argv = rest[0], "<string>", ["-c", *rest[1:]]
else:
    with open(first, encoding="utf-8-sig") as f:
        code, name, sys.argv = f.read(), first, [first, *rest]
    sys.path[0] = os.path.dirname(os.path.abspath(first))
code = compile(code, name, "exec")
try:
    exec(code, {"__name__": "__main__", "__file__": name})
except Exception as exc:
    with open(notes, "w", encoding="utf-8") as f:
        json.dump({"said": traceback.format_exception_only(exc)[0].splitlines()[0], "seen": remember(exc, file)}, f)
'''


def run_script(name: str, *args: str) -> Run:
    """Run a practice script. If it stops with an error, it runs a second time, and the game writes down the values at that moment.
    Only for scripts that do nothing but calculate and print. A script that changes data runs once, with `run_python`."""
    args = args or (name,)
    run = run_python(*args)
    if run.code == 0 or run.stopped or "Traceback" not in run.err:
        return run
    with tempfile.TemporaryDirectory(prefix="datashift-", ignore_cleanup_errors=True) as folder:
        notes = Path(folder) / "values.json"
        run_python("-c", WITH_VALUES, str(notes), Path(name).name, *args)
        try:
            got = json.loads(notes.read_text(encoding="utf-8"))
        except (OSError, ValueError):       # this time, something else happened
            return run
    return run._replace(seen=got["seen"]) if got["said"] == _error(run.err) else run


def _code(text: str, most: int = 160) -> str:
    """A piece of text from the player's script, as code in the report."""
    text = " ".join(text.replace("`", "'").split())
    return f"`{text[:most]}{'…' if len(text) > most else ''}`" if text else "nothing"


def _last_line(text: str) -> str:
    return next((line for line in reversed(text.splitlines()) if line.strip()), "")


def _error(text: str) -> str:
    """The line of a traceback that says what went wrong. It's the first one after the code, and usually the last one of all.
    Some libraries, like DuckDB, write more lines below it."""
    lines = re.sub(COLOURS, "", text).splitlines()
    code = max((i for i, line in enumerate(lines) if re.match(r'\s+File "', line)), default=None)
    if code is not None:
        for line in lines[code + 1:]:
            if re.match(r"[A-Za-z_][\w.]*(: |$)", line):
                return line
    return _last_line("\n".join(lines))


def _in_the_way(run: Run, name: str) -> str | None:
    """A file of the player with the name of a standard module, like practice/random.py, if it's the reason for the error."""
    what, folder = _error(run.err), Path(name).parent
    for f in sorted((ROOT / folder).glob("*.py")):
        module = re.escape(f.stem)
        if f.stem in sys.stdlib_module_names and f.name != Path(name).name and (
                re.search(rf"(module|from) '{module}'|'{module}' is not a package", what)
                or re.search(rf'File "[^"\n]*{re.escape(folder.name)}[\\/]{module}\.py"', run.err)):
            return f.name
    return None


# Python's own message always comes, except when Python itself breaks down, for example in sorted(rows, key=f) inside of f.
DIED = "Python stopped without a message. That's rare. Usually, a function calls itself again and again."


def why(run: Run, name: str) -> str:
    """Why a script failed, the way the guide teaches it: the last line says what, the line with `File` says where."""
    if run.stopped:
        return "It didn't come to an end, so the game stopped it. Is there a loop that never ends?"
    mine = _in_the_way(run, name)
    if mine:
        return f"Your folder has a file `{mine}`. `import {mine[:-3]}` opens it, and not Python's own toolbox. Give your file another name."
    what = _error(run.err)
    if not what and not 0 <= run.code < 256:
        return DIED
    if not what:
        return "It ended too early, with `exit()`. Delete that line: a script ends by itself after its last line."
    if what.startswith("EOFError: EOF when reading"):
        return "The script waits for somebody to type something. The game can't do that: give the values names at the top, without `input()`."
    text = re.sub(COLOURS, "", run.err)
    places = re.findall(r'File "([^"\n]*' + re.escape(Path(name).name) + r')", line (\d+)', text)
    said = (f"Python stopped in line {places[-1][1]}: " if places else "Python stopped: ") + _code(what)
    source = run.source
    for path in (Path(places[-1][0]), ROOT / name) if places and not source else ():
        try:
            source = source or path.read_text(encoding="utf-8-sig")
        except (OSError, ValueError):       # it ran in a folder that's gone, or it isn't a text
            pass
    return Reason.of(said, pyerrors.explain(source, text, Path(name).name, run.seen) if source else None)


def find_script(rep: Report, name: str) -> Path | None:
    """The player's file, or a report that says where it probably is."""
    path = ROOT / name
    if path.is_file():
        rep.check(f"Your script `{name}` is there", True)
        return path
    folder, file = Path(name).parts
    near = [p for p in (ROOT / f"{name}.txt", ROOT / file, ROOT / f"{file}.txt") if p.is_file()]
    near += [p for d in ROOT.iterdir() if d.is_dir() and d.name not in (".venv", ".git", "datashift", "tests", folder)
             for p in (d / file,) if p.is_file()]
    if near:
        found = near[0].relative_to(ROOT).as_posix()
        hint = f"There's a file `{found}`. " + (f"Its name must end with `.py`: rename it to `{name}`." if found.endswith(".txt")
                                              else f"Move it into the folder `{folder}`.")
    else:
        hint = (f"Create the file `{file}` in your folder `{folder}`." if (ROOT / folder).is_dir()
                else f"Create the folder `{folder}` in the project folder, and the file `{file}` in it.")
    rep.fail(f"Your script `{name}` is there", hint)
    return None


def with_values(source: str, values: dict[str, str]) -> tuple[str, list[str]]:
    """The same script with other values at the top, like when the player changes them and runs it again.

    `values` maps a name to the new value, written as Python code. Returns the script, and the names that it doesn't have."""
    spots = []
    for node in ast.parse(source).body:
        targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
        for t in targets:
            if isinstance(t, ast.Name) and t.id in values and node.value is not None:
                v = node.value
                spots.append((t.id, v.lineno, v.col_offset, v.end_lineno, v.end_col_offset))
    lines = source.encode("utf-8").splitlines(keepends=True)     # ast counts in bytes
    starts = [0]
    for line in lines:
        starts.append(starts[-1] + len(line))
    raw = b"".join(lines)
    for name, l1, c1, l2, c2 in sorted(spots, key=lambda s: s[1:], reverse=True):
        new = values[name]
        if new.endswith("]"):      # a list over several lines keeps its lines, so an error still names the right one
            new = new[:-1] + "\n" * (l2 - l1 - new.count("\n")) + "]"
        raw = raw[:starts[l1 - 1] + c1] + new.encode("utf-8") + raw[starts[l2 - 1] + c2:]
    return raw.decode("utf-8"), [n for n in values if n not in {s[0] for s in spots}]


def try_values(path: Path, values: dict[str, str]) -> tuple[Run, list[str]]:
    """Run a changed copy of a script. The player's own file stays as it is."""
    source, missing = with_values(path.read_text(encoding="utf-8-sig"), values)
    with tempfile.TemporaryDirectory(prefix="datashift-") as folder:
        copy = Path(folder) / path.name
        copy.write_text(source, encoding="utf-8")
        return run_script(str(copy))._replace(source=source), missing


# ---------------------------------------------------------------- 1.P1 Your first Python script

# Who bet how much on which odds, what happened, and what the player gets. None of them is a bet from the guide.
CASES = [("eva", 6.5, 2.2, "cancelled", "6.50"), ("carla", 20, 1.75, "won", "35.00"), ("dario", 15, 2.1, "lost", "0.00")]


def first_script(ctx) -> Report:
    rep = Report()
    path = find_script(rep, BET)
    if not path:
        return rep
    run = run_script(BET)
    if not rep.check("It runs without an error", run.code == 0 and not run.stopped,
                     f"It says: {_code(_last_line(run.out))}" if run.code == 0 and not run.stopped else why(run, BET)):
        return rep
    for player, stake, odds, status, money in CASES:
        run, missing = try_values(path, {"player": f'"{player}"', "stake": str(stake), "odds": str(odds), "status": f'"{status}"'})
        if missing:
            rep.fail("The game can try other bets",
                     f"It changes four values at the top of your script. It can't find: {', '.join(f'`{m} = …`' for m in missing)}.")
            return rep
        want = f"{player} gets {money} euros"
        said = _last_line(run.out)
        ok = run.code == 0 and bool(re.search(rf"\b{player}\b.*?(?<![\d.]){re.escape(money)}(?!\d)", said, re.I))
        rep.check(f"It's right for a bet that {'was cancelled' if status == 'cancelled' else status}", ok,
                  f"{stake} euros on odds of {odds}: {_code(said)}" if ok else
                  f"{stake} euros on odds of {odds}, `status = \"{status}\"`: it should say `{want}`. "
                  + (f"Your script says {_code(said)}." if run.code == 0 and not run.stopped else why(run, BET)))
    return rep


# ---------------------------------------------------------------- 1.P2 Ten bets, one loop

def _bets(*rows: tuple) -> list[dict]:
    return [dict(zip(("player", "stake", "status", "payout"), row)) for row in rows]


TODAY = _bets(("anna", 5.0, "won", 12.5), ("ben", 20.0, "lost", 0), ("anna", 2.5, "lost", 0), ("carla", 10.0, "won", 18.0),
              ("ben", 15.0, "cancelled", 0), ("dario", 8.0, "lost", 0), ("anna", 5.0, "lost", 0), ("carla", 30.0, "open", 0),
              ("ben", 1.5, "lost", 0), ("dario", 12.0, "won", 25.2))
TOMORROW = _bets(("eva", 4.0, "lost", 0), ("ben", 7.25, "won", 21.75), ("eva", 16.0, "open", 0), ("farid", 3.1, "lost", 0),
                 ("anna", 50.0, "lost", 0), ("farid", 9.9, "won", 14.85), ("eva", 2.0, "cancelled", 0), ("ben", 11.0, "lost", 0),
                 ("anna", 0.5, "won", 1.0), ("gina", 6.4, "lost", 0), ("eva", 1.25, "lost", 0), ("farid", 20.0, "open", 0))


def _stake_per_player(bets: list[dict]) -> dict[str, str]:
    out: dict[str, float] = {}
    for b in bets:
        out[b["player"]] = out.get(b["player"], 0) + b["stake"]
    return {player: f"{stake:.2f}" for player, stake in out.items()}


def _wrong_players(said: str, bets: list[dict]) -> list[str]:
    """The players without a line of their own that has their name and their total stake."""
    return [player for player, stake in _stake_per_player(bets).items()
            if not re.search(rf"^\W*{player}\b\D*{re.escape(stake)}(?!\d)", said, re.I | re.M)]


def _list_of_bets(source: str):
    """The value of `bets` in the player's file, if it's written there as a plain list."""
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "bets" for t in node.targets):
            try:
                return ast.literal_eval(node.value)
            except ValueError:
                return None
    return None


def bets_in_a_loop(ctx) -> Report:
    rep = Report()
    path = find_script(rep, BETS)
    if not path:
        return rep
    run = run_script(BETS)
    if not rep.check("It runs without an error", run.code == 0 and not run.stopped,
                     "" if run.code == 0 and not run.stopped else why(run, BETS)):
        return rep
    mine = _list_of_bets(path.read_text(encoding="utf-8-sig"))
    same = mine == TODAY
    rep.check("The ten bets from step 1 are in the list `bets`", same,
              "" if same else "There's no list `bets = [ … ]`. Copy it from step 1 again." if not isinstance(mine, list) else
              f"Your list has {len(mine)} bets. Copy it from step 1 again." if len(mine) != len(TODAY) else
              f"Bet number {next(i for i, (a, b) in enumerate(zip(mine, TODAY)) if a != b) + 1} is different from the one in step 1.")
    if not same:
        return rep
    wrong = _wrong_players(run.out, TODAY)
    if not rep.check("It shows the total stake of every player", not wrong,
                     "" if not wrong else f"Missing or wrong: {', '.join(wrong)}. "
                     "The game looks for one line per player, with two decimals: `anna: 12.50`."):
        return rep
    run, _ = try_values(path, {"bets": repr(TOMORROW)})
    wrong = _wrong_players(run.out, TOMORROW)
    ok = run.code == 0 and not run.stopped and not wrong
    rep.check("It's right for tomorrow's bets too", ok,
              f"{len(TOMORROW)} other bets from {len(_stake_per_player(TOMORROW))} players" if ok else
              f"With another list, it's wrong for: {', '.join(wrong)}. Is a name or a number written in your code that should come from `bets`?"
              if run.code == 0 and not run.stopped else "With another list, it stops. " + why(run, BETS))
    return rep


# ---------------------------------------------------------------- 1.P3 A function that makes players

CALLS = 500
# Runs in a process of its own: imports the player's file like another program would, calls the function, and says what came back.
CALLER = '''
import contextlib, datetime, importlib.util, io, json, os, sys
path = os.path.abspath(sys.argv[1])
sys.path[0] = os.path.dirname(path)

def plain(v):
    if isinstance(v, datetime.datetime):
        return {"moment": v.timestamp(), "zone": v.tzinfo is not None}
    return v if isinstance(v, (bool, int, float, str, type(None))) else {"type": type(v).__name__, "is": repr(v)[:60]}

said, at_import, make, rows, left = io.StringIO(), "", None, [], False
with contextlib.redirect_stdout(said):
    spec = importlib.util.spec_from_file_location("players", path)
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
        at_import = said.getvalue()
        make = getattr(module, "make_player", None)
        rows = [make(n) for n in range(1, int(sys.argv[2]) + 1)] if callable(make) else []
    except SystemExit:
        left = True
print(json.dumps({"left": left, "said": at_import, "found": callable(make) and not left, "type": type(rows[0]).__name__ if rows else "",
                  "rows": [[plain(v) for v in r] if isinstance(r, (tuple, list)) else None for r in rows]}))
'''


def _usernames(names: list) -> str:
    """What's wrong with the usernames, or nothing."""
    if not all(isinstance(n, str) for n in names):
        return f"A username should be text, and this one is {_code(str(names[0]))}."
    twice = next((n for n in names if names.count(n) > 1), None)
    return "" if twice is None else (f"{_code(twice)} came {names.count(twice)} times. Put the number into the name: "
                                     "`f\"player{player_id}\"`, with the `f` before the quote.")


def _countries(names: list) -> str:
    first = names[0]
    if isinstance(first, dict) and first.get("type") == "list":
        return f"The country is a list: {_code(first['is'])}. `random.choices` always gives a list. Take the first value out with `[0]`."
    unknown = [n for n in names if not isinstance(n, str) or n not in COUNTRIES]
    if unknown:
        return f"This isn't one of Playline's countries: {_code(str(unknown[0]))}. Take them from the list in step 3."
    malta = names.count("Malta")
    if len(set(names)) == 1:
        return f"All {len(names)} players are from {first}. Let chance decide: `random.choices`, like in step 3."
    if malta < 0.35 * len(names):
        return f"Only {malta} of {len(names)} players are from Malta. With the weights from step 3, it's about half of them."
    return ""


def _moments(moments: list) -> str:
    first = moments[0]
    if not all(isinstance(m, dict) and "moment" in m for m in moments):
        shown = first.get("is", first) if isinstance(first, dict) else first
        return f"It should be a moment, and it's {_code(str(shown))}. Write `now - timedelta(days=…)`."
    if not all(m["zone"] for m in moments):
        return "The moment has no time zone. Start from `now = datetime.now(timezone.utc)`."
    now = dt.datetime.now(dt.timezone.utc).timestamp()
    days = [(now - m["moment"]) / 86400 for m in moments]
    if min(days) < -0.01:
        return "Some players sign up in the future. Take the days away from `now`, with a minus."
    if max(days) - min(days) < 1:
        return "All players signed up at the same time. The number of days should come by chance: `random.uniform(1, 730)`."
    if max(days) > 731:
        return f"One player signed up {max(days):,.0f} days ago. It should be 730 days at most."
    return ""


def make_players(ctx) -> Report:
    rep = Report()
    path = find_script(rep, PLAYERS)
    if not path:
        return rep
    run = run_script(PLAYERS, "-c", CALLER, PLAYERS, str(CALLS))
    ended = run.code == 0 and not run.stopped
    got = json.loads(_last_line(run.out)) if ended else {"found": False}
    if not rep.check("The game can import your file and call `make_player`", got["found"],
                     f"{CALLS} times" if got["found"] else why(run, PLAYERS) if not ended else
                     "`exit()` in your file ends every program that imports it. Delete that line: a script ends by itself." if got["left"] else
                     "There's no function `make_player` in the file. It starts with `def make_player(player_id):` (step 5)."):
        return rep

    first = got["rows"][0]
    dots = isinstance(first, list) and any(isinstance(v, dict) and v.get("is") == "Ellipsis" for v in first)
    shape = all(isinstance(r, list) and len(r) == 4 for r in got["rows"]) and not dots
    if not rep.check("It gives back four values", shape,
                     "id, username, country, sign-up" if shape else
                     "There's still a `...` in your function. Replace it with your own code (step 5)." if dots else
                     f"It gave back {len(first)} values. It should be four: `(player_id, username, country, registered)`." if first is not None else
                     "It gave back `None`. The last line of the function should be `return (player_id, username, country, registered)`."
                     if got["type"] == "NoneType" else
                     f"It gave back one value (`{got['type']}`). It should be four, in round brackets: `return (player_id, username, country, registered)`."):
        return rep

    ids, names, countries, moments = zip(*got["rows"])
    wrong = next(((n, i) for n, i in enumerate(ids, 1) if i != n), None)
    rep.check("The first value is the number that it gets", not wrong,
              f"`make_player({wrong[0]})` gave back the id {_code(str(wrong[1]))}. Use `player_id`, without changing it." if wrong else "")
    for label, problem in (("Every username is different", _usernames(list(names))),
                           ("The countries come by chance, and Malta most often", _countries(list(countries))),
                           ("The sign-up is in the last two years, and never in the future", _moments(list(moments)))):
        rep.check(label, not problem, problem or (f"Malta: {countries.count('Malta')} of {CALLS}" if "Malta" in label else ""))
    quiet = not got["said"].strip()
    rep.check("Nothing appears on the screen when another program imports the file", quiet,
              "" if quiet else f"It says {_code(got['said'].strip().splitlines()[0])}. Delete the `print` lines from the earlier steps, "
              "and call `main()` only below `if __name__ == \"__main__\":` (step 6).")

    run = run_script(PLAYERS)
    lines = [line for line in run.out.splitlines() if line.strip()]
    ok = run.code == 0 and not run.stopped and len(lines) >= 5
    rep.check("When you start it yourself, it shows five players", ok,
              _code(lines[0]) + " …" if ok else why(run, PLAYERS) if run.code != 0 or run.stopped else
              "It shows nothing. Do the last two lines of the file call `main()` (step 6)?" if not lines else
              f"It shows {len(lines)} line{'s' if len(lines) > 1 else ''}. `range(1, 6)` gives five numbers (step 6).")
    return rep
