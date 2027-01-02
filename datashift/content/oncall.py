"""On-call challenges: short "find the bug" puzzles from Playline's #alerts channel.

Every day the game offers three that you've unlocked and not solved yet. You pick one and get one try.
A challenge unlocks when the task that teaches its idea ("after") is done. Difficulty 1-3 sets the XP.
"""
from ._md import md

ONCALL = [
    # ------------------------------------------------------------------ Level 0-1 ideas
    {"id": "oc-secret", "after": "1.2", "difficulty": 1, "npc": "sam", "title": "A suspicious commit",
     "text": md("""
        A new teammate opens a pull request with this file, `load.py`:

        ```python
        conn = psycopg.connect(host="localhost", dbname="playline",
                               user="etl", password="Sunny-Beach-2026")
        ```

        What's the right first reaction?
     """),
     "options": ["Approve it: the repository is private, so only the team can see it",
                 "Ask them to move the password into `.env`, and to change it",
                 "Ask them to make the password longer",
                 "Ask them to delete the line in a new commit, and then it's gone"],
     "answer": 1,
     "explain": "Once a secret is pushed, assume it's leaked: Git keeps history, and private repos get cloned and shared. Move it to an ignored file or a secret manager, and rotate the password."},
    {"id": "oc-zero-inside", "after": "1.P2", "difficulty": 1, "npc": "sam", "title": "All bets, or only the last one?",
     "text": md("""
        Sam wants the total of all stakes from today. The last bet was 12 euros, and the script says `12.0`, no matter how many bets there are:

        ```python
        for bet in bets:
            total = 0
            total += bet["stake"]

        print(total)
        ```

        What's wrong?
     """),
     "options": ["`print` must be inside the loop, so that it shows every step",
                 "`total = 0` is inside the loop, so every round starts from zero again",
                 "`+=` replaces the old value, so you need `total = total + …`",
                 "The bets are in the wrong order, so only the last one counts"],
     "answer": 1,
     "explain": "The start value belongs above the loop, so it's set only once. Before the loop: zero. In the loop: add. After the loop: show the result."},
    {"id": "oc-remove-loop", "after": "1.P2", "difficulty": 2, "npc": "sam", "title": "One cancelled bet always stays",
     "text": md("""
        Sam deletes the cancelled bets from a list. When two of them stand next to each other, the second one is still there:

        ```python
        for bet in bets:
            if bet["status"] == "cancelled":
                bets.remove(bet)
        ```

        Why, and what's the fix?
     """),
     "options": ["`remove` needs the position and not the bet. Write `bets.remove(0)`, and count up in each round",
                 "The second bet has another status, like `Cancelled`. Compare both of them in small letters",
                 "After a `remove`, the list moves up, so the loop jumps over a bet. Make a new list",
                 "The loop is too fast for the list. With `range(len(bets))`, it waits for each step"],
     "answer": 2,
     "explain": "Never change a list while a loop goes through it. Start with `keep = []`, and `append` every bet that isn't cancelled."},
    {"id": "oc-shared-list", "after": "1.P3", "difficulty": 3, "npc": "sam", "title": "Ben has Anna's bets",
     "text": md("""
        A function puts a bet into a basket. `basket=[]` means: if nobody gives me a basket, take an empty one. But Ben's basket already has Anna's bet in it:

        ```python
        def add_bet(bet, basket=[]):
            basket.append(bet)
            return basket

        anna = add_bet("Dragon Gold")
        ben = add_bet("Wimbledon")
        print(ben)          # ['Dragon Gold', 'Wimbledon']
        ```

        How did that happen?
     """),
     "options": ["`append` always adds to the list that was used last, in any function",
                 "`return` gives back the basket of the first call, because it's still in the memory",
                 "`anna` and `ben` are two names for one player, because the function doesn't know them",
                 "Python makes the empty list only once, when it reads the `def`. All calls share it"],
     "answer": 3,
     "explain": "Write `basket=None`, and make the list inside the function: `if basket is None: basket = []`. This is one of the most popular questions in Python interviews."},
    {"id": "oc-count-star", "after": "1.7", "difficulty": 1, "npc": "maya", "title": "Every country has bets?",
     "text": md("""
        Maya's report says every country had bets last month, even Brazil, which launched yesterday:

        ```sql
        SELECT p.country, COUNT(*) AS bet_count
        FROM players p
        LEFT JOIN bets b ON b.player_id = p.player_id
        GROUP BY p.country;
        ```

        Why does Brazil show 12 bets when it has 12 players and no bets?
     """),
     "options": ["A LEFT JOIN shows every bet twice. Use a JOIN, and divide the numbers by two",
                 "COUNT(*) counts the empty rows the LEFT JOIN makes for players without bets. Use COUNT(b.bet_id)",
                 "GROUP BY needs the player, too. Without it, the bets of the countries get mixed up",
                 "Brazil's players could already bet last month, in a test that Maya doesn't know"],
     "answer": 1,
     "explain": "A LEFT JOIN keeps players with no match and fills the bet columns with NULL. COUNT(*) counts those rows; COUNT(b.bet_id) skips the NULLs."},
    {"id": "oc-fanout", "after": "1.7", "difficulty": 2, "npc": "maya", "title": "Deposits tripled overnight",
     "text": md("""
        A new query shows total deposits three times higher than the bank says:

        ```sql
        SELECT SUM(t.amount) AS deposits
        FROM transactions t
        JOIN bets b ON b.player_id = t.player_id
        WHERE t.type = 'deposit';
        ```

        What's wrong?
     """),
     "options": ["`type` must be in double quotes, or Postgres adds up all types together",
                 "Every deposit is repeated once for each bet of that player",
                 "SUM can't add numeric values, so it rounds each of them up to a full euro",
                 "The WHERE runs after the SUM, so the withdrawals are in the total, too"],
     "answer": 1,
     "explain": "Joining a one-to-many table multiplies rows. If a player has 3 bets, each deposit appears 3 times. Don't join what you don't need, or aggregate before joining."},
    {"id": "oc-where-left", "after": "1.7", "difficulty": 2, "npc": "daniel", "title": "Where did the quiet players go?",
     "text": md("""
        Daniel wants *every* player, with their number of won bets (0 if none):

        ```sql
        SELECT p.player_id, COUNT(b.bet_id) AS wins
        FROM players p
        LEFT JOIN bets b ON b.player_id = p.player_id
        WHERE b.status = 'won'
        GROUP BY p.player_id;
        ```

        Players who never won are missing. Why?
     """),
     "options": ["COUNT leaves out every group with a zero. Use SUM, and add 0 to it",
                 "The WHERE removes players without bets. Move the filter into the ON",
                 "GROUP BY needs the username, too, or players without a name get lost on the way",
                 "A LEFT JOIN needs the tables in the other order. Put `bets` first"],
     "answer": 1,
     "explain": "WHERE runs after the join, and NULL = 'won' isn't true. Filtering inside `ON b.player_id = p.player_id AND b.status = 'won'` keeps every player."},
    {"id": "oc-now", "after": "1.7", "difficulty": 1, "npc": "jonas", "title": "Yesterday's test is red today",
     "text": md("""
        Jonas's test checks "bets in the last 7 days" on a fixed test dataset. It passed yesterday and fails today. Nobody changed the data or the code:

        ```sql
        SELECT count(*) FROM bets WHERE placed_at > now() - interval '7 days';
        ```

        Why?
     """),
     "options": ["Postgres got slower",
                 "`now()` moves every day, but the data doesn't",
                 "The interval is wrong: only `interval '168 hours'` means exactly seven days",
                 "Each run of a test changes the times in the table a little"],
     "answer": 1,
     "explain": "Anything based on the clock changes between runs. For fixed data, anchor windows to max(placed_at) or to a date you pass in."},
    {"id": "oc-float", "after": "1.5", "difficulty": 1, "npc": "maya", "title": "Two cents missing",
     "text": md("""
        Maya's total is €0.02 off after summing 2 million payments. The column was created like this:

        ```sql
        amount double precision
        ```

        What's the fix?
     """),
     "options": ["Round the total to two decimals at the end",
                 "Store money as `numeric(12,2)`, and never as float",
                 "Use SUM(DISTINCT amount), so that no payment is counted twice",
                 "Add up the payments in small groups first, one group for each day"],
     "answer": 1,
     "explain": "Floats are binary approximations: 0.10 can't be stored exactly, and tiny errors add up. Exact types like numeric, or integer minor units, keep every cent."},
    {"id": "oc-rank", "after": "1.8", "difficulty": 2, "npc": "daniel", "title": "Four players in a top 3",
     "text": md("""
        Daniel's "top 3 per country" sometimes has four rows for one country:

        ```sql
        SELECT * FROM (
          SELECT country, player_id, turnover,
                 RANK() OVER (PARTITION BY country ORDER BY turnover DESC) AS r
          FROM totals
        ) x WHERE r <= 3;
        ```

        Why, and what's the fix?
     """),
     "options": ["PARTITION BY puts some players into two countries. Use GROUP BY for the country first",
                 "RANK gives ties the same number. Use ROW_NUMBER, and also sort by `player_id`",
                 "The limit is in the wrong place. Put `LIMIT 3` into the subquery, after the ORDER BY",
                 "The turnover has too many decimals. Round it first, so that each number is there once"],
     "answer": 1,
     "explain": "RANK and DENSE_RANK give equal values equal ranks. ROW_NUMBER always gives unique numbers, and a second ORDER BY column makes the result deterministic."},
    {"id": "oc-seed", "after": "1.B", "difficulty": 2, "npc": "jonas", "title": "Different players, same seed",
     "text": md("""
        ```python
        fake = Faker()
        countries = {"Malta", "Estonia", "Finland", "Ireland"}
        random.seed(42)
        Faker.seed(42)
        for i in range(n):
            country = random.choice(list(countries))
        ```

        The seed is fixed, but countries still change between runs. Why?
     """),
     "options": ["Faker sets the seed of `random` back to the time of the computer",
                 "The order of a set of texts can change between runs. Use a list",
                 "`random.choice` ignores the seed, and only `random.randint` uses it",
                 "The seed must be set inside the loop, once for each of the players"],
     "answer": 1,
     "explain": "String hashing is randomized per Python process, so set order changes between runs. Loop order is one of the inputs determinism needs you to fix."},
    {"id": "oc-truncate", "after": "1.B", "difficulty": 3, "npc": "jonas", "title": "IDs start at 5,001",
     "text": md("""
        After running the generator a second time, `player_id` starts at 5001 instead of 1. Every bet in the test data now points to different ids:

        ```sql
        TRUNCATE players CASCADE;
        -- then INSERT ... with player_id from a SERIAL column
        ```

        What's the cleanest fix?
     """),
     "options": ["Use DELETE in place of TRUNCATE, because it starts the numbers at 1 again",
                 "Add `RESTART IDENTITY` to the TRUNCATE, or set the ids in the script",
                 "Take 5,000 away from the id in every query that reads the bets",
                 "Delete the whole database each time, and make it again from the beginning"],
     "answer": 1,
     "explain": "Sequences keep counting after TRUNCATE unless you restart them. Deterministic data needs deterministic ids too."},
    # ------------------------------------------------------------------ Level 2 ideas
    {"id": "oc-csv-comma", "after": "2.2", "difficulty": 1, "npc": "priya", "title": "One row, too many columns",
     "text": md("""
        Priya's script fails on line 4,812 of a CSV: "expected 5 fields, saw 6". The line is:

        ```
        4812,Kowalski, Anna,anna@example.com,Ireland,2026-02-01T10:00:00+00:00
        ```

        What went wrong in the export?
     """),
     "options": ["The file is too long",
                 "A name has a comma in it, and there are no quotes around it",
                 "Ireland isn't in the list of countries, so the export added a field",
                 "The timestamp has a time zone"],
     "answer": 1,
     "explain": "Joining values with commas by hand breaks as soon as a value has a comma, quote or line break. Python's csv module and DuckDB's COPY quote values for you."},
    {"id": "oc-tz-month", "after": "2.3", "difficulty": 2, "npc": "maya", "title": "October is missing 40 bets",
     "text": md("""
        Maya compares October in the lake with October in the database. The lake has 40 bets fewer, and November has 40 more. The partition script runs on a laptop in Tallinn (UTC+2):

        ```python
        month = bet.placed_at.astimezone().strftime("%Y-%m")
        ```

        What's happening?
     """),
     "options": ["Parquet rounds the times to full days, so some bets move to the next month",
                 "The script uses the laptop's local time, so some bets move to November",
                 "`strftime` counts the months from 0, so the last days are in the wrong one",
                 "The lake was filled some days later, so the newest bets aren't in it yet"],
     "answer": 1,
     "explain": "Time-based partitions must use one agreed clock, usually UTC. Local time moves rows across day and month edges."},
    {"id": "oc-append", "after": "2.3", "difficulty": 2, "npc": "priya", "title": "The lake is twice as big",
     "text": md("""
        After a retry, the lake has twice as many rows:

        ```python
        pq.write_to_dataset(table, "data/lake/bets", partition_cols=["placed_month"])
        ```

        Why?
     """),
     "options": ["Parquet can't compress the same rows a second time",
                 "Each run writes files with new names next to the old ones",
                 "`partition_cols` saves each row twice, once with the month and once without it",
                 "The table was still in the memory after the first try, so it was read twice"],
     "answer": 1,
     "explain": "Appending with random names is not idempotent. Overwrite whole partitions (or use fixed file names) so a re-run replaces instead of adds."},
    {"id": "oc-pruning", "after": "2.4", "difficulty": 2, "npc": "priya", "title": "Still reading every file",
     "text": md("""
        The lake is partitioned by `placed_month`, but this query still reads all 24 folders:

        ```sql
        SELECT sum(stake)
        FROM read_parquet('data/lake/bets/*/*.parquet', hive_partitioning = true)
        WHERE placed_at >= '2026-10-01' AND placed_at < '2026-11-01';
        ```

        How do you make it read only October?
     """),
     "options": ["Add an index on `placed_at`",
                 "Filter on the partition column, too: `AND placed_month = '2026-10'`",
                 "Save the files as CSV, because DuckDB can jump to the right line in them",
                 "Sort the files by `stake`, so that the sum is ready before the last file"],
     "answer": 1,
     "explain": "Partition pruning works on the partition key. Filters on other columns can still skip row groups using min/max statistics, but not whole folders."},
    {"id": "oc-tiny-files", "after": "2.3", "difficulty": 3, "npc": "lena", "title": "The lake got slow",
     "text": md("""
        A nightly job writes a new Parquet file every minute, partitioned by `placed_date`. After a year, a simple count takes minutes, though the data is only 2 GB.

        What's the most likely cause, and the fix?
     """),
     "options": ["Parquet is slow for counting. Save the table as CSV, and count the lines",
                 "Half a million tiny files. Put each day into a few big ones",
                 "The disk is nearly full. Delete the days that are older than a month",
                 "The partition key is wrong. Use `bet_id`, so that each bet has its own folder"],
     "answer": 1,
     "explain": "The small files problem. Every file has to be opened and its metadata read. Compaction (rewriting many small files into a few large ones) is a standard maintenance job."},
    {"id": "oc-cents", "after": "2.6", "difficulty": 1, "npc": "daniel", "title": "A €150 spin?",
     "text": md("""
        Daniel's dashboard shows a slot spin with a €150 stake. The player's limit is €5. The raw record says:

        ```json
        {"schema_version": 2, "round_id": "SF-77", "bet_cents": 150}
        ```

        What happened?
     """),
     "options": ["The player found a way to bet more than the limit, so risk must look at it",
                 "The pipeline read `bet_cents` as euros. 150 cents is €1.50. Convert minor units",
                 "JSON can't save decimals, so the point got lost on the way",
                 "Version 2 is broken, so the provider has to send version 1 again"],
     "answer": 1,
     "explain": "Always check the unit of a money field. Minor units (cents) are common in APIs, because integers avoid float problems."},
    {"id": "oc-dedupe-key", "after": "2.6", "difficulty": 2, "npc": "daniel", "title": "Rounds are disappearing",
     "text": md("""
        To remove the provider's re-sent duplicates, someone wrote:

        ```sql
        SELECT DISTINCT ON (player_id, game_code) *
        FROM rounds;
        ```

        Daniel now sees only one round per player per game. What's wrong?
     """),
     "options": ["`DISTINCT ON` only keeps the first row that was ever saved",
                 "It uses the wrong key: only the same `round_id` is a duplicate",
                 "It has to be `DISTINCT ON (*)`, so that Postgres compares all of the columns",
                 "It needs an `ORDER BY player_id`, or Postgres throws rows away by chance"],
     "answer": 1,
     "explain": "Deduplicate by the unique key of the event, here round_id. A key that's too broad deletes real data quietly."},
    {"id": "oc-unknown-version", "after": "2.6", "difficulty": 3, "npc": "lena", "title": "Version 3 at 3 am",
     "text": md("""
        ```python
        if rec["schema_version"] == 1:
            stake = Decimal(rec["bet"]["amount"])
        else:
            stake = Decimal(rec["bet_cents"]) / 100
        ```

        The provider starts sending `schema_version: 3`, where money is in `stake_eur`. What does this code do?
     """),
     "options": ["It stops with a clear message that says which version it doesn't know",
                 "It treats version 3 like version 2, and that goes wrong",
                 "It finds `stake_eur` by itself, because the name also starts with `stake`",
                 "It leaves out the record"],
     "answer": 1,
     "explain": "An `else` branch is a guess about the future. Match every known version explicitly, and raise an error (or quarantine the record) for anything else."},
    # ------------------------------------------------------------------ Level 3 ideas
    {"id": "oc-killed", "after": "2.P", "difficulty": 2, "npc": "lena", "title": "The night job ends without a word",
     "text": md("""
        For weeks, this small script ran every night. Since the big football weekend, it ends in the middle. There's no traceback in the log, only this:

        ```
        2026-12-06 03:12:44 INFO Reading data/app_log/2026-12-05.jsonl.gz
        Killed
        ```

        The important lines of the script:

        ```python
        events = sorted(read_events(LOG), key=lambda e: e["at"])
        for event in events:
            count(event)
        ```

        `read_events` is a generator. What do you change?
     """),
     "options": ["Remove `sorted`: it keeps all events, and you only count them", "Write `try` and `except` around the loop, so that you see the error",
                 "Pack the log a second time, so it gets smaller", "Start the script again until it works"],
     "answer": 0,
     "explain": "`sorted()` collects everything first, so the generator doesn't help anymore. A bigger day was enough to fill the memory. And `except` never sees it, because the script is killed from outside."},
    {"id": "oc-class-list", "after": "2.C", "difficulty": 2, "npc": "jonas", "title": "Everybody has the same errors",
     "text": md("""
        A new program collects the broken lines of every studio. Blue Kettle has one of them, and Tiny Comet has none. But the report says 1 for both:

        ```python
        class Studio:
            errors = []

            def __init__(self, name):
                self.name = name

        kettle = Studio("Blue Kettle")
        comet = Studio("Tiny Comet")
        kettle.errors.append("line 17")
        ```

        What's wrong?
     """),
     "options": ["`append` adds to every list that has the name `errors`", "Tiny Comet copies the errors of the studio before it", "The list belongs to the class, so all studios share it",
                 "Without `@dataclass`, objects can't have fields of their own"],
     "answer": 2,
     "explain": "What stands right under `class` exists once, for all objects. That's fine for a fixed value like a share, but not for a list that grows. Make it in `__init__`: `self.errors = []`. Then every object gets a list of its own."},
    {"id": "oc-pandas-copy", "after": "2.D", "difficulty": 2, "npc": "priya", "title": "The test bets are still there",
     "text": md("""
        My script should set the stake of all test bets to 0. It runs to the end, but the sum is the same as before:

        ```python
        bets = pd.read_csv("bets.csv")
        bets[bets["player"] == "test"]["stake"] = 0
        print(bets["stake"].sum())
        ```

        There's only a yellow text about a `ChainedAssignmentError`. What's wrong?
     """),
     "options": ["`==` compares texts only if both are in capital letters",
                 "`bets[…]` gives back a new table, and only this copy gets the 0",
                 "`sum()` still uses the numbers that are in the file",
                 "A stake can't be 0, so pandas leaves the old number there, and shows the yellow text"],
     "answer": 1,
     "explain": "Two pairs of brackets are two steps: the first one makes a copy, and the second one changes it. Do it in one step: `bets.loc[bets[\"player\"] == \"test\", \"stake\"] = 0`. And read the warnings: this one says exactly that."},
    {"id": "oc-watermark-clock", "after": "3.3", "difficulty": 2, "npc": "lena", "title": "A few bets never arrive",
     "text": md("""
        Once or twice a day, a bet exists in the app but never reaches the warehouse. The pipeline does this:

        ```python
        started = datetime.now(timezone.utc)
        rows = read("SELECT * FROM bets WHERE updated_at > %s", last_watermark)
        upsert(rows)
        save_watermark(started)
        ```

        What's the bug?
     """),
     "options": ["The upsert is too slow",
                 "The watermark comes from the clock, and not from the loaded rows",
                 "`updated_at` is the wrong column: only `placed_at` says when a bet was made",
                 "The query has no ORDER BY, so Postgres leaves out a row now and then"],
     "answer": 1,
     "explain": "Take the new watermark from the rows you actually loaded (max(updated_at)), and consider a small lookback for late commits."},
    {"id": "oc-insert-dupes", "after": "3.3", "difficulty": 1, "npc": "priya", "title": "Bets counted twice",
     "text": md("""
        Priya counts settled bets in the warehouse and gets more than the app. The incremental run does:

        ```sql
        INSERT INTO raw.bets SELECT * FROM changes;
        ```

        Why?
     """),
     "options": ["DuckDB counts the rows of a table only after the next restart",
                 "A settled bet is inserted next to its old, open version. Upsert by `bet_id` instead",
                 "The table `changes` is empty, so the rows of the last run are loaded again",
                 "Somebody counts the open bets in the app, and forgets the settled ones"],
     "answer": 1,
     "explain": "Changed rows already exist in the warehouse. Replace them (MERGE, INSERT OR REPLACE, or delete-then-insert)."},
    {"id": "oc-save-first", "after": "3.3", "difficulty": 3, "npc": "sam", "title": "The crash that lost an hour",
     "text": md("""
        The job crashed halfway at 14:05. It was restarted at 14:10 and finished fine. But the warehouse is missing every change between 13:00 and 14:00. The code:

        ```python
        save_watermark(new_watermark)   # first, so we don't forget
        upsert(rows)                    # the crash happened here
        ```

        What's the fix?
     """),
     "options": ["Start the job again faster, so that fewer changes can get lost",
                 "Save the watermark after the rows, best in the same transaction",
                 "Run the job every minute, so that a crash only costs a few rows",
                 "Save the watermark twice, once before the rows and once after them"],
     "answer": 1,
     "explain": "Progress must be recorded after the work is done. Otherwise a crash skips data forever."},
    {"id": "oc-index-lock", "after": "3.E", "difficulty": 2, "npc": "sam", "title": "Saturday, 20:05: nobody can bet",
     "text": md("""
        Players can open the app and see their old bets, but every new bet hangs. The database is running, and it isn't even busy. Somebody started this at 20:04, and it's still running:

        ```sql
        CREATE INDEX bets_game_idx ON bets (game_id);
        ```

        What do you do?
     """),
     "options": ["Wait: an index only reads the table, so the reason must be somewhere else",
                 "Stop it, so that people can bet again. Then build it later with CREATE INDEX CONCURRENTLY",
                 "Restart the app, because its connections to the database are too old",
                 "Create a second index, so that the first one is ready sooner"],
     "answer": 1,
     "explain": "A normal CREATE INDEX lets people read, but it stops all writing until it's ready. With CONCURRENTLY it takes longer, and the app goes on."},
    {"id": "oc-two-jobs", "after": "3.T", "difficulty": 3, "npc": "sam", "title": "One invoice, two emails",
     "text": md("""
        The job for invoices got slow, so I started a second one next to it. Now some customers get their invoice twice. This is what both jobs do, again and again:

        ```sql
        SELECT invoice_id FROM invoices WHERE sent_at IS NULL LIMIT 1;
        -- send the email
        UPDATE invoices SET sent_at = now() WHERE invoice_id = 4711;
        ```

        Each step works. What's missing?
     """),
     "options": ["An index on `sent_at`, so that both jobs are faster",
                 "`ORDER BY invoice_id`, so that both jobs go through the list in the same order",
                 "Both can read the same invoice first. Lock it: `FOR UPDATE SKIP LOCKED`",
                 "A second `UPDATE` at the end, for the invoices that were sent twice"],
     "answer": 2,
     "explain": "Between the SELECT and the UPDATE, the second job finds the same invoice. With `FOR UPDATE`, the row belongs to the first one until its COMMIT, and `SKIP LOCKED` lets the second one take the next row and not wait."},
    {"id": "oc-new-month", "after": "3.P", "difficulty": 2, "npc": "sam", "title": "00:01, and every login fails",
     "text": md("""
        It's 1 January, one minute after midnight. Nobody can log in any more, because the app can't save the login:

        ```
        ERROR: no partition of relation "logins" found for row
          Detail: Partition key of the failing row contains (logged_in_at) = (2027-01-01 00:00:02+00).
        ```

        The table has twelve parts, from January to December 2026. What do I do first?
     """),
     "options": ["Start the database again, so that it reads the new year", "Drop the part for January 2026, because it has the same name as the new month",
                 "Create the part for January 2027, and then find out why the job for it didn't run", "Write the logins of tonight with the date of yesterday, and move them tomorrow"],
     "answer": 2,
     "explain": "One `CREATE TABLE … PARTITION OF` and the logins work again. After that comes the real repair: a job that makes the parts months in advance, and an alert when one is missing."},
    {"id": "oc-slow-load", "after": "3.F", "difficulty": 2, "npc": "priya", "title": "The load that got 40 times slower",
     "text": md("""
        Our nightly load updates 2 million rows in `customers`. Until Monday, it took 3 minutes. Since Tuesday, it takes two hours. The load itself hasn't changed, there are as many rows as before, and nobody else is working in the database at night.

        On Tuesday morning, Support asked for a small thing: a log that shows who changes the address of a customer. What do you look at first?
     """),
     "options": ["If the disk is full, because 2 million rows need a lot of space", "The password of the load, because it was changed on Tuesday",
                 "The triggers on `customers`: one may run for each of the 2 million rows", "The time zone of the server, because the load runs at night"],
     "answer": 2,
     "explain": "A new trigger with `FOR EACH ROW` runs once for every row, and it isn't in the code of the load. With `WHEN (OLD.address IS DISTINCT FROM NEW.address)`, its program only starts if the address is really a new one."},
    {"id": "oc-clean-merge", "after": "3.G", "difficulty": 2, "npc": "jonas", "title": "Two good changes, one broken night",
     "text": md("""
        Yesterday, two pull requests were merged into the pipeline, one after the other. Both had a review, both were tested, and there was no conflict. At 03:00, the job stopped:

        ```
        Binder Error: Referenced column "stake" not found in FROM clause!
        Candidate bindings: "stake_cents", "payout_cents", "status"
        ```

        ```
        a1f03c2 Merge pull request 52: new report of big bets
        77be910 Merge pull request 51: rename stake to stake_cents
        ```

        How could that happen?
     """),
     "options": ["Git has lost some lines while it was merging the second one",
                 "Pull request 52 was tested before 51 was merged, and uses the old name",
                 "DuckDB needs a restart after a column gets a new name",
                 "Somebody has used `git push --force`, so pull request 51 isn't in the main line anymore"],
     "answer": 1,
     "explain": "Each change was right alone, and they only break together. Git doesn't see it, because they're in different files. The repair is one word in the new report. So that it doesn't happen again: bring `main` into your branch and run the tests again, right before the merge. GitHub can demand that."},
    {"id": "oc-deletes", "after": "3.1", "difficulty": 2, "npc": "maya", "title": "Chargebacks that never left",
     "text": md("""
        The app deletes a deposit when the bank reverses it (a chargeback). Finance says the warehouse still shows deposits that no longer exist. The pipeline loads `transactions` incrementally by `updated_at`.

        Why are the deposits still there?
     """),
     "options": ["The warehouse is slow, so deleted rows only disappear after some days",
                 "A deleted row isn't there anymore, so the query can't find it",
                 "A deposit can't be deleted, so the app only gives it another number",
                 "The watermark is too new"],
     "answer": 1,
     "explain": "Deletes are invisible to queries on the current table. The change log (CDC) or a deleted_at column makes them visible."},
    # ------------------------------------------------------------------ Level 4 ideas
    {"id": "oc-limit-cost", "after": "4.1", "difficulty": 1, "npc": "maya", "title": "\"I only asked for 10 rows\"",
     "text": md("""
        Priya ran this in the cloud warehouse trial, which charges per byte scanned. The table is 3 TB:

        ```sql
        SELECT * FROM bets LIMIT 10;
        ```

        It cost €15. She expected almost nothing. Why?
     """),
     "options": ["The warehouse made a mistake, so Priya should ask for the money back",
                 "`LIMIT` doesn't change how much is read: it was the whole table",
                 "The first query of the day is always expensive, because everything has to start",
                 "`LIMIT 10` reads the table ten times, once for each of the rows"],
     "answer": 1,
     "explain": "Many warehouses also offer a free table preview in their UI. In SQL, read less: fewer columns, partition filters."},
    {"id": "oc-rows-frame", "after": "4.3", "difficulty": 2, "npc": "maya", "title": "A 7-day average over 11 days",
     "text": md("""
        Over Christmas, nothing was settled for 4 days. Maya says the "7-day" average on 2 January includes bets from 22 December. The query:

        ```sql
        avg(ggr) OVER (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)
        ```

        What's wrong?
     """),
     "options": ["`avg` can't be a window function",
                 "ROWS counts rows and not days, so it goes back too far",
                 "The ORDER BY must be DESC, or the window looks into the future",
                 "The days over Christmas were in another time zone, so they come later"],
     "answer": 1,
     "explain": "RANGE uses the values of the ORDER BY column, so it really means \"the last 7 days\" even when days are missing."},
    {"id": "oc-union", "after": "4.D", "difficulty": 2, "npc": "daniel", "title": "The payments got smaller",
     "text": md("""
        Since last night, all payments of a day come from this query. Before, two separate queries gave €48,310 for the card and €9,105 for the bank. Now the sum is €57,195, and not €57,415:

        ```sql
        SELECT sum(amount)
        FROM (
            SELECT player_id, amount, day FROM card_payments
            UNION
            SELECT player_id, amount, day FROM bank_payments
        );
        ```

        No error, no empty column. Where are the €220?
     """),
     "options": ["`sum` leaves out the payments where the player isn't known",
                 "The columns of the two tables are in a different order",
                 "`UNION` throws away payments that look the same",
                 "The payments of the last hour haven't been loaded yet"],
     "answer": 2,
     "explain": "`UNION` throws away repeated rows, also when they come from the same table. Two payments of €20 on one day are two payments. `UNION ALL` keeps them."},
    {"id": "oc-json-text", "after": "4.F", "difficulty": 2, "npc": "maya", "title": "€20 is more than €100",
     "text": md("""
        We have to look at every deposit of more than €100. Since we read them from the events of the app, the list is much too long. There are deposits of €20 and €50 in it:

        ```sql
        SELECT event ->> 'player_id' AS player_id,
               event -> 'data' ->> 'amount' AS amount
        FROM raw_events
        WHERE event ->> 'name' = 'deposit_done'
          AND event -> 'data' ->> 'amount' > '100';
        ```

        What's wrong with this query?
     """),
     "options": ["`->>` gives a text, and as a text, `'20'` is bigger than `'100'`",
                 "The amounts are in cents, so the limit has to be 10000",
                 "The first arrow has to be `->>`, too, because `amount` is a number and not a text",
                 "Some events are there twice, and their amounts are added up"],
     "answer": 0,
     "explain": "Texts are compared letter by letter, and 2 comes after 1. Turn the amount into a number first: `CAST(event -> 'data' ->> 'amount' AS DECIMAL(10,2)) > 100`."},
    {"id": "oc-twice-three", "after": "4.S", "difficulty": 2, "npc": "maya", "title": "Twice as many bets at 3 in the morning",
     "text": md("""
        I look for unusual nights, and this one is unusual. In Finland, there were 212 bets between 3 and 4 in the morning on Sunday, 25 October. On a normal Sunday, there are about 100 in this hour. In the hours around it, everything looks normal.

        ```sql
        SELECT extract(hour FROM placed_at AT TIME ZONE 'Europe/Helsinki') AS hour,
               count(*) AS bets
        FROM bets
        WHERE CAST(placed_at AT TIME ZONE 'Europe/Helsinki' AS DATE) = '2026-10-25'
        GROUP BY hour
        ORDER BY hour;
        ```

        Is somebody attacking us?
     """),
     "options": ["Yes: twice as many bets in one hour are always a bot",
                 "No: the query counts some bets twice, because it has no `DISTINCT`",
                 "No: the clocks went back, so there were two hours with the name 3",
                 "No: `AT TIME ZONE` gives the wrong hour in winter, so these bets are from 2 o'clock"],
     "answer": 2,
     "explain": "At 4 o'clock, the clocks in Finland went back to 3, and the hour came again. So two real hours are on one pile. In UTC, they're two different hours, and each of them is normal. In March, the opposite happens: one hour of the night is missing."},
    {"id": "oc-never-ends", "after": "4.R", "difficulty": 2, "npc": "sam", "title": "A job that needs four seconds runs for five hours",
     "text": md("""
        This job lists the games in every category. It has run every night for a year, and needs four seconds. Tonight, it's still running after five hours. The query is the same as yesterday, and the server is fine.

        ```sql
        WITH RECURSIVE inside AS (
            SELECT category_id, category_id AS top
            FROM categories
            WHERE parent_id IS NULL OR category_id = 12
            UNION ALL
            SELECT c.category_id, i.top
            FROM inside AS i
            JOIN categories AS c ON c.parent_id = i.category_id
        )
        SELECT top, count(*) FROM inside GROUP BY top;
        ```

        Yesterday afternoon, somebody tidied up the categories: *Slots* (12) is now in *New games* (31). What do you check?
     """),
     "options": ["If the statistics of the table are old, so Postgres takes a bad plan: run `ANALYZE categories`",
                 "If somebody has added so many categories that the query needs more memory",
                 "If *Slots* has lost its games, because its number has changed",
                 "If *New games* is somewhere inside *Slots*: then it goes round in a circle"],
     "answer": 3,
     "explain": "12 is in 31, and 31 is in 12. Every round finds the next category, and `UNION ALL` never says that it's done. Repair the data first. Then give the query a path or `UNION`, and the table a test that nobody is their own parent, so that one click can't stop a night again."},
    {"id": "oc-robots-like-a", "after": "4.A", "difficulty": 2, "npc": "priya", "title": "The new page has lost 1,400 players",
     "text": md("""
        I'm counting first now, as you showed me. A new test started yesterday: a page with more pictures (B) against the old one (A).

        ```
        list       |      A |      B | surprise
        assigned   | 21,040 | 20,911 | 0.6
        in report  | 20,815 | 19,402 | 7.0
        ```

        Between these two lists, there's only one step: our filter for bots. It throws out everybody who opens more than 40 files in ten seconds. What has happened?
     """),
     "options": ["The coin isn't fair: it gave more players to A than to B, so the test needs a new coin and a new start",
                 "More bots than usual have found the new page",
                 "It's chance: with 40,000 players, 1,400 aren't many",
                 "The new page loads so many pictures that the filter takes real players for bots"],
     "answer": 3,
     "explain": "The coin is fine: in `assigned`, both groups have the same size. But the filter works differently for the two pages. Every picture is a file, so somebody with a fast connection opens 40 of them in a moment. A filter mustn't depend on the version. Change it, and then count again."},
    {"id": "oc-two-rates", "after": "4.N", "difficulty": 2, "npc": "maya", "title": "Finland has doubled in one night",
     "text": md("""
        On 1 January, Finland's GGR was suddenly twice as high as on every day before. The players didn't do anything special. All other countries are normal.

        My report joins the daily GGR with the tax rates. This is what's in `tax_rates` for Finland:

        ```
        country | rate | valid_from | valid_to
        Finland | 0.22 | 2026-01-01 | NULL
        Finland | 0.24 | 2027-01-01 | NULL
        ```

        What has happened?
     """),
     "options": ["The new rate is higher, so more money is left for us, and the GGR goes up",
                 "Nobody has closed the old rate, so every day in January finds two of them",
                 "The report still takes the old rate, because it was there first",
                 "The night of New Year counts for two days, because of the time zone"],
     "answer": 1,
     "explain": "The old rate still has `NULL` in `valid_to`, so it's valid for ever, and since 1 January there are two. Every day is there twice after the join, and so is its GGR. Set `valid_to` of the old rate to 2027-01-01. Then add a test: no country may have two rates on the same day."},
    {"id": "oc-stale-mart", "after": "4.B", "difficulty": 2, "npc": "priya", "title": "The dashboard stopped on Tuesday",
     "text": md("""
        It's Friday. The revenue dashboard's last day is Tuesday, but the warehouse has bets up to this morning. The dashboard reads `marts.daily_ggr`.

        What's the most likely cause?
     """),
     "options": ["The browser still shows the old page",
                 "The mart wasn't built again after the last loads",
                 "The bets after Tuesday are invalid, so the warehouse doesn't show them",
                 "DuckDB has deleted the newest rows, because the file was getting too big"],
     "answer": 1,
     "explain": "A mart is a copy. Rebuild it right after every load, and alert when its newest day falls behind the raw data."},
    # ------------------------------------------------------------------ Level 5 ideas
    {"id": "oc-hardcoded-table", "after": "5.2", "difficulty": 1, "npc": "lena", "title": "dbt built them in the wrong order",
     "text": md("""
        `dbt build` sometimes fails with *Table fct_bets does not exist* when it builds `daily_report`. The model is:

        ```sql
        select day, sum(ggr) as ggr
        from main.fct_bets
        group by day
        ```

        Why does dbt get the order wrong?
     """),
     "options": ["dbt builds the models in a random order. Give them numbers in their names",
                 "The name is written by hand, so dbt sees no dependency. Use `ref('fct_bets')`",
                 "`daily_report` should be a view, because a view never needs its table",
                 "The schema `main` is wrong, so dbt looks for the table in another database each time"],
     "answer": 1,
     "explain": "dbt only knows dependencies it can see through ref() and source(). Hard-coded names break the DAG."},
    {"id": "oc-test-always-fails", "after": "5.3", "difficulty": 2, "npc": "jonas", "title": "A test that always fails",
     "text": md("""
        A singular test is supposed to find won bets that paid out less than the stake:

        ```sql
        select count(*) from {{ ref('stg_bets') }}
        where status = 'won' and payout <= stake
        ```

        The data is perfect, but the test fails on every run, with "1 result". Why?
     """),
     "options": ["dbt runs the test twice, once before the build and once after it",
                 "A count is always one row, and dbt wants no rows",
                 "The status must be in capital letters, or the test finds the wrong bets",
                 "A test like this needs a line in a YAML file, or it always fails"],
     "answer": 1,
     "explain": "A dbt test is a query for bad rows. Zero rows means pass. A count is always one row, so it always fails."},
    {"id": "oc-empty-key", "after": "5.N", "difficulty": 2, "npc": "priya", "title": "Forty bonuses are missing",
     "text": md("""
        The table `promo.bonuses` has 1,960 rows, and my list has only 1,920. The list is a join of the bonuses with their campaigns. This is how the new version of the table was made:

        ```sql
        CREATE TABLE promo.bonuses (
            bonus_id    integer PRIMARY KEY,
            campaign_id integer REFERENCES promo.campaigns (campaign_id),
            amount      numeric(10,2) NOT NULL CHECK (amount > 0)
        );
        ```

        There's a foreign key! How can a bonus have no campaign?
     """),
     "options": ["The foreign key only works after the next restart of the database", "Somebody has deleted 40 campaigns, and their bonuses have stayed in the table",
                 "`campaign_id` can be empty, and a foreign key lets `NULL` through", "The numbers of the 40 bonuses are too big for `integer`"],
     "answer": 2,
     "explain": "A campaign that's still in use can't be deleted, the foreign key stops that. But an empty `campaign_id` points to nothing, so there's nothing to check. Only `NOT NULL` refuses it. And a normal join throws these rows away without a word."},
    {"id": "oc-fact-fanout", "after": "5.4", "difficulty": 3, "npc": "maya", "title": "GGR tripled in the star",
     "text": md("""
        After a change, total GGR from `fct_bets` is three times the real number. The new model:

        ```sql
        select b.*, t.type as last_payment_type
        from {{ ref('stg_bets') }} b
        left join {{ ref('stg_transactions') }} t using (player_id)
        ```

        What happened?
     """),
     "options": ["A left join can't add rows, so there must be a mistake in `stg_bets`",
                 "Each bet is repeated once for every transaction of its player",
                 "Transactions have their own GGR, and it's added to the one of the bets",
                 "The model should be a view"],
     "answer": 1,
     "explain": "A one-to-many join breaks the fact's grain. Pick one row per player first (or don't put this in the fact at all)."},
    {"id": "oc-history-twice", "after": "5.H", "difficulty": 3, "npc": "maya", "title": "A few bets too many",
     "text": md("""
        The report by country has 14 bets more than `fct_bets`. All 14 were placed at exactly the moment when their player's country changed. The join is:

        ```sql
        join {{ ref('dim_players_history') }} p
          on p.player_id = f.player_id
         and f.placed_at between p.valid_from and p.valid_to
        ```

        What's wrong?
     """),
     "options": ["The snapshot saved some players twice on the day when they moved. Delete the second version",
                 "BETWEEN includes both ends, so two versions fit at that moment. Use >= and <",
                 "The join needs `is_current`, so that only the country of today is used for all bets",
                 "It should be a left join, because a join can't find a bet without a country"],
     "answer": 1,
     "explain": "Let every period include its start and leave out its end. Then the periods of a player fit together without a gap and without an overlap."},
    # ------------------------------------------------------------------ Level 6 ideas
    {"id": "oc-localhost-container", "after": "6.3", "difficulty": 1, "npc": "sam", "title": "Works on my laptop, not in Airflow",
     "text": md("""
        The load script works when you run it by hand. In Airflow, it fails with *connection refused*:

        ```python
        conn = psycopg.connect(host="localhost", port=5432, ...)
        ```

        Why?
     """),
     "options": ["Airflow blocks all databases until you allow them in its settings",
                 "Inside the container, `localhost` is the container itself",
                 "The port must be 8080",
                 "psycopg doesn't work in Docker, so you need another library there"],
     "answer": 1,
     "explain": "Configuration from the environment (POSTGRES_HOST) lets the same code run on a laptop and in a container."},
    {"id": "oc-disk-full", "after": "6.L", "difficulty": 2, "npc": "sam", "title": "The disk is full, right now",
     "text": md("""
        The server with the partner files takes no new ones: `No space left on device`. You find this:

        ```
        $ df -h /data
        Filesystem      Size  Used Avail Use% Mounted on
        /dev/sdb1       200G  200G     0 100% /data
        $ du -ah /data | sort -h | tail -2
        171G    /data/feed/debug.log
        200G    /data
        $ ps aux | grep debug
        feed       812  3.1  0.2  51240 17120 ?     Ss   Nov30  98:12 /opt/feed/receiver --debug
        ```

        `receiver` is the program that takes the files of the partner. What do you do?
     """),
     "options": ["Remove the log with `rm /data/feed/debug.log`, and go back to work: 171 GB last for months",
                 "Start the receiver without `--debug`, remove the log, and check the space with `df`",
                 "Remove the oldest partner files, because nobody needs them after they've been loaded",
                 "`kill 812`, so that the program stops, and the disk can't get any fuller"],
     "answer": 1,
     "explain": "With `rm` alone, the program holds the file open: the space doesn't come back. With `kill` alone, no partner files arrive anymore. And as long as `--debug` is there, the disk is full again in some weeks."},
    {"id": "oc-catchup", "after": "6.1", "difficulty": 2, "npc": "maya", "title": "8,000 old runs",
     "text": md("""
        In December, someone switched on this new DAG:

        ```python
        with DAG(
            dag_id="hourly_report",
            schedule="@hourly",
            start_date=datetime(2026, 1, 1),
            catchup=True,
        ) as dag:
        ```

        Now Airflow works through more than 8,000 old runs, and the warehouse is busy for days. What's the fix?
     """),
     "options": ["More workers, so that the 8,000 runs are done before the next morning",
                 "`catchup=False`: with `True`, Airflow makes a run for every hour since `start_date`",
                 "A new `start_date` each time you deploy, so that nothing is in the past",
                 "`retries=0`, so that each of the runs is only tried one single time"],
     "answer": 1,
     "explain": "With `catchup=False`, only the latest hour runs. In Airflow 2, `True` was even the default, so old DAGs still surprise people. When you really need history, start a backfill on purpose."},
    {"id": "oc-retry-bug", "after": "6.4", "difficulty": 2, "npc": "lena", "title": "Ten retries, ten failures",
     "text": md("""
        A task fails with `KeyError: 'ggr'` on every attempt. Someone set `retries=10` "to be safe". Now each run takes an hour to fail.

        What's wrong with this approach?
     """),
     "options": ["Ten isn't enough: some errors need a whole night until they're gone",
                 "A bug fails each time, so the retries only delay the alert",
                 "A KeyError is temporary, so one retry after an hour would be better",
                 "The retries belong in the SQL, because that's where the error comes from"],
     "answer": 1,
     "explain": "Retries are for blinks. A bug needs an alert as soon as possible, and a fix."},
    {"id": "oc-freshness-quiet", "after": "7.2", "difficulty": 2, "npc": "lena", "title": "Freshness errors every night",
     "text": md("""
        The freshness check on `raw.bets` uses `loaded_at_field: _loaded_at` and errors after 2 hours. Every night between 02:00 and 06:00 it goes red, but the pipeline runs fine every hour.

        Why, and what's the fix?
     """),
     "options": ["The pipeline is broken at night, and nobody looks at it. Start it again at 06:00",
                 "At night, there are no new rows. Check the load log instead",
                 "The limit is too short for a quiet night. Set `error_after` to 12 hours",
                 "The check disturbs the load. Turn it off between 02:00 and 06:00"],
     "answer": 1,
     "explain": "Measure the pipeline's heartbeat, not the business activity. A longer limit would also hide a real stop."},
    {"id": "oc-warn-blocks", "after": "7.4", "difficulty": 2, "npc": "daniel", "title": "A jackpot broke the dashboards",
     "text": md("""
        A test `payout <= 20 * stake` on `stg_bets` has the default severity. Last night a player won a real 50× jackpot. This morning every dashboard shows yesterday's data, and the CEO is asking why.

        What went wrong?
     """),
     "options": ["The jackpot was a mistake of the app, so the test was right to stop it",
                 "The rule was only unusual, but it stopped the build. It should warn",
                 "dbt has a bug: one bad row must never stop more than one single model",
                 "The test is wrong. Nobody should write tests for the size of a payout"],
     "answer": 1,
     "explain": "Error is for the impossible. For the unusual, warn (and store the failures so someone looks today)."},
    {"id": "oc-shared-login", "after": "8.2", "difficulty": 2, "npc": "daniel", "title": "One login for everybody",
     "text": md("""
        Someone deleted 3,000 rows from `transactions` last night. The database log says the user was `playline`. The app uses this login, and so do Sam, two analysts and a dashboard tool.

        What was the real mistake?
     """),
     "options": ["The password was too short",
                 "Everybody shares one login with all the rights",
                 "The table had no index",
                 "The log was switched on, and it shows the name of the user to everyone"],
     "answer": 1,
     "explain": "Give each person their own login, and each program too. Put the people in roles that can only do what they need. Then an analyst can't delete rows, and the log has a real name."},
    {"id": "oc-back-again", "after": "8.F", "difficulty": 2, "npc": "daniel", "title": "A letter to somebody who had left",
     "text": md("""
        In March, a player wanted to be forgotten, and your script did it. The log says so, for all places. Today, they got a newsletter from us, and they're angry.

        The script still works. The list of forgotten players has their number. This is the diary of the last two weeks:

        | Day | What happened |
        |---|---|
        | 2 June | The newsletter program got a new version |
        | 9 June | The disk of the app's server was replaced, and Sam put a backup from February back |
        | 10 June | The night's load ran as usual |
        | 11 June | The newsletter went out |

        What do you check first?
     """),
     "options": ["If the new version of the newsletter program writes addresses in capital letters", "If the script has run with its whole list since 9 June",
                 "If the player has registered again with another address", "If the load of 10 June has copied a table twice"],
     "answer": 1,
     "explain": "A backup from February doesn't know what happened in March. It brought the player back, and the load copied them everywhere. Run the script with its list after every restore. The safest way is to let it run every night, right after the load."},
    {"id": "oc-who-gets-a-call", "after": "8.L", "difficulty": 2, "npc": "lena", "title": "Who gets a call?",
     "text": md("""
        Last night, the payment company sent all amounts in cents for the first time. The build was green, so nobody noticed. This is what dbt knows about our tables:

        ```
        stg_payments    reads raw.payments
        stg_players     reads raw.players
        fct_payments    reads stg_payments
        dim_players     reads stg_players
        mart_deposits   reads fct_payments and dim_players
        mart_signups    reads dim_players
        ```

        And these are the reports:

        | Report | Reads | Owner |
        |---|---|---|
        | Deposits per country | `mart_deposits` | Maya |
        | New players | `mart_signups` | Priya |
        | Limits and warnings | `fct_payments` | Daniel |

        Who has wrong numbers this morning?
     """),
     "options": ["Only Maya", "Maya and Daniel", "Maya and Priya", "All three"],
     "answer": 1,
     "explain": "Follow the amounts. `stg_payments` goes into `fct_payments`, which is Daniel's report, and from there into `mart_deposits`, which is Maya's. `mart_signups` only reads the players, so Priya's report is fine."},
    {"id": "oc-avg-margin", "after": "8.3", "difficulty": 2, "npc": "priya", "title": "The margin looks too good",
     "text": md("""
        The mart has one row per day and market, with `turnover` and `ggr`. The dashboard shows the margin of the month like this:

        ```sql
        SELECT avg(100 * ggr / turnover) AS margin FROM mart_daily_market
        ```

        It says 9%. Finance says 4.6%. What's wrong?
     """),
     "options": ["Finance forgot the small markets, and these have the highest margins of all of them",
                 "It averages the margins, so a tiny market counts as much as a huge one",
                 "`avg` leaves out the days with a negative margin, so the rest looks better",
                 "The mart needs one row for each bet, or the margin can't be right"],
     "answer": 1,
     "explain": "Never average ratios. Add up both parts first, and then divide."},
    {"id": "oc-late-monday", "after": "8.B", "difficulty": 3, "npc": "maya", "title": "Only the first of the month is wrong",
     "text": md("""
        The monthly report for Brazil never matches the local team's report. The difference is always small, and it always comes from bets around the first of the month. Over the whole year, both reports are almost the same.

        What do you tell Maya?
     """),
     "options": ["Some bets are counted twice, once in each of the two reports",
                 "The two reports end the month at different midnights",
                 "The players in Brazil bet so late that the night load misses them",
                 "The report needs a faster database, so that the last bets get in, too"],
     "answer": 1,
     "explain": "Three hours of bets move to the next month. Nothing is lost, but the two reports use different months."},
    {"id": "oc-inner-join", "after": "9.3", "difficulty": 2, "npc": "maya", "title": "The sum of the parts",
     "text": md("""
        Revenue per country adds up to €43,000. Revenue per category adds up to €38,400. Both come from the same orders:

        ```sql
        SELECT p.category, sum(i.quantity * i.price_eur) AS revenue
        FROM items i
        JOIN products p ON p.sku = i.sku
        GROUP BY p.category
        ```

        Where are the missing €4,600?
     """),
     "options": ["The exchange rate is only used in one of the queries, and forgotten in the other one",
                 "Some sold products aren't in `products`, and the `JOIN` drops them",
                 "`GROUP BY` leaves out categories that have only a few products",
                 "Some orders went to two countries, so they count twice in the first report"],
     "answer": 1,
     "explain": "Use a `LEFT JOIN` and `coalesce(p.category, 'unknown')`. Two totals that must be the same are one of the cheapest checks there is."},
    {"id": "oc-green-failure", "after": "9.4", "difficulty": 2, "npc": "jonas", "title": "Green, but empty",
     "text": md("""
        Last night, a file was broken. The log has the word `ERROR`, but the run in Airflow is green, and nobody got an alert:

        ```python
        try:
            load(file)
        except Exception as problem:
            print("ERROR:", problem)
        ```

        What's wrong?
     """),
     "options": ["Airflow was too slow, so it looked at the log before the word was there",
                 "The code catches the error and goes on, so the program ends with exit code 0",
                 "`print` only writes to the screen. Airflow needs the word in a file of its own",
                 "The message has no file name in it, so Airflow doesn't know what went wrong"],
     "answer": 1,
     "explain": "Airflow only looks at the exit code. Print the message and then stop with `sys.exit(1)`, or don't catch the error at all."},
    {"id": "oc-resent-line", "after": "9.3", "difficulty": 3, "npc": "sam", "title": "Shipped, and then paid again?",
     "text": md("""
        Order S100482 was shipped on Tuesday. Since Friday, it's `paid` again in your table. The shop says that nothing has changed. Your code keeps the last line of each order:

        ```python
        for line in all_lines:        # file by file, oldest file first
            order = json.loads(line)
            newest[order["order_id"]] = order
        ```

        What happened?
     """),
     "options": ["The customer paid a second time",
                 "An old line came again, and the code doesn't look at `changed_at`",
                 "The file of Tuesday was deleted, so the code can't find the line `shipped`",
                 "The order has two ids, and the second one hasn't been shipped to anyone yet"],
     "answer": 1,
     "explain": "Replace a version only if the new `changed_at` is later. The order in which data arrives is not the order in which it happened."},
    {"id": "oc-hundred", "after": "9.B", "difficulty": 3, "npc": "maya", "title": "The best Wednesday ever",
     "text": md("""
        Revenue on Tuesday: €2,900. On Wednesday: €301,000. The number of orders is normal, there are no duplicates, and the pipeline ended without an error.

        What do you look at first?
     """),
     "options": ["The time zone of Wednesday: maybe the day has more than 24 hours",
                 "One order from Wednesday: is the price in another unit now, like cents?",
                 "The list of countries: maybe a new market has started on that day",
                 "The log of the pipeline: maybe it ran a hundred times on that day"],
     "answer": 1,
     "explain": "Normal orders and about 100 times the money: that's a change of the unit. A check that compares each day with the days before would have stopped it."},
    {"id": "oc-always-green", "after": "10.3", "difficulty": 2, "npc": "jonas", "title": "The test that never fails",
     "text": md("""
        Priya broke the rule for test accounts on purpose. This test is still green:

        ```python
        def test_staff_orders_do_not_count(tmp_path):
            run(tmp_path, order(), staff_order)
            rows = table(tmp_path, "daily_sales.csv")
            rows[0]["orders"] == 1
        ```

        Why?
     """),
     "options": ["`tmp_path` is empty",
                 "The last line has no `assert`, so nobody looks at the answer",
                 "The name of the test is too long, so pytest doesn't run it at all",
                 "The rule for test accounts is also in another place, so it still works"],
     "answer": 1,
     "explain": "Python compares the two values and throws the answer away. That's why you look at each new test once while the code is broken."},
    {"id": "oc-only-on-mine", "after": "10.5", "difficulty": 2, "npc": "priya", "title": "Works on my computer",
     "text": md("""
        My tests are green here, but red on GitHub. The log says:

        ```
        FileNotFoundError: [Errno 2] No such file or directory: 'input/rates.csv'
        ```

        And my `.gitignore` looks like this:

        ```
        .venv/
        output/
        *.csv
        ```

        What's wrong?
     """),
     "options": ["GitHub is slower, so the test starts before the file is there",
                 "`*.csv` in the `.gitignore` also leaves out `rates.csv`, so the robot never gets it",
                 "Linux can't read CSV files that were saved on a computer with Windows",
                 "The path needs backslashes, because the file was made on Windows"],
     "answer": 1,
     "explain": "The robot only has what's in the commit. `git ls-files` shows you exactly that list."},
    {"id": "oc-python-31", "after": "10.5", "difficulty": 2, "npc": "sam", "title": "Python from the museum",
     "text": md("""
        The robot fails before the first test starts: `The version '3.1' … was not found`. The workflow says:

        ```yaml
        - uses: actions/setup-python@v7
          with:
            python-version: 3.10
        ```

        How do you repair it?
     """),
     "options": ["Use `python-version: \"3.10\"`, with quotes",
                 "Install Python 3.1 in a step of its own, right before this one",
                 "Delete the step",
                 "Write `3,10` with a comma, because YAML reads the point as the end"],
     "answer": 0,
     "explain": "Without quotes, YAML reads a number, and as a number, 3.10 is 3.1. Versions are texts."},
    {"id": "oc-skip-test", "after": "10.B", "difficulty": 3, "npc": "maya", "title": "The robot is in the way",
     "text": md("""
        On Friday, this pull request got a green check. On Monday, all discounts were gone from the report. The change was:

        ```diff
        + @pytest.mark.skip(reason="fails since today, look at it later")
          def test_a_voucher_makes_the_order_cheaper(tmp_path):
        ```

        and a few lines in `pipeline.py`. What went wrong?
     """),
     "options": ["The robot was broken on Friday, so it didn't run any of the tests",
                 "Somebody switched off the test that had found the bug, and the reviewer didn't ask why",
                 "The test only works with real vouchers, and there were none on Friday",
                 "The check was from an older version, and nobody had started it again"],
     "answer": 1,
     "explain": "A skipped test counts as green. The robot can't see that. This is what the second pair of eyes is for: when a test is changed or skipped, ask for the reason."},
    {"id": "oc-public-bucket", "after": "11.3", "difficulty": 2, "npc": "daniel", "title": "A link that opens for everybody",
     "text": md("""
        A partner needs one report from our bucket. To be quick, somebody added this to the bucket's policy:

        ```json
        {"Effect": "Allow", "Principal": "*",
         "Action": "s3:GetObject",
         "Resource": "arn:aws:s3:::playline-lake/*"}
        ```

        The partner is happy. Why isn't Daniel?
     """),
     "options": ["The report is too big for a partner, and each download costs us money",
                 "Everybody on the internet can now read every file in the bucket",
                 "The partner can now delete files",
                 "The lake gets slower for us, because the partner reads from it, too"],
     "answer": 1,
     "explain": "Take it out first, and then look in the log who has read what. To share one file, use a **presigned URL**: a link to one object that stops working after an hour."},
    {"id": "oc-lake-gb", "after": "11.4", "difficulty": 2, "npc": "maya", "title": "The $3,000 question",
     "text": md("""
        One query costs $30, and it ran 100 times yesterday:

        ```sql
        SELECT * FROM events
        WHERE CAST(event_time AS DATE) = '2027-03-01'
        LIMIT 100
        ```

        The table is partitioned by `day`. What do you change first?
     """),
     "options": ["The limit: with `LIMIT 10` in place of `LIMIT 100`, it costs ten times less",
                 "The filter: `WHERE day = '2027-03-01'`, and only the columns that are needed",
                 "The table: with an index on `event_time`, it finds the right rows at once",
                 "The time: if it only runs at night, the same query costs half as much"],
     "answer": 1,
     "explain": "The filter is right, but it's on the wrong column. `event_time` is **inside** the files, so the engine has to open all of them. `day` is in their path."},
    {"id": "oc-tf-target", "after": "11.T", "difficulty": 3, "npc": "sam", "title": "The plan has 14 lines more than my change",
     "text": md("""
        I only wanted to give the lake one more bucket. Now `terraform plan` says:

        ```text
        Plan: 1 to add, 14 to change, 3 to destroy.
        ```

        I haven't touched anything else, I swear. It's 17:40, and the partner waits for the bucket. What do I do?
     """),
     "options": ["Run `apply`: Terraform knows better than you what has to be changed",
                 "Don't run it. Find out first where the 17 other changes come from",
                 "Delete the state, so that the plan only has your bucket in it",
                 "Run `apply` three times, until the numbers get smaller"],
     "answer": 1,
     "explain": "Your change is only one of 18. The others are the difference between the files and the reality, and `apply` would \"repair\" all of it at once. Get the newest `main`, ask who has changed what, and make the bucket by itself."},
    {"id": "oc-driver-oom", "after": "11.5", "difficulty": 2, "npc": "sam", "title": "100 workers, one full memory",
     "text": md("""
        My Spark job dies after 20 minutes with `java.lang.OutOfMemoryError` on the **driver**. The workers are fine. The last lines are:

        ```python
        rows = events.where("event_type = 'bet'").collect()
        total = sum(r["amount"] for r in rows)
        ```
     """),
     "options": ["Add 100 more workers",
                 "Let Spark calculate the sum, and don't `collect()` the rows",
                 "Read the events a second time, because Spark has lost some of them",
                 "Save the events as CSV and not as Parquet, because that needs less memory"],
     "answer": 1,
     "explain": "The workers can add up billions of rows, and send back one number each. Only `collect()` a result that's small."},
    {"id": "oc-null-key", "after": "11.6", "difficulty": 3, "npc": "sam", "title": "99 percent done, for an hour",
     "text": md("""
        The job joins `bets` with `affiliates` on `affiliate_id`. 199 of 200 tasks take 15 seconds, and the last one takes an hour. In the Spark UI, its **Shuffle Read** is 60 GB. The others have 200 MB.

        What do you look at first?
     """),
     "options": ["How many workers we can add",
                 "Which `affiliate_id` has the most rows",
                 "Which version of Spark we have, because the old ones are a lot slower",
                 "How fast the network is, because 60 GB have to go through it"],
     "answer": 1,
     "explain": "Count the rows per key. If most bets came without an affiliate, take them out before the join, and add them again afterwards."},
    {"id": "oc-overwrite-self", "after": "11.B", "difficulty": 3, "npc": "sam", "title": "Compact it in place?",
     "text": md("""
        I want to save space. So my compaction reads `events_live/` and writes the big files back to the **same** folder, with `mode("overwrite")`. What do you think?
     """),
     "options": ["Good idea: then there's no second copy, and nobody can read the old files",
                 "Don't: `overwrite` empties the folder first. If the job stops in the middle, the events are gone",
                 "It works, but only if all files are CSV, because Parquet can't be overwritten",
                 "It works, but only at night, because nobody may write at the same time"],
     "answer": 1,
     "explain": "Write to a new place, compare the counts, and only then delete the old files. Spark even refuses to overwrite a path that it's reading from. Table formats like **Iceberg** and **Delta Lake** solve this for you."},
    {"id": "oc-round-number", "after": "12.2", "difficulty": 1, "npc": "maya", "title": "Exactly 500 invoices, every month",
     "text": md("""
        A script gets our invoices from the API of a partner:

        ```python
        r = requests.get(URL, params={"limit": 500}, timeout=10)
        r.raise_for_status()
        save(r.json()["invoices"])
        ```

        It never fails. In March we had 500 invoices, in April 500, and in May 500. What do you tell me?
     """),
     "options": ["\"Business is very stable. 500 invoices in a month is a good number\"",
                 "\"The timeout is too short, so the rest doesn't arrive in time\"",
                 "\"The script only reads the first page, so invoices are missing\"",
                 "\"The partner has made a mistake, and sends the same file each month\""],
     "answer": 2,
     "explain": "Three times a round number that's also the limit: that's no accident. Go through all pages, load March to May again, and add a check that compares your count with the partner's."},
    {"id": "oc-retry-storm", "after": "12.3", "difficulty": 2, "npc": "sam", "title": "The more we ask, the worse it gets",
     "text": md("""
        The payment service had a problem for one minute. Now it's been down for an hour. This is in 300 of our programs:

        ```python
        while True:
            try:
                return requests.get(URL, timeout=2).json()
            except Exception:
                pass
        ```

        What keeps the service down?
     """),
     "options": ["300 programs ask again at once, without a pause, so it never gets back on its feet",
                 "The timeout of 2 seconds is too long, so the programs wait for each other",
                 "`requests` opens a new connection each time, and only 300 are allowed",
                 "The answer is in JSON, and that's too slow for so many programs"],
     "answer": 0,
     "explain": "This is a **retry storm**. Wait longer after each try, add a random part, and give up at some point. And `except Exception: pass` hides every other mistake, too."},
    {"id": "oc-hot-partition", "after": "12.4", "difficulty": 3, "npc": "sam", "title": "Eleven consumers are bored",
     "text": md("""
        Our topic `bets` has 12 partitions, and 12 consumers read it. The lag of one partition is 800,000. The other eleven have 0. The producer does this:

        ```python
        producer.produce("bets", key=bet["country"], value=...)
        ```

        70 percent of our players are from one country. What do you change?
     """),
     "options": ["The number of consumers: with 12 more, two of them read each partition",
                 "The slow consumer: after a restart, it's as fast as the others again",
                 "The full partition: delete it, and Kafka gives its bets to the others",
                 "The key: with `player_id`, the bets spread over all partitions"],
     "answer": 3,
     "explain": "Same key, same partition. So one big country fills one partition: a **hot partition**. It's the same idea as the skew in Spark. More consumers don't help, because one partition has only one reader."},
    {"id": "oc-commit-first", "after": "12.5", "difficulty": 2, "npc": "jonas", "title": "Three bets are gone",
     "text": md("""
        After each restart of this consumer, two or three bets are missing in the table. In Kafka, they're all there.

        ```python
        for m in consumer.consume(100, 1.0):
            consumer.commit(m)
            bet = json.loads(m.value())
            save_to_database(bet)
        ```

        Why?
     """),
     "options": ["100 messages are too many, so the last ones don't fit into the memory",
                 "The bookmark moves **before** the bet is saved. A restart between the two lines loses it",
                 "`json.loads` is too slow, so some bets are still waiting at the restart",
                 "Kafka deletes the messages of a consumer when this consumer starts again"],
     "answer": 1,
     "explain": "Save first, commit afterwards, and make the saving safe to repeat. To get the lost bets back, reset the offsets and read again: they're still in the topic."},
    {"id": "oc-arrival-time", "after": "12.6", "difficulty": 2, "npc": "daniel", "title": "A wave of bets at 21:10",
     "text": md("""
        On my page, the bets per minute go up like a rocket at 21:10. But at 21:10, nothing happened in the match! Sam says that a mobile network was down from 20:50 to 21:10. The query is:

        ```sql
        SELECT date_trunc('minute', saved_at) AS minute, count(*)
        FROM live.bets
        GROUP BY 1
        ```
     """),
     "options": ["Somebody is attacking us, and has waited for the moment when the network came back",
                 "The clock of the database was wrong while the network was down",
                 "It counts by the time when the bets arrived, not when they were placed",
                 "The network sent the bets twice, because it wasn't sure that they had arrived"],
     "answer": 2,
     "explain": "`saved_at` is processing time, `placed_at` is event time. For \"When did people bet?\" you need the second one. The first one is useful, too: it shows you how late your data is."},
    {"id": "oc-dead-circle", "after": "12.B", "difficulty": 3, "npc": "sam", "title": "14 dead letters, 40,000 messages",
     "text": md("""
        I've written a small job that empties our dead letter queue. Every minute, it sends everything from `bets.dead` back to `bets`. Yesterday there were 14 dead letters. Since then, 40,000 messages went through both topics, and there are still 14. What's going on?
     """),
     "options": ["They're still broken, so the consumer puts them aside again, every minute",
                 "Kafka keeps a copy of every message, so the old ones come back by themselves",
                 "One minute is too short, so each message is sent before it has arrived",
                 "The topic needs more partitions, so that the 14 get out of the way"],
     "answer": 0,
     "explain": "A message that can't be repaired must not go back. Repair it first, and check it with the same rules as the consumer. For the rest, count the tries in a header, and call a person after the third one."},
    {"id": "oc-backfill-all", "after": "2.B", "difficulty": 3, "npc": "maya", "title": "A one-row fix, a three-hour job",
     "text": md("""
        Sam fixed 12 bets from last March. The team re-runs the full lake rebuild, which takes three hours and rewrites five years of files. During the rebuild, the dashboard shows half-empty months.

        What's the better approach?
     """),
     "options": ["Do the whole rebuild at night, and tell everybody not to look before 8 o'clock",
                 "Only rebuild last March in a temporary folder, and swap it in at the end",
                 "Add the 12 corrected bets to the lake, because that only takes a second",
                 "Change the dashboard, so that it doesn't show months that are half empty"],
     "answer": 1,
     "explain": "Rebuild only what changed, and make the swap atomic (write to a temporary place first) so readers never see half-written data."},
]
