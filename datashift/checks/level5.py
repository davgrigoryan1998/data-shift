"""Level 5 checks: Data Modeling with dbt.

The player runs dbt themselves (dbt-duckdb, on data/warehouse.duckdb). The checks read dbt's own artifacts,
dbt/target/manifest.json (what the project contains) and dbt/target/run_results.json (what the last command did),
and the tables dbt built in the warehouse, opened read-only.
"""
from __future__ import annotations

import json

from ..paths import ROOT
from . import sqlgrade
from .base import Report, rows
from .level1 import _db
from .level3 import _wh

DBT = ROOT / "dbt"
TARGET = DBT / "target"
COUNTRIES = {"Malta", "Estonia", "Finland", "Ireland", "Germany", "Sweden", "Spain", "Brazil"}
CODES = {"MT": "Malta", "EE": "Estonia", "FI": "Finland", "IE": "Ireland", "DE": "Germany", "SE": "Sweden", "ES": "Spain", "BR": "Brazil"}


# ---------------------------------------------------------------- reading dbt's artifacts

def _json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _project(rep: Report) -> bool:
    proj = DBT / "dbt_project.yml"
    prof = DBT / "profiles.yml"
    ok = rep.check("A dbt project in `dbt/`", proj.exists(), "dbt/dbt_project.yml" if proj.exists() else
                   "Create it with `dbt init` (see the task), or write dbt/dbt_project.yml by hand")
    text = prof.read_text(encoding="utf-8", errors="replace").lower() if prof.exists() else ""
    good = "duckdb" in text and "warehouse.duckdb" in text
    rep.check("`dbt/profiles.yml` points dbt at your DuckDB warehouse", good,
              "type duckdb, data/warehouse.duckdb" if good else
              ("Create dbt/profiles.yml (see the task)" if not prof.exists() else
               "It must use `type: duckdb` and `path: ../data/warehouse.duckdb`"))
    return ok and good


def _manifest(rep: Report) -> dict | None:
    m = _json(TARGET / "manifest.json")
    rep.check("dbt has compiled your project", m is not None,
              "" if m is not None else "Run `dbt build` (or `dbt run`) in the dbt folder. It writes dbt/target/manifest.json.")
    return m


def _results(rep: Report, what: str = "dbt build") -> dict | None:
    r = _json(TARGET / "run_results.json")
    if not rep.check("dbt has run", r is not None, "" if r is not None else f"Run `{what}` in the dbt folder"):
        return None
    return r


def _nodes(m: dict, kind: str) -> dict[str, dict]:
    return {n["name"]: n for n in m.get("nodes", {}).values() if n.get("resource_type") == kind}


def _tests(m: dict) -> list[dict]:
    return [n for n in m.get("nodes", {}).values() if n.get("resource_type") == "test"]


def _test_target(m: dict, t: dict) -> str:
    """The model (or seed or source) a generic test is attached to."""
    nid = t.get("attached_node") or next((d for d in t.get("depends_on", {}).get("nodes", [])), "")
    node = m.get("nodes", {}).get(nid) or m.get("sources", {}).get(nid) or {}
    return node.get("name", nid.split(".")[-1])


def _all_passed(rep: Report, r: dict, label: str = "The last dbt command passed: every model built, every test passed") -> bool:
    res = r.get("results", [])
    bad = [x for x in res if x.get("status") not in ("success", "pass")]
    names = [x.get("unique_id", "?").split(".")[-2] if x.get("unique_id", "").startswith("test.") else x.get("unique_id", "?").split(".")[-1]
             for x in bad]
    return rep.check(label, bool(res) and not bad,
                     f"{len(res)} nodes, all fine" if res and not bad else
                     ("The last command did nothing. Run `dbt build`." if not res else
                      f"{len(bad)} failed: {', '.join(names[:4])}. Run `dbt build` and read the red lines."))


def _relation(con, name: str) -> str | None:
    got = con.execute("SELECT table_schema FROM information_schema.tables WHERE table_name = ? ORDER BY table_schema",
                      [name]).fetchall()
    return f"{got[0][0]}.{name}" if got else None


def _depends(m: dict, model: dict, prefix: str) -> list[str]:
    return [d for d in model.get("depends_on", {}).get("nodes", []) if d.startswith(prefix)]


