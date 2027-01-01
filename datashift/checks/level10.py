"""Level 10 checks: tests and CI/CD, in the player's own repository.

The project from Level 9 now lives in a folder of its own, next to the game: ../fan-shop-pipeline. The game only reads there.
Whatever has to run, runs in a temporary copy, with the Python of that project (its .venv).

Two ideas do most of the work:
- A clean copy. GitHub only has what's in the last commit, so the game takes exactly that, like a colleague's new laptop.
- Impostors. Tests that are green prove nothing yet. So the game swaps the pipeline for one with a single bug (impostor.py),
  and the player's tests have to notice.
"""
from __future__ import annotations

import ast
import datetime as dt
import json
import os
import re
import shlex
import sys
import tempfile
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NamedTuple

from ..paths import ROOT
from ..tools import new_project as shop
from . import level9
from .base import Report
from .git_task import git as _git
from .level9 import _put, _result, _worked, right_numbers, run_last
from .python_task import Run, _code, run_python, why

NAME = "fan-shop-pipeline"
HOME = ROOT.parent / NAME
WORKFLOW = ".github/workflows/ci.yml"
TESTS = "tests/test_pipeline.py"
IMPOSTOR = Path(__file__).with_name("impostor.py")
SECONDS = 90
AT_ONCE = max(2, min(6, (os.cpu_count() or 4) - 2))          # how many impostors at the same time: always leave some room for the player

# The bug of each impostor, in the words of the report. The first ones are what task 10.3 asks for.
FIRST_BUGS = {
    "all": "counts every version of an order, not only the newest",
    "staff": "counts the test orders of Playline's own team",
    "status": "counts cancelled and returned orders",
}
BUGS = {
    **FIRST_BUGS,
    "last": "trusts the order of the lines, and not `changed_at`",
    "unpaid": "counts orders that nobody has paid for yet (`new`)",
    "local": "uses the customer's local day, not the UTC day",
    "no_rate": "adds kronor to euros, without an exchange rate",
    "times": "multiplies by the exchange rate, and doesn't divide",
    "weekend": "loses foreign orders on days without an exchange rate",
    "unlisted": "loses products that aren't in `products.csv`",
    "one_each": "counts a quantity of 3 as 1",
    "rows": "counts an order with two products as two orders",
    "cents": "reads the new version's `unit_price_cents` as euros",
    "twice": "adds everything again on the second run",
    "cut": "skips a line that is cut off, and goes on",
    "gap": "doesn't notice that the file of a day is missing",
    "negative": "accepts a quantity of -2",
    "currency": "leaves out an order when there's no rate for its currency",
    "status_unknown": "ignores an order with a status that nobody knows",
    "early": "stops with broken data, but has already emptied the old result",
}
# The name to install is not always the name to import.
PACKAGES = {"yaml": "pyyaml", "dotenv": "python-dotenv", "dateutil": "python-dateutil", "PIL": "pillow", "sklearn": "scikit-learn", "bs4": "beautifulsoup4"}


# ---------------------------------------------------------------- the player's repository

def git(*args: str) -> tuple[bool, str]:
    return _git(*args, at=HOME)


def _python() -> Path | None:
    """The Python of the player's project."""
    return next((p for p in (HOME / ".venv/Scripts/python.exe", HOME / ".venv/bin/python") if p.is_file()), None)


def _main() -> str:
    return next((b for b in ("main", "master") if git("rev-parse", "--verify", "-q", b)[0]), "main")


def _commit_files(ref: str = "HEAD") -> set[str]:
    ok, out = git("ls-tree", "-r", "--name-only", ref)
    return set(out.splitlines()) if ok else set()


def _found(rep: Report) -> bool:
    """The first lines of every report: the folder, its own Git history and its own Python."""
    here = HOME.is_dir()
    inside = next((p for p in (ROOT / NAME, ROOT / "project" / NAME) if p.is_dir()), None)
    if not rep.check(f"The folder `{NAME}` is next to your `{ROOT.name}` folder", here,
                     "" if here else f"It's inside of `{ROOT.name}`. Move it one folder up." if inside else
                     f"The game looks for `{HOME}`. Do step 1 of task 10.2."):
        return False
    ok, top = git("rev-parse", "--show-toplevel")
    own = ok and Path(top).resolve() == HOME.resolve() and git("rev-parse", "--verify", "-q", "HEAD")[0]
    if not rep.check("It's a Git repository of its own, with a commit", own,
                     "" if own else f"In the terminal of `{NAME}`, run `git init -b main`, `git add .` and `git commit -m \"…\"`."):
        return False
    return rep.check("It has a Python of its own (`.venv`)", bool(_python()),
                     "" if _python() else f"In the terminal of `{NAME}`, run `python -m venv .venv`.")


