from ..checks import level1 as checks
from ._md import md
from .level1_sql import WARMUP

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
    "blurb": "Every number at Playline starts in the app's database. Build your own copy of it with realistic data, learn how apps store data, learn SQL step by step, and fix your first broken report.",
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
                You'll start your own **PostgreSQL** database, the same kind of database that Playline's betting app uses. It runs inside **Docker**, so it's separate from everything else on your laptop. If you break it, you delete it and start again.

                It takes about 15 minutes. Do the steps in order. After each one, there's a line telling you what you should see.

                ## A few words first

                | Word | What it means |
                |---|---|
                | **Image** | A ready-made package of software, like an installer. `postgres:16` is the image of PostgreSQL version 16. |
                | **Container** | A running copy of an image. Your database will live in one. |
                | **Port** | A numbered "door" on your computer. Postgres listens on door **5432**. |
                | **Volume** | A folder that Docker keeps outside the container. Your data lives here, so it survives when the container is deleted. |
                | **`.env` file** | A small text file with settings and passwords. Git ignores it, so the password never goes online. |

                ## Step 1. Open the project in VS Code

                Open VS Code. Choose **File → Open Folder…** and pick the `data-shift` folder (the one with `README.md` in it). Then open a terminal inside VS Code: **Terminal → New Terminal**.

                *You should see:* the project's files on the left, and a terminal at the bottom that starts with `PS C:\\Users\\…\\data-shift>`.

                Make sure **Docker Desktop** is running: its window should say *Engine running*.

                ## Step 2. Create the `.env` file

                In VS Code: **File → New File**, name it exactly `.env` (with the dot, no other extension), and save it in the project folder, next to `README.md`. Paste this, and change the password:

                ```
                POSTGRES_USER=playline
                POSTGRES_PASSWORD=change-me-to-something-long
                POSTGRES_DB=playline
                ```

                - `POSTGRES_USER`: the name you log in with.
                - `POSTGRES_PASSWORD`: your password. Use at least 8 characters, and nothing like `postgres` or `password`. Keep it simple to type: letters, numbers and `-` work well.
                - `POSTGRES_DB`: the name of the database Postgres creates for you.

                *You should see:* `.env` in the file list on the left, a little greyed out. Grey means Git is ignoring it. Good.

                ## Step 3. Create `docker-compose.yml`

                This file tells Docker which container to start and how. Create a new file named `docker-compose.yml`, next to `README.md`, and paste:

                ```yaml
                services:
                  db:
                    image: postgres:16
                    env_file: .env
                    ports:
                      - "5432:5432"
                    volumes:
                      - db-data:/var/lib/postgresql/data

                volumes:
                  db-data:
                ```

                Line by line:

                - `services:` → `db:`: one container, which we call `db`.
                - `image: postgres:16`: use PostgreSQL version 16.
                - `env_file: .env`: read the user, password and database name from your `.env` file. The password stays out of this file, so this file *can* go into Git.
                - `ports: "5432:5432"`: connect door 5432 on your laptop to door 5432 inside the container, so DBeaver and your scripts can reach the database.
                - `volumes: db-data:/var/lib/postgresql/data`: keep the database's files in a volume called `db-data`. Without this line, deleting the container deletes all your data.
                - The last two lines create the `db-data` volume.

                Spaces matter in YAML. Indent with spaces exactly as shown, never with tabs.

                ## Step 4. Start the database

                In the VS Code terminal from step 1 (the line starts with `PS C:\\Users\\…\\data-shift>`), type this and press Enter:

                ```
                docker compose up -d
                ```

                The first time, Docker downloads the `postgres:16` image (about 150 MB). `-d` means "run in the background". Then check that it's running:

                ```
                docker compose ps
                ```

                *You should see:* a line with `db` and the status `running` (or `Up`). To read what Postgres is doing, run `docker compose logs db`. Near the end, it should say *database system is ready to accept connections*.

                ## Step 5. Check that Git ignores `.env`

                **Why:** your password is in `.env`. If that file gets into Git, the password can end up on GitHub. `git status` lists the new and changed files that Git can see, so `.env` must **not** be in that list.

                **Where:** in the same VS Code terminal as step 4. The line should still start with `PS C:\\Users\\…\\data-shift>`. Type:

                ```
                git status
                ```

                *You should see* something like this:

                ```
                Untracked files:
                  (use "git add <file>..." to include in what will be committed)
                        docker-compose.yml
                ```

                How to read it:

                - **Untracked files** are new files that Git hasn't saved yet. `docker-compose.yml` belongs there: it has no password in it. You don't need to do anything with it now.
                - **`.env` isn't in the list:** that's the result you want. Git is ignoring it.
                - **`.env` is in the list:** don't commit anything. Open `.gitignore` in VS Code and make sure it has a line that says exactly `.env`. Save it, and run `git status` again.

                To be completely sure, run `git check-ignore .env`. If it prints `.env`, Git is ignoring the file. If it prints nothing, it isn't.

                ## Step 6. Connect with DBeaver

                1. Open DBeaver. Click the **plug icon with a +** (New Database Connection), or use **Database → New Database Connection**.
                2. Choose **PostgreSQL** and click **Next**.
                3. Fill in: **Host** `localhost`, **Port** `5432`, **Database** `playline`, **Username** `playline`, **Password**: the one from your `.env`.
                4. Click **Test Connection…**. If DBeaver asks to download driver files, click **Download**.
                5. When it says *Connected*, click **Finish**.

                *You should see:* a `playline` connection on the left. Open it: **Databases → playline → Schemas → public**. It's empty for now. In task 1.3 you'll fill it with players.

                ## Step 7. Answer three questions

                Scroll down to the **Questions** card, just above **Run checks**. Three short questions about what you just built: why a container, why a volume, and why `.env` stays out of Git. A wrong answer costs nothing. Read the tip and try again.

                ## Step 8. Run the checks

                Press **Run checks** below. The game reads your files and connects to your database. It never changes anything. If a check fails, its message tells you what to fix.

                Something doesn't work? Open **Help** in the sidebar: the setup doctor checks your computer, and the frequent problems explain the most common errors.

                ## Plan B: PostgreSQL installed on Windows (no Docker)

                Skip steps 3 and 4. In DBeaver, connect as user `postgres` with the password you chose in the installer, open an SQL editor (**SQL Editor → New SQL script**), run `CREATE DATABASE playline;`, and write that same user, password and `POSTGRES_DB=playline` in `.env`. The questions still apply to you: they're about what a container would give you.
            """),
            "objectives": [
                "**Step 2:** `.env` exists, with `POSTGRES_USER`, `POSTGRES_PASSWORD` (8+ characters) and `POSTGRES_DB`.",
                "**Step 3:** `docker-compose.yml` runs `postgres:16`, reads `.env`, publishes port 5432 and keeps the data in a volume. *(Plan B: skip.)*",
                "**Step 4:** `docker compose ps` shows the `db` container running. *(Plan B: the Windows service is running.)*",
                "**Step 5:** `git status` doesn't show `.env`.",
                "**Step 6:** DBeaver connects to the `playline` database.",
                "**Step 7:** you answered the three questions in the game.",
            ],
            "check": checks.setup_database,
            "questions": [
                {"id": "container", "q": "Why run Postgres in a container instead of installing it on Windows?",
                 "options": ["Queries run faster in a container",
                             "One file describes the whole setup: everyone gets the same version, and you can delete it and start again without leftovers",
                             "PostgreSQL can't be installed on Windows",
                             "The container keeps the password safe"],
                 "answer": 1,
                 "explain": "`docker-compose.yml` is the setup, written down. A new colleague runs one command and gets exactly your database. A Windows install is done by hand, and every laptop ends up a little different.",
                 "nudge": "Think about a new colleague who needs the same database tomorrow."},
                {"id": "volume", "q": "What would you lose if `docker-compose.yml` had no volume?",
                 "options": ["Nothing: Docker always keeps the data",
                             "All the tables and rows, as soon as the container is removed (for example by `docker compose down`)",
                             "Only the password",
                             "The port, so DBeaver couldn't connect"],
                 "answer": 1,
                 "explain": "Without a volume, the data lives inside the container, and it's deleted with it. The volume keeps the data outside, so a new container finds it again.",
                 "nudge": "Where is the data stored when there's no volume? And what happens to that place when the container is removed?"},
                {"id": "secret", "q": "Why must `.env` never go into Git?",
                 "options": ["Git can't store files whose name starts with a dot",
                             "It would make `git status` slow",
                             "It holds the password, and Git keeps every committed file in its history, even after you delete it",
                             "Docker can't read files that Git tracks"],
                 "answer": 2,
                 "explain": "A pushed secret is a leaked secret. Deleting the file later doesn't help: it's still in the history. If it ever happens, change the password.",
                 "nudge": "What's in `.env`? And what does Git remember?"},
            ],
            "hints": [],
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
                You'll write your first **data generator**: a Python script that invents 1,000 realistic players and saves them in your database. Everything you build later uses this data.

                This is your first script that talks to a database, so this guide goes step by step. Read each piece of code before you paste it: the comments explain what it does.

                ## What you're building

                A table `players`, with these columns:

                | column | type | rule |
                |---|---|---|
                | player_id | integer | primary key: a unique number for each player |
                | username | text | unique: no two players with the same name |
                | email | text | unique |
                | country | text | one of: Malta, Estonia, Finland, Ireland, Germany, Sweden, Spain, Brazil |
                | signup_channel | text | how they found Playline: organic, affiliate, social_ads or referral |
                | registered_at | timestamptz | when they signed up: spread over the last two years, never in the future |
                | updated_at | timestamptz | the last time their profile changed: never before registered_at |

                ## Step 1. Use the project's Python

                The game already installed every library you need (`faker`, `psycopg`, `python-dotenv`) in the project's **virtual environment**, a private Python just for this project. Turn it on in the VS Code terminal:

                ```
                .\\.venv\\Scripts\\Activate.ps1
                ```

                *You should see:* `(.venv)` at the start of the terminal line. Do this every time you open a new terminal.

                If PowerShell says *running scripts is disabled*, run this once, then try again: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

                ## Step 2. Create the file and connect

                Create the folder `generator` and, inside it, the file `generate.py`. Start with this:

                ```python
                import os
                import random
                from datetime import datetime, timedelta, timezone

                import psycopg                  # talks to Postgres
                from dotenv import load_dotenv  # reads your .env file
                from faker import Faker         # invents realistic names and emails

                load_dotenv()   # puts the values from .env into os.environ
                fake = Faker()


                def connect():
                    # The password comes from .env. It's never written in the code.
                    return psycopg.connect(
                        host="localhost",
                        port=os.getenv("POSTGRES_PORT", "5432"),
                        dbname=os.environ["POSTGRES_DB"],
                        user=os.environ["POSTGRES_USER"],
                        password=os.environ["POSTGRES_PASSWORD"],
                        connect_timeout=5,          # database stopped? Give up after a few seconds
                    )
                ```

                Without `connect_timeout`, a script can wait for minutes when the database isn't running, and it looks frozen. You'll copy this `connect()` into your later scripts too.

                ## Step 3. Describe the table

                Add the SQL that creates the table. Each rule from the table above becomes a **constraint**, so the database itself refuses bad data:

                ```python
                CREATE_PLAYERS = '''
                DROP TABLE IF EXISTS players CASCADE;   -- start from zero on every run
                CREATE TABLE players (
                    player_id      integer PRIMARY KEY,
                    username       text NOT NULL UNIQUE,
                    email          text NOT NULL UNIQUE,
                    country        text NOT NULL,
                    signup_channel text NOT NULL,
                    registered_at  timestamptz NOT NULL,
                    updated_at     timestamptz NOT NULL
                );
                '''
                ```

                `DROP TABLE IF EXISTS` deletes the old table first. That's why you can run the script again and again without duplicates. `CASCADE` also removes things that depend on the table (you'll have those in task 1.5).

                ## Step 4. Invent the players

                ```python
                COUNTRIES = ["Malta", "Estonia", "Finland", "Ireland", "Germany", "Sweden", "Spain", "Brazil"]
                WEIGHTS = [30, 18, 14, 12, 10, 8, 5, 3]   # Malta is big, Brazil is new: real markets are uneven
                CHANNELS = ["organic", "affiliate", "social_ads", "referral"]


                def make_players(n):
                    now = datetime.now(timezone.utc)
                    rows = []
                    for player_id in range(1, n + 1):
                        registered = now - timedelta(days=random.uniform(1, 730))
                        updated = min(now, registered + timedelta(days=random.uniform(0, 60)))
                        rows.append((
                            player_id,
                            f"{fake.user_name()}{player_id}",           # the id at the end keeps every name unique
                            f"player{player_id}@{fake.free_email_domain()}",
                            random.choices(COUNTRIES, weights=WEIGHTS)[0],
                            random.choice(CHANNELS),
                            registered,
                            updated,
                        ))
                    return rows
                ```

                `random.choices(..., weights=...)` picks Malta 30 times more often than weight 1 would, so the markets have different sizes, like in real life.

                ## Step 5. Save them in the database

                ```python
                def main():
                    players = make_players(1000)
                    with connect() as conn:          # one transaction: everything is saved, or nothing
                        with conn.cursor() as cur:
                            cur.execute(CREATE_PLAYERS)
                            cur.executemany(
                                "INSERT INTO players VALUES (%s, %s, %s, %s, %s, %s, %s)",
                                players,
                            )
                    print(f"Inserted {len(players)} players")


                if __name__ == "__main__":
                    main()
                ```

                The `%s` are **placeholders**: psycopg fills in the values safely. Never build SQL by gluing strings together.

                ## Step 6. Run it, twice

                In the VS Code terminal, in the project folder (not inside `generator/`), with `(.venv)` at the start of the line:

                ```
                python generator/generate.py
                ```

                *You should see:* `Inserted 1000 players`. Run it a second time: same message, no error. That proves your script is safe to re-run.

                ## Step 7. Look at your players in DBeaver

                In DBeaver, right-click your connection and choose **Refresh**. Open **Schemas → public → Tables → players** and the **Data** tab. Then open an SQL editor (**SQL Editor → New SQL script**), paste this and press **Ctrl+Enter**. You don't have to understand the query yet: SQL starts in task 1.S1.

                ```sql
                SELECT country, count(*) AS players
                FROM players
                GROUP BY country
                ORDER BY players DESC;
                ```

                *You should see:* 8 countries, Malta at the top with about 300 players, Brazil at the bottom with about 30.

                ## Step 8. Run the checks

                Press **Run checks**. Every check tells you what it looked at, and what to fix if it failed.

                Something doesn't work? Open **Help** in the sidebar: the setup doctor checks your computer, and the frequent problems explain the most common errors.
            """),
            "objectives": [
                "**Steps 1–5:** `generator/generate.py` connects using `.env` (no password in the code), creates `players` with its constraints, and inserts 1,000 players.",
                "**Step 4:** countries are uneven, there are at least 3 sign-up channels, and dates cover more than a year.",
                "**Step 6:** running the script twice works, without errors or duplicates.",
                "**Step 7:** you've looked at the players in DBeaver.",
            ],
            "check": checks.first_players,
            "hints": [],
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
                Add three tables to your generator: **games**, **bets** and **transactions**. The new idea here is the **foreign key**: a rule that makes it impossible to save a bet for a player or a game that doesn't exist.

                You'll extend `generator/generate.py` from task 1.3. This guide gives you the table design and the tricky parts. Putting them together is up to you.

                ## What you're building

                **games**: at least 20 games, in at least 3 categories

                | column | type | rule |
                |---|---|---|
                | game_id | integer | primary key |
                | name | text | unique |
                | category | text | for example football, tennis, slots, roulette |
                | min_stake | numeric(10,2) | the smallest bet allowed, more than 0 |

                **bets**: at least 100,000, over at least 300 days

                | column | type | rule |
                |---|---|---|
                | bet_id | integer | primary key |
                | player_id | integer | foreign key → players |
                | game_id | integer | foreign key → games |
                | stake | numeric(10,2) | the money bet, at least the game's min_stake |
                | payout | numeric(10,2) | won: more than the stake. Lost, open and cancelled: 0 |
                | status | text | `won`, `lost`, `open` or `cancelled`. 60–95% are won or lost |
                | placed_at | timestamptz | when the bet was placed |
                | settled_at | timestamptz | when the result was known. **Empty (NULL) only for open bets** |
                | updated_at | timestamptz | the last change: never before placed_at or settled_at |

                **transactions**: at least 1,000

                | column | type | rule |
                |---|---|---|
                | transaction_id | integer | primary key |
                | player_id | integer | foreign key → players |
                | amount | numeric(10,2) | more than 0 |
                | type | text | `deposit`, `withdrawal` or `bonus` |
                | created_at | timestamptz | when it happened |

                ## Step 1. Create the tables, in the right order

                A bet points to a player and a game, so `players` and `games` must exist **before** `bets`. Add this after your `players` table in `CREATE_PLAYERS` (or in a new string you run right after it):

                ```sql
                DROP TABLE IF EXISTS transactions, bets, games CASCADE;

                CREATE TABLE games (
                    game_id   integer PRIMARY KEY,
                    name      text NOT NULL UNIQUE,
                    category  text NOT NULL,
                    min_stake numeric(10,2) NOT NULL CHECK (min_stake > 0)
                );

                CREATE TABLE bets (
                    bet_id     integer PRIMARY KEY,
                    player_id  integer NOT NULL REFERENCES players (player_id),
                    game_id    integer NOT NULL REFERENCES games (game_id),
                    stake      numeric(10,2) NOT NULL CHECK (stake > 0),
                    payout     numeric(10,2) NOT NULL DEFAULT 0,
                    status     text NOT NULL CHECK (status IN ('won', 'lost', 'open', 'cancelled')),
                    placed_at  timestamptz NOT NULL,
                    settled_at timestamptz,
                    updated_at timestamptz NOT NULL
                );

                CREATE TABLE transactions (
                    transaction_id integer PRIMARY KEY,
                    player_id      integer NOT NULL REFERENCES players (player_id),
                    amount         numeric(10,2) NOT NULL CHECK (amount > 0),
                    type           text NOT NULL CHECK (type IN ('deposit', 'withdrawal', 'bonus')),
                    created_at     timestamptz NOT NULL
                );
                ```

                `REFERENCES players (player_id)` is the foreign key. `CHECK (...)` is a rule the database checks on every insert. Money is `numeric`, never `float`: floats can't store 0.10 exactly, and over 100,000 bets the cents go missing.

                ## Step 2. Make the games

                Write a list of at least 20 games, in Python. Some ideas: *Premier League, La Liga, Champions League, Wimbledon, Roland Garros, NBA, Dragon Gold, Lucky Sevens, Viking Reels, Royal Roulette, Blackjack Pro…* Give each one a category and a `min_stake`, for example 1.00 for sports and 0.10 for slots. Then insert them with `executemany`, as you did with players.

                ## Step 3. Decide each bet's result first, then the money

                This is the tricky part. For each bet:

                1. Pick a player and a game. Make some games more popular: `random.choices(games, weights=...)`.
                2. Pick a stake: mostly small, a few big ones. `max(min_stake, round(random.lognormvariate(1.0, 0.9), 2))` does exactly that.
                3. Pick when it was placed: a random moment in the last 365 days.
                4. Pick the status: about 8% `open`, 2% `cancelled`, the rest settled.
                5. For settled bets, pick **odds** between 1.2 and 5.0. The bet wins with probability `0.95 / odds`. If it wins, `payout = stake × odds`, otherwise 0.

                That `0.95` is the house's edge: players get back about 95% of what they stake, so Playline keeps about 5%. That share is the **margin**, and it must be between 2% and 20%.

                A function you can start from:

                ```python
                def make_bet(bet_id, player_ids, games, now):
                    game_id, name, category, min_stake = random.choices(games, weights=GAME_WEIGHTS)[0]
                    stake = max(min_stake, round(random.lognormvariate(1.0, 0.9), 2))
                    placed = now - timedelta(days=random.uniform(0, 365))
                    r = random.random()
                    if r < 0.08:                                   # still waiting for the result
                        return (bet_id, random.choice(player_ids), game_id, stake, 0, "open", placed, None, placed)
                    settled = min(now, placed + timedelta(hours=random.uniform(1, 72)))
                    if r < 0.10:                                   # cancelled: the stake goes back
                        return (bet_id, random.choice(player_ids), game_id, stake, 0, "cancelled", placed, settled, settled)
                    odds = random.uniform(1.2, 5.0)
                    won = random.random() < 0.95 / odds
                    payout = round(stake * odds, 2) if won else 0
                    status = "won" if won else "lost"
                    return (bet_id, random.choice(player_ids), game_id, stake, payout, status, placed, settled, settled)
                ```

                `GAME_WEIGHTS` is a list with one number per game: bigger number, more popular game.

                ## Step 4. Load 100,000 bets fast with COPY

                `executemany` sends rows in small groups, which is slow for 100,000 bets. `COPY` streams them all at once, and it's the fastest way to load data into Postgres:

                ```python
                with cur.copy("COPY bets FROM STDIN") as copy:
                    for row in bets:
                        copy.write_row(row)
                ```

                The values in each row must be in the same order as the columns in `CREATE TABLE bets`.

                ## Step 5. Transactions

                Make 2,000 transactions the same way: a random player, an amount (`round(random.uniform(5, 500), 2)`), a type (`random.choices(["deposit", "withdrawal", "bonus"], weights=[60, 30, 10])[0]`) and a time in the last year.

                ## Step 6. Run it and explore

                In the VS Code terminal, in the project folder, with `(.venv)` at the start of the line, run `python generator/generate.py`. It takes a few seconds now. Then open an SQL editor in DBeaver and run these two queries. Don't worry if you can't read them yet: the next three tasks teach you SQL.

                ```sql
                -- How much does the house keep? It should be around 5%.
                SELECT round(100 * (sum(stake) - sum(payout)) / sum(stake), 2) AS margin_pct
                FROM bets
                WHERE status IN ('won', 'lost');

                -- Which games are the most popular?
                SELECT g.name, count(*) AS bets
                FROM bets b
                JOIN games g ON g.game_id = b.game_id
                GROUP BY g.name
                ORDER BY bets DESC;
                ```

                *You should see:* a margin between 2 and 20, and a few games with many more bets than the others.

                ## Step 7. Run the checks

                Press **Run checks**. If a rule fails, the message tells you how many rows break it.

                Something doesn't work? Open **Help** in the sidebar: the setup doctor checks your computer, and the frequent problems explain the most common errors.
            """),
            "objectives": [
                "**Step 1:** `games`, `bets` and `transactions` exist, with primary keys, foreign keys and money as `numeric`.",
                "**Steps 2–3:** at least 20 games in 3+ categories, and 100,000+ bets over 300+ days with all four statuses.",
                "**Step 3:** the rules hold: stakes ≥ min_stake, sensible payouts, `settled_at` only empty for open bets, margin 2–20%.",
                "**Step 5:** at least 1,000 transactions.",
                "**Step 6:** you've checked the margin and the most popular games in DBeaver.",
            ],
            "check": checks.bets_and_payments,
            "hints": [],
            "codex": {"title": "Keys, constraints and money", "text": md("""
                A **primary key** identifies one row. A **foreign key** makes a reference impossible to break. **UNIQUE**, **NOT NULL** and **CHECK** constraints stop bad data at write time, the cheapest place to stop it.

                Money is **numeric**, never float. Load lots of rows with **COPY** or batches, not one commit per row.

                **Margin** = (stakes − payouts) ÷ stakes on settled bets. The share the house keeps.
            """)},
            "debrief": [("maya", "A year of bets, every one connected to a real player, and a believable margin. Good. Now I have a question for you…")],
        },
        *WARMUP,  # 1.S1 to 1.S3: SQL from zero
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

                ## How to approach it

                Detectives don't guess, they test. Fix **one bug at a time**, and check the numbers after each fix.

                1. **Run the old query** in DBeaver and write down Malta's GGR. That's your "before" number.
                2. **Count rows, not money.** How many bets does Malta have in the window? Compare with the old query's `bet_count`. If the old number is much bigger, the joins are multiplying rows. Remove the table you don't need, and watch the count drop.
                3. **Check what's added up.** GGR is stakes minus payouts, and only for settled bets. Change the `SUM`, add the status filter, and run it again.
                4. **Check the time window.** `now()` is today, but your data might end on another day. Find the newest `placed_at` first, and count 30 days back from there.
                5. **Check what's missing.** Is every country there, even one without bets in the window? An inner join drops them. Start from `players` and use a `LEFT JOIN`, with the bets already filtered in a `WITH` block, like in task 1.S3, step 5.
                6. **Keep a list** of the bugs as you find them (on paper is fine): what was wrong, and how it changed the numbers. At the end, the **Questions** card asks you to tick every one.
            """).replace("@@QUERY@@", OLD_QUERY),
            "objectives": [
                "Investigate in **DBeaver**. Count the rows before you sum them.",
                "Save your final query in `sql/1.7_ggr.sql`.",
                "Answer the questions in the game: tick every bug in the old query.",
                "Press **Run checks**. The game runs your file on your own database and compares the result with the correct answer.",
            ],
            "sql": {"file": "sql/1.7_ggr.sql", "columns": ["country", "ggr", "bet_count"]},
            "check": checks.revenue_report,
            "questions": [
                {"id": "bugs", "kind": "multi", "q": "Tick **every** bug in the old query.",
                 "options": ["It joins `transactions`, so each bet is repeated once for every transaction of that player",
                             "It adds up `stake`, but GGR is stakes minus payouts",
                             "It counts open and cancelled bets too",
                             "The window starts from `now()`, but the data may end on another day",
                             "Countries with players but no bets in the window disappear",
                             "`GROUP BY p.country` should be `GROUP BY p.player_id`",
                             "`ORDER BY ggr DESC` sorts the smallest first",
                             "`interval '30 days'` isn't valid in PostgreSQL"],
                 "answer": [0, 1, 2, 3, 4],
                 "explain": "Five bugs: fan-out from the extra join, the wrong sum, no status filter, a window tied to `now()` and an inner join that drops countries. The last three options are fine as they are.",
                 "nudge": "Go through the query line by line: the `FROM` and joins, the `SUM`, the `WHERE`, the `GROUP BY`. Which lines did you change?"},
                {"id": "fanout", "q": "The old `bet_count` for Malta was far bigger than Malta's real number of bets. Which bug did that?",
                 "options": ["The status filter was missing",
                             "The join to `transactions` repeated every bet once per transaction (fan-out)",
                             "`now()` made the window too long",
                             "The inner join"],
                 "answer": 1,
                 "explain": "5 bets × 3 transactions = 15 rows. Every extra join to a one-to-many table multiplies the rows, so counts and sums grow. That's **fan-out**.",
                 "nudge": "The missing status filter adds a few bets. Something else multiplies them. Which table did you remove?"},
                {"id": "leftjoin", "q": "Your query starts `FROM players` and uses a `LEFT JOIN`. What does that fix?",
                 "options": ["It removes duplicate bets",
                             "It makes the query faster",
                             "Countries with players but no bets in the window still appear, with GGR 0",
                             "It filters out open bets"],
                 "answer": 2,
                 "explain": "A left join keeps every row on the left (every player), even without a match. That's also why you count `bet_id`, not `*`: the empty matches would count as 1.",
                 "nudge": "What happens to a row on the left side when there's nothing to join on the right?"},
            ],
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
                ("daniel", "Hi, it's Daniel again. Your deposits list was perfect. Now, can you get me a list of our **biggest players**? Thanks!"),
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

                ## How to approach it

                Build the query in three layers, with a `WITH` block (a CTE) for each one, and run it after every layer:

                1. **Turnover per player.** Join players to their settled bets and `GROUP BY` the player. Check: one row per player, with their total stake.
                2. **Rank and share, inside each country.** Add a rank with `ROW_NUMBER() OVER (PARTITION BY country ORDER BY turnover DESC, player_id)`, and the country's total with `SUM(turnover) OVER (PARTITION BY country)`. `PARTITION BY` means "do this separately for each country".
                3. **Keep the top three.** In the last `SELECT`, filter `WHERE rank_in_country <= 3`, round the numbers, and name the columns exactly as above.

                Why layers? A window function can't be used in the `WHERE` of the same query. Each layer gives the next one a finished table to work with.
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