# ---------------------------------------------------------------- 5.2 Your first dbt project

STAGING = ("stg_bets", "stg_players", "stg_games")


def first_project(ctx) -> Report:
    rep = Report()
    if not _project(rep):
        return rep
    m = _manifest(rep)
    if not m:
        return rep
    srcs = {(s.get("schema"), s.get("name")) for s in m.get("sources", {}).values()}
    need = {("raw", "bets"), ("raw", "players"), ("raw", "games")}
    rep.check("Sources: raw.bets, raw.players and raw.games", need <= srcs,
              "declared in a sources .yml" if need <= srcs else
              f"Missing: {', '.join(f'{a}.{b}' for a, b in sorted(need - srcs))}. Declare them in models/staging/_sources.yml")
    models = _nodes(m, "model")
    missing = [s for s in STAGING if s not in models]
    if not rep.check("Staging models stg_bets, stg_players and stg_games", not missing,
                     "" if not missing else f"Missing: {', '.join(missing)}"):
        return rep
    direct = [s for s in STAGING if not _depends(m, models[s], "source.")]
    rep.check("Each staging model reads its source with `{{ source(...) }}`", not direct,
              "" if not direct else f"{', '.join(direct)} don't use source(). Never write raw table names in models.")
    r = _results(rep)
    if r:
        _all_passed(rep, r)
    con = _wh(rep)
    if con:
        with con:
            rel = _relation(con, "stg_bets")
            if rep.check("dbt built stg_bets in your warehouse", bool(rel), rel or "Run `dbt build` in the dbt folder"):
                a = con.execute(f"SELECT count(*) FROM {rel}").fetchall()[0][0]
                b = con.execute("SELECT count(*) FROM raw.bets").fetchall()[0][0]
                rep.check("stg_bets has one row per raw bet", a == b, f"{a:,} rows" if a == b else
                          f"stg_bets has {a:,} rows, raw.bets {b:,}. Staging cleans and renames; it doesn't drop or add rows.")
    return rep


# ---------------------------------------------------------------- 5.3 Tests

def _generic(m: dict, name: str, model: str, column: str | None = None) -> bool:
    for t in _tests(m):
        meta = t.get("test_metadata") or {}
        if meta.get("name") != name or _test_target(m, t) != model:
            continue
        col = (meta.get("kwargs") or {}).get("column_name") or t.get("column_name")
        if column is None or col == column:
            return True
    return False


def tests_added(ctx) -> Report:
    rep = Report()
    if not _project(rep):
        return rep
    m = _manifest(rep)
    if not m:
        return rep
    wanted = [("unique", "stg_bets", "bet_id"), ("not_null", "stg_bets", "bet_id"), ("accepted_values", "stg_bets", "status"),
              ("relationships", "stg_bets", "player_id"), ("unique", "stg_players", "player_id")]
    for name, model, col in wanted:
        ok = _generic(m, name, model, col)
        rep.check(f"`{name}` test on {model}.{col}", ok, "" if ok else f"Add it under {model} → columns → {col} → data_tests in a .yml file")
    singular = [t for t in _tests(m) if not t.get("test_metadata")]
    rep.check("At least one singular test (a .sql file in tests/)", bool(singular),
              f"{len(singular)}: {', '.join(t['name'] for t in singular[:3])}" if singular else
              "Write a query in dbt/tests/ that returns the rows that break a rule, for example won bets with payout <= stake")
    r = _results(rep, "dbt build")
    if r:
        ran = [x for x in r.get("results", []) if x.get("unique_id", "").startswith("test.")]
        rep.check("Your last dbt command ran the tests", len(ran) >= 6,
                  f"{len(ran)} tests ran" if len(ran) >= 6 else "Run `dbt build` (it runs models and tests) or `dbt test`")
        _all_passed(rep, r)
    return rep


# ---------------------------------------------------------------- 5.4 A star schema