def _copy(folder: Path, ref: str | None = None) -> Path:
    """The files of a commit, like on GitHub's computer. Without `ref`: the files as they are now, without the ignored ones."""
    folder.mkdir(parents=True, exist_ok=True)
    if ref:
        pack = folder.with_suffix(".zip")
        if git("archive", "--format=zip", f"--output={pack}", ref)[0]:
            with zipfile.ZipFile(pack) as z:
                z.extractall(folder)
        return folder
    for name in git("ls-files", "-z", "-co", "--exclude-standard")[1].split("\0"):
        source = HOME / name
        if source.is_file():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_bytes(source.read_bytes())
    return folder


def _run(folder: Path, *args: str, seconds: float = SECONDS) -> Run:
    return run_python(*args, cwd=folder, seconds=seconds, exe=_python())


def _pipeline(folder: Path, inputs: Path | str = "input", output: Path | str = "output") -> Run:
    return _run(folder, "pipeline.py", "--input", str(inputs), "--output", str(output), seconds=level9.SECONDS)


def _inputs(folder: Path) -> dict[str, str]:
    """The shop's files in a folder, by name."""
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(folder.glob("*")) if re.fullmatch(r"orders_.*\.jsonl|products\.csv|rates\.csv", p.name)}


# ---------------------------------------------------------------- running the player's tests

class Tests(NamedTuple):
    run: Run
    count: int
    bad: list[tuple[str, str]]          # (name of the test, the first line of its message)

    @property
    def green(self) -> bool:
        return self.run.code == 0 and not self.run.stopped and self.count > 0


