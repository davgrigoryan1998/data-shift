"""Task 2.D: Support's report with pandas. Priya's script has no error, and four silent mistakes that almost cancel each other out.
The player sees them line by line, and builds the report again, with a total that has to fit."""
from ..checks import level2_pandas as checks
from ._md import md

PANDAS_TASK = {
    "id": "2.D",
    "added_later": True,
    "type": "field",
    "title": "Only ten euros",
    "skill": "Python",
    "xp": 110,
    "coffee": 4,
    "story": [
        ("priya", "Every month, I work out how much money Support gives to unhappy players, for each country. I do it in Python, with pandas. For November, Support says €20,675.14, and my script says €20,685.14. It's only ten euros… can we just leave it? 🙈"),
        ("maya", "I don't mind ten euros. But where's Namibia? We've had players there since October, and I'm sure that some of them were unhappy."),
        ("lena", "Eight lines, no error, and a number that looks almost right. That's the most dangerous kind of script. Please build it again, and look at what every line does."),
    ],
    "body": md("""
        **pandas** is Python's toolbox for tables. Analysts use it every day, many job ads ask for it, and in lots of companies, somebody has a pandas script that a data engineer has to make safe. That's your job today.

        You already know what to do with a table: filter, join, group. In SQL, you've done it many times. pandas does the same in Python. But it also **guesses** a lot, and when a guess is wrong, it doesn't say anything.

        **The result** is `data/lake/goodwill_by_country.csv`, with one row for each country:

        | column | what's in it |
        |---|---|
        | `country` | for example `MT`, or `unknown` for people without an account |
        | `credits` | how many times Support gave money |
        | `amount` | how much, in euros |

        ## Step 1. Look at the ten euros

        First, pandas has to be on your computer. It's in the list of the game's libraries, so maybe it's there already. Run this in the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

        ```
        python -m pip install -r requirements.txt
        ```

        *You should see* many lines with `Requirement already satisfied`, or a line with `Successfully installed` and `pandas` in it. Both are fine. The download has about 25 MB.

        Now get the files from Support, and Priya's script:

        ```
        python -m datashift.tools.support_files
        ```

        *You should see:*

        ```
        Writing Support's export for November 2026 …
        Done.
          data/support/credits_2026-11.csv      the money that Support gave to players
          data/support/players.csv              where each player lives
          pipelines/priya_goodwill.py           Priya's script
        ```

        Run the script:

        ```
        python pipelines/priya_goodwill.py
        ```

        *You should see* eight countries, and this line at the end:

        ```
        All together: 20685.14
        ```

        Now open `data/support/credits_2026-11.csv` in VS Code, and go to its last line. There's the total that Support's own tool has worked out: `20.675,14`. That's the German way to write it, with a point for the thousands and a comma for the cents. The difference is exactly ten euros.

        ## Step 2. What does every line do?

        Open `pipelines/priya_goodwill.py`. These are the lines that matter:

        ```python
        credits = pd.read_csv("data/support/credits_2026-11.csv", sep=";", decimal=",", thousands=".")
        players = pd.read_csv("data/support/players.csv", sep=";")
        both = credits.merge(players, on="player")
        report = both.groupby("country")["amount"].sum()
        ```

        **How to read it:**

        - `read_csv` reads a file into a **DataFrame**. That's a table in the memory, with rows and columns, like the result of a query.
        - `sep`, `decimal` and `thousands` say how this file is written.
        - `merge` is the `JOIN`. `on="player"` is the column that both tables have.
        - `groupby(…)[…].sum()` is `GROUP BY` with `SUM`.

        It looks fine, doesn't it? The game has run it on a copy of your files, and has stopped after every line to look at the tables. Press a line to see its table:

        ```frames
        priya
        ```

        **How to read it:** the bar is the money in the table, and the thin line across it is Support's total. That's where the last bar should end. Red lines have a problem, and Python didn't say a word about any of them.

        So it was never about ten euros. €1,667.99 were counted twice, and €1,657.99 were missing. The two only look like almost nothing when you put them together. If you test data, this is worth remembering: **a small difference can be two big ones**.

        ## Step 3. Read everything as text

        The first problem comes from guessing. Create the file `pipelines/goodwill.py` in VS Code:

        ```python
        import pandas as pd

        credits = pd.read_csv("data/support/credits_2026-11.csv", sep=";")
        print(credits.dtypes)
        print(credits["amount"].head(3).sum())
        ```

        `dtypes` shows which type every column has, and `head(3)` takes the first three rows. Run it:

        ```
        python pipelines/goodwill.py
        ```

        *You should see:*

        ```
        credit        str
        date          str
        player    float64
        reason        str
        amount        str
        dtype: object
        12,5012,505,00
        ```

        **How to read it:** `str` is text (an older pandas calls it `object`), and `float64` is a number with decimals. Two things went wrong here, without any error:

        - `player` is a number now. So the player `098119` has become `98119.0`, and nobody will find them in the app.
        - `amount` is still text, because of the commas. And the sum of three texts is one long text. `12,50` and `12,50` and `5,00` should be 30 euros.

        The safe way: let pandas guess **nothing**. Read every column as text, and then change only the ones that you need as numbers. Replace the lines below the `import` with these:

        ```python
        credits = pd.read_csv("data/support/credits_2026-11.csv", sep=";", dtype=str, keep_default_na=False)
        credits["amount"] = credits["amount"].str.replace(".", "").str.replace(",", ".").astype(float)
        print(round(credits["amount"].sum(), 2))
        ```

        **How to read it:**

        - `dtype=str` keeps every column as text. A player number isn't a number that you calculate with, so it should stay the way it is.
        - `keep_default_na=False` also turns off a guess: pandas has a list of words that it reads as \"nothing\". You'll meet one of them in step 5.
        - `.str.replace(…)` changes the text in every row at once, without a loop. First, the point of `1.250,00` goes away, and then the comma becomes a point. The other way round, it would be wrong.
        - `.astype(float)` turns the texts into numbers.

        Run it. *You should see* `42033.27`. That's a real number, but far too big. Do you know why?

        ## Step 4. Only real credits, and each one once

        The last row isn't a credit. It's the total, so all the money is in there twice. You need this number, but not in the table. This is how you filter in pandas, on a small example:

        ```python
        big = bets["stake"] > 4
        print(big)
        print(bets[big])
        ```

        ```
        0     True
        1     True
        2    False
        Name: stake, dtype: bool
          player  stake
        0   anna    5.0
        1    ben   20.0
        ```

        **How to read it:** `bets["stake"] > 4` gives one answer for each row, `True` or `False`. With these answers in the brackets, only the rows with `True` stay. That's the `WHERE` of pandas. The numbers on the left are the **index**: the name of each row. Most of the time, you can ignore it.

        Now for your file. Write these two lines in the place of the `print`:

        ```python
        total = credits.loc[credits["credit"] == "TOTAL", "amount"].item()
        credits = credits[credits["credit"] != "TOTAL"]
        ```

        `.loc[rows, column]` takes both at once: which rows, and which column. `.item()` takes the only value out of it, so `total` is a normal number.

        There's one more problem. Support's tool exports the credits page by page, and the last rows of each page come a second time on the next one.

        **Your turn.** Take out the repeated rows with `credits.drop_duplicates()`. It doesn't change the table, but gives you a new one, so give it the name `credits` again. Then print two numbers next to each other: the sum of `amount`, rounded to two digits, and `total`.

        *You should see* `20675.14 20675.14`. This is the first number today that you can trust, because two ways lead to it.

        From here on, the game also follows **your** script. Come back to this picture after every step:

        ```frames
        own
        ```

        ## Step 5. One country for each credit

        **Your turn.** Read `data/support/players.csv` into `players`, in the same safe way as the credits. Then put the tables together:

        ```python
        both = credits.merge(players, on="player", how="left", validate="many_to_one")
        ```

        **How to read it:** `how="left"` is the `LEFT JOIN`, so every credit stays, even without a player. And `validate` is a promise: many credits can belong to one player, but every player is in the right table only **once**. pandas checks that for you.

        Run it. *You should see* an error, and its last lines start like this:

        ```
        pandas.errors.MergeError: Merge keys are not unique in right dataset; not a many-to-one merge
        ```

        Good! That's the mistake that Priya's script made in silence. Look at the players who are there more than once. Put this line above the `merge` for a moment:

        ```python
        print(players[players["player"].duplicated(keep=False)].sort_values("player").head(4))
        ```

        *You should see:*

        ```
             player country       since
        278  002533      BR  2024-04-09
        760  002533      SE  2024-01-24
        183  005118      SE  2024-08-20
        421  005118      EE  2024-05-06
        ```

        These players have moved. The first one lives in Brazil now, and lived in Sweden before. Maya needs the country where they live now, so keep only the newest row. Replace the `print` with this line:

        ```python
        players = players.sort_values("since").drop_duplicates("player", keep="last")
        ```

        **How to read it:** sort by date, and then keep the last row of each player. In SQL, you'd use `ROW_NUMBER()` for that. The dates are text, but `2024-04-09` starts with the year, so they sort in the right order.

        Run it again. *You should see* no error now.

        And Namibia? Its short name is `NA`, and `NA` also means \"not available\". So pandas reads it as \"nothing\", and a whole country is gone. If you've read `players.csv` with `keep_default_na=False`, that can't happen to you. Look at your picture in step 4: does it say that `NA` is still there?

        ## Step 6. The report, and a check that says no

        ```python
        report = both.groupby("country").agg(credits=("credit", "count"), amount=("amount", "sum")).round(2).reset_index()
        print(report)
        print(round(report["amount"].sum(), 2), total)
        ```

        **How to read it:** `agg` makes the new columns. `amount=("amount", "sum")` means: the new column `amount` is the sum of the old column `amount`. After a `groupby`, the country is the index, and `reset_index()` makes a normal column out of it again.

        Run it. *You should see* nine countries, with Namibia. But the two numbers aren't the same: `20090.14 20675.14`. €585.00 have disappeared again!

        That's a difference to SQL that many people don't know. In SQL, `GROUP BY` makes a group for `NULL`, too. pandas leaves these rows out. 39 credits have no country: most of them went to guests without an account.

        **Your turn.** Give them a country before the `groupby`. `both["country"].fillna("unknown")` puts `unknown` into every empty place. It also gives you a new column, so store it in `both["country"]`.

        *You should see* `20675.14 20675.14` again, and ten rows.

        But will you still compare the two numbers in March? Let the script do it. Replace the last `print` with this:

        ```python
        if round(report["amount"].sum(), 2) != total:
            raise ValueError("The report doesn't have the same total as Support")
        report.to_csv("data/lake/goodwill_by_country.csv", index=False)
        ```

        **How to read it:** `raise` stops the script with an error, so there's no file with a wrong number. `index=False` leaves out the numbers on the left. Without it, your file gets one more column without a name.

        Run it one last time, and look at your picture in step 4. The last bar should end exactly on the line.

        ## Step 7. The same in SQL

        DuckDB can read a DataFrame like a table: you just write its name after `FROM`. Put this at the end of your file, and run it:

        ```python
        import duckdb

        print(duckdb.sql('''
            SELECT coalesce(country, 'unknown') AS country, count(*) AS credits, round(sum(amount), 2) AS amount
            FROM credits
            LEFT JOIN players USING (player)
            GROUP BY 1
            ORDER BY 1
        '''))
        ```

        *You should see* the same ten rows.

        **How to read it:** `USING (player)` is short for `ON players.player = credits.player`, and the 1 in `GROUP BY 1` means "the first column of the `SELECT`".

        So you don't have to choose one of the two forever:

        | you want | pandas | SQL |
        |---|---|---|
        | some rows | `t[t["x"] > 4]` | `WHERE x > 4` |
        | every row once | `t.drop_duplicates()` | `SELECT DISTINCT` |
        | two tables together | `a.merge(b, on="id", how="left")` | `LEFT JOIN b USING (id)` |
        | one row for each group | `t.groupby("x").agg(…)` | `GROUP BY x` |
        | another word for \"nothing\" | `.fillna("unknown")` | `coalesce(x, 'unknown')` |

        **When do you take which?** pandas loads the whole table into the memory. That's great for a file with some thousand rows, for a chart, or for a quick look at new data. But remember the night server with 512 MB. For millions of rows, or when the data is already in a database, SQL is faster, and it doesn't move anything.

        You can leave the SQL part in your file or delete it. Then answer the question, and run the checks. They run your script on another month, and once with a total that's wrong on purpose.
    """),
    "objectives": [
        "**Step 1:** pandas is installed, and Support's files are there.",
        "**Steps 3 and 4:** the row `TOTAL` and the repeated rows don't count.",
        "**Step 5:** every credit has one country, the newest one, and Namibia is there.",
        "**Step 6:** credits without a country are in the report, as `unknown`.",
        "**Step 6:** if the total isn't right, the script stops and writes no report.",
        "**Step 6:** `data/lake/goodwill_by_country.csv` has the right numbers for November.",
    ],
    "check": checks.goodwill,
    "questions": [
        {"id": "ten", "q": "Maya asks: \"So it really was only ten euros?\" What do you tell her?",
         "options": ["Yes. The rest of the report was right, and only the row for Namibia was missing",
                     "No. Two mistakes of about €1,660 each nearly cancelled each other out",
                     "No. The script had lost €585, and Support's own total was wrong, too",
                     "Yes. Numbers with decimals are never exact, so ten euros can always happen"],
         "answer": 1,
         "explain": "Two mistakes made the number too big, and two made it too small. That's why you compare more than one number: the sum, the number of rows, and which countries are there.",
         "nudge": "Look at the bars in the picture of step 2. Which lines make them longer, and which ones make them shorter?"},
        {"id": "group", "q": "A colleague moves a query from SQL to pandas: `GROUP BY city` becomes `groupby(\"city\")`. Some players have no city. What's different now?",
         "options": ["pandas stops with an error, and SQL doesn't", "pandas puts them into the biggest group",
                     "Nothing: both make a group for the players without a city", "In pandas, these players are missing, without a warning"],
         "answer": 3,
         "explain": "Give the empty places a name with `fillna` first, or write `groupby(\"city\", dropna=False)`. There's one more surprise like this: `merge` also puts two empty keys together, and a `JOIN` never does that.",
         "nudge": "What happened to the €585?"},
        {"id": "when", "q": "Priya wants the same report over all bets of the last three years. That's 40 GB in the warehouse. What do you suggest?",
         "options": ["Let the warehouse do it in SQL, and use pandas only for the small result", "Read the 40 GB with `dtype=str`, because text needs less memory than numbers",
                     "Load every month with `read_csv`, and put all of them into one DataFrame", "Use the same script, but on a day when nobody else works"],
         "answer": 0,
         "explain": "pandas would need all of it in the memory, often even more than the file has. The usual way at work: SQL makes the data small, close to where it lives. Then pandas gets some hundred rows for a chart or a file.",
         "nudge": "Where is the table when pandas works with it?"},
    ],
    "hints": [
        {"cost": 1, "text": "These are the three lines that you write yourself, each one in its place:\n\n```python\ncredits = credits.drop_duplicates()                    # step 4, after the line with != \"TOTAL\"\n\nplayers = pd.read_csv(\"data/support/players.csv\", sep=\";\", dtype=str, keep_default_na=False)      # step 5\n\nboth[\"country\"] = both[\"country\"].fillna(\"unknown\")    # step 6, between merge and groupby\n```\n\nThe picture in step 4 shows what each of them does to the money."},
    ],
    "codex": {"title": "pandas without surprises", "text": md("""
        A **DataFrame** is a table in the memory, and a **Series** is one column of it. Most methods don't change the table, but give you a new one: `t = t.drop_duplicates()`.

        **Five surprises, and none of them is an error:**

        - `read_csv` guesses types. `004817` becomes `4817`, and with empty places even `4817.0`. Read IDs as text: `dtype=str`.
        - The words `NA`, `null`, `None` and some more become \"nothing\" (`NaN`). `keep_default_na=False` turns that off.
        - `merge` makes more rows if a key is there twice. `validate="many_to_one"` stops the script instead.
        - `groupby` leaves out rows without a key. SQL makes a group for them.
        - `t[t["x"] > 4]["y"] = 0` changes nothing: it writes into a copy. Use `t.loc[t["x"] > 4, "y"] = 0`.

        **Conditions:** it's `&` and `|` instead of `and` and `or`, and each part needs its round brackets: `t[(t["x"] > 4) & (t["y"] == "MT")]`.

        **You'll see it again:** analysts often use pandas in a **notebook** (Jupyter), where code and results stand on one page. That's good for looking around. But the cells can run in any order, so for a job that runs every night, make a script out of it. **Polars** is a younger library with the same idea: faster, and stricter about types.
    """)},
    "debrief": [
        ("maya", "€982.99 for players in Namibia, in their first full month. I'd never have seen that. Now I know who to call. 📞"),
        ("priya", "Four mistakes in eight lines… and I've sent this report every month. 😳 From now on, my scripts say no when the total isn't right."),
        ("lena", "In an interview, they may ask: \"The numbers are almost the same. Is that good enough?\" You have a real story for that now."),
    ],
}
