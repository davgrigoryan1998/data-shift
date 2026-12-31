"""Task 3.P: a table that's split into months (partitions) in Postgres. It comes after the transactions (3.T). In 2.3, the player split files into folders;
here they do the same with a table of the app, throw old months away in milliseconds, and make the next month before midnight."""
from ..checks import level3_parts as checks
from ._md import md

PARTS_TASK = {
    "id": "3.P",
    "added_later": True,
    "type": "field",
    "title": "Throw a month away",
    "skill": "Storage",
    "xp": 120,
    "coffee": 4,
    "story": [
        ("sam", "Every time somebody opens a page of the app, I save one row. It was a good idea. Now it's the biggest table in the house. 😬"),
        ("daniel", "And you may not keep it forever. The rule is: this month and the five months before it. Everything older has to go."),
        ("sam", "I know! Last night I deleted one month. It took 50 minutes, the app was slow the whole time, and in the morning the disk was as full as before."),
        ("lena", "Because a `DELETE` is the wrong tool for that. Build the table out of months, and you can throw one away in a moment."),
    ],
    "body": md("""
        In this task you delete a month in the usual way and see what goes wrong. Then you build the same table again, this time out of parts, one for each month. And at the end, it's midnight on 1 December, and nothing can be saved any more, until you repair it.

        ## Step 1. A million rows

        A small program of the game writes the page views into your database, in a new schema `log`. Your other tables stay as they are. In the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

        ```
        python -m datashift.tools.page_views
        ```

        *You should see:*

        ```
        Writing a million page views into your database. This takes some seconds …
        Done. There's a new schema with one table:
          log.page_views    1,046,000 rows, from January to November 2026
        ```

        Now open an SQL editor in DBeaver, and ask how big it is:

        ```sql
        SELECT count(*) AS rows,
               pg_size_pretty(pg_total_relation_size('log.page_views')) AS size
        FROM log.page_views;
        ```

        *You should see* 1,046,000 rows and about 83 MB.

        **How to read it:** `pg_total_relation_size` gives the size of a table on the disk, together with its indexes. The answer is a number of bytes, and `pg_size_pretty` turns it into something that people can read. Sam's real table is a thousand times bigger, but it works in the same way.

        ## Step 2. Delete January

        Today is 30 November 2026, so January has to go. Do what Sam did:

        ```sql
        DELETE FROM log.page_views
        WHERE viewed_at < '2026-02-01 00:00:00+00';
        ```

        *You should see* that 61,000 rows were deleted. (The `+00` at the end of the time means UTC. Without it, Postgres takes the time zone of your computer.)

        Now run the query from step 1 again. *You should see* 985,000 rows, and **the same size as before**.

        **Why:** Postgres doesn't take the rows out. It only marks each of them as dead, because another transaction could still be reading them. Some time later, a cleaner called `VACUUM` comes by itself and makes their places free. New rows can use these places, but the file on the disk stays as big as it was.

        And there's a second problem. Postgres has to find every single row and mark it, and it writes all that into its log, too. For Sam's table, that's 61 million rows, and it takes most of an hour.

        ## Step 3. A table made of parts

        In task 2.3, you put every month of bets into its own folder. Postgres can do the same with a table. The parts are called **partitions**.

        In VS Code, create `sql/3.P_views.sql`. First, the table itself:

        ```sql
        CREATE TABLE log.views (
            view_id   bigint NOT NULL,
            player_id integer NOT NULL,
            page      text NOT NULL,
            viewed_at timestamptz NOT NULL,
            PRIMARY KEY (view_id, viewed_at)
        ) PARTITION BY RANGE (viewed_at);
        ```

        **How to read it:**

        - `PARTITION BY RANGE (viewed_at)`: this table is split by time. `RANGE` means that every part goes from one value to another one.
        - `PRIMARY KEY (view_id, viewed_at)`: with `view_id` alone, you'd get an error. Each part only looks after its own rows, so the column that splits the table must be in the key.

        This table can't keep a single row yet, because it has no parts. So write the first one below it:

        ```sql
        CREATE TABLE log.views_2026_02 PARTITION OF log.views
        FOR VALUES FROM ('2026-02-01 00:00:00+00') TO ('2026-03-01 00:00:00+00');
        ```

        **How to read it:** all views from the first moment of February until March. The start belongs to the part, and the end doesn't: a view at exactly 1 March, 00:00 goes into the next part. So the end of one month and the start of the next one are the same value, and there's no gap between them.

        Copy both into DBeaver, and run one after the other. The game draws what's in your schema `log`:

        ```parts
        map
        ```

        *You should see* the old table in one piece, and below it `log.views` with one empty part.

        ## Step 4. Let SQL write the SQL

        Nine more months are missing, and nobody wants to type them. The lines are all the same, only the dates change. So let the database write them:

        ```sql
        SELECT format(
                 'CREATE TABLE log.views_%s PARTITION OF log.views FOR VALUES FROM (%L) TO (%L);',
                 to_char(month, 'YYYY_MM'),
                 month || '+00',
                 (month + interval '1 month') || '+00'
               ) AS line
        FROM generate_series(timestamp '2026-03-01', '2026-11-01', interval '1 month') AS month;
        ```

        **How to read it:**

        - `generate_series(start, end, step)` makes one row for each month, from March to November.
        - `format` fills the gaps in a text, one after the other. `%s` puts a value in as it is, and `%L` puts quotes around it.
        - `||` glues two texts together. Here, it adds the `+00` for UTC.

        *You should see* nine rows. The first one is:

        ```
        CREATE TABLE log.views_2026_03 PARTITION OF log.views FOR VALUES FROM ('2026-03-01 00:00:00+00') TO ('2026-04-01 00:00:00+00');
        ```

        Click into the result and press **Ctrl+A** and **Ctrl+C**. Paste the nine lines at the end of `sql/3.P_views.sql`, and save the file. (Is the word `line` at the top, or are there quotes around the lines? Delete them.) Then copy the nine lines into DBeaver, select them all, and press **Alt+X**. That runs everything that you've selected.

        Now bring the rows over. This happens only once, so it doesn't belong into your file:

        ```sql
        INSERT INTO log.views
        SELECT * FROM log.page_views;
        ```

        *You should see* 985,000 rows after some seconds. You wrote them into `log.views`, and Postgres put each one into the right part. Ask it where they are:

        ```sql
        SELECT tableoid::regclass AS part, count(*) AS rows
        FROM log.views
        GROUP BY part
        ORDER BY part;
        ```

        *You should see* ten parts, from `log.views_2026_02` with 64,000 rows to `log.views_2026_11` with 139,000. (`tableoid` is a hidden column. It says in which table a row really is, and `::regclass` turns its number into a name.)

        **Something went wrong?** `DROP TABLE log.views;` throws the table away together with all its parts. Then run your file again from the top.

        ## Step 5. Which parts does a query open?

        How many views were there in the last week? Put `EXPLAIN` in front, and look at the names of the tables. `COSTS OFF` leaves out the numbers that you don't need here:

        ```sql
        EXPLAIN (COSTS OFF)
        SELECT count(*)
        FROM log.views
        WHERE viewed_at >= '2026-11-23 00:00:00+00' AND viewed_at < '2026-11-30 00:00:00+00';
        ```

        *You should see* only one table in the plan:

        ```
        Aggregate
          ->  Seq Scan on views_2026_11 views
                Filter: …
        ```

        Postgres compared your `WHERE` with the dates of the parts, and never opened the other nine. You know this from the lake: it's **partition pruning**.

        Now three different questions. Press the buttons, and look which months light up. The game asks your database for each plan:

        ```parts
        ask
        ```

        **How to read it:** the parts only help a query that says something about `viewed_at` itself. Without a time, every part could have the answer. And if you put the column into a function, Postgres can't compare it with the dates any more. It's the same as with the index in task 3.E.

        ## Step 6. Throw a month away

        February is older than five months, too. This time, don't delete the rows. Throw away the part:

        ```sql
        DROP TABLE log.views_2026_02;
        ```

        *You should see* that it's done at once. DBeaver shows the time below the result: a few milliseconds. Postgres didn't look at a single row. It only deleted the file, and that takes as long for 64 million rows as for 64,000.

        **Your turn.** Daniel's rule is: this month and the five months before it. Today is 30 November. Which other parts have to go? Write the lines yourself, and run them in DBeaver.

        Then go back to the picture in step 5. *You should see* six months, and the size of `log.views` has become smaller.

        **Careful:** a `DROP TABLE` can't be taken back. At work, people often take the part out first: `ALTER TABLE log.views DETACH PARTITION log.views_2026_03;`. After that, it's a normal table on its own. You can write it into a Parquet file for the archive, and drop it when you're sure.

        ## Step 7. Midnight

        It's 1 December, three seconds after midnight. Player 42 opens the app:

        ```sql
        INSERT INTO log.views (view_id, player_id, page, viewed_at)
        VALUES (9000001, 42, 'home', '2026-12-01 00:00:03+00');
        ```

        *You should see* an error:

        ```
        ERROR: no partition of relation "views" found for row
          Detail: Partition key of the failing row contains (viewed_at) = (2026-12-01 00:00:03+00).
        ```

        (Your time can look different: DBeaver shows it in your own time zone.) There's no part for December, so from now on, no view can be saved. This happens to real companies, and always at midnight, on the first day of a month.

        **Your turn.** Create `sql/3.P_new_month.sql` with the two lines that a new month needs:

        1. Make the part for December. Look at the lines in `sql/3.P_views.sql`, and think about the year in the second date.
        2. Drop the part that's too old now. The rule is the same as before, but now it's December.

        A job like this runs by itself, and sometimes it runs twice. So it must also work when everything is done already. There are two small additions for that: `CREATE TABLE IF NOT EXISTS …` and `DROP TABLE IF EXISTS …`.

        Copy both lines into DBeaver, select them, and press **Alt+X**. Then do it once more. *You should see* no error, also the second time.

        Now let player 42 try again, with the same `INSERT` as above. *You should see* one new row. The picture has it, too:

        ```parts
        map
        ```

        *You should see* six months again, from July to December, with one view in December.

        **At work:** nobody waits until midnight. A job makes the parts for the next two or three months in advance, and an alert tells the team if one is missing. You could start your file with Airflow, which you'll meet in Level 6. There's also an extension for Postgres that does all this, `pg_partman`.

        Is everything right? Then you don't need the old table any more:

        ```sql
        DROP TABLE log.page_views;
        ```

        Answer the question, and run the checks. The game looks at your parts, and it tries both files in a small empty database of its own. Did DBeaver show you an error? [Paste it here](#error).
    """),
    "objectives": [
        "**Steps 3 and 4:** `sql/3.P_views.sql` builds `log.views` with one part for each month, in UTC.",
        "**Step 4:** every page view is in the part of its month.",
        "**Step 6:** the months that are too old are gone.",
        "**Step 7:** `sql/3.P_new_month.sql` makes December and drops the oldest month. It can also run twice.",
    ],
    "check": checks.parts,
    "questions": [
        {"id": "size", "q": "You deleted 61,000 rows, and the table is as big as before. What happened to their space?",
         "options": ["It's lost until somebody restarts the database",
                     "Postgres keeps it inside the table, and new rows can use it",
                     "It went to the other tables in the schema `log`",
                     "Postgres gives it back to the disk at the end of the month"],
         "answer": 1,
         "explain": "The rows are only marked as dead. `VACUUM` makes their places free for new rows, but the file stays as big as it is. When you drop a part, its whole file is gone.",
         "nudge": "What does `VACUUM` do with the places of dead rows?"},
        {"id": "edge", "q": "Somebody opens a page at exactly `2026-10-01 00:00:00+00`. Into which part does this view go?",
         "options": ["Into September, because its `TO` is this moment",
                     "Into both, so that no view gets lost",
                     "Into October, because its `FROM` is this moment",
                     "Into none: the moment lies between the two parts"],
         "answer": 2,
         "explain": "The start belongs to the part, and the end doesn't. So every moment has exactly one part.",
         "nudge": "Look at step 3: which of the two values belongs to the part?"},
        {"id": "opens", "q": "Which `WHERE` makes Postgres open only one part?",
         "options": ["`viewed_at >= '2026-09-10 00:00+00' AND viewed_at < '2026-09-12 00:00+00'`",
                     "`date_trunc('month', viewed_at) = '2026-09-01 00:00+00'`",
                     "`page = 'wallet' AND player_id = 42`",
                     "`extract(month FROM viewed_at) = 9`"],
         "answer": 0,
         "explain": "Only here, the column stands alone, and Postgres can compare it with the dates of the parts. A function around it hides these dates.",
         "nudge": "In which one can Postgres compare `viewed_at` directly with the start and the end of a part?"},
        {"id": "default", "q": "Sam wants a part `DEFAULT`. It takes every row that fits nowhere else, so midnight is no problem any more. What's the catch?",
         "options": ["Postgres allows it only for tables with fewer than twelve parts",
                     "Rows in a `DEFAULT` part can't be read with a `SELECT`",
                     "The app has to know the name of that part for every `INSERT`",
                     "When December's rows are in it, you can't simply add a part for December any more"],
         "answer": 3,
         "explain": "Postgres would have to move these rows, so it refuses the new part. You have to move them yourself first. As a safety net, it's fine, if an alert tells you as soon as it's not empty.",
         "nudge": "It's 3 December, and three days of views are in `DEFAULT`. Now you want to make the real part."},
    ],
    "hints": [
        {"cost": 1, "text": "The part for December goes from `'2026-12-01 00:00:00+00'` to `'2027-01-01 00:00:00+00'`. In December, the six months are July to December, so `log.views_2026_06` has to go."},
    ],
    "codex": {"title": "Partitions in a database", "text": md("""
        A big table that grows with time can be split into **partitions**, for example one for each month: `PARTITION BY RANGE (viewed_at)`. For your queries, it's still one table.

        **What you win:** old data goes with `DROP TABLE` or `DETACH PARTITION`, in milliseconds. A `DELETE` has to mark every row, and the space stays in the table. And a query with a time only opens the parts that it needs (*partition pruning*), if the column stands alone in the `WHERE`.

        **What it costs:** the column that splits the table must be in every primary key. Queries without a time open all parts. And somebody has to make the next part before its first row arrives.

        So don't split every table. It's worth it for tables with many millions of rows that you delete by age: logs, events, old bets.
    """)},
    "debrief": [
        ("sam", "One line at midnight, and a whole month is gone. The app didn't even notice. My disk has 200 GB free, and I don't know what to do with them. 😄"),
        ("daniel", "The inspector asked how I can be sure that nothing older than six months is left. I showed them a list with six names. That was the shortest meeting of the year."),
        ("lena", "\"How do you delete old data from a huge table?\" is a favourite interview question. Most people say `DELETE`. You've seen why that's only half an answer."),
    ],
}
