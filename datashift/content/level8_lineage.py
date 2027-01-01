"""Task 8.L: who reads what (lineage), and what happens when a source changes. It comes after the launch page (8.4). dbt knows the tables, the player adds
the people, rehearses three changes on a copy of the warehouse, and finds the one that's green and wrong."""
from ..checks import level8_lineage as checks
from ._md import md

LINEAGE_TASK = {
    "id": "8.L",
    "added_later": True,
    "type": "field",
    "title": "Nobody uses that column",
    "skill": "Modeling",
    "xp": 130,
    "coffee": 5,
    "story": [
        ("system", "Monday, 16:20 · #app-dev"),
        ("sam", "Launch week! I'm tidying up our database tonight. Three small things: the column `signup_channel` goes, nobody uses it. `category` will be called `game_type`. And we'll save all money in cents, like the payment company does. OK for you? 🧹"),
        ("daniel", "\"Small things.\" You said that before Malta disappeared, too."),
        ("lena", "Give us until tomorrow, Sam. We don't guess. Our own code knows who reads what, and for the rest, we'll have a rehearsal."),
    ],
    "body": md("""
        A table changes in one team, and three floors up, a report stops. That's one of the most common reasons why data teams get a call at night.

        In this task, you find out **before** the change who will notice it: first on a map that dbt has drawn all along, and then on a copy of your warehouse. Two of Sam's wishes are loud. The third one is quiet, and that's the bad one.

        ## Step 1. Ask dbt who reads a table

        With every `ref()` and `source()`, you've told dbt which table reads which. So dbt can tell you who needs Sam's table `players`. In the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

        ```
        cd dbt
        dbt ls -q --select source:raw.players+ --exclude-resource-type test --output name
        ```

        *You should see* these names, maybe in another order:

        ```
        dim_players
        dim_players_history
        mart_country_month
        mart_daily_market
        stg_players
        players_history
        raw.players
        ```

        **How to read it:**

        - `dbt ls` makes a list, and builds nothing. `-q` leaves out the messages around it.
        - `source:raw.players` is the table from the app. The `+` **behind** it means: and everything that comes after it. A `+` **in front** means: and everything that comes before it.
        - `--exclude-resource-type test` leaves out your tests, and `--output name` shows only the names.

        So six of your tables are made from Sam's one. The way from a source to everything that's made from it is called **lineage**. You've seen it as a drawing in task 5.4.

        **Your turn.** Ask two more questions with the same command:

        1. What is made from `raw.games`?
        2. And the other way round: what does `mart_daily_market` need, the table of the launch page?

        *You should see* two of your tables for the first question, `stg_games` and `dim_games`. The second list is longer. `raw.bets` and `raw.players` are in it, but not `raw.games`: the launch page doesn't care about games.

        ## Step 2. The map ends too early

        Look at the first list again. Where's Maya's launch page? It reads `mart_daily_market`, but it's a Python script, and dbt only knows its own folder. Priya and Daniel have reports of their own, and dbt has never heard of them either. So the map ends at the last table, and you don't know whom to call when something breaks.

        dbt has a place for this. Something outside of dbt that reads your tables is called an **exposure**. Create `dbt/models/marts/_exposures.yml`:

        ```yaml
        version: 2

        exposures:
          - name: launch_page
            label: The launch page
            type: dashboard
            description: One page for the whole company. pipelines/launch_page.py makes it.
            owner:
              name: Maya
              email: maya@playline.example
            depends_on:
              - ref('mart_daily_market')
        ```

        **How to read it:** the `owner` is the person who has to know when something changes. `depends_on` has the tables that the page reads. Each of them needs its `ref()`, here without the brackets `{{ }}`. For `type`, dbt allows five words: `dashboard`, `notebook`, `analysis`, `ml` and `application`.

        **Your turn.** Add two more to the same list. A name is enough for the owner, they don't need an email:

        | name | type | owner | reads |
        |---|---|---|---|
        | `games_report` | `analysis` | Priya | `fct_bets` and `dim_games` |
        | `players_per_country` | `analysis` | Daniel | `dim_players` |

        Now run your first `dbt ls` again. *You should see* two new names in the list, `launch_page` and `players_per_country`. So the column that nobody uses sits in a table with two readers.

        Then build everything once, so that your warehouse is up to date:

        ```
        dbt build
        ```

        *You should see* `ERROR=0` in the last line, and `NO-OP=3`. That's short for "no operation": dbt knows the three exposures, but there's nothing to build.

        Here's your map. dbt writes it into the file `dbt/target/manifest.json`, and the game draws it:

        ```lineage
        map
        ```

        *You should see* the app's tables on the left, yours in the middle, and three people at the end.

        ## Step 3. A rehearsal

        The map says who **could** have a problem. To know what really happens, you have to try it, and never in the real warehouse. So you make a copy, change the copy, and build it.

        First, dbt needs to know that there's a second warehouse. Open `dbt/profiles.yml`, and add the last four lines. `rehearsal` starts exactly below `dev`:

        ```yaml
        playline:
          target: dev
          outputs:
            dev:
              type: duckdb
              path: ../data/warehouse.duckdb
              threads: 4
            rehearsal:
              type: duckdb
              path: ../data/rehearsal.duckdb
              threads: 4
        ```

        `target: dev` stays as it is. So `dbt build` still builds the real warehouse, and only `dbt build --target rehearsal` builds the copy.

        Now go back to the project folder, copy the file, and open the copy:

        ```
        cd ..
        copy data\\warehouse.duckdb data\\rehearsal.duckdb
        duckdb data/rehearsal.duckdb
        ```

        In there, do what Sam wants to do tonight:

        ```sql
        ALTER TABLE raw.players DROP COLUMN signup_channel;
        ```

        Type `.quit`, and build the copy:

        ```
        cd dbt
        dbt build --target rehearsal
        cd ..
        ```

        *You should see* one `ERROR`, and a long list of `SKIP`:

        ```
        ERROR creating sql view model main.stg_players ........... [ERROR in 0.05s]
        SKIP relation main.dim_players ........................... [SKIP]
        SKIP exposure players_per_country ........................ [SKIP]
        SKIP relation main.mart_daily_market ..................... [SKIP]
        SKIP exposure launch_page ................................ [SKIP]
        Binder Error: Table "p" does not have a column named "signup_channel"
        ```

        **How to read it:** `stg_players` asks for the column by its name, so DuckDB says no. (Your last line can have other words. It has the name of the column in it.) And dbt never builds a table when something in front of it is broken. That's what `SKIP` means. The skipped tables aren't empty: they still have the rows of the last good build.

        This picture shows it, too. It always shows your last `dbt build`:

        ```lineage
        map
        ```

        **Your turn.** Now Sam's second wish: `category` in `raw.games` will be called `game_type`. First look at the map, and decide who will notice. Then try it: make a fresh copy, open it, run the line below, type `.quit`, and build the copy again.

        ```sql
        ALTER TABLE raw.games RENAME COLUMN category TO game_type;
        ```

        *You should see* one `ERROR` again, but only a few `SKIP`. The launch page is fine this time, and only Priya's report has a problem. For everybody who reads a column, a new name is the same as a column that's gone.

        ## Step 4. Green and wrong

        The third wish: money in cents. A stake of €2.50 will be saved as 250. The bets that you've loaded already stay as they are, and only the new ones have cents.

        Make a fresh copy, open it, and pretend that Sam did it three days ago:

        ```sql
        UPDATE raw.bets
        SET stake = stake * 100, payout = payout * 100
        WHERE placed_at >= (SELECT max(placed_at) FROM raw.bets) - INTERVAL 3 DAY;
        ```

        Type `.quit`, and build the copy. *You should see* `ERROR=0 SKIP=0`. Nothing is red, and no test has stopped anything.

        Now look at the numbers anyway. Open the copy once more, with `duckdb -readonly data/rehearsal.duckdb` in the project folder:

        ```sql
        SELECT day, sum(turnover) AS turnover
        FROM mart_daily_market
        GROUP BY day
        ORDER BY day DESC
        LIMIT 5;
        ```

        *You should see* that the last days are far too high. That would be on Maya's page on launch night, in front of the whole board. dbt can't know it: a stake of 250 is a number like every other one.

        So you need something that sees a difference. Type `.quit`, and create `pipelines/what_changed.py`. It compares the two warehouses. Here's the first part:

        ```python
        \"\"\"Compare the warehouse with the rehearsal: which columns are different, and who reads them?\"\"\"
        import json
        import sys

        import duckdb


        def read(name):
            with open(f"dbt/target/{name}.json", encoding="utf-8") as f:
                return json.load(f)


        # After a red build, the copy still has old tables. Then there's nothing to compare.
        for result in read("run_results")["results"]:
            if result["status"] in ("error", "fail", "skipped"):
                sys.exit("The last build was red: " + result["unique_id"])

        con = duckdb.connect()
        con.execute("ATTACH 'data/warehouse.duckdb' (READ_ONLY)")
        con.execute("ATTACH 'data/rehearsal.duckdb' (READ_ONLY)")


        def sums(database, table):
            \"\"\"One number for each column. If one value is different, the number is different, too.\"\"\"
            name = f"{database}.main.{table}"
            columns = [row[0] for row in con.execute(f"DESCRIBE {name}").fetchall()]
            each = ", ".join(f'sum(hash("{c}"))' for c in columns)
            row = con.execute(f"SELECT {each} FROM {name}").fetchone()
            return dict(zip(columns, row))
        ```

        **How to read it:**

        - dbt writes two files with every build: `run_results.json` says how each table went, and `manifest.json` is the map.
        - Each `ATTACH` opens one file, and its name becomes the name of the database: `warehouse` and `rehearsal`.
        - `hash(…)` turns a value into a big number. The same value always gives the same number, and a value that's only a little different gives a completely different one. The **sum** of all these numbers doesn't depend on the order of the rows. So if two columns have the same sum, they have the same values.
        - `zip` puts the two lists together in pairs, and `dict` makes a dictionary out of them: for each column its sum.

        Below that, the second part goes through all of your models, and compares:

        ```python
        manifest = read("manifest")
        changed = []
        for key, node in manifest["nodes"].items():
            if node["resource_type"] == "model":
                before = sums("warehouse", node["name"])
                after = sums("rehearsal", node["name"])
                different = [c for c in before | after if before.get(c) != after.get(c)]
                if different:
                    changed.append(key)
                    print(f"{node['name']}: {', '.join(different)}")

        if not changed:
            sys.exit("Nothing is different.")
        ```

        `before | after` puts two dictionaries together. So a column that's only in one of them is found as well.

        Save it, and run it in the project folder:

        ```
        python pipelines/what_changed.py
        ```

        *You should see* these tables. (Is `bets_quarantine` missing? Then none of your newest bets is in quarantine.)

        ```
        bets_quarantine: stake, payout
        fct_bets: stake, payout, ggr
        mart_country_month: staked
        mart_daily_market: turnover, ggr
        stg_bets: stake, payout
        ```

        Look at `turnover` and `staked`. Nobody told the script that they're made from `stake`. It found them, because it compares what comes out, and doesn't care how it's made.

        **Your turn.** These are names of tables, but whom do you call? The map has the exposures in it, too. One of them looks like this:

        ```json
        "exposure.playline.games_report": {
          "name": "games_report",
          "owner": {"name": "Priya", "email": null},
          "depends_on": {"nodes": ["model.playline.fct_bets", "model.playline.dim_games"]}
        }
        ```

        At the end of your script, go through `manifest["exposures"].values()`. If one of the nodes of an exposure is in your list `changed`, print the name of the owner and the name of the exposure.

        *You should see* two more lines. Daniel isn't there, because no stake is in his report:

        ```
        Tell Maya: launch_page
        Tell Priya: games_report
        ```

        ## Step 5. Make it loud

        You can't have a rehearsal for a change that nobody tells you about. So teach dbt what a normal stake is. First look at yours: open the real warehouse with `duckdb -readonly data/warehouse.duckdb`.

        ```sql
        SELECT min(stake), median(stake), max(stake)
        FROM stg_bets;
        ```

        *You should see* that a typical stake is only a few euros. The **median** is the value in the middle: half of the stakes are smaller, and half of them are bigger. One rich player doesn't move it. An average would jump.

        **Your turn.** Type `.quit`, and write a singular test, `dbt/tests/stakes_in_euros.sql`. It has to find the days on which the typical stake is too high to be in euros. You know from task 5.4 how such a test works: it's a `SELECT` that finds what's wrong, and no rows means that all is well. Think about two things:

        - Only the new bets have cents. In the median of **all** bets, nobody would see them for months. So look at each **day** (in UTC) by itself.
        - Where's the limit? It should be far above the typical stake, and far below 100 times as much.

        Your copy still has the cents, so try the test there. In the terminal:

        ```
        cd dbt
        dbt build --target rehearsal
        cd ..
        ```

        *You should see* that your test says no, and that everything behind it is skipped:

        ```
        FAIL 3 stakes_in_euros ................................... [FAIL 3 in 0.06s]
        SKIP relation main.fct_bets .............................. [SKIP]
        SKIP exposure launch_page ................................ [SKIP]
        ```

        The number is the number of days, 3 or 4. Is it higher? Then your limit is too low: your very first days have only a few bets, and there, one big stake is enough.

        The wrong numbers never get to the launch page now. It keeps the last good day, and you get a red line instead of a call from the board.

        ## Step 6. What you tell Sam

        You've tried three changes. The game tries all the others for you. It does the same as you: it builds your models in memory with your newest bets, changes one column of the app, and compares.

        ```lineage
        ask
        ```

        Press Sam's three wishes first. Then choose **Any column**, and look for two kinds: a column that really nobody uses, and the ones that can change without anybody noticing.

        So what do you tell Sam? Not "no". You tell him the order. It has a name, **expand and contract**:

        1. **Add.** The new column comes next to the old one, and the app fills both.
        2. **Move.** Everybody who reads the old column changes to the new one, without a hurry. For you, that's one line in a `stg_` model, because all your other tables read that one.
        3. **Remove.** When nobody reads the old column any more, it can go.

        At no moment, something is broken. And there's one more rule: **a column never changes its meaning.** If the money is in cents, the column is called `stake_cents`. Then an old reader gets an error, and not a wrong number.

        **At work:** a program often does this before the change is made. It looks at Sam's pull request, finds the readers, and writes their names below it. Bigger companies also have a **data catalog**, for example DataHub, OpenMetadata, Collibra or Microsoft Purview. It's a page where you can search all tables, with their owners, their meaning, and their lineage down to each column. Who owns which data, who may see it, how long you keep it, and who has to know about a change: all that together is called **data governance**.

        ## Step 7. Clean up

        One last question: are your test and your script quiet when all is well? An alarm that rings every day is as bad as none. So try them on a fresh copy without any change:

        ```
        copy data\\warehouse.duckdb data\\rehearsal.duckdb
        cd dbt
        dbt build --target rehearsal
        cd ..
        python pipelines/what_changed.py
        ```

        *You should see* `ERROR=0` from dbt, and `Nothing is different.` from your script.

        Now delete the copy. All players are in it, with their emails, and in task 8.F you've seen what happens with copies that everybody forgets:

        ```
        del data\\rehearsal.duckdb
        ```

        At the end, build the real warehouse once more:

        ```
        cd dbt
        dbt build
        cd ..
        ```

        *You should see* `ERROR=0`. Now run the checks. Did dbt or Python show you an error? [Paste it here](#error).
    """),
    "objectives": [
        "**Step 2:** `dbt/models/marts/_exposures.yml` says what Maya, Priya and Daniel read.",
        "**Step 4:** `pipelines/what_changed.py` finds the columns that are different, and the people who have to know.",
        "**Step 5:** `dbt/tests/stakes_in_euros.sql` notices when the money comes in cents.",
        "**Step 7:** the copy is deleted, and the last `dbt build` of the real warehouse is green.",
    ],
    "check": checks.lineage_task,
    "questions": [
        {"id": "unknown", "q": "Why wasn't the launch page in your first list, although it reads one of these tables?",
         "options": ["The page only reads the table once a day, and not all the time",
                     "The page opens the warehouse read-only, and dbt doesn't count that",
                     "dbt finds its arrows in `ref()` and `source()`, and the page has none",
                     "`dbt ls` leaves out everything that wasn't built in the last hour"],
         "answer": 2,
         "explain": "A script, a dashboard or an Excel file has no `ref()`, so dbt can't know about it. Somebody has to write it down, and an exposure is the place for it.",
         "nudge": "How does dbt know that `stg_players` reads `raw.players`?"},
        {"id": "morning", "q": "Sam drops `signup_channel` tonight, and nobody repairs anything. What's on the launch page a week later?",
         "options": ["The last good day from this week, because the table behind it isn't built any more",
                     "The numbers of every day, because the page doesn't show the sign-up channel",
                     "Nothing: `mart_daily_market` is empty, so the page has no numbers to show",
                     "An error from DuckDB, with the name of the column that's missing"],
         "answer": 0,
         "explain": "dbt skips every table behind the broken one, and the old rows stay in it. The page opens without an error. Only its dates tell you that something is wrong.",
         "nudge": "What do the skipped tables have in them?"},
        {"id": "misses", "q": "Which change would your script **not** find?",
         "options": ["One stake of 80,000 is one cent higher than before",
                     "A column in `dim_players` has got a new name",
                     "The last ten rows of `fct_bets` are missing",
                     "Two bets have swapped their stakes"],
         "answer": 3,
         "explain": "The script adds up each column alone. After a swap, the column has the same values as before, only in other rows, so its sum is the same. To find that, hash the stake together with the `bet_id`.",
         "nudge": "The sum doesn't depend on the order of the rows. When is that a problem?"},
        {"id": "average", "q": "A colleague's test takes the average stake of **all** bets, with a limit of €100. There are 80,000 old bets with €4 on average, and 400 new ones a day. Tonight, the cents arrive. When does this test say no?",
         "options": ["Tomorrow, because an average always jumps",
                     "After about two months",
                     "Never, because the old bets are still in euros",
                     "After about ten years"],
         "answer": 1,
         "explain": "Every day, 400 bets with about 400 come in. Together with the 80,000 old ones, the average needs about 64 days to reach 100. And for all that time, the page is wrong.",
         "nudge": "After one day: 80,000 bets with 4, and 400 bets with 400. What's the average of all of them?"},
        {"id": "order", "q": "Next month, Sam wants to save the country as a code (`MT` instead of `Malta`), in the same column as now. What do you tell him?",
         "options": ["\"Fine, but do it on a Sunday night, when nobody looks at the reports.\"",
                     "\"Fine, but put the codes into a new column, and fill both until we've moved.\"",
                     "\"Please don't change anything. The data team can't work with codes.\"",
                     "\"Go ahead, and tell us the next morning which rows are different.\""],
         "answer": 1,
         "explain": "Expand and contract: first the new column `country_code` next to the old one, then the readers move, and at the end the old one goes. The meaning of `country` never changes.",
         "nudge": "At no moment, something should be broken. And Sam should still get what he wants."},
    ],
    "hints": [
        {"cost": 1, "text": "The end of the script is a loop with one `if` in it: `for exposure in manifest[\"exposures\"].values():`, and then `if any(key in changed for key in exposure[\"depends_on\"][\"nodes\"]):`. The name of the owner is `exposure[\"owner\"][\"name\"]`."},
        {"cost": 1, "text": "The test groups `{{ ref('stg_bets') }}` by the day, `cast(placed_at at time zone 'UTC' as date)`, and keeps only some of the days with `having median(stake) > …`."},
    ],
    "codex": {"title": "Lineage, and changes in a source", "text": md("""
        **Lineage** is the way from a source to everything that's made from it. dbt knows it from `ref()` and `source()`: `dbt ls --select source:raw.players+` lists what comes after a table, and `+mart_daily_market` what comes before it. Dashboards and scripts aren't on this map until you write them down as **exposures**, each with an owner.

        When a source changes, there are two kinds of trouble. A column that's gone or has a new name is **loud**: the build is red, and the tables behind it keep their old rows. A column with a new meaning is **silent**: everything is green, and the numbers are wrong. Rehearse a change on a copy, compare the result column by column, and write a test for the silent kind.

        The safe order is **expand and contract**: add the new column, move all readers, remove the old one. A column never changes its meaning.

        **Data governance** is the word for the rules around it: who owns which data, what a number means, who may see it, how long you keep it, and who has to know about a change.
    """)},
    "debrief": [
        ("sam", "OK, OK. `game_type` gets its own column, and so do the cents. That's 20 minutes more work for me, and no call at night. 😅"),
        ("priya", "And `signup_channel` stays, please! It's in my slides for the launch party. Nobody asked *me* if I use it."),
        ("lena", "That's why the map needs people on it. By the way: \"A source changed its schema. What did you do?\" is a typical question in interviews for this job. You have a real answer now: the map, the rehearsal, and the test for the quiet one."),
    ],
}
