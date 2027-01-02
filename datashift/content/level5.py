from ..checks import level5 as checks
from ._md import md
from .level5_history import HISTORY_TASK
from .level5_model import MODEL_TASK

ALARM_STEP = md("""
    **Set the alarm.** In `dbt/models/staging/_models.yml`, add the column `country` to `stg_players`, with an **accepted_values** test. The values are our 8 markets: `Malta`, `Estonia`, `Finland`, `Ireland`, `Germany`, `Sweden`, `Spain` and `Brazil`. It works like your test on `status`.

    **Then reproduce the change.** In the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

    ```
    python -m datashift.tools.app_activity --country-codes
    python pipelines/ingest_dims.py
    cd dbt
    dbt build
    cd ..
    ```

    First, 40 new players sign up with Sam's new form. The second line copies the players to your warehouse, and `dbt build` tests them.

    *You should see* `FAIL 8 accepted_values_stg_players_country__…` (a little less than 8 is fine: it's the number of new codes), and also `SKIP relation main.dim_players`. That's good news, twice. Your alarm works. And dbt didn't rebuild `dim_players` from bad data, so the table still has its last correct version. The snapshot from task 5.H was skipped, too: no code gets into your history.
""")

SEED_STEP = md("""
    **The seed.** Create the folder `dbt/seeds`, and in it `country_codes.csv`:

    ```
    code,country
    MT,Malta
    EE,Estonia
    FI,Finland
    IE,Ireland
    DE,Germany
    SE,Sweden
    ES,Spain
    BR,Brazil
    ```

    `dbt build` loads it as a table, and your models read it with `{{ ref('country_codes') }}`.

    **Your turn: the join.** Change `stg_players.sql`. Join the seed to the players where `code` is the player's country. The result still has one column called `country`: the name from the seed if the player has a code, and the old value if not. Task 1.S3 has both tools you need: a join that keeps rows without a match, and a function that returns the first value that isn't empty.

    **One trap:** both tables have a column with the name `country`. So give each table a short name behind it, like `from {{ source('raw', 'players') }} p`, and write it before every column: `p.player_id`, `p.country`. Without that, DuckDB says `Ambiguous reference to column name "country"`: it doesn't know which one you mean. At the end, `as country` gives your new column its name.

    **Look before you check.** A failed check costs a trust point here, so test your work first. In the VS Code terminal, from the project folder:

    ```
    cd dbt
    dbt build
    cd ..
    duckdb -readonly data/warehouse.duckdb
    ```

    The build must end with `ERROR=0`. Then, at the DuckDB prompt:

    ```sql
    SELECT country, count(*) AS players FROM dim_players GROUP BY country ORDER BY players DESC;
    ```

    *You should see* 8 full names and not one code. Type `.quit`, then run the checks.
""")

CONTRACT_STEP = md("""
    The seed fixed today's data. The contract protects tomorrow's. Every model above `stg_players` relies on its columns, so make them a promise that dbt checks on every build.

    In `dbt/models/staging/_models.yml`, give `stg_players` a **contract**: switch it on, give **every** column a `data_type`, describe what `country` promises, and name an owner. Keep the tests you already have. It looks like this:

    ```yaml
      - name: stg_players
        config:
          contract:
            enforced: true
          meta:
            owner: "Data team (you). Source: Sam, app team"
        columns:
          - name: player_id
            data_type: integer
            data_tests: [unique]
          - name: username
            data_type: varchar
          - name: country
            data_type: varchar
            description: "Full English name of one of our 8 markets. Codes are mapped in staging. The app team warns us two weeks before any change."
            data_tests:
              - accepted_values:
                  arguments:
                    values: ['Malta', 'Estonia', 'Finland', 'Ireland', 'Germany', 'Sweden', 'Spain', 'Brazil']
          - name: signup_channel
            data_type: varchar
          - name: registered_at
            data_type: timestamp with time zone
          - name: updated_at
            data_type: timestamp with time zone
    ```

    Your columns and types may be a little different: list exactly the columns that your `stg_players.sql` selects. (`data_tests: [unique]` is the short way to write a list in one line.) Then, in the VS Code terminal, go into the `dbt` folder (`cd dbt`) and run `dbt build`. If a type is wrong, dbt stops and shows you a table:

    ```
    | column_name | definition_type | contract_type | mismatch_reason    |
    | ----------- | --------------- | ------------- | ------------------ |
    | player_id   | INTEGER         | BIGINT        | data type mismatch |
    ```

    `definition_type` is the type that your SQL really makes. Copy it into the YAML and build again, until you see `ERROR=0`.

    **See it work.** In `stg_players.sql`, change `as country` to `as country_name`, and run `dbt build`. *You should see* `missing in definition`: dbt refuses to build the model, so nothing above it gets the wrong column. Undo the change, and build once more. When it says `ERROR=0`, go back with `cd ..` and run the checks.
""")


