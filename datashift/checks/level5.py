"""Level 5 checks: Data Modeling with dbt.

The player runs dbt themselves (dbt-duckdb, on data/warehouse.duckdb). The checks read dbt's own artifacts,
dbt/target/manifest.json (what the project contains) and dbt/target/run_results.json (what the last command did),
and the tables dbt built in the warehouse, opened read-only.
"""
from __future__ import annotations

import json

import duckdb

from ..paths import ROOT
from . import sqlgrade
from .base import Report, rows
from .level1 import _db
from .level3 import _wh

DBT = ROOT / "dbt"
TARGET = DBT / "target"
COUNTRIES = {"Malta", "Estonia", "Finland", "Ireland", "Germany", "Sweden", "Spain", "Brazil"}
FINE = ("success", "pass", "no-op")       # no-op: an exposure (task 8.L). dbt knows it, and there's nothing to build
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


def _short_name(unique_id: str) -> str:
    """model.playline.fct_bets, or test.playline.unique_stg_bets_bet_id.8c1f0a: the name is the third part. A test of your own has no code after it."""
    return (unique_id.split(".") + ["?"] * 3)[2]


def _all_passed(rep: Report, r: dict, label: str = "The last dbt command passed: every model built, every test passed") -> bool:
    res = r.get("results", [])
    bad = [x for x in res if x.get("status") not in FINE]
    names = [_short_name(x.get("unique_id", "")) for x in bad]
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


# ---------------------------------------------------------------- 5.H The history of the players

# Which version of a player was true when the bet was placed. The first version counts from the beginning, like in the guide.
_AT_THE_TIME = """
    WITH versions AS (
        SELECT player_id, country, dbt_valid_to AS until,
               CASE WHEN row_number() OVER (PARTITION BY player_id ORDER BY dbt_valid_from) > 1 THEN dbt_valid_from END AS since
        FROM {history})
    SELECT CAST(date_trunc('month', f.placed_at AT TIME ZONE 'UTC') AS DATE) AS month, v.country, count(*) AS bets, sum(f.stake) AS staked
    FROM {bets} f
    JOIN versions v ON v.player_id = f.player_id AND (v.since IS NULL OR f.placed_at >= v.since) AND (v.until IS NULL OR f.placed_at < v.until)
    WHERE f.status <> 'cancelled' GROUP BY ALL"""
_TODAY = """
    SELECT CAST(date_trunc('month', f.placed_at AT TIME ZONE 'UTC') AS DATE) AS month, p.country, count(*) AS bets, sum(f.stake) AS staked
    FROM {bets} f JOIN {players} p USING (player_id) WHERE f.status <> 'cancelled' GROUP BY ALL"""


# The bets of the player, the same bets a year later, and one more for everybody who moved, at the very moment of the move.
_MORE_BETS = """SELECT * FROM {bets}
    UNION ALL BY NAME SELECT * REPLACE (placed_at + INTERVAL 1 YEAR AS placed_at) FROM {bets}
    UNION ALL BY NAME SELECT f.* REPLACE (m.moved AS placed_at) FROM {bets} f
        JOIN (SELECT player_id, max(dbt_valid_from) AS moved FROM {history} GROUP BY player_id HAVING count(*) > 1) m ON m.player_id = f.player_id"""


def _missing_columns(con, table: str, need: tuple[str, ...]) -> list[str]:
    have = {r[0] for r in con.execute("SELECT lower(column_name) FROM information_schema.columns WHERE table_name = ?", [table]).fetchall()}
    return [c for c in need if c not in have]


def _by_month(con, sql: str) -> dict[tuple, tuple]:
    return {(str(month)[:10], country): (int(bets), round(float(staked or 0), 2)) for month, country, bets, staked in con.execute(sql).fetchall()}


