"""Level 6 checks against the evidence an Airflow run leaves behind: the DAG file, task logs, the load log,
dbt results, the reconciliation report and alerts. Run ids are written the way Linux colons appear on a
Windows disk (U+F03A), so the mapping back to ':' is tested too."""
import datetime as dt
import json
import shutil
import subprocess
import time
import types
import unittest
from unittest import mock

import duckdb

from tests import helpers
from tests.helpers import blocks
from datashift.checks import level3, level6
from datashift.paths import ROOT

WH = ROOT / "data" / "warehouse.duckdb"
RUN = "manual__2026-12-18T10:00:00.123456+00:00"
RUN2 = "scheduled__2026-12-18T11:00:00+00:00"


def dag_code() -> str:
    """The DAG from task 6.3's guide, with the alert from incident 6.B put where its guide says."""
    dag = next(b for b in blocks("6.3", "python") if "with DAG(" in b)
    alert, setting = blocks("6.B", "python")
    old = '    default_args={"retries": 2, "retry_delay": timedelta(minutes=1)},\n'
    assert old in dag and "on_failure_callback" in setting
    return dag.replace(old, setting).replace("PROJECT = ", alert + "\n\nPROJECT = ", 1)


class Task:
    """Stands in for Airflow's BashOperator: it only remembers its command, and what it waits for."""
    all: dict = {}

    def __init__(self, task_id, bash_command, cwd):
        self.id, self.command, self.cwd, self.waits_for = task_id, bash_command, cwd, set()
        Task.all[task_id] = self

    def __rshift__(self, later):       # a >> b, a >> [b, c]
        for t in later if isinstance(later, list) else [later]:
            t.waits_for.add(self.id)
        return later

    def __rrshift__(self, earlier):    # [a, b] >> c
        self.waits_for |= {t.id for t in earlier}
        return self

    def before(self) -> set:
        """Every task that has finished when this one starts."""
        return self.waits_for.union(*(Task.all[t].before() for t in self.waits_for))


def run_dag_file(code: str) -> tuple[dict, dict]:
    """Execute the DAG file with stand-ins for Airflow. Returns the DAG's settings and its tasks."""
    settings, Task.all = {}, {}

    class DAG:
        def __init__(self, **kw):
            settings.update(kw)

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    fakes = {name: types.ModuleType(name) for name in (
        "airflow", "airflow.sdk", "airflow.providers", "airflow.providers.standard", "airflow.providers.standard.operators",
        "airflow.providers.standard.operators.bash")}
    fakes["airflow.sdk"].DAG = DAG
    fakes["airflow.providers.standard.operators.bash"].BashOperator = Task
    with mock.patch.dict("sys.modules", fakes):
        exec(compile(code, "playline_daily.py", "exec"), {"__name__": "playline_daily"})
    return settings, Task.all


