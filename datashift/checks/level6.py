"""Level 6 checks: Automation with Airflow (in Docker, from the player's docker-compose.yml).

Evidence, all read-only:
- the DAG file (parsed, never executed);
- Airflow's health endpoint on http://localhost:8080;
- Airflow's task logs, which the compose file writes to airflow/logs/ in the project:
  airflow/logs/dag_id=<dag>/run_id=<run>/task_id=<task>/attempt=<n>.log
  (on a Windows disk, the colons in run ids may show up as U+F03A; they're mapped back to ':');
- the warehouse load log, whose batch_id is the Airflow run id ({{ run_id }}) when Airflow ran the load;
- data/state/alerts.jsonl, written by the DAG's failure callback.
"""
from __future__ import annotations

import ast
import datetime as dt
import json
import re
import urllib.request

from ..paths import ROOT
from .base import Report, port_open
from .level3 import _loads, _wh
from .level5 import FINE

DAG_ID = "playline_daily"
DAG_FILE = ROOT / "airflow" / "dags" / f"{DAG_ID}.py"
LOGS = ROOT / "airflow" / "logs"
ALERTS = ROOT / "data" / "state" / "alerts.jsonl"
TASKS = ("ingest_bets", "ingest_dims", "dbt_build", "reconcile")
RUN_PREFIXES = ("manual__", "scheduled__", "backfill__", "asset_triggered__", "dataset_triggered__")


def _unmangle(name: str) -> str:
    """Linux file names with ':' on a Windows disk come back with a private-use character instead."""
    return name.replace("", ":")


# ---------------------------------------------------------------- the DAG file

def dag_source() -> str | None:
    return DAG_FILE.read_text(encoding="utf-8", errors="replace") if DAG_FILE.exists() else None


def _dag_facts(src: str) -> dict:
    tree = ast.parse(src)
    task_ids = set(re.findall(r"task_id\s*=\s*[\"']([\w.-]+)[\"']", src))
    for node in ast.walk(tree):  # @task-decorated functions are tasks named after the function
        if isinstance(node, ast.FunctionDef) and any(
                (isinstance(d, ast.Name) and d.id == "task") or (isinstance(d, ast.Attribute) and d.attr == "bash")
                or (isinstance(d, ast.Call) and getattr(getattr(d, "func", None), "id", "") == "task")
                or (isinstance(d, ast.Call) and getattr(getattr(d, "func", None), "attr", "") in ("bash", "task"))
                for d in node.decorator_list):
            task_ids.add(node.name)
    retries = [int(x) for x in re.findall(r"[\"']?retries[\"']?\s*[:=]\s*(\d+)", src)]
    return {
        "dag_id": DAG_ID in src,
        "schedule": (re.search(r"schedule\s*=\s*([^,\n)]+)", src) or [None, None])[1],
        "catchup_off": bool(re.search(r"catchup\s*=\s*False", src)),
        "retries": max(retries) if retries else 0,
        "retry_delay": "retry_delay" in src,
        "tasks": task_ids,
        "deps": ">>" in src or "<<" in src or "set_downstream" in src or "chain(" in src,
        "run_id": bool(re.search(r"\{\{\s*run_id\s*\}\}|\{\{\s*dag_run\.run_id\s*\}\}", src)),
        "callback": "on_failure_callback" in src,
    }


