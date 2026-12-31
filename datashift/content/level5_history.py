"""Task 5.H: the history of rows, a slowly changing dimension of type 2 with a dbt snapshot. It comes after the star schema (5.4),
because it shows what a star with the country of today does to old reports."""
from ..checks import level5 as checks
from ._md import md

HISTORY_TASK = {
    "id": "5.H",
    "added_later": True,
    "type": "field",
    "title": "Yesterday must not change",
    "skill": "Modeling",
    "xp": 130,
    "coffee": 4,
    "story": [
        ("maya", "I opened my tax report for October again today. Malta has another number than last month. October is over! Who touched it? 😟"),
        ("lena", "Nobody. Some players moved to another country, and `dim_players` only knows where people live **today**. So their old bets moved with them."),
        ("maya", "But a bet is taxed in the country where the player lived on that day."),
        ("lena", "Then the warehouse needs a memory: every version of a player, and when it was true. Let's build that."),
    ],
    "body": md("""
        `dim_players` has one row for each player. When a player moves, the new country replaces the old one, and the old one is gone. For a newsletter, that's right. For Maya's report, it's wrong.

        In this task you keep **every version** of a player, each with a start and an end. That's a **slowly changing dimension, type 2** (SCD 2), and a favourite topic in interviews.

        Here is one player who moves from Malta to Spain. Each dot is a bet:

        ```timeline
        axis 2026-01-01 2026-12-31
        bets 2026-01-24 2026-02-27 2026-04-02 2026-05-18 2026-06-29 2026-08-05 2026-09-12 2026-10-26 2026-11-20 2026-12-12
        view dim_players: only today
        Spain start now
        wrong All ten bets count for Spain, even the seven from the time in Malta.
        view With a history
        Malta start 2026-10-03
        Spain 2026-10-03 now
        note Seven bets count for Malta and three for Spain. That's what really happened.
        ```

        ## Step 1. Keep today's numbers

        First you need numbers that you can compare with later. In VS Code, create `sql/5.H_countries.sql`. It answers Maya's question: how much money did players stake in each country? Cancelled bets don't count, because the stake goes back.

        ```sql
        SELECT p.country, count(*) AS bets, sum(f.stake) AS staked
        FROM fct_bets f
        JOIN dim_players p USING (player_id)
        WHERE f.status <> 'cancelled'
        GROUP BY p.country
        ORDER BY staked DESC;
        ```

        In the VS Code terminal, in the project folder, open the warehouse:

        ```
        duckdb -readonly data/warehouse.duckdb
        ```

        At the DuckDB prompt, run the file:

        ```
        .read sql/5.H_countries.sql
        ```

        *You should see* one row for each country, with your own numbers:

        ```
        ┌─────────┬───────┬───────────────┐
        │ country │ bets  │    staked     │
        │ varchar │ int64 │ decimal(38,2) │
        ├─────────┼───────┼───────────────┤
        │ Malta   │ 29248 │     120056.52 │
        │ Estonia │ 16748 │      68591.29 │
        │ …       │     … │             … │
        └─────────┴───────┴───────────────┘
        ```

        **Write down the first row.** No new bets come in during this task, so these numbers should stay the same. Type `.quit`.

        ## Step 2. Switch the memory on

        dbt has a tool for this: a **snapshot**. On every run it looks at a table, compares each row with what it already knows, and saves a new version if something is different.

        For that, it must see **when** a player was changed. The app writes that time into `updated_at`, but your staging model doesn't have the column yet. In `dbt/models/staging/stg_players.sql`, add it after `registered_at`. Don't forget the comma between them.

        Then create the folder `dbt/snapshots`, and in it `players_history.yml`:

        ```yaml
        snapshots:
          - name: players_history
            relation: ref('stg_players')
            config:
              unique_key: player_id
              strategy: timestamp
              updated_at: updated_at
        ```

        **How to read it:** watch the model `stg_players` (`relation`). Rows with the same `player_id` are the same player (`unique_key`). And a player has changed if the time in `updated_at` is newer than last time (`strategy: timestamp`).

        A snapshot never forgets anything. So give it only what you need. `stg_players` has no email addresses, and that's good.

        Close everything that has the warehouse open. Then, in the VS Code terminal, in the project folder:

        ```
        cd dbt
        dbt build
        cd ..
        ```

        *You should see* a new kind of line among the others, and `ERROR=0` at the end:

        ```
        OK snapshotted main.players_history ..................... [OK 5000 in 0.21s]
        ```

        **How to read it:** `dbt build` runs snapshots, too, right after the model that they watch. It saved 5,000 rows: the first version of every player.

        ## Step 3. Some players move

        Now let the app work. In the same terminal:

        ```
        python -m datashift.tools.app_activity --moves
        python pipelines/ingest_dims.py
        cd dbt
        dbt build
        cd ..
        ```

        150 players change their country in the app. The second line copies all players to your warehouse, like in task 4.2, and `dbt build` updates the models and the history.

        *You should see* `150 players moved to another country`, and then `[OK 150 in …]` at the end of the snapshot's line: 150 new versions.

        Now open Maya's report again:

        ```
        duckdb -readonly data/warehouse.duckdb
        ```

        ```
        .read sql/5.H_countries.sql
        ```

        *You should see* other numbers than in step 1, but not one new bet has come in:

        ```
        ┌─────────┬───────┬───────────────┐
        │ country │ bets  │    staked     │
        │ varchar │ int64 │ decimal(38,2) │
        ├─────────┼───────┼───────────────┤
        │ Malta   │ 28668 │     117600.72 │
        │ Estonia │ 16695 │      68388.95 │
        │ …       │     … │             … │
        └─────────┴───────┴───────────────┘
        ```

        That's Maya's problem. And this is what the snapshot has kept. Stay at the DuckDB prompt:

        ```sql
        SELECT player_id, country, dbt_valid_from::date AS valid_from, dbt_valid_to::date AS valid_to
        FROM players_history
        WHERE player_id IN (SELECT player_id FROM players_history WHERE dbt_valid_to IS NOT NULL)
        ORDER BY player_id, dbt_valid_from
        LIMIT 4;
        ```

        *You should see* two versions for each of these players:

        ```
        ┌───────────┬─────────┬────────────┬────────────┐
        │ player_id │ country │ valid_from │  valid_to  │
        │   int32   │ varchar │    date    │    date    │
        ├───────────┼─────────┼────────────┼────────────┤
        │        34 │ Estonia │ 2025-04-17 │ 2026-11-30 │
        │        34 │ Ireland │ 2026-11-30 │ NULL       │
        │        99 │ Ireland │ 2025-11-01 │ 2026-11-30 │
        │        99 │ Finland │ 2026-11-30 │ NULL       │
        └───────────┴─────────┴────────────┴────────────┘
        ```

        **How to read it:** the first version ends at the moment when the second one starts. `NULL` means "until now". dbt made the columns with `dbt_` in their names. `::date` is a short way to write `CAST(… AS DATE)`: it keeps the day, and throws the time away. Type `.quit`.

        ## Step 4. A table that's easy to join

        There's a trap in these dates. dbt starts the first version of a player at the last change **before** your first snapshot. But most players placed bets before that day. Press the buttons, and watch the first dots:

        ```timeline
        axis 2026-01-01 2026-12-31
        bets 2026-01-24 2026-02-27 2026-04-02 2026-05-18 2026-06-29 2026-08-05 2026-09-12 2026-10-26 2026-11-20 2026-12-12
        view The dates from dbt
        Malta 2026-04-20 2026-10-03
        Spain 2026-10-03 now
        wrong Three bets belong to no version. A join would lose them, without any error.
        view The first version from the start
        Malta start 2026-10-03
        Spain 2026-10-03 now
        note Every bet belongs to exactly one version.
        ```

        So let the first version begin long ago. Nobody knows if the player lived somewhere else before that. It's an assumption, and a good one, but say it openly when somebody asks.

        In `dbt/models/marts`, create `dim_players_history.sql`:

        ```sql
        select
            player_id,
            username,
            country,
            case
                when row_number() over (partition by player_id order by dbt_valid_from) = 1
                    then timestamptz '2000-01-01'
                else dbt_valid_from
            end as valid_from,
            coalesce(dbt_valid_to, timestamptz '9999-12-31') as valid_to,
            dbt_valid_to is null as is_current
        from {{ ref('players_history') }}
        ```

        **How to read it:**

        - `row_number()` counts the versions of each player, from the oldest one. Number 1 gets the early start.
        - `coalesce` puts a day far in the future where dbt has `NULL`. A comparison with `NULL` is never true, so a join would lose the version of today.
        - `timestamptz '2000-01-01'` is a fixed moment, written into the query. The type stands in front of the text.
        - `dbt_valid_to is null as is_current` saves the answer to a question, true or false. It's true for the version of today.

        ## Step 5. Your turn: the report with a memory

        In the same folder, create `mart_country_month.sql`. It has one row for each month and country:

        | Column | What it is |
        |---|---|
        | month | the first day of the month when the bet was placed (the line is below) |
        | country | where the player lived **when they placed the bet** |
        | bets | the number of bets |
        | staked | the sum of `stake` |

        This is the line for the month, in UTC like all our reports:

        ```sql
        cast(date_trunc('month', f.placed_at at time zone 'UTC') as date) as month
        ```

        1. Start from `{{ ref('fct_bets') }} f`, and join `{{ ref('dim_players_history') }} p`.
        2. The join needs three conditions: it's the same player, the bet was placed **at or after** `valid_from`, and it was placed **before** `valid_to`. The start belongs to a version, and the end doesn't. So a bet can never belong to two versions.
        3. Leave out cancelled bets, and group by the month and the country.

        A join with dates can lose rows or double them. So let a test watch it. Create `dbt/tests/country_months_match.sql`:

        ```sql
        -- The report must have every bet exactly once.
        select m.bets as report, f.bets as fact
        from (select sum(bets) as bets from {{ ref('mart_country_month') }}) m
        cross join (
            select count(*) as bets from {{ ref('fct_bets') }}
            where status <> 'cancelled'
        ) f
        where m.bets is distinct from f.bets
        ```

        **How to read it:** each of the two queries in brackets gives one row with one number. `cross join` puts every row of one table next to every row of the other one, so here you get one row with both numbers. The `where` keeps it only if they're different, and then the test fails.

        ## Step 6. Build, and compare

        In the VS Code terminal, in the project folder:

        ```
        cd dbt
        dbt build
        cd ..
        ```

        *You should see* these lines among the others, and `ERROR=0` at the end:

        ```
        OK created sql table model main.dim_players_history ..... [OK 5150 in 0.05s]
        OK created sql table model main.mart_country_month ...... [OK 200 in 0.06s]
        PASS country_months_match ............................... [PASS in 0.02s]
        ```

        *`FAIL 1 country_months_match`?* Then your join loses bets or counts them twice. Look at its three conditions again.

        And now the moment of truth. Open the warehouse with `duckdb -readonly data/warehouse.duckdb`, and add up all months:

        ```sql
        SELECT country, sum(bets) AS bets, sum(staked) AS staked
        FROM mart_country_month
        GROUP BY country
        ORDER BY staked DESC;
        ```

        *You should see* exactly the numbers from step 1. 150 players have moved, and not one old bet has changed its country. Type `.quit`.

        ## Step 7. One question, then the checks

        From now on, every `dbt build` keeps the history up to date.

        Did dbt show you an error? [Paste the text here](#error), and the game tells you what it means.
    """),
    "objectives": [
        "**Step 2:** the snapshot `players_history` follows every player.",
        "**Step 3:** players have moved after the first snapshot, and the history has both versions.",
        "**Step 4:** in `dim_players_history`, every bet finds exactly one version of its player.",
        "**Step 5:** `mart_country_month` uses the country of the time of the bet, and a test guards it.",
        "**Step 6:** the last `dbt build` passes, and the old numbers are back.",
    ],
    "check": checks.history_kept,
    "questions": [
        {"id": "start", "q": "You switched the snapshot on today. What does it know about players who moved last year?",
         "options": ["Everything: dbt reads it from the app's database, where the old countries still are",
                     "Nothing: a history begins with the first snapshot",
                     "Only the last move of each player, because `updated_at` still has its date",
                     "Everything, if you run it often enough"],
         "answer": 1,
         "explain": "The app replaced the old values, so nobody has them anymore. Teams often switch snapshots on before anyone needs them.",
         "nudge": "Where could dbt find a country that the app has already replaced?"},
        {"id": "twice", "q": "A player moves twice between two runs of the snapshot: Malta → Spain → Ireland. What does the history show?",
         "options": ["All three countries",
                     "Malta, then Ireland. It never saw Spain",
                     "Only Malta",
                     "An error, because there are two changes for the same player"],
         "answer": 1,
         "explain": "A snapshot is a photo, not a film. If you need every single change, read the change log of the database (CDC), like in task 1.4.",
         "nudge": "What did the table look like at the two moments when dbt looked at it?"},
        {"id": "which", "q": "Which of these questions needs `dim_players`, the table **without** a history?",
         "options": ["How much tax do we have to pay in each country for October?",
                     "In which language do we write to our players tomorrow?",
                     "How many bets came from players in Estonia last year?",
                     "Did players stake more in the months after they moved?"],
         "answer": 1,
         "explain": "It's about today, so the country of today is right. Overwriting (type 1) isn't wrong. It answers another question.",
         "nudge": "Which question is about now, and not about a time in the past?"},
    ],
    "hints": [
        {"cost": 1, "text": "The end of the model in step 5:\n\n```sql\nfrom {{ ref('fct_bets') }} f\njoin {{ ref('dim_players_history') }} p\n    on p.player_id = f.player_id\n    and f.placed_at >= p.valid_from\n    and f.placed_at < p.valid_to\nwhere f.status <> 'cancelled'\ngroup by 1, 2\n```"},
    ],
    "codex": {"title": "History with snapshots (SCD type 2)", "text": md("""
        **Type 1** overwrites: one row for each player, with the values of today. **Type 2** keeps every version, with `valid_from` and `valid_to`.

        A dbt **snapshot** builds the versions for you. It only knows what it has seen: it starts today, and it can miss a change between two runs.

        Join a fact with the version of its time: the same key, `placed_at >= valid_from` and `placed_at < valid_to`. Let the first version start early, close the open end with a date far in the future, and **test the total**: such joins lose rows or double them without an error.
    """)},
    "debrief": [
        ("maya", "October is October again. And it will still be October next year. Thank you! 🙏"),
        ("lena", "\"How would you keep the history of a customer's address?\" I ask that in every interview. You've just built the answer."),
    ],
}
