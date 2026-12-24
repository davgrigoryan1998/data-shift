"""Level 9 checks: the player's own project.

There's no right way to build it, so these checks never look at the code. They run it, like the tests of a take-home task:
on the player's files, on the files of a shop that the player has never seen, and on broken deliveries. The output always
goes to a temporary folder. The game works out the right numbers itself, from the same files.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import re
import shutil
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..paths import ROOT
from ..tools import new_project as shop
from .base import NotReady, Report
from .git_task import git
from .python_task import Run, _code, run_python, why

SCRIPT = "project/pipeline.py"
README = "project/README.md"
SECONDS = 60
CENTS = 0.10             # rounding every order, and not only the result, is fine too
SOLD = ("paid", "shipped")
STATUSES = ("new", "paid", "shipped", "returned", "cancelled")
TABLES = {"daily_sales.csv": (("day", "country"), ("orders", "items", "revenue_eur")),
          "category_sales.csv": (("category",), ("items", "revenue_eur"))}
NEW_DATA = "python -m datashift.tools.new_project"
UNSEEN = (90317, dt.date(2027, 3, 6), 12)       # it opens on a Saturday, so its first orders need Friday's rate


# ---------------------------------------------------------------- the right numbers, and the usual wrong ones

# If the player's numbers are exactly what you get with one classic mistake, the game can say which one.
MISTAKES = {
    "all": "This is what you get when every line counts. One order comes on several lines: only its newest version counts.",
    "distinct": "You removed the lines that are exactly the same, but an order also comes again when it changes. Only its newest version counts.",
    "last": "You keep the last line of each order in the files. But the shop sometimes sends an old line again. The newest `changed_at` is the right one.",
    "staff": f"The orders of Playline's own staff (`{shop.STAFF}`) are still in there.",
    "status": "All orders count, also the cancelled and returned ones. Only `paid` and `shipped` are sales.",
    "unpaid": "Orders with the status `new` are in there, but nobody has paid for them yet.",
    "weekend": "The foreign orders of Saturday and Sunday are lost. There's no rate for these days, so use the last one before them.",
    "weekend_zero": "The foreign orders of Saturday and Sunday have no revenue. There's no rate for these days, so use the last one before them.",
    "no_rate": "The Swedish and Brazilian prices aren't in euros yet.",
    "times": "`per_euro` says how much of the currency you get for 1 euro. So divide by it, and don't multiply.",
    "local": "These are the customers' local days. The report needs UTC days.",
    "local_day": "These are the customers' local days. The report needs UTC days.",       # but the rate is from the UTC day
    "computer": "These are days in your computer's time zone. DuckDB shows times the way your computer is set. Run `SET TimeZone = 'UTC'` first.",
    "cents": "In the new version, the price is in cents (`unit_price_cents`), and here it counts as euros.",
    "voucher": "Vouchers are ignored. A customer with 20 percent off pays only 80 percent of the prices.",
    "unlisted": "Products that aren't in `products.csv` are lost. They were sold, so they have to count.",
    "one_each": "Every item counts once. Use the quantity: 3 mugs are 3 items, and 3 times the price.",
    "rows": "`orders` counts the items, not the orders. An order with two products is still one order.",
}


# These only show on some computers, in the third week, or in Level 10.
SOMETIMES = ("computer", "cents", "voucher")


def _lines(files: dict[str, str]) -> list[dict]:
    """Every line of every order file, in the order of the files, in the same shape for both versions of the shop."""
    out = []
    for name in sorted(n for n in files if n.startswith("orders_")):
        for text in files[name].splitlines():
            o = json.loads(text)
            out.append({"text": text, "id": o["order_id"], "status": o["status"], "currency": o["currency"], "email": o["customer"]["email"],
                        "ordered": dt.datetime.fromisoformat(o["ordered_at"]), "changed": o["changed_at"],
                        "part": 1 - (o.get("voucher") or {}).get("percent", 0) / 100,
                        "country": o["shipping"]["country"] if "shipping" in o else o["customer"]["country"],
                        "items": [(i["sku"], i["quantity"], i["unit_price_cents"] / 100 if "unit_price_cents" in i else i["unit_price"])
                                  for i in o["items"]]})
    return out


def right_numbers(files: dict[str, str], mistake: str = "") -> dict[str, dict]:
    """{table: {key: (numbers…)}}, or the same with one classic mistake in it."""
    orders: dict = {}
    for n, o in enumerate(_lines(files)):
        key = {"all": n, "distinct": o["text"]}.get(mistake, o["id"])
        if key not in orders or mistake == "last" or o["changed"] > orders[key]["changed"]:
            orders[key] = o
    sold = STATUSES if mistake == "status" else SOLD + ("new",) if mistake == "unpaid" else SOLD
    category = dict(row.split(",")[::2] for row in files["products.csv"].splitlines()[1:])
    rates: dict[str, list] = defaultdict(list)
    for row in files["rates.csv"].splitlines()[1:]:
        day, currency, rate = row.split(",")
        rates[currency].append((day, float(rate)))

    daily, by_category = defaultdict(lambda: [0, 0, 0.0]), defaultdict(lambda: [0, 0.0])
    for o in orders.values():
        if o["status"] not in sold or (o["email"].endswith(shop.STAFF) and mistake != "staff"):
            continue
        utc, local = str(o["ordered"].astimezone(dt.timezone.utc).date()), str(o["ordered"].date())
        day = local if mistake == "local" else str(o["ordered"].astimezone().date()) if mistake == "computer" else utc
        rate = 1.0
        if o["currency"] != "EUR" and mistake != "no_rate":
            known = [r for d, r in rates[o["currency"]] if (d == day if mistake.startswith("weekend") else d <= day)]
            if not known and mistake == "weekend":
                continue
            rate = known[-1] if known else float("inf")
        items = [i for i in o["items"] if mistake != "unlisted" or i[0] in category]
        if not items:
            continue
        row = daily[(local if mistake == "local_day" else day, o["country"])]
        row[0] += len(items) if mistake == "rows" else 1
        for sku, quantity, price in items:
            quantity = 1 if mistake == "one_each" else quantity
            if mistake == "cents" and "unit_price_cents" in o["text"]:
                price *= 100
            price *= 1 if mistake == "voucher" else o["part"]
            money = quantity * price * rate if mistake == "times" else quantity * price / rate
            row[1] += quantity
            row[2] += money
            group = by_category[category.get(sku, "unknown")]
            group[0] += quantity
            group[1] += money
    return {"daily_sales.csv": {k: tuple(v) for k, v in daily.items()}, "category_sales.csv": {(k,): tuple(v) for k, v in by_category.items()}}


def _same(a: dict, b: dict) -> bool:
    return a.keys() == b.keys() and all(abs(x - y) <= (CENTS if isinstance(y, float) else 1e-9) for k in a for x, y in zip(a[k], b[k]))


def _read_table(folder: Path, name: str) -> tuple[dict | None, str]:
    """One of the player's output files, or why it can't be read."""
    keys, numbers = TABLES[name]
    path = folder / name
    if not path.is_file():
        return None, f"There's no `{name}` in the output folder. Does your script write to the folder that it gets with `--output`?"
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        reader.fieldnames = [str(c).strip().lower() for c in reader.fieldnames or []]
        missing = [c for c in keys + numbers if c not in reader.fieldnames]
        if missing:
            return None, f"`{name}` has no column {', '.join(f'`{c}`' for c in missing)}. The first line should be `{','.join(keys + numbers)}`."
        out: dict = {}
        for n, row in enumerate(reader, 2):
            key = tuple((row[k] or "").strip()[:10 if k == "day" else None] for k in keys)
            try:
                values = tuple(float(row[c]) for c in numbers)
            except (TypeError, ValueError):
                return None, f"Line {n} of `{name}` has something that isn't a number: {_code(','.join(str(row[c]) for c in keys + numbers))}."
            if key in out:
                return None, f"`{name}` has more than one row for {' · '.join(key)}. It should have one row for each {' and '.join(keys)}."
            out[key] = values
    return out, "" if out else f"`{name}` has no rows."


def _differs(name: str, mine: dict, files: dict[str, str]) -> str:
    """What's wrong with a table: the classic mistake behind it, or else the first row that is different."""
    for mistake, text in MISTAKES.items():
        if _same(mine, right_numbers(files, mistake)[name]):
            return text
    want, columns = right_numbers(files)[name], TABLES[name][1]
    lost, extra = sorted(want.keys() - mine.keys()), sorted(mine.keys() - want.keys())
    if lost:
        return f"{len(lost)} of {len(want)} rows are missing, for example {' · '.join(lost[0])}."
    if extra:
        return f"{len(extra)} rows shouldn't be there, for example {' · '.join(extra[0])}."
    bad = [k for k in sorted(want) if not _same({k: mine[k]}, {k: want[k]})]
    k = bad[0]
    c, got, right = next((c, a, b) for c, a, b in zip(columns, mine[k], want[k]) if abs(a - b) > (CENTS if isinstance(b, float) else 1e-9))
    return (f"{len(bad)} of {len(want)} rows are different. The first one is {' · '.join(k)}: `{c}` should be {right:,.2f}, and it's {got:,.2f}. "
            "Take this row and follow its orders by hand." if isinstance(right, float) else
            f"{len(bad)} of {len(want)} rows are different. The first one is {' · '.join(k)}: `{c}` should be {right:,}, and it's {got:,.0f}. "
            "Take this row and follow its orders by hand.")


