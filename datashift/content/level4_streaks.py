"""Task 4.S: seven days in a row. Days on the player's own clock, streaks (gaps and islands) and a calendar table.
It comes after the app events (4.F), because the player then knows window functions, views and FULL JOIN."""
from ..checks import level4_streaks as checks
from ._md import md

STREAK_TASK = {
    "id": "4.S",
    "added_later": True,
    "type": "field",
    "title": "Seven days in a row",
    "skill": "SQL",
    "xp": 120,
    "coffee": 4,
    "sample": "streaks",
    "story": [
        ("maya", "We have a small bonus: whoever plays **seven days in a row** gets 5 euros. And now players write to us that they never got it. Most of them live in Finland."),
        ("sam", "The job runs every night, and there's no error in the log. I've looked at one of these players: with us, they have a hole in the middle of the week. So no bonus."),
        ("maya", "They've sent me screenshots. There's a bet on every single day!"),
        ("lena", "Then maybe our day isn't their day. Please count the streaks again, and tell Maya exactly how many bonuses are missing."),
    ],
    "body": md("""
        "How many days in a row?" is one of the most popular SQL questions in job interviews. It hides two problems. The first one: **when does a day begin?** For a player in Helsinki, that's two or three hours earlier than in our database. The second one: how do you find days in a row, when every row only knows its own day?

        ## Step 1. Get the bets

        A small program of the game writes six weeks of bets into a file of its own. So nothing can happen to your warehouse. Run it in the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

        ```
        python -m datashift.tools.streak_bets
        ```

        *You should see:*

        ```
        Writing the bets of 39 days to data/streaks.duckdb …
        Done. These tables are in it:
          bets        18,890 bets, from 1 October to 8 November
          players        505 players with their country
          countries        4 countries with their time zone
          bonuses        519 bonuses that the old job has paid
        ```

        Open this file with DuckDB, in the same terminal. Let it stay open for the whole task:

        ```
        duckdb data/streaks.duckdb
        ```

        The line now begins with `D`. That's the DuckDB prompt, and every query of this task goes there. The first one is a setting:

        ```sql
        SET TimeZone = 'UTC';
        ```

        **Why?** `placed_at` is a **moment**, and everybody can read it on their own clock. Without this line, DuckDB shows you all times on the clock of your computer, and they wouldn't look like the ones in this guide. If you close DuckDB and open it again, run this line again.

        ## Step 2. Whose day is it?

        A streak is made of days, not of bets. So you need a list with one row for each player and day. In VS Code, create `sql/4.S_days.sql`:

        ```sql
        CREATE OR REPLACE VIEW player_days AS
        SELECT DISTINCT
               b.player_id,
               CAST(b.placed_at AT TIME ZONE 'UTC' AS DATE) AS day
        FROM bets AS b;
        ```

        **How to read it:** `AT TIME ZONE 'UTC'` reads the moment on the clock of this time zone. `CAST(… AS DATE)` keeps the day, and throws the time away. Some players make five bets on one day, and `DISTINCT` turns them into one row.

        Save the file, and run it at the DuckDB prompt. Then count:

        ```
        .read sql/4.S_days.sql
        ```

        ```sql
        SELECT count(*) AS days FROM player_days;
        ```

        *You should see* 9,714. The old job does exactly the same. So let's look at one of the players who wrote to Maya:

        ```sql
        SELECT placed_at,
               placed_at AT TIME ZONE 'Europe/Helsinki' AS in_finland
        FROM bets
        WHERE player_id = 2041
        ORDER BY placed_at;
        ```

        *You should see:*

        ```
        ┌──────────────────────────┬─────────────────────┐
        │        placed_at         │     in_finland      │
        │ timestamp with time zone │      timestamp      │
        ├──────────────────────────┼─────────────────────┤
        │ 2026-10-14 18:10:00+00   │ 2026-10-14 21:10:00 │
        │ 2026-10-14 21:40:00+00   │ 2026-10-15 00:40:00 │
        │ 2026-10-16 20:15:00+00   │ 2026-10-16 23:15:00 │
        │ 2026-10-17 17:05:00+00   │ 2026-10-17 20:05:00 │
        │ 2026-10-17 22:30:00+00   │ 2026-10-18 01:30:00 │
        │ 2026-10-19 19:45:00+00   │ 2026-10-19 22:45:00 │
        │ 2026-10-19 21:20:00+00   │ 2026-10-20 00:20:00 │
        │ 2026-10-21 18:30:00+00   │ 2026-10-21 21:30:00 │
        └──────────────────────────┴─────────────────────┘
        ```

        **How to read it:** look at the second row. In our database, this bet belongs to 14 October. But on the clock in the player's kitchen, it was already 00:40 on the 15th. On the left, there's no bet on 15, 18 and 20 October. On the right, there's one on every day, eight days in a row. The player is right.

        Couldn't you just add three hours? Look at another player from Finland:

        ```sql
        SELECT placed_at,
               placed_at AT TIME ZONE 'Europe/Helsinki' AS in_finland
        FROM bets
        WHERE player_id = 2077 AND placed_at BETWEEN '2026-10-24' AND '2026-10-26'
        ORDER BY placed_at;
        ```

        *You should see* two bets at 23:30 in Finland, on two evenings. But in UTC, the first one is at 20:30, and the second one is at 21:30. In the night between them, the clocks went back by one hour. In summer, Finland is three hours ahead of UTC, and in winter only two. So never add the hours yourself. A name like `Europe/Helsinki` knows when the clocks change, in every year.

        **Your turn.** Every player should get their own clock. The table `players` has the country, and `countries` has its `time_zone`. In your file, join both of them to `bets`, and write `c.time_zone` (without quotes, because it's a column now) where `'UTC'` is. Run the file, and count again.

        *You should see* 9,694. If it's still 9,714, your days are UTC days. If it's 9,738, you've added hours. And 18,890 means that `DISTINCT` is gone.

        Now look at this picture. Every square is one day, and a filled one is a day with a bet, on the player's own clock. The picture reads your files, and shows what they make of it:

        ```streaks
        own
        ```

        ## Step 3. Find the days in a row

        You see at once which squares belong together. But a row in a table doesn't know if it's part of a streak. This problem is called **gaps and islands**: the streaks are the islands, and the days without a bet are the water between them.

        There's a famous trick for it. First, number the days of every player:

        ```sql watch
        SELECT player_id, day,
               row_number() OVER (PARTITION BY player_id ORDER BY day) AS n
        FROM player_days;
        ```

        Now watch what happens when you go back from each day by its own number:

        ```sql watch
        SELECT player_id, day, n,
               day - n AS island
        FROM numbered;
        ```

        **How to read it:** in a streak, the day grows by one, and the number grows by one, too. So the difference stays the same. After a hole, the day jumps, but the number doesn't, and you get another difference. The date in `island` has no meaning of its own. It's only a name tag: days with the same tag belong together.

        And rows with the same tag can go on one pile:

        ```sql watch
        SELECT player_id,
               min(day) AS first_day, max(day) AS last_day,
               count(*) AS days
        FROM islands
        GROUP BY player_id, island;
        ```

        **Your turn.** Create `sql/4.S_streaks.sql`, and write what belongs in the two places with `…`:

        ```sql
        CREATE OR REPLACE VIEW streaks AS
        WITH numbered AS (
            SELECT player_id, day,
                   CAST(row_number() OVER (PARTITION BY player_id ORDER BY day)
                        AS INTEGER) AS n
            FROM player_days
        ),
        islands AS (
            SELECT *,
                   … AS island
            FROM numbered
        )
        SELECT player_id,
               min(day) AS first_day,
               max(day) AS last_day,
               count(*) AS days
        FROM islands
        GROUP BY …;
        ```

        The `CAST` is there because `row_number` gives a very big kind of number (`BIGINT`), and DuckDB only takes an `INTEGER` away from a date.

        Save the file, run it, and look at a player from Germany:

        ```
        .read sql/4.S_streaks.sql
        ```

        ```sql
        SELECT * FROM streaks WHERE player_id = 2150 ORDER BY first_day;
        ```

        *You should see:*

        ```
        ┌───────────┬────────────┬────────────┬───────┐
        │ player_id │ first_day  │  last_day  │ days  │
        │   int32   │    date    │    date    │ int64 │
        ├───────────┼────────────┼────────────┼───────┤
        │      2150 │ 2026-10-12 │ 2026-10-17 │     6 │
        │      2150 │ 2026-10-19 │ 2026-10-22 │     4 │
        └───────────┴────────────┴────────────┴───────┘
        ```

        Ten days with a bet, but no bonus: the 18th is missing. Then look at all players:

        ```sql
        SELECT count(*) AS streaks, max(days) AS longest FROM streaks;
        ```

        *You should see* 3,006 streaks, and the longest one has 39 days. That's somebody who played on every day. If the longest one has more than 39 days, different players are on the same pile. If your number is very different, look at the picture above. It draws your streaks under the squares.

        ## Step 4. How many bonuses are missing?

        For every seven days in a row, there are 5 euros. So a streak of 15 days brings two bonuses. `//` divides, and throws the rest away: `15 // 7` is 2. The first idea is to compare the two totals:

        ```sql
        SELECT (SELECT sum(days // 7) FROM streaks) AS earned,
               (SELECT count(*) FROM bonuses) AS paid;
        ```

        *You should see* 561 and 519. So 42 bonuses are missing? Be careful. In a total, a bonus too many hides a bonus that's missing. You have to compare player by player. You know the `FULL JOIN` from task 4.D: it also keeps the players who are only on one side.

        ```sql
        WITH earned AS (
            SELECT player_id, sum(days // 7) AS n FROM streaks GROUP BY player_id
        ),
        paid AS (
            SELECT player_id, count(*) AS n FROM bonuses GROUP BY player_id
        ),
        compared AS (
            SELECT coalesce(e.n, 0) - coalesce(p.n, 0) AS difference
            FROM earned AS e
            FULL JOIN paid AS p ON p.player_id = e.player_id
        )
        SELECT sum(difference) FILTER (WHERE difference > 0) AS missing,
               count(*) FILTER (WHERE difference > 0) AS players
        FROM compared;
        ```

        **How to read it:** `difference` is above 0 when somebody should have got more than they did. `FILTER` only lets these rows into the sum.

        *You should see* how many bonuses are missing, and how many players wait for them. You need the first number for the question below.

        **Your turn.** Change the two conditions, and find out how many bonuses were paid **by mistake**. How can that happen? With UTC days, a streak can also get longer than it was. Somebody plays on Monday, but not on Tuesday, and then on Wednesday at 00:30. In UTC, this last bet still belongs to Tuesday, and the hole is gone.

        ## Step 5. Days when nothing happened

        Playline started in Ireland a short time ago, and has nine players there. Priya asks: "How many of them play on an average day?"

        ```sql
        WITH irish AS (
            SELECT d.day, d.player_id
            FROM player_days AS d
            JOIN players AS p ON p.player_id = d.player_id
            WHERE p.country = 'Ireland'
        ),
        per_day AS (
            SELECT day, count(*) AS players
            FROM irish
            GROUP BY day
        )
        SELECT count(*) AS days, round(avg(players), 2) AS average
        FROM per_day;
        ```

        *You should see* 36 days, and an average of 3.17. But these six weeks have 39 days! On three of them, nobody from Ireland played. Those days have no row, so `avg` knows nothing about them. A `GROUP BY` can only count what's there.

        So companies have a table with **all** days: a **calendar table** (also called a date dimension). In a `LEFT JOIN`, it comes first, so no day gets lost:

        ```sql watch
        SELECT c.day, count(m.player_id) AS players
        FROM calendar AS c
        LEFT JOIN from_malta AS m ON m.day = c.day
        GROUP BY c.day
        ORDER BY c.day;
        ```

        Did you see the 0? It's there because of `count(m.player_id)`. `count(*)` counts rows, and the empty day has a row now, too. It would get a 1.

        **Your turn.** Create `sql/4.S_calendar.sql`, and fill in the two places:

        ```sql
        CREATE OR REPLACE VIEW calendar AS
        WITH all_days AS (
            SELECT CAST(d AS DATE) AS day
            FROM generate_series(DATE '2026-10-01', …, INTERVAL '1 day') AS t(d)
        )
        SELECT day,
               … AS weekday,
               date_diff('hour',
                         CAST(day AS TIMESTAMP)     AT TIME ZONE 'Europe/Helsinki',
                         CAST(day + 1 AS TIMESTAMP) AT TIME ZONE 'Europe/Helsinki')
                   AS hours
        FROM all_days;
        ```

        - `generate_series` makes a row for every step from the first value to the last one. The last day is 8 November.
        - `AS t(d)` gives names to its result: the table is `t`, and its only column is `d`. DuckDB makes times out of the days, so the `CAST` turns them back into dates.
        - `dayname(day)` gives the name of the weekday, like `Monday`.
        - `hours` counts the hours from midnight to the next midnight in Helsinki. Here, `AT TIME ZONE` goes the other way: it takes a time on the clock in the kitchen, and gives you the moment.

        Run it, and ask for the days that are special:

        ```
        .read sql/4.S_calendar.sql
        ```

        ```sql
        SELECT * FROM calendar WHERE hours <> 24;
        ```

        *You should see* one row: Sunday, 25 October, with **25 hours**. The hour from 3 to 4 came twice in that night. On such a day, there are more bets than usual, and a job that starts at 03:30 on the local clock may run twice. In March, there's a day with 23 hours, and the job may not run at all. That's why jobs are planned in UTC.

        **Your turn.** Take the query for Priya again. In `per_day`, start with the calendar, like in the film: `FROM calendar AS c`, a `LEFT JOIN irish AS i`, and count `i.player_id`.

        *You should see* 39 days, and an average of 2.92. If it's 3.0, there's still a `count(*)` in `per_day`.

        Leave DuckDB with `.quit`, answer the question, and run the checks. They run your three files on other players, too.
    """),
    "objectives": [
        "**Step 1:** the bets of the six weeks are there.",
        "**Step 2:** the view `player_days` in `sql/4.S_days.sql` has one row for each player and day, on the player's own clock.",
        "**Step 3:** the view `streaks` in `sql/4.S_streaks.sql` finds all days in a row.",
        "**Step 4:** you know how many bonuses are missing.",
        "**Step 5:** the view `calendar` in `sql/4.S_calendar.sql` has every day, also the ones when nothing happened.",
    ],
    "check": checks.streaks_check,
    "questions": [
        {"id": "missing", "q": "Maya wants to pay the missing bonuses today. How many are there?",
         "options": ["42, the difference between the two totals", "51", "60", "561, because the old ones were all wrong"],
         "answer": 1,
         "explain": "51 are missing, and 9 were paid by mistake. 51 − 9 = 42, so the totals alone would have cost 9 players their bonus. When two totals are compared, mistakes in both directions hide each other.",
         "nudge": "Run the query with the `FULL JOIN` again, with `difference > 0`."},
        {"id": "hours", "q": "Sam says: \"Why so complicated? For Finland, I just add three hours to UTC.\" When does his report show wrong days?",
         "options": ["Never, Finland is always three hours ahead", "Only on 25 October, when the clocks change", "From the end of October to the end of March", "Only for bets between midnight and 03:00 in summer"],
         "answer": 2,
         "explain": "In winter, Finland is only two hours ahead. So every bet after 23:00 would land on the next day, for five months. And nobody would notice it in a test in July.",
         "nudge": "Look at the two bets of player 2077 again. How long does winter time last?"},
        {"id": "average", "q": "Why was the first average for Ireland too high (3.17, and not 2.92)?",
         "options": ["Some players were counted twice, because they had made more than one bet", "The days were in UTC, and Ireland has another time zone",
                     "`round` had rounded it up", "The three days without a player had no row, so `avg` divided by 36"],
         "answer": 3,
         "explain": "`avg` divides by the rows that it gets. A day without a row doesn't pull the average down, and nobody sees that it's missing. A line chart does the same: it simply draws a line over the hole.",
         "nudge": "How many days did the first query count, and how many are in the calendar?"},
    ],
    "hints": [
        {"cost": 1, "text": "In `sql/4.S_days.sql`, the joins are `JOIN players AS p ON p.player_id = b.player_id` and `JOIN countries AS c ON c.country = p.country`. In `sql/4.S_streaks.sql`, the two places are `day - n` and `player_id, island`. In `sql/4.S_calendar.sql`, they are `DATE '2026-11-08'` and `dayname(day)`."},
    ],
    "codex": {"title": "Streaks, time zones and calendars", "text": md("""
        **Days in a row (gaps and islands):** make one row for each day (`DISTINCT`), number the days with `row_number()`, and take the number away from the day. Days with the same difference are one streak. The same trick finds months in a row for a subscription, or holes in a list of numbers.

        | database | the name tag of a streak |
        |---|---|
        | DuckDB, Postgres | `day - CAST(row_number() OVER (…) AS INTEGER)` |
        | BigQuery | `DATE_SUB(day, INTERVAL n DAY)` |
        | Snowflake | `DATEADD(day, -n, day)` |

        **Time zones:** store moments in UTC (`TIMESTAMPTZ`), and turn them into days as late as possible, with the **name** of the zone: `CAST(ts AT TIME ZONE 'Europe/Helsinki' AS DATE)`. Never add the hours yourself, because summer and winter are different. Write next to every report whose day it shows.

        **Clocks:** in Europe, they change on the last Sunday in March (a day with 23 hours) and in October (25 hours). Plan jobs in UTC.

        **A calendar table** (date dimension) has one row for every day, often with the weekday, the month, holidays and the financial year. Start with it, and `LEFT JOIN` the facts, so that a day without facts is a 0 and not a hole. DuckDB and Postgres make the days with `generate_series`, and BigQuery with `GENERATE_DATE_ARRAY`.
    """)},
    "debrief": [
        ("maya", "51 bonuses are on their way, with a short \"sorry\" in Finnish. And the 9 that were too many? They can keep them. It was our mistake."),
        ("sam", "I've repaired the job. It was one word: `UTC`. The job did exactly what we had told it, for a year. That's why there was never an error."),
        ("priya", "And I've found three more reports without a calendar. In one of them, every empty Sunday was missing. No wonder that our Sundays looked so good!"),
        ("lena", "\"Find the longest streak\" comes up in many interviews. Most people know the trick with `row_number`. Ask \"in which time zone?\" before you write the first line, and they'll remember you."),
    ],
}
