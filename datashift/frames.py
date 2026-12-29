"""Follows the tables of a pandas script (task 2.D): how many rows and how much money are in each of them, line after line.

The script runs in a process of its own, in a temporary folder with copies of the files: `python -m datashift.frames <notes> <script>`. That process
writes down every table that is new or different after a line. The sentences about them come from the game's own process, so only the first
half of this file needs pandas, and the game also starts without it.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import traceback
from contextlib import contextmanager
from importlib.util import find_spec
from pathlib import Path

from .paths import ROOT
from .tools import support_files as files

SCRIPT = "pipelines/goodwill.py"
RESULT = "data/lake/goodwill_by_country.csv"
MISSING = "The library pandas isn't installed yet. Run: `python -m pip install -r requirements.txt`"
MOST, SECONDS = 24, 30          # tables in one picture, and how long a script may take. The first import of pandas can be slow


# ------------------------------------------------------------------ in the process of the script

def _text(v, column: str) -> str | None:
    """A value like in the printed table. None is an empty place (NaN)."""
    import pandas as pd
    if v is None or v is pd.NaT or isinstance(v, float) and v != v:
        return None
    text = f"{v:,.2f}" if isinstance(v, float) and column == "amount" else str(v)
    return text if len(text) <= 24 else text[:23] + "…"


def facts(t) -> dict:
    """What the picture needs to know about one table."""
    import pandas as pd
    if isinstance(t, pd.Series):
        t = t.rename(t.name or "value").to_frame()
    if t.index.name or isinstance(t.index, pd.MultiIndex):          # after groupby, the country stands in the index
        t = t.reset_index() if not {n for n in t.index.names} & set(t.columns) else t
    out: dict = {"rows": len(t), "columns": [str(c) for c in t.columns][:8], "types": {str(c): str(t[c].dtype) for c in list(t.columns)[:8] if isinstance(t[c], pd.Series)}}
    out["empty"] = {c: int(t[c].isna().sum()) for c in out["types"] if c in t.columns and t[c].isna().any()}
    out["money"] = None
    if "amount" in out["types"]:
        out["money"] = round(float(t["amount"].sum()), 2) if pd.api.types.is_numeric_dtype(t["amount"]) else "text"
    if "credit" in out["types"]:
        out["ids"], out["total_row"] = int(t["credit"].nunique()), bool((t["credit"].astype(str) == "TOTAL").any())
        out["copies"] = int(t.duplicated().sum())
    if "country" in out["types"]:
        out["namibia"] = bool((t["country"].astype(str) == "NA").any())
    if "player" in out["types"]:
        out["players"] = int(t["player"].nunique())
        seen = [str(v) for v in t["player"].head(300) if v == v and str(v)]
        out["looks"] = next((v for v in seen if len(v.split(".")[0]) < 6), seen[0] if seen else "")            # the best example has lost its zeros
    some = [0, 1, 2, len(t) - 1] if len(t) > 5 else range(len(t))
    out["head"] = [[_text(v, str(c)) for c, v in list(zip(t.columns, t.iloc[i]))[:8]] for i in some]
    return out


class Follow:
    """Looks at the tables after each line of one file."""

    def __init__(self, code: str, name: str) -> None:
        self.name, self.steps, self.seen, self.first = name, [], {}, {}
        for n in ast.walk(ast.parse(code)):
            if isinstance(n, ast.stmt):
                end = n.body[0].lineno if getattr(n, "body", None) else n.end_lineno + 1
                for line in range(n.lineno, max(n.lineno + 1, end)):
                    self.first[line] = n.lineno
        self.at: dict = {}

    def trace(self, frame, event, arg):
        if frame.f_code.co_filename != self.name or frame.f_code.co_name.startswith("<") and frame.f_code.co_name != "<module>":
            return None
        if frame in self.at and len(self.steps) < MOST:
            self.look(frame, self.at[frame])
        self.at[frame] = self.first.get(frame.f_lineno, frame.f_lineno)
        return self.trace

    def look(self, frame, line: int) -> None:
        import sys as s
        pd = s.modules.get("pandas")
        if pd is None or not hasattr(pd, "Series"):
            return
        for name, t in list(frame.f_locals.items()):
            if not isinstance(t, (pd.DataFrame, pd.Series)) or isinstance(t, pd.Series) and t.name != "amount" or name.startswith("_"):
                continue
            now = facts(t)
            if self.seen.get(name) != now:
                self.steps.append({"line": line, "name": name, "was": self.seen.get(name), **now})
                self.seen[name] = now


def main(notes: str, name: str) -> None:
    sys.path = [str(Path(name).resolve().parent), *(p for p in sys.path[1:] if p != os.environ.get("DATASHIFT_REPO"))]         # like `python <script>`
    sys.argv = [name]
    code = Path(name).read_text(encoding="utf-8-sig")
    out: dict = {"steps": [], "end": "error", "seen": None}
    try:
        follow = Follow(code, name)
        out["steps"], program = follow.steps, compile(code, name, "exec", dont_inherit=True)
        sys.settrace(follow.trace)
        try:
            exec(program, {"__name__": "__main__", "__file__": name})
            out["end"] = "done"
        except SystemExit as exc:
            out["end"] = "done" if not exc.code else "exit"
        finally:
            sys.settrace(None)
    except Exception as exc:
        from . import pyerrors
        traceback.print_exc()
        out["seen"] = pyerrors.remember(exc, Path(name).name)
    Path(notes).write_text(json.dumps(out), encoding="utf-8")


# ------------------------------------------------------------------ in the process of the game

def ready() -> bool:
    return find_spec("pandas") is not None


@contextmanager
def sandbox(world: files.World | None = None, total=None):
    """A temporary project folder with the player's scripts. The files come from the player's own folder, or from the game (`world`)."""
    with tempfile.TemporaryDirectory(prefix="datashift-", ignore_cleanup_errors=True) as name:
        tmp = Path(name)
        for d in ("pipelines", "data/lake", files.FOLDER):
            (tmp / d).mkdir(parents=True, exist_ok=True)
        for f in (ROOT / "pipelines").glob("*.py"):
            shutil.copy(f, tmp / "pipelines" / f.name)
        if world is None:
            for f in (files.CREDITS, files.PLAYERS):
                shutil.copy(ROOT / f, tmp / f)
        else:
            files.write(tmp, world, total)
        yield tmp


def follow(name: str, code: str = "", world: files.World | None = None, total=None) -> dict:
    """Runs a script on copies of the player's files, or on the ones of `world`: {"steps", "end", "why", "result"}. The result is the text of
    its report, or None. With `code`, it runs this text under that name."""
    from .checks import python_task
    with sandbox(world, total) as tmp:
        if code:
            (tmp / name).write_text(code, encoding="utf-8")
        notes, repo = tmp / "notes.json", str(Path(__file__).parents[1])
        source = (tmp / name).read_text(encoding="utf-8-sig")
        run = python_task.run_python("-m", "datashift.frames", str(notes), name, cwd=tmp, seconds=SECONDS,
                                     more={"DATASHIFT_REPO": repo, "PYTHONPATH": os.pathsep.join(p for p in (repo, os.environ.get("PYTHONPATH")) if p)})
        try:
            out = json.loads(notes.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            out = {"steps": [], "end": "long", "seen": None}
        try:
            result = (tmp / RESULT).read_text(encoding="utf-8-sig") if (tmp / RESULT).is_file() else None
        except (OSError, ValueError):
            result = ""
        why = "" if out["end"] == "done" else "It ended too early, with `exit()`, and it doesn't say why." if out["end"] == "exit" else python_task.why(run._replace(source=source, seen=out["seen"]), name)
    whole = _statements(source) if out["steps"] else {}
    for s in out["steps"]:
        s["code"] = whole.get(s["line"], "")
    return {"steps": out["steps"], "end": out["end"], "why": why, "result": result, "own_stop": bool(out["seen"]) and _own_stop(source, out["seen"]["line"])}


def _statements(source: str) -> dict[int, str]:
    """What stands in each line. A statement over several lines comes in one piece, and of a loop, it's only the head."""
    out = {}
    for n in ast.walk(ast.parse(source)):
        if isinstance(n, ast.stmt):
            text = source.splitlines()[n.lineno - 1] if getattr(n, "body", None) else ast.get_source_segment(source, n) or ""
            out[n.lineno] = re.sub(r"(?<=[(\[]) | (?=[)\].])", "", " ".join(text.split()))[:300]
    return out