def _why_different(got: dict, want: dict, today: dict, all_bets: int) -> str:
    """The most likely mistake behind a report with other numbers."""
    mine, right = sum(b for b, _ in got.values()), sum(b for b, _ in want.values())
    if got == today:
        return "These are the numbers with the country of today. Join `dim_players_history`, with the version that was valid when the bet was placed."
    if mine == all_bets != right:
        return "Cancelled bets are in it, too. Leave them out: `where f.status <> 'cancelled'`."
    if mine < right:
        return f"{right - mine:,} {'bet is' if right - mine == 1 else 'bets are'} missing. Look at the first version of a player: does it begin before their first bet?"
    if mine > right:
        return f"{mine - right:,} {'bet' if mine - right == 1 else 'bets'} too many, counted for two versions of a player. The join needs both ends: `>= valid_from` and `< valid_to`."

    def countries(report: dict) -> dict:
        out: dict = {}
        for (_, country), (bets, _staked) in report.items():
            out[country] = out.get(country, 0) + bets
        return out
    if countries(got) == countries(want):
        return "The countries are right, but some bets are in another month. Use the line from the guide: it takes the month of `placed_at` in UTC."
    key = min(k for k in got.keys() | want.keys() if got.get(k) != want.get(k))
    return (f"For example {key[1]} in {key[0][:7]}: yours has {got.get(key, (0, 0))[0]:,} bets, it should be {want.get(key, (0, 0))[0]:,}. "
            "Does the join use `placed_at`, the time of the bet?")


def _after_the_move(con, m: dict, history: str, bets: str, players: str) -> str | None:
    """Usually, nobody has placed a bet after the move yet, so a join without an end looks right. This runs the player's own query on more
    bets. It only reads: the bets are part of the query. Empty if everything is right, None if the query can't run like this."""
    model, fact = _nodes(m, "model")["mart_country_month"], _nodes(m, "model").get("fct_bets") or {}
    sql, name = (model.get("compiled_code") or "").strip().rstrip(";"), fact.get("relation_name")
    if not name or name not in sql:
        return None
    more = _MORE_BETS.format(bets=bets, history=history)
    try:
        got = _by_month(con, f"WITH fct_bets AS ({more}) SELECT CAST(month AS DATE), country, sum(bets), sum(staked) FROM ({sql.replace(name, 'fct_bets')}\n) GROUP BY ALL")
    except duckdb.Error:
        return None
    want = _by_month(con, _AT_THE_TIME.format(history=history, bets=f"({more})"))
    if got == want:
        return ""
    return _why_different(got, want, _by_month(con, _TODAY.format(bets=f"({more})", players=players)), con.execute(f"SELECT count(*) FROM ({more})").fetchall()[0][0])


