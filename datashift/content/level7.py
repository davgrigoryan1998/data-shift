from ..checks import level7 as checks
from ._md import md

LEVEL = {
    "id": 7,
    "name": "Data Quality and Incidents",
    "topic": "Freshness, volume checks, test severity, quarantine, incident response",
    "book": "Fundamentals of Data Engineering, Ch. 2 (DataOps) and Ch. 9",
    "stage": "Playline grows: 250 people · 1,000,000 players",
    "blurb": "The pipeline runs every hour. Now make sure what it delivers is right: notice stale data, missing days and strange rows before Finance does, and handle the incident calmly when you don't.",
    "missions": [
        # ------------------------------------------------------------------ 7.1
        {
            "id": "7.1",
            "type": "lore",
            "title": "Data you can trust",
            "skill": "Reliability",
            "xp": 40,
            "coffee": 2,
            "story": [
                ("system", "Monday, 09:30 · #data-team"),
                ("maya", "Honest question: when the dashboard says €41,200 GGR for Saturday, can I trust it? Last month a number was wrong for a week and I found it, not you."),
                ("lena", "Fair. That's the worst way to find a problem. Let's make sure we find them first, and know exactly what \"right\" means."),
            ],
            "body": md("""
                ## Quality has dimensions

                "The data is bad" isn't a bug report. Say **which** kind of bad:

                - **Freshness**: is it recent enough? (Saturday's numbers on Monday morning, not Friday's.)
                - **Completeness**: is everything there? (Every day, every country, every bet.)
                - **Uniqueness**: is each thing there once? (No bet counted twice.)
                - **Validity**: do values follow the rules? (A status is won, lost, open or cancelled. A bet is settled *after* it was placed.)
                - **Consistency**: does the same number agree everywhere? (The warehouse and the app agree on yesterday's GGR.)
                - **Accuracy**: does it match the real world? (The hardest one: you usually check it against another source, like the bank.)

                ## Four signals to watch

                Nobody can read a million rows every morning. So data teams watch four signals on every important table. Here they are for a made-up table of bets, on a Monday at 8:00. The bars are the last seven days:

                ```lesson
                signals
                ```

                **Try it:** press the problems, one after the other. Before you read the sentence below the signals, say which kind of bad it is.

                **How to read it:** each signal answers one question.

                1. **Freshness**: when did data last arrive? (Task 7.2)
                2. **Volume**: did about as many rows arrive as usual? (Task 7.3)
                3. **Schema**: did columns or types change? (Your contract in 5.B)
                4. **Distribution**: do the values look normal? (Task 7.4)

                The last problem in the list is the reason why signals aren't enough. They look at the whole table, and a **test** looks at every row. You need both.

                ## Promises: SLI, SLO, SLA

                - **SLI** (indicator): what you measure. *Hours since the last successful load.*
                - **SLO** (objective): your target. *Under 2 hours, 99% of the time.*
                - **SLA** (agreement): the promise to your users, with consequences. *Finance has yesterday's numbers by 07:00.*

                ## Data downtime

                **Data downtime** is the time when data is wrong, missing or late. It's *time to detect* plus *time to fix*. In this example, a load breaks on Monday at 3:00:

                ```lesson
                downtime
                ```

                **Try it:** change only one of the two answers, and then only the other one. Which one saves more hours? And when is the promise to Finance kept?

                **How to read it:** checks and alerts cut the time to detect, and good habits cut the time to fix. The worst incidents are the ones that your users find before you do.

                ## Warn or stop?

                Not every problem should stop the pipeline. A bet settled before it was placed is impossible: **stop**, and keep yesterday's correct numbers. A 60× jackpot is rare but real: **warn**, and let a human look. Choosing the severity is part of writing the check.

                ## When it still goes wrong

                An **incident** has a **severity** (how bad, how urgent), one person who **leads** it, early and honest **updates** for the people affected, a **fix**, and afterwards a **blameless post-incident review**: what happened, why, and what changes so it can't happen the same way again. Blameless means you look for causes in the system, not for a person to blame.
            """),
            "objectives": [],
            "quiz": [
                {"id": "q1", "q": "Every bet appears twice in fct_bets. Which dimension of quality is broken?",
                 "options": ["Freshness", "Uniqueness", "Validity", "Accuracy"],
                 "answer": 1,
                 "explain": "Each bet must be there exactly once. Duplicates break uniqueness, and every sum after them.",
                 "nudge": "How many times should each bet be there?"},
                {"id": "q2", "q": "Which one is an SLO?",
                 "options": ["The number of hours since the last load that worked",
                             "99% of the time, the warehouse is less than 2 hours old",
                             "Finance gets some money back when the report comes late",
                             "Someone looks at the dashboard every morning before 9"],
                 "answer": 1,
                 "explain": "An SLO is your target for an indicator (SLI). The SLA is the promise to users, with consequences.",
                 "nudge": "One option is a measurement, one is a target, one is a promise with consequences."},
                {"id": "q3", "q": "Your checks find a problem 6 hours after it starts, and the fix takes 2 hours. Finance found the last one after 5 days. What did the checks improve?",
                 "options": ["The time that you need to repair a problem",
                             "The time until you notice a problem",
                             "The number of problems that happen in a month",
                             "The number of rows that are wrong when a problem happens"],
                 "answer": 1,
                 "explain": "Data downtime = time to detect + time to fix. Going from 5 days to 6 hours to detect is a huge cut.",
                 "nudge": "Which part of the downtime got shorter?"},
                {"id": "q4", "q": "Which problem should **stop** the pipeline instead of only warning?",
                 "options": ["A player won 60 times the stake", "Bets settled before they were placed",
                             "Saturday has 8% more bets than Friday", "A new game appeared"],
                 "answer": 1,
                 "explain": "It's impossible, so the data is wrong. Stopping keeps the last correct numbers on the dashboard. The others are unusual, not impossible.",
                 "nudge": "Which one can never be true in the real world?"},
                {"id": "q5", "q": "What does \"blameless\" mean in a post-incident review?",
                 "options": ["Nobody writes down what happened, so that nobody has to feel bad",
                             "You look for causes in the system and processes, not for a person to punish",
                             "The manager says sorry to everybody, so that the team can go on working",
                             "There's only a review if the same person made the mistake twice"],
                 "answer": 1,
                 "explain": "People make mistakes in every system. Ask why the system let the mistake through, and fix that. Blame only teaches people to hide problems.",
                 "nudge": "What do people do with their mistakes when they'll be punished for them?"},
            ],
            "hints": [],
            "codex": {"title": "Data quality", "text": md("""
                **Dimensions**: freshness, completeness, uniqueness, validity, consistency, accuracy.

                **Four signals**: freshness, volume, schema, distribution.

                **SLI** = what you measure, **SLO** = your target, **SLA** = the promise to users. **Data downtime** = time to detect + time to fix.

                **Stop** on the impossible, **warn** on the unusual. Incidents: severity, one lead, updates, fix, **blameless** review.
            """)},
            "debrief": [("lena", "Let's start with the simplest signal of all: is the data even fresh?")],
        },
        # ------------------------------------------------------------------ 7.2
        {
            "id": "7.2",
            "type": "field",
            "title": "Is the data fresh?",
            "skill": "Reliability",
            "xp": 90,
            "coffee": 3,
            "story": [
                ("system", "Monday, 11:05 · #data-team"),
                ("maya", "The dashboard shows Friday. Again. It's Monday 11:00 🙃"),
                ("lena", "Docker Desktop updated itself on Saturday and didn't start Airflow again. Nothing failed, so nothing alerted us: the pipeline simply didn't run."),
                ("lena", "An alert on failure can't catch a pipeline that never starts. We need a check that asks a different question: **when did data last arrive?**"),
            ],
            "body": md("""
                dbt can check this for you: **source freshness**. You tell dbt which column holds the load time, and how old is too old. `dbt source freshness` then answers **PASS**, **WARN** or **ERROR**.

                ## Which time?

                Your load log, `raw._loads`, gets one row **every time the pipeline runs**, with `loaded_at`. That's the pipeline's heartbeat.

                Why not the newest `_loaded_at` in `raw.bets`? Because a quiet hour (03:00, nobody betting) loads 0 rows. Then nothing in `raw.bets` changes, and the check would cry wolf although the pipeline is healthy. The load log has a row even when 0 rows were loaded.

                ## Step 1. Declare the load log as a source

                In VS Code, open `dbt/models/staging/_sources.yml` and add `_loads` to the tables of your `raw` source:

                ```yaml
                version: 2
                sources:
                  - name: raw
                    schema: raw
                    tables:
                      - name: bets
                      - name: players
                      - name: games
                      - name: _loads
                        loaded_at_field: loaded_at
                        freshness:
                          warn_after: {count: 2, period: hour}
                          error_after: {count: 6, period: hour}
                ```

                Keep everything else you already have in that file (descriptions, tests). Only the `_loads` entry is new.

                **What it means:** the load log is older than 2 hours → WARN. Older than 6 hours → ERROR. (`{count: 2, period: hour}` is the short way to write two YAML settings in one line.)

                ## Step 2. Run the pipeline once

                Make sure there's a fresh row in the load log. In the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

                ```
                python pipelines/ingest_bets.py --incremental
                ```

                *You should see:* your script's usual message. It adds one row to `raw._loads`. (If Airflow from Level 6 is running, it does this every hour anyway.)

                Close DBeaver's connection to the warehouse first, if it's open. DuckDB allows one writer at a time. For the same reason, switch your DAG off while you work on this level.

                ## Step 3. Check freshness

                In the same terminal, go into the `dbt` folder and run the check:

                ```
                cd dbt
                dbt source freshness
                ```

                *You should see:*

                ```
                1 of 1 START freshness of raw._loads ............ [RUN]
                1 of 1 PASS freshness of raw._loads ............. [PASS in 0.03s]
                ```

                **How to read it:** PASS means the last load was less than 2 hours ago. WARN means 2 to 6 hours, ERROR more than 6 hours. dbt also writes the result to `dbt/target/sources.json`, which is what the game reads.

                ## Step 4. See it go red

                A check that never fails proves nothing. In `_sources.yml`, change `warn_after` to `{count: 1, period: minute}`, wait a minute, and run `dbt source freshness` again.

                *You should see:* `WARN freshness of raw._loads`. The data didn't change, only your limit did.

                Now change it back to 2 hours and run the check once more, so it's green again. Then go back to the project folder with `cd ..`.

                ## Step 5. One question, then the checks

                Did dbt show you an error? [Paste the text here](#error), and the game tells you what it means.
            """),
            "objectives": [
                "`raw._loads` is a source in `_sources.yml`, with `loaded_at_field: loaded_at`.",
                "It has `warn_after` and `error_after` limits.",
                "`dbt source freshness` says PASS (or WARN) for `raw._loads`.",
                "You answered the questions in the steps.",
            ],
            "check": checks.freshness,
            "questions": [
                {"id": "quiet", "q": "Why check the load log, and not the newest `_loaded_at` in `raw.bets`?",
                 "options": ["The load log is much smaller, so the check is faster and costs less",
                             "In a quiet hour, no bets come in, although the pipeline works",
                             "dbt can only check the freshness of tables whose names start with `_`",
                             "`_loaded_at` is written by the app, so it can be wrong"],
                 "answer": 1,
                 "explain": "Freshness should measure the thing you promise: *the pipeline ran*. At 03:00 nobody bets, and that's not an incident.",
                 "nudge": "What happens to `raw.bets` in an hour when nobody places or settles a bet?"},
                {"id": "warn", "q": "dbt says **WARN** for `raw._loads`. What does that mean?",
                 "options": ["The pipeline has stopped",
                             "The last load was more than 2 hours ago, but less than 6",
                             "Some rows in the last load are strange, and you should look at them",
                             "dbt couldn't read the table, so it doesn't know how old it is"],
                 "answer": 1,
                 "explain": "WARN and ERROR are your two limits. Freshness only measures time. It says nothing about whether the rows are right.",
                 "nudge": "Look at your two limits in `_sources.yml`."},
                {"id": "outside", "q": "Airflow's scheduler is down all weekend. Your freshness check runs as a task **inside** the same Airflow DAG. What happens?",
                 "options": ["It fails, and sends an alert as soon as the data is too old",
                             "Nothing: the check doesn't run either",
                             "It runs once on Monday morning, and tells you about the whole weekend",
                             "It runs anyway"],
                 "answer": 1,
                 "explain": "A watchdog can't live inside the thing it watches. Real teams run freshness from a separate scheduler, the BI tool, or a monitoring service. Here, you run it by hand or from another schedule.",
                 "nudge": "If nothing in Airflow runs, does a task in Airflow run?"},
            ],
            "codex": {"title": "Source freshness", "text": md("""
                In `_sources.yml`: `loaded_at_field` (which column is the load time) and `freshness:` with `warn_after` and `error_after`. Run `dbt source freshness`: PASS, WARN or ERROR, saved in `target/sources.json`.

                Measure the **pipeline's heartbeat** (a load log), not the business activity, or quiet hours cry wolf. And run the check **outside** the pipeline it watches.
            """)},
            "debrief": [("maya", "So next time the warehouse is stale, you'll know before my coffee is ready? Deal ☕")],
        },
        # ------------------------------------------------------------------ 7.3
        {
            "id": "7.3",
            "type": "sql",
            "title": "Where did the bets go?",
            "skill": "SQL",
            "xp": 90,
            "coffee": 3,
            "story": [
                ("priya", "Weird one: last Tuesday had about half the usual bets on the dashboard. I only saw it because I was looking for something else."),
                ("sam", "Ah. A deploy broke bet logging for a few hours that day. Sorry 😬"),
                ("lena", "Freshness was fine: data arrived, just not enough of it. That's a **volume** problem. Let's write a check that compares each day with the days before it."),
            ],
            "body": md("""
                Write a query that finds the days with far too few bets. It reads your warehouse (`raw.bets`) and returns these columns, for the last 30 days, sorted by day:

                | column | meaning |
                |---|---|
                | day | the UTC date of `placed_at`, as text `YYYY-MM-DD` |
                | bets | bets placed that day |
                | avg_prev_7 | the average of `bets` over the 7 calendar days **before** this day, rounded to 2 decimals. Days without bets aren't counted. Empty (NULL) if there are no earlier days |
                | is_drop | `true` if `bets` is less than half of `avg_prev_7`, otherwise `false` (also if `avg_prev_7` is empty) |

                "The last 30 days" means days after (the newest day − 30), like in task 4.3.

                ## Step 1. See it on paper

                The same rule, with 3 days instead of 7:

                | day | bets | average of the 3 days before | half of it | drop? |
                |---|---|---|---|---|
                | Mon | 100 | | | no |
                | Tue | 110 | 100 | 50 | no |
                | Wed | 90 | 105 | 52.5 | no |
                | Thu | 45 | 100 | 50 | **yes** |
                | Fri | 105 | 81.67 | 40.83 | no |

                **Why isn't the day itself in its average?** Try it with Thursday: the average of 100, 110, 90 and 45 is 86.25, and half of that is 43. Now 45 isn't a drop any more. The bad day pulled its own limit down, and hid itself.

                ## Step 2. One row per day

                In the VS Code terminal, in the project folder, run `duckdb -readonly data/warehouse.duckdb`. Then switch to UTC, so your days are the same as the game's:

                ```sql
                SET TimeZone = 'UTC';
                ```

                **Your turn.** Create `sql/7.3_volume.sql` in VS Code, and write a query with one row per day: the date of `placed_at`, and the number of bets. It's like step 2 of task 4.3, but here **every** bet counts, also the open and cancelled ones. Run it at the DuckDB prompt:

                ```
                .read sql/7.3_volume.sql
                ```

                *You should see* one row for each day in your data, with similar numbers on days close to each other.

                ## Step 3. An average that skips today

                In task 4.3, the frame ended at `CURRENT ROW`. Here it ends one day earlier:

                ```sql
                avg(bets) OVER (ORDER BY day RANGE BETWEEN INTERVAL 7 DAY PRECEDING AND INTERVAL 1 DAY PRECEDING)
                ```

                **How to read it:** sort by day, and take every row from 7 days ago up to yesterday.

                **Your turn.** Put your query into a `WITH` block called `daily`, and calculate this average in a second block. Look at the result with `SELECT *`: on the very first day, the average is empty, because there's nothing before it.

                ## Step 4. The flag, and the last 30 days

                In the last `SELECT`:

                1. Compare: `bets < 0.5 * …`. On a day without an average, this gives NULL, not `false`. `coalesce(…, false)` replaces a NULL with `false`.
                2. Round the average, turn the day into text with `strftime`, and keep only the last 30 days, like in task 4.3.

                *You should see* 30 rows, and `false` in nearly all of them. Now look at the **newest** day. Is it a drop? Think about why, before you answer the question.

                ## Step 5. Close it and run the checks

                Type `.quit`, then press **Run checks**. The game compares your result with the same numbers from the app's database. If they're different, load first: `python pipelines/ingest_bets.py --incremental`.
            """),
            "objectives": [
                "**Steps 2–4:** `sql/7.3_volume.sql` reads `raw.bets` in your warehouse, and returns the last 30 days, sorted by day.",
                "The columns are exactly `day`, `bets`, `avg_prev_7` and `is_drop`.",
                "**Step 5:** you've answered the questions in the steps, and all checks are green.",
            ],
            "sql": {"file": "sql/7.3_volume.sql", "columns": ["day", "bets", "avg_prev_7", "is_drop"]},
            "check": checks.volume,
            "questions": [
                {"id": "today", "q": "Your query flags the **newest** day as a drop. What's the most likely reason?",
                 "options": ["Something in the app is broken right now, and nobody can place a bet",
                             "The newest day isn't over yet, and the others are full days",
                             "A `RANGE` frame doesn't work on the last row, because nothing comes after it",
                             "The time zone is wrong, so some of the bets belong to tomorrow"],
                 "answer": 1,
                 "explain": "The classic false alarm of volume checks. Compare only complete days, or compare the same hours (today until 10:00 with last week until 10:00).",
                 "nudge": "How much of the newest day has already happened when you run the query?"},
                {"id": "baseline", "q": "Why compare with the 7 days before, and not with the average of the whole year?",
                 "options": ["It's faster to calculate",
                             "Playline grows, so last week is the fairer comparison",
                             "A year has bank holidays, and an average can't work with those",
                             "The 7 days before always have the same number of bets as today"],
                 "answer": 1,
                 "explain": "A growing business makes old averages too low, so drops hide. A recent window (often the same weekday in earlier weeks) follows the business.",
                 "nudge": "Playline had 5,000 players a year ago, and has many more now. What does that do to a yearly average?"},
                {"id": "frame", "q": "What would go wrong with `ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING` instead of the RANGE frame?",
                 "options": ["Nothing: both of them look at the 7 days before the current one",
                             "If a day has no bets, there's no row for it, so it goes back too far",
                             "`ROWS` can't be used together with `avg()`, so the query stops with an error",
                             "`ROWS` includes the current day, so a drop would hide itself"],
                 "answer": 1,
                 "explain": "ROWS counts rows, RANGE counts days. When a whole day is missing (exactly the outage you want to catch), only RANGE still means \"the last 7 days\".",
                 "nudge": "What's in the table for a day when nobody placed a bet?"},
            ],
            "codex": {"title": "Volume checks", "text": md("""
                Compare each period with a **recent baseline** that doesn't include the period itself: `RANGE BETWEEN INTERVAL 7 DAY PRECEDING AND INTERVAL 1 DAY PRECEDING`.

                Watch for the **incomplete current period** (a false alarm) and use **RANGE**, not ROWS, so missing days don't stretch the window.
            """)},
            "debrief": [("priya", "I ran it on last month: Tuesday lights up, and so does today, because it's only 10:00. Got it: complete days only.")],
        },
        # ------------------------------------------------------------------ 7.4
        {
            "id": "7.4",
            "type": "field",
            "title": "Warn or stop?",
            "skill": "Reliability",
            "xp": 90,
            "coffee": 3,
            "story": [
                ("daniel", "A player won 60 times their stake last night. Three of them, actually. Real jackpots, or a bug? Either way, I want to know the same day."),
                ("lena", "Rare isn't wrong. If a test like that **stops** the pipeline, a lucky night breaks every dashboard. So this test should only **warn**, and keep the suspicious rows where Daniel can look at them."),
            ],
            "body": md("""
                Every dbt test has a **severity**:

                - **error** (the default): the test fails, and `dbt build` **skips every model that depends on the tested model**. The warehouse keeps the previous, correct version. This is a **circuit breaker**.
                - **warn**: dbt prints a warning and goes on. Nothing is skipped.

                And with **`store_failures`**, dbt saves the rows a test found in a table in your warehouse, so you can look at them instead of re-running the test's SQL.

                ## Step 1. Save failing rows

                Open `dbt/dbt_project.yml` and add this at the end (no indentation: it's a top-level key):

                ```yaml
                data_tests:
                  +store_failures: true
                ```

                Now every test saves what it finds, in a schema called `main_dbt_test__audit`.

                ## Step 2. A test that only warns

                Create `dbt/tests/suspicious_payouts.sql`:

                ```sql
                {{ config(severity='warn') }}

                -- Won bets that paid more than 20 times the stake. Possible, but rare: a human should look.
                select bet_id, player_id, stake, payout, settled_at
                from {{ ref('stg_bets') }}
                where status = 'won' and payout > 20 * stake
                ```

                **How to read it:** `{{ config(…) }}` holds settings for this one file. dbt reads this line and takes it out, so it never reaches DuckDB. And a singular test passes when it returns **no rows**.

                ## Step 3. Let the jackpots happen

                In the VS Code terminal, in the **project folder** (not in `dbt`), with `(.venv)` at the start of the line:

                ```
                python -m datashift.tools.app_activity --jackpots
                ```

                *You should see:* `Playline app activity done. 3 players hit a jackpot: their bets paid 60 times the stake (bet ids …).`

                The jackpots are only in the app's database now. dbt reads the warehouse, so it can't see them yet. Load them:

                ```
                python pipelines/ingest_bets.py --incremental
                ```

                ## Step 4. Build

                In the same terminal:

                ```
                cd dbt
                dbt build
                ```

                *You should see,* among the other lines:

                ```
                WARN 3 suspicious_payouts ........................ [WARN 3 in 0.05s]
                Done. PASS=23 WARN=1 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=24
                ```

                **How to read it:** `WARN 3` means the test found 3 rows. `ERROR=0` and `SKIP=0`: nothing was stopped. Your `PASS` number may be different, and you may see more than 3 warnings if your own data already had big wins.

                *No WARN?* Then the test found nothing, so the jackpots aren't in the warehouse. Go back to step 3 and check the load.

                ## Step 5. Look at what was saved

                Above the last line, dbt also shows you where the rows are: `See test failures: select * from …`. In the same terminal, go back to the project folder and open the warehouse:

                ```
                cd ..
                duckdb -readonly data/warehouse.duckdb
                ```

                ```sql
                SELECT * FROM main_dbt_test__audit.suspicious_payouts;
                ```

                *You should see:* the jackpot bets, with their stakes and payouts. That's the list Daniel gets. Close the terminal's DuckDB with `.quit`.

                ## Step 6. Run the checks

                Did dbt show you an error? [Paste the text here](#error), and the game tells you what it means.
            """),
            "objectives": [
                "`store_failures` is on for every test (`data_tests: +store_failures: true` in `dbt_project.yml`).",
                "A singular test `suspicious_payouts` with severity **warn**.",
                "After the jackpots and a load, `dbt build` shows WARN for it, and no errors.",
                "Its rows are saved in the warehouse.",
                "You answered the questions in the steps.",
            ],
            "check": checks.severity,
            "questions": [
                {"id": "skip", "q": "A test with severity **error** on `stg_bets` fails during `dbt build`. What happens to `fct_bets`?",
                 "options": ["dbt builds it anyway, and marks the bad rows, so that you find them later",
                             "dbt skips it, so the warehouse keeps the previous version, built from good data",
                             "dbt deletes it, so that nobody can read wrong numbers",
                             "dbt builds it without the bad rows, and shows a warning"],
                 "answer": 1,
                 "explain": "That's the circuit breaker: bad data stops at the test, and everything downstream keeps its last good version until someone fixes the cause.",
                 "nudge": "`fct_bets` depends on `stg_bets`. What does dbt do with children of a failed test?"},
                {"id": "which", "q": "Which check should only **warn**?",
                 "options": ["A bet_id appears twice",
                             "A won bet paid 60 times its stake",
                             "A bet's status is 'banana'",
                             "A bet belongs to a player who doesn't exist"],
                 "answer": 1,
                 "explain": "The other three are impossible, so they should stop the pipeline. A huge win is unusual but real, so a human should look, without blocking everyone else.",
                 "nudge": "Three of these can never be true. One is just surprising."},
                {"id": "store", "q": "What does `store_failures` give you?",
                 "options": ["The tests run faster, because they only look at the rows that failed last time",
                             "The rows a test found, saved in a warehouse table, so you can see exactly which bets are affected",
                             "A list of all the tests that have failed since the beginning",
                             "An email with the name of the test and the number of rows"],
                 "answer": 1,
                 "explain": "\"The test failed\" starts an investigation. A table of the exact bad rows finishes it much faster, and you can share it.",
                 "nudge": "Where did you find the jackpot bets?"},
            ],
            "codex": {"title": "Severity and stored failures", "text": md("""
                **severity: error** (default): a failing test makes `dbt build` **skip** everything downstream, so the last good version stays: a circuit breaker. **severity: warn**: report and go on. `warn_if` / `error_if` (like `'>10'`) set limits on how many rows are acceptable.

                **store_failures**: the rows a test found are saved in `<schema>_dbt_test__audit.<test name>`.
            """)},
            "debrief": [("daniel", "Three real jackpots, I checked with the casino provider. And I got the list before lunch. Perfect.")],
        },
        # ------------------------------------------------------------------ 7.5
        {
            "id": "7.5",
            "type": "puzzle",
            "title": "Triage",
            "skill": "Reliability",
            "xp": 50,
            "coffee": 2,
            "story": [
                ("lena", "When five things go wrong at once, you need two answers fast: **what kind** of problem is it, and **how urgent** is it?"),
            ],
            "body": "Click a card, then click where it belongs. Submit when every card is placed. Wrong cards go back to the pile.",
            "puzzle": [
                {"title": "Which dimension?",
                 "categories": ["Freshness", "Completeness", "Uniqueness", "Validity"],
                 "items": [
                     {"id": "a", "text": "The dashboard still shows Friday on Monday", "answer": "Freshness",
                      "explain": "Data arrived too late, or not at all."},
                     {"id": "b", "text": "Brazil is missing from the country report", "answer": "Completeness",
                      "explain": "Something that should be there isn't."},
                     {"id": "c", "text": "Bet 81,204 appears twice in fct_bets", "answer": "Uniqueness",
                      "explain": "Each bet must be there exactly once."},
                     {"id": "d", "text": "A bet was settled before it was placed", "answer": "Validity",
                      "explain": "The values break a rule that's always true."},
                     {"id": "e", "text": "Tuesday has half the usual bets", "answer": "Completeness",
                      "explain": "A volume drop: rows that should be there are missing."},
                     {"id": "f", "text": "A bet's status is 'WON ' with a space", "answer": "Validity",
                      "explain": "Not one of the allowed values."},
                     {"id": "g", "text": "The partner sends the same round twice", "answer": "Uniqueness",
                      "explain": "Duplicates, like the re-sent lines in task 2.6."},
                     {"id": "h", "text": "The warehouse load log's last row is 9 hours old", "answer": "Freshness",
                      "explain": "The pipeline's heartbeat stopped."},
                 ]},
                {"title": "How urgent?",
                 "categories": ["SEV-1: drop everything", "SEV-2: fix today", "SEV-3: plan it"],
                 "items": [
                     {"id": "a", "text": "The responsible-gaming report that the regulator reads every morning is empty", "answer": "SEV-1: drop everything",
                      "explain": "Legal duty, and players' safety. Everyone who's needed joins now."},
                     {"id": "b", "text": "Finance's GGR is double-counted, and the month-end report goes out tomorrow", "answer": "SEV-1: drop everything",
                      "explain": "Wrong money numbers about to leave the company."},
                     {"id": "c", "text": "The freshness check warns: the last load was 3 hours ago", "answer": "SEV-2: fix today",
                      "explain": "Late, not wrong yet. Find out why before it becomes an error."},
                     {"id": "d", "text": "Three jackpots need a human to look at them", "answer": "SEV-2: fix today",
                      "explain": "Probably fine, but someone must confirm it today."},
                     {"id": "e", "text": "A rarely used dashboard has a misspelled column name", "answer": "SEV-3: plan it",
                      "explain": "Annoying, harmless. Put it in the backlog."},
                     {"id": "f", "text": "dbt's docs are a month out of date", "answer": "SEV-3: plan it",
                      "explain": "Worth fixing, not urgent."},
                 ]},
            ],
            "hints": [],
            "codex": {"title": "Triage", "text": md("""
                First name the **dimension** (freshness, completeness, uniqueness, validity…), then the **severity**: SEV-1 when wrong numbers leave the company, legal duties or players are at risk; SEV-2 when it must be fixed today; SEV-3 for the backlog.
            """)},
            "debrief": [("lena", "Good instincts. You'll need them on Thursday.")],
        },
        # ------------------------------------------------------------------ 7.B
        {
            "id": "7.B",
            "type": "boss",
            "title": "Incident: settled before it started",
            "skill": "Reliability",
            "xp": 280,
            "coffee": 6,
            "story": [
                ("system", "Thursday, 10:40 · #incidents"),
                ("maya", "🔴 Last week's GGR changed overnight. I sent last week's numbers to the regulator on Monday. Which ones are right??"),
                ("sam", "We moved the settlement service to new servers yesterday. One of them… had its clock set wrong. It's fixed now, but some bets were settled with times from before they were placed. Sorry 😓"),
                ("lena", "I'll lead this one. Two jobs: **protect the numbers** that people already use, and **keep the bad rows visible** until they're corrected. We never delete evidence."),
            ],
            "body": md("""
                A bet settled before it was placed is **impossible**. But every value is a valid timestamp, so no type or `not_null` test notices. And because `settled_at` is in the past, the GGR of those bets lands on **earlier days**, so numbers that were already reported change.

                **The plan**

                1. A test that **stops** the pipeline when this happens, so `fct_bets` keeps its last correct version.
                2. A **quarantine**: the bad bets go to their own table, with a reason. `fct_bets` gets only valid bets. Nothing is deleted, nothing is silently lost, and a warning stays on until the app team corrects the data.
                3. A blameless review.

                **Team trust: 3 points.** A failed check in step 2, or a wrong answer in the review, costs one point.
            """),
            "phases": [
                {"title": "Let the pipeline stop itself",
                 "text": md("""
                    Create `dbt/tests/settled_after_placed.sql`. It has no `config`, so its severity is **error**, the default:

                    ```sql
                    -- Impossible: a bet settled before it was placed.
                    select bet_id, placed_at, settled_at
                    from {{ ref('stg_bets') }}
                    where settled_at < placed_at
                    ```

                    Now reproduce the incident: some bets get a wrong time in the app, then you load them, then you build. In the VS Code terminal, in the **project folder**, with `(.venv)` at the start of the line:

                    ```
                    python -m datashift.tools.app_activity --clock-bug
                    python pipelines/ingest_bets.py --incremental
                    cd dbt
                    dbt build
                    ```

                    *You should see:* `FAIL 25 settled_after_placed`, and further down `SKIP relation main.fct_bets`.

                    **How to read it:** 25 bets are impossible, so the test fails, and dbt doesn't build anything on top of `stg_bets`. That **SKIP** is the good news: `fct_bets` still has yesterday's correct numbers. Then run the checks.
                 """),
                 "check": checks.incident_stopped, "costs_heart": False},
                {"title": "Quarantine the bad rows",
                 "text": md("""
                    You need three changes. All the files are in the `dbt` folder.

                    **1. The quarantine.** Create `models/marts/bets_quarantine.sql`. It takes the impossible bets from `stg_bets`: the ones where `settled_at < placed_at`. Keep all their columns, and add one more, `reason`, with the text `'settled before placed'`.

                    **2. Only valid bets in the fact table.** Add this line at the end of `models/marts/fct_bets.sql`:

                    ```sql
                    where settled_at is null or settled_at >= placed_at
                    ```

                    The `is null` part matters. Open bets have an empty `settled_at`, and a comparison with an empty value is never true. Without that part, all the open bets would disappear.

                    Your test from step 1 has a new job now: it guards the clean table. In `tests/settled_after_placed.sql`, change `ref('stg_bets')` to `ref('fct_bets')`.

                    **3. Keep it visible.** Create `tests/quarantine_is_empty.sql`:

                    ```sql
                    {{ config(severity='warn') }}

                    select * from {{ ref('bets_quarantine') }}
                    ```

                    It warns on every build until the app team has corrected the bets.

                    **4. Build.** Save the files. In the VS Code terminal, you're still in the `dbt` folder:

                    ```
                    dbt build
                    ```

                    *You should see:* `WARN 25 quarantine_is_empty`, and `ERROR=0` in the last line.

                    **5. Look before you check.** A failed check costs a trust point here. Go back to the project folder and open the warehouse:

                    ```
                    cd ..
                    duckdb -readonly data/warehouse.duckdb
                    ```

                    Then count, at the DuckDB prompt:

                    ```sql
                    SELECT (SELECT count(*) FROM stg_bets) AS all_bets,
                           (SELECT count(*) FROM fct_bets) AS good_bets,
                           (SELECT count(*) FROM bets_quarantine) AS bad_bets;
                    ```

                    `good_bets` and `bad_bets` together must be exactly `all_bets`. If some are missing, your filter also threw away the open bets. Type `.quit`, then run the checks.
                 """),
                 "check": checks.incident_quarantined, "costs_heart": True},
                {"title": "Post-incident review", "quiz": True,
                 "text": "Last week's numbers match what Maya reported again. Time for the review."},
            ],
            "quiz": [
                {"id": "r1", "q": "Why quarantine the bad bets instead of deleting them?",
                 "options": ["Deleting is slower than copying",
                             "They're real bets, and somebody has to correct them",
                             "dbt can't delete rows, so there's no other way to get them out",
                             "Then the test finds them again tomorrow, and nobody forgets them"],
                 "answer": 1,
                 "explain": "Players really placed those bets, and money moved. Deleted rows are silently lost revenue, and nobody can check the fix. A quarantine keeps them visible until they're corrected at the source.",
                 "nudge": "Did those bets really happen?"},
                {"id": "r2", "q": "Why was it good that the test **stopped** the build instead of warning?",
                 "options": ["A test that stops the build is always better than one that warns",
                             "`fct_bets` kept its last correct version while you repaired it",
                             "The build was faster",
                             "A warning isn't written into the log, so nobody would have seen it"],
                 "answer": 1,
                 "explain": "The circuit breaker bought time: users kept seeing correct (if slightly older) numbers instead of wrong new ones.",
                 "nudge": "What did Maya's dashboard show while you were fixing it?"},
                {"id": "r3", "q": "Which action item belongs in the blameless review?",
                 "options": ["Sam must be more careful, and a colleague watches every time a server is moved",
                             "The service refuses to save a bet that's settled before it's placed",
                             "Playline never moves a server again without asking the data team first",
                             "The data team looks at the settlement times by hand, every Monday morning"],
                 "answer": 1,
                 "explain": "Fix the system, not the person: a rule at the source (like a CHECK constraint in Postgres) and a launch checklist make the same mistake impossible.",
                 "nudge": "Blameless: which option changes the system?"},
            ],
            "hints": [
                {"cost": 1, "text": "The quarantine model:\n\n```sql\nselect *, 'settled before placed' as reason\nfrom {{ ref('stg_bets') }}\nwhere settled_at < placed_at\n```"},
            ],
            "codex": {"title": "Circuit breakers and quarantines", "text": md("""
                **Circuit breaker**: an error-level test upstream makes dbt skip everything downstream, so users keep the last good numbers.

                **Quarantine**: move bad rows to their own table with a reason, keep the main table clean, and warn until they're corrected. Never delete evidence. Check that **clean + quarantine = everything**.

                Afterwards: a **blameless** review with action items that change the system.
            """)},
            "debrief": [
                ("maya", "Last week matches what I sent the regulator. I can breathe again."),
                ("sam", "And the settlement service now refuses a settlement time before the bet time. Should've had that from day one."),
                ("lena", "Level 7 done 🎉 We don't just move data anymore, we know when it's wrong, and we handle it calmly. One more level: launch day."),
            ],
            "reward_title": "Data Guardian",
        },
    ],
}