def _own_stop(source: str, line: int) -> bool:
    """Did the script stop by itself, with `raise` or `assert`?"""
    return any(isinstance(n, (ast.Raise, ast.Assert)) and n.lineno <= line <= n.end_lineno for n in ast.walk(ast.parse(source)))


def told(steps: list[dict], total: float | None) -> list[dict]:
    """The steps with a sentence for each, and with what the page shows. `total` is the right one."""
    out = []
    for i, s in enumerate(steps):
        old = _parent(s, steps[:i])
        text, bad = say(s, old, total)
        out.append({**{k: s[k] for k in ("line", "code", "name", "rows", "money", "columns", "head", "empty")}, "say": text, "bad": bad,
                    "before": {"rows": old["rows"], "money": old["money"]} if old else None,
                    "new": [c for c in s["columns"] if old and (c not in old["columns"] or old["types"].get(c) != s["types"].get(c))]})
    return out


def right_total() -> float | None:
    """The last row of the player's file: what Support's own tool says."""
    try:
        last = (ROOT / files.CREDITS).read_text(encoding="utf-8").rstrip().rsplit("\n", 1)[-1].split(";")
        return float(last[-1].replace(".", "").replace(",", ".")) if last[0] == "TOTAL" else None
    except (OSError, ValueError):
        return None


