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
     "options": ["Approve it, the repo is private", "Ask them to read the password from `.env` (ignored by Git), and change the password because it was pushed",
                 "Ask them to make the password longer", "Delete the commit and say nothing"],
     "answer": 1,
     "explain": "Once a secret is pushed, assume it's leaked: Git keeps history, and private repos get cloned and shared. Move it to an ignored file or a secret manager, and rotate the password."},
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
     "options": ["LEFT JOIN creates duplicate bets", "COUNT(*) counts the empty rows the LEFT JOIN makes for players without bets. Use COUNT(b.bet_id)",
                 "GROUP BY is missing a column", "Brazil's players have hidden bets"],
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
     "options": ["`type` should be in quotes", "Every deposit is repeated once per bet of that player: fan-out. Bets aren't needed here at all",
                 "SUM can't add numeric values", "The WHERE clause runs after the SUM"],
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
     "options": ["COUNT ignores zeros", "The WHERE on `b.status` removes the rows where b is NULL, so the LEFT JOIN acts like an INNER JOIN. Move the filter into the ON clause",
                 "GROUP BY needs p.username too", "LEFT JOIN doesn't work with COUNT"],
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
     "options": ["Postgres got slower", "`now()` moves every day, so the window slides over fixed data. Anchor it to the data or pass an as-of date",
                 "The interval syntax is wrong", "The test database was full"],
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
     "options": ["Round the total at the end", "Store money as numeric(12,2) (or integer cents), never float",
                 "Use SUM(DISTINCT amount)", "Run the query twice"],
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
     "options": ["PARTITION BY is wrong", "RANK gives ties the same rank (1, 2, 3, 3). Use ROW_NUMBER with a tie-breaker, like `ORDER BY turnover DESC, player_id`",
                 "The subquery needs a LIMIT 3", "turnover should be rounded first"],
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
     "options": ["Faker ignores seeds", "The order of a Python set of strings can change between runs, so `list(countries)` isn't stable. Use a list, or `sorted(countries)`",
                 "random.choice is always random", "The seed must be set after the loop"],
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
     "options": ["Delete the rows with DELETE instead", "`TRUNCATE players RESTART IDENTITY CASCADE`, or set the ids yourself in the script",
                 "Subtract 5000 in every query", "Drop the database each time"],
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
     "options": ["The file is too big", "A value contains a comma and wasn't quoted. Use a real CSV writer, which quotes `\"Kowalski, Anna\"`",
                 "Ireland isn't a valid country", "The timestamp has a time zone"],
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
     "options": ["Parquet loses rows", "`.astimezone()` with no argument converts to the laptop's local time, so bets late on 31 October UTC land in November. Use UTC",
                 "strftime can't format months", "The database rounds timestamps"],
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
     "options": ["Parquet compresses badly on retries", "`write_to_dataset` gives new files random names, so a re-run adds files next to the old ones. Delete or overwrite the partition first",
                 "partition_cols duplicates rows", "The table was read twice"],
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
     "options": ["Add an index", "Filter on the partition column too: `AND placed_month = '2026-10'`. Folders can only be skipped by their own key",
                 "Use CSV instead", "Sort the files by stake"],
     "answer": 1,
     "explain": "Partition pruning works on the partition key. Filters on other columns can still skip row groups using min/max statistics, but not whole folders."},
    {"id": "oc-tiny-files", "after": "2.3", "difficulty": 3, "npc": "lena", "title": "The lake got slow",
     "text": md("""
        A nightly job writes a new Parquet file every minute, partitioned by `placed_date`. After a year, a simple count takes minutes, though the data is only 2 GB.

        What's the most likely cause, and the fix?
     """),
     "options": ["Parquet is slow for counts", "Half a million tiny files: opening files costs more than reading data. Compact each day into a few bigger files",
                 "The disk is full", "The partition key should be bet_id"],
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
     "options": ["The player broke the limit", "The pipeline read `bet_cents` as euros. 150 cents is €1.50. Convert minor units",
                 "JSON can't store decimals", "Version 2 is broken"],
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
     "options": ["DISTINCT ON doesn't exist", "It deduplicates on the wrong key. Real rounds are different rows; only the same `round_id` is a duplicate",
                 "It should be DISTINCT ON (*)", "It needs ORDER BY player_id"],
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
     "options": ["It fails loudly, which is good", "It treats version 3 as version 2 and crashes on a missing key, or worse, reads a wrong field if one happens to exist. Handle 3 explicitly and fail on unknown versions",
                 "It reads stake_eur automatically", "It skips the record"],
     "answer": 1,
     "explain": "An `else` branch is a guess about the future. Match every known version explicitly, and raise an error (or quarantine the record) for anything else."},
    {"id": "oc-backfill-all", "after": "2.B", "difficulty": 3, "npc": "maya", "title": "A one-row fix, a three-hour job",
     "text": md("""
        Sam fixed 12 bets from last March. The team re-runs the full lake rebuild, which takes three hours and rewrites five years of files. During the rebuild, the dashboard shows half-empty months.

        What's the better approach?
     """),
     "options": ["Run the rebuild at night and hope", "Backfill only placed_month=last March: rewrite that partition into a temporary folder, then swap it in",
                 "Append the 12 fixed bets to the lake", "Fix the dashboard instead"],
     "answer": 1,
     "explain": "Rebuild only what changed, and make the swap atomic (write to a temporary place first) so readers never see half-written data."},
]