def history_kept(ctx) -> Report:
    """5.H: a dbt snapshot of the players, a dimension with every version, and a report that uses the country of that time."""
    rep = Report()
    if not _project(rep):
        return rep
    m = _manifest(rep)
    if not m:
        return rep
    snaps, models = _nodes(m, "snapshot"), _nodes(m, "model")
    snap = snaps.get("players_history")
    if not rep.check("A snapshot `players_history`", snap is not None,
                     "" if snap else (f"Yours is called {', '.join(sorted(snaps))}. Give it the name players_history." if snaps else
                                      "Create dbt/snapshots/players_history.yml (step 2), then run `dbt build`")):
        return rep
    seen = [d.split(".")[-1] for d in snap.get("depends_on", {}).get("nodes", [])]
    key = (snap.get("config") or {}).get("unique_key")
    good = bool({"stg_players", "players"} & set(seen)) and key in ("player_id", ["player_id"])
    rep.check("It follows every player by `player_id`", good, f"reads {', '.join(seen)}" if good else
              ("`relation` must be ref('stg_players')" if key in ("player_id", ["player_id"]) else f"`unique_key` is {key}, but it must be player_id"))
    missing = [x for x in ("dim_players_history", "mart_country_month") if x not in models]
    if not rep.check("The models `dim_players_history` and `mart_country_month`", not missing, "" if not missing else
                     f"Missing: {', '.join(missing)}. Write {'them' if len(missing) > 1 else 'it'} in dbt/models/marts, then run `dbt build`."):
        return rep
    guarded = any(d.endswith(".mart_country_month") for t in _tests(m) for d in _depends(m, t, "model."))
    rep.check("A test guards the report", guarded, "" if guarded else "Create dbt/tests/country_months_match.sql (step 5)")
    r = _results(rep)
    if r:
        _all_passed(rep, r)
    con = _wh(rep)
    if not con:
        return rep
    with con:
        rel = {x: _relation(con, x) for x in ("players_history", "dim_players_history", "mart_country_month", "fct_bets", "dim_players")}
        lost = [x for x, where in rel.items() if not where]
        if not rep.check("dbt built all of them in your warehouse", not lost, "" if not lost else f"Not there yet: {', '.join(lost)}. Run `dbt build`."):
            return rep
        history, dim, mart, bets, players = rel.values()
        moved = con.execute(f"SELECT count(*) FROM (SELECT player_id FROM {history} GROUP BY player_id HAVING count(DISTINCT country) > 1)").fetchall()[0][0]
        rep.check("The history knows players who moved", moved > 0, f"{moved:,} players have more than one country" if moved else
                  "Every player has only one country so far. The players must move after the first snapshot: run "
                  "`python -m datashift.tools.app_activity --moves`, then `python pipelines/ingest_dims.py`, then `dbt build`.")
        away = _missing_columns(con, "dim_players_history", ("player_id", "country", "valid_from", "valid_to"))
        if not rep.check("dim_players_history says which country was valid from when to when", not away,
                         "" if not away else f"Missing: {', '.join(away)}"):
            return rep
        same = not con.execute(f"""(SELECT player_id, country FROM {history} EXCEPT ALL SELECT player_id, country FROM {dim})
                                   UNION ALL (SELECT player_id, country FROM {dim} EXCEPT ALL SELECT player_id, country FROM {history}) LIMIT 1""").fetchall()
        rep.check("dim_players_history has one row for each version of a player", same, "" if same else
                  "Its rows are different from the ones in players_history. It takes all of them, without a filter.")
        none, twice = con.execute(f"""
            SELECT count(*) FILTER (WHERE n = 0), count(*) FILTER (WHERE n > 1)
            FROM (SELECT f.bet_id, count(d.player_id) AS n FROM {bets} f
                  LEFT JOIN {dim} d ON d.player_id = f.player_id AND f.placed_at >= d.valid_from AND (f.placed_at < d.valid_to OR d.valid_to IS NULL)
                  GROUP BY f.bet_id)""").fetchall()[0]
        rep.check("Every bet belongs to exactly one version of its player", not none and not twice, "" if not none and not twice else
                  (f"{none:,} {'bet belongs' if none == 1 else 'bets belong'} to no version. The first version of each player must begin before their first bet." if none else
                   f"{twice:,} {'bet belongs' if twice == 1 else 'bets belong'} to two versions at once. One version must end where the next one begins."))
        away = _missing_columns(con, "mart_country_month", ("month", "country", "bets", "staked"))
        if not rep.check("mart_country_month has month, country, bets and staked", not away, "" if not away else f"Missing: {', '.join(away)}"):
            return rep
        got = _by_month(con, f"SELECT CAST(month AS DATE), country, sum(bets), sum(staked) FROM {mart} GROUP BY ALL")
        want = _by_month(con, _AT_THE_TIME.format(history=history, bets=bets))
        ok = got == want
        why = "" if ok else _why_different(got, want, _by_month(con, _TODAY.format(bets=bets, players=players)),
                                           con.execute(f"SELECT count(*) FROM {bets}").fetchall()[0][0])
        if rep.check("The report uses the country of the time of the bet", ok, f"{len(want):,} rows, all as they should be" if ok else why):
            why = _after_the_move(con, m, history, bets, players)
            if why is not None:         # no green line for something that wasn't tried
                rep.check("It stays right when these players bet again in their new country", not why, "" if not why else
                          f"The game tried your query with some bets from after the move. {why}")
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