def _n(n: float) -> str:
    return f"{n:,}"


def _rows(n: int, what: str = "row") -> str:
    return f"{_n(n)} {what}{'' if n == 1 else 's'}"


def _parent(step: dict, earlier: list[dict]) -> dict | None:
    """The table that this one comes from: the same name, or the last one that stands in this line and knows the credits."""
    if step["was"]:
        return step["was"]
    names = set(re.findall(r"\w+", re.sub(r"\"[^\"]*\"|'[^']*'", "", step["code"].split("=", 1)[-1])))
    from_ = [x for x in reversed(earlier) if x["name"] in names]
    return next((x for x in from_ if "ids" in x), from_[0] if from_ else None if "read_" in step["code"] or not earlier else earlier[-1])


def _euros(x: float) -> str:
    return f"€{abs(x):,.2f}"


def say(step: dict, old: dict | None, total: float | None) -> tuple[str, bool]:
    """What this line has done, in one or two sentences, and if it's a problem."""
    good: list[str] = []
    bad: list[str] = []
    columns, empty, types, money = step["columns"], step["empty"], step["types"], step["money"]
    number = lambda c: c in types and types[c].startswith(("float", "int"))             # noqa: E731
    before = old or {"rows": step["rows"], "empty": {}, "types": {}, "money": None, "columns": []}
    more = step["rows"] - before["rows"] if old else 0
    grouped = "country" in types and "ids" not in step and "since" not in types and step["rows"] < 40
    if len(columns) == 1 and ";" in columns[0]:
        return "pandas sees only one column. The values in this file have a `;` between them, so it needs `sep=\";\"`.", True
    if "credit" in columns and not old:
        lost = [c for c in ("player", "date") if number(c)]
        if lost:
            bad.append(f"pandas has guessed that `{lost[0]}` is a number" + (f": `{step['looks'].split('.')[0].zfill(6)}` is now `{step['looks']}`." if lost[0] == "player" and step.get("looks") else "."))
        elif money == "text" and not empty:
            good.append("Every column is still text, exactly like in the file.")
        elif empty:
            good.append(f"The empty places in `{next(iter(empty))}` are `NaN` now. That's how pandas writes \"nothing\".")
    if "since" in types and "credit" not in types and (not old or empty.get("country") != before["empty"].get("country")) and empty.get("country"):
        bad.append(f"{_rows(empty['country'], 'player')} {'has' if empty['country'] == 1 else 'have'} no country. In the file, there's `NA`, for Namibia. pandas reads that as \"nothing\".")
    elif "since" in types and "credit" not in types and not old:
        good.append("Every row has a country, and `NA` is still there.")
    if old and before["money"] == "text" and isinstance(money, float):
        good.append("`amount` is a number now, so pandas can add it up.")
    if not grouped and old and before.get("total_row") and step.get("total_row") is False and "country" not in types:
        good.append("The row `TOTAL` is gone.")
        more += 1
    if not grouped and more < 0 and "since" in types and step["rows"] == step.get("players"):
        good.append(f"{_rows(-more, 'old home')} {'is' if more == -1 else 'are'} gone. Every player is there once.")
    elif not grouped and more < 0 and "credit" in types and before.get("copies") and before["copies"] == -more and "country" not in types:
        good.append(f"{_rows(-more, 'repeated row')} {'is' if more == -1 else 'are'} gone.")
    elif "credit" in types and "country" in types and "country" not in before["types"] and old:             # this is the merge
        credits = before["rows"] - bool(before.get("total_row") and not step.get("total_row"))
        lost, twice = max(0, before.get("ids", 0) - bool(before.get("total_row") and not step.get("total_row")) - step["ids"]), step["rows"] > credits or step["copies"] < before.get("copies", 0)
        if lost:
            bad.append(f"{_rows(lost, 'credit')} {'is' if lost == 1 else 'are'} lost: they have no player that stands in the other table.")
        if twice or step["rows"] > step["ids"] + before.get("copies", 0) - lost:
            bad.append("Players who have moved stand twice in the other table. So their credits are here twice, too.")
        if before.get("copies"):
            bad.append(f"And {_rows(before['copies'], 'repeated row')} {'is' if before['copies'] == 1 else 'are'} still in there.")
        if step.get("total_row"):
            bad.append("The row `TOTAL` is still in there, like a credit.")
        if not bad:
            good.append("Every credit has found its player's country" + (f", only {_rows(empty['country'])} {'has' if empty['country'] == 1 else 'have'} none." if empty.get("country") else "."))
    elif not grouped and more:
        good.append(f"{_rows(abs(more))} {'less' if more < 0 else 'more'} than before.")
    if old and before["empty"].get("country") and not empty.get("country") and "credit" in types:
        good.append(f"{_rows(before['empty']['country'])} had no country. Now they have a name for it.")
    if grouped:
        if old and isinstance(money, float) and isinstance(before["money"], float) and money < before["money"] - 0.004:
            bad.append(f"{_euros(before['money'] - money)} {'have' if before['money'] - money != 1 else 'has'} disappeared here: `groupby` leaves out every row without a country.")
        if not step.get("namibia"):
            bad.append("There's no row for Namibia.")
        if not bad:
            good.append("One row for each country, and Namibia is there.")
    if isinstance(money, float) and total is not None and grouped:
        if abs(money - total) < 0.005:
            good.append("Together, that's exactly Support's total.")
        else:
            bad.append(f"Together, that's {_euros(money - total)} {'more' if money > total else 'less'} than Support says.")
    return " ".join(bad or good) or "The table has changed.", bool(bad)


