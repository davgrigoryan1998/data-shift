"""Task 4.A: did the new page work? An A/B test: count the groups first, compare fairly, and find out what's only chance.
It's the last of the added tasks in Level 4, because the player then knows views, LEFT JOIN, HAVING and Python functions."""
from ..checks import level4_experiment as checks
from ._md import md

EXPERIMENT_TASK = {
    "id": "4.A",
    "added_later": True,
    "type": "field",
    "title": "Did the new page work?",
    "skill": "SQL",
    "xp": 120,
    "coffee": 4,
    "sample": "abtest",
    "story": [
        ("priya", "The new start page is a success! For two weeks, a coin decided for every player: the old page or the new one. With the old one, 43.1% came back within a week. With the new one, it's **47.5%**. 🎉"),
        ("sam", "Two months of work, and it was worth it. Shall I switch it on for everybody tonight?"),
        ("jonas", "One question first. How many players were in each half?"),
        ("priya", "Er … 4,683 and 3,868. Is that important?"),
        ("lena", "Very. A coin doesn't do that. Sam, please wait. I need somebody who checks the test before we believe it."),
    ],
    "body": md("""
        This is an **A/B test**: half of the players get version A, the other half get version B, and a coin decides who gets what. Because it's only a coin, both halves are the same kind of people. So if they behave differently, the page is the reason. That's the idea, and it only works if nobody gets lost on the way. Data engineers build the tables for such tests, and they're the ones who notice when a test is broken.

        ## Step 1. Get the two weeks

        A small program of the game writes the data of the test into a file of its own. Run it in the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

        ```
        python -m datashift.tools.page_test
        ```

        *You should see:*

        ```
        Writing two weeks of the test to data/page_test.duckdb …
        Done. These tables are in it:
          first_report       2 rows: the numbers everybody is talking about
          seen           8,551 players whose app has shown the start page
          assigned      20,760 rows: the page that the server chose, for each visit
          players        9,400 players, and what they play on
          visits        24,889 rows: on which days they were there
        ```

        Open this file with DuckDB, in the same terminal. Let it stay open until step 5:

        ```
        duckdb data/page_test.duckdb
        ```

        The line now begins with `D`. That's the DuckDB prompt, and every query goes there. Start with Priya's numbers:

        ```sql
        FROM first_report;
        ```

        DuckDB lets you leave out the `SELECT *`.

        *You should see* two rows: 43.1 percent for A, and 47.5 for B. Priya hasn't made a mistake. That's what the statistics page of the app says.

        ## Step 2. Count before you compare

        A coin never gives you exactly 50:50. But how far away is still normal? There's a simple rule. Take the difference between the two groups, and divide it by the square root of all players. Let's call this number the **surprise**:

        ```sql
        WITH n AS (
            SELECT count(*) FILTER (WHERE variant = 'A') AS a,
                   count(*) FILTER (WHERE variant = 'B') AS b
            FROM seen
        )
        SELECT a, b, round(abs(a - b) / sqrt(a + b), 1) AS surprise
        FROM n;
        ```

        *You should see:*

        ```
        ┌───────┬───────┬──────────┐
        │   a   │   b   │ surprise │
        │ int64 │ int64 │  double  │
        ├───────┼───────┼──────────┤
        │  4683 │  3868 │      8.8 │
        └───────┴───────┴──────────┘
        ```

        **How to read it:** with a fair coin, the surprise is below 2 in 95 of 100 tests. It's above 3 in only 3 of **1,000** tests. And 8.8 never happens by chance. So something has taken players out of group B. The name for it is **sample ratio mismatch** (SRM). As long as you don't know who's missing, you can't trust any other number of this test, not even a nice one.

        **Your turn.** Who's missing? Join `players` to `seen`, and count A and B for each `system`: the same two `count(*) FILTER (…)`, with a `GROUP BY p.system`.

        *You should see* four rows. In three of them, A and B are nearly the same. In one of them, group B has almost disappeared: 915 players and 76. Remember which one it is.

        Jonas has such a phone in his drawer. The new page stays **white** on it. The app writes a row into `seen` after it has shown the page, and here it never gets that far. So these players aren't in the report. They looked at a white screen, went away, and nobody has counted them.

        ## Step 3. Everybody who got a page

        There's a second list. In `assigned`, the **server** writes down which page it has chosen, before anything can break. So nobody is missing there. But this list has other problems. Look at two players:

        ```sql
        SELECT * FROM assigned
        WHERE player_id IN (5043, 5081)
        ORDER BY player_id, opened_at;
        ```

        *You should see:*

        ```
        ┌───────────┬─────────┬─────────────────────┐
        │ player_id │ variant │      opened_at      │
        │   int32   │ varchar │      timestamp      │
        ├───────────┼─────────┼─────────────────────┤
        │      5043 │ A       │ 2026-11-03 23:29:42 │
        │      5043 │ A       │ 2026-11-04 16:35:21 │
        │      5043 │ B       │ 2026-11-06 16:08:29 │
        │      5081 │ B       │ 2026-11-02 20:26:01 │
        │      5081 │ B       │ 2026-11-12 09:25:13 │
        │      5081 │ B       │ 2026-11-12 21:23:15 │
        └───────────┴─────────┴─────────────────────┘
        ```

        **How to read it:** there's one row for each time that somebody opened the app, and not one for each player. And player 5043 got both pages. On 5 November, Sam started the server again, and it had forgotten everything. For some players, it threw the coin once more. If such a player comes back, was it because of A or because of B? Nobody can say, so they have to leave the test. It's fair, because the restart hit both groups in the same way.

        One `GROUP BY` can solve both problems. Look at it with a few small rows first:

        ```sql watch
        SELECT player_id, min(variant) AS variant
        FROM assigned
        GROUP BY player_id
        HAVING count(DISTINCT variant) = 1;
        ```

        `count(DISTINCT variant)` counts how many **different** pages somebody got. And because only players with one page are left, `min(variant)` simply is that page.

        **Your turn.** In VS Code, create `sql/4.A_groups.sql`, and write what belongs in the two places with `…`:

        ```sql
        CREATE OR REPLACE VIEW test_groups AS
        SELECT player_id,
               min(variant) AS variant,
               CAST(min(opened_at) AS DATE) AS started_on
        FROM assigned
        GROUP BY …
        HAVING …;
        ```

        `started_on` is the day when the player got the page for the first time. From this day on, a week is running for them.

        Save the file, run it at the DuckDB prompt, and count the groups:

        ```
        .read sql/4.A_groups.sql
        ```

        ```sql
        SELECT variant, count(*) AS players
        FROM test_groups GROUP BY variant ORDER BY variant;
        ```

        *You should see* 4,580 and 4,632. That's a surprise of 0.5, so it's a normal coin. If it's 20,000 together, there's still one row for each time the app was opened.

        This picture reads your files. At first, it shows the groups of the first report, and then yours:

        ```abtest
        balance
        ```

        ## Step 4. Who came back?

        Now every player needs a yes or a no: were they there again on one of the seven days after the first one? Three things can go wrong here:

        - **The time before the test.** `visits` also has days before the player ever saw the page. They say nothing about the page.
        - **The first day.** Everybody was there on that day, so it doesn't count as coming back.
        - **Players without a visit.** They're the most important ones, and a normal `JOIN` throws them away.

        ```sql watch
        SELECT g.player_id, g.variant, count(v.day) AS days
        FROM test_groups AS g
        LEFT JOIN visits AS v
               ON v.player_id = g.player_id
              AND v.day BETWEEN g.started_on + 1 AND g.started_on + 7
        GROUP BY g.player_id, g.variant;
        ```

        **How to read it:** the condition for the days stands behind the `ON`. So a player without a fitting day finds no partner, and still stays in the list, with a 0. If the condition was in a `WHERE`, these players would be gone.

        **Your turn.** Create `sql/4.A_results.sql`, and fill in the three places. The join is the one from the film:

        ```sql
        CREATE OR REPLACE VIEW results AS
        SELECT g.player_id,
               g.variant,
               p.system,
               CASE WHEN … THEN 1 ELSE 0 END AS came_back
        FROM test_groups AS g
        JOIN players AS p ON p.player_id = g.player_id
        … JOIN visits AS v
               ON v.player_id = g.player_id
              AND v.day BETWEEN …
        GROUP BY g.player_id, g.variant, p.system;
        ```

        Run it, and compare the groups again. `avg` of ones and zeros is the share of the ones:

        ```
        .read sql/4.A_results.sql
        ```

        ```sql
        SELECT variant, count(*) AS players,
               round(100 * avg(came_back), 1) AS percent
        FROM results GROUP BY variant ORDER BY variant;
        ```

        *You should see:*

        ```
        ┌─────────┬─────────┬─────────┐
        │ variant │ players │ percent │
        │ varchar │  int64  │ double  │
        ├─────────┼─────────┼─────────┤
        │ A       │    4580 │    41.8 │
        │ B       │    4632 │    39.1 │
        └─────────┴─────────┴─────────┘
        ```

        The new page isn't better. It's **worse**! In the first report, B had lost exactly those players who went away because of the page. And whoever isn't in the list can't make the number worse. This trap is called **survivorship bias**: you only see the ones who are still there.

        If both numbers are around 60, the days before the test count, too. If it's 100, the players without a visit are gone. Look at the picture in step 3 again: it also shows your results now.

        ## Step 5. Is it only chance?

        39.1 and 41.8: that's 2.7 points. But two groups are never exactly the same, even when both get the same page. How do you know that this difference isn't just chance?

        You try it out. Imagine that the page makes **no** difference at all. Then the names A and B mean nothing, and you can deal them out again, like cards. So shuffle all 9,212 players, make two new groups, and look at the difference. That difference is pure chance. Do it 1,000 times, and you know what chance can do. This is called a **shuffle test** (or permutation test).

        **Your turn.** Create `pipelines/shuffle_test.py`, and fill in the two places:

        ```python
        import random

        import duckdb


        def difference(a, b):
            \"\"\"How many points more of group B came back.\"\"\"
            return 100 * (sum(b) / len(b) - sum(a) / len(a))


        def by_chance(a, b):
            \"\"\"How many of 1,000 shuffles are at least as big?\"\"\"
            real = abs(difference(a, b))
            everybody = a + b
            count = 0
            for _ in range(1000):
                random.shuffle(…)
                new_a, new_b = everybody[:len(a)], everybody[…]
                if abs(difference(new_a, new_b)) >= real:
                    count += 1
            return count


        def compare(name, rows):
            a = [came_back for variant, _, came_back in rows if variant == "A"]
            b = [came_back for variant, _, came_back in rows if variant == "B"]
            print(f"{name}: {difference(a, b):+.1f} points for B. "
                  f"By chance: {by_chance(a, b)} of 1,000")


        with duckdb.connect("data/page_test.duckdb", read_only=True) as con:
            con.execute("SELECT variant, system, came_back FROM results")
            rows = con.fetchall()

        compare("Everybody", rows)
        ```

        - `random.shuffle(cards)` mixes a list. It changes the list itself, and gives nothing back.
        - `everybody[:len(a)]` takes the first players, as many as there were in A. The second group is **everybody else**. A slice can also start in the middle, and go on to the end: `cards[10:]`.
        - `abs` throws the minus away. If chance could make B 3 points worse or 3 points better, both count.
        - `[came_back for variant, _, came_back in rows if variant == "A"]` makes a new list in one line. It goes through all rows, keeps the ones of group A, and takes only `came_back` from each. The `_` is a name for a value that you don't need, here the system. In `for _ in range(1000)`, it's the number of the round.
        - `with duckdb.connect(…) as con:` closes the file by itself at the end, like `with open(…)`.
        - `{…:+.1f}` shows one digit after the point, and always a plus or a minus.

        Leave DuckDB with `.quit` first, because only one program at a time may have the file open. Then run the script in the VS Code terminal. It needs a few seconds:

        ```
        python pipelines/shuffle_test.py
        ```

        *You should see* a line like this. Your last number will be a little different every time, because it's chance:

        ```
        Everybody: -2.7 points for B. By chance: 8 of 1,000
        ```

        **How to read it:** in a world where the page doesn't matter, you'd see such a difference in about 8 of 1,000 tests. So it's very probably real. Many teams draw the line at 50 of 1,000 (5%). The number has a name that you'll hear in every interview about tests: the **p-value**. Here, it's 0.008.

        **Your turn.** And what about the players whose phone can show the page? Add a second line at the end of the script. It calls `compare` with the name `"Without old phones"`, and only with the rows whose system isn't `"Android (old)"`. A row is `(variant, system, came_back)`, so its system is `row[1]`.

        *You should see* a second line, with +0.8 points for B, and around 500 of 1,000. So here, every second shuffle brings a difference like this. That's no news for Sam.

        Watch it happen. The game takes your results, and deals the cards again and again:

        ```abtest
        shuffle
        ```

        ## Step 6. Don't look every day

        Priya has an idea: "Next time, I'll look every morning, and as soon as B wins, we stop." It sounds good, but it's one of the most famous mistakes with A/B tests. In this picture, there are 20 tests, and in **all** of them, both groups got the **same** page. So nobody can win. Each line shows the surprise of one test, day by day:

        ```abtest
        peek
        ```

        **How to read it:** at the end, about 1 of 20 tests is outside of the grey band. That's the 5% from step 5. But a line goes up and down, and if you may stop on any day, many more of them "win" at some moment. So decide **before** the test how long it runs, and look at the result once. You may look at the size of the groups every day, and you should: that's how you find a white page on the first morning, and not after two weeks.

        Answer the question, and run the checks. They run your files on other players, and your script on two tests where the answer is known.
    """),
    "objectives": [
        "**Step 1:** the two weeks of the test are there.",
        "**Step 2:** you know who's missing in group B.",
        "**Step 3:** the view `test_groups` in `sql/4.A_groups.sql` has one row for each player who always got the same page.",
        "**Step 4:** the view `results` in `sql/4.A_results.sql` says for each of them if they came back within a week.",
        "**Step 5:** `pipelines/shuffle_test.py` prints how often chance is as big as the real difference, for everybody and without the old phones.",
    ],
    "check": checks.experiment_check,
    "questions": [
        {"id": "repair", "q": "Priya wants to save the first report: \"I'll just throw 815 random players out of group A. Then both groups have the same size.\" What do you say?",
         "options": ["Good idea: after that, the two groups have the same size, and the surprise is 0",
                     "It doesn't help: group B still has no players with old phones",
                     "Better throw them out of group B, because that's the group with the mistake",
                     "It only works if the 815 players didn't come back"],
         "answer": 1,
         "explain": "The size was only the sign of the problem. The real problem is that the two groups aren't the same kind of people any more, and you can't repair that by throwing others out. You need the players who are missing.",
         "nudge": "What kind of players is missing in B? Do they disappear from A, too?"},
        {"id": "iphone", "q": "On iPhones, 46.2% came back with the old page, and 48.4% with the new one. Sam asks: \"Then let's switch it on for iPhones!\" What's wrong with that?",
         "options": ["Nothing: 2.2 points on iPhones are a lot more than the 0.8 points for everybody without an old phone", "iPhones weren't part of the test", "Whoever looks at many small groups will nearly always find one where B is ahead, only by chance", "On iPhones, the page was white, too"],
         "answer": 2,
         "explain": "On computers, B was 2.5 points behind. Does that mean the page is bad there? Probably both are chance. If the iPhones look interesting, make a new test for them, and decide before it what you want to know.",
         "nudge": "For all players without an old phone, how many of the 1,000 shuffles were at least as big? And how do the computers look in the picture?"},
        {"id": "decision", "q": "What do you tell the team?",
         "options": ["Switch it on for everybody: the first report was right", "Switch it off for ever: with 2.7 points less, the test has proved that the design is bad", "Run the same test for another month, then the difference will go away",
                     "Not yet: repair the white page, and then start a new test"],
         "answer": 3,
         "explain": "The test hasn't shown that the design is good or bad. It has shown that the page is broken on old phones, and that's worth a lot. After the repair, it's another page, so it needs a new test.",
         "nudge": "Is there a real difference on phones that can show the page? And on the others, was it the design?"},
    ],
    "hints": [
        {"cost": 1, "text": "In `sql/4.A_groups.sql`, the two places are `player_id` and `count(DISTINCT variant) = 1`. In `sql/4.A_results.sql`, they are `count(v.day) > 0`, `LEFT` and `g.started_on + 1 AND g.started_on + 7`."},
        {"cost": 1, "text": "In the script, the two places are `everybody` and `len(a):`. And the last line is `compare(\"Without old phones\", [row for row in rows if row[1] != \"Android (old)\"])`."},
    ],
    "codex": {"title": "A/B tests", "text": md("""
        **The idea:** a coin decides who gets A and who gets B. So both groups are the same kind of people, and a difference comes from the page, or from chance.

        **Before you compare, count.** `abs(a - b) / sqrt(a + b)` should be below 3 for a test with 50:50. If it isn't, there's a **sample ratio mismatch** (SRM): players get lost in one of the groups. The usual reasons are a crash, a slow page, a filter for bots, or an event that only one version sends. Don't repair the numbers. Find the reason.

        **The tables of a test:**

        | table | one row for each | who writes it |
        |---|---|---|
        | assignment | player and test: which version, and when | the server, before anything can break |
        | exposure | player who has really seen it | the app |
        | outcome | player: what happened **after** the first moment | your pipeline |

        Start with the assignment, and `LEFT JOIN` the rest. Analysing everybody who was assigned, and not only the ones who saw it, is called **intention to treat**. Leave out players who got both versions, and players who haven't had their full week yet.

        **Is it chance?** Shuffle the names of the groups 1,000 times, and count how often the difference is at least as big as the real one. This share is the **p-value**. A small one (often below 0.05) means: chance alone would rarely do that. It does **not** say how probable it is that B is better, and it doesn't say that the difference is important.

        **Three rules:** decide before the test what you measure and how long it runs. Don't stop on the first good day (**peeking**). Don't search through small groups until one of them wins.
    """)},
    "debrief": [
        ("sam", "It was one line. Old phones don't know a command that I had used, so they drew nothing. I'd have switched it on for everybody tonight, and a fifth of our players would have seen a white screen."),
        ("priya", "And I'd have sent a mail with \"+4.4 points\" to the whole company. From now on, the sizes of the groups are at the top of every test report, in red if they don't fit."),
        ("jonas", "I only asked how many there were. The simple questions are always the best ones. 🙂"),
        ("lena", "Remember this one for interviews: \"The result looked great, so I counted the groups first.\" Many people can calculate a p-value. Few of them ask who's missing."),
    ],
}
