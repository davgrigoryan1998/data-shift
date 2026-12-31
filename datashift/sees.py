"""The game sees your work: one line under the step that the player is on, in Level 1 and in the first tasks of Level 2.

A beginner loses the most time with small things: the file is in another folder, it isn't saved, the script says something else. So the game looks while
they work, and says what's there. When the result of a step is really there, the step gets its tick by itself.

It only looks. The practice scripts run like in the checks, and only when the file has changed. The generator writes into the database, so the game reads
its text and never starts it. The scripts of Level 2 write files, so the game doesn't start them either: it looks at the files. Git and the database are only asked. What the game can't see (a terminal, a query in DBeaver) gets no tick from it."""
from __future__ import annotations

import ast
import os
import re
import shutil
import threading
import time
from pathlib import Path
from typing import Callable, NamedTuple

from . import pyerrors
from .checks import git_task, level2, python_task as scripts
from .checks.base import DatabaseError, Report, answers, conn_params, connect, other_letters, read_env, rows, scalar
from .checks.git_task import COMPOSE, GENERATOR, git
from .paths import ROOT


class See(NamedTuple):
    done: bool
    text: str
    odd: bool = False       # something is there, but not like the guide wants it
    gone: bool = False      # a step that leaves nothing behind ("break it on purpose"): when a later step is done, the game doesn't ask for it any more


LOCK = threading.Lock()                 # two windows can ask at the same time
KEPT: dict[str, tuple] = {}             # {file: (its size and time, what the game saw)}: the same file needn't run again
BEFORE: dict[str, object] = {}          # what was there a moment ago, for steps like "run it twice" and "break it, and get it back"
DISK = "In VS Code, a dot ● on its tab means *not saved yet*. Press **Ctrl+S**."


def wait(text: str) -> See:
    return See(False, text)


def once(see: See) -> See:
    return see._replace(gone=True)


def odd(text: str) -> See:
    return See(False, text, True)


def _all(steps, see: See) -> dict[int, See]:
    return {n: see for n in steps}


# ---------------------------------------------------------------- files

def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


def _file(name: str) -> tuple[str, See | None]:
    """The text of the player's file, or what's wrong with it."""
    path = ROOT / name
    if path.is_file():
        try:
            text = _read(path)
        except OSError:             # VS Code is writing it right now
            return "", wait(f"`{name}` is being saved.")
        return (text, None) if text.strip() else ("", odd(f"`{name}` is there, but on your disk it's still empty. {DISK}"))
    bare = path.with_suffix("")
    if path.suffix and bare.is_file():
        return "", odd(f"There's a file `{bare.relative_to(ROOT).as_posix()}`, without an ending. Its name must be `{path.name}`: right-click it, and choose **Rename…**")
    rep = Report()
    scripts.find_script(rep, name)
    hint = rep.items[0]["detail"]
    if not hint.startswith("Create the f"):
        return "", odd(hint)
    folder = Path(name).parts[0]
    return "", wait((f"There's no file `{path.name}` in the folder `{folder}` yet." if (ROOT / folder).is_dir() else f"There's no folder `{folder}` in your project yet.") + f" The file of this step is `{name}`.")


def _once(name: str, look: Callable[[str], dict[int, See]], text: str) -> dict[int, See]:
    """Look at a practice script again only if it has changed."""
    try:
        s = (ROOT / name).stat()
    except OSError:
        return {}
    mark = (s.st_mtime_ns, s.st_size)
    if KEPT.get(name, (None,))[0] != mark:
        KEPT[name] = (mark, look(text))
    return KEPT[name][1]


def _stops(name: str, why) -> See:
    """The script stops with an error. `why` comes from the checks: the original message, and maybe its explanation."""
    more = getattr(why, "why", None) or {}
    return odd(" ".join(x for x in (f"{str(why).rstrip('.')}.", more.get("what"), more.get("fix")) if x))


def _says(out: str) -> str:
    return scripts._code(scripts._last_line(out), 80)


def _tree(text: str, name: str) -> tuple[ast.Module | None, See | None]:
    """The code of a file that the game doesn't start."""
    try:
        return ast.parse(text), None
    except (SyntaxError, ValueError) as exc:
        kind, line = type(exc).__name__, getattr(exc, "lineno", None)
        more = pyerrors.explain(text, f'  File "{name}", line {line}\n{kind}: {getattr(exc, "msg", exc)}', name) or {}
        return None, odd(" ".join(x for x in (f"Python can't read line {line} of `{name}` yet." if line else f"Python can't read `{name}` yet.", more.get("what"), more.get("fix")) if x))


def _named(tree: ast.Module, name: str):
    """What stands behind a name at the top level: `NAME = …`, or nothing."""
    return next((n.value for n in reversed(tree.body) if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in n.targets)), None)


def _function(tree: ast.Module, name: str) -> ast.FunctionDef | None:
    return next((n for n in reversed(tree.body) if isinstance(n, ast.FunctionDef) and n.name == name), None)