# ---------------------------------------------------------------- running the player's pipeline

def _put(folder: Path, files: dict[str, str]) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("orders_*.jsonl"):
        if old.name not in files:
            old.unlink()
    for name, text in files.items():
        (folder / name).write_text(text, encoding="utf-8", newline="\n")
    return folder


def _pipeline(inputs: Path, output: Path) -> Run:
    """Run a copy of the project next to these files, with the command from the brief. A pipeline may keep a file of its own
    beside the script, like a DuckDB database. The player's one must never get the orders of somebody else's shop."""
    place = inputs.parent
    if not (place / "project").exists():
        shutil.copytree(ROOT / "project", place / "project", ignore=shutil.ignore_patterns(
            "input", "output", "broken", ".git", ".venv", "__pycache__", "*.duckdb*", "*.db", "*.db-*", "*.sqlite*", "*.csv", "*.parquet", "*.jsonl"))
    return run_python(SCRIPT, "--input", str(inputs), "--output", str(output), cwd=place, seconds=SECONDS)


def _worked(run: Run) -> bool:
    return run.code == 0 and not run.stopped


def _failed(run: Run) -> str:
    if run.stopped:
        return f"It wasn't ready after {SECONDS} seconds, so the game stopped it."
    if not run.err.strip() and run.out.strip():       # print(…) and then sys.exit(1)
        return f"It stopped with exit code {run.code}, and the last thing it said was {_code(run_last(run.out))}."
    return why(run, SCRIPT)


