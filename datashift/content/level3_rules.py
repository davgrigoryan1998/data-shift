"""Task 3.F: rules that live in the database: a trigger that writes a log, one that says no, an old stored procedure, and a materialized view.
It comes after the partitions (3.P). The deposits and their limits are made up, and stand in a schema of their own, `care`."""
from ..checks import level3_rules as checks
from ._md import md

RULES_TASK = {
    "id": "3.F",
    "added_later": True,
    "type": "field",
    "title": "A limit that nobody can skip",
    "skill": "SQL",
    "xp": 120,
    "coffee": 4,
    "story": [
        ("daniel", "Every player can set a daily limit for their deposits. That's the law, and it protects people. An inspector asked me today why player 42 suddenly had a limit of €5,000. I couldn't say who did that, or when."),
        ("sam", "The app writes every change into a log! But this one didn't come from the app. Somebody changed it in DBeaver, or with a script."),
        ("lena", "So put the rule in the one place where everybody has to pass: the database itself. It can write the log on its own, and it can say no."),
        ("sam", "There's already something like that in there. An old procedure from Viktor, who left three years ago. Nobody dares to touch it. 😬"),
    ],
    "body": md("""
        Until now, your database kept data, and your code did the work. But a database can also keep **code**: small programs that run inside it. You'll write two of them, repair an old one, and store a report that's ready before somebody asks. In many companies, especially older ones, a lot of the business lives in such code, and job ads call it "stored procedures".

        ## Step 1. A change without a trace

        A small program of the game writes the limits into your database, in a new schema `care`. Your other tables stay as they are. In the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

        ```
        python -m datashift.tools.limits
        ```

        *You should see:*

        ```
        Writing limits and deposits into your database. This takes some seconds …
        Done. There's a new schema with three tables and a procedure:
          care.limits          5,000 players, each with a daily limit
          care.deposits        275,505 deposits, from September to November 2026
          care.daily_totals    empty
          care.close_day       an old procedure
        ```

        Now do the same as the person that Daniel is looking for. In DBeaver, in an SQL editor:

        ```sql
        UPDATE care.limits SET daily_limit = 5000 WHERE player_id = 42;
        ```

        And look at this player:

        ```sql
        SELECT * FROM care.limits WHERE player_id = 42;
        ```

        *You should see* a limit of 5,000, and in `changed_at` still a day in August. The old limit is gone, and nothing says who changed it, or when. Sam's log is in the code of the app, and you went around it.

        ## Step 2. The database writes its own log

        In VS Code, create `sql/3.F_rules.sql`. First, a table for the log:

        ```sql
        CREATE TABLE IF NOT EXISTS care.limit_changes (
            change_id  integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            player_id  integer NOT NULL,
            old_limit  numeric(10,2) NOT NULL,
            new_limit  numeric(10,2) NOT NULL,
            changed_by text NOT NULL,
            changed_at timestamptz NOT NULL
        );
        ```

        Below it, a small program that writes one line into this table. In Postgres, a program is called a **function**:

        ```sql
        CREATE OR REPLACE FUNCTION care.log_limit() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            INSERT INTO care.limit_changes (player_id, old_limit, new_limit, changed_by, changed_at)
            VALUES (NEW.player_id, OLD.daily_limit, NEW.daily_limit, current_user, now());
            RETURN NEW;
        END;
        $$;
        ```

        **How to read it:**

        - `CREATE OR REPLACE`: if the function is already there, this version takes its place.
        - `plpgsql` is the language of Postgres for such programs: SQL, plus `IF`, loops and variables.
        - The two `$$` are quotes around the program. With `'`, you'd have trouble with every `'` inside.
        - `BEGIN` and `END` are only the start and the end of the program here. They have nothing to do with a transaction.
        - `OLD` is the row before the change, and `NEW` is the row after it.
        - `current_user` is the user of the connection, and `now()` is the time.
        - `RETURN NEW` gives the row back. A program for a trigger has to end like this.

        The function is there, but nobody calls it yet. That's the job of a **trigger**:

        ```sql
        CREATE OR REPLACE TRIGGER log_limit
        AFTER UPDATE ON care.limits
        FOR EACH ROW
        WHEN (OLD.daily_limit <> NEW.daily_limit)
        EXECUTE FUNCTION care.log_limit();
        ```

        **How to read it:** after every `UPDATE` of `care.limits`, for each row that was changed, if the limit is really a different one now, run `care.log_limit`.

        Save the file. Copy the three pieces into DBeaver and run them one after the other: select one from its first line to its last one, and press **Ctrl+Enter**. Then give player 42 the right limit back:

        ```sql
        UPDATE care.limits SET daily_limit = 50 WHERE player_id = 42;
        ```

        You wrote nothing into the log yourself. Look at it:

        ```sql
        SELECT player_id, old_limit, new_limit, changed_by FROM care.limit_changes;
        ```

        *You should see* one row: player 42, from 5,000 to 50, and the user from your `.env`. The game shows the way of a change, too:

        ```rules
        watch
        ```

        Run the same `UPDATE` once more. *You should see* `Updated Rows: 1`, but no second line in the log: 50 and 50 aren't different, so the `WHEN` says no.

        **And many rows at once?** Select these four lines together, and press **Alt+X**:

        ```sql
        BEGIN;
        UPDATE care.limits SET daily_limit = daily_limit / 2;
        SELECT count(*) FROM care.limit_changes;
        ROLLBACK;
        ```

        *You should see* 5,001. Your small program ran 5,000 times, once `FOR EACH ROW`. Then the `ROLLBACK` took everything back. Count again:

        ```sql
        SELECT count(*) FROM care.limit_changes;
        ```

        *You should see* 1. What a trigger writes belongs to the same transaction as the change. So the log can never say something that didn't happen.

        ## Step 3. A rule that says no

        Daniel gives you the rule: "A player can **lower** the limit at any time. But they can only **raise** it if the last change was at least 24 hours ago." So nobody raises their limit in a bad moment, in the middle of the night.

        Could a `CHECK` do that, like `CHECK (daily_limit > 0)`? No. A `CHECK` only sees the new row. This rule compares the new row with the old one, and that needs a trigger. Write its program at the end of `sql/3.F_rules.sql`:

        ```sql
        CREATE OR REPLACE FUNCTION care.guard_limit() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.daily_limit > OLD.daily_limit AND OLD.changed_at > now() - interval '24 hours' THEN
                RAISE EXCEPTION 'Player % has to wait: the last change was less than 24 hours ago', NEW.player_id;
            END IF;
            NEW.changed_at := now();
            RETURN NEW;
        END;
        $$;
        ```

        **How to read it:**

        - `IF … THEN … END IF;`: what's between them only happens if both conditions are true.
        - `RAISE EXCEPTION` stops everything with an error. The `%` in the text is a gap, and `NEW.player_id` fills it.
        - `NEW.changed_at := now();` writes the time into the row, before it's saved. With `:=`, you give something a value.

        **Your turn.** The trigger is missing. Write it below the function. It looks like the one from step 2, but three things are different: its name is `guard_limit`, it calls `care.guard_limit()`, and it has to run **before** the row is saved, so that it can still change the row or say no.

        Save the file, and run both pieces in DBeaver. Now try it with player 77, who has a limit of 100. First lower it:

        ```sql
        UPDATE care.limits SET daily_limit = 20 WHERE player_id = 77;
        ```

        *You should see* that this works. A minute later, the player wants more:

        ```sql
        UPDATE care.limits SET daily_limit = 500 WHERE player_id = 77;
        ```

        *You should see* your own error:

        ```
        ERROR: Player 77 has to wait: the last change was less than 24 hours ago
        ```

        And player 78, whose last change was in August, may raise it:

        ```sql
        UPDATE care.limits SET daily_limit = 80 WHERE player_id = 78;
        ```

        ```rules
        watch
        ```

        *You should see* `guard_limit` before the table and `log_limit` after it. The log has three lines. The change that was refused isn't there, because nothing happened.

        **Did 500 work?** Then the picture shows no trigger before the table. Is there `BEFORE UPDATE` in your second trigger, and did you run it?

        ## Step 4. Viktor's procedure

        Every morning, a job adds up the deposits of the day before. It calls a **stored procedure**: a program in the database that you start yourself, with `CALL`. Viktor wrote it, and he's not here any more. So do what you'd do at work: read it first. The database still has the text:

        ```sql
        SELECT pg_get_functiondef('care.close_day'::regproc);
        ```

        Click on the result and press **F7**. A panel opens next to it and shows the whole text. *You should see:*

        ```
        CREATE OR REPLACE PROCEDURE care.close_day(IN the_day date)
         LANGUAGE plpgsql
        AS $procedure$
        BEGIN
            -- Viktor, 2021: DON'T RUN THIS TWICE!!!
            INSERT INTO care.daily_totals (day, player_id, euros)
            SELECT paid_on, player_id, sum(amount)
            FROM care.deposits
            WHERE paid_on = the_day
            GROUP BY paid_on, player_id;
        END;
        $procedure$
        ```

        **How to read it:** `the_day` is a gap that you fill when you call it, like the parameter of a function in Python. `$procedure$` is the same kind of quotes as `$$`, with a word in it.

        Now do what the comment says you shouldn't. Run the first line twice, and then the query:

        ```sql
        CALL care.close_day('2026-11-30');
        ```

        ```sql
        SELECT count(*) AS rows, sum(euros) AS euros
        FROM care.daily_totals
        WHERE day = '2026-11-30';
        ```

        *You should see* 4,496 rows and €342,392. Everything is there twice. You know this from task 3.3: a job must be safe to repeat.

        And there's a second mistake. The payment provider says that €162,666 really arrived on this day. Half of your number is €171,196, and that's still too much. Look at the deposits:

        ```sql
        SELECT status, count(*) AS deposits, sum(amount) AS euros
        FROM care.deposits
        WHERE paid_on = '2026-11-30'
        GROUP BY status;
        ```

        *You should see* two kinds. Viktor's procedure counts both of them.

        **Your turn.** Create `sql/3.F_close_day.sql`. Start with `CREATE OR REPLACE PROCEDURE care.close_day(the_day date)`, take the rest from Viktor's text, and repair both mistakes:

        1. First delete what's already in `care.daily_totals` for `the_day`. Then a second run starts from zero, too.
        2. Only count the deposits that were really paid.

        Run your file in DBeaver, and then the `CALL` from above two or three times. *You should see* 2,178 rows and €162,666, every time.

        **Why a file?** You could repair it directly in the database. But the database only keeps the newest version. In your file, Git knows every version, and a colleague can read your change before it runs.

        ## Step 5. A report that's ready before you ask

        Daniel wants to see for each day how many players have reached their limit. Run this, and look at the time below the result:

        ```sql
        SELECT d.day,
               count(*) AS players,
               sum(d.euros) AS euros,
               count(*) FILTER (WHERE d.euros >= l.daily_limit) AS at_limit
        FROM (
            SELECT paid_on AS day, player_id, sum(amount) AS euros
            FROM care.deposits
            WHERE status = 'paid'
            GROUP BY paid_on, player_id
        ) AS d
        JOIN care.limits AS l ON l.player_id = d.player_id
        GROUP BY d.day
        ORDER BY d.day;
        ```

        **How to read it:** the inner query adds up the deposits for each player and day. The outer one counts the players of a day, and `FILTER` only counts the ones whose deposits have reached the limit.

        *You should see* 91 days, after a moment: about half a second. At work, with a thousand times more deposits, it's minutes, and Daniel opens this page ten times a day.

        A normal **view** wouldn't help. It only keeps the text of a query, and runs it again every time. A **materialized view** keeps the **result**. Create `sql/3.F_report.sql`. Write this line, and behind it the whole query from above:

        ```sql
        CREATE MATERIALIZED VIEW care.limit_report AS
        ```

        Save it, run it in DBeaver, and ask for the newest days:

        ```sql
        SELECT * FROM care.limit_report ORDER BY day DESC LIMIT 3;
        ```

        *You should see* three days after some milliseconds. But it has a price. It's 1 December now, and player 7 pays something in:

        ```sql
        INSERT INTO care.deposits (player_id, amount, status, paid_on)
        VALUES (7, 10, 'paid', '2026-12-01');
        ```

        Ask the report again. *You should see* the same three days as before. Here are both, side by side:

        ```rules
        report
        ```

        The report only knows what was there when it was made. This brings it up to date:

        ```sql
        REFRESH MATERIALIZED VIEW care.limit_report;
        ```

        *You should see* 1 December in the report now, and in the picture.

        **Your turn.** While a `REFRESH` runs, nobody can read the report: it locks the view. With the word `CONCURRENTLY`, people can go on reading the old numbers until the new ones are ready. Try it:

        ```sql
        REFRESH MATERIALIZED VIEW CONCURRENTLY care.limit_report;
        ```

        *You should see* an error. Postgres wants to compare old and new rows, so it needs a column that's different in every row, and a unique index on it. Which column is that? Write the `CREATE UNIQUE INDEX … ON care.limit_report (…);` at the end of `sql/3.F_report.sql`. You know indexes from task 3.E. Run it, and try the `REFRESH` again. *You should see* no error.

        ## Step 6. When is this a good idea?

        | You need | Take |
        |---|---|
        | a rule about one row: "a limit is never below zero" | a `CHECK` |
        | a rule that nobody may go around, or a log of every change | a trigger |
        | several steps that always belong together, close to the data | a procedure |
        | a slow question that many people ask, and "from this morning" is fine | a materialized view |
        | the daily work of a data team: cleaning, joining, reports | Python or dbt, which you'll meet in Level 5 |

        **Be careful with triggers.** Nobody sees them in the `UPDATE` itself. A colleague changes one row, something happens in another table, and they search for hours. And if a job changes a million rows, your small program runs a million times. So keep triggers few and short, and write down that they exist.

        **They aren't a wall, either.** Somebody who owns the table can switch a trigger off. In Level 8, you'll give people only the rights that they need.

        Many teams now move old procedures into dbt: one file for each table, with tests and with Git. If a job ad talks about "migrating stored procedures", this is the work. Your first step would be the one from step 4: read it, and find out what it really does.

        Now run the checks. The game looks at your tables, and it tries your three files in a small empty database of its own. Did DBeaver show you an error? [Paste it here](#error).
    """),
    "objectives": [
        "**Step 2:** `sql/3.F_rules.sql` writes every change of a limit into `care.limit_changes`.",
        "**Step 3:** nobody can raise a limit in the first 24 hours after a change. Lowering it always works.",
        "**Step 4:** `sql/3.F_close_day.sql` has a procedure that can run again, and counts only paid deposits.",
        "**Step 5:** `sql/3.F_report.sql` stores the report, and people can read it during a refresh.",
    ],
    "check": checks.rules_check,
    "questions": [
        {"id": "undo", "q": "An `UPDATE` in a transaction changes 3,000 limits. Then comes an error, and everything is rolled back. How many new lines are in `care.limit_changes`?",
         "options": ["3,000, because the trigger ran for every row", "1, because it was one `UPDATE`", "None, because the log belongs to the same transaction", "3,000, and 3,000 more for the way back"],
         "answer": 2,
         "explain": "The trigger did run 3,000 times. But what it wrote is part of the same transaction, so the `ROLLBACK` takes it back, too.",
         "nudge": "What did you count after the `ROLLBACK`?"},
        {"id": "before", "q": "You write `AFTER UPDATE` in the trigger `guard_limit` by mistake. Player 77 lowers the limit, and raises it a minute later. What happens?",
         "options": ["The raise works: the new `changed_at` was never saved, so the last change still seems to be in August", "The raise stops with the error, because the program is still the same one", "Already the lower limit stops with an error, because the row is saved twice", "The raise works, but the log gets two lines for it"],
         "answer": 0,
         "explain": "After the row is saved, a change of `NEW` does nothing, and there's no error about it. That's why you try both: what should work, and what shouldn't.",
         "nudge": "The program changes the row, too. When is it too late for that?"},
        {"id": "only_there", "q": "A colleague repaired a procedure directly in the database, and the repair was wrong. There's no file. What's the problem now?",
         "options": ["Postgres deletes a procedure after an error", "Nobody can read a procedure after it's been changed", "The procedure can't be replaced a second time", "The old version is gone, and nobody can see what was changed"],
         "answer": 3,
         "explain": "`CREATE OR REPLACE` throws the old text away. In Git, you'd compare both versions, and go back in a minute.",
         "nudge": "How many versions of a procedure does the database keep?"},
        {"id": "six", "q": "A job refreshes the report every morning at 6:00. A deposit of €100 arrives at 10:00. What does the report show at 11:00?",
         "options": ["The new deposit, because a view always reads the tables", "The numbers from 6:00, without the deposit", "An error, because the numbers are too old", "The new deposit, but only if there's a unique index"],
         "answer": 1,
         "explain": "A materialized view keeps a result. Until the next `REFRESH`, it doesn't look at the tables. So write next to such a report how old it is.",
         "nudge": "What did the picture show after the deposit of player 7?"},
    ],
    "hints": [
        {"cost": 1, "text": "The trigger of step 3: `CREATE OR REPLACE TRIGGER guard_limit BEFORE UPDATE ON care.limits FOR EACH ROW WHEN (OLD.daily_limit <> NEW.daily_limit) EXECUTE FUNCTION care.guard_limit();`. In step 4, the first statement after `BEGIN` is `DELETE FROM care.daily_totals WHERE day = the_day;`."},
    ],
    "codex": {"title": "Code inside the database", "text": md("""
        A database can keep small programs.

        **Function:** gives a value back, and you use it in a query. **Procedure:** does some work, and you start it with `CALL`. **Trigger:** starts a function by itself when a row changes. `BEFORE` can still change the row or refuse it, and `AFTER` is good for a log. `OLD` and `NEW` are the row before and after.

        **Materialized view:** the stored result of a query. It's fast to read, and as old as its last `REFRESH`. With a unique index, `REFRESH … CONCURRENTLY` doesn't stop the readers.

        **What's good:** nobody can go around it, and the data doesn't have to travel. **What's bad:** it's easy to forget that it's there, and it's hard to test. A trigger for each row makes big loads slow. So keep the code in files, in Git, and keep triggers short.
    """)},
    "debrief": [
        ("daniel", "The inspector wrote one sentence: \"Please show me every change of a limit in the last week.\" I sent one query, with names and times. She has never answered so fast."),
        ("sam", "A player tried to raise their limit at three in the morning, four times. Your rule said no, four times. I think that's the most useful error we've ever had."),
        ("lena", "And Viktor's procedure is in Git, with your name on the change. Most people are afraid of old code like this. You read it, tried it, and repaired it. That's what companies pay for."),
    ],
}