# ---------------------------------------------------------------- 1.P1 to 1.P3: the output says how far the script is

def _bet(text: str) -> dict[int, See]:
    run, steps = scripts.run_script(scripts.BET), range(2, 8)
    if run.code or run.stopped:
        out = _all(steps, _stops(scripts.BET, scripts.why(run, scripts.BET)))
        out[5] = once(out[5])
        said = scripts._error(run.err)
        if said.startswith("NameError") and BEFORE.get("sentence"):         # a typo in step 2 isn't "on purpose"
            out[5] = See(True, f"It's broken, and Python says why: {scripts._code(said)}. Now read the message from the bottom up, and put the right name back.")
        return out
    said = scripts._last_line(run.out)
    if not said:
        return _all(steps, odd("Your script runs, but it shows nothing. Is there a line with `print`?"))
    now = f"Your script says {_says(run.out)}."
    ben, sentence = bool(re.search(r"\bben\b.*(?<![\d.])8\.00 euros", said)), bool(re.search(r"\w+ gets \d+\.\d\d euros", said))
    BEFORE["sentence"] = BEFORE.get("sentence") or sentence
    six = _both_ways(text, now)
    return {
        2: See(True, f"Your script runs. It says {_says(run.out)}."),
        3: See(True, f"{now} That's what Anna gets.") if said == "anna 30.0" or sentence else wait(f"{now} The goal is `anna 30.0`."),
        4: See(True, now) if sentence else wait(f"{now} The goal is `anna gets 30.00 euros`."),
        5: once(wait("Your script runs without an error, so it isn't broken yet.")),
        6: six,
        7: See(True, f"{now} That's right: a cancelled bet gives the stake back.") if ben else wait(f"{now} The goal is `ben gets 8.00 euros`."),
    }


def _both_ways(text: str, now: str) -> See:
    """Step 6: is the script right for a bet that's won, and for one that's lost? The game tries both on a copy."""
    if not any(isinstance(n, ast.If) for n in ast.parse(text).body):
        return wait(f"{now} There's no `if` in it yet.")
    for player, stake, odds, status, money in scripts.CASES[1:]:
        run, missing = scripts.try_values(ROOT / scripts.BET, {"player": f'"{player}"', "stake": str(stake), "odds": str(odds), "status": f'"{status}"'})
        if missing:
            return wait(f"Your script has an `if`. At the top, it still needs a line `{missing[0]} = …`.")
        if run.code or run.stopped:
            return _stops(scripts.BET, scripts.why(run, scripts.BET))
        if not re.search(rf"(?<![\d.]){re.escape(money)}(?!\d)", scripts._last_line(run.out)):
            return odd(f"The game has tried {stake} euros on odds of {odds} with `status = \"{status}\"`. Your script says {_says(run.out)}, and it should be `{money}`.")
    return See(True, "The game has tried it with `\"won\"` and with `\"lost\"`, and both are right.")


def _bets(text: str) -> dict[int, See]:
    run, steps = scripts.run_script(scripts.BETS), range(1, 8)
    if run.code or run.stopped:
        return _all(steps, _stops(scripts.BETS, scripts.why(run, scripts.BETS)))
    lines = [x.strip() for x in run.out.splitlines() if x.strip()]
    if not lines:
        return _all(steps, odd("Your script runs, but it shows nothing. Is there a line with `print`?"))
    has = {1: "10" in lines, 2: "anna" in lines and "12.0" in lines, 3: "anna 5.0" in lines and "dario 12.0" in lines, 4: "109.00" in run.out, 5: bool(re.search(r"(?<![\d.])8\.30\b", run.out)),
           6: "'won': 3" in run.out and "'lost': 5" in run.out, 7: not scripts._wrong_players(run.out, scripts.TODAY)}
    goal = {1: "`10`", 2: "the first bet, then `anna`, then `12.0`", 3: "ten lines, from `anna 5.0` to `dario 12.0`", 4: "`All stakes: 109.00`", 5: "`Playline keeps: 8.30`", 6: "`{'won': 3, 'lost': 5, 'cancelled': 1, 'open': 1}`",
            7: "one line for each player, and the first one is `anna: 12.50`"}
    good = {1: "The list has ten bets.", 2: "You took out one bet, one name and the last stake.", 3: "All ten bets are there.", 4: "All stakes together are 109.00.", 5: "Playline keeps 8.30.", 6: "Every status has its number.", 7: "All four players have the right sum."}
    out = {n: See(True, good[n]) if any(has[k] for k in range(n, 8)) else wait(f"The last line of your script says {_says(run.out)}. The goal is {goal[n]}.") for n in steps}
    if not out[4].done and re.search(r"stakes: 12\.00", run.out):
        out[4] = odd("Your script says `12.00`. That's only the last bet. Does `total` start again in every round, or is there a `=` in the place of `+=`?")
    if not out[7].done and re.search(r"(?m)^\W*\w+: [\d.]+$", run.out):
        out[7] = odd(f"There's a line for each player, but not all sums are right. Look at {', '.join(f'`{x}`' for x in scripts._wrong_players(run.out, scripts.TODAY))}.")
    return out