def _result(rep: Report, label: str, run: Run, output: Path, files: dict[str, str], good: str) -> bool:
    """One line in the report: it ran, and both tables are right."""
    if not _worked(run):
        return rep.fail(label, _failed(run))
    for name, want in right_numbers(files).items():
        mine, problem = _read_table(output, name)
        if not problem and not _same(mine, want):
            problem = f"`{name}`: {_differs(name, mine, files)}"
        if problem:
            return rep.fail(label, problem)
    return rep.check(label, True, good)


def _ready(rep: Report, weeks: int = 2) -> dict[str, str] | None:
    """The player's files as the shop delivered them. The report says what to do if the script or a file is missing."""
    if not rep.check(f"Your script `{SCRIPT}` is there", (ROOT / SCRIPT).is_file(),
                     "" if (ROOT / SCRIPT).is_file() else "Create `pipeline.py` in the folder `project`."):
        return None
    return _delivered(rep, weeks)


def _delivered(rep: Report, weeks: int = 2) -> dict[str, str] | None:
    note = shop.delivery()
    command = NEW_DATA + (" --next-week" if weeks > 2 else "")
    if not note or note["weeks"] < weeks:
        rep.fail("The shop's files are in `project/input/`", f"Run `{command}` in the project folder.")
        return None
    files = shop.players_files(note)
    changed = [n for n, text in files.items() if not (shop.INPUT / n).is_file()
               or (shop.INPUT / n).read_bytes().replace(b"\r\n", b"\n") != text.encode("utf-8")]
    days = sum(n.startswith("orders_") for n in files)
    if not rep.check("The shop's files are in `project/input/`", not changed,
                     f"{days} days of orders" if not changed else
                     f"Missing or changed: {', '.join(changed[:3])}{'…' if len(changed) > 3 else ''}. Run `{command}` to get them back."):
        return None
    return files


