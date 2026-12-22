from ..checks import level5 as checks
from ._md import md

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
    ```

    Your columns and types may be a little different: list exactly the columns your `stg_players.sql` selects. Run `dbt build` in the `dbt` folder. If a type is wrong, dbt stops and prints a table: `definition_type` is the type your SQL really makes. Copy it into the YAML and build again.

    **See it work:** in `stg_players.sql`, rename `country` to `country_name` and run `dbt build`. dbt refuses, and nothing downstream gets the wrong column. Undo it, and build again until everything passes.
""")


LEVEL = {
    "id": 5,
    "name": "Data Modeling with dbt",
    "topic": "dbt, staging and marts, tests, star schemas, seeds, data contracts",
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

                **dbt** (data build tool) runs your SQL `SELECT` statements inside the warehouse and saves the results as tables or views. Each `.sql` file is a **model**. dbt adds what plain SQL scripts are missing:

                - **`{{ ref('model') }}`**: a model refers to another model by name. From these references, dbt builds the **DAG** (the dependency graph) and runs everything in the right order.
                - **`{{ source('raw', 'bets') }}`**: raw tables are declared once as **sources**, so you can see where data comes from (lineage).
                - **Tests**: `unique`, `not_null`, `accepted_values` and `relationships` are one line of YAML each. A test is a query that finds bad rows. No rows means it passes.
                - **Documentation**: descriptions in YAML become a website with the whole DAG.
                - **Version control**: it's all text files, so it lives in Git, with code review.

                ## Layers

                - **Staging** (`stg_`): one model per source table. Rename columns, fix types, clean values. No joins, no business logic. Usually **views**.
                - **Intermediate** (`int_`): optional steps between staging and marts.
                - **Marts**: what people use. **Fact** and **dimension** tables, usually **tables**.

                ## Materializations

                - **view**: only the query is saved, and it runs every time someone reads it. Cheap to build, slower to read.
                - **table**: the result is saved. Fast to read, rebuilt on every run.
                - **incremental**: only new or changed rows are processed (Level 3 ideas, inside dbt).

                ## The star schema

                Ralph Kimball's **dimensional modeling** is still how most marts are designed:

                - A **fact table** has one row per event, at a declared **grain** ("one row per bet"), with keys and numbers you can sum: `fct_bets`.
                - **Dimension tables** describe the who, what and where: `dim_players`, `dim_games`. Analysts join facts to dimensions and group by their columns.
                - The fact table sits in the middle, with the dimensions around it, like a star.

                When a dimension's values change (a player moves to another country), you choose: overwrite it (**SCD type 1**), or keep history with one row per version and valid-from and valid-to dates (**SCD type 2**, dbt **snapshots**).

                ## Seeds

                Small, static lookup tables (country codes, currency names) can live in the project as CSV files, called **seeds**. `dbt seed` loads them, and models join them with `ref()`.
            """),
            "quiz": [
                {"id": "q1", "q": "Model `fct_bets` uses `{{ ref('stg_bets') }}`. What does dbt learn from that?",
                 "options": ["Nothing, it's just a comment", "That stg_bets must be built before fct_bets, and where fct_bets' data comes from", "To delete stg_bets", "To copy stg_bets into a file"],
                 "answer": 1,
                 "explain": "ref() is how dbt builds the dependency graph: the right run order, plus lineage for free.",
                 "nudge": "What does a reference between two models tell you?"},
                {"id": "q2", "q": "Where should `CASE WHEN status = 'won' THEN payout ELSE 0 END AS winnings` (business logic) go?",
                 "options": ["In the source", "In staging", "In an intermediate or mart model", "In every dashboard"],
                 "answer": 2,
                 "explain": "Staging only cleans and renames. Business logic lives once, in the layers above, so everyone gets the same answer.",
                 "nudge": "Staging cleans. Who decides what things mean?"},
                {"id": "q3", "q": "What is the **grain** of a fact table?",
                 "options": ["Its file size", "What one row represents, for example one row per bet", "The number of columns", "How often it's loaded"],
                 "answer": 1,
                 "explain": "Declare the grain first. Every column and every join must respect it, or numbers multiply (fan-out).",
                 "nudge": "What does one row mean?"},
                {"id": "q4", "q": "A dbt `accepted_values` test on `status` fails. What does that mean?",
                 "options": ["dbt is broken", "Some rows have a status that isn't in the allowed list", "The column is empty", "The table is too big"],
                 "answer": 1,
                 "explain": "A test is a query that finds bad rows. If it finds any, the test fails, and you know before anyone reads a wrong number.",
                 "nudge": "What does a test look for?"},
                {"id": "q5", "q": "A player moves from Malta to Spain. Finance wants old bets to stay in Malta's numbers. Which approach?",
                 "options": ["Overwrite the country (SCD type 1)", "Keep both versions with valid-from and valid-to dates (SCD type 2)", "Delete the player", "Ignore the change"],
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
                dbt is a new tool, so here's every file. Your warehouse needs `raw.bets`, `raw.players` and `raw.games` (Levels 3 and 4).

                ## Step 1. Install dbt

                In the VS Code terminal, with the project's Python active (`(.venv)` at the start of the line):

                ```
                python -m pip install dbt-duckdb
                ```

                *You should see:* `dbt --version` prints a version, with `duckdb` listed under plugins.

                ## Step 2. Create the project files

                Create a folder `dbt` in the project folder, and in it these two files.

                `dbt/dbt_project.yml`, the project's settings:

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
                    marts:
                      +materialized: table
                ```

                `dbt/profiles.yml`, where the warehouse is. dbt runs from the `dbt` folder, so the path starts with `../`:

                ```yaml
                playline:
                  target: dev
                  outputs:
                    dev:
                      type: duckdb
                      path: ../data/warehouse.duckdb
                      threads: 4
                ```

                ## Step 3. Declare the sources

                `dbt/models/staging/_sources.yml`:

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

                ## Step 4. Write the staging models

                `dbt/models/staging/stg_bets.sql`:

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

                Write `stg_players.sql` and `stg_games.sql` the same way: select the columns you need from `{{ source('raw', 'players') }}` and `{{ source('raw', 'games') }}`, with clean names and types.

                ## Step 5. Build

                Close DBeaver's connection to the warehouse first (one writer at a time). Then, in the same VS Code terminal as step 1, starting in the project folder:

                ```
                cd dbt
                dbt build
                ```

                *You should see:* green `OK created sql view model main.stg_bets` lines, and `Completed successfully` at the end. Then run `cd ..` to go back to the project folder.
            """),
            "objectives": [
                "`dbt/dbt_project.yml` and `dbt/profiles.yml` exist, and dbt connects to `data/warehouse.duckdb`.",
                "Sources `raw.bets`, `raw.players` and `raw.games` are declared.",
                "Staging models `stg_bets`, `stg_players` and `stg_games` read their sources with `source()`.",
                "`dbt build` completes successfully.",
            ],
            "check": checks.first_project,
            "hints": [
                {"cost": 1, "text": "**`pip install` fails with *Windows Long Path support* or *No such file or directory* on a very long path**: one of dbt's packages has deep folders, and Windows limits paths to 260 characters. Either move the project to a short path (like `C:\\dev\\data-shift`), or enable long paths once, in PowerShell **as administrator**: `New-ItemProperty -Path \"HKLM:\\SYSTEM\\CurrentControlSet\\Control\\FileSystem\" -Name LongPathsEnabled -Value 1 -PropertyType DWORD -Force`, then restart the terminal and install again."},
                {"cost": 1, "text": "**`Could not find profile named 'playline'`**: run dbt from inside the `dbt` folder (`cd dbt`), where `profiles.yml` is. Or add `--profiles-dir .`."},
                {"cost": 1, "text": "**`IO Error: Could not set lock on file`**: another program has the warehouse open (DBeaver, a DuckDB shell, or the game's checks running at that moment). Close it and run `dbt build` again."},
                {"cost": 1, "text": "**`Catalog Error: Table with name bets does not exist`**: the source points to the wrong schema. Check `schema: raw` in `_sources.yml`, and that your Level 3 pipeline created `raw.bets`."},
            ],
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
                Add tests to your staging models, in `dbt/models/staging/_models.yml`. The generic tests look like this:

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

                (With dbt older than 1.10, write `values:` directly under `accepted_values:`, without `arguments:`.)

                ## Your tests

                1. `stg_bets.bet_id`: **unique** and **not_null**.
                2. `stg_bets.status`: **accepted_values** (the four statuses).
                3. `stg_bets.player_id`: **relationships** to `stg_players.player_id` (every bet's player exists).
                4. `stg_players.player_id`: **unique**.
                5. A **singular test**: a file `dbt/tests/won_bets_pay_more.sql` with a query that returns the rows that break a rule. For example, won bets whose payout isn't bigger than their stake. If it returns no rows, the test passes.

                Then run `dbt build` (or `dbt test`). Every test should pass.

                **Try breaking one on purpose:** change `'cancelled'` to `'canceled'` in the YAML, run `dbt test`, and read the failure. Then fix it back.
            """),
            "objectives": [
                "Generic tests: unique and not_null on `stg_bets.bet_id`, accepted_values on `stg_bets.status`, relationships from `stg_bets.player_id` to `stg_players`, unique on `stg_players.player_id`.",
                "A singular test in `dbt/tests/`.",
                "The last `dbt build` (or `dbt test`) passes.",
            ],
            "check": checks.tests_added,
            "hints": [
                {"cost": 1, "text": "A relationships test:\n\n```yaml\n      - name: player_id\n        data_tests:\n          - relationships:\n              arguments:\n                to: ref('stg_players')\n                field: player_id\n```"},
                {"cost": 1, "text": "A singular test is just a SELECT:\n\n```sql\nselect *\nfrom {{ ref('stg_bets') }}\nwhere status = 'won' and payout <= stake\n```"},
            ],
            "codex": {"title": "dbt tests", "text": md("""
                **Generic tests** (YAML): `unique`, `not_null`, `accepted_values`, `relationships`. **Singular tests**: a `.sql` file that returns the bad rows.

                A test passes when it finds **zero rows**. `dbt build` stops the models that depend on a failing model, so bad data doesn't spread.
            """)},
            "debrief": [("jonas", "Six tests, all green, in one command. I could hug you. I won't. But I could 🤗")],
        },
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
                Build the marts in `dbt/models/marts/`. They're **tables** (see `dbt_project.yml`), and they read only staging models, with `ref()`.

                | model | grain | columns |
                |---|---|---|
                | `dim_players` | one row per player | player_id, username, country, signup_channel, registered_at |
                | `dim_games` | one row per game | game_id, name, category, min_stake |
                | `fct_bets` | one row per bet | bet_id, player_id, game_id, stake, payout, status, placed_at, settled_at, plus a measure of your choice such as `ggr` (stake − payout for settled bets, else 0) |

                ## Plan

                1. Write the two dimensions first: simple selects from their staging models.
                2. Write `fct_bets` from `stg_bets`. Keep the keys (`player_id`, `game_id`) so people can join the dimensions. Don't copy player or game columns into the fact.
                3. Add tests: `unique` on each primary key, and `relationships` from `fct_bets` to both dimensions.
                4. `dbt build`, then try a query on the star:

                ```sql
                select p.country, g.category, round(sum(f.ggr), 2) as ggr
                from fct_bets f
                join dim_players p using (player_id)
                join dim_games g using (game_id)
                group by all
                order by ggr desc;
                ```

                *You should see:* GGR per country and category, from three clean tables.
            """),
            "objectives": [
                "`dim_players`, `dim_games` and `fct_bets` are built as tables, from staging models via `ref()`.",
                "`fct_bets` has exactly one row per bet, and every bet's player is in `dim_players`.",
                "Tests on the marts' keys pass in `dbt build`.",
            ],
            "check": checks.star_schema,
            "hints": [
                {"cost": 1, "text": "**fct_bets has more rows than raw.bets**: a join to a dimension multiplied rows. The fact doesn't need joins at all: keep the keys, and let people join the dimensions when they query."},
                {"cost": 1, "text": "**Marts are views**: check that the folder is called `marts` and that `dbt_project.yml` has `marts: +materialized: table` under `models: playline:`."},
            ],
            "codex": {"title": "Building a star", "text": md("""
                **Dimensions** first (one row per entity), then the **fact** at its grain, holding **keys** and **measures**. Facts don't copy dimension attributes: people join them.

                Test every key: `unique` on dimensions, `relationships` from facts to dimensions.
            """)},
            "debrief": [("priya", "GGR by country and category without writing a single join myself. This is the dream 😭")],
        },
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

                **The fix, the dbt way:** a **seed** with the codes, joined in **staging**. Then every model above sees clean country names, and the test turns green again.

                `dbt/seeds/country_codes.csv`:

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

                **A data contract** is an agreement between the team that produces data and the teams that use it: the columns, their types and allowed values, who owns them, and what happens when something must change (for example, a warning two weeks before). In step 3 you'll write one for `stg_players`, in dbt, where it's checked on every build.

                **Team trust: 3 points.** A failed check in step 2, or a wrong answer in the review, costs one point.
            """),
            "phases": [
                {"title": "Let the test catch it",
                 "text": "Make sure `stg_players.country` has an **accepted_values** test with the 8 country names. Then reproduce the change: run `python -m datashift.tools.app_activity --country-codes`, reload players into the warehouse (`python pipelines/ingest_dims.py`), and run `dbt build` in the `dbt` folder. The country test must **fail**. That's your alarm working.",
                 "check": checks.incident_alarm, "costs_heart": False},
                {"title": "Fix it in staging",
                 "text": "Add the seed `dbt/seeds/country_codes.csv`, and join it in `stg_players` with `{{ ref('country_codes') }}`, so codes become names and names stay names. Run `dbt build`: everything must pass.",
                 "check": checks.incident_mapping, "costs_heart": True},
                {"title": "Write the contract into dbt",
                 "text": CONTRACT_STEP,
                 "check": checks.contract_enforced, "costs_heart": False},
                {"title": "Post-incident review", "quiz": True,
                 "text": "Daniel's report is right again. Time for the review."},
            ],
            "quiz": [
                {"id": "r1", "q": "Why was it good that the accepted_values test failed?",
                 "options": ["Failing tests are always good", "It turned a silent source change into a loud alarm, before anyone used the wrong numbers", "It deleted the bad rows", "It fixed the form"],
                 "answer": 1,
                 "explain": "Tests exist to fail at the right moment. A green test that misses a problem is worse than no test.",
                 "nudge": "What would have happened without it?"},
                {"id": "r2", "q": "Why fix the codes in staging, not in Daniel's report?",
                 "options": ["Staging runs faster", "Fixed once in staging, every model and report above gets clean values", "Reports can't use CASE", "Seeds only work in staging"],
                 "answer": 1,
                 "explain": "Clean data as close to the source as possible, once. Otherwise every report needs its own fix, and they'll disagree.",
                 "nudge": "How many reports use country?"},
                {"id": "r3", "q": "What would a data contract have changed?",
                 "options": ["Nothing", "The app team would have known country is promised to be a full name, and would have warned (or asked) before changing it", "It would encrypt the data", "It would make dbt faster"],
                 "answer": 1,
                 "explain": "Contracts make the promise explicit, so changes are agreed, not discovered in production.",
                 "nudge": "Did Sam know anyone depended on that format?"},
            ],
            "hints": [
                {"cost": 1, "text": "The join in stg_players:\n\n```sql\nselect p.player_id, p.username,\n       coalesce(c.country, p.country) as country,\n       p.signup_channel, p.registered_at\nfrom {{ source('raw', 'players') }} p\nleft join {{ ref('country_codes') }} c on c.code = p.country\n```\n\nNames don't match any code, so `coalesce` keeps them."},
                {"cost": 1, "text": "The seed isn't in the warehouse? `dbt build` loads seeds too, but only if the file is in `dbt/seeds/` and `seed-paths: [\"seeds\"]` is in dbt_project.yml."},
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