MOMENT = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d[.\d]*\+00:00")


def _players(text: str) -> dict[int, See]:
    run, steps = scripts.run_script(scripts.PLAYERS), range(1, 7)
    if run.code or run.stopped:
        return _all(steps, _stops(scripts.PLAYERS, scripts.why(run, scripts.PLAYERS)))
    tree = ast.parse(text)
    chance = any(isinstance(n, ast.Attribute) and n.attr == "choices" for n in ast.walk(tree))
    make = _function(tree, "make_player")
    if make:
        items = scripts.make_players({}).items
        # The last two lines of the report are about step 6: nothing at an import, and five players at a start
        first = next((i for i in items if not i["ok"] and not re.match("Nothing appears|When you start", i["label"])), None)
        last = next((i for i in items if not i["ok"]), None)
        five = See(True, "The game has called your function 500 times, and all players are fine.") if not first else odd(first["detail"])
        main = _function(tree, "main")
        six = See(True, "Five players when you start it, and silence when another program imports it.") if not last else wait("There's no function `main` in your file yet.") if not main else odd(last["detail"])
    else:
        five, six = wait("There's no function `make_player` in your file yet."), wait("There's no function `make_player` in your file yet.")
    now = f"Your script says {_says(run.out)}." if run.out.strip() else "Your script runs, and it shows nothing yet."
    moments = len(MOMENT.findall(run.out)) >= 2
    return {
        1: See(True, "Your function gives back `30.0` and `26.0`.") if "30.0 26.0" in run.out or chance or make else wait(f"{now} The goal is `30.0 26.0`."),
        2: See(True, "`None None`: that's what is left without a `return`.") if "None None" in run.out else once(wait("Your function still gives its result back. Change `return result` to `print(result)`.")),
        3: See(True, "Chance decides now.") if chance else wait(f"{now} There's no `random.choices` in your file yet."),
        4: See(True, "Two moments in UTC, and 30 days between them.") if moments or make else wait(f"{now} The goal is two moments with a date and a time."),
        5: five, 6: six,
    }


def _script(name: str, look: Callable, steps: range) -> dict[int, See]:
    text, problem = _file(name)
    return _all(steps, problem) if problem else _once(name, look, text) or _all(steps, wait(f"`{name}` is being saved."))


# ---------------------------------------------------------------- the generator (its text) and the database

class Off(Exception):
    pass


def _counts(*tables: str) -> tuple[dict[str, int | None], dict[str, int]]:
    """How many rows each table has (None: there's no such table), and its number in Postgres. A table that was dropped and made again gets a new one."""
    from . import ready
    off = "Your database is off. The lights above the guide say how to start it."
    p = conn_params()
    if time.monotonic() < BEFORE.get("off until", 0):       # on Windows, a closed door takes more than a second to say so. The files shouldn't wait for that every time
        raise Off(off)
    if not answers(p):
        BEFORE["off until"] = time.monotonic() + 10
        raise Off(off)
    try:
        with connect() as conn:
            there = dict(rows(conn, "SELECT c.relname, c.oid::bigint FROM pg_class c WHERE c.relkind = 'r' AND c.relnamespace = 'public'::regnamespace AND c.relname = ANY(%s)", (list(tables),)))
            return {t: scalar(conn, f'SELECT count(*) FROM "{t}"') if t in there else None for t in tables}, there
    except DatabaseError:
        _, state, _ = ready._db()
        raise Off("Your database is starting. Give it some seconds." if state == ready.SOON else f"Your database {state}. The lights above the guide say how to repair that." if state == ready.NO_LOGIN
                  else off) from None
    except Exception:  # noqa: BLE001 - the generator is making the tables new right now
        raise Off("Your tables are being changed right now.") from None


def _generator(steps: range) -> tuple[ast.Module | None, dict[int, See]]:
    text, problem = _file(GENERATOR)
    if problem:
        return None, _all(steps, problem)
    tree, problem = _tree(text, "generate.py")
    return tree, _all(steps, problem) if problem else {}


def _sql_of(tree: ast.Module, name: str) -> str:
    value = _named(tree, name)
    return value.value if isinstance(value, ast.Constant) and isinstance(value.value, str) else ""


def _starts(tree: ast.Module) -> bool:
    """Do the last lines start main()?"""
    return any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "main" for top in tree.body if not isinstance(top, ast.FunctionDef) for n in ast.walk(top))


