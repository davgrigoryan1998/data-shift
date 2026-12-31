from ..checks import level2 as checks
from ._md import md
from .level2_bigfile import BIGFILE_TASK
from .level2_classes import CLASSES_TASK
from .level2_pandas import PANDAS_TASK

LEVEL = {
    "id": 2,
    "name": "Storage and File Formats",
    "topic": "CSV, JSON, Parquet, partitions, DuckDB, big files",
    "book": "Fundamentals of Data Engineering, Ch. 6 and Appendix A",
    "stage": "Playline grows: 40 people · 20,000 players",
    "blurb": "Analysts want a year of bets, fast, without slowing down the app. Build Playline's first data lake from files, learn why formats matter, and clean a messy feed from a new partner.",
    "missions": [
        # ------------------------------------------------------------------ 2.1
        {
            "id": "2.1",
            "type": "lore",
            "title": "Rows, columns and files",
            "skill": "Storage",
            "xp": 40,
            "coffee": 2,
            "story": [
                ("system", "Monday, 10:00 · #data-team"),
                ("sam", "Hey team. The app was slow again last night. Someone ran a report that read every bet we've ever had 😩"),
                ("lena", "That's our cue. Analysts need their own copy of the data, stored in a way that's made for big questions. Today: files, formats, and our first **data lake**."),
            ],
            "body": md("""
                ## Rows or columns?

                The app's database stores data **row by row**: all nine columns of one bet sit together on disk. That's perfect for "save this bet" or "get bet 81122".

                Analytics is different. "Total stake per month" needs only two columns, `placed_at` and `stake`, but from *every* bet. A row store reads all nine columns to use two. A **columnar** format stores each column together, so a query reads only the columns it needs.

                ## Three formats you'll meet every week

                | | CSV | JSON Lines | Parquet |
                |---|---|---|---|
                | What it is | Text. One row per line, commas between values | Text. One JSON object per line | Binary. Stored by column, with a schema |
                | Types | None, everything is text | A few: numbers, strings, true/false. No dates | Real types: integers, decimals, timestamps |
                | Nested data | No | Yes | Yes |
                | Size | Big | Biggest (field names repeat on every line) | Small (compressed) |
                | Opens in Excel | Yes | No | No |
                | Best for | Sharing with people and old tools | APIs and events | Analytics and long-term storage |

                CSV looks simple, but it breaks in many ways: a comma inside a name, a line break inside a comment, a strange encoding, a decimal comma ("1,50" in Germany), a date like 03/04/2026 (March or April?).

                **Avro** is one more you'll hear about: binary and row-based, with a schema. It's common in streaming systems such as Kafka, where records are written one at a time.

                ## Why Parquet is small and fast

                - **Columns compress well.** A `status` column is just `won, lost, lost, won…`. Parquet stores each distinct value once (*dictionary encoding*) and repeats as "lost × 7" (*run-length encoding*).
                - **Statistics.** A file is split into *row groups*, and each one stores the min and max of every column. A query for November skips row groups whose newest `placed_at` is in October, without reading them.
                - **The schema travels with the file.** The reader knows `stake` is decimal(10,2) and `placed_at` is a UTC timestamp. Nobody has to guess.

                ## Data lakes and object storage

                In the cloud, files live in **object storage** (Amazon S3, Google Cloud Storage, Azure Blob Storage): cheap, almost unlimited and very durable. Objects are written once and replaced as a whole, never edited in place. A collection of Parquet files in object storage is a **data lake**. Engines such as DuckDB, Spark and cloud warehouses query the files directly.

                **Storage and compute are separate**: you pay for storage all the time, and for compute only while a query runs. On your laptop, the folder `data/lake/` plays the part of object storage.

                ## Partitions

                If most questions are about one month, store each month in its own folder:

                ```
                data/lake/bets/placed_month=2026-10/data_0.parquet
                data/lake/bets/placed_month=2026-11/data_0.parquet
                ```

                Folder names like `key=value` are called **Hive-style partitions**. A query with `WHERE placed_month = '2026-11'` reads one folder and skips the rest. This is *partition pruning*.

                Choose the partition column with care: one that queries filter on, with a sensible number of values. Partitioning by `bet_id` would create millions of tiny files, and tiny files are slow, because every file must be opened and has its own metadata.
            """),
            "quiz": [
                {"id": "q1", "q": "Priya needs total stake per month over 100 million bets. The table has nine columns. Which storage reads the least data?",
                 "options": ["A CSV file, because it's simple text and has no extra parts",
                             "The app's row-based database, because it has an index for each bet",
                             "Parquet, because it reads only the `placed_at` and `stake` columns",
                             "JSON Lines, because each line can be read without the others"],
                 "answer": 2,
                 "explain": "A columnar format reads only the columns the query uses. Here that's two out of nine, and those two are compressed too.",
                 "nudge": "How many of the nine columns does the question really need?"},
                {"id": "q2", "q": "Maya opens a CSV export in Excel and some stakes look 100 times too big. The same file looks fine on Priya's laptop. What's the most likely reason?",
                 "options": ["The file was damaged on the way, and the two laptops have different copies",
                             "A CSV has no types, so Excel guesses, and the language settings decide how",
                             "Excel can't open files with this many rows, so it changes some of the numbers",
                             "Maya's Excel is older, and old versions can't show numbers with two decimals"],
                 "answer": 1,
                 "explain": "In a CSV everything is text, so the reader decides what \"1.50\" means. With German or Russian settings, the dot isn't a decimal separator. Typed formats like Parquet don't have this problem.",
                 "nudge": "Same file, different computers."},
                {"id": "q3", "q": "The lake is partitioned by `placed_month`. A query asks for bets with `placed_month = '2026-11'`. What does the engine read?",
                 "options": ["Every file",
                             "Only the files in the folder of that month",
                             "Only the first file, because it has a list of all the others",
                             "All files, but only the column `placed_month` in each of them"],
                 "answer": 1,
                 "explain": "That's partition pruning: the folder name tells the engine which files can contain matching rows, so it skips all the others.",
                 "nudge": "What does the folder name tell the engine?"},
                {"id": "q4", "q": "You have a billion bets. Which partition column is the worst choice?",
                 "options": ["placed_month", "placed_date", "country (8 values)", "bet_id"],
                 "answer": 3,
                 "explain": "A billion different values means a billion folders with tiny files. Partition by something queries filter on, with a sensible number of values.",
                 "nudge": "How many folders would you get?"},
                {"id": "q5", "q": "Why is a Parquet file usually much smaller than the same data as CSV?",
                 "options": ["Parquet leaves out the rows that are there twice",
                             "Similar values stand together, and that compresses well",
                             "Parquet rounds the numbers, so they need fewer digits",
                             "A CSV file saves the column names again in every single row"],
                 "answer": 1,
                 "explain": "Column by column, the data is very repetitive (statuses, countries, dates close together), so dictionary and run-length encoding make it tiny. No data is lost.",
                 "nudge": "Think about what a single column of status values looks like."},
            ],
            "hints": [],
            "codex": {"title": "Rows, columns and formats", "text": md("""
                **Row storage** (OLTP databases): all columns of a row together. Great for single records. **Columnar storage** (Parquet, warehouses): each column together. Great for scanning a few columns of many rows.

                **CSV**: text, no types, opens everywhere, breaks easily. **JSON Lines**: one object per line, nested, the format of events and APIs. **Parquet**: columnar, typed, compressed, with min/max statistics. **Avro**: binary rows with a schema, common in streaming.

                **Object storage** (S3, GCS, Azure Blob) holds the files of a **data lake**. Storage and compute are separate.
            """)},
            "debrief": [("lena", "Good. Now let's make some real files and see the difference with our own eyes.")],
        },
        # ------------------------------------------------------------------ 2.2
        {
            "id": "2.2",
            "type": "field",
            "title": "Export the bets",
            "skill": "Storage",
            "xp": 80,
            "coffee": 3,
            "story": [
                ("priya", "Hi! I'm Priya, Playline's new data analyst 👋 I want to analyze a year of bets in Python, but Sam says I'm not allowed to touch his database."),
                ("sam", "Please don't. One export a night, that's all I ask 🙏"),
                ("lena", "Let's write that export. Give Priya the same bets in two formats, CSV and Parquet, and then we compare them."),
            ],
            "body": md("""
                You'll write a script that copies all your bets out of Postgres into two files: a CSV and a Parquet file. The data is the same, only the format is different.

                This is where you meet **DuckDB**, a small analytics database that runs inside Python. No server, no setup. It can read straight from Postgres and write files with one SQL statement. The game already installed it, and you'll use it in almost every task from now on. So this guide goes step by step.

                ## What you're building

                | file | rules |
                |---|---|
                | `data/lake/raw/bets.csv` | a header with the nine bet columns, times **with a time zone** (like `2026-11-03T18:42:10+00`), and an empty value for NULL |
                | `data/lake/raw/bets.parquet` | the same nine columns with **real types**: whole numbers for ids, decimal(10,2) for money, times with a time zone |

                ## Step 1. Connect DuckDB to your database

                In VS Code, create the folder `pipelines` next to `generator` and, inside it, the file `export_bets.py`. Start with this:

                ```python
                import os

                import duckdb                   # a small analytics database that runs inside Python
                from dotenv import load_dotenv  # reads your .env file

                load_dotenv()


                def connect(path=":memory:"):
                    os.environ["PGPASSWORD"] = os.environ["POSTGRES_PASSWORD"]
                    con = duckdb.connect(path)                       # ":memory:" = no file, DuckDB is only a tool here
                    con.execute("SET TimeZone = 'UTC'")
                    con.execute("INSTALL postgres; LOAD postgres;")  # the add-on that reads Postgres (downloaded once)
                    address = (f"host=localhost port={os.getenv('POSTGRES_PORT', '5432')} "
                               f"dbname={os.environ['POSTGRES_DB']} user={os.environ['POSTGRES_USER']} connect_timeout=5")
                    con.execute(f"ATTACH '{address}' AS pg (TYPE postgres, READ_ONLY)")
                    return con
                ```

                Three things to notice:

                - **`ATTACH … AS pg`** plugs your Postgres into DuckDB. From now on, `pg.public.bets` is your real `bets` table. `READ_ONLY` means this script can't change Sam's database, even by mistake.
                - **`PGPASSWORD`** is where Postgres tools look for a password. Why not put it in `address`? When DuckDB can't connect, it prints the whole address in the error message. A password in there would end up on your screen and in log files.
                - **`SET TimeZone = 'UTC'`**: without it, DuckDB writes times in your laptop's time zone.

                ## Step 2. Check that it finds your bets

                Add this at the end of the file:

                ```python
                def main():
                    con = connect()
                    bets = con.execute("SELECT count(*) FROM pg.public.bets").fetchone()[0]
                    print(f"Found {bets:,} bets in Postgres")


                if __name__ == "__main__":
                    main()
                ```

                Run it in the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

                ```
                python pipelines/export_bets.py
                ```

                *You should see:* `Found 100,000 bets in Postgres`, or however many you made in task 1.5. The first run takes a little longer, because DuckDB downloads its Postgres add-on.

                **How to read it:** `con.execute(…)` sends the query, and `fetchone()` brings back the first row of the answer. A row is like a list, so `[0]` takes its first value. Here, that's the only one. And `def connect(path=":memory:")` means: whoever calls `connect()` without a path gets `":memory:"`. In `{bets:,}`, the `:,` puts a comma after every three digits, so 100000 becomes 100,000.

                *Do you see `Connection refused`?* The database is stopped. Open Docker Desktop, run `docker compose up -d` in the terminal and try again.

                ## Step 3. Write the two files

                In DuckDB, `COPY (a query) TO 'a file' (options)` runs the query and saves the result. Add these lines at the end of `main()`, inside the function:

                ```python
                    os.makedirs("data/lake/raw", exist_ok=True)      # creates the folders if they don't exist
                    con.execute('''
                        COPY (SELECT * FROM pg.public.bets ORDER BY bet_id)
                        TO 'data/lake/raw/bets.csv' (HEADER, TIMESTAMPFORMAT '%Y-%m-%dT%H:%M:%S%z')
                    ''')
                    con.execute('''
                        COPY (SELECT * FROM pg.public.bets ORDER BY bet_id)
                        TO 'data/lake/raw/bets.parquet' (FORMAT parquet)
                    ''')
                    print("Wrote data/lake/raw/bets.csv and bets.parquet")
                ```

                The CSV needs a `TIMESTAMPFORMAT`, because a CSV is only text and somebody has to decide what a time looks like. `%z` at the end adds the time zone. Parquet doesn't need any of this: it has a real type for times.

                Run the script again, with the same command as in step 2.

                ## Step 4. Look inside both files

                **The CSV:** open `data/lake/raw/bets.csv` in VS Code. The first lines should look like this (your values are different):

                ```
                bet_id,player_id,game_id,stake,payout,status,placed_at,settled_at,updated_at
                1,417,3,4.50,0.00,lost,2026-03-14T19:22:05+00,2026-03-14T21:02:05+00,2026-03-14T21:02:05+00
                ```

                `+00` at the end of a time means UTC. An open bet has nothing between the two commas of `settled_at`: that's how a CSV says NULL.

                **The Parquet file:** it isn't text, so VS Code can't show it. Print its schema (the column names and types) in the terminal instead:

                ```
                python -c "import pyarrow.parquet as pq; print(pq.read_schema('data/lake/raw/bets.parquet'))"
                ```

                *You should see* one line per column, like these:

                ```
                bet_id: int32
                stake: decimal128(10, 2)
                placed_at: timestamp[us, tz=UTC]
                ```

                Read them as: a whole number, money with exactly 2 decimals, and a time that knows it's in UTC.

                ## Step 5. Compare the sizes

                In the same terminal:

                ```
                Get-ChildItem data\\lake\\raw
                ```

                The `Length` column is the size of each file in bytes. Divide the bigger number by the smaller one, and you have the answer to the first question.

                ## Step 6. Run the checks

                Press **Run checks**. The game reads both files and compares them with your database.

                **Good to know:** `data/` is in `.gitignore`, so Git doesn't save these files. Only the code that makes them belongs in Git.
            """),
            "objectives": [
                "**Steps 1–3:** `pipelines/export_bets.py` reads **all bets** from Postgres (settings from `.env`, no password in the code) and writes `bets.csv` and `bets.parquet` in `data/lake/raw/`.",
                "**Step 4:** the CSV has a header and times with a time zone. The Parquet file has real types.",
                "**Step 5:** you've compared the sizes and answered the questions.",
            ],
            "check": checks.export_files,
            "questions": [
                {"id": "ratio", "kind": "number", "unit": "times smaller",
                 "q": "Divide the size of `bets.csv` by the size of `bets.parquet`. How many times smaller is **your** Parquet file? (One decimal is enough.)",
                 "answer_fn": checks.export_size_ratio, "tolerance": 0.1, "placeholder": "for example 3.5",
                 "explain": "The game measured your two files, and your number is right. Remember it: the same data, a fraction of the bytes.",
                 "nudge": "Run `Get-ChildItem data\\lake\\raw` and divide the CSV's `Length` by the Parquet's `Length`. Did you run your export again since you last looked?"},
                {"id": "why", "q": "Why is the Parquet file so much smaller?",
                 "options": ["It removes the bets that are there twice",
                             "It keeps each column together, so similar values compress well",
                             "It keeps only the first million rows, and that's enough for most reports",
                             "It drops the time zones from the timestamps, and rounds the money"],
                 "answer": 1,
                 "explain": "Columnar storage plus compression. A column of `status` values is mostly *won*, *lost*, *won*…, which compresses to almost nothing. In a CSV, the number `1234.50` is seven characters of text; in Parquet it's a small binary number.",
                 "nudge": "Both files have exactly the same rows. So the difference is in *how* they're stored."},
                {"id": "types", "q": "Priya opens `bets.csv` in Excel. What does the CSV not tell her, that the Parquet file does?",
                 "options": ["The column names: a CSV only has the values, and Excel numbers the columns",
                             "The number of rows: Excel has to count them, and stops at the first empty one",
                             "The types: in a CSV, every value is only text, so Excel has to guess",
                             "The order of the bets: Excel sorts the rows by the first column when it opens the file"],
                 "answer": 2,
                 "explain": "Parquet stores the schema with the data: decimal(10,2), timestamp with time zone. A CSV is only text, and every tool that reads it guesses the types again, sometimes wrongly (think of dates like 03/04).",
                 "nudge": "You've just printed the Parquet schema. Does a CSV have anything like that?"},
            ],
            "codex": {"title": "Exporting data safely", "text": md("""
                Read from the source **once** and give people files, so their questions never slow down the app.

                **CSV for people**: header, UTF-8, ISO 8601 times with a time zone, empty for NULL. **Parquet for machines**: real types (decimal money, UTC timestamps), compressed, often 3–10× smaller.

                **DuckDB** runs inside your script, reads Postgres, CSV, JSON and Parquet, and writes files with `COPY … TO`.
            """)},
            "debrief": [("priya", "The Parquet file loads in a second, and every type is already right. I'm never going back to CSV 😍")],
        },
        # ------------------------------------------------------------------ 2.3
        {
            "id": "2.3",
            "type": "field",
            "title": "Partition the lake",
            "skill": "Storage",
            "xp": 90,
            "coffee": 4,
            "story": [
                ("priya", "One more thing… Most of my questions are about one month. But every query reads the whole year."),
                ("lena", "Then let's partition. One folder per month. And think ahead: in a year, this table will be ten times bigger."),
            ],
            "body": md("""
                You'll write the same bets again, but this time split into one folder per month:

                ```
                data/lake/bets/
                ├── placed_month=2025-12/data_0.parquet
                ├── placed_month=2026-01/data_0.parquet
                └── …
                ```

                A question about November then opens one small file, not the whole year.

                **The rules**

                - A folder is called `placed_month=YYYY-MM`: the month of `placed_at`, **in UTC**.
                - Every bet is in exactly one folder, and it's the right one.
                - One file (or a few) per month, not thousands.

                ## Step 1. Install DuckDB's own terminal

                Until now DuckDB ran inside your Python script. It also has a small terminal app, where you type SQL and see the answer at once. It's the easiest way to look into your files, and you'll use it in many tasks.

                In the VS Code terminal, run:

                ```
                winget install DuckDB.cli --source winget
                ```

                `winget` is the app installer that comes with Windows. *You should see* a line that says the package was successfully installed. Now **close VS Code completely and open it again**: a terminal only finds programs that were installed before it started.

                Then, in the terminal, in the project folder:

                ```
                duckdb
                ```

                *You should see* a new prompt that ends with `D`. You're inside DuckDB now: it understands SQL, not PowerShell. End every query with `;` and press Enter. To leave, type `.quit`.

                ## Step 2. Find the month of each bet

                At the DuckDB prompt, run this. It reads your Parquet file from task 2.2, so it doesn't touch the app's database:

                ```sql
                SET TimeZone = 'UTC';
                SELECT bet_id, placed_at, strftime(placed_at, '%Y-%m') AS placed_month
                FROM read_parquet('data/lake/raw/bets.parquet')
                LIMIT 5;
                ```

                `strftime` turns a time into text, and `'%Y-%m'` means year and month. *You should see* five bets with a month like `2026-03` next to each time.

                *Do you see `No files found`?* DuckDB looks for `data/…` in the folder where you started it. Type `.quit`, go to the project folder and start `duckdb` again.

                **Why `SET TimeZone`?** A bet at 00:30 on 1 November in Tallinn was placed at 22:30 on 31 October in UTC. Without this line, DuckDB uses your laptop's time zone, and bets on the edge of a month go into the wrong folder.

                ## Step 3. Write the script

                Create `pipelines/partition_bets.py`. One part is missing, and it's yours:

                ```python
                import duckdb

                con = duckdb.connect()
                con.execute("SET TimeZone = 'UTC'")
                con.execute('''
                    COPY (
                        -- your query goes here
                    )
                    TO 'data/lake/bets' (FORMAT parquet, PARTITION_BY (placed_month), OVERWRITE)
                ''')
                print("Wrote data/lake/bets")
                ```

                Your query is almost the one from step 2, with two differences: the lake needs **every column** of the bet (plus `placed_month`), and **every bet**, not five.

                What the options do:

                - `PARTITION_BY (placed_month)` makes one folder for each value of that column.
                - `OVERWRITE` deletes what's in `data/lake/bets` first. Without it, the second run stops with `Directory "data/lake/bets" is not empty!`

                ## Step 4. Run it and look at the folders

                In the VS Code terminal, in the project folder, with `(.venv)` at the start of the line (type `.quit` first if you're still inside DuckDB):

                ```
                python pipelines/partition_bets.py
                ```

                Then open `data/lake/bets` in VS Code's file list. *You should see* one `placed_month=…` folder for each month of your data, with a Parquet file in each one.

                ## Step 5. See what you've won

                Does DuckDB really open only one file? Ask it. `EXPLAIN ANALYZE` runs a query and then shows **how** it ran. Start `duckdb` again and count all bets:

                ```sql
                EXPLAIN ANALYZE
                SELECT count(*)
                FROM read_parquet('data/lake/bets/*/*.parquet', hive_partitioning = true);
                ```

                In the last box, find `Total Files Read`. It's the number of your month folders. Now the same question for one month only:

                ```sql
                EXPLAIN ANALYZE
                SELECT count(*)
                FROM read_parquet('data/lake/bets/*/*.parquet', hive_partitioning = true)
                WHERE placed_month = '2026-10';
                ```

                Look at the same line again. This is **partition pruning**: DuckDB read the folder names, saw that only one can match, and never opened the others.

                ## Step 6. Run the checks

                Press **Run checks**. The game compares every month in your lake with the database.
            """),
            "objectives": [
                "**Steps 2–4:** `pipelines/partition_bets.py` writes all bets to `data/lake/bets/`, with one `placed_month=YYYY-MM` folder per month (in UTC).",
                "**Step 4:** running it twice works, and doesn't count any bet twice.",
                "**Step 5:** you've compared how many files DuckDB reads with and without the `WHERE`, and answered the questions.",
            ],
            "check": checks.partitioned,
            "questions": [
                {"id": "pruned", "kind": "number", "unit": "files",
                 "q": "How many files did DuckDB read for **one month** (the query with the `WHERE`)?",
                 "answer": 1, "placeholder": "a whole number",
                 "explain": "Only the file of that month. The folder name already says which month is inside, so DuckDB can skip the rest without opening them. With ten years of bets it would still read just one.",
                 "nudge": "Run the second query again, and look for `Total Files Read` in the last box."},
                {"id": "edge", "q": "A player in Tallinn (UTC+2) places a bet at **00:30 on 1 November 2026**, local time. In which folder does it belong?",
                 "options": ["`placed_month=2026-11`, because it was November for the player",
                             "`placed_month=2026-10`, because it was still October in UTC",
                             "In both folders",
                             "In neither of them: bets near midnight are left out, because they aren't clear"],
                 "answer": 1,
                 "explain": "The lake uses UTC, one clock for everybody. If every laptop used its own time zone, the same bet would land in a different month depending on who runs the script.",
                 "nudge": "Tallinn is two hours ahead of UTC. What time was it in UTC?"},
            ],
            "hints": [
                {"cost": 1, "text": "The query for step 3: take the one from step 2, write `*` where it says `bet_id, placed_at` (that means every column), and delete the `LIMIT` line. There's no `;` inside the brackets of `COPY ( … )`."},
            ],
            "codex": {"title": "Data lakes and partitions", "text": md("""
                A **data lake** is a collection of files (usually Parquet) in object storage, queried in place.

                **Hive-style partitions**: folders named `key=value`. Filters on the key skip whole folders (**partition pruning**).

                A good partition key: often filtered on, not too many values. Thousands of **tiny files** make every query slow. Use UTC for time-based keys.
            """)},
            "debrief": [("priya", "November loads in 0.1 seconds now. It's like magic ✨"), ("lena", "Not magic. Partition pruning 😉")],
        },
        # ------------------------------------------------------------------ 2.4
        {
            "id": "2.4",
            "type": "sql",
            "title": "Query the lake",
            "skill": "SQL",
            "xp": 80,
            "coffee": 3,
            "story": [
                ("maya", "Priya tells me I can get my numbers now without bothering Sam's database. Wonderful."),
                ("maya", "Can you send me the monthly numbers? You know, the usual ones."),
                ("lena", "\"The usual ones\" 😅 Ask before you build. You have time for **three** questions."),
            ],
            "clarify": {
                "npc": "maya",
                "intro": "Maya is between two calls. Choose **3** questions to ask her.",
                "pick": 3,
                "options": [
                    {"id": "a", "good": True, "text": "Which numbers exactly do you need for each month?",
                     "reply": ("maya", "**GGR**, the number of **settled bets**, and the **margin** in percent. GGR divided by the stakes, so the board can see how much we keep.")},
                    {"id": "b", "good": True, "text": "Which bets count, and how do you decide which month a bet belongs to?",
                     "reply": ("maya", "Only **settled** bets, won or lost. A bet belongs to the month it was **placed**, in **UTC**. We're in several time zones, so UTC is the only fair clock.")},
                    {"id": "c", "good": True, "text": "Should I calculate it from the lake or from the app's database?",
                     "reply": ("sam", "From the **lake**, please! That's why you built it 🙏 Maya can compare with the database once, to be sure.")},
                    {"id": "d", "good": False, "text": "Do you want the months in a pie chart?",
                     "reply": ("maya", "A pie chart of months? No. Just give me the right numbers first.")},
                    {"id": "e", "good": False, "text": "Can I take a few weeks to build a perfect dashboard?",
                     "reply": ("maya", "I need it this week. A correct table beats a perfect dashboard that's late.")},
                    {"id": "f", "good": False, "text": "Is it OK if the numbers are a little bit different from the database?",
                     "reply": ("maya", "No. Finance numbers must match to the cent. If the lake and the database disagree, one of them is wrong.")},
                ],
            },
            "body": md("""
                Answer Maya's question with **DuckDB**, reading your partitioned lake, not Postgres.

                | column | meaning |
                |---|---|
                | month | `'YYYY-MM'` as text, the UTC month of `placed_at` |
                | ggr | stakes − payouts of settled (won or lost) bets, rounded to 2 decimals |
                | settled_bets | the number of settled bets |
                | margin_pct | 100 × ggr ÷ the stakes of settled bets, rounded to 2 decimals |

                Sorted by month, oldest first.

                ## Step 1. Count what's in the lake

                In the VS Code terminal, in the project folder, start `duckdb` (you installed it in task 2.3). Then run:

                ```sql
                SELECT count(*) AS bets
                FROM read_parquet('data/lake/bets/*/*.parquet', hive_partitioning = true);
                ```

                The two `*` mean "every folder" and "every file in it". *You should see* the same number of bets as in your database. If not, run `pipelines/partition_bets.py` again first.

                ## Step 2. One row per month

                ```sql
                SELECT placed_month, count(*) AS bets
                FROM read_parquet('data/lake/bets/*/*.parquet', hive_partitioning = true)
                GROUP BY placed_month
                ORDER BY placed_month;
                ```

                *You should see* one row for each month folder. Look at `placed_month`: this column isn't inside the files. `hive_partitioning = true` makes it from the folder names.

                ## Step 3. Turn it into Maya's report

                Create the file `sql/2.4_lake_monthly.sql` in VS Code and paste the query from step 2. Then change it, one small step at a time:

                1. Keep only settled bets, with a `WHERE` on `status`. Now `count(*)` is `settled_bets`.
                2. Add `ggr`. It's the same calculation as in task 1.7.
                3. Add `margin_pct`: how many percent of the stakes did Playline keep?
                4. Round both to 2 decimals, and give the four columns the names from the table above.

                After each change, save the file and run it at the DuckDB prompt:

                ```
                .read sql/2.4_lake_monthly.sql
                ```

                `.read` runs a file, as if you had typed what's in it. Press the **↑** key to get the last line back.

                Does the result make sense? `margin_pct` should be between 0 and 100, and similar from month to month. If one month is very different, look for the reason before you send it to Maya.

                ## Step 4. Run the checks

                Press **Run checks**. The game runs your file, answers the same question from Postgres, and compares them. **The lake must agree with the source.**

                **Do you prefer DBeaver?** It can run DuckDB too: New connection → DuckDB → path `:memory:`. DBeaver starts in its own folder, so first run `SET file_search_path = 'C:/path/to/data-shift';` with your real path.
            """),
            "objectives": [
                "**Steps 1–2:** you've counted the bets in the lake, and there are as many as in your database.",
                "**Step 3:** `sql/2.4_lake_monthly.sql` has one row per month with `month`, `ggr`, `settled_bets` and `margin_pct`. It reads the lake, not Postgres.",
                "Bonus: type `.timer on` at the DuckDB prompt and run your file again. How long does it take on your laptop?",
            ],
            "sql": {"file": "sql/2.4_lake_monthly.sql", "columns": ["month", "ggr", "settled_bets", "margin_pct"]},
            "check": checks.lake_monthly,
            "hints": [
                {"cost": 1, "text": "The margin is GGR divided by the stakes of the same settled bets, in percent: `round(100 * sum(stake - payout) / sum(stake), 2)`."},
            ],
            "codex": {"title": "Querying files with DuckDB", "text": md("""
                `SELECT … FROM read_parquet('data/lake/bets/*/*.parquet', hive_partitioning = true)` queries files like a table. The partition folders become columns.

                DuckDB is an **in-process OLAP engine**: no server, columnar, very fast on one machine. Great for local pipelines, tests and exploring files.
            """)},
            "debrief": [("maya", "Same numbers as the database, to the cent, and Sam didn't even notice. Perfect.")],
        },
        # ------------------------------------------------------------------ 2.5
        {
            "id": "2.5",
            "type": "lore",
            "title": "JSON, schemas and messy partners",
            "skill": "Ingestion",
            "xp": 40,
            "coffee": 2,
            "story": [
                ("daniel", "Good news: we signed a deal with **SpinForge**, a slot game studio. Their games go live on Playline next week 🎰"),
                ("daniel", "Bad news: for responsible gaming, I need every round every player plays. SpinForge sends them as JSON files. Have a look. It's… creative."),
            ],
            "body": md("""
                ## JSON Lines

                One JSON object per line. It's easy to append to, easy to stream, and easy to split into pieces, so it's the usual way to send events between companies:

                ```
                {"round_id": "SF-001", "player": {"id": 1391}, "bet": {"amount": "0.60"}}
                {"round_id": "SF-002", "player": {"id": 1512}, "bet": {"amount": "1.50"}}
                ```

                ## Nested data

                Objects can sit inside objects. To make a table, you **flatten** them: `player.id` becomes a `player_id` column. Lists inside a record need *unnesting*: one row per element.

                ## Schema on write, schema on read

                A database checks every row when it's written (**schema on write**): a wrong type is rejected at once. Files in a lake accept anything. The reader decides what the data means (**schema on read**). That's flexible, but it means every reader must understand every version of the data.

                ## Schemas change

                Partners add fields, rename them, change types and change units. Good partners add a version number and announce changes. Not all partners are good partners. Your pipeline should:

                - know every version it supports, and map each one to **one clean schema**;
                - **fail loudly** on a version it doesn't know, instead of guessing.

                ## At-least-once delivery

                Most systems promise delivery **at least once**: if the receiver doesn't confirm quickly, the sender sends the same record again. So duplicates are normal, not a mistake. Remove them with a unique key (like `round_id`). "Exactly once" is very hard to build. Idempotent processing is the practical answer.

                ## Time, money and test data

                - **Time**: always store UTC. `14:01+01:00` and `13:01Z` are the same moment. Without the offset, nobody can know.
                - **Money**: some systems send *minor units* (cents) as integers. `150` means €1.50. Integers avoid float problems, but you must know the unit.
                - **Test data**: partners often send their own test records to production. Find the flag and remove them.
            """),
            "quiz": [
                {"id": "q1", "q": "A JSON line says `\"ts\": \"2026-11-29T00:30:00+01:00\"`. When is that in UTC?",
                 "options": ["2026-11-29 00:30", "2026-11-29 01:30", "2026-11-28 23:30", "You can't know"],
                 "answer": 2,
                 "explain": "+01:00 means the local clock is one hour ahead of UTC, so subtract one hour. Note that the date changes too: in UTC it's still the 28th.",
                 "nudge": "+01:00 means the local clock is ahead of UTC."},
                {"id": "q2", "q": "Your server answered slowly, so the provider sent the same round twice. What's the right reaction?",
                 "options": ["Complain to the provider: a good system never sends the same thing twice",
                             "It's normal with at-least-once delivery. Deduplicate by round_id",
                             "Keep both rows and add them up, because the money of both is real",
                             "Delete the whole file, and ask the provider to send it again"],
                 "answer": 1,
                 "explain": "Re-sending is how at-least-once delivery works. Your pipeline should expect it and keep one row per unique key.",
                 "nudge": "What does \"at least once\" promise?"},
                {"id": "q3", "q": "What does **schema on read** mean?",
                 "options": ["The database checks every row when it's saved, and says no to the bad ones",
                             "Raw files are saved as they come, and get their types when you read them",
                             "Everybody who wants to read a table has to learn its schema first",
                             "The schema is saved in the first row of each file, so that people can read it"],
                 "answer": 1,
                 "explain": "In a lake, files are written as they come. The reader applies the schema. Flexible, but every reader must handle every version.",
                 "nudge": "When is the schema applied: when writing, or when reading?"},
                {"id": "q4", "q": "Version 2 of the feed sends `\"bet_cents\": 150`. What's the stake in your clean table, in euros?",
                 "options": ["150.00", "15.00", "1.50", "0.15"],
                 "answer": 2,
                 "explain": "Cents are minor units: divide by 100. Always check the unit of a money field before you sum it.",
                 "nudge": "100 cents = 1 euro."},
                {"id": "q5", "q": "Tomorrow a record arrives with `\"schema_version\": 3`. Your pipeline only knows versions 1 and 2. What should it do?",
                 "options": ["Use the rules of version 2, because the newest ones it knows fit best",
                             "Skip the record without a word, so that all the others can go on",
                             "Stop loudly (or move those records aside) and alert someone, instead of guessing",
                             "Load it as plain text, and let the analysts find out what it means"],
                 "answer": 2,
                 "explain": "Guessing loads wrong numbers quietly, which is the worst kind of bug. Failing loudly, or quarantining unknown records, keeps bad data out and tells a human.",
                 "nudge": "Which is worse: a pipeline that stops, or numbers that are quietly wrong?"},
            ],
            "hints": [],
            "codex": {"title": "JSON and changing schemas", "text": md("""
                **JSON Lines**: one object per line, the usual format for events. **Flatten** nested objects into columns.

                **Schema on write** (databases) rejects bad data early. **Schema on read** (lakes) leaves it to the reader.

                Map every known version to one clean schema. **Fail loudly** on unknown versions. Delivery is usually **at least once**, so deduplicate by a unique key. Store times in **UTC**, and know your money's unit.
            """)},
            "debrief": [("daniel", "Great. Now you know what to look for. Here comes the real file…")],
        },
        # ------------------------------------------------------------------ 2.6
        {
            "id": "2.6",
            "type": "field",
            "title": "Clean the partner feed",
            "skill": "Ingestion",
            "xp": 100,
            "coffee": 4,
            "story": [
                ("daniel", "This is yesterday's file from SpinForge: `inbox/spinforge_rounds_2026-11-29.jsonl`. I need one clean table. One row per real round, times in UTC, money in euros."),
                ("lena", "Look at the file before you write any code. Really look. Count the versions, find the duplicates. Five minutes of reading saves an hour of debugging."),
            ],
            "body": md("""
                **The clean table**: `data/lake/provider_rounds.parquet`

                | column | type | rule |
                |---|---|---|
                | round_id | text | one row per round |
                | played_at | timestamp, UTC | when the round was played |
                | player_id | integer | |
                | game_code | text | for example `dragon-gold` |
                | stake | decimal(10,2) | in **euros** |
                | win | decimal(10,2) | in **euros**, 0 for lost rounds |
                | schema_version | integer | which format the record came in |

                Only real rounds: SpinForge's own test rounds (`"test": true`) are not real money.

                **Tools**: Python's `json` module (read the file line by line) plus pyarrow. Or DuckDB, which reads JSON Lines directly: `read_json('inbox/spinforge_rounds_2026-11-29.jsonl', union_by_name = true)` puts the fields from every version into one table.

                ## Step 1. Look

                Open the file in VS Code and read the first lines. Then search for `"schema_version":2` and compare a line of each version, field by field.

                ## Step 2. Count

                In the VS Code terminal, in the project folder, start `duckdb` (from task 2.3). This counts the lines of each version:

                ```sql
                SELECT schema_version, count(*) AS lines
                FROM read_json('inbox/spinforge_rounds_2026-11-29.jsonl', union_by_name = true)
                GROUP BY schema_version;
                ```

                *You should see* two rows, one for each version. `union_by_name = true` puts the fields of both versions into one table. If a line doesn't have a field, DuckDB writes NULL there.

                That matters for `test`. Only the test rounds have this field, so ask for it like this:

                ```sql
                SELECT test, count(*) AS lines
                FROM read_json('inbox/spinforge_rounds_2026-11-29.jsonl', union_by_name = true)
                GROUP BY test;
                ```

                *You should see* two rows again: a few lines with `true`, and thousands with `NULL`. So how do you keep the real rounds?

                | you write | what stays |
                |---|---|
                | `WHERE test` | only the test rounds |
                | `WHERE NOT test` | **nothing**: NULL means "unknown", and the opposite of unknown is still unknown |
                | `WHERE test IS NOT TRUE` | the real rounds: everything that isn't `true`, and NULL too |

                **Your turn.** Two numbers are still missing, and each one needs a query of yours:

                - **How many `round_id`s are there more than once?** First, make a list of them with `GROUP BY` and `HAVING`, like in task 1.S2. Then put that query into a `WITH` block, and count its rows.
                - **How many real rounds are there?** `count(DISTINCT round_id)` counts every different `round_id` only once, however often it's there. Keep only the real rounds, with the `WHERE` from the table.

                Then answer the questions. They ask exactly what you've just counted, so do it before you write any cleaning code.

                ## Step 3. Map both versions to one shape

                Look at one line of each version, side by side:

                ```sql
                SET TimeZone = 'UTC';
                SELECT schema_version, ts, player.id, player_id, bet.amount, bet_cents
                FROM read_json('inbox/spinforge_rounds_2026-11-29.jsonl', union_by_name = true)
                WHERE round_id IN ('SF-20261129-000001', 'SF-20261129-001699');
                ```

                *You should see:*

                | schema_version | ts | id | player_id | amount | bet_cents |
                |---|---|---|---|---|---|
                | 1 | 2026-11-29 00:00:02+00 | 1391 | NULL | 0.60 | NULL |
                | 2 | 2026-11-29 13:01:13+00 | NULL | 1501 | NULL | 220 |

                **How to read it:**

                - `player.id` takes the field `id` out of the object `player`. The point goes one step inside.
                - Each version fills its own columns and leaves the others empty. So for each column of the clean table, there are two places to look.
                - In the file, the second time is `14:01:13+01:00`. DuckDB knows what `+01:00` means, and with `SET TimeZone = 'UTC'` it shows the same moment in UTC.

                `coalesce` puts two such columns together: it takes the first value that isn't empty. You know it from task 1.S3. Try it with the player and the stake:

                ```sql
                SELECT round_id,
                       coalesce(player.id, player_id) AS player_id,
                       CAST(
                           coalesce(CAST(bet.amount AS DECIMAL(10,2)), bet_cents / 100)
                           AS DECIMAL(10,2)) AS stake
                FROM read_json('inbox/spinforge_rounds_2026-11-29.jsonl', union_by_name = true)
                WHERE round_id IN ('SF-20261129-000001', 'SF-20261129-001699');
                ```

                *You should see* two complete rows, with the stakes `0.60` and `2.20`.

                **How to read the stake, from the inside out:** `CAST(x AS type)` turns a value into another type.

                1. `bet.amount` is text (`"0.60"`), so the inner `CAST` makes a number with 2 decimals out of it.
                2. `bet_cents / 100` turns cents into euros.
                3. `coalesce` takes the one that isn't empty.
                4. The outer `CAST` gives the whole column the type that the clean table asks for.

                ## Step 4. Clean

                Create `pipelines/clean_feed.py`. The frame is the same as in task 2.3, and the query is yours:

                ```python
                import duckdb

                con = duckdb.connect()
                con.execute("SET TimeZone = 'UTC'")
                con.execute('''
                    COPY (
                        -- your query goes here
                    )
                    TO 'data/lake/provider_rounds.parquet' (FORMAT parquet)
                ''')
                print("Wrote data/lake/provider_rounds.parquet")
                ```

                **Your turn.** Build the query at the DuckDB prompt first, one small step at a time. Put a `LIMIT 5` at its end while you try things out:

                1. Start with the query from step 3, but without its `WHERE`. The clean table needs all rounds, not two.
                2. Add `ts AS played_at` and `schema_version`. They have the same name in both versions.
                3. Add `game_code`. It works like `player_id`: look at a line of each version to find the two places.
                4. Add `win`. It works like the stake, with one difference: a lost round of version 1 has no win at all, so both places are empty. `coalesce` can take a third value, for this case: `0`.
                5. Take out the test rounds, with the `WHERE` from step 2.
                6. Take out the repeated lines. SpinForge sent exactly the same line twice, so `SELECT DISTINCT` at the start is enough: it keeps every different row once. If the two lines could be different, you'd number them with `ROW_NUMBER()`, like in task 1.8, and keep number 1.

                Then put the query into the script, without the `LIMIT` and without the `;` at its end. Run it in the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

                ```
                python pipelines/clean_feed.py
                ```

                *You should see* `Wrote data/lake/provider_rounds.parquet`.

                ## Step 5. Compare with your target

                Count the rows of the new file in `duckdb`:

                ```sql
                SELECT count(*) FROM read_parquet('data/lake/provider_rounds.parquet');
                ```

                Is it the number from the last question in step 2? If not, look for the reason before you press **Run checks**.
            """),
            "objectives": [
                "Explore first: open the file in VS Code (or DuckDB). How many formats are there? What changes between them, and when? Answer the questions in the game.",
                "Write `pipelines/clean_feed.py`. It reads the file, cleans it and writes `data/lake/provider_rounds.parquet`.",
                "Press **Run checks**. The game compares your file with the correct answer, round by round.",
            ],
            "check": checks.clean_feed,
            "questions": [
                {"id": "switch", "q": "At what time **in UTC** did SpinForge switch to version 2?",
                 "options": ["12:00 UTC", "13:00 UTC", "14:00 UTC", "15:00 UTC"],
                 "answer": 1,
                 "explain": "The last version 1 line is at `12:59:39Z`. The first version 2 line says `14:01:13+01:00`, but that's Malta time: in UTC it's 13:01. If you picked 14:00, the time zone fooled you, exactly like it would fool a pipeline.",
                 "nudge": "Look at the first version 2 line. What does the `+01:00` at the end of its time mean?"},
                {"id": "changes", "kind": "multi", "q": "What changed in version 2? Tick **everything**.",
                 "options": ["Money is in cents, as whole numbers",
                             "Times are in Malta time, with an offset like `+01:00`",
                             "Player and game are flat fields (`player_id`, `game_code`), not nested objects",
                             "A lost round has `win_cents: 0` instead of `win: null`",
                             "The currency changed from EUR to USD",
                             "`round_id` has a new format",
                             "There are no test rounds anymore"],
                 "answer": [0, 1, 2, 3],
                 "explain": "Four changes, and your cleaning code must handle each one: cents → euros, local time → UTC, flat fields → the same columns as the nested ones, and 0 instead of null for a lost round.",
                 "nudge": "Put one version 1 line and one version 2 line next to each other, and compare them field by field: names, nesting, units, times, and how a lost round looks."},
                {"id": "dupes", "kind": "number", "unit": "round_ids",
                 "q": "How many `round_id`s appear **more than once** in the file?",
                 "answer_fn": checks.feed_repeated_ids, "placeholder": "a whole number",
                 "explain": "The provider re-sends a line when it doesn't get an answer in time. In SQL: `GROUP BY round_id HAVING count(*) > 1`, then count those groups.",
                 "nudge": "Count groups, not lines: `SELECT count(*) FROM (SELECT round_id FROM read_json(…) GROUP BY round_id HAVING count(*) > 1)`."},
                {"id": "rows", "kind": "number", "unit": "rows",
                 "q": "So how many rows should your clean table have: one per real round, without test rounds?",
                 "answer_fn": checks.feed_real_rounds, "placeholder": "a whole number",
                 "explain": "This is your target before you write any code. When `provider_rounds.parquet` has a different number, you know something's wrong before anyone else does.",
                 "nudge": "Count the **distinct** `round_id`s among the lines where `test` isn't true."},
            ],
            "hints": [
                {"cost": 1, "text": "Search the file for `\"schema_version\":2`. What time is the first one? Put a version 1 line and a version 2 line next to each other and compare every field: names, nesting, units, time format."},
                {"cost": 1, "text": "Time zones: in Python, `datetime.fromisoformat(ts.replace(\"Z\", \"+00:00\")).astimezone(timezone.utc)` handles both formats. In DuckDB, `CAST(ts AS TIMESTAMPTZ)` does it, after `SET TimeZone = 'UTC'`."},
                {"cost": 2, "text": "The shape of a DuckDB solution:\n\n```sql\nSET TimeZone = 'UTC';\nCOPY (\n  SELECT round_id,\n         CAST(ts AS TIMESTAMPTZ) AS played_at,\n         coalesce(player.id, player_id) AS player_id,\n         coalesce(game.code, game_code) AS game_code,\n         … AS stake,   -- v1: bet.amount (text, euros) · v2: bet_cents\n         … AS win,     -- v1: win.amount, or NULL when lost · v2: win_cents\n         schema_version\n  FROM read_json('inbox/spinforge_rounds_2026-11-29.jsonl', union_by_name = true)\n  WHERE test IS NULL OR NOT test\n  QUALIFY row_number() OVER (PARTITION BY round_id) = 1\n) TO 'data/lake/provider_rounds.parquet' (FORMAT parquet);\n```"},
            ],
            "codex": {"title": "Cleaning a partner feed", "text": md("""
                **Look before you code.** Count versions, compare fields, find duplicates and test records.

                Then: map every version to one schema, **convert times to UTC**, **convert money to one unit** (and a decimal type), **remove test data**, and **deduplicate** by the unique key. Keep a `schema_version` column, so you can always tell where a row came from.
            """)},
            "debrief": [("daniel", "One clean row per round, in UTC, in euros. Now my team can actually see how long people play. Thank you, this really matters.")],
        },
        BIGFILE_TASK,
        CLASSES_TASK,
        PANDAS_TASK,
        # ------------------------------------------------------------------ 2.7
        {
            "id": "2.7",
            "type": "puzzle",
            "title": "Pick the right format",
            "skill": "Storage",
            "xp": 50,
            "coffee": 2,
            "story": [
                ("lena", "Everyone at Playline wants files now. Before we drown in them, let's agree on some rules."),
                ("lena", "For each request: which format? And for big tables: which partition key? Get these right and future-you will thank you."),
            ],
            "body": "Click a card, then click where it belongs. Submit when every card is placed. Wrong cards go back to the pile.",
            "puzzle": [
                {"title": "Which format?",
                 "categories": ["CSV", "JSON Lines", "Parquet", "Avro"],
                 "items": [
                     {"id": "a", "text": "Maya wants a monthly file she can open in Excel", "answer": "CSV",
                      "explain": "People and spreadsheets read CSV. Just follow the rules: header, UTF-8, ISO dates."},
                     {"id": "b", "text": "Five years of bets for analysts, who scan a few columns at a time", "answer": "Parquet",
                      "explain": "Columnar, compressed and typed. Made for analytics."},
                     {"id": "c", "text": "A partner sends game events with nested, changing fields over an API", "answer": "JSON Lines",
                      "explain": "Flexible and nested, one event per line. You clean it into Parquet later."},
                     {"id": "d", "text": "Small messages on a Kafka stream, one record at a time, with a strict schema", "answer": "Avro",
                      "explain": "Avro is binary, row-based and schema-first, which is why streaming systems love it."},
                     {"id": "e", "text": "The regulator asks for a plain-text list of self-excluded players", "answer": "CSV",
                      "explain": "Plain text that any program can read. Exactly what CSV is for."},
                     {"id": "f", "text": "The cleaned SpinForge rounds, kept for years and queried with DuckDB", "answer": "Parquet",
                      "explain": "Once data is clean, store it in Parquet: smaller, faster, and the types travel with it."},
                     {"id": "g", "text": "The app writes a log line for every login, with a different set of fields each time", "answer": "JSON Lines",
                      "explain": "Changing fields per record, appended all the time: JSON Lines."},
                 ]},
                {"title": "Which partition key?",
                 "categories": ["Good choice", "Too many tiny files", "Queries can't use it"],
                 "items": [
                     {"id": "h", "text": "`placed_month`, when almost every report is monthly", "answer": "Good choice",
                      "explain": "Queries filter on it, and there are only 12 values a year."},
                     {"id": "i", "text": "`placed_date`, for a nightly job that rewrites only yesterday", "answer": "Good choice",
                      "explain": "365 folders a year is fine, and the nightly job touches just one of them."},
                     {"id": "j", "text": "`bet_id`", "answer": "Too many tiny files",
                      "explain": "One folder per bet means millions of tiny files."},
                     {"id": "k", "text": "`player_id`, with 20,000 players", "answer": "Too many tiny files",
                      "explain": "20,000 folders, most with a few rows each. Far too small."},
                     {"id": "l", "text": "`settled_at` to the minute", "answer": "Too many tiny files",
                      "explain": "Half a million minutes a year. Each folder would hold almost nothing."},
                     {"id": "m", "text": "`signup_channel`, but every report filters by month", "answer": "Queries can't use it",
                      "explain": "A partition only helps when queries filter on it. These queries would still read every folder."},
                     {"id": "n", "text": "`username`, for monthly finance reports", "answer": "Queries can't use it",
                      "explain": "Finance never filters by username, so nothing can be skipped. (And it would create tiny files too.)"},
                 ]},
            ],
            "hints": [
                {"cost": 1, "text": "Avro and Parquet both have schemas. The difference: Avro stores rows (good for writing one record at a time), Parquet stores columns (good for scanning)."},
                {"cost": 1, "text": "For a partition key, ask two questions: do queries filter on it? And how many folders would it create?"},
            ],
            "codex": {"title": "Choosing formats and partitions", "text": md("""
                **CSV** for people and old tools. **JSON Lines** for events and APIs. **Avro** for streams. **Parquet** for analytics and storage.

                A partition key must be **used by queries** and create a **sensible number of folders**.
            """)},
            "debrief": [("lena", "Clear rules, clear lake. Uh-oh… Maya just posted in #incidents.")],
        },
        # ------------------------------------------------------------------ 2.B
        {
            "id": "2.B",
            "type": "boss",
            "title": "Incident: the dashboard shows double money",
            "skill": "Reliability",
            "xp": 220,
            "coffee": 6,
            "story": [
                ("system", "Monday, 08:10 · #incidents"),
                ("maya", "🔴 Priya's dashboard says GGR doubled for some months. Overnight. If this reaches the CEO, we'll have a very long meeting."),
                ("priya", "Sorry, that was me 😬 The partition script crashed halfway on Friday, so I just ran it again…"),
                ("lena", "It's not your fault, Priya. A pipeline must be safe to run again. That property has a name: **idempotency**. Let's fix it properly."),
            ],
            "body": md("""
                A job is **idempotent** when running it twice (or ten times) gives the same result as running it once. It's the most important property of a batch pipeline, because jobs *will* run again: after a crash, after a bug fix, or because a colleague didn't know it had already run.

                **How file pipelines lose it**

                - **Append mode**: every run adds new files next to the old ones. Random file names (`part-8f3a….parquet`) make it easy to miss.
                - **Crashes**: a run that dies halfway leaves half-written folders behind.

                **How to get it back**

                - **Overwrite the partition**: delete a month's folder and write it again. Even safer: write to a temporary folder, then swap it in.
                - Use **fixed file names**, so a new run replaces files instead of adding them.

                A **backfill** means processing past data again, for example after a fix in the source. With partitions you rebuild only the month that changed, not everything.

                **Team trust: 3 points.** A failed check in steps 2 and 3, or a wrong answer in the review, costs one point.
            """),
            "phases": [
                {"title": "Make the lake match the database",
                 "text": "If your partition script ever ran twice, your lake may already count some bets twice. Make sure that `pipelines/partition_bets.py` **replaces** a month's old files and never adds to them. (If you used `OVERWRITE` in task 2.3, it already does.) Run it in the VS Code terminal, with `(.venv)` at the start of the line: `python pipelines/partition_bets.py`. Then run the checks. The game compares every month with the database and remembers your files.",
                 "check": checks.incident_match, "costs_heart": False},
                {"title": "Run it twice",
                 "text": "Run `python pipelines/partition_bets.py` **again** in the same terminal, exactly like a nightly job would, then run the checks. Every bet must still be counted once.",
                 "check": checks.incident_rerun, "costs_heart": True},
                {"title": "Backfill one month",
                 "text": md("""
                    Sam found a problem in **{{month}}**: the payment provider cancelled some bets after they were settled. Run his fix in DBeaver, on your database:

                    ```sql
                    UPDATE bets
                    SET status = 'cancelled', payout = 0, updated_at = now()
                    WHERE placed_at >= '{{start}}' AND placed_at < '{{end}}'
                      AND status IN ('won', 'lost')
                      AND bet_id % 25 = 0;
                    ```

                    Now two things are out of date for that month: your lake, and `data/lake/raw/bets.parquet`, which your script reads. So first export again, in the VS Code terminal: `python pipelines/export_bets.py`

                    Then give `pipelines/partition_bets.py` a `--month` option (with `argparse`), and rebuild **only** that month:

                    `python pipelines/partition_bets.py --month {{month}}`

                    Every other month's files must stay exactly as they are. Be careful with `OVERWRITE`: it empties the **whole** folder you write to.

                    **The option** works like in task 1.B. These lines come before your `COPY`, and the imports go to the top:

                    ```python
                    import argparse
                    import os
                    import shutil

                    parser = argparse.ArgumentParser()
                    parser.add_argument("--month")      # for example 2026-10
                    args = parser.parse_args()
                    ```

                    This option has no `default`. So without `--month`, `args.month` is `None`, and an `if args.month:` tells you if somebody asked for one month.

                    **With a month**, first empty the folder of this month, and only this one:

                    ```python
                    folder = f"data/lake/bets/placed_month={args.month}"
                    shutil.rmtree(folder, ignore_errors=True)    # deletes the folder with everything in it
                    os.makedirs(folder)                          # makes it again, empty
                    ```

                    `shutil.rmtree` doesn't use the recycle bin, so look twice at the name of the folder. `ignore_errors=True` means: if there's no such folder, just go on.

                    **Your turn.** Then write one file into it, with a second `COPY`. It's like your old one, with four differences:

                    - It reads only the bets of this month: `WHERE strftime(placed_at, '%Y-%m') = '{args.month}'`.
                    - It writes to one file, `'{folder}/data_0.parquet'`, with only `(FORMAT parquet)`. There's nothing to split, and the folder is empty already.
                    - It doesn't need the column `placed_month`: the name of the folder says it.
                    - There are `{…}` in the text, so it starts with an `f`: `con.execute(f'''`.

                    **Without a month**, your old `COPY` runs as before. It goes into the `else:`.
                 """),
                 "check": checks.incident_backfill, "costs_heart": True},
                {"title": "Post-incident review", "quiz": True,
                 "text": "The dashboard is right again. Time for the review: what happened, and what did we learn?"},
            ],
            "quiz": [
                {"id": "r1", "q": "What does it mean for a pipeline to be **idempotent**?",
                 "options": ["It runs so fast that nobody notices when it starts again",
                             "Running it many times gives the same result as running it once",
                             "It never crashes, and if it does, it starts again without any help",
                             "It runs exactly once a day, and refuses to start a second time"],
                 "answer": 1,
                 "explain": "Idempotency makes re-runs safe. And re-runs always happen, so it's not optional.",
                 "nudge": "Think about what happened when Priya ran it again."},
                {"id": "r2", "q": "A nightly job writes files with random names (`part-8f3a….parquet`) into the month folder. What happens on a re-run?",
                 "options": ["The old files are replaced, because they're in the same folder",
                             "There are new files next to the old ones, so every bet counts twice",
                             "Nothing: Parquet notices that the rows are there already, and skips them",
                             "The job fails, because the folder of that month isn't empty"],
                 "answer": 1,
                 "explain": "Random names never collide, so nothing gets replaced. The reader sees both copies. That's exactly what doubled Maya's numbers.",
                 "nudge": "Do two random names ever match?"},
                {"id": "r3", "q": "Sam fixes bets from last March in the database. What's the best way to update the lake?",
                 "options": ["Rebuild the whole lake, because one wrong month can change all the others",
                             "Rebuild only the placed_month for March: a backfill of one partition",
                             "Add the repaired bets to the folder of March, as one more file",
                             "Nothing: the lake reads the database again by itself every night"],
                 "answer": 1,
                 "explain": "Rebuilding one partition is fast, cheap and leaves the rest untouched. Appending would create duplicates again.",
                 "nudge": "Which months actually changed?"},
            ],
            "hints": [
                {"cost": 1, "text": "Simplest idempotent pattern: before writing a month, delete its folder (`shutil.rmtree(path, ignore_errors=True)`), then write it fresh. In DuckDB, the `OVERWRITE` option of `COPY` deletes the target folder first, so use it only when you rewrite *everything*."},
                {"cost": 2, "text": "A `--month` option, roughly:\n\n```python\nparser.add_argument(\"--month\")  # e.g. 2026-10\n...\nmonths = [args.month] if args.month else all_months\nfor m in months:\n    folder = LAKE / f\"placed_month={m}\"\n    shutil.rmtree(folder, ignore_errors=True)\n    folder.mkdir(parents=True)\n    con.execute(f\"COPY (SELECT * FROM bets WHERE strftime(placed_at, '%Y-%m') = '{m}') \"\n                f\"TO '{folder.as_posix()}/data_0.parquet' (FORMAT parquet)\")\n```"},
            ],
            "codex": {"title": "Idempotency and backfills", "text": md("""
                **Idempotent**: running a job again gives the same result. Re-runs always happen, after crashes, fixes and mistakes.

                For files: **overwrite whole partitions** (delete, then write, or write to a temporary folder and swap), and use **fixed file names**. Never append blindly.

                A **backfill** reprocesses past data. With partitions, rebuild only what changed.
            """)},
            "debrief": [
                ("maya", "The dashboard is right again, and Priya can re-run anything without fear. Thank you."),
                ("lena", "That's Level 2 done 🎉 You built a data lake, cleaned a partner's feed, and made your pipeline safe to re-run. Next: moving data every night without copying everything every time."),
            ],
            "reward_title": "Lake Keeper",
        },
    ],
}
