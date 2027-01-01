"""The check of task 8.L: who reads what, and what a change in the app does.

It reads dbt's own files and the warehouse. The player's tests run in memory, on a small copy of their own bets: once with the money of the last three
days in cents, and once with a single very big bet (lineage.py). Their `pipelines/what_changed.py` runs in temporary folders, with two small warehouses of
another company."""
from __future__ import annotations

import json
import re
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .. import lineage
from ..paths import ROOT
from . import python_task
from .base import Report
from .level3 import _wh
from .level5 import DBT, _project, _results, _short_name
from .level7 import OK

SCRIPT = "pipelines/what_changed.py"
COPY = "data/rehearsal.duckdb"
GUARD = "stakes_in_euros"
MONEY = [("raw.bets", "stake"), ("raw.bets", "payout")]
WANTED = {              # the exposures of step 2: who has to know, and what they read
    "launch_page": ("Maya", {"mart_daily_market"}),
    "games_report": ("Priya", {"fct_bets", "dim_games"}),
    "players_per_country": ("Daniel", {"dim_players"}),
}


def _list(names) -> str:
    names = [f"`{n}`" for n in sorted(names)]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


# ---------------------------------------------------------------- steps 2, 3 and 7: dbt's files

def _people(rep: Report, all_: dict[str, lineage.Node]) -> None:
    def wrong(name: str, owner: str, reads: set[str]) -> str:
        n = all_.get(name)
        if n is None or n.kind != "exposure":
            return f"There's no exposure `{name}` on dbt's map. Is it in `dbt/models/marts/_exposures.yml`? After a change, run `dbt build`."
        said = str((n.raw.get("owner") or {}).get("name") or "nobody")
        if owner.lower() not in said.lower():
            return f"The owner of `{name}` is {owner}, and your file says {said}."
        if not n.reads:
            return f"dbt doesn't know what `{name}` reads. Under `depends_on:`, every table needs its `ref('…')`."
        if missing := reads - set(n.reads):
            return f"`{name}` also reads {_list(missing)}."
        if more := set(n.reads) - reads:
            return f"`{name}` doesn't read {_list(more)}."
        return ""
    bad = [w for name, (owner, reads) in WANTED.items() if (w := wrong(name, owner, reads))]
    rep.check("dbt knows what Maya, Priya and Daniel read", not bad, bad[0] if bad else "")


def _two_warehouses(rep: Report) -> None:
    try:
        text = (DBT / "profiles.yml").read_text(encoding="utf-8", errors="replace")
    except OSError:         # _project has said it already
        return
    text = re.sub(r"(^|\s)#.*", "", text)
    target = re.search(r"^\s+target:\s*['\"]?(\w+)", text, re.M)
    there = re.search(r"^\s+rehearsal:\s*$", text, re.M) and "rehearsal.duckdb" in text
    real = not target or target[1] != "rehearsal"
    rep.check("dbt has a second warehouse for rehearsals", bool(there) and real,
              "In `dbt/profiles.yml`, there's no `rehearsal:` with the path `../data/rehearsal.duckdb` yet (step 3)." if not there else
              "" if real else "But now `dbt build` always builds the copy, and never the real one. In `dbt/profiles.yml`, `target:` has to stay `dev`.")


def _last_build(rep: Report, all_: dict[str, lineage.Node]) -> None:
    r = _results(rep)
    if not r:
        return
    label, args, res = "Your last `dbt build` was the real one, and it's green", r.get("args") or {}, r.get("results", [])
    bad = [_short_name(x.get("unique_id", "")) for x in res if x.get("status") not in OK]
    done = {x.get("unique_id") for x in res}
    left = [n.name for n in lineage.tables(all_) if n.kind == "model" and n.id not in done]
    if args.get("target") == "rehearsal":
        rep.fail(label, "The last one was a rehearsal. Run `dbt build` without `--target`.")
    elif bad:
        rep.fail(label, f"Not OK: {_list(bad[:4])}. Run `dbt build`, and read the red lines.")
    elif args.get("which", "build") != "build" or left:
        rep.fail(label, f"The last command was `dbt {args.get('which')}`. Run `dbt build`." if args.get("which", "build") != "build" else
                 f"It left out {_list(left[:4])}. Run `dbt build` without `--select`.")
    else:
        rep.check(label, True)


# ---------------------------------------------------------------- step 5: the guard

# One player bets 5,000 on a normal day. That happens, and it's no mistake
RICH = """CASE WHEN bet_id = (SELECT bet_id FROM base."raw.bets" WHERE lower(status) = 'lost' AND CAST(placed_at AS DATE) =
                (SELECT CAST(placed_at AS DATE) FROM base."raw.bets" GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 1) ORDER BY bet_id LIMIT 1) THEN 5000 ELSE stake END"""