# ---------------------------------------------------------------- 9.2 Get to know the data

def _own_lines() -> list[dict]:
    note = shop.delivery()
    if not note:
        raise NotReady(f"The shop's files aren't there yet. Run `{NEW_DATA}` first (step 1).")
    return _lines(shop.players_files(note))


def count_lines() -> int:
    return len(_own_lines())


def count_orders() -> int:
    return len({o["id"] for o in _own_lines()})


def count_staff_orders() -> int:
    return len({o["id"] for o in _own_lines() if o["email"].endswith(shop.STAFF)})


def data_arrived(ctx) -> Report:
    rep = Report()
    _delivered(rep)
    return rep


# ---------------------------------------------------------------- 9.3 Build it

def _unseen(rep: Report, folder: Path, new_version: dt.date | None = None) -> None:
    """Another shop, delivered in two parts, like in real life: some days first, and the rest later."""
    number, first, days = UNSEEN
    files = shop.shop(number, first, days, new_version)
    part = shop.until(files, first + dt.timedelta(days=5))
    inputs, output = folder / "in", folder / "out"
    if (_result(rep, "It's right for a shop that you've never seen", _pipeline(_put(inputs, part), output), output, part, "6 days of another shop")):
        _result(rep, "It takes new files when they arrive", _pipeline(_put(inputs, files), output), output, files, "6 more days, into the same output folder")


def pipeline(ctx) -> Report:
    rep = Report()
    files = _ready(rep)
    if not files:
        return rep
    with tempfile.TemporaryDirectory(prefix="datashift-", ignore_cleanup_errors=True) as tmp:
        inputs, output = _put(Path(tmp) / "own" / "in", files), Path(tmp) / "own" / "out"
        run = _pipeline(inputs, output)
        if not rep.check("It runs without an error on your files", _worked(run), "" if _worked(run) else _failed(run)):
            return rep
        right = True
        for name, want in right_numbers(files).items():
            mine, problem = _read_table(output, name)
            ok = not problem and _same(mine, want)
            right &= rep.check(f"`{name}` is right", ok, f"{len(mine)} rows" if ok else problem or _differs(name, mine, files))
        if right and _result(rep, "A second run gives the same result", _pipeline(inputs, output), output, files, "Nothing is counted twice"):
            _unseen(rep, Path(tmp) / "unseen")
    return rep


# ---------------------------------------------------------------- 9.4 When the data is broken

