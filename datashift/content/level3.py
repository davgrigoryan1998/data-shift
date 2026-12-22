from ..checks import level3 as checks
from ._md import md

LEVEL = {
    "id": 3,
    "name": "Moving Data",
    "topic": "Full and incremental loads, watermarks, upserts, CDC",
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

                After the run, the new watermark is the largest `updated_at` **in the rows you just loaded**, not the clock time. The clock and the data can disagree, and the data is what counts.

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
                 "options": ["All rows", "Rows with updated_at after 2026-12-01 10:00", "Rows with placed_at after 2026-12-01 10:00", "Rows created today"],
                 "answer": 1,
                 "explain": "The watermark is about changes, not creation. A bet placed last week and settled today has an old placed_at but a new updated_at.",
                 "nudge": "Bets change after they're placed."},
                {"id": "q2", "q": "An open bet is already in the warehouse. Today it was settled, and your incremental run reads it again. What should happen?",
                 "options": ["Insert it again: history is good", "Upsert: replace the old row for that bet_id", "Skip it, it's already there", "Delete the whole table and reload"],
                 "answer": 1,
                 "explain": "Inserting again creates a duplicate bet. An upsert keeps exactly one row per key, with the newest values.",
                 "nudge": "How many rows should one bet have?"},
                {"id": "q3", "q": "After a run, where should the new watermark come from?",
                 "options": ["The clock when the job started", "The largest updated_at among the rows you loaded", "The clock when the job finished", "The number of rows loaded"],
                 "answer": 1,
                 "explain": "Rows can carry timestamps from slightly before or after your clock. The data you actually loaded is the only safe reference.",
                 "nudge": "Which time do you actually know you've loaded?"},
                {"id": "q4", "q": "A player closes their account, and the app deletes their row. Your incremental query uses updated_at. What happens in the warehouse?",
                 "options": ["The row is deleted too", "Nothing: the row stays forever, because a deleted row has no updated_at to find", "The pipeline crashes", "The row gets status 'deleted'"],
                 "answer": 1,
                 "explain": "Incremental queries only see rows that exist. Deletes need CDC, soft deletes (a deleted_at column), or a periodic full comparison.",
                 "nudge": "Can a query find a row that isn't there?"},
                {"id": "q5", "q": "Why is CDC more reliable than `updated_at > watermark`?",
                 "options": ["It's faster to write", "It reads every change from the database's log, including deletes and changes with wrong timestamps", "It doesn't need a database", "It runs only once a day"],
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
                Build an ingestion script that copies the `bets` table from Postgres into a **DuckDB warehouse**: one file, `data/warehouse.duckdb`.

                **In the warehouse**

                - A schema `raw`, with a table `raw.bets`: the nine bet columns, plus two **metadata columns**:
                  - `_loaded_at`: when this row was loaded (UTC)
                  - `_batch_id`: which run loaded it (any id: a number, a timestamp, a UUID)
                - A **load log**, `raw._loads`, with one row per run:

                | column | meaning |
                |---|---|
                | batch_id | the run's id (the same as `_batch_id` in the rows it loaded) |
                | mode | `full` or `incremental` |
                | rows_loaded | how many rows this run loaded |
                | watermark | the newest `updated_at` among the rows loaded so far |
                | loaded_at | when the run finished (UTC) |

                Call it with `python pipelines/ingest_bets.py --full`. Running it twice must give the same `raw.bets` (replace the table's contents, don't add to them).

                ## Plan

                Connect to both databases → create `raw` and `raw._loads` → copy the bets with the two extra columns → log the run with its watermark → run it twice and count the rows.

                **Good to know:** DuckDB allows one writer at a time. If DBeaver has the file open, your script can't write to it, and the game's checks can't read it. Close the connection in DBeaver before running.
            """),
            "objectives": [
                "Write `pipelines/ingest_bets.py` with a `--full` mode. It reads bets from Postgres (settings from `.env`) and writes `raw.bets` in `data/warehouse.duckdb`, with `_loaded_at` and `_batch_id`.",
                "Log every run in `raw._loads`, including the watermark: the largest `updated_at` you loaded.",
                "Run it, then open the warehouse in DBeaver (New connection → DuckDB → the file) and look around. Close the connection afterwards.",
                "Answer the questions in the game, just above **Run checks**: what a full load costs as the data grows, and what the watermark is for.",
            ],
            "check": checks.full_load,
            "questions": [
                {"id": "scale", "q": "Playline will have 500 million bets one day. Why would a full reload every hour stop working?",
                 "options": ["DuckDB can't store more than 100 million rows",
                             "Every run copies every row again, so each run gets slower and more expensive as the table grows, even when only a few thousand rows changed",
                             "Postgres deletes bets after a year",
                             "The watermark would get too big"],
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
                 "options": ["It proves that the load didn't fail",
                             "It remembers how far you've loaded, so the next run can ask only for rows changed after it",
                             "It's the time when the script started",
                             "It counts the rows"],
                 "answer": 1,
                 "explain": "The newest `updated_at` you've loaded is a bookmark. Next run: `WHERE updated_at > watermark`, and you only read what changed. You'll build exactly that in task 3.3.",
                 "nudge": "It's the newest `updated_at` you loaded. What could the *next* run do with that time?"},
            ],
            "hints": [
                {"cost": 1, "text": "DuckDB can read Postgres directly (you did this in Level 2). Attach both databases in one session:\n\n```python\ncon = duckdb.connect(\"data/warehouse.duckdb\")\ncon.execute(\"SET TimeZone = 'UTC'\")\ncon.execute(\"INSTALL postgres; LOAD postgres;\")\ncon.execute(f\"ATTACH '{dsn}' AS pg (TYPE postgres, READ_ONLY)\")\ncon.execute(\"CREATE SCHEMA IF NOT EXISTS raw\")\n```"},
                {"cost": 1, "text": "The load log is a normal table. Create it once with `CREATE TABLE IF NOT EXISTS raw._loads (batch_id VARCHAR, mode VARCHAR, rows_loaded BIGINT, watermark TIMESTAMPTZ, loaded_at TIMESTAMPTZ)`, then `INSERT` one row at the end of every run."},
                {"cost": 2, "text": "A full load in one statement:\n\n```sql\nCREATE OR REPLACE TABLE raw.bets AS\nSELECT *, now() AS _loaded_at, ? AS _batch_id\nFROM pg.public.bets;\n```\n\nThen the watermark is `SELECT max(updated_at) FROM raw.bets`."},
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
                Add an **incremental mode** to your pipeline.

                **1. Make the app do some work.** In your terminal, in the project folder:

                ```
                python -m datashift.tools.app_activity
                ```

                It settles a few hundred open bets (they become `won` or `lost`, with a new `updated_at`) and places a few hundred new ones. Run it as often as you like. It's the only thing in this game that writes to your database, and only when *you* run it.

                **2. Load only what changed.** `python pipelines/ingest_bets.py --incremental` should:

                - read the last watermark from `raw._loads`;
                - read only bets with `updated_at` after it;
                - **upsert** them into `raw.bets`: settled bets replace their old *open* version, new bets are added;
                - give the changed rows the new `_batch_id`, and leave every other row alone;
                - log the run with `mode = 'incremental'` and the new watermark.
            """),
            "objectives": [
                "Run `python -m datashift.tools.app_activity` once, so the app has new activity.",
                "Add `--incremental` to `pipelines/ingest_bets.py`, and run it.",
                "Check in DuckDB: `SELECT _batch_id, count(*) FROM raw.bets GROUP BY 1`. One big old batch, one small new one?",
                "Run the activity and the incremental load a few more times. The warehouse must match the app every time.",
            ],
            "check": checks.incremental,
            "hints": [
                {"cost": 1, "text": "Read the watermark of the **latest** run: `SELECT watermark FROM raw._loads ORDER BY loaded_at DESC LIMIT 1`. (Not `max(watermark)`: one bad run would then poison every run after it, even after a full reload.) Then pull only what changed: `SELECT * FROM pg.public.bets WHERE updated_at > ?`"},
                {"cost": 1, "text": "Duplicates in raw.bets? An insert adds a second row for a bet that already exists. Delete the old versions first, then insert, inside one transaction:\n\n```sql\nBEGIN;\nDELETE FROM raw.bets WHERE bet_id IN (SELECT bet_id FROM changes);\nINSERT INTO raw.bets SELECT * FROM changes;\nCOMMIT;\n```"},
                {"cost": 2, "text": "Or use a real upsert. DuckDB supports `MERGE`:\n\n```sql\nMERGE INTO raw.bets AS t\nUSING changes AS s ON t.bet_id = s.bet_id\nWHEN MATCHED THEN UPDATE SET status = s.status, payout = s.payout, settled_at = s.settled_at,\n     updated_at = s.updated_at, _loaded_at = s._loaded_at, _batch_id = s._batch_id\nWHEN NOT MATCHED THEN INSERT *;\n```\n\n`INSERT OR REPLACE` also works, if raw.bets has a primary key on bet_id."},
            ],
            "codex": {"title": "Watermarks and upserts", "text": md("""
                Incremental run: read the watermark → read rows with `updated_at > watermark` → **upsert** by key → log the run with the **new watermark taken from the data**.

                Upserts (`MERGE`, `ON CONFLICT`, delete-then-insert in one transaction) keep one row per key and make re-runs safe.
            """)},
            "debrief": [("sam", "I've been hammering the app all morning and your warehouse keeps up. Respect 🫡")],
        },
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

                The game runs your file in DuckDB **on your warehouse**, answers the same question from Postgres, and compares. If they differ, maybe your query is wrong. Or maybe your warehouse is stale: run your incremental load first.
            """),
            "objectives": [
                "Write and test the query on your warehouse (DuckDB CLI: `duckdb data/warehouse.duckdb`, or DBeaver).",
                "Save it in `sql/3.4_daily.sql`, close other connections to the warehouse, then press **Run checks**.",
            ],
            "sql": {"file": "sql/3.4_daily.sql", "columns": ["day", "settled_bets", "ggr"]},
            "check": checks.daily_numbers,
            "hints": [
                {"cost": 1, "text": "The UTC day of a timestamp in DuckDB: `strftime(settled_at, '%Y-%m-%d')`. The game sets `TimeZone = 'UTC'` before running your file. Do the same at the top of your file when you test."},
                {"cost": 1, "text": "Find the first day in a CTE: `SELECT date_trunc('day', max(settled_at)) - INTERVAL 13 DAY AS since FROM raw.bets WHERE status IN ('won', 'lost')`."},
            ],
            "codex": {"title": "Event time vs. processing time", "text": md("""
                A bet has many times: **placed_at**, **settled_at**, **updated_at**, **_loaded_at**. Reports must say which one they use.

                Money usually follows the **settlement** (when the result is known). Pipelines follow **updated_at** (when the row changed). Mixing them up gives numbers that change every time you look.
            """)},
            "debrief": [("maya", "Fourteen days, settled date, UTC, to the cent. The board will love this.")],
        },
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
                 "text": "Imitate last night's settlement run: `python -m datashift.tools.app_activity --backdated`. Then run your normal incremental load, and run the checks. The game compares every bet in the app with your warehouse.",
                 "check": checks.incident_confirm, "costs_heart": False},
                {"title": "Catch it automatically",
                 "text": "Write `pipelines/reconcile.py`. It compares the app and the warehouse (at least: counts per status, and the sum of payouts) and writes `data/state/reconcile.json` with `\"ok\": true` or `false` and the differences it found. Run it now, while the warehouse is still wrong. It must say `false`.",
                 "check": checks.incident_reconcile, "costs_heart": True},
                {"title": "Fix the pipeline",
                 "text": "Change the incremental mode: besides `updated_at > watermark`, also re-read every bet that is **still open in the warehouse**, and upsert it. Run your incremental load (not a full reload!), then run `reconcile.py` again. Everything must match, and the report must say `\"ok\": true`.",
                 "check": checks.incident_repair, "costs_heart": True},
                {"title": "Post-incident review", "quiz": True,
                 "text": "The numbers match the bank again. Time for the review."},
            ],
            "quiz": [
                {"id": "r1", "q": "Why didn't the incremental load see last night's settlements?",
                 "options": ["The pipeline crashed", "Their updated_at was older than the watermark, so `updated_at > watermark` skipped them", "DuckDB lost the rows", "The bets were deleted"],
                 "answer": 1,
                 "explain": "The rows changed, but their timestamp said they were old. An incremental load is only as good as the source's updated_at.",
                 "nudge": "Compare their updated_at with your watermark."},
                {"id": "r2", "q": "Why is a reconciliation job worth having, even with a correct pipeline?",
                 "options": ["It makes loads faster", "Sources change and break assumptions. Reconciliation finds silent differences before people do", "Auditors require JSON files", "It replaces the pipeline"],
                 "answer": 1,
                 "explain": "Silent data bugs don't crash anything. A regular comparison turns them into an alert.",
                 "nudge": "How did we find out this time?"},
                {"id": "r3", "q": "Why re-check bets that are still open in the warehouse, instead of just running a full reload when something looks wrong?",
                 "options": ["Full reloads are illegal", "Open bets are the rows that can still change. Re-checking them every run is cheap and fixes the problem at the source, and full reloads get slower every day", "Open bets are more valuable", "DuckDB can't do full reloads"],
                 "answer": 1,
                 "explain": "Know which rows are still mutable and keep them fresh. A full reload only hides the bug until the next time.",
                 "nudge": "Which bets can still change?"},
            ],
            "hints": [
                {"cost": 1, "text": "A small reconciliation: run `SELECT status, count(*), sum(payout) FROM bets GROUP BY status` on both sides, compare the results in Python, and `json.dump({\"ok\": not diffs, \"differences\": diffs}, f)`. Create `data/state/` if it doesn't exist."},
                {"cost": 2, "text": "Re-checking open bets inside the incremental run:\n\n```sql\nCREATE TEMP TABLE changes AS\nSELECT * FROM pg.public.bets\nWHERE updated_at > ?\n   OR bet_id IN (SELECT bet_id FROM raw.bets WHERE status = 'open');\n```\n\nThen upsert `changes` as before. The watermark is still the largest updated_at in raw.bets."},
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