def _first_players() -> dict[int, See]:
    tree, out = _generator(range(2, 6))
    if tree:
        text = ast.unparse(tree)
        out[2] = See(True, "Your file has a `connect()`.") if _function(tree, "connect") and "import psycopg" in text else wait("`generator/generate.py` is there, but it has no function `connect()` yet.")
        out[3] = See(True, "The table is described.") if re.search(r"CREATE TABLE\s+players", _sql_of(tree, "CREATE_PLAYERS"), re.I) else wait("There's no `CREATE_PLAYERS` with a `CREATE TABLE players` in your file yet.")
        out[4] = See(True, "Your file can invent players.") if _function(tree, "make_players") and _named(tree, "COUNTRIES") is not None else wait("There's no function `make_players` in your file yet.")
        out[5] = wait("There's no function `main` in your file yet.") if not _function(tree, "main") else See(True, "`main()` is there, and the last lines start it.") if _starts(tree) else odd("`main()` is there, but nothing starts it. The last two lines of the step are missing.")
    try:
        counts, there = _counts("players")
        n, oid = counts["players"], there.get("players")
    except Off as exc:
        out[1], out[6] = once(odd(str(exc))), odd(str(exc))
        return out
    out[1] = once(wait("Your database answers. The game can't see your terminal, so look there yourself: does the line start with `(.venv)`?"))
    if n is None:
        out[6] = wait("There's no table `players` in your database yet.")
    elif oid != BEFORE.setdefault("players", oid):
        out[6] = See(True, f"Your script has made the table new, and there are still {n:,} players. No duplicates.")
    else:
        out[6] = wait(f"{n:,} players are in your database. Now run the script a second time. (You've done that already? Then tick this step yourself.)")
    return out


def _games(tree: ast.Module) -> See:
    value = _named(tree, "GAMES")
    if value is None:
        return wait("There's no list `GAMES` in your file yet.")
    try:
        games = [tuple(g) for g in ast.literal_eval(value)]
    except (ValueError, TypeError, SyntaxError):
        return wait("The game can't read your list `GAMES`. Every game should be written out, like the first four.")
    if short := next((g for g in games if len(g) != 4), None):
        return odd(f"Every game needs four values: number, name, category and smallest bet. This one has {len(short)}: `{str(short)[:70]}`.")
    for i, what in ((0, "number"), (1, "name")):
        seen = [g[i] for g in games]
        if twice := next((x for x in seen if seen.count(x) > 1), None):
            return odd(f"Two games have the {what} `{twice}`. Every {what} can be there only once.")
    if len(games) < 20:
        return wait(f"{len(games)} games so far, so {20 - len(games)} more to go.")
    kinds = {g[2] for g in games}
    if len(kinds) < 3:
        return odd(f"{len(games)} games, but only {len(kinds)} {'category' if len(kinds) == 1 else 'categories'}. It should be at least 3.")
    if _named(tree, "GAME_WEIGHTS") is None:
        return wait(f"{len(games)} games in {len(kinds)} categories. Now the line with `GAME_WEIGHTS` is missing.")
    return See(True, f"{len(games)} games in {len(kinds)} categories.")


def _transaction(tree: ast.Module) -> See:
    f = _function(tree, "make_transaction")
    if not f:
        return wait("There's no function `make_transaction` in your file yet.")
    if len(f.args.args) != 3:
        return odd(f"`make_transaction` gets {len(f.args.args)} value{'' if len(f.args.args) == 1 else 's'}, and it should be three: `(transaction_id, players, now)`.")
    back = [n.value for n in ast.walk(f) if isinstance(n, ast.Return)]
    if not back or back[-1] is None:
        return odd("`make_transaction` gives nothing back. It needs a `return` at its end.")
    if isinstance(back[-1], (ast.Tuple, ast.List)) and len(back[-1].elts) != 5:
        return odd(f"`make_transaction` gives back {len(back[-1].elts)} values, and the table has five columns.")
    return See(True, "`make_transaction` is there. The line at the end of the step shows if it works.")


def _bets_and_payments() -> dict[int, See]:
    tree, out = _generator(range(1, 6))
    if tree:
        sql = _sql_of(tree, "CREATE_TABLES")
        missing = [t for t in ("games", "bets", "transactions") if not re.search(rf"CREATE TABLE\s+{t}\b", sql, re.I)]
        out[1] = See(True, "All three tables are described.") if not missing else wait("There's no `CREATE_TABLES` in your file yet.") if not sql else odd(f"`CREATE_TABLES` has no `CREATE TABLE {missing[0]}`.")
        out[2] = _games(tree)
        out[3] = See(True, "`make_bet` is there.") if _function(tree, "make_bet") else wait("There's no function `make_bet` in your file yet.")
        out[4] = _transaction(tree)
        main = _function(tree, "main")
        out[5] = wait("There's no function `main` in your file.") if not main else wait("`main()` is still the old one: it only saves players.") if "COPY bets" not in ast.unparse(main) else \
            See(True, "`main()` saves all four tables.") if _starts(tree) else odd("`main()` is there, but nothing starts it. The last two lines of the file are missing.")
    try:
        n, _ = _counts("players", "games", "bets", "transactions")
    except Off as exc:
        out[6] = odd(str(exc))
        return out
    if gone := [t for t, c in n.items() if c is None]:
        out[6] = wait(f"There's no table `{gone[0]}` in your database yet.")
    else:
        text = ", ".join(f"{c:,} {t}" for t, c in n.items())
        out[6] = See(True, f"In your database: {text}.") if n["bets"] >= 100_000 and n["transactions"] >= 1000 and n["games"] >= 20 else odd(f"In your database: {text}. It should be 100,000 bets.")
    return out