def star_schema(ctx) -> Report:
    rep = Report()
    if not _project(rep):
        return rep
    m = _manifest(rep)
    if not m:
        return rep
    models = _nodes(m, "model")
    missing = [x for x in ("dim_players", "dim_games", "fct_bets") if x not in models]
    if not rep.check("Mart models dim_players, dim_games and fct_bets", not missing, "" if not missing else f"Missing: {', '.join(missing)}"):
        return rep
    raw_reads = [x for x in ("dim_players", "dim_games", "fct_bets") if _depends(m, models[x], "source.")]
    rep.check("Marts build on staging with `{{ ref(...) }}`, never on sources", not raw_reads and bool(_depends(m, models["fct_bets"], "model.")),
              "" if not raw_reads else f"{', '.join(raw_reads)} read a source directly. Use ref('stg_…').")
    mats = {x: (models[x].get("config") or {}).get("materialized") for x in ("dim_players", "dim_games", "fct_bets")}
    views = [x for x, mt in mats.items() if mt == "view"]
    rep.check("Marts are tables, not views", not views, "" if not views else
              f"{', '.join(views)} are views. Add `+materialized: table` for the marts folder in dbt_project.yml")
    r = _results(rep)
    if r:
        _all_passed(rep, r)
    con = _wh(rep)
    if not con:
        return rep
    with con:
        rels = {x: _relation(con, x) for x in ("dim_players", "dim_games", "fct_bets")}
        if not rep.check("dbt built the marts in your warehouse", all(rels.values()),
                         "" if all(rels.values()) else "Run `dbt build`"):
            return rep
        cols = [r[0] for r in con.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_name = 'fct_bets'").fetchall()]
        need = {"bet_id", "player_id", "game_id", "stake", "payout", "status"}
        rep.check("fct_bets has keys and measures", need <= set(cols),
                  "" if need <= set(cols) else f"Missing: {', '.join(sorted(need - set(cols)))}")
        n_f, n_raw = con.execute(f"SELECT (SELECT count(*) FROM {rels['fct_bets']}), (SELECT count(*) FROM raw.bets)").fetchall()[0]
        rep.check("The grain of fct_bets is one row per bet", n_f == n_raw,
                  f"{n_f:,} rows, like raw.bets" if n_f == n_raw else
                  f"fct_bets has {n_f:,} rows, raw.bets {n_raw:,}. A join to a dimension probably multiplied rows (fan-out) or dropped some.")
        dup = con.execute(f"SELECT count(*) - count(DISTINCT player_id) FROM {rels['dim_players']}").fetchall()[0][0]
        rep.check("dim_players has one row per player", dup == 0, "" if dup == 0 else f"{dup:,} duplicate player_ids")
        orphans = con.execute(f"""SELECT count(*) FROM {rels['fct_bets']} f
                                  WHERE NOT EXISTS (SELECT 1 FROM {rels['dim_players']} d WHERE d.player_id = f.player_id)""").fetchall()[0][0]
        rep.check("Every bet's player is in dim_players", orphans == 0, "" if orphans == 0 else f"{orphans:,} bets point to unknown players")
    return rep


# ---------------------------------------------------------------- 5.B Incident: country codes

def _country_test_failed(m: dict, r: dict) -> list[str]:
    """Names of failed accepted_values tests on a country column."""
    failed = {x["unique_id"] for x in r.get("results", []) if x.get("status") in ("fail", "error")}
    out = []
    for nid, t in m.get("nodes", {}).items():
        meta = t.get("test_metadata") or {}
        col = (meta.get("kwargs") or {}).get("column_name") or t.get("column_name")
        if nid in failed and meta.get("name") == "accepted_values" and col == "country":
            out.append(t["name"])
    return out


def incident_alarm(ctx) -> Report:
    rep = Report()
    if not _project(rep):
        return rep
    m = _manifest(rep)
    r = _results(rep)
    if not (m and r):
        rep.extra["no_harm"] = True
        return rep
    has_test = any(_generic(m, "accepted_values", mod, "country") for mod in ("stg_players", "dim_players"))
    if not rep.check("An accepted_values test guards the country column", has_test,
                     "" if has_test else "Add accepted_values (the 8 countries) on stg_players.country, then run `dbt build` again"):
        rep.extra["no_harm"] = True
        return rep
    failed = _country_test_failed(m, r)
    if rep.check("Your test caught the new country codes", bool(failed),
                 f"{failed[0]} failed, as it should" if failed else
                 "No failing country test in the last run. Run the app's sign-up change, reload players into the warehouse, then `dbt build`."):
        rep.extra["mark"] = {"alarm": failed[0]}
    else:
        rep.extra["no_harm"] = True
    return rep


def _pg_countries(conn) -> dict[str, int]:
    return dict(rows(conn, "SELECT country, count(*) FROM players GROUP BY 1"))


def incident_mapping(ctx) -> Report:
    rep = Report()
    if not ctx.get("mark"):
        rep.fail("Step 1 is done", "Finish step 1 first")
        rep.extra["no_harm"] = True
        return rep
    if not _project(rep):
        return rep
    m = _manifest(rep)
    if not m:
        return rep
    seed = (DBT / "seeds" / "country_codes.csv")
    rep.check("A seed file `dbt/seeds/country_codes.csv`", seed.exists(), "" if seed.exists() else "Create it: code,country, one row per country")
    seeds = _nodes(m, "seed")
    models = _nodes(m, "model")
    uses = [n for n, mod in models.items() if any(d.endswith(".country_codes") for d in _depends(m, mod, "seed."))]
    rep.check("A model joins the seed with `{{ ref('country_codes') }}`", "country_codes" in seeds and bool(uses),
              f"used by {', '.join(uses)}" if uses else "Join it in stg_players (or dim_players) to turn codes into names")
    r = _results(rep)
    if r:
        _all_passed(rep, r, "The last `dbt build` passed, including the country test")
    conn = _db(rep)
    if not conn:
        return rep
    with conn:
        src = _pg_countries(conn)
    want: dict[str, int] = {}
    for c, n in src.items():
        want[CODES.get(c, c)] = want.get(CODES.get(c, c), 0) + n
    con = _wh(rep)
    if con:
        with con:
            rel = _relation(con, "dim_players")
            got = dict(con.execute(f"SELECT country, count(*) FROM {rel} GROUP BY 1").fetchall()) if rel else {}
        rep.check("dim_players has only full country names, and every player", got == want,
                  "Codes mapped, counts match the app" if got == want else
                  ("dim_players wasn't found" if not rel else
                   f"Expected {sum(want.values()):,} players in {len(want)} countries, found {sum(got.values()):,} in {len(got)}: "
                   f"{', '.join(sorted(set(got) - COUNTRIES)) or 'check the counts'}. Reload players, then `dbt build`."))
    return rep


def contract_enforced(ctx) -> Report:
    """5.B step 3: stg_players has an enforced dbt contract, with types, an owner and a documented promise."""
    rep = Report()
    if not _project(rep):
        return rep
    m = _manifest(rep)
    if not m:
        return rep
    node = _nodes(m, "model").get("stg_players")
    if not rep.check("A model `stg_players`", node is not None, "" if node else "It's gone from the project. Did you rename it?"):
        return rep
    cfg = node.get("config", {})
    enforced = bool((node.get("contract") or {}).get("enforced") or (cfg.get("contract") or {}).get("enforced"))
    rep.check("`stg_players` has an enforced contract", enforced,
              "contract: enforced: true" if enforced else
              "In `_models.yml`, under `stg_players`, add `config:` → `contract:` → `enforced: true`, then run `dbt build`")
    cols = node.get("columns", {})
    untyped = [c for c, v in cols.items() if not v.get("data_type")]
    typed = bool(cols) and not untyped
    rep.check("Every column has a `data_type`", typed,
              f"{len(cols)} columns" if typed else
              ("No columns are listed for stg_players" if not cols else f"Missing a data_type: {', '.join(untyped[:5])}"))
    desc = ((cols.get("country") or {}).get("description") or "").strip()
    rep.check("`country` has a description: what it promises", len(desc.split()) >= 6,
              desc[:90] if len(desc.split()) >= 6 else
              "Add a `description` to the country column (a sentence or two): what values it holds, and what happens before it changes")
    owner = (cfg.get("meta") or {}).get("owner") or (node.get("meta") or {}).get("owner")
    rep.check("The contract names an owner", bool(owner), str(owner) if owner else
              "Add `meta:` → `owner:` under `config:`, so everyone knows who to ask")
    r = _results(rep)
    if r:
        _all_passed(rep, r, "The last `dbt build` passed, with the contract enforced")
    return rep
