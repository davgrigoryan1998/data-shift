from ..checks import level6 as checks
from ._md import md
from .level6_server import SERVER_TASK

ALERT_STEP = md("""
    Add the function and the `on_failure_callback` to your DAG file, and save it. Now you'll live through Saturday again.

    **Check that Airflow can read your file.** Wait a minute. Then click **Dashboard** on the left in Airflow, and reload the page with **F5**. If you see a red *Dag Import Error* in the top row, there's a mistake in your file. Click it, and then click the name of the file, to see the line. If you don't see one, everything is fine.

    **Let a run fail.** In the VS Code terminal, in the project folder:

    ```
    docker compose stop db
    ```

    Then trigger the DAG in the browser, like in task 6.4. This time, **don't start the database**. Airflow tries three times, with a minute in between, so this takes about three minutes. The `ingest_bets` square goes from *Up For Retry* to **Failed**. The three tasks after it never start. Their state is *Upstream Failed*: something before them went wrong.

    **Read the alert.** In the terminal:

    ```
    Get-Content data/state/alerts.jsonl
    ```

    *You should see* one line like this:

    ```
    {"dag_id": "playline_daily", "task_id": "ingest_bets", "run_id": "manual__2026-12-19T09:12:44.512310+00:00", "try_number": 3}
    ```

    It says who failed, in which run, and after how many attempts. No file? The function runs only after the **last** attempt, so wait until the square is red. Then run the checks.
""")

CLEAR_STEP = md("""
    **Fix the cause.** In the VS Code terminal:

    ```
    docker compose start db
    ```

    **Finish the same run.** Don't trigger a new one: Saturday's run still has work to do. In the browser, open `playline_daily` and click the red `ingest_bets` square. Its page opens. Then click the round arrow **↻** at the top right. (Hold the mouse over it: *Press shift+c to clear*.)

    The window **Clear Task Instance** opens, with a list of the tasks that will run again. It must say **Affected Tasks: 4**. If there are fewer, select **Downstream**, which means "and everything after it". Then click **Confirm**.

    *You should see* the squares of the **same column** turn green, one after the other. "Clear" sounds like deleting, but it deletes no data. It makes Airflow forget the result of these tasks, so it runs them again.

    A failed check costs a trust point here, so look before you check. Are all four squares of that run green? Then run the checks.
""")


