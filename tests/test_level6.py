"""Level 6 checks against the evidence an Airflow run leaves behind: the DAG file, task logs, the load log,
dbt results, the reconciliation report and alerts. Run ids are written the way Linux colons appear on a
Windows disk (U+F03A), so the mapping back to ':' is tested too."""
import datetime as dt
import json
import time
import unittest

import duckdb

from tests import helpers
from datashift.checks import level3, level6
from datashift.content.level6 import LEVEL
from datashift.paths import ROOT

WH = ROOT / "data" / "warehouse.duckdb"
RUN = "manual__2026-12-18T10:00:00.123456+00:00"
RUN2 = "scheduled__2026-12-18T11:00:00+00:00"


def dag_code() -> str:
    """The DAG from task 6.3's text, plus the alert callback from 6.B."""
    body = next(m for m in LEVEL["missions"] if m["id"] == "6.3")["body"]
    code = body.split("```python", 1)[1].split("```", 1)[0]
    return code.replace('"retry_delay": timedelta(minutes=1)}', '"retry_delay": timedelta(minutes=1), "on_failure_callback": alert}') + \
        "\n\ndef alert(context):\n    pass\n"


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

    def finish(self, ok=True):
        (ROOT / "dbt" / "target" / "run_results.json").write_text(json.dumps({
            "metadata": {"generated_at": dt.datetime.now(dt.timezone.utc).isoformat()},
            "results": [{"unique_id": "model.playline.fct_bets", "status": "success"}]}))
        (ROOT / "data" / "state" / "reconcile.json").write_text(json.dumps({"ok": ok}))

    def failed(self, rep):
        return [(c["label"], c["detail"]) for c in rep.items if not c["ok"]]

    def test_dag_file_from_the_task_passes_the_static_checks(self):
        rep = level6.Report()
        f = level6._check_dag(rep, need_retries=True, need_callback=True)
        self.assertTrue(rep.passed, self.failed(rep))
        self.assertEqual(f["retries"], 2)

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
        alerts = ROOT / "data" / "state" / "alerts.jsonl"
        alerts.write_text(json.dumps({"dag_id": "playline_daily", "task_id": "ingest_bets", "run_id": RUN2, "try_number": 3}) + "\n")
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
