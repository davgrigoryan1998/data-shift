from ..checks import level3 as checks
from ._md import md
from .level3_index import INDEX_TASK
from .level3_locks import LOCK_TASK
from .level3_parts import PARTS_TASK
from .level3_rules import RULES_TASK
from .level3_team import TEAM_TASK

LEVEL = {
    "id": 3,
    "name": "Moving Data",
    "topic": "Full and incremental loads, watermarks, upserts, CDC, indexes",
    "book": "Fundamentals of Data Engineering, Ch. 7",
    "stage": "Playline grows: 60 people · 50,000 players",
    "blurb": "Files once a night aren't enough anymore. Build a pipeline that moves bets from the app into Playline's first warehouse every hour, copying only what changed, and learn why \"only what changed\" is harder than it sounds.",
    "missions": [
        # ------------------------------------------------------------------ 3.1
        {
            "id": "3.1",
            "type": "lore",
            "title": "Batch, incremental and change data capture",
            "skill": "Ingestion",
            "xp": 40,
            "coffee": 2,
            "story": [
                ("system", "Monday, 09:00 · #data-team"),
                ("lena", "Big news: Playline now has 50,000 players, and Finance wants numbers every hour, not every morning."),
                ("lena", "Copying the whole bets table every hour won't last. Today we learn how to move only what changed, and every trap on the way."),
            ],
            "body": md("""
                ## Full loads and incremental loads

                A **full load** copies the whole table every time. It's simple and always correct, because every run starts from scratch. But it gets slower and more expensive as the table grows, and it puts load on the source again and again.

                An **incremental load** copies only the rows that changed since the last run. To know what "since the last run" means, it keeps a **watermark**: the newest change it has already loaded, usually the largest `updated_at`.

                ```sql
                SELECT * FROM bets WHERE updated_at > :last_watermark
                ```

                (`:last_watermark` stands for the value that you've saved.) After the run, the new watermark is the largest `updated_at` **in the rows you just loaded**, not the clock time. The clock and the data can disagree, and the data is what counts.

                ## Upserts: insert or update

                A changed bet already exists in the warehouse, as an *open* bet. If you just insert it again, you have two rows for one bet. An **upsert** (update + insert) replaces the old version when the key already exists, and inserts it when it doesn't. In SQL it's `MERGE`, `INSERT … ON CONFLICT` or `INSERT OR REPLACE`, depending on the database.

                Upserts also make loads **idempotent**: running the same batch twice gives the same result.

                ## Where incremental loads go wrong

                - **The app forgets `updated_at`.** If a change doesn't move `updated_at`, the pipeline never sees it.
                - **Backdated timestamps.** If the app writes an *old* time into `updated_at` (for example, when the match ended instead of when the row changed), the row lands behind your watermark and is skipped forever.
                - **Deletes.** A deleted row has no `updated_at` at all. Incremental queries can't see what isn't there.
                - **Long transactions.** A row can be committed a few seconds *after* your query ran, with an `updated_at` from before it. A small **lookback** (re-reading the last few minutes) catches those.

                ## Change data capture (CDC)

                **CDC** reads the database's own change log (in Postgres, the write-ahead log, or WAL) instead of querying the table. Every insert, update and delete appears, in order, even the ones without a correct `updated_at`. Tools such as Debezium stream these changes. CDC is more reliable, but more work to run.

                ## Trust, but check

                Whatever the method, a good pipeline **reconciles**: it regularly compares the source and the copy (counts, sums, statuses) and raises an alarm when they disagree. That's how you find the bugs above *before* Finance does.
            """),
            "quiz": [
                {"id": "q1", "q": "Your last run loaded rows up to `updated_at = 2026-12-01 10:00`. Which rows should the next incremental run read?",
                 "options": ["All rows, because any of them could have changed since then",
                             "Rows with `updated_at` after 2026-12-01 10:00",
                             "Rows with `placed_at` after 2026-12-01 10:00",
                             "Rows with `placed_at` or `settled_at` from today"],
                 "answer": 1,
                 "explain": "The watermark is about changes, not creation. A bet placed last week and settled today has an old placed_at but a new updated_at.",
                 "nudge": "Bets change after they're placed."},
                {"id": "q2", "q": "An open bet is already in the warehouse. Today it was settled, and your incremental run reads it again. What should happen?",
                 "options": ["Insert it again",
                             "Replace the old row of this `bet_id` (an upsert)",
                             "Skip it, because a bet with this `bet_id` is there already",
                             "Delete the whole table and load everything again, to be sure"],
                 "answer": 1,
                 "explain": "Inserting again creates a duplicate bet. An upsert keeps exactly one row per key, with the newest values.",
                 "nudge": "How many rows should one bet have?"},
                {"id": "q3", "q": "After a run, where should the new watermark come from?",
                 "options": ["The clock at the moment when the job started",
                             "The largest `updated_at` in the rows you loaded",
                             "The clock at the moment when the job finished",
                             "The largest `updated_at` in the source, a moment after the load"],
                 "answer": 1,
                 "explain": "Rows can carry timestamps from slightly before or after your clock. The data you actually loaded is the only safe reference.",
                 "nudge": "Which time do you actually know you've loaded?"},
                {"id": "q4", "q": "A player closes their account, and the app deletes their row. Your incremental query uses updated_at. What happens in the warehouse?",
                 "options": ["The row is deleted there too, because the key is missing in the source",
                             "Nothing: the row stays, because the query never sees that it's gone",
                             "The pipeline stops with an error, because there's one row less than last time",
                             "The row stays, but its `updated_at` becomes empty"],
                 "answer": 1,
                 "explain": "Incremental queries only see rows that exist. Deletes need CDC, soft deletes (a deleted_at column), or a periodic full comparison.",
                 "nudge": "Can a query find a row that isn't there?"},
                {"id": "q5", "q": "Why is CDC more reliable than `updated_at > watermark`?",
                 "options": ["It's less work to build, because the database does everything by itself",
                             "It reads every change from the database's log, also the deletes",
                             "It reads the whole table each time, so it can't miss a row",
                             "It asks the app before each load which rows have changed"],
                 "answer": 1,
                 "explain": "The log records what really happened, in order. It doesn't depend on the app setting updated_at correctly.",
                 "nudge": "What does the database itself write down for every change?"},
            ],
            "hints": [],
            "codex": {"title": "Full, incremental and CDC", "text": md("""
                **Full load**: copy everything every time. Simple and correct, but it grows with the table.

                **Incremental**: copy rows with `updated_at > watermark`, then **upsert** them (one row per key). The new watermark comes from the loaded data, not the clock.

                Traps: missing or **backdated** `updated_at`, **deletes**, late commits (use a small **lookback**). **CDC** reads the database log and sees everything. Always **reconcile** source and copy.
            """)},
            "debrief": [("lena", "Good. Let's build a warehouse and fill it, the simple way first.")],
        },
        # ------------------------------------------------------------------ 3.2
        {
            "id": "3.2",
            "type": "field",
            "title": "The first load",
            "skill": "Ingestion",
            "xp": 90,
            "coffee": 3,
            "story": [
                ("priya", "So we'll have a real warehouse? Where I can just run SQL on fresh bets? 😍"),
                ("lena", "We'll start with a local one: a single DuckDB file. In Level 4 we move it to the cloud. Same ideas, bigger machine."),
                ("lena", "First run: copy everything, and write down what you did. A pipeline that doesn't log its runs is a pipeline nobody can debug."),
            ],
            "body": md("""
                You'll write a script that copies the `bets` table from Postgres into a **DuckDB warehouse**: one file, `data/warehouse.duckdb`. It also writes down what it did, so you can see later what every run loaded.

                ## What you're building

                **`raw.bets`**: the nine bet columns, plus two **metadata columns** (data about the data):

                | column | meaning |
                |---|---|
                | _loaded_at | when this row was loaded |
                | _batch_id | which run loaded it |

                **`raw._loads`**: the load log, with one row per run:

                | column | meaning |
                |---|---|
                | batch_id | the run's id, the same as `_batch_id` in the rows it loaded |
                | mode | `full` or `incremental` |
                | rows_loaded | how many rows this run loaded |
                | watermark | the newest `updated_at` in the warehouse after this run |
                | loaded_at | when the run finished |

                `raw` is a **schema**: a folder for tables. It says that this data is exactly as it came from the source.

                ## Step 1. Connect to both databases

                Create `pipelines/ingest_bets.py`. The `connect()` function is the one from task 2.2, with one new line that creates the `data` folder. This time you'll call it with a file name, so DuckDB keeps your tables in that file.

                ```python
                import argparse
                import os
                from datetime import datetime, timezone

                import duckdb
                from dotenv import load_dotenv

                load_dotenv()
                WAREHOUSE = "data/warehouse.duckdb"


                def connect(path):
                    os.makedirs("data", exist_ok=True)
                    os.environ["PGPASSWORD"] = os.environ["POSTGRES_PASSWORD"]
                    con = duckdb.connect(path)                       # creates the file if it doesn't exist
                    con.execute("SET TimeZone = 'UTC'")
                    con.execute("INSTALL postgres; LOAD postgres;")
                    address = (f"host=localhost port={os.getenv('POSTGRES_PORT', '5432')} "
                               f"dbname={os.environ['POSTGRES_DB']} user={os.environ['POSTGRES_USER']} connect_timeout=5")
                    con.execute(f"ATTACH '{address}' AS pg (TYPE postgres, READ_ONLY)")
                    return con
                ```

                Now one connection sees both sides: `raw.bets` is a table in your warehouse, and `pg.public.bets` is the table in the app.

                ## Step 2. Prepare the schema and the log

                ```python
                def prepare(con):
                    con.execute("CREATE SCHEMA IF NOT EXISTS raw")
                    con.execute('''
                        CREATE TABLE IF NOT EXISTS raw._loads (
                            batch_id    VARCHAR,
                            mode        VARCHAR,
                            rows_loaded BIGINT,
                            watermark   TIMESTAMPTZ,
                            loaded_at   TIMESTAMPTZ
                        )
                    ''')
                ```

                `IF NOT EXISTS` matters here: the log must **survive** every run. You add to it, you never replace it.

                ## Step 3. Copy the bets

                ```python
                def full_load(con, batch_id):
                    con.execute('''
                        CREATE OR REPLACE TABLE raw.bets AS
                        SELECT *, now() AS _loaded_at, ? AS _batch_id
                        FROM pg.public.bets
                    ''', [batch_id])
                    return con.execute("SELECT count(*) FROM raw.bets").fetchone()[0]
                ```

                `CREATE OR REPLACE TABLE … AS SELECT …` builds the table from the result of a query, and throws the old table away. So a second run can't create duplicates. The `?` is a placeholder, like `%s` in psycopg: DuckDB puts `batch_id` there.

                **Try it.** You have enough for a first copy now. Save the file, and run this in the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

                ```
                python -c "from pipelines.ingest_bets import *; con = connect(WAREHOUSE); prepare(con); print(full_load(con, 'try'))"
                ```

                It takes your three functions out of the file and calls them, one after the other. *You should see* one number: how many bets are in the app, about `100000`. An error? [Paste it here](#error), and repair it now, while the file is short. The real run in step 6 replaces this copy.

                ## Step 4. Write the run in the log

                ```python
                def log_run(con, batch_id, mode, rows):
                    con.execute('''
                        INSERT INTO raw._loads
                        SELECT ?, ?, ?, max(updated_at), now()
                        FROM raw.bets
                    ''', [batch_id, mode, rows])
                ```

                `max(updated_at)` is the **watermark**: the newest change you have. It comes from the data, not from the clock. You'll need it in the next task.

                ## Step 5. Put it together

                ```python
                def main():
                    parser = argparse.ArgumentParser()
                    parser.add_argument("--full", action="store_true", help="copy every bet again")
                    args = parser.parse_args()

                    batch_id = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")   # for example 20261130-081502
                    con = connect(WAREHOUSE)
                    prepare(con)
                    if args.full:
                        rows = full_load(con, batch_id)
                        log_run(con, batch_id, "full", rows)
                        print(f"Full load {batch_id}: {rows:,} bets")
                    else:
                        print("Nothing to do. Choose a mode: --full")
                    con.close()


                if __name__ == "__main__":
                    main()
                ```

                **How to read it:**

                - You know `argparse` from task 1.B. New is `action="store_true"`: this option has no value behind it. If you type `--full`, `args.full` is `True`, and if you don't, it's `False`. You'll add a second mode in task 3.3.
                - `strftime` turns the time into text: year, month, day, a dash, and then hours, minutes and seconds. So every run gets its own `batch_id`, and they sort in the order of their time.

                ## Step 6. Run it, twice

                In the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

                ```
                python pipelines/ingest_bets.py --full
                ```

                *You should see* something like `Full load 20261130-081502: 100,000 bets`. Run it a second time: the number of bets must be the same.

                ## Step 7. Look at your warehouse

                In the same terminal, open the file with DuckDB's own terminal (from task 2.3):

                ```
                duckdb -readonly data/warehouse.duckdb
                ```

                `-readonly` means you can look, but not change anything. Now ask for the log:

                ```sql
                SELECT mode, rows_loaded, watermark FROM raw._loads ORDER BY loaded_at;
                ```

                *You should see* one row for each time you ran the script, all with `mode` = `full`. Then count the bets, and compare with the number your script printed:

                ```sql
                SELECT count(*) FROM raw.bets;
                ```

                **Type `.quit` when you're done.** Only one program at a time can write to a DuckDB file. If your DuckDB terminal or DBeaver still has it open, your script stops with an error that says the file is used by another process.

                ## Step 8. Answer and check

                Answer the question, then press **Run checks**. The game compares your warehouse with the app.
            """),
            "objectives": [
                "**Steps 1–5:** `pipelines/ingest_bets.py --full` copies all bets into `raw.bets`, with `_loaded_at` and `_batch_id`, and logs the run in `raw._loads`.",
                "**Step 6:** running it twice gives the same `raw.bets`, and two rows in the log.",
                "**Step 7:** you've looked at the warehouse, and closed it with `.quit`.",
                "**Step 8:** you've answered the questions in the steps, and all checks are green.",
            ],
            "check": checks.full_load,
            "questions": [
                {"id": "scale", "q": "Playline will have 500 million bets one day. Why would a full reload every hour stop working?",
                 "options": ["DuckDB can't keep more than 100 million rows in one table",
                             "It copies every row again each time, and that takes longer and longer",
                             "Postgres deletes bets after a year, so a full reload would lose the old ones",
                             "The watermark would get too big, and the comparison would be wrong"],
                 "answer": 1,
                 "explain": "A full load's cost grows with the **whole table**, not with what changed. At some size a run takes longer than an hour, and the next one starts before it ends. Task 3.3 fixes that: load only what changed.",
                 "nudge": "What does each run read, and how much of it actually changed since the last run?"},
                {"id": "twice", "q": "You run `python pipelines/ingest_bets.py --full` twice in a row. What should you see?",
                 "options": ["`raw.bets` has twice as many rows, and `raw._loads` has one row",
                             "`raw.bets` has the same rows as after the first run, and `raw._loads` has two rows",
                             "`raw.bets` is empty, because the second run deletes the first",
                             "Both tables are the same as after the first run"],
                 "answer": 1,
                 "explain": "The data is replaced, so it doesn't double: running it again is safe (**idempotent**). The log is added to, so you can see every run.",
                 "nudge": "Which table is replaced on every run, and which one keeps a row for each run?"},
                {"id": "watermark", "q": "What's the watermark in `raw._loads` for?",
                 "options": ["It proves that the last load ended without an error",
                             "It remembers how far you've loaded",
                             "It's the time when the script started",
                             "It counts the rows, so you can compare them with the source"],
                 "answer": 1,
                 "explain": "The newest `updated_at` you've loaded is a bookmark. Next run: `WHERE updated_at > watermark`, and you only read what changed. You'll build exactly that in task 3.3.",
                 "nudge": "It's the newest `updated_at` you loaded. What could the *next* run do with that time?"},
            ],
            "codex": {"title": "Raw layer and load metadata", "text": md("""
                The **raw** layer holds data as it arrived from the source, plus **metadata**: when each row was loaded (`_loaded_at`) and by which run (`_batch_id`).

                A **load log** (one row per run: mode, rows, watermark, time) is what you read at 3 am to understand what the pipeline did.
            """)},
            "debrief": [("priya", "I can query yesterday's bets without touching the app. This is the best day of my career 🥲")],
        },
        # ------------------------------------------------------------------ 3.3
        {
            "id": "3.3",
            "type": "field",
            "title": "Only what changed",
            "skill": "Ingestion",
            "xp": 110,
            "coffee": 4,
            "story": [
                ("sam", "Heads up: the app never stops. Bets are placed, matches end, bets get settled. Every minute."),
                ("lena", "So the warehouse goes stale the moment the load finishes. We'll load every hour, but only the rows that changed. Sam, can you give us some traffic?"),
                ("sam", "Sure. I wrote a little tool that does what the app does to your database. Run it whenever you want an hour of Playline traffic."),
            ],
            "body": md("""
                You'll teach `pipelines/ingest_bets.py` a second mode, `--incremental`. It loads only the bets that changed since the last run, which is a few hundred rows, not all of them.

                ## Step 1. Make the app do some work

                There's nothing new to load yet, so ask Sam's tool for an hour of traffic. In the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

                ```
                python -m datashift.tools.app_activity
                ```

                *You should see:* `Playline app activity done. 400 open bets were settled and 300 new bets were placed …`

                That's two kinds of change: old bets that are different now (`open` became `won` or `lost`), and bets that didn't exist before. In both cases, `updated_at` is new. Run this as often as you like. It's the only thing in this game that writes to your database, and only when *you* run it.

                ## Step 2. Read only what changed

                Add this function to `pipelines/ingest_bets.py`, below `full_load`. One part is missing, and it's yours (step 3):

                ```python
                def incremental_load(con, batch_id):
                    watermark = con.execute(
                        "SELECT watermark FROM raw._loads ORDER BY loaded_at DESC LIMIT 1"
                    ).fetchone()[0]

                    con.execute('''
                        CREATE OR REPLACE TEMP TABLE changes AS
                        SELECT *, now() AS _loaded_at, ? AS _batch_id
                        FROM pg.public.bets
                        WHERE updated_at > ?
                    ''', [batch_id, watermark])

                    # your upsert goes here

                    return con.execute("SELECT count(*) FROM changes").fetchone()[0]
                ```

                It works in two moves:

                1. Take the watermark of the **latest** run from the log. It says: "I have everything up to this moment."
                2. Copy the bets that changed after that moment into `changes`. It's a `TEMP` table: it disappears when the script ends.

                ## Step 3. Put the changes into raw.bets

                This is the important part. Look at a tiny example:

                | in `raw.bets` now | in `changes` | what `raw.bets` must have after |
                |---|---|---|
                | 101 open | 101 **won** | 101 **won** |
                | 102 lost | | 102 lost |
                | | 103 open | 103 open |

                If you only `INSERT` the changes, bet 101 is there twice: once open, once won. So you need an **upsert**: *update* the bets you already have, *insert* the new ones. The simplest way takes two statements:

                1. `DELETE` from `raw.bets` every bet whose `bet_id` is also in `changes`.
                2. `INSERT` everything from `changes` into `raw.bets`.

                Two pieces of SQL are new here:

                - **`IN` can take its list from another query.** `SELECT * FROM players WHERE player_id IN (SELECT player_id FROM bets)` finds all players with at least one bet. `DELETE FROM … WHERE …` takes the same kind of filter, and removes the rows that it finds.
                - **`INSERT INTO a SELECT * FROM b`** adds every row of `b` to the table `a`.

                Put your two statements between `BEGIN` and `COMMIT`, so they're one transaction:

                ```python
                    con.execute("BEGIN")
                    # 1. delete
                    # 2. insert
                    con.execute("COMMIT")
                ```

                If the script crashes between the two, DuckDB undoes the delete. Without the transaction, those bets would be gone.

                ## Step 4. Add the option

                In `main()`, add a second option below the first one:

                ```python
                    parser.add_argument("--incremental", action="store_true", help="load only what changed")
                ```

                And a second branch, between `if args.full:` and `else:`. It starts with `elif args.incremental:` and looks like the first one, but it calls `incremental_load` and writes `"incremental"` in the log.

                ## Step 5. Run it and look

                ```
                python pipelines/ingest_bets.py --incremental
                ```

                *You should see* a small number: 700 bets, if you ran the activity once (400 settled + 300 new). Now look at the batches with `duckdb -readonly data/warehouse.duckdb`:

                ```sql
                SELECT _batch_id, count(*) AS bets FROM raw.bets GROUP BY _batch_id ORDER BY _batch_id;
                ```

                *You should see* one big old batch and one small new one. The old rows kept their old `_batch_id`, because this run never touched them. And no bet may be there twice, so this must return **nothing**:

                ```sql
                SELECT bet_id FROM raw.bets GROUP BY bet_id HAVING count(*) > 1;
                ```

                Type `.quit` when you're done.

                ## Step 6. Do it again, then check

                Run the activity and the incremental load one more time, in this order. Then press **Run checks**. The game compares every status and every sum in your warehouse with the app.
            """),
            "objectives": [
                "**Step 1:** the app has new activity.",
                "**Steps 2–4:** `pipelines/ingest_bets.py --incremental` reads only bets with a new `updated_at`, upserts them, and logs the run with `mode = 'incremental'`.",
                "**Step 5:** one big old batch, one small new one, and no bet twice.",
                "**Step 6:** the warehouse matches the app, even after a second round.",
            ],
            "check": checks.incremental,
            "hints": [
                {"cost": 1, "text": "The delete, in SQL: `DELETE FROM raw.bets WHERE bet_id IN (SELECT bet_id FROM changes)`. The insert has the same shape as `INSERT INTO … SELECT …` in `log_run`, and it takes every column (`*`)."},
                {"cost": 2, "text": "There's also one statement that does both, `MERGE`. Many warehouses have it, so it's good to know:\n\n```sql\nMERGE INTO raw.bets AS t\nUSING changes AS s ON t.bet_id = s.bet_id\nWHEN MATCHED THEN UPDATE SET status = s.status, payout = s.payout, settled_at = s.settled_at,\n     updated_at = s.updated_at, _loaded_at = s._loaded_at, _batch_id = s._batch_id\nWHEN NOT MATCHED THEN INSERT *;\n```"},
            ],
            "codex": {"title": "Watermarks and upserts", "text": md("""
                Incremental run: read the watermark → read rows with `updated_at > watermark` → **upsert** by key → log the run with the **new watermark taken from the data**.

                Upserts (`MERGE`, `ON CONFLICT`, delete-then-insert in one transaction) keep one row per key and make re-runs safe.
            """)},
            "debrief": [("sam", "I've been hammering the app all morning and your warehouse keeps up. Respect 🫡")],
        },
        INDEX_TASK,
        LOCK_TASK,
        PARTS_TASK,
        RULES_TASK,
        # ------------------------------------------------------------------ 3.4
        {
            "id": "3.4",
            "type": "sql",
            "title": "Yesterday's numbers",
            "skill": "SQL",
            "xp": 80,
            "coffee": 3,
            "story": [
                ("maya", "Now that the warehouse is fresh: can I have daily numbers for the board? Recent days only."),
                ("lena", "\"Daily\" hides a big question. Ask before you write. You have time for **three** questions."),
            ],
            "clarify": {
                "npc": "maya",
                "intro": "Maya has a few minutes. Choose **3** questions to ask her.",
                "pick": 3,
                "options": [
                    {"id": "a", "good": True, "text": "Which date puts a bet on a day: when it was placed, or when it was settled?",
                     "reply": ("maya", "**Settled.** Money is only real when the result is known. A bet placed on Friday and settled on Sunday is Sunday's money. And use **UTC** days.")},
                    {"id": "b", "good": True, "text": "Which numbers do you need for each day?",
                     "reply": ("maya", "The number of **settled bets**, and **GGR**: stakes minus payouts of those bets, rounded to cents.")},
                    {"id": "c", "good": True, "text": "How many days back, and up to which day?",
                     "reply": ("maya", "The **last 14 days**, ending with the newest day that has settlements. Oldest first, please. That's how the board reads it.")},
                    {"id": "d", "good": False, "text": "Should I include open bets, just in case?",
                     "reply": ("lena", "Open bets have no result, so they have no GGR. \"Just in case\" numbers are how reports end up wrong.")},
                    {"id": "e", "good": False, "text": "Can you send me the board deck so I can match its font?",
                     "reply": ("maya", "The font is my problem. Correct numbers are yours 😉")},
                    {"id": "f", "good": False, "text": "Should I calculate it from the app's database to be safe?",
                     "reply": ("sam", "Please no 🙏 That's exactly why the warehouse exists.")},
                ],
            },
            "body": md("""
                Answer from your **warehouse** (`raw.bets` in `data/warehouse.duckdb`), not from Postgres.

                | column | meaning |
                |---|---|
                | day | `'YYYY-MM-DD'` as text: the UTC date of `settled_at` |
                | settled_bets | won or lost bets settled that day |
                | ggr | stakes − payouts of those bets, rounded to 2 decimals |

                Only the last 14 days: from 13 days before the newest settlement day, up to and including that day. Oldest first.

                ## Step 1. Open the warehouse

                In the VS Code terminal, in the project folder:

                ```
                duckdb -readonly data/warehouse.duckdb
                ```

                Then tell DuckDB to use UTC. Do this every time you open it, or your days start at midnight on *your* clock:

                ```sql
                SET TimeZone = 'UTC';
                ```

                ## Step 2. One row per day

                ```sql
                SELECT strftime(settled_at, '%Y-%m-%d') AS day, count(*) AS settled_bets
                FROM raw.bets
                WHERE status IN ('won', 'lost')
                GROUP BY day
                ORDER BY day DESC
                LIMIT 5;
                ```

                *You should see* the five newest days. The first row is the newest settlement day: your 14 days end there.

                ## Step 3. Write the report

                Create `sql/3.4_daily.sql` in VS Code. Start from the query above, then:

                1. Add `ggr`, rounded to 2 decimals.
                2. Find the first of the 14 days. This gives you the start of the newest settlement day: `SELECT date_trunc('day', max(settled_at)) FROM raw.bets WHERE status IN ('won', 'lost')`. `date_trunc('day', …)` cuts off the hours and minutes, so it's midnight. DuckDB can subtract days from it, with `- INTERVAL 13 DAY`. Put it in a `WITH` step, or directly in your `WHERE`.
                3. Keep only bets settled on or after that day. Sort from old to new, and remove the `LIMIT`.

                Save the file and run it at the DuckDB prompt:

                ```
                .read sql/3.4_daily.sql
                ```

                *You should see* 14 rows, oldest first.

                ## Step 4. Close it and run the checks

                Type `.quit`, then press **Run checks**. The game runs your file on your warehouse, answers the same question from Postgres, and compares. If they differ, maybe your query is wrong. Or maybe your warehouse is old: run `python pipelines/ingest_bets.py --incremental` first.
            """),
            "objectives": [
                "**Steps 1–2:** you've looked at the newest days in your warehouse.",
                "**Step 3:** `sql/3.4_daily.sql` returns the last 14 days with `day`, `settled_bets` and `ggr`, oldest first.",
                "**Step 4:** you've closed the warehouse, and the numbers match the app.",
            ],
            "sql": {"file": "sql/3.4_daily.sql", "columns": ["day", "settled_bets", "ggr"]},
            "check": checks.daily_numbers,
            "hints": [
                {"cost": 1, "text": "The first day as a `WITH` step: `WITH first AS (SELECT date_trunc('day', max(settled_at)) - INTERVAL 13 DAY AS since FROM raw.bets WHERE status IN ('won', 'lost'))`. Then use it in the main query: `WHERE … AND settled_at >= (SELECT since FROM first)`."},
            ],
            "codex": {"title": "Event time vs. processing time", "text": md("""
                A bet has many times: **placed_at**, **settled_at**, **updated_at**, **_loaded_at**. Reports must say which one they use.

                Money usually follows the **settlement** (when the result is known). Pipelines follow **updated_at** (when the row changed). Mixing them up gives numbers that change every time you look.
            """)},
            "debrief": [("maya", "Fourteen days, settled date, UTC, to the cent. The board will love this.")],
        },
        TEAM_TASK,
        # ------------------------------------------------------------------ 3.5
        {
            "id": "3.5",
            "type": "puzzle",
            "title": "Choose the load strategy",
            "skill": "Ingestion",
            "xp": 50,
            "coffee": 2,
            "story": [
                ("lena", "Now everybody wants their table in the warehouse. Not every table deserves the same pipeline."),
                ("lena", "Pick a strategy for each one. Then let's see if you can spot what breaks a pipeline."),
            ],
            "body": "Click a card, then click where it belongs. Submit when every card is placed. Wrong cards go back to the pile.",
            "puzzle": [
                {"title": "Which strategy?",
                 "categories": ["Full reload", "Incremental (updated_at)", "CDC (change log)", "Append only"],
                 "items": [
                     {"id": "a", "text": "`games`: 40 rows, changes a few times a month", "answer": "Full reload",
                      "explain": "Tiny tables: just copy everything. Nothing to go wrong."},
                     {"id": "b", "text": "`bets`: 50 million rows, every change sets updated_at reliably", "answer": "Incremental (updated_at)",
                      "explain": "Big, but with a trustworthy updated_at. Exactly what incremental loads are for."},
                     {"id": "c", "text": "`transactions`: the app sometimes deletes rows (chargebacks), and Finance needs every change", "answer": "CDC (change log)",
                      "explain": "Deletes are invisible to updated_at queries. The log sees them."},
                     {"id": "d", "text": "SpinForge rounds: events that never change once they're sent", "answer": "Append only",
                      "explain": "Immutable events: just add new ones (and deduplicate by id)."},
                     {"id": "e", "text": "`players`: 50,000 rows, no updated_at column", "answer": "Full reload",
                      "explain": "No way to find changes, but small enough to copy whole. Cheap and correct."},
                     {"id": "f", "text": "Login events from the app, written once and never updated", "answer": "Append only",
                      "explain": "Nothing changes after it's written, so there's nothing to update."},
                     {"id": "g", "text": "`balances`: 2 billion rows, updated constantly, and the app doesn't touch updated_at", "answer": "CDC (change log)",
                      "explain": "Too big for full reloads, no reliable updated_at: only the log can tell you what changed."},
                 ]},
                {"title": "What happens?",
                 "categories": ["Misses changes", "Loads rows twice", "Works"],
                 "items": [
                     {"id": "h", "text": "The new watermark is the clock time when the job started", "answer": "Misses changes",
                      "explain": "Rows committed during the run with earlier timestamps fall behind the watermark."},
                     {"id": "i", "text": "Changed rows are INSERTed into the warehouse", "answer": "Loads rows twice",
                      "explain": "The old version is still there. Use an upsert."},
                     {"id": "j", "text": "The job saves the new watermark, then crashes before loading the rows", "answer": "Misses changes",
                      "explain": "The next run starts after rows it never loaded. Save the watermark last, in the same transaction if you can."},
                     {"id": "k", "text": "Upsert by bet_id, watermark = max(updated_at) of the loaded rows", "answer": "Works",
                      "explain": "The classic incremental load, done right."},
                     {"id": "l", "text": "Same as above, plus re-reading the last 10 minutes on every run", "answer": "Works",
                      "explain": "A lookback with upserts catches late commits, and re-loading a row twice does no harm."},
                     {"id": "m", "text": "The app settles bets without changing updated_at", "answer": "Misses changes",
                      "explain": "Invisible changes: no updated_at, no incremental load. Reconciliation finds it."},
                     {"id": "n", "text": "Yesterday's batch is re-run after a crash, with plain INSERT", "answer": "Loads rows twice",
                      "explain": "Re-runs need idempotent writes: upsert, or delete the batch first."},
                 ]},
            ],
            "hints": [
                {"cost": 1, "text": "Ask two questions about each table: can I find what changed (updated_at, a log, or nothing)? And is it small enough to just copy?"},
                {"cost": 1, "text": "For the second round: a missed change is one the next run will never look at again. A double load is a row inserted without removing the old one."},
            ],
            "codex": {"title": "Choosing a load strategy", "text": md("""
                Small table → **full reload**. Big table with reliable updated_at → **incremental**. Deletes, or no reliable updated_at → **CDC**. Immutable events → **append only** (plus dedup).

                Save the watermark **last**, take it **from the data**, write with **upserts**.
            """)},
            "debrief": [("lena", "Perfect. Hmm… Maya's in #incidents again. That's never good.")],
        },
        # ------------------------------------------------------------------ 3.B
        {
            "id": "3.B",
            "type": "boss",
            "title": "Incident: settled bets are missing",
            "skill": "Reliability",
            "xp": 240,
            "coffee": 6,
            "story": [
                ("system", "Thursday, 07:45 · #incidents"),
                ("maya", "🔴 The warehouse says yesterday's GGR was much higher than the bank. And some bets from last week are still 'open' in the warehouse. In the app they were settled days ago."),
                ("sam", "Ugh. Last night the settlement service re-processed old matches. It might have written the match end time into updated_at instead of now() 😬"),
                ("lena", "That's the nightmare: changes with old timestamps land behind our watermark. Our pipeline will never see them. Let's prove it, catch it automatically, and fix the pipeline for good."),
            ],
            "body": md("""
                An incremental load trusts `updated_at`. When the source writes **backdated** timestamps, the changed rows land behind your watermark, and the pipeline skips them forever. Nothing crashes, and no error appears. The numbers are just quietly wrong.

                Two defences work together:

                - **Reconciliation**: regularly compare the source and the warehouse (counts per status, sums of money) and raise an alarm when they disagree.
                - **Re-check what can still change**: bets that are still `open` in the warehouse *will* change one day. On every incremental run, also re-read the source rows for the bets that are open in the warehouse, whatever their `updated_at`.

                **Team trust: 3 points.** A failed check in steps 2 and 3, or a wrong answer in the review, costs one point.
            """),
            "phases": [
                {"title": "Reproduce the bug",
                 "text": "Imitate last night's settlement run. In the VS Code terminal, in the project folder, with `(.venv)` at the start of the line, run `python -m datashift.tools.app_activity --backdated`. Then run your normal incremental load, `python pipelines/ingest_bets.py --incremental`, and run the checks. The game compares every bet in the app with your warehouse.",
                 "check": checks.incident_confirm, "costs_heart": False},
                {"title": "Catch it automatically",
                 "text": md("""
                    You'll write `pipelines/reconcile.py`. It asks the app and the warehouse the same question, compares the two answers, and writes a report: `data/state/reconcile.json`.

                    **1. Ask both sides.** Create the file with this:

                    ```python
                    import json
                    import os

                    from ingest_bets import WAREHOUSE, connect


                    def totals(con, table):
                        rows = con.execute(f'''
                            SELECT status, count(*), sum(payout)
                            FROM {table}
                            GROUP BY status
                        ''').fetchall()
                        result = {}
                        for status, bets, payouts in rows:
                            result[status] = {"bets": bets, "payouts": float(payouts)}
                        return result


                    con = connect(WAREHOUSE)
                    app = totals(con, "pg.public.bets")
                    warehouse = totals(con, "raw.bets")
                    print(app)
                    print(warehouse)
                    ```

                    - `from ingest_bets import …` takes `connect` out of your other script, so you don't have to copy it. The load doesn't start: that's what `if __name__ == "__main__":` is for.
                    - `fetchall()` brings back all rows of the answer. The loop makes a dictionary of them, with one entry for each status.
                    - `float(…)` makes a normal number out of the sum. JSON can't store the exact decimals of a database.

                    Run it in the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

                    ```
                    python pipelines/reconcile.py
                    ```

                    *You should see* two lines, first the app, then the warehouse. Compare them: the warehouse has more bets with `open`, and fewer with `won` and `lost`.

                    **2. Your turn: let the script compare.** Put this in the place of the two `print` lines, and fill in the `if`:

                    ```python
                    differences = []
                    for status in ["open", "won", "lost", "cancelled"]:
                        if …:
                            differences.append({
                                "status": status,
                                "app": app.get(status),
                                "warehouse": warehouse.get(status),
                            })
                    ```

                    When is it a difference? When the two sides don't have the same entry for this status. `app.get(status)` gives you the entry of the app, or `None` if there's no such bet.

                    **3. Write the report.** This goes to the end of the file:

                    ```python
                    report = {"ok": len(differences) == 0, "differences": differences}
                    os.makedirs("data/state", exist_ok=True)
                    with open("data/state/reconcile.json", "w", encoding="utf-8") as file:
                        json.dump(report, file, indent=2)
                    print("ok:", report["ok"])
                    ```

                    `len(differences) == 0` is a question, and its answer is `True` or `False`. `json.dump` writes a dictionary into a file, and `indent=2` puts every entry on its own line, so that people can read it.

                    Run it now, while the warehouse is still wrong.

                    *You should see* `ok: False`. Open the report in VS Code: it says `"ok": false`, and below it stands every status that doesn't match.
                 """),
                 "check": checks.incident_reconcile, "costs_heart": True},
                {"title": "Fix the pipeline",
                 "text": md("""
                    Now change `incremental_load` in `pipelines/ingest_bets.py`, so that this can't happen again. Besides the bets with a new `updated_at`, it should also read every bet that is **still open in the warehouse**. If such a bet is settled now, the upsert replaces it. If it's still open, nothing changes.

                    **Your turn.** You only need a second condition in the query that fills `changes`:

                    - Put it behind `WHERE updated_at > ?`, with `OR`: a bet comes along if **at least one** of the two is true.
                    - It's an `IN` with a query, like in the `DELETE` of task 3.3. This time, the query makes a list of all `bet_id`s in `raw.bets` with the status `open`.

                    Then run your incremental load (not a full one!), and the comparison again:

                    ```
                    python pipelines/ingest_bets.py --incremental
                    python pipelines/reconcile.py
                    ```

                    *You should see* more bets than the last time, and then `ok: True`.

                    **What does it cost?** Postgres can't know which bets are open in *your* warehouse. So DuckDB reads the whole table of the app and compares. For 100,000 bets, that's a moment. With 100 million, you'd load only the changes every hour, and check the open bets once a night.
                 """),
                 "check": checks.incident_repair, "costs_heart": True},
                {"title": "Post-incident review", "quiz": True,
                 "text": "The numbers match the bank again. Time for the review."},
            ],
            "quiz": [
                {"id": "r1", "q": "Why didn't the incremental load see last night's settlements?",
                 "options": ["The pipeline crashed in the night, and nobody looked at the log",
                             "Their `updated_at` was older than the watermark, so it skipped them",
                             "The bets were already in the warehouse, so the upsert didn't touch them",
                             "They were settled after the load, so they come with the next one"],
                 "answer": 1,
                 "explain": "The rows changed, but their timestamp said they were old. An incremental load is only as good as the source's updated_at.",
                 "nudge": "Compare their updated_at with your watermark."},
                {"id": "r2", "q": "Why is a reconciliation job worth having, even with a correct pipeline?",
                 "options": ["It makes the next load faster",
                             "It finds silent differences before people do",
                             "It repairs the source",
                             "It replaces the tests, because it looks at the real data"],
                 "answer": 1,
                 "explain": "Silent data bugs don't crash anything. A regular comparison turns them into an alert.",
                 "nudge": "How did we find out this time?"},
                {"id": "r3", "q": "Why re-check bets that are still open in the warehouse, instead of just running a full reload when something looks wrong?",
                 "options": ["Once a table has a watermark, you can't do a full reload anymore",
                             "Only open bets can still change, so checking them is cheap",
                             "Open bets are worth more than the others, so mistakes there cost more",
                             "A full reload would delete the open bets, because they aren't finished"],
                 "answer": 1,
                 "explain": "Know which rows are still mutable and keep them fresh. A full reload only hides the bug until the next time.",
                 "nudge": "Which bets can still change?"},
            ],
            "hints": [
                {"cost": 1, "text": "A small reconciliation: run `SELECT status, count(*), sum(payout) FROM bets GROUP BY status` on both sides, compare the results in Python, and `json.dump({\"ok\": not diffs, \"differences\": diffs}, f)`. Create `data/state/` if it doesn't exist."},
                {"cost": 2, "text": "Re-checking open bets inside the incremental run:\n\n```sql\nCREATE TEMP TABLE changes AS\nSELECT * FROM pg.public.bets\nWHERE updated_at > ?\n   OR bet_id IN (SELECT bet_id FROM raw.bets WHERE status = 'open');\n```\n\nThen upsert `changes` as before. The watermark is still the largest updated_at in raw.bets.\n\nThis version reads the whole table of the app again: Postgres can't know which bets are open in *your* warehouse, so DuckDB fetches everything and compares. For 100,000 bets, that takes a tenth of a second. With 100 million, you'd fetch only the changes every hour, and re-check the open bets once a night."},
            ],
            "codex": {"title": "Reconciliation and mutable windows", "text": md("""
                **Reconcile** regularly: compare counts and sums between source and copy, and alert on differences. Silent bugs become loud.

                Know which rows can still change (open bets, pending payments) and **re-check them on every run**, whatever their timestamps say. Fix pipelines at the cause, not with full reloads.
            """)},
            "debrief": [
                ("maya", "The warehouse matches the bank again, and now an alarm goes off before I notice anything. That's the dream."),
                ("lena", "Level 3 done 🎉 You built a real ingestion pipeline: full and incremental loads, upserts, a load log and reconciliation. Next: a real cloud warehouse."),
            ],
            "reward_title": "Pipeline Guardian",
        },
    ],
}
