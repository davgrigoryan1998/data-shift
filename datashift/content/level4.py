from ..checks import level4 as checks
from ._md import md
from .level4_diff import DIFF_TASK
from .level4_events import EVENTS_TASK
from .level4_experiment import EXPERIMENT_TASK
from .level4_streaks import STREAK_TASK
from .level4_invites import INVITE_TASK
from .level4_revenue import REVENUE_TASK

MART_STEP = md("""
    Write `pipelines/build_marts.py`. It needs only the warehouse, not Postgres, so it's a short script:

    1. Open `data/warehouse.duckdb` with `duckdb.connect`, and set the time zone to UTC, like in your other scripts.
    2. Create the schema `marts`, if it doesn't exist yet.
    3. Rebuild `marts.daily_ggr` from `raw.bets`, with `CREATE OR REPLACE TABLE … AS SELECT …`. The `SELECT` is almost the one from task 4.3, step 2: add the number of settled bets.
    4. Print how many days the mart has, and close the connection.

    Close your DuckDB terminal (`.quit`) or disconnect DBeaver. Then run it in the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

    ```
    python pipelines/build_marts.py
    ```

    *You should see* the number of days that your script prints. Then run the checks: the game compares every day with the app's database. A failed check in this step costs nothing.
""")

DASHBOARD_STEP = md("""
    Copy `sql/4.3_rolling.sql` to `sql/4.B_dashboard.sql`. It must return the same result as before, but read **only** `marts.daily_ggr`. The mart already has one row per day, so your first `WITH` block becomes very short.

    **Look before you check.** A failed check costs a trust point here, so find out yourself what your query reads. In the VS Code terminal, open the warehouse with `duckdb -readonly data/warehouse.duckdb`. Then type `EXPLAIN` and a space, paste your query after it, and press Enter.

    *You should see* a drawing of the **query plan**. It's read from the bottom up, and at the bottom are the tables: `Table: warehouse.marts.daily_ggr`. If you find `raw.bets` there, the dashboard still scans every bet.

    Type `.quit`, then run the checks.
""")

FRESH_STEP = md("""
    A mart is a copy, so it's only useful if it's up to date. Let the app work for a while, load the changes, and rebuild the mart. In the VS Code terminal, in the project folder, in this order:

    ```
    python -m datashift.tools.app_activity
    python pipelines/ingest_bets.py --incremental
    python pipelines/build_marts.py
    ```

    What happens if you forget the third line? The warehouse has the new bets, but the dashboard doesn't show them, and nobody gets an error. Then run the checks: the mart must include the new settlements.
""")


