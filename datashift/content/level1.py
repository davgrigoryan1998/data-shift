from ..checks import level1 as checks
from ._md import md

OLD_QUERY = """```sql
-- Revenue report from the old freelancer.
-- Maya says it shows much more money than our bank account.
SELECT p.country,
       SUM(b.stake) AS ggr,
       COUNT(*)     AS bet_count
FROM players p
JOIN bets b         ON b.player_id = p.player_id
JOIN transactions t ON t.player_id = p.player_id
WHERE b.placed_at > now() - interval '30 days'
GROUP BY p.country
ORDER BY ggr DESC;
```"""

LEVEL = {
    "id": 1,
    "name": "The First Database",
    "topic": "Source systems, Postgres and SQL",
    "book": "Fundamentals of Data Engineering, Ch. 1, 2 and 5",
    "stage": "Playline grows: 25 people · 5,000 players",
    "blurb": "Every number at Playline starts in the app's database. Build your own copy of it with realistic data, learn how apps store data, and fix your first broken report.",
    "missions": [
        # ------------------------------------------------------------------ 1.1
        {
            "id": "1.1",
            "type": "lore",
            "title": "The data lifecycle in practice",
            "skill": "Foundations",
            "xp": 40,
            "coffee": 2,
            "story": [
                ("system", "Tuesday, 09:30 · #data-team"),
                ("lena", "Good morning! Before we build anything, a quick lesson. Our data will travel a long way: from the app, to storage, to reports."),
                ("lena", "At every step, there are questions you should ask. If you don't ask them early, you'll find the answers at 3 am when something breaks. Trust me 😅"),
            ],
            "body": md("""
                ## The five stages, and what to ask at each one

                **Generation.** Data is created in a *source system*: an app's database, an event stream, an API, or a spreadsheet someone emails every Monday. You usually don't own it.
                - Who owns this system? Will they tell me before they change it?
                - How often is new data created? Can I read it without slowing down the app?
                - How does the schema change over time?

                **Storage.** Data is stored at every step, not only at the end. Storage choices decide speed, cost, and what you can do later.
                - How fast must it be written and read? How big will it be in a year?
                - Will people read it row by row, or scan large parts of it?

                **Ingestion.** Moving data from the source into your platform. This is where pipelines break most often.
                - Batch (every hour, every night) or streaming (all the time)?
                - Does the source *push* data to me, or do I *pull* it?
                - What happens if the same batch arrives twice?

                **Transformation.** Turning raw records into something useful: fixing types, removing duplicates, joining tables, and adding business logic ("what counts as revenue?").
                - What does the business actually mean by this number?
                - Where should this logic live, so everyone gets the same answer?

                **Serving.** Getting value from the data: dashboards and analytics, machine learning, and **reverse ETL**, which sends processed data back into everyday tools such as a CRM.

                ## The undercurrents

                - **Security**: give people only the access they need, keep passwords out of code, protect personal data.
                - **Data management**: know what data you have: owners, definitions, quality, history (lineage), privacy.
                - **DataOps**: monitoring, alerts and incident response for data, so you find problems before Finance does.
                - **Data architecture**: designing the whole system around trade-offs: cost, speed, flexibility.
                - **Orchestration**: running jobs in the right order, on a schedule, with retries.
                - **Software engineering**: tests, version control, code review, clean code. A pipeline is software.
            """),
            "quiz": [
                {"id": "q1", "q": "At midnight, the app team renames a column in the bets table, and your nightly pipeline breaks. Which stage's questions should you have asked earlier?",
                 "options": ["Serving: who reads the dashboard?", "Generation: who owns the source, and how will they tell us about schema changes?", "Transformation: what's the business logic?", "Storage: how much data is there?"],
                 "answer": 1,
                 "explain": "The change happened in the source system. Knowing who owns it, and agreeing how they announce changes, is a generation-stage question. Later you'll formalize this with data contracts.",
                 "nudge": "Where did the change happen?"},
                {"id": "q2", "q": "A model predicts which players may stop playing, and every morning the scores are sent back into the CRM so the support team can contact them. Which stage is that?",
                 "options": ["Ingestion", "Transformation", "Serving (reverse ETL)", "Generation"],
                 "answer": 2,
                 "explain": "Sending processed data back into an everyday business tool is reverse ETL, a form of serving.",
                 "nudge": "The data has already been processed. Now someone is using it."},
                {"id": "q3", "q": "Analysts run heavy reports directly on the app's production database, and placing a bet becomes slow for players. What's the best fix?",
                 "options": ["Buy a bigger database server", "Ingest a copy of the data into separate analytics storage and run reports there", "Only run reports at night and hope", "Add an index for every analyst query"],
                 "answer": 1,
                 "explain": "The production database is built for the app. Analytics belongs on a copy. This is why ingestion exists at all.",
                 "nudge": "Who is the production database really for?"},
                {"id": "q4", "q": "The load job must start only after the extract job finishes, run every night at 03:00, and retry three times if it fails. Which undercurrent is that?",
                 "options": ["Orchestration", "Data management", "Security", "Data architecture"],
                 "answer": 0,
                 "explain": "Order, schedules and retries are what orchestration handles. In Level 6 you'll do it with Airflow.",
                 "nudge": "It's about running jobs in the right order and at the right time."},
                {"id": "q5", "q": "Finance and Marketing report different revenue for the same month. Marketing includes cancelled bets. Which undercurrent failed?",
                 "options": ["DataOps", "Security", "Data management: nobody defined what revenue means", "Orchestration"],
                 "answer": 2,
                 "explain": "Shared definitions, owners and documentation are data management. The fix is one agreed definition in one place, which is a big reason tools like dbt exist.",
                 "nudge": "The data was fine. The meaning wasn't."},
            ],
            "hints": [],
            "codex": {"title": "Stages and undercurrents", "text": md("""
                **Generation**: who owns the source, how does it change? **Storage**: speed, size, how it's read. **Ingestion**: batch or stream, push or pull, what if it runs twice? **Transformation**: one shared definition of the truth. **Serving**: analytics, ML, reverse ETL.

                Undercurrents: security · data management · DataOps · architecture · orchestration · software engineering.
            """)},
            "debrief": [("lena", "Great. Now let's build our own source system, so we can practice without touching production.")],
        },
        # ------------------------------------------------------------------ 1.2
        {
            "id": "1.2",
            "type": "field",
            "title": "Set up the database",
            "skill": "Tools",
            "xp": 60,
            "coffee": 3,
            "story": [
                ("sam", "Hey, I'm Sam, I built the betting app's backend. Lena says you want to practice on a database. Please, please don't practice on mine 🙏"),
                ("lena", "Ha, don't worry Sam. We'll run our own Postgres in a Docker container. If we break it, we delete it and start again in seconds."),
                ("sam", "One more thing: the database password never goes into Git. Once a password is pushed, it's leaked, even if you delete it later."),
            ],
            "body": md("""
                You're building a **source system**: the kind of database an app writes to. At a real company you'd read from the app's database. Here you have your own, so you can learn safely.

                Work in **VS Code** and your **terminal**. When the database is running, connect to it from **DBeaver** with the same settings from your `.env` file.

                **Plan B (PostgreSQL installed on Windows, no Docker):** skip the compose file and `docker compose`. In DBeaver, connect as `postgres` with the password from the installer, then run `CREATE DATABASE playline;`. Put the same user, password and `POSTGRES_DB=playline` in `.env`.
            """),
            "objectives": [
                "Create `docker-compose.yml` in the project folder. It runs the `postgres:16` image, publishes port 5432, reads settings from `.env` (`env_file: .env`) and saves data in a **named volume** mounted at `/var/lib/postgresql/data`. *(Plan B: skip this.)*",
                "Create `.env` in the project folder with `POSTGRES_USER`, `POSTGRES_PASSWORD` and `POSTGRES_DB`. Add `POSTGRES_PORT` too if port 5432 is already in use. Choose a real password.",
                "Check that Git ignores `.env`. This project's `.gitignore` already lists it. Run `git status`: `.env` must **not** appear.",
                "Start the database with `docker compose up -d` and watch the logs with `docker compose logs -f`. *(Plan B: the Windows service is already running.)*",
                "Connect in **DBeaver**: New connection → PostgreSQL → host `localhost`, plus your port, database, user and password.",
                "In `notes/1.2-database.md`, write 2–3 sentences: why run Postgres in a container instead of installing it on Windows? What would you lose without the volume? *(Plan B: what would a container give you that your Windows install doesn't?)*",
            ],
            "check": checks.setup_database,
            "hints": [
                {"cost": 1, "text": "`port is already allocated`: another Postgres is already running on your computer. Publish `\"5433:5432\"` instead, and add `POSTGRES_PORT=5433` to `.env` so the checks and DBeaver use the right port."},
                {"cost": 1, "text": "`connection refused` right after `up -d`: Postgres needs a few seconds to start. `docker compose logs` should end with *database system is ready to accept connections*."},
                {"cost": 2, "text": "A basic compose file:\n\n```yaml\nservices:\n  db:\n    image: postgres:16\n    env_file: .env\n    ports:\n      - \"5432:5432\"\n    volumes:\n      - db-data:/var/lib/postgresql/data\n\nvolumes:\n  db-data:\n```"},
            ],
            "codex": {"title": "Containers and secrets", "text": md("""
                A **container** packages software with everything it needs. Delete it, start it again, and it's exactly the same. A **volume** keeps the data outside the container, so the data survives when the container is replaced.

                **Secrets** (passwords, keys) live in environment variables or in files that Git ignores, never in code. A pushed secret is a leaked secret, because Git remembers everything.
            """)},
            "debrief": [("sam", "Nice, a clean setup and no password in Git. You're already better than our last freelancer 😄")],
        },
        # ------------------------------------------------------------------ 1.3
        {
            "id": "1.3",
            "type": "field",
            "title": "The first players",
            "skill": "Tools",
            "xp": 70,
            "coffee": 3,
            "story": [
                ("lena", "Our database is empty. We can't copy real players, because that's personal data and it's protected by law. So we'll generate fake players that look real."),
                ("lena", "Write a Python script for it. Make the data realistic. If the fake data is too perfect, it will hide the bugs that real data finds."),
            ],
            "body": md("""
                Write a Python **generator** that creates fake players with the `faker` library and loads them into your database. Everything you build later will use this data.

                In your terminal (with the project's virtual environment active), install the libraries: `python -m pip install faker "psycopg[binary]" python-dotenv`

                **The `players` table**

                | column | type | rule |
                |---|---|---|
                | player_id | integer | primary key |
                | username | text | unique, enforced by a constraint |
                | email | text | unique, enforced by a constraint |
                | country | text | not null. One of: Malta, Estonia, Finland, Ireland, Germany, Sweden, Spain, Brazil |
                | signup_channel | text | not null. At least 3 channels, e.g. organic, affiliate, social_ads, referral |
                | registered_at | timestamptz | spread over at least one year, never in the future |
                | updated_at | timestamptz | never before registered_at |
            """),
            "objectives": [
                "Write `generator/generate.py`. It connects with the values from `.env` (use `python-dotenv` or `os.environ`). **Never type the password into the code.**",
                "Create the `players` table with the columns and constraints above, and insert at least **1,000** players.",
                "Make countries **uneven**: some markets are much bigger than others. Real data is never evenly spread.",
                "Running the script twice must not crash or create duplicates. Choose a strategy (drop and recreate the table, or `TRUNCATE`) and explain why in a code comment.",
                "Look at the result in DBeaver: `SELECT country, count(*) FROM players GROUP BY 1 ORDER BY 2 DESC;`",
            ],
            "check": checks.first_players,
            "hints": [
                {"cost": 1, "text": "Faker repeats usernames and emails when you create thousands of them, and your UNIQUE constraint will stop the insert. Use `fake.unique.user_name()` and `fake.unique.email()`, or add the id: `f\"{name}{player_id}\"`."},
                {"cost": 1, "text": "Uneven countries: `random.choices(COUNTRIES, weights=[30, 18, 14, 12, 10, 8, 5, 3], k=n)`."},
                {"cost": 2, "text": "Connecting without writing the password in code:\n\n```python\nimport os, psycopg\nfrom dotenv import load_dotenv\n\nload_dotenv()\nconn = psycopg.connect(\n    host=\"localhost\", port=os.getenv(\"POSTGRES_PORT\", \"5432\"),\n    dbname=os.environ[\"POSTGRES_DB\"], user=os.environ[\"POSTGRES_USER\"],\n    password=os.environ[\"POSTGRES_PASSWORD\"],\n)\n```\n\nInsert many rows with `cur.executemany(...)` inside one transaction, not one commit per row."},
            ],
            "codex": {"title": "Source systems and test data", "text": md("""
                A **source system** is where data is created, usually an application's database (OLTP). It's designed for the app, not for analytics.

                Good **test data** is realistic: uneven distributions, unique keys, valid relationships, believable timestamps. Perfectly even random data hides the bugs that real data will find.
            """)},
            "debrief": [("lena", "These look like real players, and the markets look uneven, just like ours. Next: what do players actually *do* in our app?")],
        },
        # ------------------------------------------------------------------ 1.4
        {
            "id": "1.4",
            "type": "lore",
            "title": "How apps store data",
            "skill": "Foundations",
            "xp": 40,
            "coffee": 2,
            "story": [
                ("sam", "Quick question for you: what happens in my database when a player places a bet?"),
                ("sam", "The bet starts as *open*. Hours later the match ends, and the same row changes to *won* or *lost*. The data changes under your feet. You need to understand this before you copy anything from my database."),
            ],
            "body": md("""
                ## OLTP and OLAP

                **OLTP** (online transaction processing) databases run the business. They read and write **a few rows at a time**, very fast, for many users at once. The betting app's database is OLTP: "save bet 81122", "mark bet 81122 as won".

                **OLAP** (online analytical processing) systems answer questions. They scan **millions of rows** and aggregate them: "revenue per country per month for three years". You'll build one later, in the warehouse.

                Running OLAP-style queries on an OLTP database works at first. Then it slows down the app for everyone. That's why we copy data out.

                ## ACID

                OLTP databases guarantee **atomicity** (all or nothing), **consistency** (rules such as foreign keys always hold), **isolation** (transactions running at the same time don't see each other's unfinished work) and **durability** (once committed, it's saved). Your constraints are part of that consistency.

                ## How records change

                - **Update in place**: the row is overwritten. The bet's status changes from `open` to `won`, and the old value is gone.
                - **Insert-only (append)**: every change is a new row with a timestamp. You keep the full history, but readers must find the latest version of each record.

                Either way, a pipeline that copies *only what changed* needs a reliable way to find changes. The simplest is an **`updated_at`** column that the app sets on *every* change. If the app forgets it once, that change becomes invisible to you. Better tools read the database's own change log instead (**CDC**, change data capture). You'll meet CDC in Level 3.

                ## Schema changes

                Source schemas change: columns are added, renamed, or change type. The app team usually isn't thinking about you when they do it. Protect yourself with agreements (*data contracts*) and with checks that fail loudly instead of quietly loading bad data.
            """),
            "quiz": [
                {"id": "q1", "q": "Bets change status in place: open → won. Next week you want to copy only the bets that changed since your last copy. What must the source reliably have?",
                 "options": ["An index on bet_id", "An updated_at column set on every change (or access to its change log)", "A bigger disk", "A status column"],
                 "answer": 1,
                 "explain": "Without updated_at, or CDC from the database log, an update in place leaves no trace you can query. This is the base of incremental loading in Level 3.",
                 "nudge": "How would you know which rows changed?"},
                {"id": "q2", "q": "Which of these queries is OLAP-style?",
                 "options": ["Get player 4411 by id", "Mark bet 90210 as cancelled", "Total GGR per country per month for three years", "Insert one deposit"],
                 "answer": 2,
                 "explain": "Scanning and aggregating a lot of history is analytical work. The others touch one row each, which is OLTP.",
                 "nudge": "Which one reads millions of rows?"},
                {"id": "q3", "q": "Instead of updating the status in place, the app inserts a new row for every status change. What do you gain, and what does it cost?",
                 "options": ["You gain speed, and it costs nothing", "You gain the full history; readers must find the latest version of each bet", "You gain smaller tables, and lose all history", "Nothing changes"],
                 "answer": 1,
                 "explain": "Append-only keeps every version, which is great for audits and for rebuilding the past. But every query must pick the latest row per bet, often with ROW_NUMBER.",
                 "nudge": "More rows means more history."},
                {"id": "q4", "q": "The app team quietly changes `stake` from whole cents (integer) to euros (decimal). What's the most durable fix?",
                 "options": ["Divide by 100 in your query and move on", "Agree on a data contract with the app team, and add a schema or range check that fails your pipeline loudly", "Stop using the stake column", "Ask the analysts to remember it"],
                 "answer": 1,
                 "explain": "Fixing the query only fixes today. A contract plus an automatic check protects you from the next quiet change too.",
                 "nudge": "What stops it from happening again?"},
                {"id": "q5", "q": "A withdrawal writes two rows: money out of the player's balance, and a payment record. The server crashes between them. Which ACID property makes sure you never keep only half?",
                 "options": ["Durability", "Isolation", "Atomicity", "Consistency"],
                 "answer": 2,
                 "explain": "Atomicity: a transaction happens completely, or not at all.",
                 "nudge": "All or nothing."},
            ],
            "hints": [],
            "codex": {"title": "OLTP, OLAP and changing data", "text": md("""
                **OLTP**: few rows, fast, many users, ACID. Runs the business. **OLAP**: scans and aggregates lots of history. Answers questions.

                **Update in place** loses history. **Append-only** keeps it, but you need "latest row per key" logic.

                Find changes with **updated_at** (simple, fragile) or **CDC** from the database log (more reliable). Protect yourself from schema changes with **contracts** and **loud checks**.
            """)},
            "debrief": [("sam", "Exactly right. Now you're ready to generate bets. Remember: they change after they're placed!")],
        },
        # ------------------------------------------------------------------ 1.5
        {
            "id": "1.5",
            "type": "field",
            "title": "Games, bets and payments",
            "skill": "Tools",
            "xp": 90,
            "coffee": 4,
            "story": [
                ("maya", "Hi, I'm Maya, Head of Finance. Lena told me you're building a copy of our data. I need it to look like the real business: games, bets, deposits, withdrawals."),
                ("maya", "At least a year of history and a hundred thousand bets. And please: if a bet points to a player who doesn't exist, I *will* find it. Finding things is my job."),
            ],
            "body": md("""
                Add three more tables to your generator. **Foreign keys** make it impossible to save a bet for a player who doesn't exist.

                **games**: at least 20 games in at least 3 categories (football, tennis, slots, live roulette…)

                | column | type | rule |
                |---|---|---|
                | game_id | integer | primary key |
                | name | text | unique |
                | category | text | not null |
                | min_stake | numeric(10,2) | > 0 |

                **bets**: at least 100,000, over at least 300 days

                | column | type | rule |
                |---|---|---|
                | bet_id | integer | primary key |
                | player_id | integer | foreign key → players |
                | game_id | integer | foreign key → games |
                | stake | numeric(10,2) | at least the game's min_stake |
                | payout | numeric(10,2) | won bets: more than the stake. Lost, open and cancelled bets: 0 |
                | status | text | `won`, `lost`, `open` or `cancelled`. 60–95% are won or lost |
                | placed_at | timestamptz | when the player placed the bet |
                | settled_at | timestamptz | when it was settled. **NULL only for open bets** |
                | updated_at | timestamptz | the last change. Never before placed_at or settled_at |

                **transactions**: at least 1,000

                | column | type | rule |
                |---|---|---|
                | transaction_id | integer | primary key |
                | player_id | integer | foreign key → players |
                | amount | numeric(10,2) | > 0 |
                | type | text | `deposit`, `withdrawal` or `bonus` |
                | created_at | timestamptz | |

                **The house must win.** Over all settled bets, Playline should keep 2–20% of the money staked. That share is called the *margin*. Too generous, and the company goes bankrupt. Too greedy, and no one plays.

                Money is always `numeric`, never `float`. Floats can't store 0.10 exactly, and over 100,000 bets the cents go missing.
            """),
            "objectives": [
                "Add `games`, `bets` and `transactions` to the generator, with primary keys, foreign keys and the rules above.",
                "Make it realistic: most stakes are small, a few players bet a lot, some games are much more popular than others, and **settled bets have a `settled_at` later than `placed_at`**.",
                "Load 100,000 bets quickly. One commit per row will take minutes, so insert in batches.",
                "Explore in DBeaver: which game gets the most bets? What's the margin per category?",
            ],
            "check": checks.bets_and_payments,
            "hints": [
                {"cost": 1, "text": "Foreign keys decide the order: create `players` and `games` before `bets` and `transactions`, and drop them in the opposite order. Or use `DROP TABLE IF EXISTS ... CASCADE`."},
                {"cost": 1, "text": "Realistic payouts: decide the result first, then the money. For example, give each bet odds between 1.2 and 5.0, and make it win with probability `0.95 / odds`. Then `payout = stake × odds` if it won, otherwise 0. That `0.95` gives the house a margin of about 5%."},
                {"cost": 2, "text": "Fast loading with `COPY`:\n\n```python\nwith cur.copy(\"COPY bets (bet_id, player_id, game_id, stake, payout, status, placed_at, settled_at, updated_at) FROM STDIN\") as cp:\n    for row in rows:\n        cp.write_row(row)\n```"},
            ],
            "codex": {"title": "Keys, constraints and money", "text": md("""
                A **primary key** identifies one row. A **foreign key** makes a reference impossible to break. **UNIQUE**, **NOT NULL** and **CHECK** constraints stop bad data at write time, the cheapest place to stop it.

                Money is **numeric**, never float. Load lots of rows with **COPY** or batches, not one commit per row.

                **Margin** = (stakes − payouts) ÷ stakes on settled bets. The share the house keeps.
            """)},
            "debrief": [("maya", "A year of bets, every one connected to a real player, and a believable margin. Good. Now I have a question for you…")],
        },
        # ------------------------------------------------------------------ 1.6
        {
            "id": "1.6",
            "type": "puzzle",
            "title": "Draw the data map",
            "skill": "Foundations",
            "xp": 50,
            "coffee": 2,
            "story": [
                ("lena", "Before you start fixing reports, let's plan the future. Here are some parts of the data platform we want to build this year."),
                ("lena", "Put each part in the right place. If you can do this, you understand the whole system, not just one tool."),
            ],
            "body": "Click a card, then click where it belongs. Submit when every card is placed. Wrong cards go back to the pile.",
            "puzzle": [
                {"title": "The five stages",
                 "categories": ["Generation", "Storage", "Ingestion", "Transformation", "Serving"],
                 "items": [
                     {"id": "a", "text": "The betting app's Postgres database, where bets are saved when they're placed", "answer": "Generation",
                      "explain": "It's the source system, where the data is created."},
                     {"id": "b", "text": "A nightly script that copies new bets from Postgres into Parquet files", "answer": "Ingestion",
                      "explain": "Moving data from the source into your platform is ingestion."},
                     {"id": "c", "text": "A data lake: folders of Parquet files kept for years", "answer": "Storage",
                      "explain": "Files kept for the long term are storage."},
                     {"id": "d", "text": "dbt models that remove duplicate bets and join them to players", "answer": "Transformation",
                      "explain": "Cleaning and joining is transformation."},
                     {"id": "e", "text": "Maya's daily revenue dashboard", "answer": "Serving",
                      "explain": "Putting data in front of a person is serving."},
                     {"id": "f", "text": "A model that spots problem gambling, trained on cleaned bets", "answer": "Serving",
                      "explain": "Machine learning is a way of using data, so it belongs to serving, next to analytics."},
                     {"id": "g", "text": "Warehouse tables holding five years of bet history", "answer": "Storage",
                      "explain": "A warehouse stores data. It also serves it, but here the point is keeping the history."},
                 ]},
                {"title": "The six undercurrents",
                 "categories": ["Security", "Data management", "DataOps", "Data architecture", "Orchestration", "Software engineering"],
                 "items": [
                     {"id": "h", "text": "`.env` keeps the database password out of Git", "answer": "Security",
                      "explain": "Protecting passwords is security."},
                     {"id": "i", "text": "A data catalog that says who owns each table and what each column means", "answer": "Data management",
                      "explain": "Owners and definitions are data management."},
                     {"id": "j", "text": "An alert wakes you up when last night's load is two hours late", "answer": "DataOps",
                      "explain": "Monitoring and incident response for data is DataOps."},
                     {"id": "k", "text": "Choosing Parquet over CSV after comparing cost and speed", "answer": "Data architecture",
                      "explain": "Making trade-offs about the system's design is architecture."},
                     {"id": "l", "text": "The extract must wait for the database backup to finish, and retry three times", "answer": "Orchestration",
                      "explain": "Dependencies, schedules and retries are orchestration."},
                     {"id": "m", "text": "Unit tests and code review for the generator script", "answer": "Software engineering",
                      "explain": "Pipelines are software, so testing and review apply."},
                 ]},
            ],
            "hints": [
                {"cost": 1, "text": "Machine learning isn't a stage of its own. It's a way of *using* data, like a dashboard."},
                {"cost": 1, "text": "Ask yourself: is the data being *moved* (ingestion), *kept* (storage) or *changed* (transformation)?"},
            ],
            "codex": {"title": "The data map", "text": md("""
                Created → **generation**. Moved → **ingestion**. Kept → **storage**. Changed → **transformation**. Used (dashboards, ML, reverse ETL) → **serving**.

                Undercurrents are not stages. They apply everywhere.
            """)},
            "debrief": [("lena", "You see the whole system. Nice! Now go and help Maya, she's been waiting for you 😬")],
        },
        # ------------------------------------------------------------------ 1.7
        {
            "id": "1.7",
            "type": "sql",
            "title": "Why is revenue so high?",
            "skill": "SQL",
            "xp": 80,
            "coffee": 3,
            "story": [
                ("maya", "Look at this. Our old freelancer wrote this revenue report before he left. It shows far more money than we have in the bank."),
                ("maya", "I need **GGR per country for the last 30 days**, and I need it to be right. I'll check every cent."),
                ("lena", "Classic. There's more than one bug in there. Find all of them."),
            ],
            "body": md("""
                ## The old query

                @@QUERY@@

                Run it in DBeaver. Then find **every** bug.

                ## What Maya actually wants

                **GGR** (gross gaming revenue) is the main number in iGaming: **stakes minus payouts** on **settled** bets (won or lost). Open bets aren't decided yet, and cancelled bets give the stake back, so neither counts.

                - **The last 30 days** = bets with `placed_at` *after* (the latest `placed_at` in the table − 30 days). The data doesn't necessarily end today.
                - Group by the **player's country**. Every country with players must appear, even with no bets (GGR `0`, bet_count `0`).
                - Columns, exactly: `country`, `ggr` (rounded to 2 decimals), `bet_count`.
                - Sorted by GGR, highest first.
            """).replace("@@QUERY@@", OLD_QUERY),
            "objectives": [
                "Investigate in **DBeaver**. Count the rows before you sum them.",
                "Save your final query in `sql/1.7_ggr.sql`.",
                "In `notes/1.7-ggr.md`, list every bug in the old query and explain how it changed the numbers.",
                "Press **Run checks**. The game runs your file on your own database and compares the result with the correct answer.",
            ],
            "sql": {"file": "sql/1.7_ggr.sql", "columns": ["country", "ggr", "bet_count"]},
            "check": checks.revenue_report,
            "hints": [
                {"cost": 1, "text": "Pick one player. Join their bets to their transactions and count the rows. If they have 5 bets and 3 transactions, how many rows come back? This is called **fan-out**."},
                {"cost": 1, "text": "Find the start of the window in a CTE first:\n\n```sql\nWITH cutoff AS (\n  SELECT max(placed_at) - interval '30 days' AS since FROM bets\n)\n```"},
                {"cost": 2, "text": "Start `FROM players` and `LEFT JOIN` the recent settled bets. Filter them in a CTE (or in the `ON` clause, *not* in `WHERE`, which would turn it back into an inner join). Then count `bet_id`, not `*`: `COUNT(*)` also counts the empty rows that the left join creates for players without bets."},
            ],
            "codex": {"title": "GGR, fan-out and LEFT JOIN", "text": md("""
                **GGR** = stakes − payouts on settled (won or lost) bets.

                **Fan-out**: joining two one-to-many tables multiplies rows (5 bets × 3 transactions = 15 rows), so SUMs grow. Aggregate before joining, or don't join tables you don't need.

                **LEFT JOIN** keeps rows without a match, but a `WHERE` on the right-hand table quietly turns it into an inner join. **COUNT(*)** counts the empty matches. **COUNT(column)** doesn't.

                **Time windows**: when the data isn't live, anchor them to the data (`max(placed_at)`), not to `now()`.
            """)},
            "debrief": [("maya", "…It matches the bank. To the cent. Thank you! I'm sending this to the CEO today.")],
        },
        # ------------------------------------------------------------------ 1.8
        {
            "id": "1.8",
            "type": "sql",
            "title": "Who are our biggest players?",
            "skill": "SQL",
            "xp": 80,
            "coffee": 3,
            "story": [
                ("daniel", "Hi! I'm Daniel, I work on risk and responsible gaming. Can you get me a list of our biggest players? Thanks!"),
                ("daniel", "Two reasons. The VIP team wants to look after them. And my team must check that they're not betting more than they can afford. It's a legal requirement."),
                ("lena", "\"Biggest players\" can mean five different things. Before you write any SQL, ask Daniel what he really needs. You get time for **four** questions, so choose well."),
            ],
            "clarify": {
                "npc": "daniel",
                "intro": "Daniel has a few minutes before his next meeting. Choose **4** questions to ask him.",
                "pick": 4,
                "options": [
                    {"id": "a", "good": True, "text": "What does \"biggest\" mean: money staked, money lost, or money deposited?",
                     "reply": ("daniel", "Money staked. We call it **turnover**: the total stake of their settled bets, so won or lost. Open and cancelled bets don't count yet.")},
                    {"id": "b", "good": True, "text": "Do you want one list for the whole company, or a list per country?",
                     "reply": ("daniel", "Per country. Every market has its own regulator. The **top 3 in each country** is enough.")},
                    {"id": "c", "good": True, "text": "Do you need anything to compare them with, like their share of the country's turnover?",
                     "reply": ("daniel", "Yes, great question! Their **share of the country's total turnover**, in percent. 2% is normal, 20% from one person worries me.")},
                    {"id": "d", "good": True, "text": "What should happen if two players have exactly the same turnover?",
                     "reply": ("daniel", "Hm, rare, but give the **lower player_id** the better rank. I need exactly three per country, not four.")},
                    {"id": "e", "good": False, "text": "Which colors would you like for the chart?",
                     "reply": ("lena", "He didn't ask for a chart. Find out *what* to calculate first. The way it looks comes much later.")},
                    {"id": "f", "good": False, "text": "Should I email the list with names and emails to the VIP team directly?",
                     "reply": ("daniel", "Please don't! That's personal data. It only goes through approved tools, and that isn't our question today anyway.")},
                    {"id": "g", "good": False, "text": "Can I do it in Python instead of SQL?",
                     "reply": ("lena", "That's your choice, not Daniel's. Use your questions to understand *his* problem.")},
                ],
            },
            "body": md("""
                Return exactly these columns:

                | column | meaning |
                |---|---|
                | country | the player's country |
                | player_id | |
                | username | |
                | turnover | total stake of **all** their settled (won or lost) bets, rounded to 2 decimals |
                | share_pct | 100 × their turnover ÷ the turnover of **all** players in their country, rounded to 2 decimals |
                | rank_in_country | 1, 2 or 3 within the country. If two players have the same turnover, the lower player_id goes first |

                Only the top three players per country. Any row order is fine.
            """),
            "objectives": [
                "Build the query step by step in **DBeaver**: first turnover per player, then the rank, then the share.",
                "Save it in `sql/1.8_top_players.sql`, then press **Run checks**.",
            ],
            "sql": {"file": "sql/1.8_top_players.sql", "columns": ["country", "player_id", "username", "turnover", "share_pct", "rank_in_country"]},
            "check": checks.top_players,
            "hints": [
                {"cost": 1, "text": "`ROW_NUMBER() OVER (PARTITION BY country ORDER BY turnover DESC, player_id)` gives each row exactly one rank, and uses player_id to break ties."},
                {"cost": 1, "text": "Window functions run *after* GROUP BY in the same query. Sum per player in one CTE, then use the window functions in the next one."},
                {"cost": 1, "text": "Calculate the share with `SUM(turnover) OVER (PARTITION BY country)` **before** you keep only the top three. If you filter first, the total only includes three players."},
            ],
            "codex": {"title": "Window functions", "text": md("""
                `fn() OVER (PARTITION BY … ORDER BY …)` calculates across related rows **without collapsing them**: ranks, running totals, shares.

                **ROW_NUMBER** gives unique ranks. **RANK** gives ties the same rank and skips the next numbers. **DENSE_RANK** gives ties the same rank without gaps.

                Window functions run after WHERE and GROUP BY, so filter on them in an outer query or the next CTE.
            """)},
            "debrief": [("daniel", "Perfect, that's exactly what I needed. By the way, I think QA has a problem with your generator. Better check #incidents 👀")],
        },
        # ------------------------------------------------------------------ 1.B
        {
            "id": "1.B",
            "type": "boss",
            "title": "Incident: the data is different every time",
            "skill": "Tools",
            "xp": 200,
            "coffee": 6,
            "story": [
                ("system", "Friday, 16:45 · #incidents"),
                ("jonas", "🔴 Hi data team. I'm Jonas from QA. Our tests use your generator, and they fail randomly. Every time we run it, we get different data, so we can't compare the results."),
                ("jonas", "Same command, different players, different bets. We can't release on Monday like this."),
                ("lena", "I'll take the incident with you. We need the generator to be **deterministic**: same seed, same data, every single time."),
            ],
            "body": md("""
                A generator that gives **exactly** the same data every time you run it is very useful. Tests can be repeated, bugs can be reproduced, and benchmarks are fair. Your generator must become **deterministic**.

                Give `generator/generate.py` command-line options, for example:

                `python generator/generate.py --seed 42 --players 5000 --bets 100000`

                Common reasons why the data still changes:
                - `random` **and** Faker both need a seed: `random.seed(seed)` and `Faker.seed(seed)`.
                - Anything based on **`now()`** or `datetime.now()` changes every run. Use a fixed date instead (for example an `--as-of 2026-11-30` option).
                - **Identity/serial columns** keep counting after `TRUNCATE`. Use `TRUNCATE … RESTART IDENTITY`, or set the ids yourself.
                - Looping over a Python **set** can give a different order between runs.

                **Team trust: 3 points.** A failed check in steps 2 and 3, or a wrong answer in the review, costs one point. The points you keep become your score.
            """),
            "phases": [
                {"title": "Take a snapshot",
                 "text": "Run your generator with `--seed 42 --players 5000 --bets 100000` (or more). Then press **Run checks**, and the game saves a fingerprint of your data.",
                 "check": checks.snapshot, "costs_heart": False},
                {"title": "Run it again",
                 "text": "Run **exactly the same command** again, then run the checks. Every table must be identical, down to each id, name and timestamp.",
                 "check": checks.same_seed, "costs_heart": True},
                {"title": "Try a different seed",
                 "text": "Now run it with `--seed 7`. A different seed must give different data. Then run the checks.",
                 "check": checks.new_seed, "costs_heart": True},
                {"title": "Post-incident review", "quiz": True,
                 "text": "The bug is fixed. Every incident ends with a short review: what happened, and what did we learn?"},
            ],
            "quiz": [
                {"id": "r1", "q": "Jonas asks: \"With a fixed seed, placed_at is still different between runs. Why?\"",
                 "options": ["Postgres randomizes timestamps", "The dates are based on datetime.now(), and the current time isn't controlled by the seed", "Faker ignores seeds", "Seeds only work for integers"],
                 "answer": 1,
                 "explain": "The seed controls random numbers, not the clock. Anything that reads the current time, the network or the file system is an input you have to fix.",
                 "nudge": "What else is different between two runs, apart from randomness?"},
                {"id": "r2", "q": "A teammate runs your pipeline twice on the same input and gets different totals. Which property is missing?",
                 "options": ["Scalability", "Determinism: the same input should always give the same output", "Durability", "Encryption"],
                 "answer": 1,
                 "explain": "Determinism (together with idempotency, which you'll learn in Level 3) is what lets you trust a re-run.",
                 "nudge": "Same input, different output."},
                {"id": "r3", "q": "Why is reproducible test data so valuable for a data engineer?",
                 "options": ["It's faster to generate", "Tests and benchmarks can compare runs exactly, and bugs can be reproduced", "It uses less disk space", "Managers prefer it"],
                 "answer": 1,
                 "explain": "When the input is fixed, any change in the output was caused by your code. That's how you know a fix really worked.",
                 "nudge": "Think about testing."},
            ],
            "hints": [
                {"cost": 1, "text": "Set the seeds at the very top of the script, before you generate anything: `random.seed(args.seed)` and `Faker.seed(args.seed)`. A `Faker()` object created before that is fine, because `Faker.seed` is global."},
                {"cost": 2, "text": "Same row count but different data in step 2? Search your code for `datetime.now()`, `date.today()` and `now()` (also in SQL `DEFAULT`s). Replace them with an `as_of` date, and calculate every timestamp as `as_of - timedelta(...)`."},
            ],
            "codex": {"title": "Determinism", "text": md("""
                **Deterministic**: the same input always gives the same output. Fix every input: random seeds, the clock (pass an *as-of* date), id sequences, the order of loops.

                It's the base for repeatable tests, fair benchmarks and re-runs you can trust.
            """)},
            "debrief": [
                ("jonas", "Same seed, same data, three times in a row. Tests are green ✅ We can release on Monday. Thank you!"),
                ("lena", "Incident closed. And that's Level 1 done. You built a source system from nothing and fixed our revenue report. I'm putting you forward for a promotion 🎉"),
            ],
            "reward_title": "Incident Solver",
        },
    ],
}
