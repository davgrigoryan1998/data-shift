"""Level 7 checks: Data quality and incidents.

Like Level 5, these read dbt's own files (target/manifest.json, run_results.json and sources.json) and the
warehouse, opened read-only. The SQL task runs the player's query on the warehouse and compares it with Postgres.
"""
from __future__ import annotations

from . import sqlgrade
from .base import Report
from .level3 import _wh
from .level5 import TARGET, _json, _manifest, _nodes, _project, _relation, _results, _tests

OK = ("success", "pass", "warn")   # a warning doesn't break a build
INVALID = "settled_at < placed_at"


def _source(m: dict, table: str) -> dict | None:
    return next((s for s in m.get("sources", {}).values() if s.get("name") == table), None)


def _ago(seconds: float) -> str:
    if seconds < 90 * 60:
        return f"{round(seconds / 60)} minutes"
    return f"{seconds / 3600:.1f} hours"


def _severity(t: dict) -> str:
    return str((t.get("config") or {}).get("severity", "error")).lower()


def _singular(t: dict) -> bool:
    return not t.get("test_metadata")   # generic tests (unique, not_null…) carry test_metadata


def _depends_on(t: dict, model: str) -> bool:
    return any(d.startswith("model.") and d.split(".")[-1] == model for d in t.get("depends_on", {}).get("nodes", []))


def _by_id(r: dict) -> dict[str, dict]:
    return {x.get("unique_id"): x for x in r.get("results", [])}


def _build_ok(rep: Report, r: dict, label: str = "The last `dbt build` has no errors (warnings are fine)") -> bool:
    res = r.get("results", [])
    bad = [x.get("unique_id", "?").split(".")[-1] if not x.get("unique_id", "").startswith("test.")
           else x.get("unique_id", "?").split(".")[-2] for x in res if x.get("status") not in OK]
    return rep.check(label, bool(res) and not bad,
                     f"{len(res)} nodes, none failed" if res and not bad else
                     ("The last command did nothing. Run `dbt build`." if not res else
                      f"{len(bad)} not OK: {', '.join(bad[:4])}. Run `dbt build` and read the red lines."))


# ---------------------------------------------------------------- 7.2 Is the data fresh?

def freshness(ctx) -> Report:
    rep = Report()
    if not _project(rep):
        return rep
    m = _manifest(rep)
    if not m:
        return rep
    src = _source(m, "_loads")
    if not rep.check("The load log `raw._loads` is a dbt source", src is not None,
                     "" if src else "Add `- name: _loads` to the tables of the raw source in `_sources.yml`, then run dbt again"):
        return rep
    cfg = src.get("config") or {}
    field = src.get("loaded_at_field") or cfg.get("loaded_at_field")
    rep.check("dbt knows which column is the load time", field == "loaded_at",
              "loaded_at_field: loaded_at" if field == "loaded_at" else
              ("Add `loaded_at_field: loaded_at` under `- name: _loads`" if not field else
               f"It says `{field}`. The load log's time column is `loaded_at`."))
    fr = src.get("freshness") or cfg.get("freshness") or {}
    warn, err = fr.get("warn_after") or {}, fr.get("error_after") or {}
    both = bool(warn.get("count") and warn.get("period") and err.get("count") and err.get("period"))
    rep.check("Freshness has a warn limit and an error limit", both,
              f"warn after {warn.get('count')} {warn.get('period')}(s), error after {err.get('count')} {err.get('period')}(s)" if both else
              "Add `freshness:` with both `warn_after` and `error_after` (see step 1)")
    s = _json(TARGET / "sources.json")
    res = next((x for x in (s or {}).get("results", []) if str(x.get("unique_id", "")).endswith("._loads")), None)
    if not rep.check("You ran `dbt source freshness`", res is not None,
                     "" if res else "In the dbt folder, run `dbt source freshness`. It writes dbt/target/sources.json."):
        return rep
    status = str(res.get("status", "")).lower()
    age = res.get("max_loaded_at_time_ago_in_s")
    when = f"the last load was {_ago(age)} ago" if isinstance(age, (int, float)) else ""
    rep.check("The data is fresh: PASS (or WARN)", status in ("pass", "warn"),
              f"{status.upper()}: {when}" if status in ("pass", "warn") else
              (f"ERROR: {when}. Run your pipeline (`python pipelines/ingest_bets.py --incremental`), then `dbt source freshness` again."
               if status == "error" else
               f"dbt couldn't check it ({status or 'no status'}). {str(res.get('message') or '')[:160]}"))
    return rep