def _pytest(folder: Path, *args: str) -> Tests:
    result = folder / "datashift-result.xml"
    own = folder.with_name(folder.name + "-tmp")          # several runs at the same time mustn't share pytest's folder for tmp_path
    run = _run(folder, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--basetemp={own}", f"--junitxml={result}", *args)
    count, bad = 0, []
    try:
        for case in ET.parse(result).iter("testcase"):
            if case.find("skipped") is not None:
                continue
            count += 1
            problem = next((p for p in (case.find("failure"), case.find("error")) if p is not None), None)
            if problem is not None:
                bad.append((case.get("name") or case.get("classname") or "?", _reason(problem.get("message") or "", problem.text or "")))
    except (OSError, ET.ParseError):
        pass
    result.unlink(missing_ok=True)
    return Tests(run, count, bad)


def _reason(message: str, text: str) -> str:
    """The one line that says what's wrong. pytest cuts off long messages, but the text has all of it, in the lines with an E."""
    first = message.strip().split("\n")[0]
    if not first.startswith("collection failure") and "Traceback (most recent call last)" not in first:
        return first
    # The test file can't start, or `assert returncode == 0, stderr` shows the pipeline's own error: the last line has the reason.
    lines = re.findall(r"(?m)^E +(\S.*)", text)
    end = next((i for i, line in enumerate(lines) if line.startswith("assert ")), len(lines))
    return lines[end - 1] if end else first


def _not_green(t: Tests) -> str:
    if t.run.stopped:
        return (f"The tests weren't ready after {SECONDS} seconds, so the game stopped them. Is your computer busy with something big? "
                "Wait until that's finished, then run the checks again. If it isn't busy, look for a test that takes very long or never ends.")
    if "No module named pytest" in t.run.err:
        return "pytest isn't installed in this project. Run `.venv\\Scripts\\python -m pip install -r requirements.txt`, with `pytest` in that file."
    if t.bad:
        name, message = t.bad[0]
        return f"{len(t.bad)} of {t.count} failed. The first one is `{name}`" + (f": {_code(message)}" if message else ".")
    if t.run.code == 5 or not t.count:
        return "pytest found no tests. The file must be called `tests/test_….py`, and each function `test_…`."
    return f"pytest stopped: {_code(run_last(t.run.err or t.run.out))}"


def _says_no(t: Tests, meaning: str) -> str:
    """What it means that the tests say no to a right pipeline. If they never came to an end, they didn't say anything."""
    return f"{meaning} {_not_green(t)}" if t.bad else _not_green(t)


def _disguise(folder: Path, bug: str = "") -> Path:
    """Put the impostor in the place of the player's pipeline."""
    (folder / "pipeline.py").write_text(IMPOSTOR.read_text(encoding="utf-8").replace('BUG = ""', f'BUG = "{bug}"', 1), encoding="utf-8")
    return folder


def _own_tests(rep: Report, tmp: Path, at_least: int) -> bool:
    """The player's tests say yes to the player's pipeline, and to any other pipeline that follows the brief."""
    if not rep.check(f"`{TESTS}` is there", (HOME / TESTS).is_file(), "" if (HOME / TESTS).is_file() else
                     f"In `{NAME}`, create a folder `tests` with a file `test_pipeline.py`."):
        return False
    t = _pytest(_copy(tmp / "own"))
    if not rep.check("All your tests pass", t.green, f"{t.count} tests" if t.green else _not_green(t)):
        return False
    t = _pytest(_disguise(_copy(tmp / "twin")), TESTS)
    if not rep.check("They also accept another pipeline that follows the brief", t.green,
                     f"{t.count} tests in `{TESTS}`" if t.green else
                     _says_no(t, "The game wrote a right pipeline of its own, and your tests say no to it. Test only what the brief promises, not your own "
                                 "wording or your own functions.")):
        return False
    return rep.check(f"There are at least {at_least} tests in `{TESTS}`", t.count >= at_least, f"{t.count}")


def _unmask(rep: Report, tmp: Path, bugs: dict[str, str]) -> bool:
    """Every impostor must make at least one test fail. Tests that didn't come to an end haven't missed anything, so the game must not say that."""
    base = _copy(tmp / "impostors")
    files = {p.relative_to(base): p.read_bytes() for p in base.rglob("*") if p.is_file() and "input" not in p.relative_to(base).parts[:1]}

    def noticed(bug: str) -> Tests:
        folder = tmp / f"bug-{bug}"
        for name, data in files.items():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_bytes(data)
        return _pytest(_disguise(folder, bug), "-x", TESTS)

    with ThreadPoolExecutor(AT_ONCE) as pool:
        results = dict(zip(bugs, pool.map(noticed, bugs)))
    good, late = True, False
    for bug, what in bugs.items():
        t = results[bug]
        good &= rep.check(f"Impostor: it {what}", bool(t.bad), f"Caught by `{t.bad[0][0]}`" if t.bad else
                          "Your tests are green, and didn't notice it. Which input would show the difference?" if t.green else
                          "This time, the tests weren't ready either." if late and t.run.stopped else _not_green(t))
        late |= t.run.stopped
    if not good and all(t.run.stopped for t in results.values() if not t.bad):
        rep.extra["no_harm"] = True         # a busy computer isn't a mistake
    return good


# ---------------------------------------------------------------- 10.2 A home of its own

def _needs(folder: Path) -> set[str]:
    """The libraries that the project imports, by the name that you install."""
    trees = []
    for p in folder.rglob("*.py"):
        try:
            trees.append(ast.parse(p.read_text(encoding="utf-8-sig", errors="replace")))
        except SyntaxError:
            continue
    names = {a.name for t in trees for n in ast.walk(t) if isinstance(n, ast.Import) for a in n.names}
    names |= {n.module for t in trees for n in ast.walk(t) if isinstance(n, ast.ImportFrom) and n.module and not n.level}
    own = {p.stem for p in folder.rglob("*.py")} | {p.name for p in folder.rglob("*") if p.is_dir()}
    top = {n.split(".")[0] for n in names} - set(sys.stdlib_module_names) - own
    return {PACKAGES.get(n, n).lower().replace("_", "-") for n in top}


def _listed(folder: Path) -> set[str]:
    path = folder / "requirements.txt"
    text = path.read_text(encoding="utf-8-sig", errors="replace") if path.is_file() else ""
    return {m.group().lower().replace("_", "-") for line in text.splitlines() if (m := re.match(r"[A-Za-z0-9][\w.-]*", line.strip()))}


def _requirements(rep: Report, folder: Path, *also: str) -> bool:
    missing = sorted((_needs(folder) | set(also)) - _listed(folder))
    return rep.check("`requirements.txt` has every library that the project needs", not missing, ", ".join(sorted(_listed(folder))) if not missing else
                     f"Not in the file: {', '.join(f'`{m}`' for m in missing)}. On your computer it's installed, but on a new one it isn't.")


def _remote() -> tuple[str, str] | None:
    """(owner, repository) on GitHub."""
    m = re.search(r"github\.com[:/]([^/\s]+)/([^/\s]+?)(?:\.git)?/?$", git("remote", "get-url", "origin")[1])
    return (m.group(1), m.group(2)) if m else None


def _page() -> str:
    owner, name = _remote() or ("", "")
    return f"https://{owner.lower()}.github.io/{name}/"


def addresses(page: bool) -> list[tuple[str, str]]:
    """The public links of the project, for the player's portfolio."""
    if not HOME.is_dir() or not _remote():
        return []
    return [("Code", "https://github.com/" + "/".join(_remote()))] + ([("Live page", _page())] if page else [])


def _pushed(rep: Report, branch: str) -> bool:
    if not rep.check("It has a home on GitHub", bool(_remote()), "/".join(_remote()) if _remote() else
                     "Create an empty repository on github.com/new, then run `git remote add origin …` with its address."):
        return False
    here, there = git("rev-parse", branch)[1], git("rev-parse", "--verify", "-q", f"refs/remotes/origin/{branch}")
    same = there[0] and there[1] == here
    return rep.check(f"GitHub has the newest version of `{branch}`", same, "" if same else
                     f"Run `git switch {branch}`, then `git pull` and `git push`." if there[0] else f"Run `git push -u origin {branch}`.")


def own_repository(ctx) -> Report:
    rep = Report()
    if not _found(rep):
        return rep
    saved = _commit_files()
    missing = [f for f in ("pipeline.py", "README.md", "requirements.txt", ".gitignore") if f not in saved]
    extra = next((f for f in sorted(saved) if re.match(r"(\.venv|output|broken)/|.*\.duckdb$|\.env$", f)), None)
    if not rep.check("The commit has the right files", not missing and not extra, f"{len(saved)} files" if not missing and not extra else
                     f"Not in the commit yet: {', '.join(missing)}." if missing else
                     f"`{extra}` is in the commit, and it shouldn't be. Add its folder to `.gitignore`, then run `git rm -r -q --cached {extra.split('/')[0]}` and commit."):
        return rep
    with tempfile.TemporaryDirectory(prefix="datashift-", ignore_cleanup_errors=True) as tmp:
        folder = _copy(Path(tmp) / "clean", "HEAD")
        ready = _requirements(rep, folder)
        files = _inputs(folder / "input")
        if not rep.check("The sample data is in the commit", len(files) > 2, f"{len(files)} files in `input/`" if len(files) > 2 else
                         "Without `input/`, nobody else can try your pipeline. The customers are made up, so it may go into Git."):
            return rep
        run = _pipeline(folder)
        if not _worked(run) and "ModuleNotFoundError" in run.err:
            ready = rep.fail("It runs in a clean copy of your last commit", why(run, "pipeline.py") + " Is it only installed in the other project? "
                             "Run `.venv\\Scripts\\python -m pip install -r requirements.txt`.")
        elif ready:
            ready = _result(rep, "It runs in a clean copy of your last commit", run, folder / "output", files, "The numbers are right, too")
    if ready:
        _pushed(rep, _main())
    return rep


# ---------------------------------------------------------------- 10.3 and 10.4 Tests

def first_tests(ctx) -> Report:
    rep = Report()
    if _found(rep):
        with tempfile.TemporaryDirectory(prefix="datashift-", ignore_cleanup_errors=True) as tmp:
            if _requirements(rep, _copy(Path(tmp) / "files"), "pytest") and _own_tests(rep, Path(tmp), 4):
                _unmask(rep, Path(tmp), FIRST_BUGS)
    return rep


def strong_tests(ctx) -> Report:
    rep = Report()
    if _found(rep):
        with tempfile.TemporaryDirectory(prefix="datashift-", ignore_cleanup_errors=True) as tmp:
            if _own_tests(rep, Path(tmp), 10):
                _unmask(rep, Path(tmp), BUGS)
    return rep


# ---------------------------------------------------------------- 10.5 A robot that checks every change

def ask(url: str) -> tuple[int, str]:
    """Read a public page, without any login. Returns (HTTP status, text), or (0, "") without internet."""
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            return r.status, r.read(3_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, ""
    except (OSError, ValueError):
        return 0, ""


def _github_says(rep: Report, branch: str) -> bool:
    """What happened on GitHub with the newest commit. A private repository or no internet is no reason to fail."""
    owner, name = _remote() or ("", "")
    label = "The robot on GitHub says yes"
    status, text = ask(f"https://api.github.com/repos/{owner}/{name}/actions/runs?per_page=50")
    if status != 200:
        return rep.check(label, True, "The game can't see it: " + (
            "your repository is private." if status == 404 else "there's no connection." if not status else f"GitHub answered with {status}.") +
            f" Look for the green check on the page **Actions** of `{owner}/{name}`.")
    sha = git("rev-parse", branch)[1]
    runs = [r for r in json.loads(text).get("workflow_runs", []) if r.get("head_sha") == sha and str(r.get("path", "")).startswith(WORKFLOW)]
    if not runs:
        return rep.fail(label, f"GitHub hasn't checked your newest commit on `{branch}`. Is the workflow in this commit, and does it have `push:` under `on:`?")
    if runs[0].get("status") != "completed":
        return rep.fail(label, "It's still running. Wait a minute, then run the checks again.")
    good = runs[0].get("conclusion") == "success"
    return rep.check(label, good, "" if good else f"The last run ended with `{runs[0].get('conclusion')}`. Read why: {runs[0].get('html_url')}")


def _load(text: str) -> tuple[dict | None, str]:
    """The workflow as data. PyYAML came with dbt in Level 5. Without it, there's only a rough look at the text."""
    tab = next((n for n, line in enumerate(text.splitlines(), 1) if re.match(r" *\t", line)), None)
    if tab:
        return None, f"Line {tab} starts with a tab. YAML only allows spaces."
    try:
        import yaml
    except ImportError:
        steps = [{"uses": m} for m in re.findall(r"uses: *(\S+)", text)]
        steps += [{"run": m.strip()} for m in re.findall(r"run: *(?!\|)(.+)", text)]
        steps += [{"run": re.sub(r"(?m)^ +", "", m)} for m in re.findall(r"run: *\|\n((?: {8,}.*\n?)+)", text)]
        return {"on": {t: None for t in ("push", "pull_request") if re.search(rf"^on:.*\b{t}\b|^ +{t}:", text, re.M)},
                "jobs": {"all": {"steps": steps, "needs": "x" if "needs:" in text else None}}}, ""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        return None, f"YAML can't read it{f', around line {mark.line + 1}' if mark else ''}: {getattr(exc, 'problem', '') or 'look at the spaces'}. Compare the spaces at the start of the lines."
    if not isinstance(data, dict) or not isinstance(data.get("jobs"), dict):
        return None, "It has no `jobs:` at the start of a line."
    data["on"] = data.pop(True, data.get("on"))          # YAML reads the word `on` as true
    return data, ""


def _steps(data: dict) -> list[dict]:
    return [s for job in data["jobs"].values() if isinstance(job, dict) for s in (job.get("steps") or []) if isinstance(s, dict)]


def _workflow(rep: Report, folder: Path) -> dict | None:
    path = folder / WORKFLOW
    others = [p.relative_to(folder).as_posix() for p in (*folder.glob(".github/**/*.y*ml"), *folder.glob("*.y*ml"))]
    if not rep.check(f"`{WORKFLOW}` is on your main line", path.is_file(), "" if path.is_file() else
                     (f"There's a file `{others[0]}`. " if others else "") + "Folders and name must be exactly like this, and the file must be in a commit that's merged."):
        return None
    data, problem = _load(path.read_text(encoding="utf-8-sig", errors="replace"))
    if not rep.check("GitHub can read it", bool(data), problem):
        return None
    on = data["on"]
    events = {on} if isinstance(on, str) else set(on or ())
    uses = " ".join(str(s.get("uses", "")) for s in _steps(data))
    runs = "\n".join(str(s.get("run", "")) for s in _steps(data))
    wrong = next((text for ok, text in (
        ("push" in events, "It doesn't start after a push. Add `push:` under `on:`."),
        ("pull_request" in events, "It doesn't start for a pull request. Add `pull_request:` under `on:`."),
        ("actions/checkout" in uses, "The robot's computer is empty. The first step must be `uses: actions/checkout@v7`."),
        ("actions/setup-python" in uses, "There's no step `uses: actions/setup-python@v7`."),
        (re.search(r"pip install .*-r +requirements\.txt", runs), "No step installs your libraries: `python -m pip install -r requirements.txt`."),
        ("pytest" in runs, "No step runs your tests: `python -m pytest`.")) if not ok), "")
    return data if rep.check("It runs your tests after a push and for every pull request", not wrong, wrong) else None


def _play_robot(rep: Report, folder: Path, data: dict) -> bool:
    """Do the workflow's own commands in a clean copy, like GitHub's computer. Installing isn't repeated."""
    for step in _steps(data):
        for line in re.split(r"\n|&&|;", str(step.get("run") or "").replace("\\\n", " ")):
            try:
                words = shlex.split(line, comments=True)
            except ValueError:
                words = line.split()
            if words[:1] == ["pytest"]:
                words = ["python", "-m", *words]
            if not words or words[0] not in ("python", "python3") or "pip" in words[1:3]:
                continue
            run = _run(folder, *words[1:])
            if not _worked(run):
                said = run_last(run.out if "pytest" in words else run.err or run.out)
                return rep.fail("Its commands work in a clean copy", f"`{line.strip()}` failed: {_code(said)}. It may work in your own folder, because there "
                                "are files that aren't in the commit.")
    return rep.check("Its commands work in a clean copy", True)


def _pull_requests() -> int:
    """How many pull requests are merged into the main line."""
    subjects = git("log", _main(), "--format=%s", "-n", "500")[1].splitlines()
    return sum(bool(re.match(r"Merge pull request #\d+", s) or re.search(r"\(#\d+\)$", s)) for s in subjects)


def robot(ctx) -> Report:
    rep = Report()
    if not _found(rep):
        return rep
    with tempfile.TemporaryDirectory(prefix="datashift-", ignore_cleanup_errors=True) as tmp:
        folder = _copy(Path(tmp) / "clean", _main())
        data = _workflow(rep, folder)
        if not data or not _requirements(rep, folder, "pytest") or not _play_robot(rep, folder, data):
            return rep
    merged = _pull_requests()
    if rep.check("It came to your main line with a pull request", merged > 0, "" if merged else
                 "Your main line has no merged pull request. If you've merged it on GitHub, run `git switch main` and `git pull`.") and _pushed(rep, _main()):
        _github_says(rep, _main())
    return rep


# ---------------------------------------------------------------- 10.6 Publish it

def published(ctx) -> Report:
    rep = Report()
    if not _found(rep):
        return rep
    with tempfile.TemporaryDirectory(prefix="datashift-", ignore_cleanup_errors=True) as tmp:
        folder = _copy(Path(tmp) / "clean", _main())
        data = _workflow(rep, folder)
        if not data:
            return rep
        text = (folder / WORKFLOW).read_text(encoding="utf-8-sig")
        uses = " ".join(str(s.get("uses", "")) for s in _steps(data))
        jobs = [j for j in data["jobs"].values() if isinstance(j, dict)]
        wrong = next((t for ok, t in (
            ("actions/upload-pages-artifact" in uses, "There's no step `uses: actions/upload-pages-artifact@v5`."),
            ("actions/deploy-pages" in uses, "There's no step `uses: actions/deploy-pages@v5`."),
            (any(j.get("needs") for j in jobs), "The job `publish` doesn't wait for the tests. It needs the line `needs: test`."),
            (re.search(r"pages: *write", text) and re.search(r"id-token: *write", text), "The job needs two permissions: `pages: write` and `id-token: write`."),
            (re.search(r"(?m)^ *if:.*(main|master|push)", text), "It would also publish from a pull request. Add `if: github.ref == 'refs/heads/main'` to the job.")) if not ok), "")
        if not rep.check("It publishes only from the main line, and only after the tests", not wrong, wrong) or not _play_robot(rep, folder, data):
            return rep
        page = folder / "site/index.html"
        if not rep.check("The commands make the page `site/index.html`", page.is_file(), "" if page.is_file() else "Does `report.py` write into the folder `site`?"):
            return rep
        html = page.read_text(encoding="utf-8", errors="replace")
        want = right_numbers(_inputs(folder / "input"))
        total = sum(v[2] for v in want["daily_sales.csv"].values())
        lost = [c for (c,) in want["category_sales.csv"] if c not in html]
        has = _has_number(html, total)
        rep.check("The page has the total revenue and every category", has and not lost, f"€{total:,.2f}" if has and not lost else
                  f"The total should be {total:,.2f}, and it isn't on the page." if not has else f"Not on the page: {', '.join(lost)}.")
    if rep.passed and _pushed(rep, _main()) and _github_says(rep, _main()):
        url = _page()
        status, text = ask(url)
        rep.check("Everybody can open it", status != 404 and (status != 200 or _has_number(text, total)),
                  url if status == 200 and _has_number(text, total) else
                  f"There's a page at {url}, but with other numbers. A new version needs a minute." if status == 200 else
                  f"There's no page at {url} yet. On GitHub, look at **Settings → Pages**: the source must be **GitHub Actions**." if status == 404 else
                  f"The game couldn't open {url}. Try it in your browser.")
    return rep


def _has_number(html: str, value: float) -> bool:
    """The number is on the page, with or without cents and separators. A cent more or less is rounding."""
    flat = re.sub(r"(?<=\d)[,.\s\u00a0\u202f'](?=\d{3}(?!\d))", "", re.sub(r"<[^>]+>", " ", html))
    return any(abs(float(n) - value) < (0.06 if "." in n else 0.51) for n in re.findall(r"\d+(?:\.\d+)?", flat))


# ---------------------------------------------------------------- 10.B The vouchers

def failing_test_first(ctx) -> Report:
    """A new test that is right, and that fails with today's pipeline."""
    rep = Report()
    if not _found(rep):
        return rep
    with tempfile.TemporaryDirectory(prefix="datashift-", ignore_cleanup_errors=True) as tmp:
        t = _pytest(_copy(Path(tmp) / "own"))
        red = bool(t.bad) and t.count > len(t.bad)
        if not rep.check("Your new test fails, and the old ones still pass", red, f"`{t.bad[0][0]}` fails, {t.count - len(t.bad)} others pass" if red else
                         "All tests pass. So there's no test yet that knows about vouchers." if t.green else _not_green(t)):
            return rep
        t = _pytest(_disguise(_copy(Path(tmp) / "right")), TESTS)
        if rep.check("It fails for the right reason", t.green, "With a pipeline that knows vouchers, all your tests pass" if t.green else
                     _says_no(t, "The game tried a pipeline that calculates vouchers correctly, and your test says no to that, too.")):
            _unmask(rep, Path(tmp), {"voucher": "ignores vouchers"})
    if rep.passed:
        rep.extra["mark"] = {"pull_requests": _pull_requests()}
    return rep


def vouchers_fixed(ctx) -> Report:
    rep = Report()
    if not _found(rep):
        rep.extra["no_harm"] = True
        return rep
    number, first, days = level9.UNSEEN
    with tempfile.TemporaryDirectory(prefix="datashift-", ignore_cleanup_errors=True) as tmp:
        folder = _copy(Path(tmp) / "own")
        t = _pytest(folder)
        if not rep.check("All your tests pass, also the new one", t.green, f"{t.count} tests" if t.green else _not_green(t)):
            rep.extra |= {"no_harm": True} if t.run.stopped else {}         # running out of time isn't a wrong answer
            return rep
        new = first + dt.timedelta(days=days // 3)
        for label, start in (("Orders with vouchers are right", new), ("Orders without vouchers are still right", None)):
            files = shop.shop(number, first, days, new, vouchers=start)
            place = Path(tmp) / ("with" if start else "without")
            run = _pipeline(folder, _put(place / "in", files), place / "out")
            if not _result(rep, label, run, place / "out", files, f"{days} days of another shop"):
                rep.extra |= {"no_harm": True} if run.stopped else {}
                return rep
        if not _unmask(rep, Path(tmp), {"voucher": "ignores vouchers", **FIRST_BUGS}):
            return rep
    # From here on, it's only about the way to the main line. That costs no trust.
    rep.extra["no_harm"] = True
    main = _main()
    changed = [*git("diff", "--name-only", main)[1].splitlines(), *git("ls-files", "-o", "--exclude-standard", "*.py", "*.sql")[1].splitlines()]
    if not rep.check(f"The fix is on `{main}`", not changed, "" if not changed else
                     f"Not on `{main}` yet: {', '.join(changed[:3])}. Commit it on your branch, open a pull request, merge it, "
                     f"then run `git switch {main}` and `git pull`."):
        return rep
    before = (ctx.get("mark") or {}).get("pull_requests", 0)
    if rep.check("It came with a pull request", _pull_requests() > before, "" if _pull_requests() > before else
                 "There's no new merged pull request on your main line. A direct push skips the robot, and nobody can look at the change first.") and _pushed(rep, main):
        _github_says(rep, main)
    return rep