class Level6Test(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("data/state", "airflow/dags", "dbt/target")
        self._saved = level3._db
        level3._db = lambda rep: helpers.FakeConn()
        (ROOT / "airflow" / "dags" / "playline_daily.py").write_text(dag_code(), encoding="utf-8")
        wh = duckdb.connect(str(WH))
        wh.execute("CREATE SCHEMA raw")
        wh.execute("CREATE TABLE raw._loads (batch_id VARCHAR, mode VARCHAR, rows_loaded BIGINT, watermark TIMESTAMPTZ, loaded_at TIMESTAMPTZ)")
        wh.execute("INSERT INTO raw._loads VALUES ('b1', 'full', 100, now(), now() - INTERVAL 1 HOUR)")
        wh.close()

    def tearDown(self):
        level3._db = self._saved

    def log(self, run, task, attempt):
        d = ROOT / "airflow" / "logs" / "dag_id=playline_daily" / ("run_id=" + run.replace(":", "")) / f"task_id={task}"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"attempt={attempt}.log").write_text("log", encoding="utf-8")

    def load(self, run):
        wh = duckdb.connect(str(WH))
        wh.execute(f"INSERT INTO raw._loads VALUES ('{run}', 'incremental', 30, now(), now())")
        wh.close()
        time.sleep(0.05)

    def finish(self, ok=True, target="dbt/target/airflow", dbt="success"):
        (ROOT / target).mkdir(parents=True, exist_ok=True)
        (ROOT / target / "run_results.json").write_text(json.dumps({
            "metadata": {"generated_at": dt.datetime.now(dt.timezone.utc).isoformat()},
            "results": [{"unique_id": "model.playline.fct_bets", "status": dbt}]}))
        (ROOT / "data" / "state" / "reconcile.json").write_text(json.dumps({"ok": ok}))

    def failed(self, rep):
        return [(c["label"], c["detail"]) for c in rep.items if not c["ok"]]

    def test_dag_file_from_the_task_passes_the_static_checks(self):
        rep = level6.Report()
        f = level6._check_dag(rep, need_retries=True, need_callback=True)
        self.assertTrue(rep.passed, self.failed(rep))
        self.assertEqual(f["retries"], 2)

    def test_two_tasks_never_write_to_the_warehouse_at_once(self):
        """DuckDB has one writer. So the four tasks run one by one, and only one run is active at a time."""
        settings, tasks = run_dag_file(dag_code())
        self.assertEqual(set(tasks), set(level6.TASKS))
        order = sorted(tasks.values(), key=lambda t: len(t.before()))
        self.assertEqual([len(t.before()) for t in order], [0, 1, 2, 3])
        self.assertEqual([t.id for t in order], ["ingest_bets", "ingest_dims", "dbt_build", "reconcile"])
        self.assertEqual(settings["max_active_runs"], 1)
        side_by_side = dag_code().replace("ingest_bets >> ingest_dims >>", "[ingest_bets, ingest_dims] >>")
        _, tasks = run_dag_file(side_by_side)   # the test can see the difference
        self.assertNotIn("ingest_bets", tasks["ingest_dims"].before())

    def test_airflows_dbt_has_its_own_folder(self):
        """dbt saves a list of its files in the target folder. With a list from Linux, dbt on Windows can stop:
        KeyError: 'dbt_duckdb://macros…'. So Airflow's dbt must not write into the player's folder."""
        _, tasks = run_dag_file(dag_code())
        self.assertIn(" --target-path target/airflow", tasks["dbt_build"].command)
        for task in level6.TASKS:
            self.log(RUN, task, 1)
        self.load(RUN)
        self.finish(target="dbt/target")                  # a DAG without the option still counts
        self.assertTrue(level6.dag_ran({}).passed)
        self.finish(dbt="error")                          # Airflow's own results count more than the player's
        self.finish(target="dbt/target")
        self.assertEqual([label for label, _ in self.failed(level6.dag_ran({}))], ["dbt ran after that load, and passed"])

    def test_the_alert_function_writes_what_the_guide_shows(self):
        settings, _ = run_dag_file(dag_code().replace("/opt/project", ROOT.as_posix()))
        shown = json.loads(blocks("6.B", phase=1)[2])
        ti = types.SimpleNamespace(**shown)
        for _ in range(2):
            settings["default_args"]["on_failure_callback"]({"ti": ti})
        self.assertEqual(level6._alerts(), [shown, shown])   # one line per alert

    @unittest.skipUnless(shutil.which("docker"), "Docker isn't installed")
    def test_docker_can_read_the_compose_file(self):
        def services(text: str) -> subprocess.CompletedProcess:
            (ROOT / "docker-compose.yml").write_text(text, encoding="utf-8")
            command = next(b for b in blocks("6.2") if "config" in b).split()
            return subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=60)

        (ROOT / ".env").write_text("POSTGRES_USER=x\nPOSTGRES_PASSWORD=test-only\nPOSTGRES_DB=x\n")
        database, airflow = blocks("1.2", "yaml")[0], blocks("6.2", "yaml")[0]
        end = "\nvolumes:\n  db-data:"
        self.assertEqual(database.count(end), 1)
        good = database.replace(end, "\n" + airflow + end)   # where the guide says: above the last two lines
        self.assertEqual(sorted(services(good).stdout.split()), ["airflow", "db"])
        self.assertNotEqual(services(good.replace("  airflow:", " airflow:")).returncode, 0)
        services(good)
        (ROOT / "airflow/Dockerfile").write_text(blocks("6.2", "dockerfile")[0], encoding="utf-8")
        with mock.patch.object(level6, "port_open", lambda *a: False):
            rep = level6.airflow_up({})
        self.assertEqual([l for l, _ in self.failed(rep)], ["Something answers on port 8080"])

    def test_static_checks_catch_missing_pieces(self):
        p = ROOT / "airflow" / "dags" / "playline_daily.py"
        p.write_text(dag_code().replace("catchup=False", "catchup=True").replace("'{{ run_id }}'", "x"))
        labels = {l for l, _ in self.failed(level6.dag_ran({}))}
        self.assertIn("It has a schedule, and catchup is off", labels)
        self.assertIn("The run id goes to your load script (`{{ run_id }}`)", labels)
        p.write_text("with DAG(:")
        self.assertIn("The DAG file is valid Python", {l for l, _ in self.failed(level6.dag_ran({}))})

    def test_a_complete_run(self):
        self.assertTrue(level6.dag_ran({}).extra.get("no_harm"))  # no runs yet
        for t in level6.TASKS:
            self.log(RUN, t, 1)
        self.assertIn(RUN, level6.runs())  # the U+F03A in the folder name is mapped back to ':'
        self.assertFalse(level6.dag_ran({}).passed)  # the load log doesn't have the run yet
        self.load(RUN)
        self.finish()
        rep = level6.dag_ran({})
        self.assertTrue(rep.passed, self.failed(rep))

    def test_retries(self):
        self.assertTrue(level6.retried({}).extra.get("no_harm"))
        for t in level6.TASKS:
            self.log(RUN, t, 1)
        self.log(RUN, "ingest_bets", 2)
        self.assertFalse(level6.retried({}).passed)  # retried, but never loaded
        self.load(RUN)
        rep = level6.retried({})
        self.assertTrue(rep.passed, self.failed(rep))

    def test_incident(self):
        self.assertTrue(level6.incident_alert({}).extra.get("no_harm"))
        for a in (1, 2, 3):
            self.log(RUN2, "ingest_bets", a)
        settings, _ = run_dag_file(dag_code().replace("/opt/project", ROOT.as_posix()))
        settings["default_args"]["on_failure_callback"](
            {"ti": types.SimpleNamespace(dag_id="playline_daily", task_id="ingest_bets", run_id=RUN2, try_number=3)})
        r1 = level6.incident_alert({})
        self.assertTrue(r1.passed, self.failed(r1))
        mark = r1.extra["mark"]
        self.assertFalse(level6.incident_recovered({"mark": mark}).passed)  # not cleared yet
        self.load("manual__2026-12-18T12:00:00+00:00")  # a NEW run is not what we asked for
        for t in level6.TASKS:
            self.log(RUN2, t, 4 if t == "ingest_bets" else 1)
        self.finish()
        self.assertFalse(level6.incident_recovered({"mark": mark}).passed)
        self.load(RUN2)
        rep = level6.incident_recovered({"mark": mark})
        self.assertTrue(rep.passed, self.failed(rep))


if __name__ == "__main__":
    unittest.main()