def _guard(rep: Report, all_: dict[str, lineage.Node]) -> None:
    con = _wh(rep)
    if not con:
        return
    con.close()
    label = "A test says no when the money comes in cents"
    own = all_.get(GUARD)
    bets = {"raw.bets", *lineage.behind(all_, "raw.bets")}
    asks = [n for n in all_.values() if n.kind == "test" and bets & set(n.reads)]
    try:
        small = lineage.Copy(all_, {r for n in asks for r in n.reads})
        cents = small.ask("other", MONEY)
    except lineage.Off as exc:
        if own and own.kind == "test":          # the game can't build these models in memory. Then it can only look at the text
            rep.check(label, "stake" in (own.raw.get("raw_code") or "").lower(), f"`{GUARD}` doesn't look at the stakes.")
        else:
            rep.fail(label, f"{exc}")
        return
    loud = set(cents["tests"])
    if loud:
        too_strict = loud & small.build({("raw.bets", "stake"): RICH})[2]
        rep.check(label, loud > too_strict, "" if loud > too_strict else
                  f"But {_list(too_strict)} also says no when one player places a single bet of €5,000. That's a rich player, and not a mistake. The median doesn't move then.")
        return
    if not own or own.kind != "test":
        why = f"The game saved the money of the last three days in cents, and all of your tests said yes. Write `dbt/tests/{GUARD}.sql` (step 5), and run `dbt build`."
    elif str((own.raw.get("config") or {}).get("severity", "error")).lower() == "warn":
        why = f"`{GUARD}` only warns. After a warning, dbt goes on, and the wrong numbers still get to the launch page. Leave out `severity`."
    elif own.name in small.before:
        why = f"`{GUARD}` says no to your normal stakes, too. Is the limit too low? Or does it find the good days, and not the bad ones?"
    else:
        day, typical = small.con.execute(f"""SELECT CAST(placed_at AS DATE), round(median({small.other("raw.bets", "stake")})) FROM base."raw.bets"
                                             GROUP BY 1 ORDER BY 1 DESC LIMIT 1""").fetchone()
        why = (f"The game saved the money of your last three days in cents. So on {day:%Y-%m-%d}, a typical stake was {typical:,.0f}, and `{GUARD}` still said yes. "
               "Does it look at each day by itself? And is the limit low enough?")
    rep.fail(label, why)


# ---------------------------------------------------------------- step 4: the script

RIDES = """
CREATE TABLE stg_rides AS SELECT * FROM (VALUES (1, 12.50, 'Riga'), (2, 8.00, 'Porto'), (3, 21.40, 'Riga'), (4, 9.90, 'Graz')) AS t(ride_id, price, city);
CREATE TABLE fct_rides AS SELECT ride_id, price, CAST(price / 5 AS DECIMAL(8, 2)) AS fee FROM stg_rides;
CREATE TABLE dim_cities AS SELECT DISTINCT city, upper(left(city, 2)) AS code FROM stg_rides;
"""
READS = {"stg_rides": [], "fct_rides": ["stg_rides"], "dim_cities": ["stg_rides"]}
READERS = {"night_report": ("Olga", ["fct_rides"]), "city_map": ("Ben", ["dim_cities"]), "big_page": ("Rui", ["dim_cities", "fct_rides"])}
RED = {"test.rides.fee_is_small": "fail", "model.rides.fct_rides": "skipped"}


def _rides(root: Path, change: str = "", red: bool = False) -> Path:
    """A folder like the player's, but with another company in it: two warehouses, dbt's two files, and the player's scripts."""
    import duckdb
    shutil.copytree(ROOT / "pipelines", root / "pipelines", ignore=lambda d, names: [n for n in names if not n.endswith(".py")])
    (root / "data").mkdir()
    for name, more in (("warehouse", ""), ("rehearsal", change)):
        with duckdb.connect(str(root / "data" / f"{name}.duckdb")) as con:
            con.execute(RIDES + more)
    def node(kind: str, name: str, reads: list[str], **more) -> dict:
        uid = f"{kind}.rides.{name}"
        return {"unique_id": uid, "name": name, "resource_type": kind, "package_name": "rides", "description": "",
                "depends_on": {"macros": [], "nodes": [f"model.rides.{r}" for r in reads]}, **more}
    made = [node("model", name, reads, schema="main", alias=name, database="warehouse", relation_name=f'"warehouse"."main"."{name}"') for name, reads in READS.items()]
    made.append(node("test", "fee_is_small", ["stg_rides"], schema="main_dbt_test__audit", alias="fee_is_small", database="warehouse", relation_name=None))
    people = [node("exposure", name, reads, type="dashboard", label=None, url=None, owner={"name": owner, "email": None}) for name, (owner, reads) in READERS.items()]
    front = {n["unique_id"]: n["depends_on"]["nodes"] for n in (*made, *people)}
    files = {"manifest": {"metadata": {"project_name": "rides"}, "nodes": {n["unique_id"]: n for n in made}, "sources": {}, "exposures": {n["unique_id"]: n for n in people},
                          "parent_map": front, "child_map": {k: [c for c, reads in front.items() if k in reads] for k in front}},
             "run_results": {"metadata": {}, "args": {"which": "build", "target": "rehearsal"},
                             "results": [{"unique_id": n["unique_id"], "status": RED.get(n["unique_id"]) if red and n["unique_id"] in RED else
                                          {"test": "pass", "exposure": "no-op"}.get(n["resource_type"], "success"), "message": None, "failures": None} for n in (*made, *people)]}}
    (root / "dbt" / "target").mkdir(parents=True)
    for name, text in files.items():
        (root / "dbt" / "target" / f"{name}.json").write_text(json.dumps(text), encoding="utf-8")
    return root