def _check_dag(rep: Report, need_retries: bool = False, need_callback: bool = False) -> dict | None:
    src = dag_source()
    if not rep.check(f"DAG file `airflow/dags/{DAG_ID}.py`", src is not None, "" if src else "Create it (see the task)"):
        return None
    try:
        f = _dag_facts(src)
    except SyntaxError as exc:
        rep.fail("The DAG file is valid Python", f"Line {exc.lineno}: {exc.msg}")
        return None
    rep.check(f"It defines the DAG `{DAG_ID}`", f["dag_id"], "" if f["dag_id"] else f"Use dag_id=\"{DAG_ID}\"")
    rep.check("It has a schedule, and catchup is off", bool(f["schedule"]) and f["catchup_off"],
              f"schedule={f['schedule'].strip()}" if f["schedule"] and f["catchup_off"] else
              ("Add schedule=\"@hourly\" (or a cron string)" if not f["schedule"] else "Add catchup=False, so Airflow doesn't start runs for every past hour"))
    missing = [t for t in TASKS if t not in f["tasks"]]
    rep.check("Tasks ingest_bets, ingest_dims, dbt_build and reconcile", not missing,
              "" if not missing else f"Missing task_ids: {', '.join(missing)}")
    rep.check("Dependencies between the tasks", f["deps"], "" if f["deps"] else "Connect them: ingest_bets >> ingest_dims >> dbt_build >> reconcile")
    rep.check("The run id goes to your load script (`{{ run_id }}`)", f["run_id"],
              "" if f["run_id"] else "Pass --batch-id '{{ run_id }}' to ingest_bets.py, so each load is tied to its Airflow run")
    if need_retries:
        ok = f["retries"] >= 2 and f["retry_delay"]
        rep.check("Retries: at least 2, with a retry_delay", ok, f"retries={f['retries']}" if ok else
                  "In default_args: \"retries\": 2, \"retry_delay\": timedelta(minutes=1)")
    if need_callback:
        rep.check("A failure callback (`on_failure_callback`)", f["callback"],
                  "" if f["callback"] else "Add \"on_failure_callback\": alert to default_args (see the task)")
    return f


# ---------------------------------------------------------------- Airflow itself

def _health() -> dict | None:
    for path in ("/api/v2/monitor/health", "/health", "/api/v1/health"):
        try:
            with urllib.request.urlopen("http://localhost:8080" + path, timeout=4) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:  # noqa: BLE001 - try the next path, then give up
            continue
    return None


def _status(h: dict, part: str) -> str:
    return str((h.get(part) or {}).get("status", "missing")).lower()


# ---------------------------------------------------------------- Airflow's task logs

def runs() -> dict[str, dict[str, int]]:
    """run_id -> {task_id: highest attempt number} for the DAG, from airflow/logs/."""
    base = LOGS / f"dag_id={DAG_ID}"
    out: dict[str, dict[str, int]] = {}
    if not base.is_dir():
        return out
    for run_dir in base.iterdir():
        if not run_dir.is_dir() or not run_dir.name.startswith("run_id="):
            continue
        rid = _unmangle(run_dir.name.split("=", 1)[1])
        tasks: dict[str, int] = {}
        for task_dir in run_dir.iterdir():
            if task_dir.is_dir() and task_dir.name.startswith("task_id="):
                attempts = [int(m.group(1)) for p in task_dir.rglob("attempt=*.log")
                            if (m := re.match(r"attempt=(\d+)\.log$", p.name))]
                if attempts:
                    tasks[task_dir.name.split("=", 1)[1]] = max(attempts)
        out[rid] = tasks
    return out


def _airflow_loads(rep: Report) -> list[dict] | None:
    con = _wh(rep)
    if not con:
        return None
    with con:
        loads = _loads(con)
    return [l for l in loads if str(l["batch_id"]).startswith(RUN_PREFIXES)]


