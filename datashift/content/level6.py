from ..checks import level6 as checks
from ._md import md

LEVEL = {
    "id": 6,
    "name": "Automation with Airflow",
    "topic": "Orchestration, DAGs, schedules, retries, alerts, re-runs",
    "book": "Fundamentals of Data Engineering, Ch. 2 and 3",
    "stage": "Playline grows: 180 people · 500,000 players",
    "blurb": "Your pipeline works, but only when you run it. Hand it to Airflow: a schedule, the right order, automatic retries, and an alert when something breaks at 3 am.",
    "missions": [
        # ------------------------------------------------------------------ 6.1
        {
            "id": "6.1",
            "type": "lore",
            "title": "Orchestration",
            "skill": "Reliability",
            "xp": 40,
            "coffee": 2,
            "story": [
                ("system", "Monday, 08:55 · #data-team"),
                ("maya", "Quick question: why is the warehouse from Friday? 🙂"),
                ("lena", "Because the pipeline runs when one of us remembers to run it. That ends today. Meet **Airflow**: it runs our tasks on a schedule, in the right order, and tells us when they fail."),
            ],
            "body": md("""
                ## What an orchestrator does

                Your pipeline is several steps: load bets, load players and games, build dbt models, reconcile. An **orchestrator** runs them for you:

                - on a **schedule** (every hour, every night at 03:00);
                - in the right **order** (dbt only after both loads have finished);
                - with **retries** when a step fails for a moment (the database restarts, the network hiccups);
                - with **logs** for every attempt, and **alerts** when a step fails for good.

                **Apache Airflow** is the most widely used orchestrator. Dagster and Prefect are popular alternatives with the same ideas.

                ## Airflow's words

                - **DAG** (directed acyclic graph): a pipeline, written as a Python file. "Directed" means each arrow goes one way. "Acyclic" means no loops.
                - **Task**: one step, created by an **operator**. `BashOperator` runs a shell command. `PythonOperator` (or `@task`) runs a Python function.
                - **Dependencies**: `a >> b` means "b runs after a has succeeded". `[a, b] >> c` means "c waits for both".
                - **DAG run**: one execution of the whole DAG, with a **run id** like `scheduled__2026-12-18T10:00:00+00:00` or `manual__…`.
                - **Logical date** (and **data interval**): the period a scheduled run is *about*. An hourly run that starts at 11:00 processes 10:00–11:00. Use `{{ ds }}`, `{{ data_interval_start }}` and `{{ run_id }}` in commands to tell each run which data is its own.
                - **Catchup**: when a DAG starts, Airflow can create runs for every past interval since `start_date`. `catchup=False` skips them. A **backfill** creates them on purpose, for a chosen period.
                - **Scheduler, executor, API server**: the scheduler decides what should run, the executor runs it, and the web UI (served by the API server) shows it all.

                ## Tasks must be safe to repeat

                Airflow retries tasks, and people re-run failed runs. So every task must be **idempotent**: running it twice gives the same result. You already built that in Levels 2 and 3: overwriting partitions, upserts, watermarks taken from the data. That's why orchestration comes *after* those levels.

                ## Retries and alerts

                - `retries` and `retry_delay` handle **temporary** failures: a busy database, a network timeout.
                - **Permanent** failures (a bug, bad data) will fail on every attempt. They need a human, so the last failure should send an **alert**: `on_failure_callback` runs your function when a task fails for good.
                - After you fix the cause, you **clear** the failed task in the UI. Airflow runs it again **in the same DAG run**, so it processes the same period it was meant to.
            """),
            "quiz": [
                {"id": "q1", "q": "`[ingest_bets, ingest_dims] >> dbt_build >> reconcile`. When does dbt_build start?",
                 "options": ["Immediately", "When either load has finished", "When both loads have succeeded", "After reconcile"],
                 "answer": 2,
                 "explain": "A task starts when all the tasks pointing to it have succeeded (that's the default trigger rule, all_success).",
                 "nudge": "The list points to dbt_build. What does it wait for?"},
                {"id": "q2", "q": "A DAG with `start_date` 1 January and an hourly schedule is switched on in December, with catchup on. What happens?",
                 "options": ["One run starts", "Airflow creates a run for every past hour since 1 January: thousands of runs", "Nothing until next year", "It fails"],
                 "answer": 1,
                 "explain": "Catchup fills every interval since start_date. Usually you want catchup=False, and backfills only when you choose.",
                 "nudge": "How many hours are there between January and December?"},
                {"id": "q3", "q": "The database restarts for 30 seconds every night, and the load fails at that moment. What's the right fix?",
                 "options": ["Remove the task", "Retries with a short delay: it's a temporary failure", "Run it by hand every morning", "An alert to the CEO"],
                 "answer": 1,
                 "explain": "Retries are for temporary problems. A minute later the database is back, and the second attempt works.",
                 "nudge": "Will the same task work a minute later?"},
                {"id": "q4", "q": "Why must Airflow tasks be idempotent?",
                 "options": ["Airflow requires short code", "Retries and re-runs execute the same task again, and that must not double the data", "It makes the UI faster", "Only for Bash tasks"],
                 "answer": 1,
                 "explain": "Every retry and every cleared task runs again. Idempotent tasks make that safe.",
                 "nudge": "What happens to the data on the second attempt?"},
                {"id": "q5", "q": "A task fails at 03:00 because of a bug. Retries don't help. What should happen next?",
                 "options": ["Retry forever", "The failure callback sends an alert; someone fixes the bug and clears the failed task, so the same run finishes", "Delete the DAG run", "Start a full reload"],
                 "answer": 1,
                 "explain": "Alert, fix the cause, then clear the task: the run continues where it stopped, for the same period.",
                 "nudge": "Who has to act, and how do they finish the run?"},
            ],
            "hints": [],
            "codex": {"title": "Orchestration with Airflow", "text": md("""
                **DAG** = pipeline in Python. **Tasks** from **operators**, ordered with `>>`. **DAG runs** have a **run id** and a **logical date** / **data interval**.

                `catchup=False` unless you want history; **backfills** on purpose. **Retries** for temporary failures, **alerts** (`on_failure_callback`) for permanent ones, then **clear** the failed task to finish the same run. Tasks must be **idempotent**.
            """)},
            "debrief": [("lena", "Let's put Airflow next to our database, in Docker.")],
        },
        # ------------------------------------------------------------------ 6.2
        {
            "id": "6.2",
            "type": "field",
            "title": "Airflow in Docker",
            "skill": "Tools",
            "xp": 90,
            "coffee": 3,
            "story": [
                ("sam", "You're running Airflow? We use it for the app's nightly jobs. Tip: start with `standalone` mode. One container, everything inside, perfect for learning."),
                ("lena", "Good tip. And we'll build our own image, so Airflow has DuckDB, psycopg and dbt inside."),
            ],
            "body": md("""
                Airflow runs on Linux, so on Windows it runs in **Docker**, next to your database. You'll add it to the `docker-compose.yml` you made in task 1.2.

                ## Step 1. An image with your tools

                Airflow's official image doesn't know DuckDB or dbt. Build your own image on top of it. Create the folder `airflow` and in it:

                `airflow/Dockerfile`:

                ```dockerfile
                FROM apache/airflow:3.4.1

                # Your pipeline's libraries, for Airflow's own Python
                RUN pip install --no-cache-dir duckdb pyarrow "psycopg[binary]" python-dotenv

                # dbt gets its own virtual environment: its dependencies clash with Airflow's
                RUN python -m venv /home/airflow/dbt-venv && /home/airflow/dbt-venv/bin/pip install --no-cache-dir dbt-duckdb
                ```

                Also create two empty folders: `airflow/dags` (your DAGs) and `airflow/logs` (Airflow writes its logs here, so you and the game can read them).

                ## Step 2. Add Airflow to docker-compose.yml

                Add this service under `services:`, next to `db` (same indentation as `db:`):

                ```yaml
                  airflow:
                    build: ./airflow
                    command: standalone
                    ports:
                      - "8080:8080"
                    environment:
                      AIRFLOW__CORE__LOAD_EXAMPLES: "false"
                      POSTGRES_HOST: db
                      POSTGRES_PORT: "5432"
                    volumes:
                      - ./airflow/dags:/opt/airflow/dags
                      - ./airflow/logs:/opt/airflow/logs
                      - .:/opt/project
                    depends_on:
                      - db
                ```

                - `command: standalone` runs all of Airflow's parts in one container, with a small built-in database. It's made for learning and development.
                - `POSTGRES_HOST: db`: inside Docker, your database isn't `localhost`, it's the service called `db`. Inside the network it always listens on 5432.
                - `.:/opt/project` puts your whole project folder inside the container, so Airflow can run your scripts and dbt project.

                ## Step 3. Make your scripts work in a container

                Your scripts connect to `host="localhost"`. Inside the container that's wrong. Change every connection (in `generator/`, `pipelines/`) to read the host from the environment, with `localhost` as the default:

                ```python
                host=os.getenv("POSTGRES_HOST", "localhost")
                ```

                Do the same in the DuckDB `ATTACH` string of your ingestion scripts. Now the same code works on your laptop *and* in Airflow. This is a classic step in moving code to production: **configuration comes from the environment, not from the code**.

                ## Step 4. Build and start

                In the VS Code terminal, in the project folder (where `docker-compose.yml` is):

                ```
                docker compose up -d --build
                ```

                The first build takes a few minutes. Then watch Airflow start: `docker compose logs -f airflow` (Ctrl+C to stop watching).

                ## Step 5. Log in

                Open **http://localhost:8080**. The user is `admin`. Standalone mode creates the password and writes it in its log. Find it with this command, in the same terminal:

                ```
                docker compose logs airflow | Select-String "Password for user"
                ```

                *You should see:* Airflow's home page, with no DAGs yet.
            """),
            "objectives": [
                "`airflow/Dockerfile` builds on the official image and adds your libraries, with dbt in its own environment.",
                "An `airflow` service in `docker-compose.yml`, with the DAGs, logs and project folder mounted.",
                "Your scripts read `POSTGRES_HOST` from the environment.",
                "Airflow is running and healthy on http://localhost:8080.",
            ],
            "check": checks.airflow_up,
            "hints": [
                {"cost": 1, "text": "**The container restarts again and again**: read `docker compose logs airflow`. If it mentions memory, give Docker Desktop more (Settings → Resources, at least 4 GB)."},
                {"cost": 1, "text": "**`port is already allocated` for 8080**: another program uses it. Change `\"8080:8080\"` to `\"8081:8080\"`, and open http://localhost:8081 (the game's check looks at 8080, so prefer freeing 8080)."},
                {"cost": 1, "text": "**The YAML is invalid** after adding the service: `airflow:` must have exactly the same indentation as `db:` (two spaces), and everything under it two more."},
            ],
            "codex": {"title": "Airflow in Docker", "text": md("""
                Build a **custom image** `FROM apache/airflow` with your libraries (and dbt in its **own venv**). Run `standalone` for learning. Mount **dags**, **logs** and your **project**.

                In containers, services reach each other by **service name** (`db`), so connection settings come from the **environment**.
            """)},
            "debrief": [("sam", "Welcome to the Airflow club 🎉 Now give it something to do.")],
        },
        # ------------------------------------------------------------------ 6.3
        {
            "id": "6.3",
            "type": "field",
            "title": "The pipeline as a DAG",
            "skill": "Reliability",
            "xp": 110,
            "coffee": 4,
            "story": [
                ("lena", "Four steps: bets, players and games, dbt, reconcile. Today they become one DAG that runs every hour, and nobody has to remember anything."),
            ],
            "body": md("""
                Create `airflow/dags/playline_daily.py`:

                ```python
                from datetime import datetime, timedelta

                from airflow.sdk import DAG
                from airflow.providers.standard.operators.bash import BashOperator

                PROJECT = "/opt/project"
                DBT = "/home/airflow/dbt-venv/bin/dbt"

                with DAG(
                    dag_id="playline_daily",
                    schedule="@hourly",
                    start_date=datetime(2026, 1, 1),
                    catchup=False,
                    default_args={"retries": 2, "retry_delay": timedelta(minutes=1)},
                ) as dag:
                    ingest_bets = BashOperator(
                        task_id="ingest_bets",
                        bash_command="python pipelines/ingest_bets.py --incremental --batch-id '{{ run_id }}'",
                        cwd=PROJECT,
                    )
                    ingest_dims = BashOperator(task_id="ingest_dims", bash_command="python pipelines/ingest_dims.py", cwd=PROJECT)
                    dbt_build = BashOperator(task_id="dbt_build", bash_command=f"{DBT} build --profiles-dir .", cwd=f"{PROJECT}/dbt")
                    reconcile = BashOperator(task_id="reconcile", bash_command="python pipelines/reconcile.py", cwd=PROJECT)

                    [ingest_bets, ingest_dims] >> dbt_build >> reconcile
                ```

                ## Your part

                1. **`--batch-id`**: teach `ingest_bets.py` a new option. When it's given, use it as the batch id in `raw.bets` and `raw._loads`, instead of making your own. Then every load says which Airflow run made it. `{{ run_id }}` is filled in by Airflow before the command runs.
                2. **Wait for the DAG to appear** in the UI (up to a minute), then switch it **on** (the toggle). Airflow immediately starts a run for the latest hour. You can also start one yourself with the **▶** button.
                3. **Watch it** in the *Grid* view: four squares turning green, in order. Click a square, then *Logs*, to read what your script printed.

                Don't open the warehouse in DBeaver while the DAG runs: DuckDB allows one writer at a time.
            """),
            "objectives": [
                "`airflow/dags/playline_daily.py` has four tasks in the right order, an hourly schedule and `catchup=False`.",
                "`ingest_bets.py` accepts `--batch-id` and uses it in the load log.",
                "One DAG run finished all four tasks: the load log has its run id, dbt passed, and the reconciliation says ok.",
            ],
            "check": checks.dag_ran,
            "hints": [
                {"cost": 1, "text": "**The DAG doesn't appear**: look for *DAG Import Errors* at the top of the UI page. A typo in the file shows up there, with the line number."},
                {"cost": 1, "text": "**`ingest_bets` fails with *connection refused*:** the script still connects to `localhost`. In the container, the database is `db`: read `POSTGRES_HOST` from the environment (task 6.2, step 3)."},
                {"cost": 1, "text": "**Adding `--batch-id` with argparse**: `parser.add_argument(\"--batch-id\")`, then `batch = args.batch_id or f\"b{int(time.time())}\"`."},
            ],
            "codex": {"title": "A pipeline DAG", "text": md("""
                One task per step, `BashOperator` with `cwd`, dependencies with `>>`. Pass **templated** values like `{{ run_id }}` so every output can be traced back to the run that produced it.
            """)},
            "debrief": [("maya", "The warehouse is never more than an hour old now. I didn't even have to ask. ❤️")],
        },
        # ------------------------------------------------------------------ 6.4
        {
            "id": "6.4",
            "type": "field",
            "title": "When the database blinks",
            "skill": "Reliability",
            "xp": 80,
            "coffee": 3,
            "story": [
                ("sam", "Heads up: we restart the app's database every night for updates. It's down for about 30 seconds."),
                ("lena", "If our DAG runs in those 30 seconds, it fails. Unless it tries again. Let's prove our retries work."),
            ],
            "body": md("""
                Your DAG has `retries: 2` and `retry_delay: 1 minute`. Let's watch them work.

                ## Steps

                1. Stop the database: `docker compose stop db`
                2. Trigger the DAG (▶). `ingest_bets` fails, and turns **orange** (*up for retry*).
                3. Within a minute, start the database again: `docker compose start db`
                4. Watch the second attempt succeed, and the rest of the run turn green.
                5. Click `ingest_bets` → *Logs*. You'll see two attempts: the failure, and the success.

                That's a **temporary failure**, handled without waking anyone up.
            """),
            "objectives": [
                "Retries are set: at least 2, with a delay.",
                "A run needed a second attempt for a task, and still finished.",
            ],
            "check": checks.retried,
            "hints": [
                {"cost": 1, "text": "**All attempts failed**: you started the database too late. Start it, then trigger a new run and try again, with the database stopped for less than a minute."},
            ],
            "codex": {"title": "Retries", "text": md("""
                **Retries** with a **delay** absorb temporary failures (restarts, timeouts, rate limits). Each attempt has its own log. Only idempotent tasks can be retried safely.
            """)},
            "debrief": [("sam", "Our 03:00 restart will never bother you again 😄")],
        },
        # ------------------------------------------------------------------ 6.5
        {
            "id": "6.5",
            "type": "puzzle",
            "title": "Schedules and runs",
            "skill": "Reliability",
            "xp": 50,
            "coffee": 2,
            "story": [
                ("lena", "Schedules look simple until the first time zone, the first missed weekend and the first re-run. Let's practise."),
            ],
            "body": "Click a card, then click where it belongs. Submit when every card is placed. Wrong cards go back to the pile.",
            "puzzle": [
                {"title": "Which schedule?",
                 "categories": ["@hourly", "0 3 * * *", "*/15 * * * *", "0 6 * * 1"],
                 "items": [
                     {"id": "a", "text": "Keep the warehouse at most an hour old", "answer": "@hourly",
                      "explain": "At minute 0 of every hour."},
                     {"id": "b", "text": "A heavy nightly rebuild, when nobody uses the warehouse", "answer": "0 3 * * *",
                      "explain": "Minute 0, hour 3, every day: 03:00."},
                     {"id": "c", "text": "Check the partner feed's inbox four times an hour", "answer": "*/15 * * * *",
                      "explain": "Every 15 minutes."},
                     {"id": "d", "text": "Send the weekly board report on Monday morning", "answer": "0 6 * * 1",
                      "explain": "06:00 on day-of-week 1, Monday."},
                 ]},
                {"title": "What do you need?",
                 "categories": ["Retries", "Alert", "Clear the task", "Backfill"],
                 "items": [
                     {"id": "e", "text": "The database restarts for 30 seconds during a load", "answer": "Retries",
                      "explain": "A temporary problem: try again a minute later."},
                     {"id": "f", "text": "A task fails on every attempt at 03:00 because of a bug", "answer": "Alert",
                      "explain": "Retries can't fix bugs. Wake a human (gently)."},
                     {"id": "g", "text": "The bug is fixed. Yesterday 03:00's run must finish, for its own period", "answer": "Clear the task",
                      "explain": "Clearing re-runs the failed task inside the same DAG run, for the same interval."},
                     {"id": "h", "text": "A new DAG needs results for every day of last month", "answer": "Backfill",
                      "explain": "A backfill creates runs for past intervals, on purpose."},
                     {"id": "i", "text": "The partner's API answers \"too many requests, try later\"", "answer": "Retries",
                      "explain": "Rate limits are temporary. Retry with a delay."},
                 ]},
            ],
            "hints": [
                {"cost": 1, "text": "Cron has five fields: minute, hour, day of month, month, day of week. `*` means every. `*/15` means every 15th."},
            ],
            "codex": {"title": "Cron and run management", "text": md("""
                Cron: `minute hour day month weekday`. `@hourly`, `@daily` are shortcuts.

                Temporary failure → **retries**. Permanent failure → **alert**, fix, **clear** the task. Past periods → **backfill**.
            """)},
            "debrief": [("lena", "Perfect. Now, let me tell you about last weekend…")],
        },
        # ------------------------------------------------------------------ 6.B
        {
            "id": "6.B",
            "type": "boss",
            "title": "Incident: the failure nobody saw",
            "skill": "Reliability",
            "xp": 260,
            "coffee": 6,
            "story": [
                ("system", "Monday, 09:10 · #incidents"),
                ("maya", "🔴 The warehouse stopped on Saturday at 02:00. Nobody noticed until I opened my report this morning."),
                ("lena", "The DAG failed, retried twice, gave up… and told nobody. Airflow knew. We didn't. Every failure that needs a human must reach a human."),
            ],
            "body": md("""
                Retries handle temporary failures. A failure that survives every retry needs a person, and the person needs to *know*. In a real team this would be a Slack or email message. Here, your alert goes to a file the whole team watches: `data/state/alerts.jsonl`.

                Add this to your DAG file, and `"on_failure_callback": alert` to `default_args`:

                ```python
                import json
                import os


                def alert(context):
                    # Called by Airflow when a task fails for good (after its last retry).
                    ti = context["ti"]
                    os.makedirs("/opt/project/data/state", exist_ok=True)
                    with open("/opt/project/data/state/alerts.jsonl", "a") as f:
                        f.write(json.dumps({"dag_id": ti.dag_id, "task_id": ti.task_id,
                                            "run_id": ti.run_id, "try_number": ti.try_number}) + "\\n")
                ```

                **Team trust: 3 points.** A failed check in step 2, or a wrong answer in the review, costs one point.
            """),
            "phases": [
                {"title": "Make the failure loud",
                 "text": "Add the callback. Then reproduce Saturday: stop the database (`docker compose stop db`), trigger the DAG, and **leave the database stopped** until `ingest_bets` has failed all its attempts (about 3 minutes). Your alert should appear in `data/state/alerts.jsonl`.",
                 "check": checks.incident_alert, "costs_heart": False},
                {"title": "Fix it, and finish the same run",
                 "text": "Start the database (`docker compose start db`). In the Airflow UI, open the failed run, click `ingest_bets`, and **Clear** it (with its downstream tasks). Airflow runs it again **in the same DAG run**. When everything is green, the load log has that run's id, and the reconciliation says ok.",
                 "check": checks.incident_recovered, "costs_heart": True},
                {"title": "Post-incident review", "quiz": True,
                 "text": "The warehouse is fresh, and next time someone will know within minutes. Time for the review."},
            ],
            "quiz": [
                {"id": "r1", "q": "Why didn't the retries save Saturday's run?",
                 "options": ["Retries were switched off", "The database was down for longer than all the attempts together: retries only help with short failures", "Airflow was down", "The DAG had no schedule"],
                 "answer": 1,
                 "explain": "Retries are for blinks, not outages. Longer problems need a human, so they need an alert.",
                 "nudge": "How long are 2 retries with a 1-minute delay?"},
                {"id": "r2", "q": "Why clear the failed task instead of triggering a new run?",
                 "options": ["New runs are slower", "Clearing finishes the same run, for the same data interval, with the same run id, so the history stays correct", "Airflow forbids new runs", "It's the same thing"],
                 "answer": 1,
                 "explain": "Each run is responsible for its own period. Clearing lets it finish its own job.",
                 "nudge": "Which run was responsible for Saturday 02:00?"},
                {"id": "r3", "q": "Which makes this re-run safe?",
                 "options": ["Running it at night", "Idempotent tasks: upserts, watermarks from the data, and overwriting instead of appending", "A bigger warehouse", "Deleting the logs"],
                 "answer": 1,
                 "explain": "Everything you built in Levels 2 and 3 is what makes re-runs boring. And boring is good.",
                 "nudge": "What would happen with plain INSERTs?"},
            ],
            "hints": [
                {"cost": 1, "text": "**No alert appears**: the callback only runs after the *last* attempt. Wait until the task square is red, not orange. Also check *DAG Import Errors*: a typo in the callback breaks the whole file."},
                {"cost": 1, "text": "**Clearing**: in the Grid view, click the red `ingest_bets` square → **Clear task**, and tick *Downstream* so dbt_build and reconcile run again too."},
            ],
            "codex": {"title": "Alerts and clearing", "text": md("""
                `on_failure_callback` runs after the **last** failed attempt: send the alert there (Slack, email, a ticket).

                After fixing the cause, **clear** the failed task (and downstream) so the **same run** finishes its own interval. Idempotent tasks make this safe.
            """)},
            "debrief": [
                ("maya", "The alert came within three minutes, and the gap was filled before I even opened my report. That's the team I wanted."),
                ("lena", "Level 6 done 🎉 Playline's data now runs itself, and calls for help when it can't. Next: data quality at scale, before we launch internationally."),
            ],
            "reward_title": "Pipeline Pilot",
        },
    ],
}
