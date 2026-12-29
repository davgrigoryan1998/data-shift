"""Task 3.E: slow queries, EXPLAIN and indexes in Postgres. It comes after the incremental load (3.3), because that load searches
the whole table of the app every hour, and the player makes it faster themselves."""
from ..checks import level3 as checks
from ._md import md

INDEX_TASK = {
    "id": "3.E",
    "added_later": True,
    "type": "field",
    "title": "Why is it so slow?",
    "skill": "Storage",
    "xp": 110,
    "coffee": 4,
    "story": [
        ("sam", "The app gets slow in the evenings. Every player sees their five newest bets on the start page, and this one query keeps the whole database busy. 😓"),
        ("sam", "And your load isn't innocent either. Every hour, it asks for the changed bets, and Postgres searches my whole table for them."),
        ("lena", "Don't guess, you two. The database tells you what it does, if you ask it. Look first, change **one** thing, and measure again."),
    ],
    "body": md("""
        When a query is slow, most people guess. In this task you ask Postgres what it really does, make Sam's query about 100 times faster, and then do the same for your own load.

        ## Step 1. Ask the database what it does

        This is the query behind the start page: the five newest bets of player 42. With `EXPLAIN (ANALYZE, BUFFERS)` in front, Postgres runs it, but it shows you **how** it worked and not the bets.

        Open an SQL editor in DBeaver, paste this and run it:

        ```sql
        EXPLAIN (ANALYZE, BUFFERS)
        SELECT bet_id, placed_at, stake, status, payout
        FROM bets
        WHERE player_id = 42
        ORDER BY placed_at DESC
        LIMIT 5;
        ```

        *You should see* a result with one column, `QUERY PLAN`. This is the **plan** (some parts are left out here, and your numbers are a bit different):

        ```
        Limit  (… rows=5 …)
          ->  Sort  (… rows=5 …)
                Sort Key: placed_at DESC
                ->  Seq Scan on bets  (… rows=30 …)
                      Filter: (player_id = 42)
                      Rows Removed by Filter: 100570
                      Buffers: shared hit=1056
        Execution Time: 2.530 ms
        ```

        **How to read it:** from the bottom to the top, because the step that starts has the longest space in front of it.

        - `Seq Scan on bets` (a *sequential scan*): Postgres reads the whole table, from the first row to the last one.
        - `Rows Removed by Filter: 100570`: it reads more than 100,000 bets and throws them away, to find the 30 bets of one player.
        - `Buffers: shared hit=1056`: a table lies in **pages** of 8 kB, and this query read 1,056 of them. That's all there are.

        Plans are hard to read at first. So let the game help you: click into the result, press **Ctrl+A** and **Ctrl+C**, and [paste your plan here](#error). *You should see* each step in plain words, and what's slow about it.

        **Write down** two numbers: the pages and the time.

        "But 2.5 milliseconds is fast!" For one player, it is. On a Saturday evening, 400 players open the start page every second. 400 × 2.5 ms is one full second of work in every second: one processor does nothing else. And the table grows every day, so tomorrow it takes longer.

        ## Step 2. Give Postgres an index

        Think of a thick book. If you look for one word, you don't read every page. You open the **index** at the end: it's sorted, so you find the word at once, and next to it stands the page number. A database index is the same: a sorted copy of one or two columns, and for each value the place of its row.

        In VS Code, create `sql/3.E_indexes.sql`:

        ```sql
        CREATE INDEX IF NOT EXISTS bets_player_placed_idx ON bets (player_id, placed_at);
        ```

        **How to read it:** make a sorted list for the table `bets`. First, sort by `player_id`. The bets of one player are sorted by `placed_at`. The name says what's in it, so nobody has to guess later.

        **Why a file:** an index is part of the database, like a table. If somebody builds this database again, they run your file, and the app is fast there, too.

        Copy the line to DBeaver and run it. *You should see* no rows, only a message that it's done. The table itself hasn't changed.

        Now run the query from step 1 again. *You should see* another plan:

        ```
        Limit  (… rows=5 …)
          ->  Index Scan Backward using bets_player_placed_idx on bets  (… rows=5 …)
                Index Cond: (player_id = 42)
                Buffers: shared hit=8
        Execution Time: 0.030 ms
        ```

        **How to read it:** 8 pages, not 1,056. The step `Sort` is gone, too: in the index, the bets of player 42 are already in the order of their time. Postgres starts at the newest one, goes backward, and stops after five.

        Press the buttons, and watch the pages:

        ```pages
        table bets 1056
        tree *1 – 1,700 | 1,701 – 3,400 | 3,401 – 5,000
        tree 1 – 40 | *41 – 80 | 81 – 120 | 121 – 160
        tree 42 · 3 Nov | *42 · 9 Nov | *42 · 14 Nov | *42 · 17 Nov | *42 · 21 Nov | *42 · 26 Nov | 43 · 5 Jan
        view Without an index
        scan
        wrong Player 42 could be on any page. So Postgres reads all of them, and throws away more than 100,000 bets.
        view With your index
        take 5
        note Three pages of the index show where the five newest bets are. Then Postgres takes only these five pages of the table.
        view All bets since Friday
        scan
        wrong This index is sorted by player, so the bets of Friday are everywhere in it. Postgres has to read all pages again.
        ```

        ## Step 3. Three questions that it can't answer

        An index doesn't make a table faster. It makes **some questions** faster. Run these three in DBeaver, one after the other:

        ```sql
        EXPLAIN (ANALYZE, BUFFERS)
        SELECT * FROM bets WHERE placed_at > '2026-11-29';
        ```

        ```sql
        EXPLAIN (ANALYZE, BUFFERS)
        SELECT * FROM bets WHERE player_id % 100 = 42;
        ```

        ```sql
        EXPLAIN (ANALYZE, BUFFERS)
        SELECT * FROM bets WHERE player_id > 1000;
        ```

        *You should see* `Seq Scan on bets` in all three, although your index is there. The reason is a different one each time:

        | The filter | Why Postgres doesn't use the index |
        |---|---|
        | `placed_at > …` | The index is sorted by player **first**. In a phone book, you find every *Novak* at once, but not every *Lena*. |
        | `player_id % 100 = 42` | The index knows `player_id`, but not the **result of a calculation** with it. The same happens with functions, like `date(placed_at) = …`. |
        | `player_id > 1000` | Here, the index could help. But the query wants four of five bets, and for so many, it's faster to read the whole table. Postgres knows that, and decides by itself. |

        ## Step 4. Your turn: your own load

        Now to the second problem. Your load from task 3.3 asks Postgres every hour: which bets have changed since the last watermark? First, look at your newest watermark. In the VS Code terminal, in the project folder:

        ```
        duckdb -readonly data/warehouse.duckdb
        ```

        ```sql
        SELECT max(watermark) FROM raw._loads;
        ```

        *You should see* a time like `2026-11-30 06:54:49+04`. Copy it with the `+04` at its end (yours can be another number, it's your time zone), and type `.quit`.

        Then let the app work for an hour, so there's something to load:

        ```
        python -m datashift.tools.app_activity
        ```

        And ask Postgres in DBeaver how it finds the changed bets. Put your own watermark between the quotes:

        ```sql
        EXPLAIN (ANALYZE, BUFFERS)
        SELECT * FROM bets WHERE updated_at > '2026-11-30 06:54:49+04';
        ```

        *You should see* the `Seq Scan` again: about 100,000 bets read, and 700 of them needed.

        **Now you:** write a second `CREATE INDEX` below the first one in `sql/3.E_indexes.sql`, one that makes this query fast. Which column does it need? Give it a good name, run it in DBeaver, and run the `EXPLAIN` again.

        *You should see* a plan with **two** steps this time, and between 100 and 400 pages, not more than 1,000:

        ```
        Bitmap Heap Scan on bets  (… rows=700 …)
          Buffers: shared hit=242
          ->  Bitmap Index Scan on …  (… rows=700 …)
                Index Cond: (updated_at > '2026-11-30 06:54:49+04'::timestamp with time zone)
        ```

        **How to read it:** first, Postgres makes a list of pages with the help of the index (`Bitmap Index Scan`). Then it reads exactly these pages from the table (`Bitmap Heap Scan`). It does that when there are many rows, so that it never reads the same page twice.

        Does your real load use it, too? Postgres counts how often it uses each index. Run this in DBeaver, and look at the row of your new index:

        ```sql
        SELECT indexrelname AS index, idx_scan AS used, pg_size_pretty(pg_relation_size(indexrelid)) AS size
        FROM pg_stat_user_indexes
        WHERE relname = 'bets'
        ORDER BY index;
        ```

        Now run your load in the VS Code terminal, and then the same query once more:

        ```
        python pipelines/ingest_bets.py --incremental
        ```

        *You should see* that the number in `used` has grown. DuckDB sends your `WHERE updated_at > …` to Postgres, and Postgres takes your index. Nobody had to change the script. (Have you already finished the incident 3.B? Then your load also checks all open bets again. For that, it reads everything, and the number can stay the same.)

        ## Step 5. What an index costs

        So why not an index on every column? Look at the column `size` in the last result. Each index needs space on the disk. And with every new bet, Postgres has to write into the table **and into each index**. An index that nobody uses makes the app only slower.

        Try it. A colleague says: "Let's add one on `status`, just in case."

        ```sql
        CREATE INDEX bets_status_idx ON bets (status);
        ```

        ```sql
        EXPLAIN (ANALYZE, BUFFERS)
        SELECT * FROM bets WHERE status = 'lost';
        ```

        *You should see* `Seq Scan on bets`. More than half of all bets are lost, so Postgres doesn't even look at the new index. Remove it, and don't write it into your file:

        ```sql
        DROP INDEX bets_status_idx;
        ```

        **At work:** a normal `CREATE INDEX` stops all writing to the table until it's ready. Here, that's a moment. With 100 million bets, nobody can bet for minutes. So for a database with real customers, people write `CREATE INDEX CONCURRENTLY`. It takes longer, but the app goes on.

        Answer the questions, and run the checks. Did DBeaver show you an error? [Paste it here](#error), together with your query.
    """),
    "objectives": [
        "**Step 2:** an index gives the start page its five newest bets, without a sort.",
        "**Step 4:** your own index finds the changed bets for your load.",
        "**Steps 2 and 4:** both stand in `sql/3.E_indexes.sql`.",
        "**Step 4:** the load has fetched the newest changes.",
        "**Step 5:** there's no index that nobody needs.",
    ],
    "check": checks.indexes,
    "questions": [
        {"id": "order", "q": "A page shows the newest players of one country: `WHERE country = 'Malta' AND registered_at > '2026-11-01'`. Which index fits best?",
         "options": ["`(registered_at)`, and nothing else",
                     "`(country, registered_at)`",
                     "`(username, country, registered_at)`",
                     "`(status)`"],
         "answer": 1,
         "explain": "First the column with `=`, then the one with a range. So all rows that you want stand side by side in the index.",
         "nudge": "Imagine the sorted list. In which one do the new players from Malta stand directly one below the other?"},
        {"id": "date", "q": "There's an index on `updated_at`, but this is still slow: `WHERE date(updated_at) = '2026-11-29'`. What do you change?",
         "options": ["Create a second index on the column `updated_at`, only for this query",
                     "Write `updated_at >= '2026-11-29' AND updated_at < '2026-11-30'`",
                     "Add `LIMIT 100`",
                     "Write `updated_at::date = '2026-11-29'`, because that's faster than a function"],
         "answer": 1,
         "explain": "The index is sorted by `updated_at`, and not by the result of `date(…)`. With a start and an end, Postgres can jump straight to the first row.",
         "nudge": "Think of `player_id % 100 = 42` in step 3. What did the index not know?"},
        {"id": "every", "q": "Sam wants an index on each of the nine columns of `bets`, to be safe. What's the problem?",
         "options": ["Postgres allows only three indexes for each table, so six of them would be ignored",
                     "Every new bet has to be written into nine indexes, too",
                     "The table would have no primary key anymore",
                     "Queries would get slower, because Postgres reads all nine indexes each time"],
         "answer": 1,
         "explain": "Reading gets faster, writing gets slower. So create an index for a query that you know, and measure it before and after.",
         "nudge": "What happens in all these sorted lists when a new bet comes in?"},
    ],
    "hints": [
        {"cost": 1, "text": "The second index needs only the column from the `WHERE` of your load: `CREATE INDEX IF NOT EXISTS bets_updated_idx ON bets (updated_at);`"},
    ],
    "codex": {"title": "Slow queries and indexes", "text": md("""
        Don't guess: `EXPLAIN (ANALYZE, BUFFERS)` shows what Postgres does. Read it from the bottom to the top. A `Seq Scan` that throws away almost every row is asking for an **index**.

        An index is a sorted copy of some columns. The order matters: columns with `=` first, then the range or the `ORDER BY`. It can't help if the query starts with another column, calculates something from the column, or needs a big part of the table.

        Each index costs space and makes writing slower. Keep the ones that a real query uses (`pg_stat_user_indexes`). For a database with customers, use `CREATE INDEX CONCURRENTLY`.
    """)},
    "debrief": [
        ("sam", "The start page needs 8 pages instead of 1,056. The evening was so quiet that I thought the monitoring was broken. 😄"),
        ("lena", "\"A query is slow. What do you do?\" That's one of the oldest interview questions. Your answer has three parts now: look at the plan, change one thing, measure again."),
    ],
}
