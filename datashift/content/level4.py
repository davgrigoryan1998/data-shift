from ..checks import level4 as checks
from ._md import md

LEVEL = {
    "id": 4,
    "name": "The Data Warehouse",
    "topic": "How warehouses work, advanced SQL, query cost",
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

                A **data warehouse** is a database built for analytics: big scans, aggregations and joins over a lot of history, for many people at once. You've already used its key ideas:

                - **Columnar storage**: a query reads only the columns it needs (Level 2).
                - **Compression**: similar values stored together take little space.
                - **Pruning**: statistics and partitions let the engine skip data it doesn't need.

                ## How cloud warehouses scale

                **BigQuery, Snowflake, Redshift, Databricks SQL** and others split a big query into many small pieces and run them on many machines at once: **massively parallel processing (MPP)**. Most of them **separate storage from compute**. The data lives in cheap object storage. Compute (the machines) starts when a query runs, and stops afterwards. You can give the finance team and the data scientists separate compute, so one heavy query doesn't slow everyone else down.

                Your DuckDB file is the same idea on one machine. **MotherDuck** runs DuckDB in the cloud.

                ## How they charge you

                - **Per byte scanned** (BigQuery on-demand): each query costs by the amount of data it reads. `SELECT *` on a big table is expensive. **`LIMIT 10` doesn't make it cheaper**: the whole table is still scanned.
                - **Per compute time** (Snowflake credits, Redshift, Databricks): you pay while a warehouse (a group of machines) is running. Bigger machines cost more per hour, but finish sooner.
                - **Storage** is cheap compared to compute in both models.

                So the big savings come from reading less: select only the columns you need, filter on partition or cluster columns, and **pre-aggregate** results that many people need into small tables (**marts**), instead of scanning raw data again and again.

                ## Tools to read less

                - **Partitioning**: split a table by a column, usually a date. Filters on it skip whole partitions.
                - **Clustering** (sort keys): keep similar values close together inside the table, so min/max statistics can skip blocks.
                - **Materialized views and marts**: store the result of a heavy query and refresh it when the data changes.
                - **Result cache**: running exactly the same query on unchanged data can return the saved result for free.

                ## Reading a query plan

                `EXPLAIN` shows how the engine will run a query: which tables it scans, which columns it reads, which filters it pushes down. `EXPLAIN ANALYZE` runs it and adds the real times and row counts. Reading plans is how you find out *why* a query is slow or expensive.
            """),
            "quiz": [
                {"id": "q1", "q": "BigQuery charges per byte scanned. A query is `SELECT * FROM bets LIMIT 10` on a 2 TB table. What do you pay for?",
                 "options": ["10 rows", "Almost nothing: LIMIT stops early", "The whole table: every column of every row is scanned", "Only the first partition"],
                 "answer": 2,
                 "explain": "LIMIT only limits what's returned. The engine still reads every column of every row. Select fewer columns, or filter on a partition, to scan less.",
                 "nudge": "Does LIMIT change what the engine reads?"},
                {"id": "q2", "q": "What does **separating storage and compute** allow?",
                 "options": ["Storing data on paper", "Data stays in cheap storage, and you start (and pay for) machines only while queries run, sized per team",
                             "Queries without SQL", "Never paying for storage"],
                 "answer": 1,
                 "explain": "Storage grows quietly and cheaply. Compute is rented when needed, and different teams can have their own.",
                 "nudge": "What can you switch off when nobody is querying?"},
                {"id": "q3", "q": "Fifty people open the same revenue dashboard every morning. It aggregates a billion raw bets each time. What's the best fix?",
                 "options": ["Buy a bigger warehouse", "Build a small daily table (a mart) once after each load, and point the dashboard at it", "Tell people to open it less", "Add LIMIT 100"],
                 "answer": 1,
                 "explain": "Aggregate once, read many times. A mart with one row per day is tiny and fast, and it's refreshed when the data changes.",
                 "nudge": "Who does the heavy work, and how often?"},
                {"id": "q4", "q": "A table is partitioned by `placed_date`. Which query scans less?",
                 "options": ["WHERE player_id = 42", "WHERE placed_date = '2026-11-30'", "ORDER BY placed_date", "LIMIT 100"],
                 "answer": 1,
                 "explain": "A filter on the partition column lets the engine skip every other partition.",
                 "nudge": "Which filter matches how the table is split?"},
                {"id": "q5", "q": "What does `EXPLAIN ANALYZE` give you that `EXPLAIN` doesn't?",
                 "options": ["Nothing", "It actually runs the query, and shows real times and row counts for each step", "It rewrites your query", "It deletes the cache"],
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
                Copy `players` and `games` from Postgres into your warehouse as `raw.players` and `raw.games`. Both tables are small, so a **full reload** on every run is the right strategy: simple, and always correct.

                ## Plan

                Write `pipelines/ingest_dims.py`: connect to both databases, replace `raw.players` and `raw.games` with a fresh copy (`CREATE OR REPLACE TABLE … AS SELECT …`), and log the run in `raw._loads` if you like. Run it, then try a join in DuckDB:

                ```sql
                SELECT p.country, count(*) AS bets, round(sum(b.stake), 2) AS turnover
                FROM raw.bets b
                JOIN raw.players p USING (player_id)
                GROUP BY p.country
                ORDER BY turnover DESC;
                ```
            """),
            "objectives": [
                "`pipelines/ingest_dims.py` replaces `raw.players` and `raw.games` with fresh copies from Postgres.",
                "Running it twice doesn't create duplicates.",
                "Try the join above, and a question of your own.",
            ],
            "check": checks.dims_loaded,
            "hints": [
                {"cost": 1, "text": "Reuse the connection code from `ingest_bets.py`. With the Postgres database attached as `pg`, each table is one statement: `CREATE OR REPLACE TABLE raw.players AS SELECT * FROM pg.public.players`."},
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
                | column | meaning |
                |---|---|
                | day | `'YYYY-MM-DD'`, the UTC date of `settled_at` |
                | ggr | stakes − payouts of the bets settled that day (won or lost), 2 decimals |
                | ggr_7d_avg | the average daily GGR over **the 7 calendar days ending on this day** (days without settlements are left out of the average), 2 decimals |

                Only the last 30 days: days after (the newest settlement day − 30 days). Oldest first. Read from your warehouse (`raw.bets`).

                ## Window frames

                A window function can look at a **frame** of rows around the current one. Two kinds:

                - `ROWS BETWEEN 6 PRECEDING AND CURRENT ROW`: the 6 rows before this one, and this one. If a day is missing, it reaches further back than 7 days.
                - `RANGE BETWEEN INTERVAL 6 DAY PRECEDING AND CURRENT ROW`: every row whose date is within the last 7 days, however many rows that is. That's what Maya asked for.

                ## Steps

                1. A CTE `daily`: one row per day with its GGR, over **all** days.
                2. Add the moving average with `avg(ggr) OVER (ORDER BY day RANGE BETWEEN …)`.
                3. Only then keep the last 30 days. Filter earlier, and the first days of your window lose their history.
            """),
            "objectives": [
                "Save your query in `sql/4.3_rolling.sql`, and run it on your warehouse.",
                "Check a day by hand: is its average really the mean of the 7 days up to it?",
            ],
            "sql": {"file": "sql/4.3_rolling.sql", "columns": ["day", "ggr", "ggr_7d_avg"]},
            "check": checks.rolling_ggr,
            "hints": [
                {"cost": 1, "text": "The UTC date in DuckDB: `CAST(settled_at AS DATE)` (the game sets the time zone to UTC). Keep `day` as a real date inside the CTEs, so `RANGE … INTERVAL` works, and turn it into text with `strftime(day, '%Y-%m-%d')` only in the last `SELECT`."},
                {"cost": 1, "text": "The averages of your first few days are wrong? You filtered to 30 days before calculating the window. Calculate the window over all days first, then filter in the outer query."},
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
                | column | meaning |
                |---|---|
                | cohort | `'YYYY-MM'`, the UTC month of `registered_at` |
                | players | how many players registered in that month |
                | month_1_pct | % of them with at least one bet placed in the **next** calendar month |
                | month_2_pct | … two months after |
                | month_3_pct | … three months after |

                Percentages are `100 × players who came back ÷ cohort size`, rounded to 2 decimals. Only cohorts whose month 3 is not after the newest month with bets. Oldest cohort first. Read from your warehouse: `raw.players` and `raw.bets`.

                ## Steps

                1. **Cohorts:** each player with the first day of their registration month (`date_trunc('month', registered_at)`), and the size of each cohort.
                2. **Activity:** each player's active months: `SELECT DISTINCT player_id, date_trunc('month', placed_at)`. `DISTINCT` matters: a player is active once per month, however many bets they place.
                3. **Join** players to their activity (a `LEFT JOIN`, so cohorts with nobody coming back still appear), and count **distinct players** per month offset with `count(DISTINCT …) FILTER (WHERE …)`.
                4. **Drop young cohorts** whose third month isn't in the data yet.
            """),
            "objectives": [
                "Save your query in `sql/4.4_cohorts.sql`, and run it on your warehouse.",
                "Look at the result: which cohort keeps its players best?",
            ],
            "sql": {"file": "sql/4.4_cohorts.sql", "columns": ["cohort", "players", "month_1_pct", "month_2_pct", "month_3_pct"]},
            "check": checks.cohorts,
            "hints": [
                {"cost": 1, "text": "Month arithmetic in DuckDB: `cohort_month + INTERVAL 1 MONTH`. Compare it with the activity month: `count(DISTINCT player_id) FILTER (WHERE active_month = cohort_month + INTERVAL 1 MONTH)`."},
                {"cost": 2, "text": "The last filter: `WHERE cohort_month + INTERVAL 3 MONTH <= (SELECT max(date_trunc('month', placed_at)) FROM raw.bets)`."},
            ],
            "codex": {"title": "Cohort retention", "text": md("""
                Group users by when they started (the **cohort**), then measure what share is still active N periods later. Count **distinct users**, not events, and leave out cohorts that are too young to measure.
            """)},
            "debrief": [("daniel", "Now Marketing can see which months brought players who stayed. That changes their budget. Thank you!")],
        },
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
                 "text": "Write `pipelines/build_marts.py`. It creates the schema `marts` and rebuilds `marts.daily_ggr` from `raw.bets` (`CREATE OR REPLACE TABLE …`). Run it, then run the checks. The game compares every day with the source.",
                 "check": checks.mart_built, "costs_heart": False},
                {"title": "Point the dashboard at the mart",
                 "text": "Write the dashboard query in `sql/4.B_dashboard.sql`: the same result as task 4.3 (day, ggr, ggr_7d_avg, last 30 days), but reading **only** `marts.daily_ggr`. The game reads your query's plan, and `raw.bets` must not be in it.",
                 "check": checks.dashboard_on_mart, "costs_heart": True},
                {"title": "Keep it fresh",
                 "text": "A mart is only useful if it's up to date. Run `python -m datashift.tools.app_activity`, then your incremental load, then `build_marts.py`. The mart must include the new settlements. In `notes/4.B-dashboard.md`, explain why the new dashboard is cheaper, and what keeps the mart fresh.",
                 "check": checks.mart_fresh, "costs_heart": True},
                {"title": "Post-incident review", "quiz": True,
                 "text": "The forecast is back to €40 a month. Time for the review."},
            ],
            "quiz": [
                {"id": "r1", "q": "Why was the old dashboard so expensive?",
                 "options": ["The warehouse was too small", "Every refresh aggregated all raw bets again, 1,440 times a day, and you pay per byte scanned", "DuckDB is expensive", "Too many people had access"],
                 "answer": 1,
                 "explain": "The same heavy computation, repeated all day. The data only changes after a load, so the work should happen once per load.",
                 "nudge": "How often did the data change, and how often was it scanned?"},
                {"id": "r2", "q": "What's the main risk of a mart?",
                 "options": ["It's too small", "It goes stale if nobody rebuilds it after the data changes", "It can't be queried with SQL", "It doubles the storage bill"],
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
                {"cost": 1, "text": "Check your plan yourself: run `EXPLAIN` followed by your dashboard query in DuckDB. Every `Table:` line in the output is something it scans."},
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