_KEPT: dict[str, tuple[str, dict]] = {}
_ONE = threading.Lock()


def _kept(which: str, name: str, code: str) -> dict:
    """The page asks again whenever the player comes back. The script only runs again if something has changed."""
    mark = hashlib.sha256(code.encode() + b"".join((ROOT / f).read_bytes() for f in (files.CREDITS, files.PLAYERS))).hexdigest()
    with _ONE:
        if _KEPT.get(which, ("",))[0] != mark:
            out = follow(name, code)
            _KEPT[which] = (mark, {"steps": told(out["steps"], right_total()), "end": out["end"], "own_stop": out["own_stop"],
                                   "why": out["why"] and f"{out['why'].rstrip('.')}. {(getattr(out['why'], 'why', None) or {}).get('what') or ''}".strip()})
        return _KEPT[which][1]


def picture() -> dict:
    """Priya's script and the player's own one, for the guide of 2.D. `missing` says what isn't there yet."""
    if not all((ROOT / f).is_file() for f in (files.CREDITS, files.PLAYERS)):
        return {"missing": "Run `python -m datashift.tools.support_files` (step 1). Then this picture shows what every line does to the money."}
    if not ready():
        return {"missing": MISSING + ", and start the game again."}
    out = {"total": right_total(), "priya": _kept("priya", files.PRIYA, files.OLD), "own": None}
    path = ROOT / SCRIPT
    if path.is_file():
        try:
            code = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            code = ""
        if code.strip() and len(code) < 20_000:
            out["own"] = _kept("own", SCRIPT, code)
    return out


if __name__ == "__main__":
    main(*sys.argv[1:3])