# ---------------------------------------------------------------- a query in a file

def _query(name: str, step: int) -> dict[int, See]:
    text, problem = _file(name)
    if problem:
        return {step: problem}
    if not re.search(r"\bselect\b", text, re.I):
        return {step: odd(f"`{name}` is there, but there's no `SELECT` in it.")}
    return {step: See(True, f"`{name}` is saved. **Run checks** says if the numbers are right.")}


# ---------------------------------------------------------------- 1.2 and 1.G

def _env() -> See:
    if not (ROOT / ".env").is_file():
        near = next((n for n in (".env.txt", "env", "env.txt") if (ROOT / n).is_file()), None)
        return odd(f"There's a file `{near}`. Its name must be exactly `.env`: right-click it, and choose **Rename…**") if near else wait("There's no file `.env` in the project folder yet.")
    env = read_env()
    missing = [k for k in ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB") if not env.get(k)]
    if len(missing) == 3:
        return odd(f"`.env` is there, but it has none of the three lines. {DISK}")
    if missing:
        return odd(f"In `.env`, there's no value for `{missing[0]}`.")
    if env["POSTGRES_PASSWORD"] == "change-me-to-something-long":
        return odd("`.env` still has the password from this page. Write one of your own.")
    return See(True, "`.env` is there, with all three values.")


def _compose() -> See:
    found = next((n for n in COMPOSE if (ROOT / n).is_file()), None)
    if not found:
        near = next((n for n in ("docker-compose.yml.txt", "docker-compose", "docker-compose.txt") if (ROOT / n).is_file()), None)
        return odd(f"There's a file `{near}`. Its name must be exactly `docker-compose.yml`.") if near else wait("There's no `docker-compose.yml` in the project folder yet.")
    text = _read(ROOT / found)
    if not text.strip():
        return odd(f"`{found}` is there, but on your disk it's still empty. {DISK}")
    if tab := next((i for i, line in enumerate(text.splitlines(), 1) if re.match(r" *\t", line)), None):
        return odd(f"Line {tab} of `{found}` begins with a tab. YAML only takes spaces.")
    if not re.search(r"image:\s*['\"]?postgres", text):
        return odd(f"`{found}` has no line `image: postgres:16`.")
    if "/var/lib/postgresql/data" not in text:
        return odd(f"`{found}` has no volume, so your data would be deleted together with the container.")
    return See(True, f"`{found}` is there, with Postgres and a volume.")


def _database() -> dict[int, See]:
    from . import ready
    out = {2: _env(), 3: _compose()}
    on, state, _ = ready._db()
    if not on:
        out[4] = wait("The database is starting. Give it some seconds.") if state == ready.SOON else odd("The database answers, but it doesn't take the password from your `.env`. The lights above the guide say how to repair that.") if state == ready.NO_LOGIN \
            else wait("Nothing answers on the port of your database yet.")
        out[6] = wait("Your database is off, so DBeaver can't reach it.")
        return out
    out[4] = See(True, "Your database runs, and the game can log in.")
    try:
        with connect() as conn:         # DBeaver says its name to Postgres
            here = scalar(conn, "SELECT count(*) FROM pg_stat_activity WHERE application_name ILIKE 'dbeaver%%' AND datname = current_database()", ())
    except Exception:  # noqa: BLE001
        here = 0
    out[6] = See(True, "DBeaver is connected to your database.") if here else wait("The game doesn't see DBeaver in your database yet. (It says *Connected*? Then tick this step yourself.)")
    return out


def _like_the_commit(name: str) -> bool:
    ok, text = git("show", f"HEAD:{name}")
    return ok and text.split() == _read(ROOT / name).split()


def _saved_with_git() -> dict[int, See]:
    """No `git status` and no `git diff` here: both can write into Git's index, and the player's own command would find it locked."""
    ok, top = git("rev-parse", "--show-toplevel")
    if not ok or Path(top).resolve() != ROOT.resolve():
        return _all((1, 3, 5, 6, 7), odd("The project folder has no Git history of its own yet. Run `git init` there."))
    name, mail = git("config", "user.name")[1], git("config", "user.email")[1]
    out = {1: See(True, "Git knows your name and your email.") if name and mail else wait(f"Git doesn't know your {'name' if not name else 'email'} yet.")}

    saved = git_task._files("HEAD")
    chosen = set(git("diff-index", "--cached", "--name-only", "HEAD")[1].splitlines())
    if ".env" in chosen or ".env" in saved:
        out[3] = odd("Stop: `.env` is chosen for the next commit, and your password is in it. Run `git rm --cached .env`." if ".env" in chosen else "`.env` is in a commit, and your password is in it. **Run checks** says how to repair that.")
    elif GENERATOR in saved:
        out[3] = See(True, "Your generator is in a commit.")
    else:
        out[3] = wait(f"{len(chosen)} file{' is' if len(chosen) == 1 else 's are'} chosen. Look at them with `git status`, and then save them with `git commit`." if chosen else "Your generator isn't in a commit yet.")

    report, path = "sql/1.S2_bets_by_status.sql", ROOT / "sql/1.S2_bets_by_status.sql"
    if report.lower() in saved:
        empty = not path.is_file() or not _read(path).strip()
        if empty:
            BEFORE["report"] = True
            out[4] = once(wait("Your report is empty on the disk now. `git diff` shows what's gone, and `git restore` brings it back."))
        elif BEFORE.get("report") and _like_the_commit(report):
            out[4] = See(True, "Your report was empty, and now it's back.")
        else:
            out[4] = once(wait("Your report is still complete. Delete everything in it, and save the file."))

    branch, home = git("branch", "--show-current")[1], git_task.REPORT.lower() in saved
    merged = git_task._merged_branch(git_task._reflog()) if home else None
    made = bool(git("log", "--all", "--format=%h", "-n", "1", "--", *git_task._any(git_task.REPORT))[1])
    if merged and branch != merged:
        left = bool(git("branch", "--list", merged)[1])
        out[5] = out[6] = See(True, "Maya's report was made on a branch.")
        out[7] = See(True, f"The report is on your main line now. The branch `{merged}` has done its job, so you can delete it." if left else "The report is on your main line, and the branch is gone.")
        return out
    there = (ROOT / git_task.REPORT).is_file()
    if made and not home:
        out[5] = See(True, "The report is in a commit on its branch.")
        out[6] = See(True, f"You're on `{branch}` again, and the report isn't in your folder.") if not there else wait("The report is still in your folder.")
        out[7] = wait("Your main line doesn't have the report yet.")
    elif made:
        out[5] = See(True, f"The report is in a commit on `{branch}`.")
        out[6] = wait(f"You're still on the branch `{branch}`.")
        out[7] = wait("Your main line doesn't have the report yet.")
    else:
        out[5] = wait(f"`{git_task.REPORT}` is there. Now it needs a commit." if there else f"You're on the branch `{branch}`, and there's no file `{git_task.REPORT}` yet.")
        out[6] = out[7] = wait("Maya's report isn't in a commit yet.")
    return out


# ---------------------------------------------------------------- Level 2: the scripts that write files, and the files

EXPORT, PARTITION, CLEAN = "pipelines/export_bets.py", "pipelines/partition_bets.py", "pipelines/clean_feed.py"
MONTHLY = "sql/2.4_lake_monthly.sql"
QUIET = 2.0         # seconds. The game opens a data file only when nobody has written into it for so long: on Windows, an open file can't be replaced
FEED_COLUMNS = ("round_id", "played_at", "player_id", "game_code", "stake", "win", "schema_version")


class Busy(Exception):
    """The player's script is writing right now."""


def _files_say(key: str, paths: list[Path], read: Callable):
    """What `read` finds in the player's data files. It opens them only when they are new, and only when they are finished."""
    try:
        stats = [(p.as_posix(), s.st_mtime_ns, s.st_size) for p in paths for s in (p.stat(),)]
    except OSError:
        raise Busy from None
    if KEPT.get(key, (None,))[0] != stats:
        if time.time() - max(s[1] for s in stats) / 1e9 < QUIET:
            raise Busy
        try:
            KEPT[key] = (stats, read())
        except Exception:  # noqa: BLE001 - half a file, or one that disappears at this moment
            raise Busy from None
    return KEPT[key][1]


def _parquet(path: Path) -> tuple[int, list[str]]:
    """How many rows a Parquet file has, and its columns. Both stand at its end, so the game doesn't read the data."""
    import pyarrow.parquet as pq
    with path.open("rb") as f:
        meta = pq.read_metadata(f)
    return meta.num_rows, meta.schema.to_arrow_schema().names


def _csv(path: Path) -> tuple[int, str, str]:
    """How many rows a CSV has (without its header), its first line and its second one."""
    with path.open("rb") as f:
        first, second = (f.readline().decode("utf-8-sig", "replace").strip() for _ in range(2))
        f.seek(0)
        lines = sum(block.count(b"\n") for block in iter(lambda: f.read(1 << 20), b""))
    return lines - 1, first, second


def _bare_sql(text: str) -> str:
    return re.sub(r"--[^\n]*", "", text)


def _export() -> dict[int, See]:
    text, problem = _file(EXPORT)
    tree, problem = (None, problem) if problem else _tree(text, "export_bets.py")
    if problem:
        return _all((1, 2, 3), problem)
    code, main, out = ast.unparse(tree), _function(tree, "main"), {}
    out[1] = See(True, "Your file has a `connect()` that reads from Postgres.") if _function(tree, "connect") and "ATTACH" in code else wait(f"`{EXPORT}` is there, but it has no function `connect()` yet.")
    try:
        bets = _counts("bets")[0]["bets"]
        problem = None if bets else odd("Your database has no bets. Run `python generator/generate.py` first.")
    except Off as exc:
        bets, problem = None, odd(str(exc))
    out[2] = wait("There's no function `main` in your file yet.") if not main else odd("`main()` is there, but nothing starts it. The last two lines of the step are missing.") if not _starts(tree) \
        else problem or once(wait(f"Your database has {bets:,} bets. Run the script: does it find the same number? Then tick this step yourself."))

    csv, parquet = level2.RAW_CSV, level2.RAW_PARQUET
    missing = [p for p in (csv, parquet) if not p.is_file()]
    if not main or "COPY" not in ast.unparse(main):
        out[3] = wait("`main()` doesn't write a file yet.")
    elif missing:
        out[3] = problem or wait(f"The lines are in `main()`. There's no `{level2._rel(missing[0])}` yet, so run the script again.")
    else:
        try:
            (n, first, second), (m, _) = _files_say("export", [csv, parquet], lambda: (_csv(csv), _parquet(parquet)))
        except Busy:
            out[3] = wait("Your script is writing the files right now.")
            return out
        if sorted(first.lower().split(",")) != sorted(level2.BET_COLS):
            out[3] = odd("The first line of `bets.csv` isn't the header with the nine columns. Is `HEADER` in the brackets?")
        elif second and not re.search(r"T[\d:.]+(?:Z|[+-]\d\d)", second):
            out[3] = odd("The times in `bets.csv` have no time zone. Is the `TIMESTAMPFORMAT` in the brackets, with `%z` at its end?")
        elif n != m or bets and n != bets:
            out[3] = odd(f"`bets.csv` has {n:,} bets, `bets.parquet` has {m:,}" + (f", and your database has {bets:,}" if bets else "") + ". Run the script again.")
        else:
            out[3] = See(True, f"Both files are there, with {n:,} bets in each of them.")
            out[2] = See(True, "Your script finds the bets.")
    return out


def _duckdb_app() -> bool:
    """Is DuckDB's terminal app installed? The game may be older than the installation, and then it doesn't have the new PATH. So it looks into winget's folder too."""
    home = os.environ.get("LOCALAPPDATA")
    return bool(shutil.which("duckdb") or home and next(Path(home, "Microsoft/WinGet/Packages").glob("DuckDB.cli*/duckdb.exe"), None))


def _own_query(text: str, name: str) -> tuple[str, See | None]:
    """The query that the player writes into a frame with COPY, and what's still wrong with it."""
    copy = re.search(r"COPY\s*\((.*)\)\s*TO\b", _bare_sql(text), re.S | re.I)
    if not copy:
        return "", odd(f"`{name}` has no `COPY ( … ) TO` that writes the file.")
    query = copy.group(1)
    if not re.search(r"\bselect\b", query, re.I):
        return query, wait("The frame is there. Your query is still missing: it goes between the brackets of `COPY`.")
    if ";" in query:
        return query, odd("There's a `;` inside the brackets of `COPY`. Your query ends without it there.")
    if re.search(r"\blimit\s+\d", query, re.I):
        return query, odd("Your query still has a `LIMIT`, so most rows stay behind.")
    return query, None


def _partition() -> dict[int, See]:
    out = {1: See(True, "DuckDB's terminal is installed.") if _duckdb_app() else once(wait("The game doesn't find `duckdb` on your computer yet. (It opens in your terminal? Then tick this step yourself.)"))}
    text, problem = _file(PARTITION)
    if not problem:
        problem = _tree(text, "partition_bets.py")[1]
    if not problem:
        query, problem = _own_query(text, PARTITION)
        lost = [] if "*" in query else [c for c in level2.BET_COLS if not re.search(rf"\b{c}\b", query, re.I)]
        problem = problem or (
            odd("Your query has no column `placed_month` yet.") if not re.search(r"\bplaced_month\b", query, re.I) else
            odd(f"The lake needs every column of the bet, and your query leaves out `{lost[0]}`.") if lost else
            odd("The line with `SET TimeZone = 'UTC'` is missing, so some bets would go into the wrong month.") if not re.search(r"SET\s+TimeZone", _bare_sql(text), re.I) else None)
    out[3] = problem or See(True, "The script is there, with your query.")

    folder = level2.BETS_DIR
    try:
        files = [p for p in folder.rglob("*.parquet") if p.is_file()] if folder.is_dir() else []
    except OSError:             # the script is emptying the folder
        out[4] = wait("Your script is writing the files right now.")
        return out
    if not files:
        out[4] = wait("There's nothing in `data/lake/bets` yet.")
        return out
    months = {p.parent.name for p in files}
    if strange := next((m for m in sorted(months) if not level2.PART_RE.match(m)), None):
        where = "directly in `data/lake/bets`, not in a month folder" if strange == "bets" else f"in a folder `{strange}`. The names must look like `placed_month=2026-03`"
        out[4] = odd(f"There are Parquet files {where}.")
        return out
    try:
        n = _files_say("lake", files, lambda: sum(_parquet(p)[0] for p in files))
        raw = _files_say("raw", [level2.RAW_PARQUET], lambda: _parquet(level2.RAW_PARQUET)[0]) if level2.RAW_PARQUET.is_file() else n
    except Busy:
        out[4] = wait("Your script is writing the files right now.")
        return out
    what = f"{len(months)} month folder{'' if len(months) == 1 else 's'} with {n:,} bets"
    out[4] = See(True, f"{what}: as many as in `bets.parquet`.") if n == raw else odd(f"{what}, but `bets.parquet` has {raw:,}. " + (
        "Some bets are there twice. Is `OVERWRITE` in the brackets?" if n > raw else "Run the script again."))
    return out


def _monthly() -> dict[int, See]:
    text, problem = _file(MONTHLY)
    if problem:
        return {3: problem}
    sql = _bare_sql(text)

    def has(word: str) -> bool:
        return bool(re.search(rf"\b{word}\b", sql, re.I))
    if not has("select"):
        return {3: odd(f"`{MONTHLY}` is there, but there's no `SELECT` in it.")}
    if "data/lake/bets" not in sql.replace("\\", "/"):
        return {3: odd("Your query doesn't read `data/lake/bets`. The report should come from the lake, not from Postgres.")}
    # In the order of the guide's list
    todo = [text for ok, text in (
        (has("status"), "Your query still takes all bets. Keep only the settled ones, with a `WHERE` on `status`."),
        (has("ggr"), "There's no column `ggr` yet."),
        (has("margin_pct"), "There's no column `margin_pct` yet."),
        (has("round"), "The numbers aren't rounded to 2 decimals yet."),
        (has("settled_bets"), "`count(*)` needs the name `settled_bets`."),
        (has("month"), "`placed_month` needs the name `month`."),
    ) if not ok]
    return {3: wait(todo[0]) if todo else See(True, "All four columns are there. **Run checks** says if the numbers are right.")}


def _feed() -> dict[int, See]:
    text, problem = _file(CLEAN)
    problem = problem or _tree(text, "clean_feed.py")[1] or _own_query(text, CLEAN)[1]
    if problem:
        return {4: problem}
    if not level2.FEED_OUT.is_file():
        return {4: wait("Your query is in the script. There's no `data/lake/provider_rounds.parquet` yet, so run it.")}
    try:
        n, names = _files_say("feed", [level2.FEED_OUT], lambda: _parquet(level2.FEED_OUT))
    except Busy:
        return {4: wait("Your script is writing the file right now.")}
    if missing := [c for c in FEED_COLUMNS if c not in [x.lower() for x in names]]:
        return {4: odd(f"`provider_rounds.parquet` has no column `{missing[0]}` yet.")}
    return {4: See(True, "`provider_rounds.parquet` is there, with all seven columns.") if n else odd("`provider_rounds.parquet` is there, but it has no rows. Look at your `WHERE`: `NOT test` keeps nothing.")}


# {task: (how to look, how many seconds until the page asks again, the files and folders whose names must be exactly right)}
TASKS: dict[str, tuple] = {
    "1.2": (_database, 8),
    "1.P1": (lambda: _script(scripts.BET, _bet, range(2, 8)), 3, scripts.BET),
    "1.P2": (lambda: _script(scripts.BETS, _bets, range(1, 8)), 3, scripts.BETS),
    "1.P3": (lambda: _script(scripts.PLAYERS, _players, range(1, 7)), 3, scripts.PLAYERS),
    "1.3": (_first_players, 5, GENERATOR),
    "1.5": (_bets_and_payments, 5, GENERATOR),
    "1.S2": (lambda: _query("sql/1.S2_bets_by_status.sql", 6), 4, "sql/1.S2_bets_by_status.sql"),
    "1.S3": (lambda: _query("sql/1.S3_deposits_per_player.sql", 6), 4, "sql/1.S3_deposits_per_player.sql"),
    "1.G": (_saved_with_git, 5, GENERATOR, "practice", "sql"),
    "1.8": (lambda: _query("sql/1.8_top_players.sql", 5), 4, "sql/1.8_top_players.sql"),
    "2.2": (_export, 5, EXPORT, "data"),
    "2.3": (_partition, 4, PARTITION, "data"),
    "2.4": (_monthly, 4, MONTHLY),
    "2.6": (_feed, 4, CLEAN, "data"),
}


def look(mid: str) -> dict:
    """{"steps": {number: {"done", "text", "odd", "gone"}}, "every": seconds}"""
    see, every, *names = TASKS[mid]
    with LOCK:
        found = see()
    # The work itself is fine, so the ticks stay. But whatever the game says about the next step, the name comes first
    if rename := next(filter(None, map(other_letters, names)), ""):
        found = {n: s if s.done else odd(rename)._replace(gone=s.gone) for n, s in found.items()}
    return {"steps": {n: s._asdict() for n, s in sorted(found.items())}, "every": every}