LEVEL = {
    "id": 6,
    "name": "Automation with Airflow",
    "topic": "Orchestration, DAGs, schedules, retries, alerts, re-runs, Linux on the command line",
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

                Your pipeline has several steps: load the bets, load the players and games, build the dbt models, and compare the result with the app. An **orchestrator** runs them for you. On a **schedule**, in the right **order**, with a second try when something goes wrong, and with a log of everything.

                **Apache Airflow** is the most widely used one. Dagster and Prefect are popular alternatives with the same ideas. Here's one night with it:

                ```lesson
                night
                ```

                **Try it,** in this order:

                1. Start the run while nothing goes wrong. Which task has to wait?
                2. Choose **the database restarts**, without retries. Then do it again with **2 retries**.
                3. Choose **a bug in a dbt model**, with 2 retries. Do they help?
                4. Press the green button that appears. Which tasks run again, and which don't?

                **How to read it:** there are two kinds of failures.

                - Some are **temporary**: a busy database, a network that's away for a moment. `retries` and `retry_delay` take care of them.
                - Others are **permanent**: a bug, or bad data. They fail every time, and need a person. So Airflow sends an **alert** (`on_failure_callback` runs a function of yours). You repair the cause, and then you **clear** the task. Airflow runs it again *in the same run*.

                ## Airflow's words

                - **DAG** (directed acyclic graph): a pipeline, written as a Python file. "Directed" means that every arrow goes one way, and "acyclic" means no circles. You know the word from dbt.
                - **Task**: one box. An **operator** makes it: `BashOperator` runs a command, and `PythonOperator` (or `@task`) runs a Python function.
                - **Dependencies**: `a >> b` means "b runs after a has succeeded", and `[a, b] >> c` means "c waits for both". The picture above is `[ingest_bets, ingest_dims] >> dbt_build >> reconcile`.
                - **DAG run**: the whole DAG, once, with a **run id** like `scheduled__2026-12-18T10:00:00+00:00` or `manual__…`.
                - **Scheduler, executor, API server**: the first decides what should run, the second runs it, and the third shows you everything in the browser.

                ## Which time is it about?

                - **Logical date**: the point in the schedule that a run belongs to. The 11:00 run has the logical date 11:00, even if it starts late, or if you repeat it next week. In commands, use `{{ logical_date }}` or `{{ ds }}` (only the day), and never the current time. Then a repeated run works on the same period as the first time.
                - **Data interval**: the period that a run is about, and a famous trap. In **Airflow 2**, the hourly run that starts at 11:00 is about 10:00–11:00, so its logical date is **10:00**. In **Airflow 3**, a cron schedule gives the run one point in time: **11:00**. You'll meet both versions in companies, so always check.
                - **Catchup**: when you switch on a DAG, should Airflow also make all the runs since `start_date`? `catchup=False` says no. A **backfill** makes them on purpose, for a period that you choose.

                ## Tasks must be safe to repeat

                In the picture, a task ran two or three times. In real life, the first attempt may have written half of its rows before it failed. So every task must be **idempotent**: running it twice gives the same result as running it once. You've already built that in Levels 2 and 3: partitions that are overwritten, upserts, and watermarks that come from the data. That's why orchestration comes *after* those levels.
            """),
            "quiz": [
                {"id": "q1", "q": "`[load_sales, load_stock] >> build_report >> send_email`. When does `build_report` start?",
                 "options": ["Immediately, because it has no time of its own",
                             "As soon as one of the two loads has finished",
                             "When both loads have succeeded",
                             "When both loads have finished, also if one of them failed"],
                 "answer": 2,
                 "explain": "A task starts when all the tasks pointing to it have succeeded (that's the default trigger rule, all_success).",
                 "nudge": "The list points to build_report. What does it wait for?"},
                {"id": "q2", "q": "A DAG with `start_date` 1 January and an hourly schedule is switched on in December, with catchup on. What happens?",
                 "options": ["One run starts, and it covers the whole time since January",
                             "Airflow creates a run for every past hour since 1 January: thousands of runs",
                             "Nothing, because the start date is over, so it waits for the next 1 January",
                             "It fails, because a `start_date` can't be in the past"],
                 "answer": 1,
                 "explain": "Catchup fills every interval since start_date. Usually you want catchup=False, and backfills only when you choose.",
                 "nudge": "How many hours are there between January and December?"},
                {"id": "q3", "q": "The database restarts for 30 seconds every night, and the load fails at that moment. What's the right fix?",
                 "options": ["Take this load out of the DAG, because it's the only one that fails",
                             "Retries with a short delay",
                             "A longer timeout",
                             "An alert, so that somebody starts the task again every night"],
                 "answer": 1,
                 "explain": "Retries are for temporary problems. A minute later the database is back, and the second attempt works.",
                 "nudge": "Will the same task work a minute later?"},
                {"id": "q4", "q": "Why must Airflow tasks be idempotent?",
                 "options": ["Airflow starts every task on two computers, and takes the faster result",
                             "Retries and re-runs execute the same task again, and that must not double the data",
                             "Airflow can only show a task as green if it has the same result each time",
                             "Airflow runs the tasks of a DAG in any order, so each one must come first"],
                 "answer": 1,
                 "explain": "Every retry and every cleared task runs again. Idempotent tasks make that safe.",
                 "nudge": "What happens to the data on the second attempt?"},
                {"id": "q5", "q": "A task fails at 03:00 because of a bug. Retries don't help. What should happen next?",
                 "options": ["Airflow should try again until it works, with a longer break each time",
                             "An alert goes out, somebody repairs the bug, and clears the task",
                             "Somebody deletes the DAG run, so that the next one starts with a clean history",
                             "A full reload starts by itself, because that repairs everything"],
                 "answer": 1,
                 "explain": "Alert, fix the cause, then clear the task: the run continues where it stopped, for the same period.",
                 "nudge": "Who has to act, and how do they finish the run?"},
            ],
            "hints": [],
            "codex": {"title": "Orchestration with Airflow", "text": md("""
                **DAG** = pipeline in Python. **Tasks** from **operators**, ordered with `>>`. **DAG runs** have a **run id** and a **logical date**: the point in the schedule that the run belongs to, also when it's late or repeated. (In Airflow 2, that's the *start* of the run's data interval.)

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
                Airflow runs on Linux. So on Windows it runs in **Docker**, next to your database. You'll add it to the `docker-compose.yml` you made in task 1.2.

                ## Step 1. An image with your tools

                Airflow's official image doesn't know DuckDB or dbt, so you build your own image on top of it. In VS Code, create a folder `airflow` in your project, and in it a file called `Dockerfile` (exactly like that, with no ending):

                ```dockerfile
                FROM apache/airflow:3.4.1

                # Your pipeline's libraries, for Airflow's own Python
                RUN pip install --no-cache-dir duckdb pyarrow "psycopg[binary]" python-dotenv

                # dbt gets its own virtual environment: its dependencies clash with Airflow's
                RUN python -m venv /home/airflow/dbt-venv && /home/airflow/dbt-venv/bin/pip install --no-cache-dir dbt-duckdb
                ```

                **How to read it:** `FROM` is the image you start with. Each `RUN` is a command that Docker runs once, while it builds your image. The result stays in the image, so your tools are already there every time the container starts. `--no-cache-dir` tells pip not to keep the downloaded files, so the image stays smaller. `&&` means "and then, if that worked": first make the virtual environment, then install dbt in it.

                Now create two empty folders inside `airflow`: `dags`, for your pipelines, and `logs`. Airflow will write its logs there, so you and the game can read them.

                ## Step 2. Add Airflow to docker-compose.yml

                Open `docker-compose.yml` and paste this under the `db` part, but above the last two lines (`volumes:` and `db-data:`). The word `airflow:` must start exactly below the word `db:`.

                ```yaml
                  airflow:
                    build: ./airflow
                    command: standalone
                    ports:
                      - "127.0.0.1:8080:8080"
                    environment:
                      AIRFLOW__CORE__LOAD_EXAMPLES: "false"
                      PYTHONUNBUFFERED: "1"
                      POSTGRES_HOST: db
                      POSTGRES_PORT: "5432"
                    volumes:
                      - ./airflow/dags:/opt/airflow/dags
                      - ./airflow/logs:/opt/airflow/logs
                      - .:/opt/project
                    depends_on:
                      - db
                ```

                - `command: standalone` runs all of Airflow's parts in one container, with a small built-in database. It's made for learning, not for a company.
                - `127.0.0.1:` in front of the port means that only this computer can open Airflow, not everybody in your Wi-Fi.
                - `AIRFLOW__CORE__LOAD_EXAMPLES: "false"` hides Airflow's example pipelines, so you see only yours. `PYTHONUNBUFFERED: "1"` lets it write every log line immediately, and not in big blocks.
                - `POSTGRES_HOST: db`: for a container, `localhost` is the container itself. Your database is another container, and its address is the name of its service: `db`. There it always listens on port 5432.
                - `.:/opt/project` puts your whole project folder inside the container, so Airflow can run your scripts and your dbt project.
                - `depends_on: db` starts the database first, and then Airflow.

                Save the file. Before you start anything, let Docker read it. In the VS Code terminal, in the project folder:

                ```
                docker compose config --services
                ```

                *You should see* two names, `db` and `airflow`. An error means that Docker can't read the file. Compare the spaces at the start of each line with the example: `airflow:` has two, and everything under it has four or more.

                ## Step 3. Make your scripts work in a container

                Your scripts connect to `localhost`. On Windows that's right, but in the container it's wrong. So they'll read the host from the environment, and use `localhost` only when nobody tells them anything else.

                **Find the places.** Press **Ctrl+Shift+F** in VS Code (search in all files), type `localhost`, and look at the results in `generator/` and `pipelines/`. There are two kinds.

                In `generator/generate.py`, inside `psycopg.connect(…)`, the argument becomes:

                ```python
                host=os.getenv("POSTGRES_HOST", "localhost")
                ```

                In the DuckDB scripts, the host is inside the `address` text of `connect()`. There, the start of the line becomes:

                ```python
                address = (f"host={os.getenv('POSTGRES_HOST', 'localhost')} port={os.getenv('POSTGRES_PORT', '5432')} "
                ```

                **Check that nothing broke.** In the VS Code terminal, with `(.venv)` at the start of the line:

                ```
                python pipelines/ingest_bets.py --incremental
                ```

                *You should see* the same kind of message as always. On Windows there's no `POSTGRES_HOST`, so the script still uses `localhost`.

                Now the same code works on your laptop *and* in Airflow. This is a classic step on the way to production: **configuration comes from the environment, not from the code**.

                ## Step 4. Build and start

                In the same terminal:

                ```
                docker compose up -d --build
                ```

                `--build` tells Docker to make your image first. The first time takes several minutes, because Docker downloads Airflow (about 700 MB) and installs your tools. Together they need about 4 GB on your disk. Later it's much faster.

                *You should see* at the end that `data-shift-airflow-1` is *Started*, and that your database is still *Running*.

                The container is up now, but Airflow inside it needs up to a minute more. Wait for one line in its log:

                ```
                docker compose logs -f airflow | Select-String "Airflow is ready"
                ```

                `-f` means *follow*: Docker shows new lines as soon as they come. Airflow writes a lot, so `Select-String` lets only this line through.

                *You should see* nothing at first, and then `standalone | Airflow is ready`. Now press **Ctrl+C**. That only stops the watching. Airflow keeps running.

                *Still nothing after three minutes?* Press **Ctrl+C**, and look at the end of the log for an error: `docker compose logs airflow --tail 30`.

                ## Step 5. Log in

                Airflow made a password for you, and wrote it in its log. Find it in the same terminal:

                ```
                docker compose logs airflow | Select-String "Password for user"
                ```

                *You should see* one line: `Simple auth manager | Password for user 'admin':`, and then the password. Open **http://localhost:8080** in your browser, and log in as `admin`.

                *You should see* Airflow's home page. Click **Dags** on the left: the list is still empty. You'll fill it in the next task.

                Then run the checks. If something doesn't start, open **Help** in the sidebar: the usual problems are there.
            """),
            "objectives": [
                "**Step 1:** `airflow/Dockerfile` builds on the official image and adds your libraries, with dbt in its own environment.",
                "**Step 2:** `docker-compose.yml` has an `airflow` service, with the DAGs, the logs and the project folder mounted.",
                "**Step 3:** your scripts read `POSTGRES_HOST` from the environment, and still work on Windows.",
                "**Steps 4–5:** Airflow is running and healthy on http://localhost:8080.",
            ],
            "check": checks.airflow_up,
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
                Today you type four commands, in the right order. By the end of this task, Airflow types them for you, every hour.

                ## Step 1. Let your load script take a name

                Every load writes a batch id in `raw._loads`. When Airflow starts the load, that id should be the id of the **Airflow run**. Then you can always find the run, and its logs, behind any row in your warehouse.

                In `main()` of `pipelines/ingest_bets.py`, add one more option, next to `--full` and `--incremental`:

                ```python
                    parser.add_argument("--batch-id", help="the id for this load, for example an Airflow run id")
                ```

                Then change the line that makes the batch id. It should use yours if there is one, and make its own if there isn't. That's what `or` does here: it takes the left value, and only if that's empty, the right one:

                ```python
                    batch_id = args.batch_id or datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
                ```

                Try it in the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

                ```
                python pipelines/ingest_bets.py --incremental --batch-id my-first-name
                ```

                *You should see* your script's usual message, with `my-first-name` as the batch id.

                ## Step 2. Write the DAG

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
                    max_active_runs=1,
                    default_args={"retries": 2, "retry_delay": timedelta(minutes=1)},
                ) as dag:
                    ingest_bets = BashOperator(
                        task_id="ingest_bets",
                        bash_command="python pipelines/ingest_bets.py --incremental --batch-id '{{ run_id }}'",
                        cwd=PROJECT,
                    )
                    ingest_dims = BashOperator(task_id="ingest_dims", bash_command="python pipelines/ingest_dims.py", cwd=PROJECT)
                    dbt_build = BashOperator(
                        task_id="dbt_build",
                        bash_command=f"{DBT} build --profiles-dir . --target-path target/airflow",
                        cwd=f"{PROJECT}/dbt",
                    )
                    reconcile = BashOperator(task_id="reconcile", bash_command="python pipelines/reconcile.py", cwd=PROJECT)

                    ingest_bets >> ingest_dims >> dbt_build >> reconcile
                ```

                VS Code may underline the `airflow` imports. That's fine: Airflow is installed in the container, not on your Windows.

                **How to read it:**

                - Each `BashOperator` is one task: a command, and the folder where it runs (`cwd`). They're the commands that you've typed until now.
                - `{{ run_id }}` is a template. Airflow puts the real run id there, just before the command starts.
                - Only the dbt command has an `f` in front, because Python fills in `{DBT}`. The first command has none, so Python leaves `{{ run_id }}` alone, and Airflow can fill it in.
                - `--profiles-dir .` tells dbt that `profiles.yml` is in this folder. The dot means "here".
                - `--target-path target/airflow` gives Airflow's dbt its own folder. dbt keeps its working files in `dbt/target`. Airflow's dbt runs on Linux and yours on Windows, and one can crash on the other one's files.
                - `dbt build` also takes the snapshot of the players from Task 5.H. So from now on, Airflow remembers every hour who moved, without you.
                - `default_args` counts for every task: if it fails, try 2 more times, with a minute in between.
                - `catchup=False`: don't start a run for every hour since 1 January.
                - `max_active_runs=1`: only one run at a time. If the last one is still busy, the next one waits.
                - The last line is the order. Every task waits until the one before it has succeeded.

                **Why not both loads at the same time?** Airflow could do it: `[ingest_bets, ingest_dims] >> dbt_build`. But both scripts write to `warehouse.duckdb`, and DuckDB allows only one writer at a time. The second one would fail. In BigQuery or Snowflake, loading side by side is normal.

                ## Step 3. Switch it on

                Open http://localhost:8080 and click **Dags** on the left. Within half a minute, `playline_daily` appears in the list. It's still paused, because new DAGs always start like that.

                *It doesn't appear in the list?* Then there's probably a mistake in your file. Click **Dashboard** on the left, and reload the page with **F5**. A red **Dag Import Error** appears in the top row. Click it, and then click the name of your file. The last lines tell you what's wrong, and on which line.

                Click the **switch** on the right side of its row. Airflow starts a run for the latest hour immediately.

                *Do you want an extra run?* Click the **▷** next to the switch. A window with many fields opens. Change nothing, and click the blue **Trigger** button at the bottom.

                ## Step 4. Watch it work

                Click the name `playline_daily`. On the left you see a **grid**: one row for each task, and one column for each run. The bar above a column shows how long that run took.

                *You should see* four small squares turning green, one after the other. A run often needs less than half a minute, so maybe they're all green already.

                *You see the names, but no squares, or only old runs?* The newest run is always on the right, and a small window hides it. Drag the line between the grid and the rest of the page to the right.

                Now click the green square of `ingest_bets`. The page of this task opens, with its **Logs**. Find the line that your own script printed. When something fails one day, this is the first place to look.

                ## Step 5. Find the run in your warehouse

                When all four squares are green, open the warehouse in the VS Code terminal: `duckdb -readonly data/warehouse.duckdb`.

                ```sql
                SELECT batch_id, mode, rows_loaded FROM raw._loads ORDER BY loaded_at DESC LIMIT 3;
                ```

                *You should see* a batch id that starts with `scheduled__` or `manual__`. It's the id of the Airflow run. Type `.quit`, then run the checks.

                **Don't be surprised by the time in it.** The id uses **UTC**, but Airflow's pages show the time of your computer. So the 09:00 run on the page can have the id `…T05:00:00+00:00`. It's the same moment, written in two time zones.

                ## From now on: who may write?

                Your DAG runs every hour, as long as Docker is running. It needs the warehouse for itself. So before you run dbt or a load script by hand, or open the warehouse in DBeaver, switch the DAG off. When you're done, switch it on again.

                If you forget it, nothing breaks. The second program just gets an error: *being used by another process* on Windows, or *Permission denied* in Airflow's log.
            """),
            "objectives": [
                "**Step 1:** `ingest_bets.py` accepts `--batch-id` and uses it in the load log.",
                "**Step 2:** `airflow/dags/playline_daily.py` has four tasks in the right order, an hourly schedule and `catchup=False`.",
                "**Steps 3–4:** one DAG run finished all four tasks.",
                "**Step 5:** you found the id of that run in your load log.",
            ],
            "check": checks.dag_ran,
            "questions": [
                {"id": "trace", "q": "Next month, Maya finds 300 strange bets in the warehouse. How do you find out which run loaded them?",
                 "options": ["You can't: Airflow and the warehouse don't know anything about each other",
                             "Look at their `_batch_id`: it's the id of the Airflow run",
                             "Read the logs of all the runs of that month, until you find the number 300",
                             "Look at their `placed_at`, and take the run that started at this time"],
                 "answer": 1,
                 "explain": "That's why you pass `{{ run_id }}` to the script. Every row carries the name of the run that brought it. Engineers call this **lineage**, or simply traceability.",
                 "nudge": "Your load writes two extra columns next to every bet."},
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
                You'll stop the database, start a run, and bring the database back before Airflow gives up.

                **How much time do you have?** Your DAG has `"retries": 2` and `"retry_delay": timedelta(minutes=1)`. So Airflow tries three times: once, and then two more times, with a minute in between. That's about two minutes. Enough, if you prepare everything first.

                ## Step 1. Get ready

                *Have you restarted your computer since the last task?* Then your containers are off. Start Docker Desktop, wait until it says *Engine running*, and type `docker compose up -d` in the project folder. After a minute, Airflow is back, with the same password and all your old runs.

                Open your DAG in the browser (http://localhost:8080 → **Dags** → `playline_daily`), and check that it's switched on. Wait until no run is active. Next to it, open the VS Code terminal in the project folder.

                ## Step 2. Stop the database

                ```
                docker compose stop db
                ```

                *You should see* `data-shift-db-1` and *Stopped*. Only the database is off. Airflow keeps running, because it has its own container.

                ## Step 3. Start a run

                In the browser, click **▷ Trigger** at the top right. In the window that opens, change nothing, and click the blue **Trigger** button at the bottom.

                Airflow opens the page of the new run: a list of its four tasks, each with a **State**.

                *You should see*, after about 10 seconds, that `ingest_bets` is **Up For Retry**, and not *Failed*. Airflow hasn't given up yet. The other three have *No Status*, because they're still waiting.

                ## Step 4. Bring the database back

                In the terminal:

                ```
                docker compose start db
                ```

                Then watch the list. Within a minute or two, Airflow tries again by itself. *You should see* `ingest_bets` change to **Success**, and then the other three.

                *It says Failed?* Then the database came back too late, after the third attempt. That's no problem: the database is running now, so go back to step 2 and be a little faster.

                ## Step 5. Read what happened

                Click `ingest_bets` in the list. Under **Logs**, you see **Task Tries**: a red **1** and a green **2**. Each attempt has its own log.

                Click **1**. Airflow jumps to the end of the log, where it says *Bash command failed*. Don't stop there: this only tells you *that* your command failed. The reason is further up. So **scroll up** to the line `Command exited with return code 1`, and read what's just above it. Is that line too long for your window? Press **w** on your keyboard (*Wrap*).

                *You should see* `could not translate host name "db"`: there was no database at that address.

                Real logs are long, and it takes practice to find this line. So compare: copy the whole log with the button above it, and [paste it here](#error). The game should find the same line as you.

                Now click **2**. *You should see* your script's normal message.

                That was a **temporary failure**, and nobody had to wake up. Answer the question below, then run the checks.
            """),
            "objectives": [
                "Retries are set: at least 2, with a delay.",
                "**Steps 2–4:** a run needed a second attempt for a task, and still finished.",
                "**Step 5:** you've read the logs of both attempts.",
            ],
            "check": checks.retried,
            "questions": [
                {"id": "why_safe", "q": "The first attempt failed halfway, and Airflow ran the same task again. Why doesn't your warehouse have some bets twice now?",
                 "options": ["Airflow deletes the rows of a failed attempt before it starts the next one",
                             "Your load is idempotent: it replaces the changed bets in one transaction",
                             "DuckDB never saves the same row twice, so the second attempt changed nothing",
                             "The second attempt only loaded the bets that were missing after the first one"],
                 "answer": 1,
                 "explain": "Airflow only starts your command again. It doesn't know what the command did before. Retries are safe because of **your** work in task 3.3. With a simple `INSERT`, every retry could add the same bets once more.",
                 "nudge": "What did you build in task 3.3, so that you can run the load as often as you like?"},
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
            "body": md("""
                Most schedules are written in **cron**, a short format from the 1970s that every scheduler still understands. It has five fields:

                ```
                0 3 * * *
                │ │ │ │ └─ weekday (1 = Monday)
                │ │ │ └─── month
                │ │ └───── day of the month
                │ └─────── hour
                └───────── minute
                ```

                `*` means "every". So `0 3 * * *` is minute 0 of hour 3, on every day: 03:00 each night. `*/10` in the first field means every 10 minutes. `@hourly` and `@daily` are short names for the two most common ones. That's why Airflow shows `0 * * * *` next to your DAG, although you wrote `@hourly`.

                **The puzzle:** click a card, then click where it belongs. Submit when every card is placed. Wrong cards go back to the pile.
            """),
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
            "codex": {"title": "Cron and run management", "text": md("""
                Cron: `minute hour day month weekday`. `@hourly`, `@daily` are shortcuts.

                Temporary failure → **retries**. Permanent failure → **alert**, fix, **clear** the task. Past periods → **backfill**.
            """)},
            "debrief": [("lena", "Perfect. Airflow isn't the only one who reads cron, by the way. We still have an old server that does…")],
        },
        SERVER_TASK,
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
                Retries handle temporary failures. A failure that survives every retry needs a person, and that person needs to *know*. In a real team, this would be a Slack message or an email. Here, your alert goes to a file that the whole team watches: `data/state/alerts.jsonl`.

                Airflow can call a function of yours when a task fails for good. Put this one in `airflow/dags/playline_daily.py`, below the imports:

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

                `context` is a dictionary with everything Airflow knows about the run. `ti` is the **task instance**: this task, in this run. `json.dumps` turns a dictionary into one line of JSON text, and `"\\n"` ends the line. The `"a"` in `open` means *append*: each alert is added at the end of the file. With `"w"`, it would replace all the older ones.

                Airflow doesn't know your function yet. Add it to `default_args`, so it counts for all four tasks:

                ```python
                    default_args={"retries": 2, "retry_delay": timedelta(minutes=1), "on_failure_callback": alert},
                ```

                **Team trust: 3 points.** A failed check in step 2, or a wrong answer in the review, costs one point.
            """),
            "phases": [
                {"title": "Make the failure loud",
                 "text": ALERT_STEP,
                 "check": checks.incident_alert, "costs_heart": False},
                {"title": "Fix it, and finish the same run",
                 "text": CLEAR_STEP,
                 "check": checks.incident_recovered, "costs_heart": True},
                {"title": "Post-incident review", "quiz": True,
                 "text": "The warehouse is fresh, and next time someone will know within minutes. Time for the review."},
            ],
            "quiz": [
                {"id": "r1", "q": "Why didn't the retries save Saturday's run?",
                 "options": ["The retries were switched off for this task",
                             "The database was off for longer than all attempts together",
                             "The scheduler was off, too, so nobody could start the next attempt",
                             "A retry only helps if the code has changed since the last attempt"],
                 "answer": 1,
                 "explain": "Retries are for blinks, not outages. Longer problems need a human, so they need an alert.",
                 "nudge": "How long are 2 retries with a 1-minute delay?"},
                {"id": "r2", "q": "Why clear the failed task instead of triggering a new run?",
                 "options": ["A new run would load all of the data again",
                             "Clearing finishes the same run, for the same time",
                             "Airflow doesn't allow a new run while the last one is still red",
                             "It makes no difference, but clearing needs fewer clicks"],
                 "answer": 1,
                 "explain": "Each run is responsible for its own period. Clearing lets it finish its own job.",
                 "nudge": "Which run was responsible for Saturday 02:00?"},
                {"id": "r3", "q": "Which makes this re-run safe?",
                 "options": ["Running it at night, when nobody reads the tables",
                             "Idempotent tasks, like upserts instead of appending",
                             "A backup of the warehouse right before each run",
                             "Looking at the logs first, so that you know how far it came"],
                 "answer": 1,
                 "explain": "Everything you built in Levels 2 and 3 is what makes re-runs boring. And boring is good.",
                 "nudge": "What would happen with plain INSERTs?"},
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