def _script(rep: Report) -> None:
    if not python_task.find_script(rep, SCRIPT):
        return
    with tempfile.TemporaryDirectory(prefix="datashift-", ignore_cleanup_errors=True) as tmp:
        folders = []
        for name, change, red in (("other", "UPDATE fct_rides SET fee = fee + 1 WHERE ride_id = 3;", False), ("same", "", False), ("red", "UPDATE fct_rides SET fee = fee + 1;", True)):
            (Path(tmp) / name).mkdir()
            folders.append(_rides(Path(tmp) / name, change, red))
        with ThreadPoolExecutor(3) as pool:
            other, same, red = pool.map(lambda f: python_task.run_python(SCRIPT, cwd=f, seconds=20), folders)

    def names(run: python_task.Run) -> set[str]:
        return {w for w in ("Olga", "Ben", "Rui", *READS) if re.search(rf"\b{w}\b", run.out + run.err)}

    def broken(run: python_task.Run) -> bool:       # sys.exit("…") isn't an error, a traceback is
        return run.stopped or "Traceback" in run.err

    label = "It finds what's different, and names only the people who read it"
    found, said = names(other), python_task._code(other.out + other.err)
    if broken(other) or other.code and not found:
        rep.fail(label, python_task.why(other, SCRIPT) if broken(other) else f"The game made two small warehouses, with one difference. Your script said: {said}")
        return
    if "fct_rides" not in found or not re.search(r"\bfee\b", other.out + other.err):
        wrong = f"The game made two small warehouses. Only the column `fee` of `fct_rides` was different, and your script didn't find it. It said: {said}"
    elif "stg_rides" in found or "dim_cities" in found:
        wrong = f"The game made two small warehouses. Only `fct_rides` was different, but your script said: {said}"
    elif not found & {"Olga", "Ben", "Rui"}:
        wrong = "It finds the table, but names nobody. That's your part, at the end. The names in `changed` are the long ones, like `model.playline.fct_bets`, and so are the nodes of an exposure."
    elif "Ben" in found:
        wrong = "The game gave it a report that doesn't read the table with the difference, and your script named its owner, too. Nobody wants a call for nothing."
    elif "Rui" not in found:
        wrong = "The game gave it a page that reads two tables, and only the second one was different. Your script didn't name its owner. Look at all nodes of an exposure, and not only at the first one."
    elif "Olga" not in found:
        wrong = "The game gave it two reports that read the different table, and your script named only one of the owners. Go through all exposures."
    else:
        wrong = "" if "night_report" in other.out and "big_page" in other.out else "Print the name of the exposure, too: the owner has to know which report it is."
    rep.check(label, not wrong, wrong)

    label = "It says nothing when nothing is different"
    rep.check(label, not broken(same) and not names(same), "" if not broken(same) and not names(same) else
              python_task.why(same, SCRIPT) if broken(same) else f"The game gave it two warehouses that were the same, but your script said: {python_task._code(same.out + same.err)}")

    label = "After a red build, it compares nothing"
    called = names(red) & {"Olga", "Ben", "Rui"}
    rep.check(label, not broken(red) and not called, "" if not broken(red) and not called else
              python_task.why(red, SCRIPT) if broken(red) else "In `run_results.json`, a test had the status `fail`, and your script named people anyway. Then the copy still has old tables, so stop before you compare (step 4).")


def lineage_task(ctx) -> Report:
    """8.L: the exposures, a rehearsal, a script that finds what's different, and a test for the silent change."""
    rep = Report()
    if not _project(rep):
        return rep
    try:
        all_ = lineage.nodes(lineage.manifest())
    except lineage.Off as exc:
        rep.fail("dbt has compiled your project", str(exc))
        return rep
    _people(rep, all_)
    _two_warehouses(rep)
    _script(rep)
    _guard(rep, all_)
    gone = not (ROOT / COPY).exists()
    rep.check("The copy is deleted", gone, "" if gone else f"`{COPY}` is still there, with the email addresses of all players. Delete it: `del data\\rehearsal.duckdb`")
    _last_build(rep, all_)
    return rep