# ---------------------------------------------------------------- 7.3 Where did the bets go?

VOLUME_REF = """
WITH daily AS (
    SELECT placed_at::date AS d, count(*) AS bets FROM bets GROUP BY 1
),
w AS (
    SELECT d, bets,
           avg(bets) OVER (ORDER BY d RANGE BETWEEN INTERVAL '7 days' PRECEDING AND INTERVAL '1 day' PRECEDING) AS prev
    FROM daily
)
SELECT to_char(d, 'YYYY-MM-DD') AS day, bets, round(prev, 2) AS avg_prev_7,
       coalesce(bets < 0.5 * prev, false) AS is_drop
FROM w
WHERE d > (SELECT max(d) FROM daily) - 30
ORDER BY d
"""


def volume(ctx) -> Report:
    return sqlgrade.grade_warehouse("sql/7.3_volume.sql", VOLUME_REF, ["day", "bets", "avg_prev_7", "is_drop"],
                                    ordered=True, key="day")


# ---------------------------------------------------------------- 7.4 Warn or stop?

def _audit_rows(con, test_name: str) -> int | None:
    got = con.execute("SELECT table_schema FROM information_schema.tables "
                      "WHERE table_schema LIKE '%dbt_test__audit' AND table_name = ?", [test_name]).fetchall()
    if not got:
        return None
    return con.execute(f'SELECT count(*) FROM "{got[0][0]}"."{test_name}"').fetchall()[0][0]


def severity(ctx) -> Report:
    rep = Report()
    if not _project(rep):
        return rep
    m = _manifest(rep)
    if not m:
        return rep
    tests = _tests(m)
    stored = [t for t in tests if (t.get("config") or {}).get("store_failures")]
    every = bool(tests) and len(stored) == len(tests)
    rep.check("Every test saves its failing rows (`store_failures`)", every,
              f"all {len(tests)} tests" if every else
              f"{len(stored)} of {len(tests)} tests. In dbt_project.yml, add `data_tests:` with `+store_failures: true` under it.")
    warn = [t for t in tests if _singular(t) and _severity(t) == "warn"]
    if not rep.check("A singular test that only warns", bool(warn),
                     ", ".join(t["name"] for t in warn) if warn else
                     "Create dbt/tests/suspicious_payouts.sql with `{{ config(severity='warn') }}` at the top"):
        return rep
    r = _results(rep)
    if not r:
        return rep
    _build_ok(rep, r)
    res = _by_id(r)
    fired = [t for t in warn if (res.get(t["unique_id"]) or {}).get("status") == "warn"]
    if not rep.check("Your warn test found the jackpots, and the build went on", bool(fired),
                     f"{fired[0]['name']}: WARN {res[fired[0]['unique_id']].get('failures')}" if fired else
                     "It found nothing. Run `python -m datashift.tools.app_activity --jackpots`, then your incremental load, then `dbt build`."):
        return rep
    con = _wh(rep)
    if con:
        name = fired[0]["name"]
        with con:
            n = _audit_rows(con, name)
        rep.check("The rows it found are saved in the warehouse", bool(n),
                  f"main_dbt_test__audit.{name}: {n} rows" if n else
                  "No saved rows yet. Turn on store_failures (step 1), then `dbt build` again.")
    return rep


# ---------------------------------------------------------------- 7.B Incident: settled before it started

def _count(con, rel: str, where: str = "") -> int:
    return con.execute(f"SELECT count(*) FROM {rel}" + (f" WHERE {where}" if where else "")).fetchall()[0][0]