LEVEL = {
    "id": 4,
    "name": "The Data Warehouse",
    "topic": "How warehouses work, advanced SQL, app events, query cost",
    "book": "Fundamentals of Data Engineering, Ch. 3, 6 and 8",
    "stage": "Playline grows: 90 people · 120,000 players",
    "blurb": "Your warehouse is the place where the whole company asks questions. Learn how warehouses are built and paid for, answer harder questions with advanced SQL, and stop a dashboard from burning money.",
    "missions": [
        # ------------------------------------------------------------------ 4.1
        {
            "id": "4.1",
            "type": "lore",
            "title": "What makes a warehouse fast, and expensive",
            "skill": "Storage",
            "xp": 40,
            "coffee": 2,
            "story": [
                ("system", "Monday, 09:15 · #data-team"),
                ("lena", "120,000 players. Priya, Maya and Daniel all query the warehouse every day now, and next month the board wants a cloud warehouse."),
                ("lena", "Before we spend money, you need to know how these systems really work. And how they *charge* you. The bill is part of the design."),
            ],
            "body": md("""
                ## What a warehouse is

                A **data warehouse** is a database that's made for questions: big scans, aggregations and joins over a lot of history, for many people at once. You know its three best tricks already, from Level 2:

                - **Columnar storage:** every column is stored on its own, so a query reads only the columns that it needs.
                - **Compression:** similar values that stand together take little space.
                - **Pruning:** statistics and partitions let the database skip the data that it doesn't need.

                In the cloud, these tricks save more than time. They save money.

                ## You pay for what you read

                Some warehouses, like BigQuery, send you a bill for every query: **per byte scanned**. Here's a made-up table of bets with 2 TB, at $5 for each TB. The wider a column is in the picture, the more data is in it. Orange is what the database reads, and what you pay for:

                ```lesson
                bill
                ```

                **Your turn.** Maya needs the stakes of December, day by day. Start with *one big table* and all columns, and make her query cheaper, one choice at a time:

                1. Try `LIMIT 10` first. Many people think that this helps. Does it?
                2. Take only two columns.
                3. Take only December. What's different when the table has one part for each month?
                4. At the end, ask the mart.

                **How to read it:** there are three ways to read less, and you've just used all of them.

                - **Fewer columns.** `SELECT *` is the most expensive habit in a cloud warehouse.
                - **Fewer parts.** You know **partitioning** from task 3.P: a filter on the month skips all the other months. **Clustering** (sort keys) is its little sister: similar values stand close together inside the table, so the database can skip blocks.
                - **Somebody has done the work before.** A **mart** is a small table with a finished result. A **materialized view** is nearly the same, but the database keeps it up to date. And with a **result cache**, the same query on the same data is often free the second time.

                ## Or you pay for the time

                Other warehouses, like Snowflake and Redshift, send you a bill for the machines: **per compute time**. A big query is cut into pieces, and many machines work on them at the same time. This is called **massively parallel processing (MPP)**. Here, one machine costs $3 an hour:

                ```lesson
                machines
                ```

                **Try it:** give the query 2, 4 and 8 machines, and look at the time and at the price. Then let the machines stay on.

                **How to read it:** more machines are often faster for the same money. What's really expensive is a machine that waits. So the first setting to check is how soon the machines stop when nobody needs them. (Real life isn't so perfect: some work can't be cut into pieces, and starting a machine costs a little time, too.)

                ## Why the machines can simply stop

                Your DuckDB warehouse is one file, and the program that reads it runs on the same computer. Cloud warehouses **separate storage from compute**: the data lies in cheap object storage, and the machines come and go. This has two good sides:

                - Storage is cheap, and you pay for compute only while it works.
                - Every team can have its own machines for the same data. A heavy query from the data scientists doesn't make Maya's report slow.

                ## Look before you pay

                `EXPLAIN` shows how the database is going to run a query: which tables it scans, which columns it reads, and which filters it uses early. `EXPLAIN ANALYZE` really runs the query, and adds the times and the row counts. That's how you find out *why* a query is slow or expensive.
            """),
            "quiz": [
                {"id": "q1", "q": "BigQuery charges per byte scanned. A query is `SELECT * FROM bets LIMIT 10` on a 2 TB table. What do you pay for?",
                 "options": ["For ten rows, because the query gives back only ten",
                             "For almost nothing, because `LIMIT` stops the reading early",
                             "For the whole table: all columns of all rows",
                             "For the first partition, because the ten rows are in there"],
                 "answer": 2,
                 "explain": "LIMIT only limits what's returned. The engine still reads every column of every row. Select fewer columns, or filter on a partition, to scan less.",
                 "nudge": "Does LIMIT change what the engine reads?"},
                {"id": "q2", "q": "What does **separating storage and compute** allow?",
                 "options": ["You keep the storage and the machines in two different countries",
                             "Data stays in cheap storage, and you pay for machines only while they work",
                             "The storage answers simple questions by itself, so you need no machines for them",
                             "You pay for the machines the whole month, but the storage is free"],
                 "answer": 1,
                 "explain": "Storage grows quietly and cheaply. Compute is rented when needed, and different teams can have their own.",
                 "nudge": "What can you switch off when nobody is querying?"},
                {"id": "q3", "q": "Fifty people open the same revenue dashboard every morning. It aggregates a billion raw bets each time. What's the best fix?",
                 "options": ["Buy a bigger warehouse, so that fifty queries can run at the same time",
                             "Build a small daily table (a mart) once after each load, and point the dashboard at it",
                             "Ask people to open the dashboard at different times in the morning",
                             "Add `LIMIT 100` to the query, because nobody reads more than 100 rows"],
                 "answer": 1,
                 "explain": "Aggregate once, read many times. A mart with one row per day is tiny and fast, and it's refreshed when the data changes.",
                 "nudge": "Who does the heavy work, and how often?"},
                {"id": "q4", "q": "A table is partitioned by `placed_date`. Which query scans less?",
                 "options": ["`WHERE player_id = 42`, because one player has only a few bets",
                             "`WHERE placed_date = '2026-11-30'`",
                             "`ORDER BY placed_date`, because the rows are sorted already",
                             "`LIMIT 100`"],
                 "answer": 1,
                 "explain": "A filter on the partition column lets the engine skip every other partition.",
                 "nudge": "Which filter matches how the table is split?"},
                {"id": "q5", "q": "What does `EXPLAIN ANALYZE` give you that `EXPLAIN` doesn't?",
                 "options": ["A better plan, because it thinks longer about the order of the joins",
                             "It actually runs the query, and shows real times and row counts for each step",
                             "A list of the indexes that would make the query faster",
                             "The plan of the last time, so that you can compare the two"],
                 "answer": 1,
                 "explain": "EXPLAIN shows the plan. EXPLAIN ANALYZE runs it and measures it, so you can see where the time really goes.",
                 "nudge": "Which one actually runs the query?"},
            ],
            "hints": [],
            "codex": {"title": "Warehouses and what they cost", "text": md("""
                Warehouses are **columnar**, **compressed** and **MPP**, and most **separate storage from compute**.

                Pricing: **per byte scanned** (`LIMIT` doesn't help) or **per compute time**. Save money by reading less: fewer columns, **partition and cluster** filters, **marts** and materialized views, the **result cache**. Read plans with `EXPLAIN (ANALYZE)`.
            """)},
            "debrief": [("lena", "Good. Our warehouse only has bets so far. Questions about players need players.")],
        },
        # ------------------------------------------------------------------ 4.2
        {
            "id": "4.2",
            "type": "field",
            "title": "Players and games in the warehouse",
            "skill": "Ingestion",
            "xp": 70,
            "coffee": 3,
            "story": [
                ("priya", "Can I ask the warehouse which countries bet the most? Right now it only knows player ids 😅"),
                ("lena", "Then we load `players` and `games` too. They're small, so remember task 3.5: the simplest strategy wins."),
            ],
            "body": md("""
                You'll copy `players` and `games` from Postgres into your warehouse, as `raw.players` and `raw.games`. Both tables are small, so a **full reload** on every run is the right strategy: simple, and always correct.

                ## Step 1. Write the script

                Create `pipelines/ingest_dims.py`. You've already written almost all of it, in `pipelines/ingest_bets.py`:

                1. Copy the imports, `WAREHOUSE` and `connect()` from there. This script has no options, so you don't need `argparse`.
                2. Make sure the schema `raw` exists.
                3. Replace `raw.players` with a fresh copy of `pg.public.players`, in the same way `full_load` does it for bets. The two extra columns are optional here.
                4. Do the same for `games`.
                5. Print how many rows each table has, and close the connection.

                Without the two extra columns, the copy is one short line of SQL: `CREATE OR REPLACE TABLE raw.players AS SELECT * FROM pg.public.players`. There's no `?` in it, so it needs no list of values behind it either.

                ## Step 2. Run it, twice

                In the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

                ```
                python pipelines/ingest_dims.py
                ```

                *You should see* the numbers your script prints: 5,000 players, and as many games as you made in task 1.5. Run it again: the numbers must stay the same.

                *An error about another process?* Your DuckDB terminal or DBeaver still has the warehouse open. Type `.quit` there, or disconnect.

                ## Step 3. Answer Priya's question

                Now the warehouse knows countries. In the same terminal, run `duckdb -readonly data/warehouse.duckdb`, then:

                ```sql
                SELECT p.country, count(*) AS bets, round(sum(b.stake), 2) AS turnover
                FROM raw.bets b
                JOIN raw.players p ON p.player_id = b.player_id
                GROUP BY p.country
                ORDER BY turnover DESC;
                ```

                *You should see* 8 countries. **Turnover** is all the money that players staked. Try a question of your own too: which game category gets the most bets?

                ## Step 4. Run the checks

                Type `.quit`, then press **Run checks**. The game compares both tables with the app.
            """),
            "objectives": [
                "**Step 1:** `pipelines/ingest_dims.py` replaces `raw.players` and `raw.games` with fresh copies from Postgres.",
                "**Step 2:** running it twice doesn't create duplicates.",
                "**Step 3:** you've joined bets and players, and asked a question of your own.",
            ],
            "check": checks.dims_loaded,
            "hints": [
                {"cost": 1, "text": "Each table is one statement: `CREATE OR REPLACE TABLE raw.players AS SELECT * FROM pg.public.players`."},
            ],
            "codex": {"title": "Facts and dimensions", "text": md("""
                **Facts** are events you count and sum (bets, payments). **Dimensions** describe them (who, what, where: players, games).

                Small dimension tables are usually **fully reloaded**. Big fact tables are loaded **incrementally**.
            """)},
            "debrief": [("priya", "Turnover by country in 40 milliseconds. I could cry 🥲")],
        },
        # ------------------------------------------------------------------ 4.3
        {
            "id": "4.3",
            "type": "sql",
            "title": "The trend, not the noise",
            "skill": "SQL",
            "xp": 90,
            "coffee": 3,
            "story": [
                ("maya", "Daily GGR jumps up and down with every football weekend. The board can't read trends from that."),
                ("maya", "I need daily GGR with a **7-day moving average** next to it, for the last 30 days."),
            ],
            "body": md("""
                Write a query that returns exactly these columns, from your warehouse (`raw.bets`):

                | column | meaning |
                |---|---|
                | day | `'YYYY-MM-DD'`, the UTC date of `settled_at` |
                | ggr | stakes − payouts of the bets settled that day (won or lost), rounded to 2 decimals |
                | ggr_7d_avg | the average daily GGR over **the 7 calendar days ending on this day**, rounded to 2 decimals. Days without settlements are left out of the average |

                Only the last 30 days: days after (the newest settlement day − 30 days). Oldest first.

                ## Step 1. See it on paper

                A **moving average** makes jumps smaller: every day shows the average of the last few days. This is how it works with 3 days:

                | day | ggr | 3-day average | calculated from |
                |---|---|---|---|
                | 1 May | 30 | 30 | 30 |
                | 2 May | 90 | 60 | 30, 90 |
                | 3 May | 60 | 60 | 30, 90, 60 |
                | 4 May | 0 | 50 | 90, 60, 0 |
                | 6 May | 90 | 45 | 0, 90 |

                Look at the last row. There's no row for 5 May, so only two days are in the window of 6 May: the 4th and the 6th.

                ## Step 2. One row per day

                In the VS Code terminal, in the project folder, open the warehouse:

                ```
                duckdb -readonly data/warehouse.duckdb
                ```

                Then switch to UTC, and count the GGR of each day:

                ```sql
                SET TimeZone = 'UTC';
                ```

                ```sql
                SELECT CAST(settled_at AS DATE) AS day, sum(stake - payout) AS ggr
                FROM raw.bets
                WHERE status IN ('won', 'lost')
                GROUP BY day
                ORDER BY day DESC
                LIMIT 5;
                ```

                *You should see* the five newest days. Some may be negative: on those days, the players won more than they lost. `CAST(… AS DATE)` cuts off the time and leaves a real date. The next step needs real dates, not text.

                ## Step 3. Add the moving average

                It's a window function, like in task 1.8, with one new part: the **frame**. The frame says which rows around the current one belong to the window:

                ```sql
                avg(ggr) OVER (ORDER BY day RANGE BETWEEN INTERVAL 6 DAY PRECEDING AND CURRENT ROW)
                ```

                **How to read it:** sort by day, and take every row from 6 days before this one up to this one. Together with today, that's 7 days.

                You'll often see `ROWS BETWEEN 6 PRECEDING AND CURRENT ROW` instead. That counts **rows**, not days. If a day is missing, it reaches back further than a week. Maya asked for calendar days, so you need `RANGE`.

                **Your turn.** Create `sql/4.3_rolling.sql` in VS Code. Put the query from step 2 into a `WITH` block called `daily`, without its `ORDER BY` and `LIMIT`. In the next `SELECT`, take `day` and `ggr`, and add the moving average. Save the file, and run it at the DuckDB prompt:

                ```
                .read sql/4.3_rolling.sql
                ```

                *You should see* one row for every day in your data, with two numbers.

                ## Step 4. Keep the last 30 days

                Put step 3 into a second `WITH` block. In the last `SELECT`:

                1. Keep only the days after the newest day − 30. `SELECT max(day) FROM daily` gives you the newest day, and you can write `- 30` after it.
                2. Round both numbers to 2 decimals.
                3. Turn the day into text with `strftime(day, '%Y-%m-%d')`, and sort from old to new.

                **Why not filter earlier?** Then the first days of the report would have no earlier days in their window, and their averages would be wrong. First calculate, then filter, like in task 1.8.

                *You should see* 30 rows. Check one of them by hand: is its average really the mean of the 7 days up to it?

                ## Step 5. Close it and run the checks

                Type `.quit`, then press **Run checks**.
            """),
            "objectives": [
                "**Step 2:** you've seen the GGR of your newest days.",
                "**Steps 3–4:** `sql/4.3_rolling.sql` returns the last 30 days with `day`, `ggr` and `ggr_7d_avg`, oldest first.",
                "**Step 4:** you've checked one average by hand.",
            ],
            "sql": {"file": "sql/4.3_rolling.sql", "columns": ["day", "ggr", "ggr_7d_avg"]},
            "check": checks.rolling_ggr,
            "questions": [
                {"id": "bad_day", "q": "One Sunday, many players win, and the day's GGR is far below zero. All the other days are normal. What does `ggr_7d_avg` do?",
                 "options": ["It falls just as far as the day itself, but only on that Sunday",
                             "It falls a little, and stays lower until the Sunday is more than 6 days ago",
                             "Nothing: an average ignores days that are very different from the others",
                             "It falls a little, and stays lower for the rest of the report"],
                 "answer": 1,
                 "explain": "Each day counts for one seventh, in 7 different averages. So the jump gets smaller, but it lasts longer. When the average moves, always look at the single days too: one of them may explain it.",
                 "nudge": "In how many different 7-day windows is that Sunday?"},
            ],
            "hints": [
                {"cost": 1, "text": "The averages of your first few days are wrong, but the others are right? Then the 30-day filter comes too early. It belongs in the last `SELECT`, after the block that has the moving average."},
            ],
            "codex": {"title": "Window frames", "text": md("""
                `ROWS BETWEEN n PRECEDING AND CURRENT ROW` counts **rows**. `RANGE BETWEEN INTERVAL … PRECEDING AND CURRENT ROW` counts **values** (dates): with gaps in the data, only RANGE means "the last 7 days".

                Calculate windows over the full history, then filter, or the first rows lose their history.
            """)},
            "debrief": [("maya", "Now the board sees the trend, not the weekends. Lovely.")],
        },
        # ------------------------------------------------------------------ 4.4
        {
            "id": "4.4",
            "type": "sql",
            "title": "Do players come back?",
            "skill": "SQL",
            "xp": 100,
            "coffee": 4,
            "story": [
                ("daniel", "Marketing spends a lot on new players. My question is simpler: do they come back?"),
                ("lena", "That's a **cohort retention** table, one of the most common questions in analytics, and in data interviews. Daniel, what exactly do you need?"),
            ],
            "clarify": {
                "npc": "daniel",
                "intro": "Daniel has time for **3** questions.",
                "pick": 3,
                "options": [
                    {"id": "a", "good": True, "text": "What puts a player in a cohort?",
                     "reply": ("daniel", "The **month they registered** (`registered_at`, UTC). Everyone who signed up in March 2026 is the March cohort.")},
                    {"id": "b", "good": True, "text": "What counts as \"coming back\" in a later month?",
                     "reply": ("daniel", "Placing **at least one bet** in that calendar month. Any status, even cancelled: they came and played.")},
                    {"id": "c", "good": True, "text": "Which months after sign-up, and which cohorts?",
                     "reply": ("daniel", "Months **1, 2 and 3** after the sign-up month, as a percentage of the cohort, 2 decimals. Only cohorts where month 3 is already in the data. Otherwise the numbers look bad just because they're new.")},
                    {"id": "d", "good": False, "text": "Should I include the players' email addresses, so Marketing can contact them?",
                     "reply": ("daniel", "No! This is a report, not a mailing list. Aggregated numbers only.")},
                    {"id": "e", "good": False, "text": "Can I just count bets per month instead?",
                     "reply": ("lena", "That's a different question. 100 bets from one loyal player look like great retention. Count players, not bets.")},
                    {"id": "f", "good": False, "text": "Which chart type do you prefer?",
                     "reply": ("daniel", "A table is fine. Correct numbers first.")},
                ],
            },
            "body": md("""
                Write a query that returns exactly these columns, from `raw.players` and `raw.bets` in your warehouse:

                | column | meaning |
                |---|---|
                | cohort | `'YYYY-MM'`, the UTC month of `registered_at` |
                | players | how many players registered in that month |
                | month_1_pct | how many percent of them placed at least one bet in the **next** calendar month |
                | month_2_pct | … two months after |
                | month_3_pct | … three months after |

                All percentages are rounded to 2 decimals. Only cohorts whose month 3 is not after the newest month with bets. Oldest cohort first.

                ## Step 1. See it on paper

                A **cohort** is a group of people who started at the same time. Say that four players signed up in May:

                | player | placed bets in | back in month 1 (June)? | back in month 2 (July)? |
                |---|---|---|---|
                | anna | May, June, July | yes | yes |
                | ben | May | no | no |
                | carla | May, July | no | yes |
                | dan | June | yes | no |

                So the cohort `2026-05` has 4 players, a `month_1_pct` of 50, and a `month_2_pct` of 50. Carla counts in month 2, although she was away in month 1.

                ## Step 2. Who started when?

                In the VS Code terminal, in the project folder, run `duckdb -readonly data/warehouse.duckdb`. Then:

                ```sql
                SET TimeZone = 'UTC';
                ```

                ```sql
                SELECT date_trunc('month', registered_at) AS cohort_month, count(*) AS players
                FROM raw.players
                GROUP BY cohort_month
                ORDER BY cohort_month;
                ```

                *You should see* one row per month. `date_trunc('month', …)` turns every date into the first day of its month. So everybody who signed up in May gets the same value, and you can group by it.

                ## Step 3. Who was active when?

                ```sql
                SELECT DISTINCT player_id, date_trunc('month', placed_at) AS active_month
                FROM raw.bets
                ORDER BY player_id, active_month
                LIMIT 10;
                ```

                *You should see* the months in which player 1 placed bets, then player 2, and so on. `DISTINCT` removes repeated rows: somebody with 30 bets in June was active in June **once**.

                ## Step 4. Put them together

                Now count the players of each cohort who were active one month later. The new tool is `FILTER`: it lets a `count` look at some of the rows only. Create `sql/4.4_cohorts.sql` in VS Code:

                ```sql
                WITH cohorts AS (
                    SELECT player_id, date_trunc('month', registered_at) AS cohort_month
                    FROM raw.players
                ),
                activity AS (
                    SELECT DISTINCT player_id, date_trunc('month', placed_at) AS active_month
                    FROM raw.bets
                )
                SELECT c.cohort_month,
                       count(DISTINCT c.player_id) AS players,
                       count(DISTINCT c.player_id) FILTER (WHERE a.active_month = c.cohort_month + INTERVAL 1 MONTH) AS back_in_month_1
                FROM cohorts c
                LEFT JOIN activity a ON a.player_id = c.player_id
                GROUP BY c.cohort_month
                ORDER BY c.cohort_month;
                ```

                Run it at the DuckDB prompt with `.read sql/4.4_cohorts.sql`.

                *You should see* two numbers for each month, and the second one is never bigger than the first.

                **How to read it:** the join gives every player one row per active month. `count(DISTINCT c.player_id)` counts each player once. The `FILTER` keeps only the rows where the active month is exactly one month after the cohort's month. It's a `LEFT JOIN`, so players who never placed a bet still count in `players`.

                ## Step 5. Turn it into Daniel's table

                **Your turn.** Change the file, one small step at a time, and run it after each one:

                1. Add months 2 and 3.
                2. Turn the three counts into percentages of `players`, with 2 decimals: `round(100 * … / …, 2)`. The `FILTER` belongs to the `count` in front of it, so the division comes after the bracket of the `FILTER`.
                3. Show the cohort as text, with `strftime(c.cohort_month, '%Y-%m')`, and give all columns the names from the table at the top.
                4. Leave out the cohorts that are too young. Somebody who signed up last month has no month 3 yet, and a 0 there would be unfair. So month 3 of the cohort mustn't be later than the newest `active_month`. This is a `WHERE`, between the join and the `GROUP BY`. The newest month is a small query of its own in brackets, like the newest day in task 4.3.

                *You should see* the percentages go down from month 1 to month 3, in most of the rows. That's normal: some people always leave.

                ## Step 6. Close it and run the checks

                Type `.quit`, answer the question below, then press **Run checks**.
            """),
            "objectives": [
                "**Steps 2–3:** you've seen your cohorts, and the active months of the first players.",
                "**Steps 4–5:** `sql/4.4_cohorts.sql` returns one row per cohort, with its size and three percentages, oldest first.",
                "**Step 6:** you've answered the question about small cohorts.",
            ],
            "sql": {"file": "sql/4.4_cohorts.sql", "columns": ["cohort", "players", "month_1_pct", "month_2_pct", "month_3_pct"]},
            "check": checks.cohorts,
            "questions": [
                {"id": "small", "q": "One cohort has 6 players: 100%, 66.67% and 100% come back. Another one has 230 players: 90%, 80% and 70%. Marketing wants to repeat the campaign with the best numbers. What do you tell them?",
                 "options": ["Repeat the campaign of the small cohort, because its numbers are clearly better",
                             "Be careful: with 6 players, one person changes the result by 17 points. That can be pure luck",
                             "Nothing: you can never compare the percentages of two different cohorts",
                             "Repeat the campaign of the big cohort, because more players came back in total"],
                 "answer": 1,
                 "explain": "One of 6 players is 16.67%. That's why the table has a `players` column: a percentage without the number of people behind it can fool you. Your own first cohort may be this small, because your data starts in the middle of a month.",
                 "nudge": "How many players are 66.67% of 6? And if just one more had come back?"},
            ],
            "hints": [
                {"cost": 1, "text": "For the last filter, write the rule in words first: the cohort's month + 3 months is not after the newest active month. Then translate it: `WHERE c.cohort_month + INTERVAL 3 MONTH <= (SELECT max(active_month) FROM activity)`. It goes between the join and the `GROUP BY`."},
            ],
            "codex": {"title": "Cohort retention", "text": md("""
                Group users by when they started (the **cohort**), then measure what share is still active N periods later. Count **distinct users**, not events, and leave out cohorts that are too young to measure.
            """)},
            "debrief": [("daniel", "Now Marketing can see which months brought players who stayed. That changes their budget. Thank you!")],
        },
        DIFF_TASK,
        EVENTS_TASK,
        STREAK_TASK,
        INVITE_TASK,
        EXPERIMENT_TASK,
        REVENUE_TASK,
        # ------------------------------------------------------------------ 4.5
        {
            "id": "4.5",
            "type": "puzzle",
            "title": "Make it cheaper",
            "skill": "Storage",
            "xp": 50,
            "coffee": 2,
            "story": [
                ("lena", "The cloud warehouse trial starts next week, and it charges per byte scanned. Let's make sure we know what costs money."),
            ],
            "body": "Click a card, then click where it belongs. Submit when every card is placed. Wrong cards go back to the pile.",
            "puzzle": [
                {"title": "Cheaper, the same, or more expensive? (pay per byte scanned)",
                 "categories": ["Cheaper", "Same cost", "More expensive"],
                 "items": [
                     {"id": "a", "text": "Replace `SELECT *` with the 3 columns you need", "answer": "Cheaper",
                      "explain": "Columnar storage reads only the columns you ask for."},
                     {"id": "b", "text": "Add `LIMIT 10` to a query that scans the whole table", "answer": "Same cost",
                      "explain": "LIMIT only limits the output. The scan is the same."},
                     {"id": "c", "text": "Filter on the partition column `placed_date`", "answer": "Cheaper",
                      "explain": "Partitions outside the filter are skipped completely."},
                     {"id": "d", "text": "Read a 365-row daily mart instead of a billion raw bets", "answer": "Cheaper",
                      "explain": "Aggregate once, read many times."},
                     {"id": "e", "text": "A dashboard that re-runs a heavy query every minute, all day", "answer": "More expensive",
                      "explain": "1,440 full scans a day. Refresh after each load instead."},
                     {"id": "f", "text": "A join that accidentally has no join condition (a cross join)", "answer": "More expensive",
                      "explain": "Every row meets every row: billions of rows from two small tables."},
                     {"id": "g", "text": "Sort the result with `ORDER BY`, same columns, same filter", "answer": "Same cost",
                      "explain": "Sorting uses compute, but the bytes scanned don't change."},
                 ]},
                {"title": "Which tool fits?",
                 "categories": ["Partitioning", "Clustering", "Mart / materialized view", "Result cache"],
                 "items": [
                     {"id": "h", "text": "Almost every query filters on the day the bet was placed", "answer": "Partitioning",
                      "explain": "Split by date, and date filters skip whole parts."},
                     {"id": "i", "text": "Many queries filter on `player_id` inside each day", "answer": "Clustering",
                      "explain": "Keeping a player's rows close together lets block statistics skip the rest."},
                     {"id": "j", "text": "Fifty people need the same daily revenue numbers", "answer": "Mart / materialized view",
                      "explain": "Compute it once after each load, store it small."},
                     {"id": "k", "text": "Someone clicks refresh twice on an unchanged dashboard", "answer": "Result cache",
                      "explain": "Same query, same data: the saved result comes back for free."},
                 ]},
            ],
            "hints": [
                {"cost": 1, "text": "With pay-per-byte pricing, ask one question: does this change how much data is *read*? Sorting and LIMIT change the output, not the reading."},
            ],
            "codex": {"title": "Reading less", "text": md("""
                Bytes scanned drop with: **fewer columns**, **partition filters**, **clustering**, **marts**. They don't drop with `LIMIT` or `ORDER BY`. Repeated heavy queries cost again every time, unless the **result cache** or a mart answers them.
            """)},
            "debrief": [("lena", "Perfect. Oh no. Maya just forwarded me something from Finance…")],
        },
        # ------------------------------------------------------------------ 4.B
        {
            "id": "4.B",
            "type": "boss",
            "title": "Incident: the dashboard that burns money",
            "skill": "Reliability",
            "xp": 250,
            "coffee": 6,
            "story": [
                ("system", "Thursday, 11:30 · #incidents"),
                ("maya", "🔴 The cloud warehouse trial has been running for one week, and it already cost €4,000. The forecast for the month is €17,000. That's more than our whole data budget for the year."),
                ("priya", "That's… probably my daily GGR dashboard 😬 It refreshes every minute, and every refresh aggregates all of raw.bets."),
                ("lena", "Classic. The fix isn't a cheaper warehouse, it's a smarter design. Aggregate once after each load, and let the dashboard read the small result."),
            ],
            "body": md("""
                The dashboard shows the same thing as task 4.3: daily GGR and its 7-day average. Each refresh scans every bet ever placed, 1,440 times a day.

                **The fix:** build a small **mart**, `marts.daily_ggr`, with one row per day. A script rebuilds it after every load. The dashboard reads only the mart: a few hundred rows instead of millions.

                | marts.daily_ggr column | meaning |
                |---|---|
                | day | the UTC date of `settled_at` (a DATE) |
                | settled_bets | won or lost bets settled that day |
                | ggr | stakes − payouts of those bets |

                **Team trust: 3 points.** A failed check in steps 2 and 3, or a wrong answer in the review, costs one point.
            """),
            "phases": [
                {"title": "Build the mart",
                 "text": MART_STEP,
                 "check": checks.mart_built, "costs_heart": False},
                {"title": "Point the dashboard at the mart",
                 "text": DASHBOARD_STEP,
                 "check": checks.dashboard_on_mart, "costs_heart": True},
                {"title": "Keep it fresh",
                 "text": FRESH_STEP,
                 "check": checks.mart_fresh, "costs_heart": True},
                {"title": "Post-incident review", "quiz": True,
                 "text": "The forecast is back to €40 a month. Time for the review."},
            ],
            "quiz": [
                {"id": "r1", "q": "Why was the old dashboard so expensive?",
                 "options": ["The warehouse was too small, so every query took much longer than it should",
                             "Every refresh aggregated all raw bets again, 1,440 times a day, and you pay per byte scanned",
                             "The query had no index on `placed_at`, so it couldn't find the days quickly",
                             "Too many people had access, and each of them costs extra"],
                 "answer": 1,
                 "explain": "The same heavy computation, repeated all day. The data only changes after a load, so the work should happen once per load.",
                 "nudge": "How often did the data change, and how often was it scanned?"},
                {"id": "r2", "q": "What's the main risk of a mart?",
                 "options": ["It's too small",
                             "It gets old if nobody builds it again after a load",
                             "Analysts can change it, and then the raw data is wrong, too",
                             "It doubles the bill"],
                 "answer": 1,
                 "explain": "A mart is a copy. Rebuild it as part of the pipeline, right after each load (in Level 6, Airflow will do that for you).",
                 "nudge": "What happens when new bets arrive?"},
                {"id": "r3", "q": "Which change would NOT have reduced the bill?",
                 "options": ["Reading a daily mart", "Refreshing the dashboard after each load instead of every minute", "Adding LIMIT 30 to the old query", "Selecting only the needed columns"],
                 "answer": 2,
                 "explain": "LIMIT doesn't reduce the bytes scanned. The other three all read less data, or read it less often.",
                 "nudge": "Remember 4.5."},
            ],
            "hints": [
                {"cost": 1, "text": "The mart in one statement: `CREATE OR REPLACE TABLE marts.daily_ggr AS SELECT CAST(settled_at AS DATE) AS day, count(*) AS settled_bets, sum(stake - payout) AS ggr FROM raw.bets WHERE status IN ('won', 'lost') GROUP BY 1`."},
            ],
            "codex": {"title": "Marts", "text": md("""
                A **mart** is a small table built for a known question, from the raw data, **after every load**. Dashboards read the mart, not the raw data: cheaper and faster.

                The risk is **staleness**, so the rebuild belongs inside the pipeline.
            """)},
            "debrief": [
                ("maya", "€40 a month instead of €17,000. I'm framing this graph."),
                ("lena", "Level 4 done 🎉 You know how warehouses work, how they charge, and how to write SQL that answers hard questions cheaply. Next: dbt, so our SQL is tested and documented, like real software."),
            ],
            "reward_title": "Cost Cutter",
        },
    ],
}
