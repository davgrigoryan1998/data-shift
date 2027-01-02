from ..checks import level8 as checks
from ._md import md
from .level8_forget import FORGET_TASK
from .level8_lineage import LINEAGE_TASK

LEVEL = {
    "id": 8,
    "name": "Launch Day",
    "topic": "Dashboards, access and personal data, who reads what (lineage), time zones, presenting your work",
    "book": "Fundamentals of Data Engineering, Ch. 9 (Serving Data) and Ch. 10 (Security and Privacy)",
    "stage": "Playline goes international: 400 people · 2,000,000 players",
    "blurb": "Playline launches its new app in all eight markets on the same night, and everybody will look at your numbers. Decide who may see what, build the page that the whole company opens, and explain it when two people read two different numbers.",
    "missions": [
        # ------------------------------------------------------------------ 8.1
        {
            "id": "8.1",
            "type": "lore",
            "title": "A page people trust",
            "skill": "Modeling",
            "xp": 40,
            "coffee": 2,
            "story": [
                ("system", "Monday, 09:15 · #launch"),
                ("maya", "Two weeks until launch night: the new app goes live in all eight markets at once. I want **one page** with the numbers. Not eleven dashboards. One."),
                ("priya", "We have eleven dashboards because nobody ever asked what each one is *for* 😅"),
                ("lena", "Then let's ask first, and build second."),
            ],
            "body": md("""
                ## Serving: the last step

                You've moved, cleaned, modeled and tested data. None of it helps anyone until somebody **uses** it. This last step is called **serving**: dashboards, reports, or data for another program.

                ## Start with the question

                A good dashboard answers one question for one group of people. Before you build, ask three things:

                1. **Who** opens it, and how often?
                2. **What do they decide** with it?
                3. **What happens** if the number is bad?

                If nobody would do anything differently, you don't need the chart.

                ## One definition for each number

                Is GGR counted on the day a bet was placed, or on the day it was settled? With or without cancelled bets? Here are five made-up bets, and the question is always the same: how much was the GGR of Monday?

                ```lesson
                definition
                ```

                **Try it:** find all four answers. The green rows are the ones that count.

                **How to read it:** if every dashboard decides this for itself, you get different numbers for the same day, and then nobody trusts any of them. So the definition lives in **one place**: a mart in dbt, with tests. Dashboards only read it. Some companies use a special tool for this, called a **semantic layer** or metrics layer.

                ## Can you add it up?

                **Additive** numbers can be summed: bets, turnover, GGR. The GGR of a week is the GGR of its seven days, added up. But two kinds of numbers don't work like that. The first is the number of *different* players:

                ```lesson
                people
                ```

                **Try it:** press the squares, so that both numbers are the same. Then let one player come back on a second day.

                **How to read it:** someone who plays on Monday and on Tuesday is one player, not two. A sum of the days counts them twice. So for a week, count the different players in the bets of that week.

                The second kind is **ratios**, like the margin (GGR divided by turnover):

                ```lesson
                margins
                ```

                **Try it:** make Tuesday bigger and bigger. Which number moves, and which one stays at 8%?

                **How to read it:** ratios can't be summed, and they can't be averaged either. For the margin of a week, divide the week's GGR by the week's turnover.

                ## The right chart

                - A change over time: a **line**, or bars.
                - Comparing groups: **bars**, the longest first, starting at zero.
                - One important number now: just the **number**, big, next to something to compare it with.
                - Exact values: a **table**.

                ## Say how old it is

                Every page needs three small facts: **until when** the data goes, **which time zone** its days use, and **who to ask**. A page that hides its age looks right even when the pipeline stopped last week.

                ## Who may see it?

                Not everyone needs everything. **Least privilege** means that each person and each program gets only the access that their work needs. This matters most for **personal data**: anything about a person you can identify, like an email address. In the EU, the law for it is the **GDPR**. The safest personal data is the data you never copied.
            """),
            "objectives": [],
            "quiz": [
                {"id": "q1", "q": "Someone asks you for a new dashboard. What do you ask first?",
                 "options": ["Which colors and which kinds of charts they like",
                             "What they will decide with it",
                             "How many charts it needs, and who should be able to open it",
                             "Which database it should use"],
                 "answer": 1,
                 "explain": "The decision tells you which numbers matter, how fresh they must be, and which charts you can leave out.",
                 "nudge": "What makes a chart useful and not only pretty?"},
                {"id": "q2", "q": "Your mart has the number of active players **per day**. How do you get the active players of the whole week?",
                 "options": ["Add up the seven days",
                             "Take the average of the seven days",
                             "Count the different players of that week in the bets",
                             "Take the day with the most players, because the others were there on that day, too"],
                 "answer": 2,
                 "explain": "Many people play on more than one day. Only the bets still know who played, so you count `DISTINCT` players there.",
                 "nudge": "Anna plays on Monday and on Tuesday. How many players is that?"},
                {"id": "q3", "q": "Monday: turnover €1,000 and margin 10%. Tuesday: turnover €9,000 and margin 2%. What's the margin of both days together?",
                 "options": ["6%", "12%", "2.8%", "10%"],
                 "answer": 2,
                 "explain": "GGR is €100 + €180 = €280, and the turnover is €10,000. That's 2.8%. The average of 10% and 2% treats a small day like a big one.",
                 "nudge": "First calculate the GGR in euros for each day."},
                {"id": "q4", "q": "Two dashboards show a different GGR for the same day. What's the best long-term fix?",
                 "options": ["Delete the older dashboard",
                             "Define GGR once, in a tested mart, and let both read it",
                             "Write a note under both of them, so that the readers know about the difference",
                             "Show the average of the two numbers, because the truth is somewhere between them"],
                 "answer": 1,
                 "explain": "One definition in one place. Then two pages can't disagree.",
                 "nudge": "Where does each dashboard get its definition today?"},
                {"id": "q5", "q": "An analyst studies revenue per country. Which access follows **least privilege**?",
                 "options": ["The same admin account that the app uses, but only during office hours",
                             "Reading the bets and the players' countries, but not their emails",
                             "Reading and changing all tables, but for one week only",
                             "No access: they can ask you every time, and you send them a file"],
                 "answer": 1,
                 "explain": "Enough for the work, and nothing more. No access at all isn't the goal either, because the work must still get done.",
                 "nudge": "What exactly does this work need?"},
            ],
            "hints": [],
            "codex": {"title": "Serving data", "text": md("""
                Start with the **decision**, not with the chart. Define each number **once**, in a tested mart. Show **until when** the data goes, its **time zone**, and **who to ask**.

                **Additive**: bets, turnover, GGR. **Not additive**: different players, ratios. Calculate those again for every period.

                **Least privilege**: only the access that the work needs. Be most careful with **personal data**.
            """)},
            "debrief": [("maya", "\"What will you decide with it?\" Nobody has ever asked me that. I like it."),
                        ("lena", "Before we show anything to more people, let's decide who may see what.")],
        },
        # ------------------------------------------------------------------ 8.2
        {
            "id": "8.2",
            "type": "field",
            "title": "Who may see what?",
            "skill": "SQL",
            "xp": 100,
            "coffee": 3,
            "story": [
                ("system", "Tuesday, 10:20 · #data-team"),
                ("priya", "Could I get access to the app's database until the launch? I need bets and countries. I can use your login if that's easier 🙂"),
                ("daniel", "Please don't! That login can read every player's email address, and it can delete the whole database. An analyst needs neither."),
                ("lena", "Daniel is right. Let's make a **role** for analysts, with exactly what they need."),
            ],
            "body": md("""
                In Postgres, a **role** is a set of rights with a name. You give rights to the role `analyst` once. Later, every new analyst simply becomes a member of it.

                Analysts need this:

                | Table | Analysts may read |
                |---|---|
                | bets | everything |
                | games | everything |
                | players | everything except `username` and `email` |
                | transactions | nothing: their work doesn't need it |

                ## Step 1. Create the role

                Rights are code too, so keep them in a file. In VS Code, create `sql/8.2_analyst_role.sql`:

                ```sql
                CREATE ROLE analyst NOLOGIN;

                GRANT USAGE ON SCHEMA public TO analyst;
                GRANT SELECT ON bets, games TO analyst;
                ```

                **What it means:**

                - A new role has no rights on your tables. You add them one by one.
                - `NOLOGIN`: nobody can log in as "analyst". It's a group, not a person, so it needs no password.
                - `GRANT USAGE ON SCHEMA` lets the role find the tables in `public`. It doesn't open them.
                - `GRANT SELECT` lets it read these two tables. It can't change or delete anything.

                ## Step 2. Your turn: only some columns

                For `players`, you give rights to single columns. You write their names in brackets after `SELECT`. For example, this would open two columns of `games`:

                ```sql
                GRANT SELECT (game_id, name) ON games TO analyst;
                ```

                Add one line like that for `players`. Name every column **except** `username` and `email`. You find the column names in DBeaver, under `players` → Columns.

                ## Step 3. Run it

                In DBeaver, open a new SQL script on your database (**F3** opens the list of scripts). Paste your whole file, and press **Alt+X**, which runs all the statements.

                *You should see* a statistics window without errors.

                *Does it say that the role "analyst" already exists?* Then the first line already worked earlier. Select only the `GRANT` lines with the mouse, and press **Alt+X** again.

                ## Step 4. Look through an analyst's eyes

                Never trust rights that you haven't tried. As the owner, you can take on a role for a moment. In the same script, put your cursor in each line and run them one by one with **Ctrl+Enter**:

                ```sql
                SET ROLE analyst;

                SELECT country, count(*) FROM players GROUP BY country;

                SELECT * FROM players;

                RESET ROLE;
                ```

                *You should see:*

                - The second query works, and shows the number of players in each country.
                - The third one stops with `permission denied for table players`. **That's what you want.** `*` means every column, and the emails are locked.
                - `RESET ROLE` makes you the owner again. Don't forget it, or your next queries will stop with the same error.

                **Good to know:** your generator deletes the tables and creates new ones, and rights disappear together with their table. If you ever run the generator again, run your `GRANT` lines again too.

                ## Step 5. Answer the questions, then run the checks

                The game asks Postgres which rights the role has.
            """),
            "objectives": [
                "**Steps 1–3:** the role `analyst` exists, and `sql/8.2_analyst_role.sql` has the code for it.",
                "It can read `bets`, `games`, and the useful columns of `players`.",
                "It can't read emails, usernames or transactions, and it can't change anything.",
                "**Step 4:** you tried it yourself with `SET ROLE`.",
            ],
            "check": checks.analyst_role,
            "questions": [
                {"id": "star", "q": "As `analyst`, `SELECT * FROM players` fails, although most columns are open. Why?",
                 "options": ["The role can't read `players` at all",
                             "`*` asks for all columns, and one of them is locked",
                             "`SELECT *` always needs the rights of the table's owner",
                             "The table has too many rows for a role that can only read"],
                 "answer": 1,
                 "explain": "Postgres doesn't quietly leave out the locked columns. It stops, so you notice. Name the columns you need, which is a good habit anyway.",
                 "nudge": "Which columns does `*` stand for?"},
                {"id": "copies", "q": "The app's emails are locked for analysts now. Where does **another copy** of them still exist?",
                 "options": ["In the table `bets`",
                             "In `raw.players` in your warehouse",
                             "In `fct_bets`, because it joins the bets with the players",
                             "Nowhere: the lock works for every copy of the table"],
                 "answer": 1,
                 "explain": "`ingest_dims.py` copies the whole table, so the warehouse has the emails too. Rights don't travel with a copy. The best fix is to not load a column that nobody needs.",
                 "nudge": "Think of `ingest_dims.py`. Which columns does it load?"},
                {"id": "forget", "q": "A player asks Playline to delete their personal data. What does that mean for you?",
                 "options": ["Nothing: personal data is in the app, and Sam takes care of the app",
                             "You must be able to find and remove it in **every** copy: the app, the warehouse, exports and backups",
                             "You take the rights of the role `analyst` away, so that nobody can read it anymore",
                             "You delete the player and all of their bets, so that nothing is left"],
                 "answer": 1,
                 "explain": "The GDPR gives people this right. Some data, like money records, must often be kept by law, but then without anything that isn't needed. Every copy that you don't make is one less to clean.",
                 "nudge": "How many places have you copied the players to since Level 2?"},
            ],
            "hints": [
                {"cost": 1, "text": "The columns that analysts may read are `player_id`, `country`, `signup_channel` and `registered_at`. If your table also has `updated_at`, you can add it."},
            ],
            "codex": {"title": "Roles and personal data", "text": md("""
                `CREATE ROLE analyst NOLOGIN` makes a group. `GRANT SELECT ON table` opens a table, and `GRANT SELECT (col, col) ON table` opens only some columns. People become members of the role, and nobody shares a login.

                Try it with `SET ROLE analyst`, and go back with `RESET ROLE`.

                Rights don't travel with copies. **Don't load personal data that nobody needs.**
            """)},
            "debrief": [("priya", "My queries work, and I can't break anything. That's surprisingly relaxing."),
                        ("daniel", "And nobody's email leaves the app. Thank you 🙏")],
        },
        FORGET_TASK,
        # ------------------------------------------------------------------ 8.3
        {
            "id": "8.3",
            "type": "field",
            "title": "One table for the page",
            "skill": "Modeling",
            "xp": 110,
            "coffee": 4,
            "story": [
                ("system", "Wednesday, 11:00 · #launch"),
                ("maya", "For the page I need bets, turnover and GGR, per day and per market. That's how I decide where we spend the launch budget."),
                ("lena", "So one row per day and market. Build it as a dbt model, and the page only has to read it. **All the logic stays in dbt**, where we can test it."),
            ],
            "body": md("""
                Your star schema has everything already. Now you make a small table from it that's ready to show: `mart_daily_market`.

                Before you start, switch your DAG off in Airflow, if it's running. It needs the same warehouse file.

                ## Step 1. Decide what a day is

                `settled_at` is a moment, and you need a date. But a moment has a different date in different time zones. Finance works in **UTC**, so say it in the code. Otherwise dbt uses the time zone of the computer it runs on: your days on Windows would be different from the days that Airflow makes.

                ```sql
                cast(f.settled_at at time zone 'UTC' as date) as day
                ```

                ## Step 2. Your turn: the model

                In VS Code, create `dbt/models/marts/mart_daily_market.sql`. It makes one row for each day and country, with these columns:

                | Column | What it is |
                |---|---|
                | day | the day the bet was settled, with the line from step 1 |
                | country | the player's country **today**, from `dim_players`: Maya plans the next weeks, so today is what counts |
                | settled_bets | the number of bets |
                | turnover | the sum of `stake` |
                | ggr | the sum of `ggr`, which `fct_bets` already calculates |

                Go step by step:

                1. Start from `{{ ref('fct_bets') }} f`, and join `{{ ref('dim_players') }} p` with the player's id.
                2. Keep only settled bets: the status is `won` or `lost`.
                3. Group by the day and the country. `group by 1, 2` means "by the first two columns".

                Like in all your models, there's no `;` at the end.

                ## Step 3. Test that no money gets lost

                A join can lose rows or double them. So compare the new table with the fact table. Create `dbt/tests/daily_market_matches.sql`:

                ```sql
                -- The mart must have the same GGR as the fact table.
                select m.ggr as mart, f.ggr as fact
                from (select sum(ggr) as ggr from {{ ref('mart_daily_market') }}) m
                cross join (select sum(ggr) as ggr from {{ ref('fct_bets') }}) f
                where abs(m.ggr - f.ggr) > 0.01
                ```

                It returns a row only if the two numbers are different, and then the test fails.

                Next, add this to the end of `dbt/models/marts/_models.yml`. Keep the spaces at the start of each line:

                ```yaml
                  - name: mart_daily_market
                    description: Settled bets, turnover and GGR for each day (UTC) and market.
                    columns:
                      - name: day
                        data_tests:
                          - not_null
                      - name: country
                        data_tests:
                          - not_null
                ```

                ## Step 4. Build it

                In the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

                ```
                cd dbt
                dbt build
                ```

                *You should see* these two lines somewhere in the output, and `ERROR=0` at the end:

                ```
                OK created sql table model main.mart_daily_market ....... [OK in 0.05s]
                PASS daily_market_matches ............................... [PASS in 0.02s]
                ```

                Warnings from Level 7 are fine.

                ## Step 5. Look at it

                Go back to the project folder, and open the warehouse:

                ```
                cd ..
                duckdb -readonly data/warehouse.duckdb
                ```

                At the DuckDB prompt, look at the newest rows:

                ```sql
                SELECT * FROM mart_daily_market ORDER BY day DESC, ggr DESC LIMIT 16;
                ```

                *You should see* up to eight rows for each day, one for each market. A negative `ggr` is possible: on that day, the players there won more than they lost.

                Type `.quit`, answer the questions, and run the checks.
            """),
            "objectives": [
                "**Step 2:** the dbt model `mart_daily_market` has one row for each day (UTC) and country.",
                "**Step 3:** a test compares its GGR with `fct_bets`, and `day` and `country` are never empty.",
                "**Step 4:** `dbt build` finishes without errors.",
            ],
            "check": checks.daily_market,
            "questions": [
                {"id": "players", "q": "Maya also wants \"active players of the last 14 days\". Why can't the page get that number from a daily column `active_players`?",
                 "options": ["dbt can't count different players, so the column would have to be empty",
                             "Somebody who played on five days would be counted five times",
                             "The number would be too small, because new players are missing on some days",
                             "It can: just add up the 14 days, like with the turnover"],
                 "answer": 1,
                 "explain": "Different players aren't additive. For 14 days, count them in `fct_bets`, or make another small table just for that.",
                 "nudge": "One person plays every day. What does the sum of the days say?"},
                {"id": "logic", "q": "Why put the calculation in a dbt model, and not in the script that makes the page?",
                 "options": ["Python makes small mistakes with decimals, and SQL doesn't",
                             "There it has tests, and other pages can use the same definition",
                             "dbt can make the page by itself later, so the script isn't needed anymore",
                             "The page would need the password of the warehouse, and that isn't safe"],
                 "answer": 1,
                 "explain": "Pages come and go. The definition of a number should stay in one tested place.",
                 "nudge": "Next month, Priya builds a second page. Where does she get GGR from?"},
            ],
            "hints": [
                {"cost": 1, "text": "The end of the model:\n\n```sql\nfrom {{ ref('fct_bets') }} f\njoin {{ ref('dim_players') }} p on p.player_id = f.player_id\nwhere f.status in ('won', 'lost')\ngroup by 1, 2\n```"},
            ],
            "codex": {"title": "A mart for a page", "text": md("""
                Make a small table with exactly the **grain** the page shows, like one row per day and market. The page only reads it.

                Say the **time zone** when you turn a moment into a day: `cast(ts at time zone 'UTC' as date)`. Without it, the result depends on the computer.

                Test that the **total** is the same as in the fact table.
            """)},
            "debrief": [("maya", "Brazil earns more than I thought. That changes the budget already!")],
        },
        # ------------------------------------------------------------------ 8.4
        {
            "id": "8.4",
            "type": "field",
            "title": "The launch page",
            "skill": "Python",
            "xp": 120,
            "coffee": 4,
            "story": [
                ("system", "Friday, 09:40 · #launch"),
                ("maya", "The board has eleven people. Nobody will install anything, and nobody will log in to anything. Can you just send them a page?"),
                ("lena", "Yes. A Python script reads the mart and writes one HTML file. It opens in every browser, and the pipeline can make a new one after every load."),
            ],
            "body": md("""
                Tools like Power BI, Tableau or Metabase make dashboards that you can click through. But often one simple page is enough, and it shows you what all those tools do inside: ask a mart, then draw the answer.

                ## Step 1. Ask for the days

                In VS Code, create `pipelines/launch_page.py`, and start with this:

                ```python
                \"\"\"Write data/reports/launch.html: the last 14 full days, for the whole company.\"\"\"
                import os
                from datetime import datetime, timedelta, timezone
                from html import escape

                import duckdb

                DAYS = 14
                con = duckdb.connect("data/warehouse.duckdb", read_only=True)

                last_day = con.execute("SELECT max(day) FROM mart_daily_market").fetchone()[0] - timedelta(days=1)
                first_day = last_day - timedelta(days=DAYS - 1)

                daily = con.execute(\"\"\"
                    SELECT day, sum(ggr) AS ggr
                    FROM mart_daily_market
                    WHERE day BETWEEN ? AND ?
                    GROUP BY day
                    ORDER BY day
                \"\"\", [first_day, last_day]).fetchall()
                ```

                **How to read it:**

                - `read_only=True`: a page never needs to change the warehouse. That's least privilege again.
                - `last_day` is the day **before** the newest one. The newest day isn't over yet, so it would look like a bad day.
                - DuckDB puts your two dates where the `?` are.

                ## Step 2. Your turn: the markets

                Below that, add the second question. Write the query yourself:

                ```python
                markets = con.execute(\"\"\"
                    -- your query goes here
                \"\"\", [first_day, last_day]).fetchall()
                ```

                It needs one row for each country, for the same 14 days, with four columns in this order: `country`, the sum of `settled_bets`, the sum of `turnover`, and the sum of `ggr`. The country with the highest GGR comes first.

                **Try it.** Save the file, and look at the first row of your answer. In the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

                ```
                python -c "from pipelines.launch_page import *; print(len(markets), markets[0])"
                ```

                *You should see* the number of countries and the first one, with its four values in the right order. Your numbers are different:

                ```
                8 ('Malta', 1240, Decimal('18532.40'), Decimal('911.75'))
                ```

                `Decimal` is Python's type for exact numbers, so no cent gets lost.

                ## Step 3. Draw the page

                Add this at the end of the file. You don't need to learn the HTML. Look at where the numbers go in:

                ```python
                def euro(x):
                    return f"€{x:,.0f}"


                bets = sum(m[1] for m in markets)
                turnover = sum(m[2] for m in markets)
                ggr = sum(m[3] for m in markets)
                margin = 100 * ggr / turnover

                highest = max(g for _, g in daily)
                bars = "".join(
                    f'<div class="bar"><span>{day:%d %b}</span><i style="width:{max(0, 60 * g / highest):.0f}%"></i><b>{euro(g)}</b></div>'
                    for day, g in daily)
                rows = "".join(
                    f"<tr><td>{escape(country)}</td><td>{n:,}</td><td>{euro(t)}</td><td>{euro(g)}</td></tr>"
                    for country, n, t, g in markets)

                page = f\"\"\"<!doctype html>
                <html lang="en"><head><meta charset="utf-8"><title>Playline launch</title>
                <style>
                  body {{ font: 16px system-ui; max-width: 760px; margin: 40px auto; padding: 0 16px; color: #1c2430 }}
                  .cards {{ display: flex; flex-wrap: wrap; gap: 12px }}
                  .cards div {{ flex: 1; border: 1px solid #d5dbe3; border-radius: 10px; padding: 14px }}
                  .cards b {{ display: block; font-size: 24px }}
                  .bar {{ display: flex; align-items: center; gap: 10px; margin: 5px 0 }}
                  .bar span {{ width: 60px }}
                  .bar i {{ background: #0e9f6e; height: 18px; border-radius: 4px }}
                  table {{ border-collapse: collapse; width: 100% }}
                  td, th {{ text-align: right; padding: 7px; border-bottom: 1px solid #d5dbe3 }}
                  td:first-child, th:first-child {{ text-align: left }}
                </style></head><body>
                <h1>Playline launch</h1>
                <p>{first_day} to {last_day}, full days in UTC.</p>
                <div class="cards">
                  <div>GGR <b>{euro(ggr)}</b></div>
                  <div>Turnover <b>{euro(turnover)}</b></div>
                  <div>Settled bets <b>{bets:,}</b></div>
                  <div>Margin <b>{margin:.1f}%</b></div>
                </div>
                <h2>GGR per day</h2>{bars}
                <h2>Markets</h2>
                <table><tr><th>Market</th><th>Bets</th><th>Turnover</th><th>GGR</th></tr>{rows}</table>
                <p>Made {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC. Questions? Ask the data team.</p>
                </body></html>\"\"\"

                os.makedirs("data/reports", exist_ok=True)
                with open("data/reports/launch.html", "w", encoding="utf-8") as f:
                    f.write(page)
                print(f"Launch page: {first_day} to {last_day}, GGR {euro(ggr)}")
                ```

                - `f"€{x:,.0f}"` shows the money without cents, with a comma after every three digits: `€1,235`. `{day:%d %b}` writes a date as `01 Dec`.
                - `sum(m[1] for m in markets)` goes through all markets, and adds up the second value of each. `"".join(…)` glues many small texts together into one: here, one bar for each day.
                - A day with a negative GGR would get a bar with a negative width. `max(0, …)` turns that into 0.
                - In a text with an `f` in front, `{…}` is a place for a value. The design rules of the page need real brackets, so there they're written twice: `{{ … }}`. (This has nothing to do with the `{{ }}` of dbt.)
                - `escape()` makes sure that a text from the database is shown as text. Without it, a name with `<` in it could break the page, or even run code in the reader's browser.
                - The margin is calculated from the two sums. It isn't an average of 14 margins.
                - The file goes to `data/`, which Git ignores. Company numbers don't belong in your repository.

                ## Step 4. Make it and look at it

                In the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

                ```
                python pipelines/launch_page.py
                ```

                *You should see* one line with the two dates and the GGR. Now open the page in your browser:

                ```
                start data\\reports\\launch.html
                ```

                *You should see* four big numbers, 14 green bars and a table with eight markets. A day with a negative GGR has a number but no bar.

                **Does it make sense?** Over a long time, the margin is near 5%. Over only 14 days, luck moves it a lot: anything between 0% and 15% is normal. The first market in the table should have the highest GGR.

                Then answer the question, and run the checks. The game compares the page with your mart.
            """),
            "objectives": [
                "**Steps 1–3:** `pipelines/launch_page.py` reads `mart_daily_market` and writes `data/reports/launch.html`.",
                "The page shows the last 14 **full** days, with the total GGR and all eight markets.",
                "It says until when the data goes, and it has no personal data.",
                "**Step 4:** you've opened it in your browser.",
            ],
            "check": checks.launch_page,
            "questions": [
                {"id": "today", "q": "Why does the page leave out the newest day?",
                 "options": ["The page would be too wide with one more day in the chart",
                             "That day isn't over, so it would look like a drop",
                             "The bets of the newest day haven't been checked by Finance yet",
                             "The GDPR says that data from today can't be shown to others"],
                 "answer": 1,
                 "explain": "It's the same trap as in task 7.3. Eleven board members would all ask you why revenue is falling.",
                 "nudge": "It's 10:00. How many hours of bets does today have?"},
                {"id": "stale", "q": "The pipeline stops on Saturday, but the script still runs every day. On Monday, how can a reader notice the problem?",
                 "options": ["The page is empty, because there's no data for the new day",
                             "The dates at the top don't move, although the line \"Made …\" is new",
                             "The numbers turn red, because they're older than one day",
                             "The line \"Made …\" at the bottom still shows the date of Saturday"],
                 "answer": 1,
                 "explain": "The dates come from the data, and \"Made\" comes from the clock. A page that shows only the clock would look perfectly fresh.",
                 "nudge": "Which of the two comes from the mart?"},
            ],
            "hints": [
                {"cost": 1, "text": "It's almost the query from step 1. Group by `country` instead of `day`, add the other two sums, and order by the last column from high to low."},
            ],
            "codex": {"title": "A report as a file", "text": md("""
                A script can read a mart and write **one HTML file**. It opens everywhere, needs no login, and the pipeline can make it after every load.

                Show **full days** only. Take the date from the **data**, not from the clock. Open the warehouse **read-only**, and `escape()` every text.
            """)},
            "debrief": [("maya", "Eleven people opened it, and nobody asked me a question. That has never happened before."),
                        ("priya", "I'm deleting nine dashboards today. Best Friday ever.")],
        },
        LINEAGE_TASK,
        # ------------------------------------------------------------------ 8.5
        {
            "id": "8.5",
            "type": "puzzle",
            "title": "Say it so they understand",
            "skill": "Foundations",
            "xp": 50,
            "coffee": 2,
            "story": [
                ("lena", "On launch night, everybody will ask you something. The same fact needs different words for a board member and for Sam. And please, the right chart."),
            ],
            "body": "Click a card, then click where it belongs. Submit when every card is placed. Wrong cards go back to the pile.",
            "puzzle": [
                {"title": "Which chart?",
                 "categories": ["Line over time", "Bars", "One big number", "Table"],
                 "items": [
                     {"id": "a", "text": "GGR for every day of the last year", "answer": "Line over time",
                      "explain": "Many points in time: a line shows the direction."},
                     {"id": "b", "text": "Which of the eight markets earns the most?", "answer": "Bars",
                      "explain": "You compare groups, so the lengths do the work. Put the longest first."},
                     {"id": "c", "text": "How many players are online right now, on the office screen", "answer": "One big number",
                      "explain": "One value, seen from far away. A chart would only hide it."},
                     {"id": "d", "text": "The exact amounts per market, to compare with the bank", "answer": "Table",
                      "explain": "When people need exact values, give them a table."},
                     {"id": "e", "text": "Did sign-ups change after the new app came out?", "answer": "Line over time",
                      "explain": "Before and after: time goes from left to right."},
                     {"id": "f", "text": "Stakes per game category last month", "answer": "Bars",
                      "explain": "A few groups to compare. Bars are easier to read than a pie."},
                 ]},
                {"title": "Who is this sentence for?",
                 "categories": ["The board", "A developer", "An analyst"],
                 "items": [
                     {"id": "a", "text": "\"The launch earned 12% more than a normal week. Brazil is the reason.\"", "answer": "The board",
                      "explain": "First the result, then the reason. No tool names."},
                     {"id": "b", "text": "\"Since 14:05, settled_at is empty for new bets. Can you check your last release?\"", "answer": "A developer",
                      "explain": "What, since when, and where to look."},
                     {"id": "c", "text": "\"GGR is counted on the settlement day, in UTC. Use mart_daily_market.\"", "answer": "An analyst",
                      "explain": "The exact definition, and the table to use."},
                     {"id": "d", "text": "\"Yesterday's numbers are two hours late. They're not wrong. The next update is at 11:00.\"", "answer": "The board",
                      "explain": "What it means for them, and when they'll hear more."},
                     {"id": "e", "text": "\"Don't add up active_players over several days. It counts people twice.\"", "answer": "An analyst",
                      "explain": "A warning for someone who works with the table."},
                     {"id": "f", "text": "\"The query locks the bets table for 40 seconds. Could we add an index?\"", "answer": "A developer",
                      "explain": "A technical problem, with an idea for solving it."},
                 ]},
            ],
            "hints": [],
            "codex": {"title": "Presenting data", "text": md("""
                Say the **result** first, then the reason, then the details, if anyone asks. Change your words for each reader: the **board** wants meaning, a **developer** wants facts to act on, an **analyst** wants definitions.

                **Time** → line. **Groups** → bars. **One value** → a number. **Exact amounts** → a table.
            """)},
            "debrief": [("lena", "You're ready. See you on launch night 🚀")],
        },
        # ------------------------------------------------------------------ 8.B
        {
            "id": "8.B",
            "type": "boss",
            "title": "Incident: two numbers for one night",
            "skill": "Modeling",
            "xp": 300,
            "coffee": 6,
            "story": [
                ("system", "Launch night, 23:50 · #launch"),
                ("maya", "🚀 We're live in all eight markets! But I have a problem. My page and the team in Brazil show **different GGR for the same day**. Same bets, same database. The board is watching. Who is wrong?"),
                ("sam", "I checked twice. Every bet is there, and nothing is there twice."),
                ("lena", "Then maybe nobody is wrong. Ask them one question: when does *their* day start?"),
            ],
            "body": md("""
                When it's 01:30 at night in UTC, it's still 22:30 in São Paulo, on the day **before**. A bet that's settled at this moment belongs to Tuesday for Finance, but to Monday for the team in Brazil.

                **The plan**

                1. **Prove it:** how many of Brazil's bets land on another day?
                2. **Serve both:** Finance keeps its UTC days. The markets get a second table with their own local days. No bet gets lost on the way.
                3. **The review:** what do you tell the board?

                **Team trust: 3 points.** A failed check in step 2, or a wrong answer in the review, costs one point.

                Switch your DAG off in Airflow while you work, if it's running.
            """),
            "phases": [
                {"title": "Prove it with numbers",
                 "text": md("""
                    You need to see one moment as two dates. DuckDB can do that. In the VS Code terminal, in the project folder, open your warehouse:

                    ```
                    duckdb -readonly data/warehouse.duckdb
                    ```

                    At the DuckDB prompt, try it with a moment that you choose yourself:

                    ```sql
                    SELECT CAST(TIMESTAMPTZ '2026-12-01 01:30:00+00' AT TIME ZONE 'UTC' AS DATE) AS utc_day,
                           CAST(TIMESTAMPTZ '2026-12-01 01:30:00+00' AT TIME ZONE 'America/Sao_Paulo' AS DATE) AS local_day;
                    ```

                    *You should see* 1 December and 30 November. It's the same moment, but on two different days.

                    **Your turn.** In VS Code, create `sql/8.B_brazil_days.sql`. For all **settled** bets (won or lost) of players from **Brazil**, it returns one row with two columns:

                    - `bets`: how many there are
                    - `other_day`: how many of them have a different day in São Paulo than in UTC

                    Use `fct_bets` and `dim_players`. To count only some rows, use `count(*) FILTER (WHERE …)`, and compare the two dates with `<>`.

                    Save the file, and run it at the DuckDB prompt:

                    ```
                    .read sql/8.B_brazil_days.sql
                    ```

                    *You should see* that around one bet in eight has another day. São Paulo is 3 hours behind UTC, and 3 of 24 hours is one eighth. So the difference is real, and nobody made a mistake.

                    Type `.quit`, then run the checks.
                 """),
                 "check": checks.incident_prove, "costs_heart": False},
                {"title": "Give each market its own day",
                 "text": md("""
                    Every market needs its own time zone. That's a small list that almost never changes, so it's a job for a **seed**, like the country codes in Level 5.

                    **1. The seed.** Create `dbt/seeds/market_timezones.csv`:

                    ```
                    country,time_zone
                    Malta,Europe/Malta
                    Estonia,Europe/Tallinn
                    Finland,Europe/Helsinki
                    Ireland,Europe/Dublin
                    Germany,Europe/Berlin
                    Sweden,Europe/Stockholm
                    Spain,Europe/Madrid
                    Brazil,America/Sao_Paulo
                    ```

                    Why names, and not "3 hours behind"? Because in Europe, the clocks change twice a year. The name of a time zone knows about that, and a fixed number doesn't.

                    **2. Your turn: the model.** Create `dbt/models/marts/mart_market_day.sql`. It's almost a copy of `mart_daily_market.sql`, with three changes:

                    - Join the seed too: `join {{ ref('market_timezones') }} z on z.country = p.country`
                    - Take the time zone from the seed: write `z.time_zone` where you had `'UTC'`, without quotation marks.
                    - Call the first column `market_day`, not `day`. Then nobody can mix them up.

                    The other columns stay the same: `country`, `settled_bets`, `turnover`, `ggr`.

                    **3. Test that nothing is lost.** Create `dbt/tests/market_days_match.sql`:

                    ```sql
                    -- Other days, but the same bets: every market must have the same totals in both marts.
                    with utc as (
                        select country, sum(settled_bets) as bets, sum(ggr) as ggr from {{ ref('mart_daily_market') }} group by country
                    ),
                    market as (
                        select country, sum(settled_bets) as bets, sum(ggr) as ggr from {{ ref('mart_market_day') }} group by country
                    )
                    select *
                    from utc full join market using (country)
                    where utc.bets is distinct from market.bets or abs(utc.ggr - market.ggr) > 0.01
                    ```

                    If a country is missing in the seed, the join drops all of its bets. This test notices that.

                    **4. Build.** Save the files. In the VS Code terminal, in the project folder:

                    ```
                    cd dbt
                    dbt build
                    ```

                    *You should see* `PASS market_days_match`, and `ERROR=0` at the end.

                    **5. Look before you check.** A failed check costs a trust point here. Go back to the project folder and open the warehouse:

                    ```
                    cd ..
                    duckdb -readonly data/warehouse.duckdb
                    ```

                    Compare Brazil's days at the DuckDB prompt:

                    ```sql
                    SELECT u.day, u.ggr AS utc_ggr, m.ggr AS local_ggr
                    FROM mart_daily_market u
                    JOIN mart_market_day m ON m.market_day = u.day AND m.country = u.country
                    WHERE u.country = 'Brazil'
                    ORDER BY u.day DESC
                    LIMIT 7;
                    ```

                    *You should see* two different numbers on most days. These are the two numbers from Maya's message. Type `.quit`, then run the checks.
                 """),
                 "check": checks.incident_local_days, "costs_heart": True},
                {"title": "Explain it to the board", "quiz": True,
                 "text": "It's 00:40. You know why the numbers are different, and both tables are ready. Now find the right words."},
            ],
            "quiz": [
                {"id": "r1", "q": "What do you tell the board?",
                 "options": ["\"Brazil's number is wrong, because the page uses another day. Please ignore it until we've repaired it.\"",
                             "\"Both numbers are right. Finance's day ends at midnight UTC, and Brazil's day ends three hours later. In total, they're the same.\"",
                             "\"We had a TIMESTAMPTZ problem in a dbt model that casts to a date, and it's fixed now.\"",
                             "\"We're looking into it, and we'll write to you as soon as we know who made the mistake.\""],
                 "answer": 1,
                 "explain": "The result first, in words that everyone understands, and nobody looks bad. The technical details can wait until someone asks.",
                 "nudge": "Which sentence is true, and also clear for someone who has never seen a database?"},
                {"id": "r2", "q": "Why do you keep **two** tables, and not switch everything to local days?",
                 "options": ["dbt can't delete a table that other models still read",
                             "They answer two questions: the company's day, and the players' day",
                             "If one of them breaks, the page can still use the other one",
                             "Local days are less exact, so somebody has to check them against UTC"],
                 "answer": 1,
                 "explain": "Two questions, two tables, and each one says which day it uses. With only local days, \"Playline's Monday\" would be 29 hours long.",
                 "nudge": "Who uses which number, and for what?"},
                {"id": "r3", "q": "What stops this from happening again with the next page?",
                 "options": ["Everybody in the team learns the time zones of all the markets by heart",
                             "Every page says which time zone its days use",
                             "The data team looks at each new page before the board can see it",
                             "The app saves the local times, so nobody has to calculate them anymore"],
                 "answer": 1,
                 "explain": "Put the knowledge where people look: in the names and on the page. And keep storing moments in UTC. You can always turn them into local days later, but not the other way around.",
                 "nudge": "Where would a reader look at 23:50?"},
            ],
            "hints": [
                {"cost": 1, "text": "The first column of `mart_market_day`:\n\n```sql\ncast(f.settled_at at time zone z.time_zone as date) as market_day\n```"},
            ],
            "codex": {"title": "Days and time zones", "text": md("""
                Store **moments** in UTC. Turn them into **days** only when you show them, and say whose day it is: `cast(ts at time zone 'America/Sao_Paulo' as date)`.

                Use time zone **names**, not a number of hours, because clocks change. When two numbers don't agree, first ask for the **definition**. Often, both are right.
            """)},
            "debrief": [
                ("maya", "I read your sentence to the board, word for word. They nodded. Then they asked who you are 😄"),
                ("sam", "Three hours of difference, and I was already looking for a bug in my code. Beer's on me."),
                ("lena", "You started here with an empty database. Tonight, eight countries run on yours. You take data from an app to a decision, you test it, you fix it when it breaks, and you can explain it. That's the job. **You're a data engineer.** 🎉"),
                ("lena", "One thing is left. Until now, I always gave you the steps. Next time, you only get the goal. 😉"),
            ],
            "reward_title": "Launch Lead",
        },
    ],
}