def incident_stopped(ctx) -> Report:
    """Step 1: the clock bug is in the warehouse, a test on stg_bets failed, and dbt skipped fct_bets."""
    rep = Report()
    rep.extra["no_harm"] = True   # this step teaches; it never costs trust
    if not _project(rep):
        return rep
    con = _wh(rep)
    if not con:
        return rep
    with con:
        n = _count(con, "raw.bets", INVALID)
    if not rep.check("The bad settlements reached your warehouse", n > 0,
                     f"{n} bets settled before they were placed" if n else
                     "Run `python -m datashift.tools.app_activity --clock-bug`, then `python pipelines/ingest_bets.py --incremental`"):
        return rep
    m = _manifest(rep)
    r = _results(rep) if m else None
    if not (m and r):
        return rep
    res = _by_id(r)
    failed = [t for t in _tests(m) if _depends_on(t, "stg_bets") and (res.get(t["unique_id"]) or {}).get("status") == "fail"]
    rep.check("A test on stg_bets failed in the last `dbt build`", bool(failed),
              f"{failed[0]['name']}: FAIL {res[failed[0]['unique_id']].get('failures')}" if failed else
              "Write dbt/tests/settled_after_placed.sql on `ref('stg_bets')` (severity error), then `dbt build`")
    fct = _nodes(m, "model").get("fct_bets")
    status = (res.get(fct["unique_id"]) or {}).get("status") if fct else None
    rep.check("…so dbt skipped fct_bets, which kept its correct numbers", status == "skipped",
              "SKIP fct_bets" if status == "skipped" else
              ("There's no model fct_bets" if not fct else
               f"fct_bets was {status or 'not run'}. The failing test must be on stg_bets, with severity error, and you must run `dbt build` (not `dbt run`)."))
    if rep.passed:
        rep.extra["mark"] = {"invalid": n}
    return rep


def incident_quarantined(ctx) -> Report:
    """Step 2: bad bets in bets_quarantine, none in fct_bets, nothing lost, and a warning that keeps it visible."""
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
    models = _nodes(m, "model")
    rep.check("A model `bets_quarantine`", "bets_quarantine" in models,
              "" if "bets_quarantine" in models else "Create dbt/models/marts/bets_quarantine.sql, then `dbt build`")
    r = _results(rep)
    if not r:
        return rep
    _build_ok(rep, r)
    res = _by_id(r)
    watch = [t for t in _tests(m) if _depends_on(t, "bets_quarantine") and _severity(t) == "warn"]
    fired = [t for t in watch if (res.get(t["unique_id"]) or {}).get("status") == "warn"]
    rep.check("A warn test keeps the quarantine visible", bool(fired),
              f"{fired[0]['name']}: WARN {res[fired[0]['unique_id']].get('failures')}" if fired else
              ("It didn't warn in the last build. Is the quarantine empty?" if watch else
               "Create dbt/tests/quarantine_is_empty.sql with severity warn, selecting from `ref('bets_quarantine')`"))
    con = _wh(rep)
    if not con:
        return rep
    try:
        with con:
            bad = _count(con, "raw.bets", INVALID)
            rels = {name: _relation(con, name) for name in ("bets_quarantine", "fct_bets", "stg_bets")}
            missing = [k for k, v in rels.items() if not v]
            if missing:
                rep.fail("dbt built the models in the warehouse", f"Not found: {', '.join(missing)}. Run `dbt build`.")
                return rep
            nq = _count(con, rels["bets_quarantine"])
            nq_bad = _count(con, rels["bets_quarantine"], INVALID)
            nf = _count(con, rels["fct_bets"])
            nf_bad = _count(con, rels["fct_bets"], INVALID)
            ns = _count(con, rels["stg_bets"])
    except Exception as exc:  # noqa: BLE001 - e.g. fct_bets without placed_at/settled_at
        rep.fail("Read the models", f"{exc.__class__.__name__}: {str(exc).splitlines()[0]}")
        return rep
    rep.check("Every bad bet is in the quarantine, and only those", nq_bad == bad and nq == bad,
              f"{nq} bets" if nq_bad == bad and nq == bad else
              f"The quarantine has {nq} bets, {nq_bad} of them bad. The warehouse has {bad} bad bets.")
    rep.check("fct_bets has no bet settled before it was placed", nf_bad == 0,
              "clean" if nf_bad == 0 else f"{nf_bad} bad bets are still in fct_bets")
    rep.check("Nothing was lost: fct_bets + quarantine = stg_bets", nf + nq == ns,
              f"{nf:,} + {nq:,} = {ns:,}" if nf + nq == ns else
              f"{nf:,} + {nq:,} = {nf + nq:,}, but stg_bets has {ns:,}. Does your filter drop open bets (empty settled_at)?")
    return rep
