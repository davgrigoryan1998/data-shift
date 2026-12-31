"""Task 3.T: transactions and locks in Postgres, with two real psql terminals next to each other. It comes after the indexes (3.E):
the player knows the database well by now, and the loads of this level run next to an app that writes all the time."""
from ..checks import level3_locks as checks
from ._md import md

LOCK_TASK = {
    "id": "3.T",
    "added_later": True,
    "type": "field",
    "title": "Nobody gets paid twice",
    "skill": "Reliability",
    "xp": 120,
    "coffee": 4,
    "story": [
        ("sam", "We had a bad Saturday. The bonus job stopped in the middle, so I started it again. And now some players have their bonus **twice**, and others got nothing. 😱"),
        ("maya", "And at the same time, nobody could open their wallet for 40 minutes. I only looked at some numbers that evening, I swear!"),
        ("lena", "Both have the same reason: many programs work in one database at the same time. There's a tool for that, and it's older than all of us. It's called a **transaction**."),
        ("lena", "Open two terminals and play both sides yourself. After that, you'll write a job that pays each bonus exactly once, even if it crashes."),
    ],
    "body": md("""
        Until now, you were alone in your database. In a company, hundreds of programs write at the same time, and every one of them can crash. In this task, you play two of them at once, and you see in a live picture who waits for whom. "What is a transaction?" and "What is a deadlock?" are two of the most popular questions in job interviews.

        ## Step 1. Two terminals

        A small program of the game writes made-up wallets into your database, in a new schema `wallet`. Your other tables stay as they are. In the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

        ```
        python -m datashift.tools.wallets
        ```

        *You should see:*

        ```
        Writing the wallets into your database …
        Done. There's a new schema with two tables:
          wallet.accounts    402 wallets
          wallet.payouts     160 old bonuses, and 373 that are waiting (€4,680)
        ```

        Today you don't use DBeaver first, but `psql`, the terminal of Postgres itself. It's already in your container. Start it:

        ```
        docker compose exec -e PGAPPNAME=A db psql -U playline -d playline -P pager=off -v PROMPT1='A%x> '
        ```

        **How to read it:** `docker compose exec db` runs a program inside the container `db`, and the program is `psql`. `-U` is the user and `-d` the database, the same ones as in your `.env`. The rest is for this task: it gives this window the name **A**, so you never mix up the two.

        *You should see* the version of Postgres, and then `A> `. Now it waits for SQL.

        Open a second terminal **next to** the first one: click on the first one and press **Ctrl+Shift+5** (Split Terminal). There, start the same with the name **B**:

        ```
        docker compose exec -e PGAPPNAME=B db psql -U playline -d playline -P pager=off -v PROMPT1='B%x> '
        ```

        *You should see* `B> `. From now on, this page says before each command where it belongs: **in A** or **in B**. Put this page next to VS Code, because the picture shows at every moment what happens in the database:

        ```locks
        ```

        *(Plan B, Postgres on Windows: write `$env:PGAPPNAME='A'` first, and then `psql` with the same options, but with your own user after `-U`.)*

        ## Step 2. All or nothing

        Mia sends Leo 30 euros. That's two changes: Mia has less, and Leo has more. If the program crashes between them, 30 euros are gone. So you put both into one **transaction**. It starts with `BEGIN`.

        **In A**, one line after the other:

        ```sql
        BEGIN;
        UPDATE wallet.accounts SET balance = balance - 30 WHERE account_id = 1;
        ```

        *You should see* `UPDATE 1`, and a new prompt: `A*> `. The star means: a transaction is open.

        **In B**, look at the two wallets:

        ```sql
        SELECT * FROM wallet.accounts WHERE account_id <= 2 ORDER BY account_id;
        ```

        *You should see* that Mia still has 100.00. What A does is a secret until the end. Nobody ever sees a half-finished payment.

        **In A**, finish it:

        ```sql
        UPDATE wallet.accounts SET balance = balance + 30 WHERE account_id = 2;
        COMMIT;
        ```

        `COMMIT` saves both changes at the same moment. Ask again in B (the **arrow up** key brings the last query back). *You should see* 70.00 for Mia, and 80.00 for Leo.

        **And if something goes wrong?** Leo wants to send Mia 500 euros, and he doesn't have them. **In A:**

        ```sql
        BEGIN;
        UPDATE wallet.accounts SET balance = balance + 500 WHERE account_id = 1;
        UPDATE wallet.accounts SET balance = balance - 500 WHERE account_id = 2;
        ```

        *You should see* an error in the last line: the rule `balance >= 0` says no. The prompt is `A!> ` now. The transaction is broken, and until its end, Postgres refuses everything else. End it, and look:

        ```sql
        COMMIT;
        SELECT * FROM wallet.accounts WHERE account_id <= 2 ORDER BY account_id;
        ```

        *You should see* that Postgres answers your `COMMIT` with the word `ROLLBACK`: it has thrown everything away. Mia still has 70.00. Without `BEGIN`, each line would have been saved on its own, and she would have 500 euros that nobody paid.

        ## Step 3. Two at the same moment

        Mia has 70 euros. She wins 50, and in the same second, she plays for 20. Two programs change her wallet, and both do it the way most people write it in Python: **read, calculate, write**.

        | | in A: she wins 50 | in B: she plays for 20 |
        |---|---|---|
        | 1 | `BEGIN;` | |
        | 2 | `SELECT balance FROM wallet.accounts WHERE account_id = 1;` | |
        | 3 | | `BEGIN;` |
        | 4 | | `SELECT balance FROM wallet.accounts WHERE account_id = 1;` |

        *You should see* 70.00 in both windows. A calculates 70 + 50 = 120. B calculates 70 − 20 = 50.

        Now both write. **In A:**

        ```sql
        UPDATE wallet.accounts SET balance = 120 WHERE account_id = 1;
        ```

        **In B:**

        ```sql
        UPDATE wallet.accounts SET balance = 50 WHERE account_id = 1;
        ```

        *You should see* nothing at all in B! It's not broken: **it waits**. A has changed this row and isn't ready yet, so the row is locked for everyone who wants to change it, too. Look at the picture:

        ```locks
        ```

        Write `COMMIT;` in A. B goes on in the same moment. Then write `COMMIT;` in B, and look at the wallets.

        *You should see* 50.00. It should be 100! The 50 euros that Mia won are gone, and there was no error. That's a **lost update**: B calculated with a number that was already old.

        **The repair:** let the database calculate. Try it with the same two programs. **In A:**

        ```sql
        BEGIN;
        UPDATE wallet.accounts SET balance = balance + 50 WHERE account_id = 1;
        ```

        **In B**, and it waits again:

        ```sql
        UPDATE wallet.accounts SET balance = balance - 20 WHERE account_id = 1;
        ```

        Write `COMMIT;` in A, and look at the wallets. *You should see* 80.00, and 50 + 50 − 20 is 80. After waiting, B took the new balance, not the old one.

        Sometimes the calculation is too difficult for SQL, and you have to read first. Then write `SELECT … FOR UPDATE`. It locks the row while you read it, so the second program already waits at its `SELECT`.

        ## Step 4. A deadlock

        Mia sends Leo one euro, and Leo sends Mia one. Write the lines in exactly this order:

        | | where | what |
        |---|---|---|
        | 1 | A | `BEGIN;` |
        | 2 | A | `UPDATE wallet.accounts SET balance = balance - 1 WHERE account_id = 1;` |
        | 3 | B | `BEGIN;` |
        | 4 | B | `UPDATE wallet.accounts SET balance = balance - 1 WHERE account_id = 2;` |
        | 5 | A | `UPDATE wallet.accounts SET balance = balance + 1 WHERE account_id = 2;` |
        | 6 | B | `UPDATE wallet.accounts SET balance = balance + 1 WHERE account_id = 1;` |

        After line 5, A waits for B. After line 6, B waits for A, too. Nobody can ever go on. *You should see* an error in one of the two windows, about one second later:

        ```
        ERROR:  deadlock detected
        DETAIL:  Process 97 waits for ShareLock on transaction 752; blocked by process 96.
        Process 96 waits for ShareLock on transaction 753; blocked by process 97.
        ```

        Postgres notices the circle and stops one of the two, so that the other one can go on. (Your numbers are different.) Write `ROLLBACK;` in both windows.

        **How to avoid it:** always lock the rows in the same order, for example the smaller number first. Then the second program waits at its first line, and there's no circle. And because it can still happen, a good job simply tries again after this error.

        ## Step 5. The window that nobody closed

        Now you find out what happened to Maya on Saturday. She only looked at some numbers. **In A:**

        ```sql
        BEGIN;
        SELECT count(*) FROM wallet.payouts;
        ```

        Then she went to dinner. Her transaction is still open. In the meantime, Sam wants to add a column. **In B:**

        ```sql
        ALTER TABLE wallet.payouts ADD COLUMN note text;
        ```

        *You should see* that B waits. To change the form of a table, Postgres needs the table for itself, and A still has it in its hand, even if A only reads.

        And now a player opens the app. That's you, **in DBeaver**, in an SQL editor:

        ```sql
        SELECT * FROM wallet.payouts LIMIT 5;
        ```

        *You should see* a clock that runs and no result. **A simple `SELECT` hangs!** It stands in the line behind Sam, and Sam stands behind Maya:

        ```locks
        ```

        An `ALTER TABLE` needs a few milliseconds. The waiting is what stops the whole app.

        **First help the players.** Press **Ctrl+C** in B. *You should see* `canceling statement due to user request`, and in the same second, DBeaver has its five rows. Now find out who's really guilty, **in B:**

        ```sql
        SELECT pid, application_name, state, now() - xact_start AS open_for, left(query, 40) AS last_query
        FROM pg_stat_activity
        WHERE state LIKE 'idle in transaction%';
        ```

        **How to read it:** `pg_stat_activity` has one row for each connection. `idle in transaction` means: it does nothing, but its transaction is open. `LIKE` compares a text with a pattern, and the `%` stands for any text, also for none. So it finds everything that starts with these words.

        *You should see* one row with the name A and its `pid`, the number of the connection.

        In real life, you'd call this person first. Nobody answers, so you end the connection. **In B**, with your own number:

        ```sql
        SELECT pg_terminate_backend(…);
        ```

        *You should see* `t` (true). Now write `SELECT 1;` in A. *You should see* `terminating connection due to administrator command`, and A connects again by itself.

        **So that it never happens again**, Sam starts each change like this. Run it **in B**:

        ```sql
        SET lock_timeout = '2s';
        ALTER TABLE wallet.payouts ADD COLUMN note text;
        ```

        *You should see* `ALTER TABLE`, because nobody is in the way now. With a `lock_timeout`, it would give up after two seconds, and the players behind it would wait for two seconds, not for 40 minutes.

        ## Step 6. A job that pays every bonus once

        Now the job. This is Sam's old one. In `wallet.payouts`, a bonus without a date in `paid_at` is still waiting:

        ```sql
        UPDATE wallet.accounts AS a
        SET balance = balance + p.amount
        FROM wallet.payouts AS p
        WHERE p.account_id = a.account_id AND p.paid_at IS NULL;

        UPDATE wallet.payouts SET paid_at = now() WHERE paid_at IS NULL;
        ```

        Try the first half, but without a risk. That's the best trick with transactions: **do it, look at it, and throw it away.** **In A:**

        ```sql
        BEGIN;
        SELECT sum(balance) FROM wallet.accounts WHERE account_id > 100;

        UPDATE wallet.accounts AS a
        SET balance = balance + p.amount
        FROM wallet.payouts AS p
        WHERE p.account_id = a.account_id AND p.paid_at IS NULL;

        SELECT sum(balance) FROM wallet.accounts WHERE account_id > 100;
        ROLLBACK;
        ```

        *You should see* 39365.50 before, `UPDATE 287`, and about 43,000 after it. But bonuses for 4,680 euros are waiting, so it should be **44045.50**. Where's the rest? Some players wait for two or three bonuses, and `UPDATE … FROM` changes each row only once. So they got one of them, and there's no error.

        And there are two more problems:

        - If the job crashes between the two statements, the money is paid, but all bonuses are still waiting. The next run pays them again. That was Saturday.
        - If two jobs run at the same time, both find the same bonuses, and both pay.

        **Your turn.** Create `sql/3.T_pay_bonuses.sql` in VS Code, and fill in the three places:

        ```sql
        WITH taken AS (
            UPDATE wallet.payouts
            SET paid_at = now()
            WHERE …
            RETURNING account_id, amount
        ),
        per_account AS (
            SELECT account_id, … AS amount
            FROM taken
            GROUP BY account_id
        )
        UPDATE wallet.accounts AS a
        SET balance = …
        FROM per_account AS p
        WHERE p.account_id = a.account_id;
        ```

        **How to read it:**

        - `RETURNING` gives you the rows that this `UPDATE` has really changed. So the job **first takes** the bonuses, and then pays exactly the ones that it took.
        - `per_account` makes one row for each wallet, with the sum of its bonuses.
        - It's all one statement. A single statement is always a small transaction of its own, so there's no "in the middle". With two statements or more, you need `BEGIN;` and `COMMIT;` around them.
        - If a second job comes at the same time, it waits for the locked bonuses. Then it looks at them again, sees a date in `paid_at`, and leaves them alone.

        Test it with the trick: **in A**, write `BEGIN;`, paste your statement, ask for the sum, and write `ROLLBACK;`. *You should see* 44045.50. If not, change the file and try again.

        Then run it for real. Leave **B** with `\\q`, and in this terminal, send the file to `psql`:

        ```
        Get-Content sql/3.T_pay_bonuses.sql | docker compose exec -T db psql -U playline -d playline
        ```

        *You should see* `UPDATE 287`. (`-T` means: the input comes from a file, not from your keyboard.) Now run the same command again, like Sam did on Saturday. *You should see* `UPDATE 0`. Nobody gets paid twice.

        Did a wrong version already pay? Run `python -m datashift.tools.wallets` again. It puts everything back to the beginning.

        Leave A with `\\q`, too, answer the question, and run the checks. They make a small empty database, run your job there with a crash and with two jobs at once, and delete it again.
    """),
    "objectives": [
        "**Step 1:** the wallets are there, and two terminals are open next to each other.",
        "**Steps 2 to 5:** you've seen a transaction, a lost update, a deadlock and a window that holds everybody up.",
        "**Step 6:** `sql/3.T_pay_bonuses.sql` pays each waiting bonus exactly once, also after a crash, and with two jobs at the same time.",
        "**Step 6:** in your database, all bonuses are paid, and no window has left a transaction open.",
    ],
    "check": checks.wallets_check,
    "questions": [
        {"id": "lost", "q": "Mia's 50 euros were lost, although both programs worked without an error. What was the mistake?",
         "options": ["B should have written its `COMMIT` before A, because the last one wins",
                     "Both wrote a number that came from an old balance",
                     "There was no `BEGIN` in B",
                     "Postgres saved the two changes in the wrong order, because they came too close together"],
         "answer": 1,
         "explain": "B had read 70 before A was ready, so its 50 was wrong from the start. `balance = balance - 20` always uses the newest balance. If you have to read first, `SELECT … FOR UPDATE` keeps the row for you.",
         "nudge": "Which balance did B see when it calculated? And which one was in the table when it wrote?"},
        {"id": "guilty", "q": "The players waited for a simple `SELECT`. Which window had to go, so that this can't come back a minute later?",
         "options": ["B, because `ALTER TABLE` takes so long on a big table", "DBeaver, because it reads without a `LIMIT`", "All three, because it was a deadlock", "A: it did nothing, but its transaction was still open"],
         "answer": 3,
         "explain": "After Ctrl+C in B, the players were free again. But with A still open, the next `ALTER TABLE` would have brought the same line back. In the picture, the guilty one is at the top: it's the only one that waits for nobody.",
         "nudge": "Look for the window that waited for nobody."},
        {"id": "again", "q": "Two of your jobs start at the same second. Why doesn't the second one pay again?",
         "options": ["It waits for the locked bonuses, looks at them again, and they have a date now", "Postgres sees that both statements are the same, and runs only one",
                     "The second one gets the error `deadlock detected`", "`GROUP BY` removes the bonuses that are there twice"],
         "answer": 0,
         "explain": "The first `UPDATE` locks the bonuses. The second one waits, checks `paid_at IS NULL` again for each of them, and finds none. So `RETURNING` gives back nothing, and nothing gets paid.",
         "nudge": "What did B do in step 3, when A had changed the same row?"},
    ],
    "hints": [
        {"cost": 1, "text": "The three places are `paid_at IS NULL`, `sum(amount)` and `a.balance + p.amount`."},
    ],
    "codex": {"title": "Transactions and locks", "text": md("""
        **A transaction** is a group of changes that happen together or not at all. `BEGIN` starts it, `COMMIT` saves it, and `ROLLBACK` throws it away. A single statement is always a transaction of its own.

        **ACID** is what every interviewer wants to hear:

        | letter | word | in one sentence |
        |---|---|---|
        | A | atomic | all of it, or nothing |
        | C | consistent | the rules (`CHECK`, keys) are never broken |
        | I | isolated | nobody sees half-finished work |
        | D | durable | after `COMMIT`, it's safe, even if the power goes off |

        **Isolation levels** say how much you notice of the others:

        | level | what you see |
        |---|---|
        | Read Committed (normal in Postgres) | each statement sees everything that's saved at its start |
        | Repeatable Read | the whole transaction sees the same picture |
        | Serializable | as if all transactions ran one after the other |

        With the two stricter ones, Postgres can stop you with `could not serialize access`. Then try the whole transaction again.

        **A lost update:** two programs read the same number, calculate, and write. Use `SET x = x + 1`, or `SELECT … FOR UPDATE`.

        **A deadlock:** two transactions wait for each other. Always lock in the same order, keep transactions short, and try again after the error.

        **The line in front of a table:** `ALTER TABLE` needs the table for itself. If it has to wait, everybody behind it waits, too. So set a `lock_timeout` first, and look for `idle in transaction` in `pg_stat_activity`. `pg_blocking_pids(pid)` tells you who holds a connection up.

        **Jobs that pay exactly once:** take the work and mark it in one step, with `UPDATE … RETURNING`. For several workers that share the work, there's also `FOR UPDATE SKIP LOCKED`: each of them takes what the others don't have.
    """)},
    "debrief": [
        ("sam", "Your job ran on Saturday evening, and I stopped it in the middle, on purpose. Then I started it twice. Every bonus arrived once. I almost cried."),
        ("maya", "So my dinner cost us 40 minutes of the app? 🙈 I've turned on the timeout for forgotten windows, just for me."),
        ("priya", "The players who got too little have their money now. And the ones who got it twice wrote to us, too. Well, two of them did."),
        ("lena", "In an interview, don't only say \"all or nothing\". Tell them about the bonus job: the crash, the second job, and `RETURNING`. That's the answer of somebody who has really done it."),
    ],
}
