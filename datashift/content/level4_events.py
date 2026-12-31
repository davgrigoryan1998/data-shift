"""Task 4.F: where do players give up? App events in JSON, visits (sessionization) and a funnel.
It comes after the comparison of two reports (4.D), because the player then knows CASE, coalesce, FILTER and views."""
from ..checks import level4_events as checks
from ._md import md

EVENTS_TASK = {
    "id": "4.F",
    "added_later": True,
    "type": "field",
    "title": "Where do they give up?",
    "skill": "SQL",
    "xp": 120,
    "coffee": 4,
    "sample": "taps",
    "story": [
        ("priya", "The new version of our app has been out for a week. And my dashboard says that **nobody** has finished a deposit with it. Not one player! 😱 Do we have to take it back?"),
        ("sam", "That can't be. I've paid in 10 euros with it myself, and Jonas has tested it on an iPhone."),
        ("maya", "And I see money coming in every hour."),
        ("lena", "The app writes down every tap, and sends it to us as JSON. Until now, nobody has looked at these events closely. Can you find out where the players really give up?"),
    ],
    "body": md("""
        Every app does this: when you open a page or press a button, it sends a small message home. Such a message is called an **event**. Product teams live on them: how many people come, what do they do, and at which step do they leave?

        For a data engineer, events are special in three ways. They come as JSON, some come twice, and the app changes whenever its developers want. In this task, you make clean tables out of them, and find a mistake that costs Playline money every day.

        ## Step 1. Get the events

        A small program of the game writes one week of events into a file of its own. So nothing can happen to your warehouse. Run it in the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

        ```
        python -m datashift.tools.app_taps
        ```

        *You should see:*

        ```
        Writing a week of app events to data/app_taps.duckdb …
        Done. These tables are in it:
          raw_events    19,363 events from the app, 7 to 13 December, as JSON
          payments         887 deposits that have arrived, from the payment provider
        ```

        Open this file with DuckDB, in the same terminal. Let it stay open for the whole task:

        ```
        duckdb data/app_taps.duckdb
        ```

        The line now begins with `D`. That's the DuckDB prompt, and every query of this task goes there. Look at the first event:

        ```sql
        SELECT event FROM raw_events LIMIT 1;
        ```

        *You should see* one event. Maybe it stands in one long line, but it's this:

        ```json
        {
          "event_id": "0c6ada7167",
          "name": "app_open",
          "at": "2026-12-07T00:28:05Z",
          "player_id": 1994,
          "app": {"version": "4.9", "system": "android"},
          "data": {}
        }
        ```

        **How to read it:** on the left are the **keys**, and on the right are their values. The value of `app` is a small JSON document of its own, with two more keys. What's in `data` depends on the event. Here, it's empty.

        ## Step 2. Out of the JSON, into columns

        You can't group or join a long text like this. For that, you need columns. SQL has two arrows for JSON:

        | | what you get | use it |
        |---|---|---|
        | `event -> 'app'` | a piece of JSON | when you want to go deeper |
        | `event ->> 'name'` | a text | for the last step, when you've reached the value |

        This film plays on four small events:

        ```sql watch
        SELECT event ->> 'name' AS name,
               event -> 'app' ->> 'version' AS version,
               event ->> 'player_id' AS player_id
        FROM raw_events;
        ```

        Did you see the last row? It has no player, and there was no error. Remember that for step 3.

        In VS Code, create `sql/4.F_events.sql`:

        ```sql
        CREATE OR REPLACE VIEW events AS
        SELECT event ->> 'event_id'                   AS event_id,
               CAST(event ->> 'player_id' AS INTEGER) AS player_id,
               CAST(event ->> 'at' AS TIMESTAMP)      AS happened_at,
               event ->> 'name'                       AS name,
               event -> 'app' ->> 'version'           AS version
        FROM raw_events;
        ```

        **How to read it:** `->>` always gives a text, also for numbers and times. `CAST(… AS TIMESTAMP)` turns the text into a real time. Without that, the database couldn't work out how much time is between two events.

        **Your turn.** Add two more columns at the end of the `SELECT`: `system`, which is in `app`, too, and `method`, which is in `data`. Save the file, and run it at the DuckDB prompt:

        ```
        .read sql/4.F_events.sql
        ```

        ```sql
        SELECT * FROM events WHERE method IS NOT NULL LIMIT 3;
        ```

        *You should see* three events with all seven columns. The names of the events begin with `deposit`, and `method` is the way to pay: `card`, `bank` or `wallet`.

        ## Step 3. Two problems that give no error

        The first one is a question that you should ask about every new table: is every row there only once?

        ```sql
        SELECT count(*) AS rows, count(DISTINCT event_id) AS events FROM events;
        ```

        *You should see* 19,363 rows, but only 18,621 events. When a phone gets no answer, it can't know if its message has arrived. So it sends the message again, to be safe. The copy is exactly the same, with the same `event_id`.

        **Your turn.** One word after `SELECT` in your file throws away the repeated rows. You know it from task 4.4. Run the file and the query again.

        *You should see* 18,621 in both columns. (Two real taps in the same second don't get lost, because each of them has an `event_id` of its own.)

        Now the second problem. Does every event have its player?

        ```sql
        SELECT version, count(*) AS events, count(player_id) AS with_player
        FROM events
        GROUP BY version
        ORDER BY version;
        ```

        *You should see:*

        ```
        ┌─────────┬────────┬─────────────┐
        │ version │ events │ with_player │
        ├─────────┼────────┼─────────────┤
        │ 4.9     │  10797 │       10797 │
        │ 5.0     │   7824 │           0 │
        └─────────┴────────┴─────────────┘
        ```

        **How to read it:** `count(player_id)` only counts the rows where `player_id` isn't `NULL`. So in the new version, not one event has a player. A key that isn't there is no error. You get `NULL`, and nobody tells you.

        Look at an event of the new version:

        ```sql
        SELECT event FROM raw_events WHERE event -> 'app' ->> 'version' = '5.0' LIMIT 1;
        ```

        The number of the player is still there, but in another place. The developers have tidied up, and nobody told the data team. This is called **schema drift**.

        **Your turn.** Change the line of `player_id`, so that it works for both versions. `coalesce(a, b)` takes the first value that isn't `NULL`. It belongs inside of the `CAST`, and the second value needs both arrows. Run the file, and then the query with the versions.

        *You should see* 7,824 in both columns of version 5.0.

        ## Step 4. What is a visit?

        Players come, do something, and leave. Such a visit is also called a **session**. But an app has no event for "I've put my phone away". Couldn't you just count `app_open`? No: often, the app is still open from the last time, and then this event doesn't come.

        So everybody uses a rule: **when a player does nothing for more than 30 minutes, the visit is over.** The next event starts a new one. In this picture, every line is one event, on Saturday evening:

        ```visits
        own
        ```

        You see the visits at once. How does the database see them? It takes three small steps, and the first one is a new function, `lag`. It looks at the row **before** this one:

        ```sql watch
        SELECT player_id, happened_at,
               lag(happened_at) OVER (PARTITION BY player_id ORDER BY happened_at)
                   AS previous_at
        FROM events;
        ```

        `PARTITION BY player_id` gives every player a list of their own. Without it, the row before would often belong to somebody else.

        In the second step, an event gets a 1 if it starts a new visit, and a 0 if it doesn't. And in the third step, you add up these numbers from row to row. This is called a **running total**. Watch what comes out of it:

        ```sql watch
        SELECT player_id, happened_at, is_new,
               sum(is_new) OVER (PARTITION BY player_id ORDER BY happened_at) AS visit
        FROM marked;
        ```

        Every 1 makes the total bigger, and every 0 leaves it as it is. So all events of one visit get the same number.

        **Your turn.** Create `sql/4.F_visits.sql`, and write what belongs in the two places with `…`:

        ```sql
        CREATE OR REPLACE VIEW numbered_events AS
        WITH with_previous AS (
            SELECT *,
                   lag(happened_at) OVER (PARTITION BY player_id ORDER BY happened_at)
                       AS previous_at
            FROM events
        ),
        marked AS (
            SELECT *,
                   CASE WHEN … THEN 1 ELSE 0 END AS is_new
            FROM with_previous
        )
        SELECT *,
               … AS visit
        FROM marked;
        ```

        - When does a new visit start? In two cases: there's no event before this one (`previous_at IS NULL`), **or** the pause was too long.
        - The pause is `happened_at - previous_at`. You can compare it with a length of time: `INTERVAL '30 minutes'`.
        - The second `…` is the running total from the film.

        Save the file, run it with `.read sql/4.F_visits.sql`, and count the visits:

        ```sql
        SELECT count(*) AS visits
        FROM (SELECT DISTINCT player_id, visit FROM numbered_events);
        ```

        *You should see* 3,689. If it's 3,739, a pause of exactly 30 minutes starts a new visit in your file, but the rule says **more than** 30. And if it's 956, 962 or 9,611, a `PARTITION BY` is missing.

        Now come back to this page, and look at the picture above. It has read your files, and draws your visits around the lines.

        ## Step 5. The funnel

        A deposit has four steps. Each of them has its event:

        | event | what the player did |
        |---|---|
        | `deposit_open` | opened the page for deposits |
        | `deposit_method` | chose a way to pay |
        | `deposit_confirm` | pressed the button to pay |
        | `deposit_done` | the app says "Your money is here" |

        At each step, some people leave. Drawn as a picture, it's wide at the top and narrow at the bottom, so it's called a **funnel**. The first idea is to count the events:

        ```sql
        SELECT name, count(*) AS taps
        FROM events
        WHERE version = '5.0' AND name IN ('deposit_open', 'deposit_method')
        GROUP BY name;
        ```

        *You should see* 519 for the first step, and 767 for the second one. More people choose a way to pay than open the page? No. These are **taps**, not visits. Somebody who taps the same button four times counts four times.

        So you need one row for each visit, with a yes or no for every step. `bool_or` asks every row of a pile a question. If at least one of them says yes, the answer is `true`:

        ```sql watch
        SELECT player_id, visit,
               bool_or(name = 'deposit_open') AS opened,
               bool_or(name = 'deposit_method') AS chosen
        FROM numbered_events
        GROUP BY player_id, visit;
        ```

        **Your turn.** Create `sql/4.F_funnel.sql`, and replace the two comments:

        ```sql
        CREATE OR REPLACE VIEW funnel AS
        WITH visits AS (
            SELECT player_id, visit, version,
                   bool_or(name = 'deposit_open')   AS opened,
                   bool_or(name = 'deposit_method') AS chosen
                   -- two more: confirmed and done
            FROM numbered_events
            GROUP BY player_id, visit, version
        )
        SELECT version,
               count(*)                       AS visits,
               count(*) FILTER (WHERE opened) AS opened
               -- three more: chosen, confirmed and done
        FROM visits
        GROUP BY version;
        ```

        Don't forget the comma before each new line. Then run the file, and look at the result:

        ```
        .read sql/4.F_funnel.sql
        ```

        ```sql
        SELECT * FROM funnel ORDER BY version;
        ```

        *You should see:*

        ```
        ┌─────────┬────────┬────────┬────────┬───────────┬───────┐
        │ version │ visits │ opened │ chosen │ confirmed │ done  │
        ├─────────┼────────┼────────┼────────┼───────────┼───────┤
        │ 4.9     │   2169 │    738 │    660 │       608 │   577 │
        │ 5.0     │   1520 │    519 │    474 │       331 │     0 │
        └─────────┴────────┴────────┴────────┴───────────┴───────┘
        ```

        And here's the picture that belongs to it. It reads your files, too:

        ```funnel
        own
        ```

        ## Step 6. Zero? Really?

        There it is, Priya's zero. In 331 visits, somebody pressed the button to pay, and not one of them saw the last page? Then hundreds of angry players would have called us.

        A number in a report can be 0 for two reasons: nothing has happened, **or** nobody has written it down. To find out, you need a second source that knows nothing about the app. The payment provider has one: the table `payments`, with all deposits that have really arrived.

        ```sql
        SELECT (SELECT count(*) FROM payments) AS arrived,
               (SELECT count(*) FROM events WHERE name = 'deposit_done') AS seen_in_the_app;
        ```

        *You should see* 887 and 577. So 310 deposits have arrived, and our events don't know about them. The players could pay. We just don't see it.

        Then let's look at which names there are:

        ```sql
        SELECT version, name, count(*) AS events
        FROM events
        WHERE name LIKE 'deposit%'
        GROUP BY version, name
        ORDER BY version, name;
        ```

        `LIKE 'deposit%'` finds every name that starts with `deposit`. Compare the names in 4.9 with the names in 5.0.

        *You should see* that one of them is new, and it's there 310 times.

        **Your turn.** Give the last step the same name in both versions, `deposit_done`. The question is: in which file? Not in the funnel, because the next report would have the same problem. Repair it as early as possible, in `sql/4.F_events.sql`. Then everything that's built on it is right. `CASE` can do it:

        ```sql
        CASE event ->> 'name' WHEN 'the new name' THEN 'deposit_done'
                              ELSE event ->> 'name' END AS name
        ```

        Run `sql/4.F_events.sql`, and then the query with `arrived` and `seen_in_the_app` again.

        *You should see* 887 and 887. Two systems that know nothing about each other say the same. That's one of the best proofs you can get.

        And the funnel? Ask it again. You haven't touched the other two files, but the 0 is gone. A view keeps no rows. It asks `events` every time, so it's always up to date.

        ## Step 7. Where they really give up

        Now you can trust the funnel, so go back to its picture. In the new version, one step is much worse than in the old one. Which one?

        The next question is always: **who** is it? Break the number down into groups:

        ```sql
        SELECT version, system,
               count(DISTINCT (player_id, visit))
                   FILTER (WHERE name = 'deposit_method')  AS chosen,
               count(DISTINCT (player_id, visit))
                   FILTER (WHERE name = 'deposit_confirm') AS confirmed
        FROM numbered_events
        GROUP BY version, system
        ORDER BY system, version;
        ```

        **How to read it:** `count(DISTINCT (player_id, visit))` counts visits, because the number of the player and the number of the visit belong together. Compare `chosen` and `confirmed`, row by row.

        *You should see* one row where about half of the visits get lost. In the others, it's less than one in ten.

        **Your turn.** It isn't everybody in this group. Break it down once more, by the way they pay: add `method` in the `SELECT`, in the `GROUP BY` and in the `ORDER BY`. You're looking for a row where nearly nobody gets through. (In the rows without a `method` are all the events before that step. They aren't important here.)

        Then look at one of them. It's the fourth player in the picture of step 4:

        ```sql
        SELECT happened_at, name, method
        FROM numbered_events
        WHERE player_id = 1046
          AND happened_at >= '2026-12-12 18:00' AND happened_at < '2026-12-13'
        ORDER BY happened_at;
        ```

        *You should see* somebody who opens the page, taps the same button again and again, and then leaves. That's what a broken button looks like in the data.

        Leave DuckDB with `.quit`, answer the question, and run the checks. They run your three files on other events, too.
    """),
    "objectives": [
        "**Step 1:** the events of the app are there.",
        "**Steps 2, 3 and 6:** the view `events` in `sql/4.F_events.sql` has every event once, with its player, and with the same names in both versions.",
        "**Step 4:** the view `numbered_events` in `sql/4.F_visits.sql` gives every event the number of its visit.",
        "**Step 5:** the view `funnel` in `sql/4.F_funnel.sql` counts the visits that reached each step.",
        "**Step 7:** you know who gives up, and where.",
    ],
    "check": checks.app_visits,
    "questions": [
        {"id": "zero", "q": "What was the reason for the 0 on Priya's dashboard?",
         "options": ["With the new app, nobody could pay for a whole week",
                     "The new app calls the last step something else, and the dashboard only knew the old name",
                     "The events of the new app hadn't arrived yet when the dashboard counted them",
                     "The payment provider only tells us about deposits from the old app"],
         "answer": 1,
         "explain": "The money arrived all the time. Only the word for it had changed. So when a number falls to 0 from one day to the next, look at the data first, and at the people after that.",
         "nudge": "Which name did you find, and in which version?"},
        {"id": "where", "q": "Sam wants to repair the app. What do you tell him?",
         "options": ["In version 5.0, players press the button to pay, but then their money doesn't arrive",
                     "On Android, players don't find the page for deposits in version 5.0",
                     "In version 5.0 on Android, nearly nobody gets any further after choosing the card",
                     "In version 5.0, choosing the bank doesn't work, on both systems"],
         "answer": 2,
         "explain": "160 visits, and only 17 of them got through. \"Fewer deposits\" would send Sam on a long search. \"5.0, Android, card, after choosing\" sends him to one page and one button.",
         "nudge": "Look for the row where `chosen` is big and `confirmed` is very small."},
        {"id": "rule", "q": "Marketing's tool says that there were 3,909 visits in this week. You say 3,689. Who's wrong?",
         "options": ["Maybe nobody: their tool may end a visit after 20 minutes, and not after 30",
                     "Their tool: it must have counted some events twice",
                     "You: a tool that costs money counts more exactly than a query",
                     "Both of you: the right number is the number of `app_open` events"],
         "answer": 0,
         "explain": "Try it: with 20 minutes, your query gives exactly 3,909. A visit isn't a fact, it's a rule that people have agreed on. So always write the rule next to the number.",
         "nudge": "Nobody can see the end of a visit. So what decides how many there are?"},
    ],
    "hints": [
        {"cost": 1, "text": "The two places in `sql/4.F_visits.sql`: the condition is `previous_at IS NULL OR happened_at - previous_at > INTERVAL '30 minutes'`, and the number of the visit is `sum(is_new) OVER (PARTITION BY player_id ORDER BY happened_at)`. In `sql/4.F_events.sql`, the player is `CAST(coalesce(event ->> 'player_id', event -> 'player' ->> 'id') AS INTEGER)`."},
    ],
    "codex": {"title": "App events, visits and funnels", "text": md("""
        **JSON in SQL:** `->` gives a piece of JSON, and `->>` gives a text. A key that isn't there gives `NULL`, not an error. Databases write it in different ways:

        | database | the version of the app |
        |---|---|
        | DuckDB, Postgres (`jsonb`) | `event -> 'app' ->> 'version'` |
        | Snowflake (`VARIANT`) | `event:app.version::string` |
        | BigQuery (`JSON`) | `JSON_VALUE(event, '$.app.version')` |

        **Before you trust events:** are some of them there twice (`event_id`)? Does every version of the app fill every column? Does a second source, like the payments, give the same number?

        **Visits (sessionization)** in three steps: `lag` finds the event before, `CASE` marks an event after a long pause with 1, and a running total (`sum(…) OVER (… ORDER BY …)`) numbers the visits.

        **A funnel** counts visits or people, never taps: one row for each visit with `bool_or(name = '…')`, then `count(*) FILTER (WHERE …)`. How many percent get from one step to the next is called the **conversion rate**.

        A 0 can mean that nothing has happened, or that nobody has written it down.
    """)},
    "debrief": [
        ("sam", "Found it! On Android, the keyboard for the card number lies on top of the button. You can't reach it. I have an iPhone, and Jonas does, too… 🤦 The repaired version comes out tonight."),
        ("jonas", "My test said: \"The deposit works.\" That was true, on one phone, with one card. From now on, I have a list: every system, and every way to pay."),
        ("priya", "So my dashboard cried about the wrong step, and nobody cried about the right one. Next time, I'll ask for a second source before I ask for a meeting."),
        ("lena", "In interviews, this task has two names: **sessionization** and **funnel**. Somebody will ask you for one of them. You'll write `lag` on the whiteboard, and then you'll tell them the story with the button."),
    ],
}
