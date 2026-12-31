"""Level 1, the SQL warm-up (1.S1 to 1.S3): from the first SELECT to a LEFT JOIN, before the broken report in 1.7.

The player runs every query in DBeaver, on their own data. Most answers are numbers they type into the game, and the
game works out the right answer from the same database. The last two tasks also save a query in sql/.

`added_later`: these tasks were added after the first players finished Level 1. They don't lock anyone who is already past them.
"""
from ..checks import level1 as checks
from ._md import md

WARMUP = [
    # ------------------------------------------------------------------ 1.S1
    {
        "id": "1.S1",
        "added_later": True,
        "type": "sql",
        "title": "Ask your database",
        "skill": "SQL",
        "xp": 40,
        "coffee": 2,
        "story": [
            ("lena", "Maya already has a question for you, and more are coming. Everyone here wants numbers, and the numbers are in your database."),
            ("lena", "So first, learn to ask the database yourself. The language is **SQL**. You'll use it every single day in this job, so we start from zero and go slowly."),
        ],
        "body": md("""
            A SQL **query** describes *what* you want to see. Postgres works out *how* to find it.

            Run every example below yourself, in DBeaver. Reading SQL feels easy; writing it is where you learn. Queries that start with `SELECT` only read data, so you can't break anything.

            ## Step 1. Open an SQL editor

            **Where:** in DBeaver. Click your `playline` connection in the list on the left, then use the menu **SQL Editor → New SQL script**. An empty page opens. You write queries there.

            - **To run a query:** click anywhere inside it and press **Ctrl+Enter**. The result appears below.
            - Put a `;` at the end of each query, and an empty line **between** queries, not inside one. DBeaver can read an empty line as the end of the query.

            ## Step 2. Look at a table

            **Why:** before you ask anything about a table, look at a few rows of it.

            ```sql
            SELECT * FROM games LIMIT 5;
            ```

            *You should see:* five rows, with the columns `game_id`, `name`, `category` and `min_stake`.

            **How to read it:** `SELECT *` means "show every column". `FROM games` is the table. `LIMIT 5` means "stop after five rows". Without a `LIMIT`, DBeaver shows only the first 200 rows of a big table, so never count rows by looking at them.

            You usually don't need every column. Name the ones you want:

            ```sql
            SELECT name, min_stake FROM games LIMIT 5;
            ```

            ## Step 3. Keep only some rows: WHERE

            ```sql watch
            SELECT username, country
            FROM players
            WHERE country = 'Finland'
            LIMIT 5;
            ```

            *You should see:* five players, all from Finland.

            **What does the database do with it?** Press the yellow button **Watch it run** on the example. It plays the query step by step, and you see which rows `WHERE` throws out. Look at the order: the database starts with `FROM`, and `SELECT` comes near the end. The film plays on a few small tables, so its rows are not the ones that you see in DBeaver.

            Text goes in **single quotes**. With double quotes, Postgres looks for a *column* with that name and answers `column "Finland" does not exist`. Capital letters count too: `'finland'` finds nobody.

            | you write | it means |
            |---|---|
            | `stake = 10` | exactly 10 |
            | `stake <> 10` | anything except 10 |
            | `stake > 10` | more than 10 |
            | `stake >= 10` | 10 or more |
            | `status = 'won' AND stake > 10` | both must be true |
            | `status = 'won' OR status = 'lost'` | at least one must be true |
            | `status IN ('won', 'lost')` | the same as the line above, but shorter |

            ## Step 4. Count rows

            **Why:** "how many?" is the question you'll hear most.

            ```sql
            SELECT count(*) FROM players WHERE country = 'Finland';
            ```

            *You should see:* one row with one number. `count(*)` counts the rows that are left **after** the `WHERE`.

            ## Step 5. Sort: ORDER BY

            ```sql watch
            SELECT name, min_stake
            FROM games
            ORDER BY min_stake DESC
            LIMIT 3;
            ```

            *You should see:* the three games with the highest minimum stake. `DESC` means biggest first. Without it, the smallest comes first.

            ## Step 6. Empty values: NULL

            An open bet has no result yet, so its `settled_at` is empty. An empty value is called **NULL**. It means "unknown", so nothing is ever *equal* to it, and `=` doesn't work. Use `IS NULL` or `IS NOT NULL`:

            ```sql watch
            SELECT bet_id, status, settled_at
            FROM bets
            WHERE settled_at IS NOT NULL
            LIMIT 5;
            ```

            *You should see:* five bets that all have a date in `settled_at`.

            ## Step 7. Your turn

            For each question below, write a query in DBeaver, run it, and type the number you get. The game knows the right answer because it asks your database the same thing. Then press **Run checks**.
        """),
        "objectives": [
            "**Steps 1–6:** you've run the examples in DBeaver.",
            "**Step 7:** you've answered every question with your own queries.",
        ],
        "check": checks.warmup_ready,
        "questions": [
            {"id": "sweden", "kind": "number", "q": "How many players are from **Sweden**?", "unit": "players",
             "answer_fn": checks.players_from_sweden,
             "explain": "`SELECT count(*) FROM players WHERE country = 'Sweden';`",
             "nudge": "Look at step 4. Change the country, and check the quotes and the capital letter."},
            {"id": "stake20", "kind": "number", "q": "How many bets have a stake of **20 or more**?", "unit": "bets",
             "answer_fn": checks.bets_of_20_or_more,
             "explain": "`SELECT count(*) FROM bets WHERE stake >= 20;` \"20 or more\" includes 20 itself, so it's `>=`, not `>`. Numbers need no quotes.",
             "nudge": "\"20 or more\" includes exactly 20. Which sign in the table of step 3 does that?"},
            {"id": "bigwins", "kind": "number", "q": "How many bets are **won** and paid out **more than 50**?", "unit": "bets",
             "answer_fn": checks.wins_over_50,
             "explain": "`SELECT count(*) FROM bets WHERE status = 'won' AND payout > 50;` With `AND`, a row must pass both conditions.",
             "nudge": "You need two conditions on `bets`, one on `status` and one on `payout`. Both must be true."},
            {"id": "maxstake", "kind": "number", "q": "What's the **biggest stake** anyone has bet?", "unit": "euros",
             "answer_fn": checks.biggest_stake,
             "explain": "`SELECT stake FROM bets ORDER BY stake DESC LIMIT 1;` In the next task you'll meet a shorter way: `max(stake)`.",
             "nudge": "Sort the bets by `stake`, biggest first, and look at the first row. Type the cents too."},
            {"id": "nosettled", "kind": "number", "q": "How many bets have **no** `settled_at`?", "unit": "bets",
             "answer_fn": checks.bets_not_settled,
             "explain": "`SELECT count(*) FROM bets WHERE settled_at IS NULL;` These are your open bets.",
             "nudge": "Did you get 0? Then you probably wrote `= NULL`. Look at step 6."},
            {"id": "equalsnull", "q": "A colleague writes `WHERE settled_at = NULL`. What comes back?",
             "options": ["All the open bets, because they have no `settled_at`",
                         "An error message, because `NULL` isn't a value",
                         "No rows at all, and no error",
                         "Every bet, because the condition is ignored"],
             "answer": 2,
             "explain": "NULL means \"unknown\". Is an unknown value equal to another unknown value? Nobody knows, so the answer is never *true*, and `WHERE` keeps only the rows where it's true. No error makes this bug easy to miss.",
             "nudge": "Try it in DBeaver: `SELECT * FROM bets WHERE settled_at = NULL LIMIT 5;`"},
        ],
        "hints": [],
        "codex": {"title": "SELECT, WHERE, ORDER BY, NULL", "text": md("""
            ```sql
            SELECT bet_id, stake   -- which columns
            FROM bets              -- which table
            WHERE status = 'won'   -- which rows
            ORDER BY stake DESC    -- in which order
            LIMIT 10;              -- how many
            ```

            Text goes in **single quotes**. Double quotes are for column names.

            **NULL** means "unknown". Test it with `IS NULL` or `IS NOT NULL`, never with `=`.
        """)},
        "debrief": [("lena", "See? You ask, it answers. Most of my day looks exactly like this. Next: Maya doesn't want rows, she wants totals.")],
    },
    # ------------------------------------------------------------------ 1.S2
    {
        "id": "1.S2",
        "added_later": True,
        "type": "sql",
        "title": "Count by group",
        "skill": "SQL",
        "xp": 50,
        "coffee": 2,
        "story": [
            ("maya", "Hi! A quick one before month end. How many bets do we have in each status, and how much money is in them? Open bets worry me most: we may still have to pay those out."),
            ("maya", "One line per status is enough. I don't need a hundred thousand rows 😄"),
        ],
        "body": md("""
            Almost every report is "**something** per **group**": revenue per country, bets per day, players per channel. In SQL, that's `GROUP BY`.

            ## Step 1. Many rows into one number

            **Where:** in your SQL editor in DBeaver, like in the last task.

            ```sql
            SELECT count(*), min(min_stake), max(min_stake), round(avg(min_stake), 2)
            FROM games;
            ```

            *You should see:* one row with four numbers: how many games you have, and their lowest, highest and average minimum stake.

            These are **aggregate functions**: they turn many rows into one value. The fifth one you need is `sum()`. `round(..., 2)` keeps two decimals.

            ## Step 2. One number per group

            ```sql watch
            SELECT category, count(*) AS games
            FROM games
            GROUP BY category
            ORDER BY games DESC;
            ```

            *You should see:* one row per category, with the number of games in it.

            **How to read it:** Postgres sorts the rows into piles, one pile per `category`. Then it runs `count(*)` once for each pile. `AS games` gives the new column a name, and you can use that name in `ORDER BY`.

            ## Step 3. The rule everyone breaks once

            Add the game's name and run it:

            ```sql
            SELECT category, name, count(*)
            FROM games
            GROUP BY category;
            ```

            *You should see an error:* `column "games.name" must appear in the GROUP BY clause or be used in an aggregate function`.

            **Why:** each pile becomes **one** row, but a pile has many names. Postgres doesn't know which one to show. So every column in `SELECT` must be either in `GROUP BY` or inside a function such as `count()` or `sum()`.

            ## Step 4. Filter before, or after

            `WHERE` removes **rows** before the piles are made. `HAVING` removes **whole piles** afterwards, so it can use `count()` and `sum()`:

            ```sql watch
            SELECT category, count(*) AS games
            FROM games
            WHERE min_stake < 5            -- first: only games with a small minimum stake
            GROUP BY category
            HAVING count(*) >= 3           -- then: only categories with 3 or more of them
            ORDER BY games DESC;
            ```

            *You should see:* only the categories with 3 or more of these games, so maybe fewer rows than in step 2. The numbers depend on the games that you made up in task 1.5. No rows at all? Then no category has three of them. Change the 3 to a 2, and run it again.

            ## Step 5. Maya's report

            Now write your own. Maya wants one row per **bet status**, from the `bets` table, with exactly these columns:

            | column | meaning |
            |---|---|
            | status | won, lost, open or cancelled |
            | bets | how many bets have this status |
            | total_stake | the sum of their stakes, rounded to 2 decimals |

            The status with the most bets comes first. Write it in DBeaver and run it until it looks right.

            *You should see:* four rows. The four numbers in `bets` add up to all your bets.

            ## Step 6. Save it in a file

            **Why:** a query in DBeaver is easy to lose. In a file, it's part of your project: you can find it, change it and share it. The game reads it from there too.

            **Where:** in VS Code, in the file list on the left.

            1. If there's no `sql` folder yet, right-click an empty spot in the list, choose **New Folder…** and call it `sql`.
            2. Right-click the `sql` folder, choose **New File…** and call it `1.S2_bets_by_status.sql`.
            3. Copy your query from DBeaver, paste it into the file and save it with **Ctrl+S**.

            Only this one query goes into the file, without the examples.

            ## Step 7. Run the checks

            Press **Run checks**. The game runs your file on your database and compares the result with the right answer.
        """),
        "objectives": [
            "**Steps 1–4:** you've run the examples in DBeaver, including the one that fails.",
            "**Steps 5–6:** Maya's query is saved in `sql/1.S2_bets_by_status.sql`.",
            "**Step 7:** you've answered the questions in the steps, and all checks are green.",
        ],
        "sql": {"file": "sql/1.S2_bets_by_status.sql", "watch": True, "columns": ["status", "bets", "total_stake"]},
        "check": checks.bets_by_status,
        "questions": [
            {"id": "avgcancelled", "kind": "number", "q": "What's the **average stake** of the **cancelled** bets? Round it to 2 decimals.", "unit": "euros",
             "answer_fn": checks.average_cancelled_stake, "tolerance": 0.002,
             "explain": "`SELECT round(avg(stake), 2) FROM bets WHERE status = 'cancelled';` You only need one group, so `WHERE` is enough.",
             "nudge": "Keep only the cancelled bets with `WHERE`, then use `avg()` on `stake`."},
            {"id": "bigcountries", "kind": "number", "q": "How many countries have **more than 100 players**?", "unit": "countries",
             "answer_fn": checks.countries_over_100,
             "explain": "`SELECT country, count(*) FROM players GROUP BY country HAVING count(*) > 100;` and then you count the rows. The condition is about a group, so it goes in `HAVING`.",
             "nudge": "Make one row per country first, with its number of players. Then keep the big ones with `HAVING`, and count the rows you see."},
            {"id": "wherehaving", "q": "You want the total stake per player, but only for **won** bets. Where does `status = 'won'` go?",
             "options": ["In `WHERE`: it's about single bets, so it runs before the grouping",
                         "In `HAVING`: every filter in a `GROUP BY` query goes there",
                         "In `ORDER BY`, so that the won bets come first",
                         "Nowhere: `sum()` skips lost bets by itself"],
             "answer": 0,
             "explain": "The condition is about one bet, not about a group of bets, so it's a `WHERE`. Use `HAVING` for conditions on the result of the group, such as `sum(stake) > 1000`.",
             "nudge": "Is `status` a property of one bet, or of a whole pile of bets?"},
            {"id": "ungrouped", "q": "`SELECT country, signup_channel, count(*) FROM players GROUP BY country` gives an error. Why?",
             "options": ["`count(*)` can't stand next to other columns in a query with `GROUP BY`",
                         "A country has many sign-up channels. Which one should it show?",
                         "`signup_channel` has empty values, and `GROUP BY` can't work with them",
                         "`ORDER BY` is missing, and every `GROUP BY` needs one"],
             "answer": 1,
             "explain": "One row per country, but many channels per country. Either add `signup_channel` to `GROUP BY` (one row per country *and* channel), or remove it.",
             "nudge": "It's the rule that you've just read. How many different channels are in the pile for Malta?"},
        ],
        "hints": [],
        "codex": {"title": "GROUP BY and HAVING", "text": md("""
            `GROUP BY` makes one row per group. **Aggregate functions** calculate one value for each group: `count`, `sum`, `avg`, `min`, `max`.

            Every column in `SELECT` must be in `GROUP BY` or inside an aggregate function.

            **WHERE** filters rows, before grouping. **HAVING** filters groups, after grouping.

            Postgres works in this order: `FROM` → `WHERE` → `GROUP BY` → `HAVING` → `SELECT` → `ORDER BY` → `LIMIT`.
        """)},
        "debrief": [("maya", "Four lines, and I can see the whole month. Thank you! Daniel saw your report, by the way. He wants something too 😄")],
    },
    # ------------------------------------------------------------------ 1.S3
    {
        "id": "1.S3",
        "added_later": True,
        "type": "sql",
        "title": "Join two tables",
        "skill": "SQL",
        "xp": 60,
        "coffee": 3,
        "story": [
            ("daniel", "Hi, I'm Daniel. I work on risk and responsible gaming. Can you give me a list of **all** our players, with how many deposits each one made and how much money that was?"),
            ("daniel", "Please, really all of them. Someone who signed up and never paid in is interesting for me too, so I want to see them with a zero. The last list I got just left them out."),
            ("lena", "Names are in one table and money is in another. Time to learn joins. And listen to his last sentence, that's the difficult part."),
        ],
        "body": md("""
            A bet knows its `player_id`, but not the player's name or country. Those are in `players`. A **join** puts rows from two tables side by side, wherever a column matches.

            ## Step 1. See it on paper first

            Two tiny tables. This is `players`:

            | player_id | username |
            |---|---|
            | 1 | anna |
            | 2 | ben |
            | 3 | carla |

            And this is `bets`:

            | bet_id | player_id | stake |
            |---|---|---|
            | 101 | 2 | 10 |
            | 102 | 2 | 5 |
            | 103 | 3 | 20 |

            `players JOIN bets ON bets.player_id = players.player_id` gives:

            | username | bet_id | stake |
            |---|---|---|
            | ben | 101 | 10 |
            | ben | 102 | 5 |
            | carla | 103 | 20 |

            Notice two things. **Ben appears twice**, once for each of his bets. **Anna is gone**, because she has no bets.

            ## Step 2. Join your real tables

            **Where:** in your SQL editor in DBeaver.

            ```sql watch
            SELECT b.bet_id, p.username, p.country, b.stake
            FROM bets b
            JOIN players p ON p.player_id = b.player_id
            LIMIT 5;
            ```

            *You should see:* five bets, each with the name and country of its player.

            **How to read it:** `bets b` gives the table a short name, so `b.stake` means "the `stake` column of `bets`". `ON` says which columns must match.

            ## Step 3. Join, then group

            First the join adds the columns you need, then you group as usual. Which category has the most bets?

            ```sql watch
            SELECT g.category, count(*) AS bets, round(avg(b.stake), 2) AS avg_stake
            FROM bets b
            JOIN games g ON g.game_id = b.game_id
            GROUP BY g.category
            ORDER BY bets DESC;
            ```

            *You should see:* one row per category. The category is in `games` and the stake is in `bets`, but the result has both.

            ## Step 4. Keep the ones without a match: LEFT JOIN

            Remember Anna? A **LEFT JOIN** keeps **every** row of the first table. Where there's no match, the other columns are empty (NULL):

            | username | bet_id | stake |
            |---|---|---|
            | anna | NULL | NULL |
            | ben | 101 | 10 |
            | ben | 102 | 5 |
            | carla | 103 | 20 |

            Now be careful when you count and add up:

            - `count(*)` counts **rows**, so Anna would get 1 bet. Wrong!
            - `count(b.bet_id)` counts only the rows where `bet_id` isn't empty. Anna gets 0. Right.
            - `sum(b.stake)` for Anna is empty, not 0. `coalesce(sum(b.stake), 0)` means "the sum, or 0 if it's empty".

            Here are both counts next to each other:

            ```sql watch
            SELECT p.username, count(*) AS wrong, count(b.bet_id) AS bets
            FROM players p
            LEFT JOIN bets b ON b.player_id = p.player_id
            GROUP BY p.username
            ORDER BY bets
            LIMIT 5;
            ```

            *You should see:* five players with the fewest bets, and two numbers for each of them.

            Press **Watch it run** and follow Anna from the join to the count. In your own database, maybe every player has made a bet already. Then both columns are the same in DBeaver, and the mistake waits there until the first player without a bet arrives.

            ## Step 5. Prepare a step first: WITH

            Say you want to know, for each sign-up channel, how many **big** bets (100 or more) its players made. First pick the big bets and give them a name, then use that name like a table:

            ```sql watch
            WITH big_bets AS (
                SELECT bet_id, player_id
                FROM bets
                WHERE stake >= 100
            )
            SELECT p.signup_channel, count(b.bet_id) AS big_bets
            FROM players p
            LEFT JOIN big_bets b ON b.player_id = p.player_id
            GROUP BY p.signup_channel
            ORDER BY big_bets DESC;
            ```

            *You should see:* one row per channel, usually with small numbers.

            **How to read it:** Postgres runs the query in the brackets first, and keeps its result under the name `big_bets`. Below, `big_bets` works like a table, but only for this one query. Nothing is saved in your database.

            The part in `WITH` is called a **CTE** (common table expression).

            **Why not write `WHERE b.stake >= 100` at the end?** Because `WHERE` runs after the join. A player without bets has an empty `stake` there, and empty isn't "100 or more", so the player disappears, and your `LEFT JOIN` was for nothing. Filter first, then join.

            ## Step 6. Daniel's list

            Write one row per player, for **every** player, with exactly these columns:

            | column | meaning |
            |---|---|
            | player_id | |
            | username | |
            | deposits | how many deposits the player made, 0 if none |
            | total_deposited | the sum of those deposits, 0 if none, rounded to 2 decimals |

            Deposits are the rows in `transactions` with type `deposit`. The table has withdrawals and bonuses too. Any row order is fine.

            Build it in this order, and run it after each step:

            1. A `WITH` block that keeps only the deposits.
            2. `FROM players`, with a `LEFT JOIN` to that block.
            3. `GROUP BY p.player_id, p.username`.
            4. The count and the sum. Use the right count, and `coalesce` for the sum.

            Then save it in VS Code as `sql/1.S3_deposits_per_player.sql`, the same way as in the last task.

            ## Step 7. Run the checks

            Press **Run checks**. If the row count is too low, you've lost some players on the way.
        """),
        "objectives": [
            "**Steps 1–5:** you've run the examples in DBeaver.",
            "**Step 6:** Daniel's list, with every player in it, is saved in `sql/1.S3_deposits_per_player.sql`.",
            "**Step 7:** you've answered the questions in the steps, and all checks are green.",
        ],
        "sql": {"file": "sql/1.S3_deposits_per_player.sql", "watch": True, "columns": ["player_id", "username", "deposits", "total_deposited"]},
        "check": checks.deposits_per_player,
        "questions": [
            {"id": "rows", "kind": "number", "q": "On paper: there are **4 players**. One has 3 bets, one has 1 bet, and two have no bets. How many rows does `players LEFT JOIN bets` give?", "unit": "rows",
             "answer": 6,
             "explain": "3 + 1 rows for the players with bets, and 1 row each for the two players without. A normal `JOIN` would give 4.",
             "nudge": "Every bet gives one row. And what does a left join do with a player who has no bets?"},
            {"id": "never", "kind": "number", "q": "How many of your players have **never made a deposit**?", "unit": "players",
             "answer_fn": checks.players_without_deposits,
             "explain": "These are the players the last list left out. Daniel would have missed every one of them.",
             "nudge": "Your list knows it: count the rows where `deposits` is 0. One way: put your `SELECT` in a second `WITH` block, for example `list`, and then `SELECT count(*) FROM list WHERE deposits = 0`."},
            {"id": "countstar", "q": "In Daniel's list, a player without deposits shows `deposits = 1`. What's wrong with the query?",
             "options": ["It uses `JOIN` instead of `LEFT JOIN`, so the players without deposits are wrong",
                         "It uses `count(*)`, which also counts the one empty row that the left join keeps for this player",
                         "`GROUP BY` is missing, so all the players are counted together",
                         "The player has a bonus, and the query counts bonuses as deposits"],
             "answer": 1,
             "explain": "The left join keeps one row for the player, with empty columns. `count(*)` counts that row. Count a column of the right-hand table instead: `count(d.transaction_id)`.",
             "nudge": "The player is in the list, so the join worked. What exactly does the count count?"},
            {"id": "wherejoin", "q": "You write `FROM players p LEFT JOIN transactions t ON … WHERE t.type = 'deposit'`. What happens to players without deposits?",
             "options": ["They stay in the list, and their number of deposits is 0",
                         "They stay in the list, but all of their columns are empty",
                         "They disappear, as if you had written a normal `JOIN`",
                         "The query fails, because `t.type` is empty for them"],
             "answer": 2,
             "explain": "`WHERE` runs after the join. Their `t.type` is empty or something else, so they're removed. Filter in a `WITH` block before the join, or put the condition in the `ON` part.",
             "nudge": "What's in `t.type` for a player who has no transactions at all? And what does `WHERE` do with it?"},
        ],
        "hints": [
            {"cost": 1, "text": "The `WITH` block for the first part:\n\n```sql\nWITH deposits AS (\n  SELECT transaction_id, player_id, amount\n  FROM transactions\n  WHERE type = 'deposit'\n)\n```"},
        ],
        "codex": {"title": "JOIN, LEFT JOIN and WITH", "text": md("""
            **JOIN** keeps only the rows that match on both sides. **LEFT JOIN** keeps every row of the first table, with NULLs where nothing matches.

            One player with three bets gives **three rows** after a join.

            After a left join, count a column of the second table (`count(b.bet_id)`), not `count(*)`, and turn an empty sum into 0 with `coalesce(sum(…), 0)`.

            **WITH** gives a query a name, so you can build a report step by step. To filter the second table of a left join, filter it there, not in the last `WHERE`.
        """)},
        "debrief": [
            ("daniel", "This is the first list where the numbers add up to all our players. Now I know who never paid in. Thank you!"),
            ("lena", "Select, filter, group, join. With these four you can answer most questions in this company. You're ready for a real report."),
        ],
    },
]