def _broken(files: dict[str, str], since: str) -> list[tuple[str, dict[str, str], tuple[str, ...]]]:
    """Deliveries with one accident each, always in a file after the day `since`: (what happened, the files, words that say where)."""
    names = [n for n in sorted(files) if n.startswith("orders_") and n > f"orders_{since}.jsonl"]
    newest: dict[str, dict] = {}
    for o in _lines(files):
        if o["id"] not in newest or o["changed"] > newest[o["id"]]["changed"]:
            newest[o["id"]] = o
    fresh = "\n".join(files[n] for n in names).splitlines()
    good = [o for o in newest.values() if o["status"] in SOLD and not o["email"].endswith(shop.STAFF) and o["text"] in fresh]

    def with_order(o: dict, change) -> dict[str, str]:
        new = json.loads(o["text"])
        change(new)
        return {n: t.replace(o["text"], json.dumps(new, separators=(",", ":"))) for n, t in files.items()}

    a, b, c = good[len(good) // 4], good[len(good) // 2], good[-len(good) // 4]
    last, gap = names[-1], names[len(names) // 2 - 1]
    return [
        ("a file is cut off in the middle of a line", {**files, last: files[last][:-60]}, (last[7:17],)),
        ("the file of a day is missing", {n: t for n, t in files.items() if n != gap}, (gap[7:17],)),
        ("a quantity is negative", with_order(a, lambda o: o["items"][0].update(quantity=-2)), (a["id"],)),
        ("a currency has no exchange rate", with_order(b, lambda o: o.update(currency="USD")), (b["id"], "USD")),
        ("a status is unknown", with_order(c, lambda o: o.update(status="refunded")), (c["id"], "refunded")),
    ]


def _bytes(folder: Path) -> dict[str, bytes]:
    return {n: (folder / n).read_bytes() for n in TABLES if (folder / n).is_file()}


def _stops(rep: Report, folder: Path, files: dict[str, str], only: tuple[int, ...] = (0, 1, 2, 3, 4)) -> None:
    """A good delivery first. Then, for each accident, a broken one arrives on top of it."""
    days = sorted(n[7:17] for n in files if n.startswith("orders_"))
    since = days[len(days) * 2 // 3 - 1]
    first = shop.until(files, dt.date.fromisoformat(since))
    start = folder / "good"
    if not _result(rep, "A good delivery still goes through", _pipeline(_put(start / "in", first), start / "out"), start / "out", first, "No false alarm"):
        return
    before = _bytes(start / "out")
    cases = [case for n, case in enumerate(_broken(files, since)) if n in only]

    def one(n: int) -> Run:
        place = folder / f"broken{n}"
        for part in ("out", "project"):
            shutil.copytree(start / part, place / part)
        return _pipeline(_put(place / "in", cases[n][1]), place / "out")

    with ThreadPoolExecutor(3) as pool:
        runs = list(pool.map(one, range(len(cases))))
    calm = True
    for n, ((what, _, where), run) in enumerate(zip(cases, runs)):
        said = run.out + run.err
        problem = ("It wasn't ready after a minute, so the game stopped it." if run.stopped else
                   "It didn't stop: it ended with exit code 0, as if everything was fine." if run.code == 0 else
                   "It stopped, but it had already changed the output files. Check first, and write only when everything is fine."
                   if _bytes(folder / f"broken{n}" / "out") != before else
                   f"It stopped, but the message doesn't say where. It should have {' or '.join(f'`{w}`' for w in where)} in it. It says: {_code(run_last(said))}"
                   if not any(w in said for w in where) else "")
        calm &= rep.check(f"It stops when {what}", not problem, problem or f"It says: {_code(run_last(said))}")
    if calm:
        place = folder / "broken0"
        _result(rep, "The repaired delivery works again", _pipeline(_put(place / "in", files), place / "out"), place / "out", files,
                "Nothing from the broken one is left")


def run_last(text: str) -> str:
    return next((line for line in reversed(text.splitlines()) if line.strip()), "")


def stops_on_broken_data(ctx) -> Report:
    rep = Report()
    files = _ready(rep)
    if files:
        with tempfile.TemporaryDirectory(prefix="datashift-", ignore_cleanup_errors=True) as tmp:
            _stops(rep, Path(tmp), files)
    return rep


# ---------------------------------------------------------------- 9.5 Show it to the world

def readme(ctx) -> Report:
    rep = Report()
    path = ROOT / README
    if not rep.check(f"`{README}` is there", path.is_file(), "" if path.is_file() else "Create `README.md` in the folder `project`."):
        return rep
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    heads = [h.strip().lower() for h in re.findall(r"^#+ (.+)$", text, re.M)]
    prose = re.sub(r"```.*?```", "", text, flags=re.S)
    words = len(re.findall(r"[^\W\d_]{2,}", prose))
    intro = re.split(r"^## ", prose, maxsplit=1, flags=re.M)[0]
    rep.check("It starts with a title, and says what the project does", text.lstrip().startswith("# ") and len(re.findall(r"\w+", intro)) >= 20,
              "" if text.lstrip().startswith("# ") and len(re.findall(r"\w+", intro)) >= 20 else
              "The first line is `# ` and a title. Below it, two or three sentences: what goes in, what comes out, and who needs it.")
    picture = bool(re.search(r"```mermaid\s+\S|!\[[^\]]*\]\([^)]+\)", text))
    rep.check("It has a picture of the data flow", picture, "" if picture else "Add a ```` ```mermaid ```` diagram (step 2), or an image.")
    command = "pipeline.py" in text and "--input" in text and "pip install" in text
    rep.check("It says how to install and run it", command, "" if command else "Somebody else should be able to copy two lines: a `pip install …` and your `python pipeline.py --input …`.")
    for label, names, advice in (
            ("It explains your decisions", ("decision", "why", "choice"), "Add a part `## Decisions`: what was difficult in this data, and what did you do about it?"),
            ("It says how you know that the numbers are right", ("test", "check", "quality"), "Add a part `## Data checks`: what do you check, and what happens with broken data?"),
            ("It says what you'd do next", ("next", "improve", "future"), "Add a part `## What I'd do next`.")):
        ok = any(n in h for n in names for h in heads)
        rep.check(label, ok, "" if ok else advice)
    own = re.search(r"[A-Za-z]:\\Users\\|/Users/|/home/|TODO|…", prose)
    rep.check("It's ready for other people", words >= 150 and not own,
              f"{words} words" if words >= 150 and not own else
              f"`{own.group()}` is still in there." if own else f"It has {words} words. Write at least 150, in your own words.")

    ok, tracked = git("ls-files", "--", "project")
    saved = set(tracked.splitlines()) if ok else set()
    waiting = git("status", "--porcelain", "--", "project")[1] if ok else ""
    missing = [f for f in (SCRIPT, README) if f not in saved]
    extra = next((f"project/{d}" for d in ("output", "broken") if any(f.startswith(f"project/{d}/") for f in saved)), None)
    rep.check("Your project is in a commit", ok and not missing and not waiting and not extra,
              "" if ok and not missing and not waiting and not extra else
              f"`{extra}` is in Git too. Make the `.gitignore` of step 3, run `git rm -r --cached {extra}`, and commit." if extra else
              tracked[:200] if not ok else "Run `git add project`, then `git commit -m \"…\"`.")
    return rep


# ---------------------------------------------------------------- 9.B The shop changes

def next_week(ctx) -> Report:
    rep = Report()
    _delivered(rep, 3)
    return rep


def new_version(ctx) -> Report:
    rep = Report()
    files = _ready(rep, 3)
    if not files:
        rep.extra["no_harm"] = True      # a missing file isn't a wrong answer
        return rep
    with tempfile.TemporaryDirectory(prefix="datashift-", ignore_cleanup_errors=True) as tmp:
        inputs, output = _put(Path(tmp) / "own" / "in", files), Path(tmp) / "own" / "out"
        if _result(rep, "All three weeks are right", _pipeline(inputs, output), output, files, "21 days, old and new version"):
            number, first, days = UNSEEN
            _unseen(rep, Path(tmp) / "unseen", first + dt.timedelta(days=4))
            if rep.passed:
                _stops(rep, Path(tmp) / "stops", files, only=(1, 2, 4))
    return rep
