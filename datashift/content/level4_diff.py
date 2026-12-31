"""Task 4.D: is the new report the same as the old one? UNION ALL, EXCEPT and FULL JOIN, on a query that an AI assistant has written.
It comes after the cohorts (4.4), because the player then knows CTEs and joins well enough to read somebody else's query."""
from ..checks import level4_diff as checks
from ..tools.two_reports import ASSISTANT
from ._md import md

DIFF_TASK = {
    "id": "4.D",
    "added_later": True,
    "type": "field",
    "title": "The same, only faster?",
    "skill": "SQL",
    "xp": 110,
    "coffee": 4,
    "sample": "reports",
    "story": [
        ("priya", "You know the monthly report for Finance, the one from the old system? It takes 40 minutes. My AI assistant has written it again for the warehouse, and now it takes one second! Same number of players, and 99.99% of the money. Can we switch the old one off today? 🎉"),
        ("maya", "We pay taxes with this report. What happened to the other 0.01%?"),
        ("priya", "The assistant says it's rounding."),
        ("lena", "Then it can surely show us which players were rounded. 🙂 Please compare the two, player by player. If you can explain every difference, we switch today."),
    ],
    "body": md("""
        When a report moves from an old system to a new one, people call it a **migration**. Writing the new query is the small part. The big part is to prove that it's right. It's the same when you tidy up an old query, or when an AI assistant writes one for you: it looks good, it runs, and somebody still has to know if the numbers are right. In this task, that's you.

        These are Maya's rules for the report:

        | column | the rule |
        |---|---|
        | `player_id` | one row for each player with at least one bet in November 2026 |
        | `country` | from the table `players`. If we don't know it, the word `unknown` |
        | `bets`, `staked`, `paid_out` | how many bets, the sum of the stakes, and the sum of the payouts |

        - Cancelled bets don't count.
        - November goes from the first second of 1 November to the last second of 30 November. All times are in UTC.
        - When a player deletes their account, their row in `players` is gone. Their bets still count.
        - Each row in `web_bets` and `app_bets` is one bet. A bet has no number of its own there. So if somebody plays twice in the same second, two rows look exactly the same, and they're still two bets.

        ## Step 1. Get both reports

        A small program of the game writes the old report and all the bets into a file of their own. So nothing can happen to your warehouse. Run it in the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

        ```
        python -m datashift.tools.two_reports
        ```

        *You should see:*

        ```
        Writing both reports to data/two_reports.duckdb …
        Done. These tables are in it:
          old_report     1,214 players, from the old system, written on 1 December at 06:00
          web_bets       5,701 bets from the website
          app_bets       8,274 bets from the app
          players        1,293 players with their country
        ```

        Now open this file with DuckDB, in the same terminal. Let it stay open for the whole task:

        ```
        duckdb data/two_reports.duckdb
        ```

        ```sql
        SELECT * FROM old_report LIMIT 5;
        ```

        *You should see* five players with their country, their bets and two sums. That's the report that Finance has trusted for years.

        ## Step 2. The new report, and the quick look

        This is the query from Priya's assistant. In VS Code, create `sql/4.D_new_report.sql` and paste it:

        ```sql
        ASSISTANT
        ```

        **How to read it:** first, it puts the bets of the website and of the app together. Then it gives each bet the country of its player, takes the bets of November (`BETWEEN a AND b` means: from a to b, and both ends are included), and makes one row for each player. `CREATE OR REPLACE TABLE … AS` saves the result as the table `new_report`. If the table is there already, it's made again, so you can run the file as often as you like.

        Does something in it look wrong to you? Maybe, maybe not. Run it at the DuckDB prompt:

        ```
        .read sql/4.D_new_report.sql
        ```

        Now do what Priya did, and compare the totals:

        ```sql
        SELECT 'old' AS report, count(*) AS players, sum(bets) AS bets, sum(staked) AS staked
        FROM old_report
        UNION ALL
        SELECT 'new', count(*), sum(bets), sum(staked)
        FROM new_report;
        ```

        *You should see:*

        ```
        ┌─────────┬─────────┬────────┬───────────────┐
        │ report  │ players │  bets  │    staked     │
        ├─────────┼─────────┼────────┼───────────────┤
        │ old     │    1214 │  12333 │     171491.00 │
        │ new     │    1214 │  12324 │     171470.00 │
        └─────────┴─────────┴────────┴───────────────┘
        ```

        **How to read it:** `UNION ALL` puts the rows of the second query under the rows of the first one. A join makes a table wider, and this makes it longer. And yes, Priya is right: the number of players is the same, and €21 of €171,491 are missing.

        There's also `UNION`, without the `ALL`. It does one thing more. Press the button, and watch what happens to Malta and Finland. (The film plays on two small reports with four players each.)

        ```sql watch
        SELECT country FROM old_report
        UNION
        SELECT country FROM new_report;
        ```

        For a list of countries, that's just right.

        ## Step 3. Take away what's the same

        A total is one number for 1,214 players. It can't tell you if each of them is right. For that, there's `EXCEPT`: it takes the rows of the first query, and throws out all the ones that are in the second query, too. What's left is different.

        ```sql watch
        SELECT * FROM old_report
        EXCEPT
        SELECT * FROM new_report;
        ```

        Now with the real reports. You don't want to see all the rows, only how many there are:

        ```sql
        SELECT count(*) AS different
        FROM (
            SELECT * FROM old_report
            EXCEPT
            SELECT * FROM new_report
        );
        ```

        *You should see* `568`. The total was right to 99.99%, but almost **half of the players** have a wrong row!

        How can that be? Some players have too much in the new report, and others have too little. In the total, that nearly disappears. In the picture, it doesn't:

        ```players
        assistant
        ```

        The picture works because the game compares the reports for you. At work, nobody does that. So now you write it yourself.

        ## Step 4. Which players, and what's different?

        `EXCEPT` says *that* a row is different, but not *where*. For that, put both reports next to each other, with a `FULL JOIN`. It keeps the players who are only in the old report, and the ones who are only in the new one:

        ```sql watch
        SELECT o.player_id AS old_id, n.player_id AS new_id,
               o.bets AS old_bets, n.bets AS new_bets
        FROM old_report o
        FULL JOIN new_report n ON n.player_id = o.player_id;
        ```

        With a `LEFT JOIN`, player 5 wouldn't be there. You'd never hear about players that the new report has invented.

        Create `sql/4.D_compare.sql` in VS Code:

        ```sql
        CREATE OR REPLACE VIEW differences AS
        SELECT coalesce(o.player_id, n.player_id) AS player_id,
               CASE WHEN n.player_id IS NULL THEN 'missing'
                    WHEN o.player_id IS NULL THEN 'extra'
                    ELSE 'changed' END AS what,
               o.bets AS old_bets,     n.bets AS new_bets,
               o.staked AS old_staked, n.staked AS new_staked
        FROM old_report o
        FULL JOIN new_report n ON n.player_id = o.player_id
        WHERE o.player_id IS NULL
           OR n.player_id IS NULL
           OR o.bets <> n.bets
           OR o.staked <> n.staked;
        ```

        **How to read it:**

        - A **view** is a query with a name. It keeps no rows. Each time you ask it, it runs again, so it always shows the newest `new_report`.
        - `coalesce(a, b)` takes the first value that isn't `NULL`. A player who is only in one report has their number on only one side.
        - `CASE` gives each difference a name: `missing` in the new report, `extra` there, or `changed`.
        - `WHERE` keeps a player if they're only on one side, or if one of the numbers is different (`<>` means "is not equal to").

        Run the file, and count:

        ```
        .read sql/4.D_compare.sql
        ```

        ```sql
        SELECT what, count(*) AS players FROM differences GROUP BY what ORDER BY what;
        ```

        *You should see* 524 `changed`, 24 `extra` and 24 `missing`. (24 too many and 24 too few: that's why the number of players looked right.)

        But wait. `EXCEPT` found 568 rows of the old report that aren't in the new one. In your list, that should be `changed` and `missing` together: 524 + 24 = 548. So 20 players are hiding from you.

        **Your turn.** The view doesn't compare all the columns yet. Add two more lines to the `WHERE`, one for `paid_out` and one for `country`. The semicolon has to stay at the very end. Run the file again, and count.

        *You should see* 538 `changed`. With the 24 `missing`, that's 562, and still not 568. Six players are left, and they have to do with the country.

        This film shows the reason. Look at player 4 when it comes to `WHERE`:

        ```sql watch
        SELECT o.player_id, o.country AS old_country, n.country AS new_country
        FROM old_report o
        JOIN new_report n ON n.player_id = o.player_id
        WHERE o.country <> n.country;
        ```

        **How to read it:** `NULL` means "we don't know". Is `unknown` different from something that we don't know? The database can't say yes, so the row isn't shown. For comparing, there's a better word: `IS DISTINCT FROM`. It treats `NULL` like a normal value and always says yes or no.

        Change the line for the country to `OR o.country IS DISTINCT FROM n.country`, run the file, and count again.

        *You should see* 544 `changed`, 24 `extra` and 24 `missing`. 544 + 24 = 568. Now two different ways give the same number, so you can trust your list.

        ## Step 5. The first reason, together

        592 differences aren't 592 mistakes. Mostly, there are only a few reasons, and each one makes hundreds of differences. Don't stare at the query. Take **one** player, and look at their bets.

        Start with the `extra` ones, because they're the strangest: why does the new report have players that the old one doesn't have?

        ```sql
        SELECT * FROM differences WHERE what = 'extra' ORDER BY new_bets, player_id LIMIT 5;
        ```

        *You should see* player 1042 at the top, with one bet.

        And this query shows all bets of one player:

        ```sql
        SELECT * FROM web_bets WHERE player_id = 1042
        UNION ALL
        SELECT * FROM app_bets WHERE player_id = 1042
        ORDER BY placed_at;
        ```

        *You should see* one bet on tennis, and its status is `cancelled`. Maya's rule says that cancelled bets don't count. The assistant's query doesn't look at the status at all!

        Add the rule to `sql/4.D_new_report.sql`, as a second line of the `WHERE`:

        ```sql
          AND b.status <> 'cancelled'
        ```

        Then do these two things. They're your loop for the rest of the task:

        ```
        .read sql/4.D_new_report.sql
        ```

        ```sql
        SELECT what, count(*) AS players FROM differences GROUP BY what ORDER BY what;
        ```

        *You should see* 352 `changed`, 25 `missing`, and no `extra` anymore. One reason less, and 215 players are right again.

        ## Step 6. Your turn: the other reasons

        **Your turn.** There are three more reasons in this query. Find them the same way:

        1. Take a player with few bets from `differences`. The `missing` ones are easier than the `changed` ones, so start there: `WHERE what = 'missing' ORDER BY old_bets`.
        2. Look at all their bets, with the query from step 5.
        3. Which bet does the new report not count? What's special about it? Look at the rules, too.
        4. Which line of the new query does that? Change **only that**, run your loop, and see if the numbers go down.

        One warning: not all of the missing players are missing for the same reason. And one good idea: when you think that you know the reason, look at a second player before you change anything.

        This picture follows your file. Save it in VS Code, come back to this page, and watch the squares:

        ```players
        own
        ```

        *You should see* fewer differences with every reason that you find. If there are more of them, take back your last change. You're ready when exactly **3** players are left, all of them `changed`.

        And what if some players only move from `missing` to `changed`? Then you're halfway: they're in the report now, but something in their row is still wrong. Compare the country, too.

        ## Step 7. The last three

        Look at the bets of these three players, one after the other, with the query from step 5. Compare them with their row in `differences`. Each of them has a bet that the old report counts and the new one doesn't. Look at the column `changed_at` of this bet, and think of the first line of step 1: when was the old report written?

        So who is right? Don't change your query to make these three disappear. If you can explain a difference, it may stay.

        Leave DuckDB with `.quit`, answer the questions, and run the checks. They run your two files on other bets, too.
    """).replace("ASSISTANT\n", ASSISTANT),
    "objectives": [
        "**Step 1:** both reports are there.",
        "**Step 4:** the view `differences` in `sql/4.D_compare.sql` finds every player who is different, also if there's a `NULL`.",
        "**Steps 5 and 6:** `sql/4.D_new_report.sql` follows all of Maya's rules.",
        "**Step 7:** you can explain the last three differences.",
    ],
    "check": checks.two_reports,
    "questions": [
        {"id": "total", "q": "The assistant wrote: \"The totals are 99.99% the same. The rest is rounding.\" What was it really?",
         "options": ["Rounding: with 12,000 bets in one report, some cents are always lost",
                     "Some bets were missing, others were too many, and that hid the mistakes",
                     "The old system: it had counted the stakes of all the cancelled bets, too",
                     "The bets of the website and of the app were in the wrong order"],
         "answer": 1,
         "explain": "Hundreds of cancelled bets made the total bigger, and the lost bets made it smaller. A total can only prove that something is wrong. It can't prove that everything is right.",
         "nudge": "Your list had `missing` and `extra` players. What does each of them do to the total?"},
        {"id": "union", "q": "Marketing needs all countries that are in `players` or in a partner's table, each country once. Which word do you write between the two queries?",
         "options": ["`UNION ALL`", "`EXCEPT`", "`UNION`", "`FULL JOIN`"],
         "answer": 2,
         "explain": "Here, throwing away repeated rows is exactly what you want. For bets, it was a mistake: two bets in the same second are two bets. So always ask if a repeated row means something.",
         "nudge": "Think of the film above. What happened to Malta and Finland?"},
        {"id": "three", "q": "Three players are still different. What do you tell Maya?",
         "options": ["The new report is still wrong for three players, so for now we have to keep the old system",
                     "I've added the three bets by hand, so now both reports are the same",
                     "Three of 1,214 players is so little that nobody needs to know about it",
                     "Both were right on their day: three bets were cancelled after the old report was written"],
         "answer": 3,
         "explain": "Data goes on changing after a report is written. In a real migration, you'd name these three players in your message. A difference with a reason is fine, and a difference without one isn't.",
         "nudge": "Compare `changed_at` of these bets with the time in step 1, when the old report was written."},
    ],
    "hints": [
        {"cost": 1, "text": "The three reasons are in three lines of the query. The end of the month: which bets of 30 November does `BETWEEN … AND '2026-11-30'` take? A date without a time means midnight, at the **start** of the day. The word between the two tables: think of the film in step 2. And the join with `players`: what happens to a bet if there's no row for its player, and what's the country then?"},
    ],
    "codex": {"title": "Is the new version the same?", "text": md("""
        Equal totals prove nothing: too much here and too little there hide each other. Compare **row by row**.

        - `old EXCEPT new` shows the rows that are only in the first one. Do it in both directions.
        - A `FULL JOIN` on the key shows which side is missing, and which column is different. Compare with `IS DISTINCT FROM`, because `<>` doesn't see a `NULL`.
        - Both ways have to find the same number of rows.

        Then look for **reasons**, not for rows: take one small example, find its reason, change one thing, count again. What's left at the end needs an explanation, for example data that changed between the two reports.

        `UNION ALL` puts rows under each other. `UNION` also throws away repeated rows, which is right for a list and wrong for counting.

        Did an AI assistant write the query? The comparison doesn't care who wrote it. That's why it's worth more than the query.
    """)},
    "debrief": [
        ("maya", "So the old report was right on 1 December, and the new one is right today. And I have three names with a reason. That's the first time somebody has moved a report and I could sleep. 😌"),
        ("priya", "\"It's rounding.\" I'll never believe that sentence again. Next time, I'll ask for the list first."),
        ("lena", "An assistant writes a query in ten seconds. Knowing if it's right is the job. Remember this one for interviews: \"How did you make sure that the new numbers were correct?\" Now you have a true story for it."),
    ],
}