def _utc(t):
    if t is None:
        return None
    if isinstance(t, str):
        t = dt.datetime.fromisoformat(t.replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


# ---------------------------------------------------------------- 6.2 Airflow in Docker

def airflow_up(ctx) -> Report:
    rep = Report()
    compose = next((ROOT / n for n in ("docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml") if (ROOT / n).exists()), None)
    text = compose.read_text(encoding="utf-8", errors="replace") if compose else ""
    rep.check("An `airflow` service in docker-compose.yml", bool(re.search(r"^\s{2}airflow:\s*$", text, re.M)),
              "" if re.search(r"^\s{2}airflow:\s*$", text, re.M) else "Add the airflow service from the task, under services:")
    dockerfile = ROOT / "airflow" / "Dockerfile"
    rep.check("`airflow/Dockerfile` builds on the official Airflow image", dockerfile.exists() and "apache/airflow" in dockerfile.read_text(errors="replace"),
              "" if dockerfile.exists() else "Create airflow/Dockerfile (see the task)")
    mounts = all(m in text for m in ("/opt/airflow/dags", "/opt/airflow/logs", "/opt/project"))
    rep.check("The DAGs, logs and the project folder are mounted", mounts,
              "" if mounts else "The volumes must map ./airflow/dags, ./airflow/logs and . (the project) into the container")
    if not rep.check("Something answers on port 8080", port_open("localhost", 8080),
                     "" if port_open("localhost", 8080) else "Run `docker compose up -d --build`, and give Airflow a minute to start"):
        rep.extra["no_harm"] = True
        return rep
    h = _health()
    if not rep.check("Airflow's health endpoint answers", h is not None,
                     "" if h else "Port 8080 answers, but not like Airflow. Is something else using it?"):
        return rep
    db, sch = _status(h, "metadatabase"), _status(h, "scheduler")
    rep.check("The metadata database and the scheduler are healthy", db == "healthy" and sch == "healthy",
              f"metadatabase: {db}, scheduler: {sch}" + ("" if db == sch == "healthy" else ". Read `docker compose logs airflow`."))
    return rep


# ---------------------------------------------------------------- 6.3 The pipeline as a DAG

def dag_ran(ctx) -> Report:
    rep = Report()
    f = _check_dag(rep)
    if f is None:
        return rep
    all_runs = runs()
    complete = {rid: t for rid, t in all_runs.items() if set(TASKS) <= set(t)}
    if not rep.check("Airflow ran all four tasks in one DAG run", bool(complete),
                     f"{len(complete)} complete run{'s' if len(complete) != 1 else ''} in airflow/logs" if complete else
                     ("No runs in airflow/logs yet. Trigger the DAG in the Airflow UI (the ▶ button)." if not all_runs else
                      f"{len(all_runs)} run(s) found, but none has logs for all four tasks yet. Is a task failing or still waiting?")):
        rep.extra["no_harm"] = True
        return rep
    loads = _airflow_loads(rep)
    if loads is None:
        return rep
    tied = [l for l in loads if l["batch_id"] in complete]
    rep.check("Your load log has a load from an Airflow run (batch_id = run id)", bool(tied),
              f"batch {tied[-1]['batch_id']}" if tied else
              "raw._loads has no batch_id like 'manual__…'. Pass --batch-id '{{ run_id }}' and use it as the batch id.")
    if tied:
        loaded = _utc(tied[-1]["loaded_at"])
        rr = ROOT / "dbt" / "target" / "airflow" / "run_results.json"   # the folder that the guide gives to Airflow's dbt
        if not rr.exists():
            rr = ROOT / "dbt" / "target" / "run_results.json"   # without --target-path, it shares the player's folder
        try:
            res = json.loads(rr.read_text(encoding="utf-8"))
            gen = _utc(res["metadata"]["generated_at"])
            ok = gen >= loaded - dt.timedelta(seconds=5) and all(x.get("status") in FINE for x in res.get("results", []))
        except (OSError, ValueError, KeyError):
            ok, gen = False, None
        rep.check("dbt ran after that load, and passed", ok, "dbt build after the load" if ok else
                  ("No dbt results found" if gen is None else "dbt's last results are older than the load, or something failed"))
        rec = ROOT / "data" / "state" / "reconcile.json"
        fresh = rec.exists() and dt.datetime.fromtimestamp(rec.stat().st_mtime, dt.timezone.utc) >= loaded - dt.timedelta(seconds=5)
        try:
            good = fresh and json.loads(rec.read_text(encoding="utf-8")).get("ok") is True
        except (OSError, ValueError):
            good = False
        rep.check("The reconciliation ran last, and says ok", good, "ok: true" if good else
                  "reconcile.json must be written after the load, and say ok: true")
    return rep


# ---------------------------------------------------------------- 6.4 Retries

def retried(ctx) -> Report:
    rep = Report()
    f = _check_dag(rep, need_retries=True)
    if f is None:
        return rep
    all_runs = runs()
    retried_runs = {rid: t for rid, t in all_runs.items() if any(n >= 2 for n in t.values())}
    if not rep.check("A task needed a second attempt", bool(retried_runs),
                     ", ".join(f"{k} (attempt {v})" for rid, t in list(retried_runs.items())[-1:] for k, v in t.items() if v >= 2)
                     if retried_runs else
                     "No attempt=2 logs yet. Stop the database (docker compose stop db), trigger the DAG, and start it again within a minute."):
        rep.extra["no_harm"] = True
        return rep
    loads = _airflow_loads(rep)
    if loads is None:
        return rep
    saved = [rid for rid in retried_runs if any(l["batch_id"] == rid for l in loads) and set(TASKS) <= set(retried_runs[rid])]
    rep.check("…and the run still finished: the retry saved it", bool(saved),
              f"run {saved[-1]}" if saved else
              "The retried run never loaded. Start the database again before the last retry, or trigger a new run.")
    return rep


# ---------------------------------------------------------------- 6.B Incident: nobody noticed

def _alerts() -> list[dict]:
    if not ALERTS.exists():
        return []
    out = []
    for line in ALERTS.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            a = json.loads(line)
            if isinstance(a, dict):
                out.append(a)
        except ValueError:
            continue
    return out


def incident_alert(ctx) -> Report:
    """Step 1: a run fails for good, and the failure callback writes an alert."""
    rep = Report()
    f = _check_dag(rep, need_retries=True, need_callback=True)
    if f is None:
        return rep
    alerts = [a for a in _alerts() if a.get("dag_id") == DAG_ID and a.get("run_id") and a.get("task_id")]
    if not rep.check("`data/state/alerts.jsonl` has an alert for a failed task", bool(alerts),
                     f"{len(alerts)} alert(s)" if alerts else
                     "No alerts yet. Stop the database, trigger the DAG, and wait until the task has failed all its attempts."):
        rep.extra["no_harm"] = True
        return rep
    a = alerts[-1]
    attempts = runs().get(a["run_id"], {}).get(a["task_id"], 0)
    gave_up = attempts >= f["retries"] + 1
    rep.check("The alert came after the last retry, not the first failure", gave_up,
              f"{a['task_id']}: {attempts} attempts" if gave_up else
              f"{a['task_id']} has {attempts} attempt log(s) for that run. on_failure_callback runs when the task finally fails.")
    if rep.passed:
        rep.extra["mark"] = {"run_id": a["run_id"], "task_id": a["task_id"]}
    return rep


def incident_recovered(ctx) -> Report:
    """Step 2: fix the cause, clear the failed task, and let the same run finish."""
    rep = Report()
    mark = ctx.get("mark")
    if not rep.check("Step 1 is done", bool(mark), "" if mark else "Finish step 1 first"):
        rep.extra["no_harm"] = True
        return rep
    tasks = runs().get(mark["run_id"], {})
    rep.check("The failed run has logs for all four tasks now", set(TASKS) <= set(tasks),
              "all four ran" if set(TASKS) <= set(tasks) else
              "Start the database. Then click the red square in Airflow, the round arrow ↻ at the top right (Clear Task Instance), "
              "and Confirm, so the same run continues")
    loads = _airflow_loads(rep)
    if loads is None:
        return rep
    rep.check("That same run loaded the data (same run id in raw._loads)", any(l["batch_id"] == mark["run_id"] for l in loads),
              mark["run_id"] if any(l["batch_id"] == mark["run_id"] for l in loads) else
              "Clear and re-run the failed run itself, not a new one. The run id must stay the same.")
    rec = ROOT / "data" / "state" / "reconcile.json"
    try:
        ok = json.loads(rec.read_text(encoding="utf-8")).get("ok") is True
    except (OSError, ValueError):
        ok = False
    rep.check("The reconciliation says ok again", ok, "ok: true" if ok else "reconcile.json must say ok: true after the run")
    return rep
