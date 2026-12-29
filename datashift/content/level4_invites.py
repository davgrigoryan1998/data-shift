"""Task 4.R: who invited whom? Recursive queries: a tree of invitations, players in a circle, and groups who share devices.
It comes after the streaks (4.S), because the player then writes views with several WITH blocks."""
from ..checks import level4_invites as checks
from ._md import md

INVITE_TASK = {
    "id": "4.R",
    "added_later": True,
    "type": "field",
    "title": "Who invited whom?",
    "skill": "SQL",
    "xp": 120,
    "coffee": 4,
    "sample": "invites",
    "story": [
        ("maya", "Three streamers work with us. They get 2 euros for **every player in their tree**: the friends they invited, the friends of these friends, and so on. Spin Doctor says that we pay for less than half of them."),
        ("sam", "My report has three joins, so it knows three levels. I thought nobody goes deeper than that. Should I add a fourth one?"),
        ("jonas", "While you're there: every invited friend also brings 10 euros to the player who invited them. I have the feeling that somebody plays this game alone, with many accounts."),
        ("lena", "Both are the same kind of question: follow a line, and you don't know how long it is. There's one tool in SQL for that. Take your time, because it can also run forever."),
    ],
    "body": md("""
        Some data points at itself: a player was invited by a player, an employee has a boss who has a boss, a folder is in a folder. With a normal join, you go **one** step. With a **recursive query**, you go on until there's nothing left. Interviewers like this topic, because it shows quickly who only knows the words, and who has seen what can go wrong.

        ## Step 1. Get the invitations

        A small program of the game writes the players into a file of its own. So nothing can happen to your warehouse. Run it in the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

        ```
        python -m datashift.tools.friend_invites
        ```

        *You should see:*

        ```
        Writing the invitations to data/invites.duckdb …
        Done. These tables are in it:
          players      1,231 players, and who invited them
          logins       1,740 rows: which player has used which device
          partners         3 streamers who get paid for their tree
        ```

        Open this file with DuckDB, in the same terminal. Let it stay open for the whole task:

        ```
        duckdb data/invites.duckdb
        ```

        The line now begins with `D`. That's the DuckDB prompt, and every query of this task goes there. Look at a few players first:

        ```sql
        SELECT * FROM players WHERE player_id BETWEEN 2201 AND 2208 ORDER BY player_id;
        ```

        *You should see:*

        ```
        ┌───────────┬────────────┬────────────┐
        │ player_id │ joined_on  │ invited_by │
        │   int32   │    date    │   int32    │
        ├───────────┼────────────┼────────────┤
        │      2201 │ 2026-01-09 │       NULL │
        │      2202 │ 2026-02-01 │       2201 │
        │      2203 │ 2026-01-31 │       2201 │
        │      2204 │ 2026-02-23 │       2202 │
        │      2205 │ 2026-02-22 │       2202 │
        │      2206 │ 2026-02-21 │       2203 │
        │      2207 │ 2026-03-16 │       2204 │
        │      2208 │ 2026-04-08 │       2207 │
        └───────────┴────────────┴────────────┘
        ```

        **How to read it:** `invited_by` is the number of another player in the same table. Player 2201 came without a code, so there's nothing. Player 2208 was invited by 2207, who was invited by 2204, who was invited by 2202, who was invited by 2201.

        ## Step 2. Down the tree

        How many friends did Spin Doctor (player 3003) invite? That's easy:

        ```sql
        SELECT count(*) AS level_1 FROM players WHERE invited_by = 3003;
        ```

        *You should see* 12. And how many friends did these 12 invite? For the next level, the table is joined with itself:

        ```sql
        SELECT count(*) AS level_2
        FROM players AS a
        JOIN players AS b ON b.invited_by = a.player_id
        WHERE a.invited_by = 3003;
        ```

        *You should see* 15. Every level needs one more join. That's what Sam's report does, and it stops after three. A **recursive query** repeats the join by itself. Watch it with a few players:

        ```sql watch
        WITH RECURSIVE found AS (
            SELECT player_id, 0 AS level
            FROM players
            WHERE invited_by IS NULL
            UNION ALL
            SELECT p.player_id, f.level + 1
            FROM found AS f
            JOIN players AS p ON p.invited_by = f.player_id
        )
        SELECT * FROM found;
        ```

        **How to read it:** the block has two queries. The first one is the **start**, and runs once. The second one is the **step**. It reads from `found`, so from itself, but it only sees the rows of the last round. When a round finds nothing new, it's over.

        **Your turn.** In VS Code, create `sql/4.R_tree.sql`, and write what belongs in the two places with `…`:

        ```sql
        CREATE OR REPLACE VIEW tree AS
        WITH RECURSIVE found AS (
            SELECT player_id AS top, player_id, 0 AS level
            FROM players
            WHERE invited_by IS NULL
            UNION ALL
            SELECT f.top, p.player_id, … AS level
            FROM found AS f
            JOIN players AS p ON p.invited_by = …
        )
        SELECT * FROM found;
        ```

        There's one more column than in the film: `top` is the player at the top of the tree. Everybody takes it along from the row above.

        Save the file, run it at the DuckDB prompt, and look at the players from step 1. If the prompt doesn't come back after a few seconds, press **Ctrl+C**. Then the query goes round in circles, and one of the two places isn't right.

        ```
        .read sql/4.R_tree.sql
        ```

        ```sql
        SELECT * FROM tree WHERE top = 2201 ORDER BY level, player_id;
        ```

        *You should see* eight players: 2201 on level 0, and 2208 on level 4. Now the question from Maya. How many players are in the trees of the streamers, and for how many of them did the old report pay?

        ```sql
        SELECT s.name,
               count(*) AS players,
               count(*) FILTER (WHERE t.level <= 3) AS paid_for,
               max(t.level) AS levels
        FROM partners AS s
        JOIN tree AS t ON t.top = s.player_id
        WHERE t.level > 0
        GROUP BY s.name
        ORDER BY players DESC;
        ```

        *You should see:*

        ```
        ┌─────────────┬─────────┬──────────┬────────┐
        │    name     │ players │ paid_for │ levels │
        │   varchar   │  int64  │  int64   │ int32  │
        ├─────────────┼─────────┼──────────┼────────┤
        │ Spin Doctor │     114 │       45 │     11 │
        │ LuckyLena   │      76 │       38 │      8 │
        │ NightOwl    │      55 │       26 │      9 │
        └─────────────┴─────────┴──────────┴────────┘
        ```

        Spin Doctor was right. A fourth join wouldn't have helped much, because this tree has eleven levels. And next month, there may be twelve.

        ## Step 3. Players who aren't in any tree

        A good habit: after such a query, count if everybody is there.

        ```sql
        SELECT (SELECT count(*) FROM players) AS players,
               (SELECT count(*) FROM tree) AS in_a_tree;
        ```

        *You should see* 1,231 and 1,204. So 27 players have no place in any tree. Who are they?

        ```sql
        SELECT player_id, invited_by
        FROM players
        WHERE player_id NOT IN (SELECT player_id FROM tree)
        ORDER BY player_id
        LIMIT 6;
        ```

        *You should see* six players, and all of them were invited by somebody. Take the first one, 2301, and go **up** this time: who invited them, and who invited that player?

        ```sql
        WITH RECURSIVE up AS (
            SELECT player_id, invited_by, 1 AS step
            FROM players
            WHERE player_id = 2301
            UNION ALL
            SELECT p.player_id, p.invited_by, u.step + 1
            FROM up AS u
            JOIN players AS p ON p.player_id = u.invited_by
            WHERE u.step < 7
        )
        SELECT * FROM up;
        ```

        *You should see:*

        ```
        ┌───────────┬────────────┬───────┐
        │ player_id │ invited_by │ step  │
        │   int32   │   int32    │ int32 │
        ├───────────┼────────────┼───────┤
        │      2301 │       2303 │     1 │
        │      2303 │       2302 │     2 │
        │      2302 │       2301 │     3 │
        │      2301 │       2303 │     4 │
        │      2303 │       2302 │     5 │
        │      2302 │       2301 │     6 │
        │      2301 │       2303 │     7 │
        └───────────┴────────────┴───────┘
        ```

        **How to read it:** in the fourth row, you're back at 2301. These three have invited each other in a **circle** (the technical word is *cycle*). How is that possible? Until last spring, you could enter the code of a friend weeks after you had joined. So the first of them entered the code of the last one, and everybody got 10 euros.

        `WHERE u.step < 7` is an emergency brake. Without it, this query would run until you press Ctrl+C or the memory is full. In a job at night, nobody presses Ctrl+C.

        A better way: remember the way, and stop at a player who's already on it. Watch the last column:

        ```sql watch
        WITH RECURSIVE walk AS (
            SELECT player_id AS start, invited_by AS now, [player_id] AS path
            FROM players
            WHERE player_id = 7
            UNION ALL
            SELECT w.start, p.invited_by, list_append(w.path, w.now)
            FROM walk AS w
            JOIN players AS p ON p.player_id = w.now
            WHERE NOT list_contains(w.path, w.now)
        )
        SELECT * FROM walk;
        ```

        `start` stays the same, `now` is one step further in every round, and `path` is a list of everybody on the way. In the last row, `now` is 7 again, and so is `start`: that's a circle.

        **Your turn.** Create `sql/4.R_circles.sql`. It lets everybody walk who was invited, and keeps the ones who come back to themselves:

        ```sql
        CREATE OR REPLACE VIEW circles AS
        WITH RECURSIVE walk AS (
            SELECT player_id AS start, invited_by AS now, [player_id] AS path
            FROM players
            WHERE invited_by IS NOT NULL
            UNION ALL
            SELECT w.start, p.invited_by, list_append(w.path, w.now)
            FROM walk AS w
            JOIN players AS p ON p.player_id = w.now
            WHERE NOT list_contains(…, w.now)
        )
        SELECT list_min(path) AS circle, start AS player_id
        FROM walk
        WHERE …;
        ```

        `list_min(path)` takes the smallest number on the way. For all players of one circle, that's the same number, so it's a good name for the circle. Run the file, and look at the circles:

        ```
        .read sql/4.R_circles.sql
        ```

        ```sql
        SELECT circle, count(*) AS players, list(player_id ORDER BY player_id) AS who
        FROM circles
        GROUP BY circle
        ORDER BY circle;
        ```

        *You should see:*

        ```
        ┌────────┬─────────┬────────────────────────────────┐
        │ circle │ players │              who               │
        │ int32  │  int64  │            int32[]             │
        ├────────┼─────────┼────────────────────────────────┤
        │   2301 │       3 │ [2301, 2302, 2303]             │
        │   2310 │       1 │ [2310]                         │
        │   4178 │       4 │ [4178, 5450, 5950, 6619]       │
        │   4289 │       5 │ [4289, 5028, 5334, 5716, 6225] │
        │   4949 │       2 │ [4949, 4951]                   │
        │   5677 │       1 │ [5677]                         │
        └────────┴─────────┴────────────────────────────────┘
        ```

        A circle with one player? They've entered their own code. The picture reads both of your files. The numbers on the left are the levels from your view `tree`, and on the right, you see the players from your view `circles`:

        ```invites
        tree
        ```

        ## Step 4. One person, many accounts?

        The table `logins` says which player has used which device. If two accounts share a phone, maybe it's the same person. And if A shares a phone with B, and B shares a tablet with C, all three belong together. That's the same kind of question again, only without a top. Watch the start with pairs, and how they grow:

        ```sql watch
        WITH RECURSIVE reach AS (
            SELECT player_id, other
            FROM pairs
            UNION
            SELECT r.player_id, p.other
            FROM reach AS r
            JOIN pairs AS p ON p.player_id = r.other
        )
        SELECT player_id, min(other) AS group_id
        FROM reach
        GROUP BY player_id;
        ```

        Did you see that there's no `ALL` after `UNION` this time? With `UNION`, a row that's already there doesn't count as new. From 1 you come to 2, and from 2 back to 1, but this circle stops by itself. So here you need no path.

        In the end, everybody gets the smallest number that they can reach. Whoever has the same number is in the same group.

        **Your turn.** Create `sql/4.R_groups.sql`. This time, it runs as it is:

        ```sql
        CREATE OR REPLACE VIEW device_groups AS
        WITH RECURSIVE pairs AS (
            SELECT DISTINCT a.player_id, b.player_id AS other
            FROM logins AS a
            JOIN logins AS b ON b.device = a.device
        ),
        reach AS (
            SELECT player_id, other
            FROM pairs
            UNION
            SELECT r.player_id, p.other
            FROM reach AS r
            JOIN pairs AS p ON p.player_id = r.other
        )
        SELECT min(other) AS group_id, player_id
        FROM reach
        GROUP BY player_id;
        ```

        Run it, and look at the biggest groups:

        ```
        .read sql/4.R_groups.sql
        ```

        ```sql
        SELECT group_id, count(*) AS players
        FROM device_groups
        GROUP BY group_id
        ORDER BY players DESC, group_id
        LIMIT 4;
        ```

        *You should see* a group with **82 players**, and then groups with 4. Have you found a gang? Look at the devices before you write to Jonas:

        ```sql
        SELECT device, count(*) AS players
        FROM logins
        GROUP BY device
        ORDER BY players DESC, device
        LIMIT 4;
        ```

        *You should see* that 51 players have used `dev-5ba7`. Sam knows it: that's a tablet in a sports bar, and everybody can play on it. One device like this connects people who have never met.

        **Your turn.** Leave out all devices with more than 10 players. In `pairs`, add this line under the `JOIN`, and write what belongs in the place with `…`:

        ```sql
        WHERE a.device IN (SELECT device FROM logins GROUP BY device HAVING …)
        ```

        Run the file again, and then the query for the biggest groups. *You should see* 8 players in the first group, 5 in the second one, and then 4. The picture shows both of them, and a guest of the bar. Players with the same colour are in the same group:

        ```invites
        groups
        ```

        So is the group with 8 the one that Jonas is looking for? One more number helps: how many of them were invited by somebody **from the same group**?

        ```sql
        SELECT g.group_id,
               count(*) AS players,
               count(i.player_id) AS invited_inside
        FROM device_groups AS g
        JOIN players AS p ON p.player_id = g.player_id
        LEFT JOIN device_groups AS i
               ON i.player_id = p.invited_by AND i.group_id = g.group_id
        GROUP BY g.group_id
        HAVING count(*) >= 5
        ORDER BY invited_inside DESC;
        ```

        *You should see:*

        ```
        ┌──────────┬─────────┬────────────────┐
        │ group_id │ players │ invited_inside │
        │  int32   │  int64  │     int64      │
        ├──────────┼─────────┼────────────────┤
        │     2401 │       8 │              7 │
        │     2501 │       5 │              1 │
        └──────────┴─────────┴────────────────┘
        ```

        **How to read it:** in the first group, everybody except one was invited by another account of the group, and there are five devices. That's 70 euros for one person with many phones, probably. In the second one, five players share a single tablet, and only one of them brought a friend. That looks like a family in a living room.

        A query can show you where to look. It can't prove anything. A person should check these accounts before somebody loses their money.

        Leave DuckDB with `.quit`, answer the questions, and run the checks. They run your three files on other players, too.
    """),
    "objectives": [
        "**Step 1:** the invitations are there.",
        "**Step 2:** the view `tree` in `sql/4.R_tree.sql` goes down to the last level.",
        "**Step 3:** the view `circles` in `sql/4.R_circles.sql` finds the players who have invited each other in a circle.",
        "**Step 4:** the view `device_groups` in `sql/4.R_groups.sql` finds players who are connected by their devices.",
    ],
    "check": checks.invites_check,
    "questions": [
        {"id": "owed", "q": "Spin Doctor gets 2 euros for every player in their tree. Sam's report only paid for three levels. How much does Playline still owe them?",
         "options": ["€90", "€138", "€228", "€276"],
         "answer": 1,
         "explain": "114 players are in the tree, and the report paid for 45. The other 69 are on level 4 or deeper, so it's 69 × 2 = 138 euros.",
         "nudge": "Take the row of Spin Doctor in step 2. How many players are in the tree, and for how many of them did the report pay?"},
        {"id": "outside", "q": "27 players aren't in any tree, but only 16 of them are in a circle. What about the other 11?",
         "options": ["They joined without a code, so nobody invited them, and they start their own tree",
                     "They've used a device with more than 10 players",
                     "Somebody in a circle invited them, or a friend of theirs did",
                     "They were invited by a player who has left, so the way up ends there"],
         "answer": 2,
         "explain": "They hang below a circle, like 2304 and 2305 in the picture. They have done nothing wrong. But a query that starts at the top never reaches them, because above them, there is no top.",
         "nudge": "Look at 2304 in the picture of step 3. Who invited them?"},
        {"id": "union", "q": "Sam writes `UNION ALL` in `sql/4.R_groups.sql`, \"because it's faster\". What happens?",
         "options": ["The query never ends: every pair leads back to itself, again and again",
                     "Nothing changes, because `min` ignores the rows that are there twice",
                     "Some groups are cut into two pieces, because the rounds run at the same time",
                     "DuckDB stops at once, and says that a recursive query needs `UNION`"],
         "answer": 0,
         "explain": "If 1 and 2 share a phone, you go from 1 to 2, back to 1, and so on. `UNION` throws away what's already there, so one round finds nothing new. With `UNION ALL`, every round finds something.",
         "nudge": "When does a recursive query stop? And does `UNION ALL` ever throw a row away?"},
    ],
    "hints": [
        {"cost": 1, "text": "In `sql/4.R_tree.sql`, the two places are `f.level + 1` and `f.player_id`. In `sql/4.R_circles.sql`, they are `w.path` and `now = start`. In `sql/4.R_groups.sql`, it's `count(*) <= 10`."},
    ],
    "codex": {"title": "Recursive queries", "text": md("""
        **When?** A row points at another row of the same table, and you don't know how many steps it takes: bosses, folders, categories, invitations, the parts of a machine, or which table is made from which.

        ```sql
        WITH RECURSIVE found AS (
            -- the start: runs once
            SELECT …
            UNION ALL
            -- the step: every round
            SELECT … FROM found JOIN …
        )
        SELECT * FROM found;
        ```

        It ends when a round finds nothing new. If the data has a **circle** (cycle), that never happens. There are three ways out:

        | way | good for |
        |---|---|
        | `UNION` without `ALL` | when a row that comes back is exactly the same |
        | a list with the path, and stop if somebody's already in it | when you want to find the circles |
        | a limit for the level | as an emergency brake, but it hides the problem |

        **Everybody who's connected** (connected components): start with pairs, use `UNION`, and give everybody the smallest number that they can reach. With millions of rows, that gets slow, and people use Spark or a tool for graphs.

        **Look out for hubs.** One shared device, office address or test phone number connects thousands of people. Leave out values that belong to too many.

        **In other databases:** Postgres, MySQL, Snowflake and BigQuery write `WITH RECURSIVE`. SQL Server writes only `WITH`, and stops with an error after 100 rounds. Postgres can also find circles by itself, with `CYCLE`.

        **After every tree query, count:** are all rows there? Whoever is in a circle, or points at somebody who isn't there, is silently missing.
    """)},
    "debrief": [
        ("maya", "Spin Doctor has got the missing 138 euros, and the other two got theirs. They hadn't even noticed!"),
        ("sam", "My report has one query now, not three joins. And you can't enter your own code any more. I still can't believe that worked."),
        ("jonas", "I called the person with the eight accounts. They have a drawer full of old phones. And the five on one tablet? A grandmother, her children, and very loud Sundays."),
        ("lena", "In an interview, everybody can write the tree of employees. Then comes the question: \"What if there's a circle in the data?\" Now you've seen one."),
    ],
}