LEVEL = {
    "id": 5,
    "name": "Data Modeling with dbt",
    "topic": "dbt, staging and marts, tests, keys and normal forms, star schemas, history with snapshots, seeds, data contracts",
    "book": "Fundamentals of Data Engineering, Ch. 8",
    "stage": "Playline grows: 130 people · 250,000 players",
    "blurb": "Playline's SQL lives in twenty scripts nobody dares to touch. Turn it into software with dbt: models that build on each other, tests that catch bad data, and a star schema everyone can understand.",
    "missions": [
        # ------------------------------------------------------------------ 5.1
        {
            "id": "5.1",
            "type": "lore",
            "title": "SQL as software",
            "skill": "Modeling",
            "xp": 40,
            "coffee": 2,
            "story": [
                ("system", "Monday, 09:00 · #data-team"),
                ("lena", "Confession: our transformations are a folder of SQL files, run by hand, in an order only I remember 🙈"),
                ("lena", "If I'm ill, the reports die. Today we fix that with **dbt**, the tool almost every data team uses to turn SQL into tested, documented software."),
            ],
            "body": md("""
                ## What dbt does

                **dbt** (data build tool) runs your `SELECT` statements inside the warehouse, and saves the results as tables or views. Each `.sql` file is a **model**. So far, that's your folder of SQL files. But dbt also knows in which order they have to run. Look at what happens without it, and then with it:

                ```lesson
                models
                ```

                **Try it,** in this order:

                1. Press **Run the files from A to Z**, and then once more.
                2. Press **dbt build**.
                3. Press **dbt build, with a bad row in stg_bets**. Which models does dbt leave out, and why not all of them?
                4. Press a few boxes, for example `stg_players`.

                **How to read it:** a model never writes the name of another table by hand. It writes one of these two:

                - **`{{ ref('stg_bets') }}`** means "the model with this name". From all the `ref()`s, dbt draws this map. It's called a **DAG**: a graph whose arrows go only one way, without circles.
                - **`{{ source('raw', 'bets') }}`** means a table that comes from outside. You describe these tables once, and then you can follow every number back to where it came from. This is called **lineage**.

                ## What you get for free

                - **Tests.** A test is a query that looks for bad rows. No rows means that it passes. Four of them are only a few lines of YAML: `unique` (no value twice), `not_null` (no empty values), `accepted_values` (only values from your list) and `relationships` (every key exists in the other table).
                - **Documentation.** Your descriptions become a website, with the whole map in it.
                - **Git.** Everything is a text file, so every change can be read by a colleague first.
                - **Seeds.** A small list that rarely changes, like country codes, can be a CSV file in the project. `dbt seed` loads it, and models use it with `ref()`.

                ## Three floors

                The rows in the picture are **layers**, and each one has its own job:

                | layer | what happens there |
                |---|---|
                | **staging** (`stg_`) | One model for each raw table. New names, right types, clean values. No joins, and no business logic |
                | **intermediate** (`int_`) | Steps in between, only if you need them. From here on, business logic is allowed: what counts as a win, how you calculate GGR |
                | **marts** | What people use: **facts** and **dimensions**, and reports |

                ## View, table or incremental?

                For every model, you choose how dbt saves it. This is called **materialization**. The same model three times:

                ```lesson
                saved
                ```

                **Try it:** let new bets come in and open the dashboard, before you run dbt. Then run dbt, and open the dashboard a few more times. Who reads how much?

                **How to read it:** a **view** is always fresh, but everybody who looks at it pays for it again. A **table** is quick to read, but only as new as the last run. An **incremental** model is a table that doesn't start from zero each time. You know this idea from Level 3, and also its price: it has to find out what's new. So a good start is: staging models are views, marts are tables, and only really big ones are incremental.

                ## The star

                Most marts have a shape that Ralph Kimball made famous, the **star schema**:

                - A **fact table** has one row for each event, with keys and with numbers that you can add up: `fct_bets`. First of all, you say what one row is. This is called the **grain**: "one row per bet".
                - **Dimension tables** describe who, what and where: `dim_players`, `dim_games`.
                - The fact table is in the middle, and the dimensions stand around it, like the points of a star.

                And when a player moves from Malta to Spain? Then you have a choice. You can overwrite the country, and the old bets move to Spain, too (**SCD type 1**). Or you keep one row for each version, with the dates from when to when it was true (**SCD type 2**, in dbt: **snapshots**).
            """),
            "quiz": [
                {"id": "q1", "q": "Model `fct_bets` uses `{{ ref('stg_bets') }}`. What does dbt learn from that?",
                 "options": ["That both models have the same columns, so it can compare them",
                             "That `stg_bets` must be built before `fct_bets`",
                             "That it should delete `stg_bets` as soon as `fct_bets` is ready",
                             "That `fct_bets` gets the tests of `stg_bets`"],
                 "answer": 1,
                 "explain": "ref() is how dbt builds the dependency graph: the right run order, plus lineage for free.",
                 "nudge": "What does a reference between two models tell you?"},
                {"id": "q2", "q": "Where should `CASE WHEN status = 'won' THEN payout ELSE 0 END AS winnings` (business logic) go?",
                 "options": ["In the source, so that the app shows the same number as the reports",
                             "In staging, next to the new names of the columns",
                             "In an intermediate or mart model",
                             "In every dashboard"],
                 "answer": 2,
                 "explain": "Staging only cleans and renames. Business logic lives once, in the layers above, so everyone gets the same answer.",
                 "nudge": "Staging cleans. Who decides what things mean?"},
                {"id": "q3", "q": "What is the **grain** of a fact table?",
                 "options": ["How exact its numbers are, for example two decimals for money",
                             "What one row represents, for example one row per bet",
                             "How many columns it has, and how many of them are keys",
                             "How often it's loaded, for example once an hour"],
                 "answer": 1,
                 "explain": "Declare the grain first. Every column and every join must respect it, or numbers multiply (fan-out).",
                 "nudge": "What does one row mean?"},
                {"id": "q4", "q": "A dbt `accepted_values` test on `status` fails. What does that mean?",
                 "options": ["The column `status` has empty values",
                             "Some rows have a status that isn't in the list",
                             "The list in the test has a value that no row uses anymore",
                             "dbt couldn't read the column, because it has another type now"],
                 "answer": 1,
                 "explain": "A test is a query that finds bad rows. If it finds any, the test fails, and you know before anyone reads a wrong number.",
                 "nudge": "What does a test look for?"},
                {"id": "q5", "q": "A player moves from Malta to Spain. Finance wants old bets to stay in Malta's numbers. Which approach?",
                 "options": ["Overwrite the country, because the player lives in Spain now (SCD type 1)",
                             "Keep both versions with valid-from and valid-to dates (SCD type 2)",
                             "Give the player a new account in Spain, and close the old one in Malta",
                             "Keep Malta for ever, because the player signed up there"],
                 "answer": 1,
                 "explain": "SCD type 2 keeps history: each bet can be joined to the version of the player that was true when the bet was placed.",
                 "nudge": "Do you need the old value later?"},
            ],
            "hints": [],
            "codex": {"title": "dbt and dimensional modeling", "text": md("""
                **dbt**: SQL models + `ref()` / `source()` → a DAG, run in order, with **tests**, **docs** and Git.

                Layers: **staging** (clean, one per source) → **intermediate** → **marts** (facts and dimensions). Materializations: **view**, **table**, **incremental**.

                **Star schema**: a **fact** table at a declared **grain**, surrounded by **dimensions**. History of dimensions: **SCD 1** (overwrite) or **SCD 2** (versions, dbt snapshots). **Seeds**: small CSV lookups.
            """)},
            "debrief": [("lena", "Let's install it. You'll be surprised how little it takes.")],
        },
        # ------------------------------------------------------------------ 5.2
        {
            "id": "5.2",
            "type": "field",
            "title": "Your first dbt project",
            "skill": "Modeling",
            "xp": 90,
            "coffee": 3,
            "story": [
                ("lena", "We'll start with staging: one clean model for each raw table. Boring? Yes. But everything else will be built on it."),
            ],
            "body": md("""
                dbt is a new tool, so this guide gives you almost every file and tells you what it does. dbt works on your warehouse, so `raw.bets`, `raw.players` and `raw.games` must be in it (Levels 3 and 4).

                ## Step 1. Install dbt

                In the VS Code terminal, with `(.venv)` at the start of the line:

                ```
                python -m pip install dbt-duckdb
                ```

                This is dbt, plus the part that talks to DuckDB. It downloads for a minute or two. Then check it:

                ```
                dbt --version
                ```

                *You should see* `installed: 1.` with more numbers after it, and `duckdb` in the list of plugins. dbt may also tell you that version 2 is available. Stay on version 1 here: this course is made for it, and the ideas are the same.

                ## Step 2. Create the project

                A dbt project is a folder with text files. At the end of this task, yours looks like this:

                ```
                dbt/
                ├── dbt_project.yml          the project's settings
                ├── profiles.yml             where the warehouse is
                └── models/
                    └── staging/
                        ├── _sources.yml     the raw tables that dbt reads
                        ├── stg_bets.sql     one model for each raw table
                        ├── stg_games.sql
                        └── stg_players.sql
                ```

                In VS Code, create the folder `dbt` in the project folder, next to `pipelines`. Then create the first file in it, `dbt/dbt_project.yml`:

                ```yaml
                name: playline
                version: "1.0.0"
                profile: playline

                model-paths: ["models"]
                seed-paths: ["seeds"]
                test-paths: ["tests"]

                models:
                  playline:
                    staging:
                      +materialized: view
                ```

                The last four lines mean: build everything in the folder `staging` as a **view**. A view is a saved query, so it always shows the newest data. The `+` says that this line is a setting, and not the name of a folder.

                **YAML is strict about spaces.** Every level is two spaces deeper than the one above it, and tabs aren't allowed. When dbt complains about a YAML file, look at the spaces first.

                The second file is `dbt/profiles.yml`:

                ```yaml
                playline:
                  target: dev
                  outputs:
                    dev:
                      type: duckdb
                      path: ../data/warehouse.duckdb
                      threads: 4
                ```

                `..` means "one folder up". dbt runs inside the `dbt` folder, and the warehouse is next to it, in `data`. `dev` is the name of this connection. Teams often have a second one for the real warehouse, and `target` says which one dbt uses. With `threads: 4`, dbt builds up to four models at the same time.

                ## Step 3. Tell dbt about the raw tables

                Create the folders `dbt/models` and `dbt/models/staging`, and then `dbt/models/staging/_sources.yml`:

                ```yaml
                version: 2

                sources:
                  - name: raw
                    schema: raw
                    tables:
                      - name: bets
                      - name: players
                      - name: games
                ```

                A **source** is a table that dbt reads, but doesn't build. From now on you write `{{ source('raw', 'bets') }}` instead of `raw.bets`. So dbt knows which model depends on which table.

                ## Step 4. Write the staging models

                A **model** is a file with one `SELECT`. The file's name becomes the name of the view or table. This is `dbt/models/staging/stg_bets.sql`:

                ```sql
                select
                    bet_id,
                    player_id,
                    game_id,
                    cast(stake as decimal(10, 2))  as stake,
                    cast(payout as decimal(10, 2)) as payout,
                    lower(status)                  as status,
                    placed_at,
                    settled_at,
                    updated_at
                from {{ source('raw', 'bets') }}
                ```

                **How to read it:** `cast(stake as decimal(10, 2))` makes sure that money is a number with two digits after the point. `lower(status)` writes the status in small letters, so `Won` and `won` are the same.

                There's no semicolon at the end. That's important: dbt puts your `SELECT` inside a bigger command.

                **Your turn.** Write the other two in the same way, in the same folder:

                | file | reads | columns |
                |---|---|---|
                | `stg_players.sql` | the source `players` | player_id, username, country, signup_channel, registered_at |
                | `stg_games.sql` | the source `games` | game_id, name, category, min_stake |

                Did you notice what's missing? The players' **email**. It's personal data and no report needs it, so it stays in `raw`.

                ## Step 5. Build

                Only one program at a time can write to the warehouse. So first type `.quit` in your DuckDB terminal, or disconnect DBeaver. Then, in the VS Code terminal, go into the `dbt` folder and build:

                ```
                cd dbt
                dbt build
                ```

                *You should see* these lines, among others:

                ```
                1 of 3 OK created sql view model main.stg_bets ............. [OK in 0.07s]
                2 of 3 OK created sql view model main.stg_games ............ [OK in 0.07s]
                3 of 3 OK created sql view model main.stg_players .......... [OK in 0.08s]
                Completed successfully
                Done. PASS=3 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=3
                ```

                **How to read it:** start with the last line. `ERROR=0` means that everything was built. If there's an error, the lines just above `Done` name the file and the problem. You can also [paste all of the text here](#error), and the game shows you the place in your model.

                ## Step 6. Look at your views

                Go back to the project folder and open the warehouse:

                ```
                cd ..
                duckdb -readonly data/warehouse.duckdb
                ```

                Then ask one of your new views something:

                ```sql
                SELECT category, count(*) AS games, min(min_stake) AS smallest_bet
                FROM stg_games
                GROUP BY category
                ORDER BY games DESC;
                ```

                *You should see* one row for each category. `stg_games` is only a saved query: every time you ask, it reads `raw.games`.

                ## Step 7. Run the checks

                Type `.quit`, then press **Run checks**.

                Did dbt show you an error? [Paste the text here](#error), and the game tells you what it means.
            """),
            "objectives": [
                "`dbt/dbt_project.yml` and `dbt/profiles.yml` exist, and dbt connects to `data/warehouse.duckdb`.",
                "Sources `raw.bets`, `raw.players` and `raw.games` are declared.",
                "Staging models `stg_bets`, `stg_players` and `stg_games` read their sources with `source()`.",
                "`dbt build` completes successfully.",
            ],
            "check": checks.first_project,
            "codex": {"title": "A dbt project", "text": md("""
                `dbt_project.yml` (settings and folder configs), `profiles.yml` (the connection), `models/` (one `.sql` file per model), sources in YAML. `dbt build` = run models, then test them, in DAG order.
            """)},
            "debrief": [("lena", "Look at that: three models, built in the right order, from one command. Now let's make dbt protect us.")],
        },
        # ------------------------------------------------------------------ 5.3
        {
            "id": "5.3",
            "type": "field",
            "title": "Tests that protect you",
            "skill": "Reliability",
            "xp": 90,
            "coffee": 3,
            "story": [
                ("jonas", "Hi again! QA here. I hear the data team has code now. Code without tests makes me nervous 😅"),
                ("lena", "Jonas is right. In dbt, a test is one line of YAML. Let's write the ones that would have saved us in the past."),
            ],
            "body": md("""
                A dbt **test** is a query that looks for bad rows. If it finds none, the test passes. For the most common rules you don't even write the query: a line of YAML is enough.

                ## Step 1. Your first three tests

                Create `dbt/models/staging/_models.yml`:

                ```yaml
                version: 2

                models:
                  - name: stg_bets
                    columns:
                      - name: bet_id
                        data_tests:
                          - unique
                          - not_null
                      - name: status
                        data_tests:
                          - accepted_values:
                              arguments:
                                values: ['won', 'lost', 'open', 'cancelled']
                ```

                **How to read it:** in the model `stg_bets`, no `bet_id` is there twice, and none is empty. And `status` is always one of these four words.

                ## Step 2. Every bet has a player

                In Postgres, a foreign key makes sure of that. A warehouse usually has no foreign keys, so a test does the job. It's called **relationships**. Add one more column under `status`, with the same number of spaces before `- name`:

                ```yaml
                      - name: player_id
                        data_tests:
                          - relationships:
                              arguments:
                                to: ref('stg_players')
                                field: player_id
                ```

                `ref('stg_players')` is how you point to another model in dbt.

                ## Step 3. Every player is there once

                **Your turn.** Add a second model to the same file: `stg_players`. Its `player_id` must be **unique**. The new part starts with `- name: stg_players`, with as many spaces before it as `- name: stg_bets` has.

                ## Step 4. A rule of your own

                Rules that only your business has need a query. That's a **singular test**: a file in the folder `dbt/tests` with a `SELECT` that finds the rows that break the rule. This one, for example, looks for settled bets without a settlement time:

                ```sql
                select bet_id, status
                from {{ ref('stg_bets') }}
                where status in ('won', 'lost') and settled_at is null
                ```

                **Your turn.** Create the folder `dbt/tests`, and in it `won_bets_pay_more.sql`. It looks for **won** bets with a `payout` that isn't bigger than their `stake`.

                ## Step 5. Run the tests

                In the VS Code terminal, from the project folder:

                ```
                cd dbt
                dbt build
                ```

                *You should see* your three views, and then six tests:

                ```
                5 of 9 PASS not_null_stg_bets_bet_id ....................... [PASS in 0.06s]
                7 of 9 PASS unique_stg_bets_bet_id ......................... [PASS in 0.07s]
                9 of 9 PASS won_bets_pay_more .............................. [PASS in 0.02s]
                Done. PASS=9 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=9
                ```

                dbt made the names from your YAML: the rule, the model and the column.

                ## Step 6. Break one on purpose

                Would you trust a smoke alarm that you've never heard? In `_models.yml`, change `'cancelled'` to `'canceled'` and save the file. Then run only the tests:

                ```
                dbt test
                ```

                *You should see,* near the end:

                ```
                [ERROR]: in test accepted_values_stg_bets_status__won__lost__open__canceled
                  Got 1 result, configured to fail if != 0
                  compiled code at target\\compiled\\playline\\models\\staging\\...
                Done. PASS=5 WARN=0 ERROR=1 SKIP=0 NO-OP=0 REUSED=0 TOTAL=6
                ```

                **How to read it:** `Got 1 result` means that the test found one status that isn't in your list. And `compiled code at` shows you the file with the query that dbt ran. When a test fails at work, run that query yourself, and you see the bad rows.

                Now change it back to `'cancelled'`, and run `dbt build` again. It must end with `ERROR=0`.

                ## Step 7. Run the checks

                Go back to the project folder with `cd ..`, then press **Run checks**.
            """),
            "objectives": [
                "**Steps 1–3:** `unique` and `not_null` on `stg_bets.bet_id`, `accepted_values` on `stg_bets.status`, `relationships` from `stg_bets.player_id` to `stg_players`, and `unique` on `stg_players.player_id`.",
                "**Step 4:** a singular test in `dbt/tests`.",
                "**Step 6:** you've seen a test fail, and the last `dbt build` passes again.",
            ],
            "check": checks.tests_added,
            "hints": [
                {"cost": 1, "text": "For step 4, turn the rule around. The rule is \"a won bet pays more than its stake\". So the bad rows are the won bets where `payout <= stake`."},
            ],
            "codex": {"title": "dbt tests", "text": md("""
                **Generic tests** (YAML): `unique`, `not_null`, `accepted_values`, `relationships`. **Singular tests**: a `.sql` file that returns the bad rows.

                A test passes when it finds **zero rows**. `dbt build` stops the models that depend on a failing model, so bad data doesn't spread.
            """)},
            "debrief": [("jonas", "Six tests, all green, in one command. I could hug you. I won't. But I could 🤗")],
        },
        # ------------------------------------------------------------------ 5.N
        MODEL_TASK,
        # ------------------------------------------------------------------ 5.4
        {
            "id": "5.4",
            "type": "field",
            "title": "A star schema",
            "skill": "Modeling",
            "xp": 110,
            "coffee": 4,
            "story": [
                ("priya", "Every analyst writes the same joins between bets, players and games, and everyone does it slightly differently 😩"),
                ("lena", "Then we build them once: a star schema. One fact table, two dimensions, clear grains. Priya will never write that join again."),
            ],
            "body": md("""
                You'll build the **marts**: the tables that people really use. One **fact** table has the bets, and two **dimensions** describe the players and the games.

                | model | grain | columns |
                |---|---|---|
                | `dim_players` | one row per player | player_id, username, country, signup_channel, registered_at |
                | `dim_games` | one row per game | game_id, name, category, min_stake |
                | `fct_bets` | one row per bet | bet_id, player_id, game_id, stake, payout, status, placed_at, settled_at, ggr |

                ## Step 1. Marts are tables

                Your staging models are views. Marts are read all day long, so they should be real **tables**: calculated once, and then fast. At the end of `dbt/dbt_project.yml`, add the last two lines, so that it ends like this:

                ```yaml
                models:
                  playline:
                    staging:
                      +materialized: view
                    marts:
                      +materialized: table
                ```

                ## Step 2. The two dimensions

                Create the folder `dbt/models/marts`, and in it `dim_players.sql`:

                ```sql
                select
                    player_id,
                    username,
                    country,
                    signup_channel,
                    registered_at
                from {{ ref('stg_players') }}
                ```

                `ref('stg_players')` means "the model with this name". Marts read only staging models, never the raw tables. So when you fix something in staging, every mart gets the fix.

                **Your turn:** write `dim_games.sql` in the same way.

                ## Step 3. The fact table

                **Your turn again:** write `fct_bets.sql`. It reads `stg_bets`, and its columns are in the table above. Two things to know:

                - Keep the **keys** `player_id` and `game_id`, but no names and no countries. Whoever needs those joins the dimensions. So this model has no join at all, and that keeps its grain safe: one row per bet.
                - `ggr` is a **measure**, a number that people add up. It's `stake - payout` for settled bets, and 0 for all the others. In SQL, "if … then … otherwise" is a `CASE`:

                ```sql
                case when status in ('won', 'lost') then stake - payout else 0 end as ggr
                ```

                ## Step 4. Test the keys

                Create `dbt/models/marts/_models.yml`. This is the first half:

                ```yaml
                version: 2

                models:
                  - name: dim_players
                    columns:
                      - name: player_id
                        data_tests:
                          - unique

                  - name: fct_bets
                    columns:
                      - name: bet_id
                        data_tests:
                          - unique
                      - name: player_id
                        data_tests:
                          - relationships:
                              arguments:
                                to: ref('dim_players')
                                field: player_id
                ```

                **Your turn:** add the model `dim_games` with a unique `game_id`, and a `relationships` test from the `game_id` of `fct_bets` to `dim_games`.

                ## Step 5. Build

                Close everything that has the warehouse open. Then, in the VS Code terminal, from the project folder:

                ```
                cd dbt
                dbt build
                ```

                *You should see* `OK created sql table model` for `main.dim_players`, `main.dim_games` and `main.fct_bets`, and `ERROR=0` at the end. Look at the order: first staging, then its tests, and only then the marts. You never told dbt this order. It found it in your `ref()`s.

                ## Step 6. Answer Priya's question

                ```
                cd ..
                duckdb -readonly data/warehouse.duckdb
                ```

                At the DuckDB prompt:

                ```sql
                SELECT p.country, g.category, round(sum(f.ggr), 2) AS ggr
                FROM fct_bets f
                JOIN dim_players p USING (player_id)
                JOIN dim_games g USING (game_id)
                GROUP BY ALL
                ORDER BY ggr DESC;
                ```

                *You should see* the revenue for each country and game category. `USING (player_id)` means that this column is the same in both tables. `GROUP BY ALL` groups by every column that isn't a sum or a count. Type `.quit` when you've seen enough.

                ## Step 7. See the map of your project

                dbt knows how everything is connected, and it can draw it:

                ```
                cd dbt
                dbt docs generate --static
                cd ..
                ```

                This makes one big web page, `dbt/target/static_index.html`. In VS Code, right-click it, choose **Reveal in File Explorer**, and open it with a double-click. Then click the round button in the bottom right corner.

                *You should see* your raw tables on the left, then the staging models, then the marts and your own test, with arrows between them. This picture is called the **lineage**. When somebody asks "what breaks if we change this table?", you follow the arrows.

                ## Step 8. Run the checks

                Press **Run checks**.
            """),
            "objectives": [
                "**Steps 1–3:** `dim_players`, `dim_games` and `fct_bets` are tables, built from staging models with `ref()`.",
                "**Step 3:** `fct_bets` has exactly one row per bet, and every bet's player is in `dim_players`.",
                "**Steps 4–5:** the tests on the marts' keys pass in `dbt build`.",
                "**Steps 6–7:** you've joined the star, and you've seen the lineage.",
            ],
            "check": checks.star_schema,
            "codex": {"title": "Building a star", "text": md("""
                **Dimensions** first (one row per entity), then the **fact** at its grain, holding **keys** and **measures**. Facts don't copy dimension attributes: people join them.

                Test every key: `unique` on dimensions, `relationships` from facts to dimensions.

                A dimension is wide on purpose: the category stands in `dim_games`, again for each game. If you split it into even smaller tables, the star becomes a **snowflake schema**. It stores less twice, and every report needs more joins. Most teams stay with the star.
            """)},
            "debrief": [("priya", "GGR by country and category without writing a single join myself. This is the dream 😭")],
        },
        # ------------------------------------------------------------------ 5.H
        HISTORY_TASK,
        # ------------------------------------------------------------------ 5.5
        {
            "id": "5.5",
            "type": "puzzle",
            "title": "Which layer, which materialization?",
            "skill": "Modeling",
            "xp": 50,
            "coffee": 2,
            "story": [
                ("lena", "New people are joining the team next month. Let's make sure our rules are clear enough to teach."),
            ],
            "body": "Click a card, then click where it belongs. Submit when every card is placed. Wrong cards go back to the pile.",
            "puzzle": [
                {"title": "Which layer?",
                 "categories": ["Source", "Staging", "Mart"],
                 "items": [
                     {"id": "a", "text": "raw.bets, exactly as the ingestion pipeline loaded it", "answer": "Source",
                      "explain": "Raw data is declared as a source. dbt never changes it."},
                     {"id": "b", "text": "Rename `plyr_cntry` to `country` and cast amounts to decimal", "answer": "Staging",
                      "explain": "Renaming and fixing types, one table at a time: staging."},
                     {"id": "c", "text": "`fct_bets`: one row per bet, with keys and GGR", "answer": "Mart",
                      "explain": "Facts and dimensions are marts, what people query."},
                     {"id": "d", "text": "Turn the country code \"MT\" into \"Malta\" with a seed", "answer": "Staging",
                      "explain": "Cleaning values so every model sees the same thing belongs in staging."},
                     {"id": "e", "text": "`dim_players`: one row per player, ready for analysts", "answer": "Mart",
                      "explain": "A dimension for people to join: a mart."},
                     {"id": "f", "text": "The SpinForge JSON feed loaded into raw.provider_rounds", "answer": "Source",
                      "explain": "Data arriving from outside is a source."},
                 ]},
                {"title": "Which materialization?",
                 "categories": ["view", "table", "incremental"],
                 "items": [
                     {"id": "g", "text": "A light staging model that renames columns", "answer": "view",
                      "explain": "Cheap to build, and nobody queries it directly."},
                     {"id": "h", "text": "`dim_games`: 40 rows, joined in every dashboard", "answer": "table",
                      "explain": "Small, read all the time: just build it fully on each run."},
                     {"id": "i", "text": "`fct_bets` at 2 billion rows, with a few million new or changed every hour", "answer": "incremental",
                      "explain": "Rebuilding 2 billion rows every hour is too slow and too expensive. Process only what changed."},
                     {"id": "j", "text": "`dim_players`: 250,000 rows, read by every analyst", "answer": "table",
                      "explain": "Read often, small enough to rebuild: a table."},
                 ]},
            ],
            "hints": [
                {"cost": 1, "text": "Staging changes the *form* of one source table. Marts answer the business's questions. Sources are never changed."},
            ],
            "codex": {"title": "Layers and materializations", "text": md("""
                **Source** (raw, untouched) → **staging** (clean, one per source, usually views) → **marts** (facts and dimensions, usually tables; very big facts **incremental**).

                In a lakehouse, people often call the same three layers **bronze**, **silver** and **gold**. The name for that is the **medallion architecture**. Bronze is the data as it came, silver is clean, and gold is ready for the business.
            """)},
            "debrief": [("lena", "Our rules are clear. Now let's see if our tests are as good as we think… Sam is typing.")],
        },
        # ------------------------------------------------------------------ 5.B
        {
            "id": "5.B",
            "type": "boss",
            "title": "Incident: Malta disappeared",
            "skill": "Reliability",
            "xp": 260,
            "coffee": 6,
            "story": [
                ("system", "Wednesday, 14:20 · #incidents"),
                ("sam", "Heads up: we shipped the new sign-up form today. It's much faster now 🚀"),
                ("daniel", "🔴 …and since then, new players have countries like 'MT' and 'DE'. My responsible-gaming report per country is wrong. Malta looks like it stopped growing."),
                ("lena", "A source changed without warning. Good news: we have tests now. Let's see if they catch it, fix the data in the right place, and make sure it doesn't happen silently again."),
            ],
            "body": md("""
                The app now writes **two-letter country codes** for new players. Nobody told the data team. This is exactly what tests and **data contracts** are for.

                **The plan**

                1. **An alarm.** A test on `country` catches the change before anyone uses the wrong numbers.
                2. **A fix in one place.** A **seed** is a small CSV file that dbt loads as a table. It will hold the codes and the names. You join it in **staging**, so every model above gets clean country names.
                3. **A promise.** A **data contract** is an agreement between the team that produces data and the teams that use it: the columns, their types and allowed values, who owns them, and what happens before something changes (for example, a warning two weeks before). You'll write one in dbt, where it's checked on every build.
                4. **A review**, as always.

                **Team trust: 3 points.** A failed check in step 2, or a wrong answer in the review, costs one point.
            """),
            "phases": [
                {"title": "Let the test catch it",
                 "text": ALARM_STEP,
                 "check": checks.incident_alarm, "costs_heart": False},
                {"title": "Fix it in staging",
                 "text": SEED_STEP,
                 "check": checks.incident_mapping, "costs_heart": True},
                {"title": "Write the contract into dbt",
                 "text": CONTRACT_STEP,
                 "check": checks.contract_enforced, "costs_heart": False},
                {"title": "Post-incident review", "quiz": True,
                 "text": "Daniel's report is right again. Time for the review."},
            ],
            "quiz": [
                {"id": "r1", "q": "Why was it good that the accepted_values test failed?",
                 "options": ["A test that fails now and then shows that dbt really runs all of the tests",
                             "It told us about the change before anyone used the wrong numbers",
                             "It deleted the bad rows, so the reports only got the good ones",
                             "It repaired the country codes, so nobody had to change the form"],
                 "answer": 1,
                 "explain": "Tests exist to fail at the right moment. A green test that misses a problem is worse than no test.",
                 "nudge": "What would have happened without it?"},
                {"id": "r2", "q": "Why fix the codes in staging, not in Daniel's report?",
                 "options": ["Staging runs before the reports, so it's always faster there",
                             "Fixed once in staging, every model and report above gets clean values",
                             "A report can't use `CASE`, so there's no other place for it",
                             "Daniel's report would then show another country than the app"],
                 "answer": 1,
                 "explain": "Clean data as close to the source as possible, once. Otherwise every report needs its own fix, and they'll disagree.",
                 "nudge": "How many reports use country?"},
                {"id": "r3", "q": "What would a data contract have changed?",
                 "options": ["Nothing: a contract is only a document, and nobody reads it",
                             "The app team would have asked before they changed it",
                             "dbt would have turned the codes into names by itself",
                             "The app team couldn't have changed anything without the password of the data team"],
                 "answer": 1,
                 "explain": "Contracts make the promise explicit, so changes are agreed, not discovered in production.",
                 "nudge": "Did Sam know anyone depended on that format?"},
            ],
            "hints": [
                {"cost": 1, "text": "The join in stg_players:\n\n```sql\nselect p.player_id, p.username,\n       coalesce(c.country, p.country) as country,\n       p.signup_channel, p.registered_at, p.updated_at\nfrom {{ source('raw', 'players') }} p\nleft join {{ ref('country_codes') }} c on c.code = p.country\n```\n\nNames don't match any code, so `coalesce` keeps them."},
            ],
            "codex": {"title": "Seeds and data contracts", "text": md("""
                **Seeds**: small CSV lookups in the dbt project, loaded with `dbt seed`/`dbt build`, joined with `ref()`.

                **Data contract**: the producer's promise about columns, types and allowed values, who owns them, and the process for changing them.

                **In dbt**: `contract: enforced: true` on a model, with a `data_type` for every column. dbt then refuses to build the model if a column is renamed, removed, added or changes type, before anything downstream sees it. Tests check the *values*; the contract checks the *shape*.
            """)},
            "debrief": [
                ("daniel", "Malta is back, and next time the test will tell us within the hour. Thank you."),
                ("sam", "And I've added the data team to our release reviews. Lesson learned 🙏"),
                ("lena", "Level 5 done 🎉 Our SQL is now software: models, tests, a star schema and a contract. Next: nobody runs anything by hand anymore. Airflow."),
            ],
            "reward_title": "Model Citizen",
        },
    ],
}
