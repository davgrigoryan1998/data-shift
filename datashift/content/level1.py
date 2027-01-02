from ..checks import level1 as checks
from ._md import md
from .level1_git import GIT_TASK
from .level1_python import PYTHON_TASKS
from .level1_sql import WARMUP

OLD_QUERY = """```sql watch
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
    "topic": "Source systems, Postgres, Python and SQL",
    "book": "Fundamentals of Data Engineering, Ch. 1, 2 and 5",
    "stage": "Playline grows: 25 people · 5,000 players",
    "blurb": "Every number at Playline starts in the app's database. Build your own copy of it with realistic data, learn how apps store data, learn Python and SQL step by step from zero, save your work with Git, and fix your first broken report.",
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

                ## One mistake is enough

                Here's a tiny pipeline. It shows the stakes of Monday on a page for Finance:

                ```lesson
                stages
                ```

                **Try it:** press one stage after the other, and let something go wrong there. Press it again to repair it. Which mistakes change the number, and which don't?

                **How to read it:** the page is at the end, but the mistake can be in any stage before it. That's why every stage has its own questions, and why you ask them *before* you build.

                ## The undercurrents

                The stages are the way of the data. The undercurrents are things that you need in all five of them:

                - **Security**: give people only the access they need, keep passwords out of code, protect personal data.
                - **Data management**: know what data you have: owners, definitions, quality, history (lineage), privacy.
                - **DataOps**: monitoring, alerts and incident response for data, so you find problems before Finance does.
                - **Data architecture**: designing the whole system around trade-offs: cost, speed, flexibility.
                - **Orchestration**: running jobs in the right order, on a schedule, with retries.
                - **Software engineering**: tests, version control, code review, clean code. A pipeline is software.
            """),
            "quiz": [
                {"id": "q1", "q": "At midnight, the app team renames a column in the bets table, and your nightly pipeline breaks. Which stage's questions should you have asked earlier?",
                 "options": ["Serving: who reads the dashboard, and at what time do they need it?",
                             "Generation: who owns the source, and who tells us about changes?",
                             "Transformation: which rules turn a bet into revenue, and who has agreed to them?",
                             "Storage: how much data is there, and how fast does it grow?"],
                 "answer": 1,
                 "explain": "The change happened in the source system. Knowing who owns it, and agreeing how they announce changes, is a generation-stage question. Later you'll formalize this with data contracts.",
                 "nudge": "Where did the change happen?"},
                {"id": "q2", "q": "A model predicts which players may stop playing, and every morning the scores are sent back into the CRM so the support team can contact them. Which stage is that?",
                 "options": ["Ingestion, because data moves from one system into another",
                             "Transformation, because the model calculates new values",
                             "Serving, in the form of reverse ETL",
                             "Generation, because the scores are new data"],
                 "answer": 2,
                 "explain": "Sending processed data back into an everyday business tool is reverse ETL, a form of serving.",
                 "nudge": "The data has already been processed. Now someone is using it."},
                {"id": "q3", "q": "Analysts run heavy reports directly on the app's production database, and placing a bet becomes slow for players. What's the best fix?",
                 "options": ["Buy a bigger database server, so there's enough power for both",
                             "Copy the data into a separate storage for reports",
                             "Only run reports at night and hope",
                             "Add an index for every query that the analysts run often"],
                 "answer": 1,
                 "explain": "The production database is built for the app. Analytics belongs on a copy. This is why ingestion exists at all.",
                 "nudge": "Who is the production database really for?"},
                {"id": "q4", "q": "The load job must start only after the extract job finishes, run every night at 03:00, and retry three times if it fails. Which undercurrent is that?",
                 "options": ["Orchestration", "Data management", "Security", "Data architecture"],
                 "answer": 0,
                 "explain": "Order, schedules and retries are what orchestration handles. In Level 6 you'll do it with Airflow.",
                 "nudge": "It's about running jobs in the right order and at the right time."},
                {"id": "q5", "q": "Finance and Marketing report different revenue for the same month. Marketing includes cancelled bets. Which undercurrent failed?",
                 "options": ["DataOps: nobody tested the two reports before they went out",
                             "Security: Marketing could see bets that it shouldn't see",
                             "Data management: nobody defined \"revenue\"",
                             "Orchestration: the two reports ran at different times"],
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

                **For the next days:** when you restart your computer, the database goes off. Start Docker Desktop, wait until it says *Engine running*, and type `docker compose up -d` again. Your data is still there, because it's in the volume.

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

                - **Untracked files** are new files that Git hasn't saved yet. `docker-compose.yml` belongs there: it has no password in it. Leave it there for now. You'll save it in task 1.G, when you have more work to save.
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

                Three short questions about what you just built: why a container, why a volume, and why `.env` stays out of Git. A wrong answer costs nothing. Read the tip and try again.

                ## Step 8. Run the checks

                Press **Run checks** below. The game reads your files and connects to your database. It never changes anything. If a check fails, its message tells you what to fix.

                Did a program show you an error? [Paste the message here](#error), and the game tells you what it means. And if something doesn't start at all, open **Help** in the sidebar: the setup doctor checks your computer.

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
                 "options": ["Queries run faster in a container, because nothing else runs in there",
                             "The whole setup is in one file, and you can delete it without leftovers",
                             "PostgreSQL can't be installed on Windows without a container around it",
                             "The container keeps the password safe, so nobody else can log in to the database"],
                 "answer": 1,
                 "explain": "`docker-compose.yml` is the setup, written down. A new colleague runs one command and gets exactly your database. A Windows install is done by hand, and every laptop ends up a little different.",
                 "nudge": "Think about a new colleague who needs the same database tomorrow."},
                {"id": "volume", "q": "What would you lose if `docker-compose.yml` had no volume?",
                 "options": ["Nothing: Docker keeps the data of every container until you delete the image",
                             "All the tables and rows, as soon as the container is removed (for example by `docker compose down`)",
                             "The user and the password, so you'd have to choose new ones after each restart",
                             "The port, so DBeaver and your scripts couldn't connect"],
                 "answer": 1,
                 "explain": "Without a volume, the data lives inside the container, and it's deleted with it. The volume keeps the data outside, so a new container finds it again.",
                 "nudge": "Where is the data stored when there's no volume? And what happens to that place when the container is removed?"},
                {"id": "secret", "q": "Why must `.env` never go into Git?",
                 "options": ["Git can't store files whose name starts with a dot, so the commit would fail",
                             "It would make `git status` slow",
                             "It holds the password, and Git never forgets a file that was committed",
                             "Docker can't read files that Git tracks, so the database wouldn't start anymore"],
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
        *PYTHON_TASKS,  # 1.P1 to 1.P3: Python from zero
        # ------------------------------------------------------------------ 1.3
        {
            "id": "1.3",
            "type": "field",
            "title": "The first players",
            "skill": "Python",
            "xp": 70,
            "coffee": 3,
            "story": [
                ("lena", "Our database is empty. We can't copy real players, because that's personal data and it's protected by law. So we'll generate fake players that look real."),
                ("lena", "Write a Python script for it. Make the data realistic. If the fake data is too perfect, it will hide the bugs that real data finds."),
            ],
            "body": md("""
                You'll write your first **data generator**: a Python script that invents 1,000 realistic players and saves them in your database. Everything you build later uses this data.

                You know most of this Python already: functions, loops and chance are from the last three tasks. New is the part that talks to a database. Read each piece of code before you paste it: the comments explain what it does.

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

                ## Step 1. Is everything on?

                **Python:** in the VS Code terminal, the line should start with `(.venv)`. If it doesn't, turn the project's Python on:

                ```
                .\\.venv\\Scripts\\Activate.ps1
                ```

                The libraries that this script needs (`faker`, `psycopg` and `python-dotenv`) are already in there.

                **Your database:** in the same terminal, type `docker compose ps`. *You should see* a line with `db`, like in task 1.2. An empty list or an error means that it's off, for example because you restarted your computer. Then start Docker Desktop, wait until it says *Engine running*, and type `docker compose up -d`.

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

                - `os.environ` is a dictionary, like a bet in task 1.P2. It has your settings in it, and `os.environ["POSTGRES_DB"]` takes one of them out.
                - `os.getenv("POSTGRES_PORT", "5432")` looks for a setting too, but it has a plan B: if there's no `POSTGRES_PORT`, it takes `5432`. It's the same idea as `.get(status, 0)` in task 1.P2.
                - `psycopg.connect(host=…, port=…)` is one long call with one value in each line. A name in front, like `host=`, says which value it is. `localhost` means "this computer": your database runs right here.
                - Without `connect_timeout`, a script can wait for minutes when the database isn't running, and it looks frozen.
                - You'll copy this `connect()` into your later scripts too.

                **Try it already.** Save the file, and run it in the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

                ```
                python generator/generate.py
                ```

                *You should see* nothing at all, only a new line to type in. That's good: Python can read the file, and it has found all the libraries. `connect()` is only described so far, and nobody calls it. Do you see an error? It's easy to find now, while the file is short. [Paste it here](#error).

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

                - Three quotes `\'\'\'` start a text that goes over many lines. For Python, all this SQL is just a text. Only the database can read it.
                - `--` starts a comment in SQL, like `#` in Python.
                - After the name of each column comes its **type**: `integer` is a whole number, `text` is a text, and `timestamptz` is an exact moment, no matter which time zone you're in.
                - `NOT NULL` means that this value can't be missing. **NULL** is the word for an empty value in SQL, a bit like `None` in Python. `UNIQUE` means that no value can be there twice.
                - `DROP TABLE IF EXISTS` deletes the old table first. That's why you can run the script again and again without duplicates.
                - `CASCADE` also removes things that depend on the table (you'll have those in task 1.5).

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

                It looks long, but it's your `make_player` from task 1.P3, with three more columns. The loop is in the function now, so one call makes all the players.

                `fake.user_name()` invents a name like `jsmith`. Faker repeats itself sooner or later, so the player's number at the end keeps every name different.

                - `f"player{player_id}@{fake.free_email_domain()}"` builds the email. `fake.free_email_domain()` gives the part after the `@`, like `gmail.com`.
                - `min(now, …)` takes the earlier of two moments. Somebody who signed up yesterday can't have a change in 60 days, so the date never goes past this moment.
                - `rows.append((…))` has two pairs of round brackets. The outer pair belongs to `append`, and the inner pair makes the tuple: one player.

                **Try it.** Save the file, and make two players, without the database. This runs in the same terminal, in the project folder:

                ```
                python -c "from generator.generate import *; print(make_players(2))"
                ```

                `python -c` runs the code between the quotes, without a file. This one takes everything from your `generate.py`, and calls your function.

                *You should see* one long line with two players in it. It starts like this, with other values:

                ```
                [(1, 'jsmith1', 'player1@gmail.com', 'Malta', 'organic', datetime.datetime(2025, 12, 3, …
                ```

                It says `name 'make_players' is not defined`? Then the file isn't saved yet.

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

                - `with connect() as conn:` opens the connection, and closes it at the end of the block, even after an error.
                - `cur` is a **cursor**. Think of a waiter: the connection is the open door to the database, and the cursor carries your SQL inside and brings the answer back. `cur.execute(…)` sends one SQL command.
                - `executemany` runs the same `INSERT` for every player in the list.
                - The `%s` are **placeholders**: psycopg fills in the values safely. Never put values into SQL with an f-string.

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

                The game looks into the same table, and draws what your script has made:

                ```mydata
                players
                ```

                **How to read it:** the countries are uneven, because of your `WEIGHTS`. The channels have no weights, so they're nearly the same. The months go up and down a little, and that's only chance. (The first and the last bar can be shorter, because they're often only a part of a month.)

                **Try it:** run your script once more, and come back to this window. Every player is a new person, and the picture still has nearly the same shape. That's what weights do: chance decides about one player, and you decide about all of them together.

                ## Step 8. Run the checks

                Press **Run checks**. Every check tells you what it looked at, and what to fix if it failed.

                Did a program show you an error? [Paste the message here](#error), and the game tells you what it means. And if something doesn't start at all, open **Help** in the sidebar: the setup doctor checks your computer.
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
                ## Two kinds of work

                The same table of bets is used in two very different ways. Press the buttons, and look at how many rows the database needs:

                ```lesson
                rows
                ```

                - The first three are the work of the app. A few rows at a time, very fast, for thousands of players at once. This is **OLTP** (online transaction processing). "Transaction" means one small piece of business here, like placing a bet.
                - The last one is a question about the business. It reads nearly everything, and adds it up. This is **OLAP** (online analytical processing).

                You can ask OLAP questions in an OLTP database, and at first it works. But with more and more bets, the reports make the app slow for everyone. That's why data teams copy the data out, into a database that's made for questions: a **warehouse**. You'll build one in Level 3.

                ## All or nothing

                Anna takes €50 out of her wallet. The app has to write two lines. What if the server stops between them? Run it, then pull the plug. After that, do the same **with a transaction**:

                ```lesson
                crash
                ```

                **How to read it:** everything between `BEGIN` and `COMMIT` belongs together. The database saves all of it, or nothing. You've used this already: in task 1.3, `with connect() as conn:` puts your whole script into one transaction. So after an error in the middle, nothing is half done.

                This is the first of four promises that an OLTP database makes. Their first letters make the word **ACID**:

                | promise | what it means |
                |---|---|
                | **A**tomicity | all or nothing, as in the picture |
                | **C**onsistency | the rules always hold, like `NOT NULL` and `UNIQUE` in your `players` |
                | **I**solation | two transactions at the same time don't see each other's unfinished work |
                | **D**urability | after `COMMIT`, it's saved, even if the power goes off a second later |

                ## Your copy gets old

                Now the part that Sam warned you about. Your script has copied the bets at 12:00, and the app goes on. You don't want to copy 100,000 rows again every time, only **what has changed**. But how does your script find that out?

                ```lesson
                copying
                ```

                **Try it,** in this order:

                1. Press **A player bets**, **A match ends** and **Copy the changes**. Your script looks at `placed_at`. Which bet does it miss?
                2. Press `updated_at` at the top. The picture plays the same day again, and this time your script looks at the other column.
                3. Press **Sam repairs a bet**, and copy the changes once more. What does `updated_at` miss?
                4. Press **the change log** at the top.

                **How to read it:** `placed_at` finds only new bets. `updated_at` also finds the old ones that have changed, but only if the app sets it *every* time. The **change log** is a list that the database writes for itself, and every change is in there, even Sam's. To read it is called **CDC** (change data capture). It's the safest way, and also the one with the most work. You'll use `updated_at` and meet CDC in Level 3.

                ## Overwrite, or write a new row?

                When bet 2 was won, the word `open` was gone. This is called **update in place**. An app can also do it in another way, and add a new row for every change. This is called **append-only**:

                | bet_id | status | changed_at |
                |---|---|---|
                | 2 | open | 09:30 |
                | 2 | won | 13:00 |

                Now you can see the whole story of the bet. But there's a price: the table grows with every change, and bet 2 is there twice. Anyone who wants to know how it stands *now* has to find the newest row first.

                ## When the table itself changes

                Apps change, and so do their tables: a new column, another name, cents instead of euros. The app team usually isn't thinking about you when they do it. Two things protect you: an agreement about what stays the same (a **data contract**), and checks that fail loudly instead of quietly loading bad data.
            """),
            "quiz": [
                {"id": "q1", "q": "Bets change status in place: open → won. Next week you want to copy only the bets that changed since your last copy. What must the source reliably have?",
                 "options": ["An index on `bet_id`, so that you can find each bet quickly",
                             "A column `updated_at` that's set on every change (or access to its change log)",
                             "A column `placed_at`, so that you can take the newest bets",
                             "A column `status`, so that you can take only the settled bets"],
                 "answer": 1,
                 "explain": "Without updated_at, or CDC from the database log, an update in place leaves no trace you can query. This is the base of incremental loading in Level 3.",
                 "nudge": "How would you know which rows changed?"},
                {"id": "q2", "q": "Which of these queries is OLAP-style?",
                 "options": ["Get the name, the country and the balance of player 4411",
                             "Mark bet 90210 as cancelled",
                             "Total GGR per country and month",
                             "Insert one deposit of 50 euros for player 4411"],
                 "answer": 2,
                 "explain": "Scanning and aggregating a lot of history is analytical work. The others touch one row each, which is OLTP.",
                 "nudge": "Which one reads millions of rows?"},
                {"id": "q3", "q": "Instead of updating the status in place, the app inserts a new row for every status change. What do you gain, and what does it cost?",
                 "options": ["You gain speed for every reader, and it costs nothing but a little disk space",
                             "You gain the full history, but readers must find the latest row",
                             "You gain smaller tables, but you lose what happened before today",
                             "Nothing: an update does the same thing inside the database"],
                 "answer": 1,
                 "explain": "Append-only keeps every version, which is great for audits and for rebuilding the past. But every query must pick the latest row per bet first. You'll learn a good way to do that later in this level, in task 1.8.",
                 "nudge": "More rows means more history."},
                {"id": "q4", "q": "The app team quietly changes `stake` from whole cents (integer) to euros (decimal). What's the most durable fix?",
                 "options": ["Divide by 100 in your query",
                             "Agree on a data contract, and add a check that fails loudly",
                             "Stop using the column `stake`, and calculate it from the payout and the odds",
                             "Ask the analysts to remember it"],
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
            "skill": "Python",
            "xp": 90,
            "coffee": 4,
            "story": [
                ("maya", "Hi, I'm Maya, Head of Finance. Lena told me you're building a copy of our data. I need it to look like the real business: games, bets, deposits, withdrawals."),
                ("maya", "At least a year of history and a hundred thousand bets. And please: if a bet points to a player who doesn't exist, I *will* find it. Finding things is my job."),
            ],
            "body": md("""
                Add three tables to your generator: **games**, **bets** and **transactions**. The new idea here is the **foreign key**: a rule that makes it impossible to save a bet for a player or a game that doesn't exist.

                You'll extend `generator/generate.py` from task 1.3, so open it in VS Code. In steps 1 to 4 you add code **above** the line `def main():`. In step 5 you replace `main()` itself.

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
                | placed_at | timestamptz | when the bet was placed: never before the player signed up |
                | settled_at | timestamptz | when the result was known. **Empty (NULL) only for open bets** |
                | updated_at | timestamptz | the last change: never before placed_at or settled_at |

                **transactions**: at least 1,000

                | column | type | rule |
                |---|---|---|
                | transaction_id | integer | primary key |
                | player_id | integer | foreign key → players |
                | amount | numeric(10,2) | more than 0 |
                | type | text | `deposit`, `withdrawal` or `bonus` |
                | created_at | timestamptz | when it happened: never before the player signed up |

                ## Step 1. Describe the tables

                Like `CREATE_PLAYERS`, but with three tables:

                ```python
                CREATE_TABLES = '''
                DROP TABLE IF EXISTS transactions, bets, games CASCADE;   -- start from zero on every run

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
                '''
                ```

                - `REFERENCES players (player_id)` is the foreign key. A bet points to a player and a game, so those two tables must exist **before** `bets`.
                - `CHECK (...)` is a rule the database checks on every insert.
                - `DEFAULT 0` is the value that a column gets when nobody gives one. `settled_at` has no `NOT NULL`, because an open bet has no result yet.
                - `numeric(10,2)` is a number with up to 10 digits, and 2 of them stand after the point.
                - Money is `numeric`, never `float`: floats can't store 0.10 exactly, and over 100,000 bets the cents go missing.

                ## Step 2. Make the games

                Here are the first four. **Your turn:** add at least 16 more games, and continue the numbers: 5, 6, 7… Some ideas: *Champions League, La Liga, Roland Garros, NBA, Lucky Sevens, Viking Reels, Blackjack Pro.*

                ```python
                GAMES = [
                    # game_id, name, category, min_stake
                    (1, "Premier League", "football", 1.00),
                    (2, "Dragon Gold", "slots", 0.10),
                    (3, "Wimbledon", "tennis", 1.00),
                    (4, "Royal Roulette", "roulette", 0.50),
                ]
                GAME_WEIGHTS = [1 + 30 // game[0] for game in GAMES]   # the first games are the most popular
                ```

                The last line is a **list comprehension**: a whole loop in one line. It does the same as an empty list, a `for` and an `append`. For every game, it takes `game[0]`, the game's number, and makes a weight out of it. `//` divides and drops the rest. So game 1 gets the weight 31, game 2 gets 16, and game 20 gets only 2.

                ## Step 3. Make a bet

                This is the tricky part. The order matters: **decide the result first, then the money**. Read the comments from top to bottom:

                ```python
                def make_bet(bet_id, players, now):
                    player = random.choice(players)
                    player_id, registered = player[0], player[5]       # the 1st and the 6th value of a player
                    game_id, name, category, min_stake = random.choices(GAMES, weights=GAME_WEIGHTS)[0]

                    # Mostly small stakes, a few big ones, and never less than the game allows.
                    stake = max(min_stake, round(random.lognormvariate(1.0, 0.9), 2))

                    # A moment between the sign-up and now. The ** 2 makes early moments more likely:
                    # players bet a lot when they're new, and less later.
                    placed = registered + (now - registered) * random.random() ** 2

                    r = random.random()                                 # a random number between 0 and 1
                    if r < 0.08:                                        # 8%: still waiting for the result
                        return (bet_id, player_id, game_id, stake, 0, "open", placed, None, placed)

                    settled = min(now, placed + timedelta(hours=random.uniform(1, 72)))
                    if r < 0.10:                                        # 2%: cancelled, the stake goes back
                        return (bet_id, player_id, game_id, stake, 0, "cancelled", placed, settled, settled)

                    # All the others are won or lost. High odds pay more, but they win less often.
                    odds = random.uniform(1.2, 5.0)
                    if random.random() < 0.95 / odds:
                        return (bet_id, player_id, game_id, stake, round(stake * odds, 2), "won", placed, settled, settled)
                    return (bet_id, player_id, game_id, stake, 0, "lost", placed, settled, settled)
                ```

                - **`game_id, name, category, min_stake = …`** takes a game apart: four values, four names, in the same order.
                - **`random.lognormvariate(1.0, 0.9)`** is one more way to make a random number. Most of its numbers are small, around 3, and once in a while there's a big one. That's how real people bet. You don't have to remember the name.
                - **`max(min_stake, …)`** takes the bigger of the two numbers. So a stake of 0.40 becomes 1.00 in a game that needs at least 1.00.
                - **`None`** in an open bet means "no value yet". In the database it becomes an empty field, `NULL`.
                - **Each `return` gives one row.** Its values are in the same order as the columns of `bets`. The first `return` that Python reaches ends the function.
                - **`0.95 / odds` is how a betting company earns money.** With odds of 2, a fair game would win 50% of the time. Here it wins 47.5%. So players get back about 95% of what they stake, and Playline keeps about 5%. That share is called the **margin**.
                - **A foreign key can't see time.** It checks that the player exists, not that they had already signed up when they placed the bet. That rule is your job, and it's why `placed` starts from `registered`.

                **Try it.** Save the file, and make one bet, without the database. In the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

                ```
                python -c "from generator.generate import *; print(make_bet(1, make_players(3), datetime.now(timezone.utc)))"
                ```

                *You should see* one bet with nine values, like this one:

                ```
                (1, 2, 1, 4.55, 14.82, 'won', datetime.datetime(2026, 5, 25, 13, 49, …
                ```

                **How to read it:** bet 1, from player 2, on game 1. The stake was 4.55 and the payout 14.82, so it's `won`. After that come the three moments. Press the **up arrow** and **Enter** to run it a few more times: most of the bets are `lost`, with a payout of 0.

                ## Step 4. Make a transaction

                **Your turn.** Write the function `make_transaction(transaction_id, players, now)`. It uses the same ideas as `make_bet`, but it's much shorter. It returns one row with five values, in this order:

                | value | how to get it |
                |---|---|
                | transaction_id | you get it from outside, like `bet_id` |
                | player_id | pick a random player, like in `make_bet` |
                | amount | `round(random.uniform(5, 500), 2)` |
                | type | `random.choices(["deposit", "withdrawal", "bonus"], weights=[60, 30, 10])[0]` |
                | created_at | a moment between the sign-up and now, all equally likely: the same line as `placed`, but without the `** 2` |

                **Try yours,** in the same terminal:

                ```
                python -c "from generator.generate import *; print(make_transaction(1, make_players(3), datetime.now(timezone.utc)))"
                ```

                *You should see* five values in the order of the table, like this:

                ```
                (1, 2, 277.73, 'deposit', datetime.datetime(2026, 3, 11, 1, 6, …
                ```

                `None`? Then your function has no `return` yet.

                ## Step 5. Put it together

                Replace your whole `main()` with this one. Keep the last two lines of the file (`if __name__ == "__main__":` and `main()`) as they are.

                ```python
                def main():
                    now = datetime.now(timezone.utc)
                    players = make_players(1000)
                    bets = [make_bet(i, players, now) for i in range(1, 100_001)]     # ids 1 to 100,000
                    transactions = [make_transaction(i, players, now) for i in range(1, 2001)]

                    with connect() as conn:          # all or nothing: if one step fails, nothing is saved
                        with conn.cursor() as cur:
                            cur.execute(CREATE_PLAYERS)
                            cur.execute(CREATE_TABLES)
                            cur.executemany("INSERT INTO players VALUES (%s, %s, %s, %s, %s, %s, %s)", players)
                            cur.executemany("INSERT INTO games VALUES (%s, %s, %s, %s)", GAMES)
                            with cur.copy("COPY bets FROM STDIN") as copy:
                                for bet in bets:
                                    copy.write_row(bet)
                            cur.executemany("INSERT INTO transactions VALUES (%s, %s, %s, %s, %s)", transactions)
                    print(f"Inserted {len(players)} players, {len(GAMES)} games, {len(bets)} bets, {len(transactions)} transactions")
                ```

                - **`100_001`** is just the number 100001. The `_` makes it easier to read, and Python ignores it.
                - **Why this order?** Players and games go in first. If you save the bets before them, the foreign keys refuse every bet.
                - **Why `COPY` for the bets?** `executemany` sends rows in small groups, which is slow for 100,000 of them. `COPY` streams them all at once: it's the fastest way to load data into Postgres.

                ## Step 6. Run it

                In the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

                ```
                python generator/generate.py
                ```

                *You should see,* after a few seconds: `Inserted 1000 players, 20 games, 100000 bets, 2000 transactions` (with your own number of games). An error? Read its last line, or [paste all of it here](#error). Then fix it, and run the script again. Nothing was saved, so nothing can be half done.

                ## Step 7. Look at the business

                Open an SQL editor in DBeaver and run these two queries. Don't worry if you can't read them yet: SQL starts in the next task. How much does the house keep?

                ```sql
                SELECT round(100 * (sum(stake) - sum(payout)) / sum(stake), 2) AS margin_pct
                FROM bets
                WHERE status IN ('won', 'lost');
                ```

                *You should see:* a number near 5. It's different on every run, because luck is part of the business. Between 2 and 20 is fine.

                And which games are the most popular?

                ```sql
                SELECT g.name, count(*) AS bets
                FROM bets b
                JOIN games g ON g.game_id = b.game_id
                GROUP BY g.name
                ORDER BY bets DESC;
                ```

                *You should see:* your game number 1 at the top, with many more bets than the games at the bottom.

                The game looks into the same four tables, and draws them with your foreign keys:

                ```mydata
                bets
                ```

                **How to read it:** a bet only knows two numbers, `player_id` and `game_id`. The names are in the other tables. Press **Take another bet** a few times, and follow the numbers with the same colour. In task 1.S3, you'll do this in SQL, for all bets at once. It's called a **join**.

                The bars at the end show how Playline earns money. After 10 bets, luck decides, and Playline can even lose. After all of them, about €5 of every €100 stay. That's the margin from step 3. So a number that comes from only a few bets says very little.

                ## Step 8. Try to break it

                Maya will look for bets from players who don't exist. So try to save one, in the same SQL editor:

                ```sql
                INSERT INTO bets VALUES (999999, 999999, 1, 5.00, 0, 'open', now(), NULL, now());
                ```

                *You should see* an error: `insert or update on table "bets" violates foreign key constraint "bets_player_id_fkey"`, and then `Key (player_id)=(999999) is not present in table "players"`. That's good news: the database refused the bet, and nothing was saved. Now nobody can make this mistake, not even you.

                ## Step 9. Run the checks

                Press **Run checks**. If a rule is broken, the message tells you by how many rows.

                Did a program show you an error? [Paste the message here](#error), and the game tells you what it means. And if something doesn't start at all, open **Help** in the sidebar: the setup doctor checks your computer.
            """),
            "objectives": [
                "**Step 1:** `games`, `bets` and `transactions` exist, with primary keys, foreign keys and money as `numeric`.",
                "**Step 2:** at least 20 games in 3 or more categories.",
                "**Step 3:** 100,000 bets or more, over at least 300 days, with all four statuses. Stakes, payouts and `settled_at` follow the rules, and the margin is 2–20%.",
                "**Step 4:** at least 1,000 transactions.",
                "**Steps 3–4:** nothing happens before the player signed up.",
                "**Step 8:** you've seen the database refuse a bet from a player who doesn't exist.",
            ],
            "check": checks.bets_and_payments,
            "hints": [],
            "codex": {"title": "Keys, constraints and money", "text": md("""
                A **primary key** identifies one row. A **foreign key** makes a reference impossible to break. **UNIQUE**, **NOT NULL** and **CHECK** constraints stop bad data at write time, the cheapest place to stop it.

                Money is **numeric**, never float. Load lots of rows with **COPY** or batches, not one commit per row.

                **Margin** = (stakes − payouts) ÷ stakes on settled bets. The share the house keeps.
            """)},
            "debrief": [("maya", "I looked for bets from players who don't exist, and for bets placed before the sign-up. Nothing! And the margin is believable. Good. Now I have a question for you…")],
        },
        *WARMUP,  # 1.S1 to 1.S3: SQL from zero
        GIT_TASK,  # 1.G: the first commit, and a branch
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

                ## One new tool: a query inside a query

                For the time window, you need "the newest `placed_at` in the table". That's a question of its own, so it gets a small `SELECT` in round brackets, called a **subquery**. Postgres answers it first, and puts the answer in its place. Try it with players: who signed up in the last 7 days of your data?

                ```sql
                SELECT count(*) AS new_players
                FROM players
                WHERE registered_at > (SELECT max(registered_at) FROM players) - interval '7 days';
                ```

                *You should see* one small number, often around 10.

                **How to read it:** first run only the part in the brackets, without them: `SELECT max(registered_at) FROM players`. It gives one moment. `interval '7 days'` is a length of time, like `timedelta(days=7)` in Python, and you can take it away from a moment. So the `WHERE` keeps everybody who signed up after "newest moment minus 7 days".

                ## How to approach it

                Detectives don't guess, they test. Fix **one bug at a time**, and check the numbers after each fix.

                1. **Run the old query** in DBeaver and write down Malta's GGR. That's your "before" number.
                2. **Count rows, not money.** How many bets does Malta have in the window? Compare with the old query's `bet_count`. If the old number is much bigger, the joins are multiplying rows: press **Watch it run** on the old query, and look at what happens to a single bet. Remove the table you don't need, and watch the count drop.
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
            "sql": {"file": "sql/1.7_ggr.sql", "watch": True, "columns": ["country", "ggr", "bet_count"]},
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
                 "options": ["The status filter was missing, so open and cancelled bets were counted, too",
                             "The join to `transactions` repeated every bet once per transaction (fan-out)",
                             "`now()` made the window longer than the 30 days that Maya wanted",
                             "The inner join left out the players without any bets"],
                 "answer": 1,
                 "explain": "5 bets × 3 transactions = 15 rows. Every extra join to a one-to-many table multiplies the rows, so counts and sums grow. That's **fan-out**.",
                 "nudge": "The missing status filter adds a few bets. Something else multiplies them. Which table did you remove?"},
                {"id": "leftjoin", "q": "Your query starts `FROM players` and uses a `LEFT JOIN`. What does that fix?",
                 "options": ["It removes bets that are there twice, because each player comes only once",
                             "It makes the query faster, because it starts with the smaller table",
                             "Countries with players but no bets in the window still appear, with GGR 0",
                             "It filters out the open bets, because they have no payout yet"],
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

                ## Step 1. Meet the window function

                `GROUP BY` squeezes many rows into one. But Daniel needs both: each player on their own row, **and** numbers about the whole country (a rank, a share). A **window function** can do that. It keeps every row, and adds a number that it calculates from a group of rows.

                Try it with games first. In your SQL editor in DBeaver:

                ```sql watch
                WITH per_game AS (
                    SELECT g.category, g.name, count(*) AS bets
                    FROM bets b
                    JOIN games g ON g.game_id = b.game_id
                    GROUP BY g.category, g.name
                )
                SELECT category, name, bets,
                       ROW_NUMBER() OVER (PARTITION BY category ORDER BY bets DESC, name) AS place,
                       SUM(bets) OVER (PARTITION BY category) AS category_bets
                FROM per_game
                ORDER BY category, place;
                ```

                *You should see* something like this, with your own games and numbers:

                | category | name | bets | place | category_bets |
                |---|---|---|---|---|
                | football | Premier League | 20,410 | 1 | 29,650 |
                | football | La Liga | 5,280 | 2 | 29,650 |
                | football | Serie A | 3,960 | 3 | 29,650 |
                | slots | Dragon Gold | 10,520 | 1 | 18,300 |
                | slots | Viking Reels | 7,780 | 2 | 18,300 |

                **How to read it:**

                - Every game still has its own row.
                - `OVER` means "calculate this over a group of rows". `PARTITION BY category` says which group: the games of the same category.
                - `ROW_NUMBER()` counts 1, 2, 3… in the order you give it, and starts again from 1 in the next category.
                - `SUM(bets) OVER (…)` is the total of the whole category. It's the same on every row of that category.

                ## Step 2. Turnover per player

                Now Daniel's list, in the same three layers: first add up, then rank, then keep the top. Start with one row per player:

                1. Join `players` to `bets`, and keep only settled bets (`won` or `lost`).
                2. `GROUP BY` the player's country, id and username.
                3. The sum of their stakes is the `turnover`.

                *You should see* one row per player.

                ## Step 3. Rank and share

                Put your query from step 2 into a `WITH` block, as in the example. In the next `SELECT`, keep the player's columns and add two new ones:

                - the **rank** in the country: the highest turnover first, and for the same turnover the lower `player_id` first
                - the **share**: 100 × the player's turnover ÷ the total turnover of their country

                *You should see* one row per player again. Check one country: its ranks start at 1, and all its shares together make 100.

                ## Step 4. Keep the top three

                Now put step 3 into a `WITH` block too. Two blocks look like this, with a comma between them and only one `WITH`:

                ```sql
                WITH totals AS (
                    -- your query from step 2
                ),
                ranked AS (
                    -- your query from step 3, reading FROM totals
                )
                SELECT …
                FROM ranked
                WHERE …
                ```

                In the last `SELECT`, keep only the ranks 1 to 3, round the numbers, and name the columns exactly as in the table at the top.

                **Why a third layer?** `WHERE` runs *before* window functions, so inside step 3 it can't see the rank yet. In the next layer, the rank is a normal column.

                *You should see* three rows for each country.

                ## Step 5. Save it and run the checks

                Save your query in VS Code as `sql/1.8_top_players.sql`. Then press **Run checks**.
            """),
            "objectives": [
                "**Step 1:** you've run the example, and you can say what `place` and `category_bets` mean.",
                "**Steps 2–4:** `sql/1.8_top_players.sql` returns the top three players of every country, with their turnover, share and rank.",
                "**Step 4:** you've answered the two questions.",
            ],
            "sql": {"file": "sql/1.8_top_players.sql", "watch": True, "columns": ["country", "player_id", "username", "turnover", "share_pct", "rank_in_country"]},
            "check": checks.top_players,
            "questions": [
                {"id": "top_share", "kind": "number", "unit": "%", "placeholder": "e.g. 4.25",
                 "q": "Daniel said: \"2% is normal, 20% from one person worries me.\" What's the **highest** `share_pct` in your result?",
                 "answer_fn": checks.highest_share, "tolerance": 0.011,
                 "explain": "Now look at the country. In a small market, a few players make most of the turnover, so losing one of them hurts. And for Daniel, a high share is the first place to look for somebody who bets more than they can afford.",
                 "nudge": "Add `ORDER BY share_pct DESC` to your finished query. The answer is in the first row."},
                {"id": "filter_first", "q": "A colleague keeps the top three players first, and calculates the shares in the next step. What's wrong with their result?",
                 "options": ["Nothing: the order of the steps doesn't change the result of a window function",
                             "The shares are too high: the three players of each country add up to 100%",
                             "The shares are too low, because the other players are still part of the total",
                             "The ranks are wrong, because they're calculated again after the filter"],
                 "answer": 1,
                 "explain": "A window function only sees the rows that are still there. After the filter, the \"country\" is just three people. So calculate first, and filter last.",
                 "nudge": "After the filter, which rows does `SUM(turnover) OVER (PARTITION BY country)` still add up?"},
            ],
            "hints": [
                {"cost": 1, "text": "A window function gives you a normal number, so you can calculate with it: `100 * turnover / SUM(turnover) OVER (PARTITION BY country)`. And `ORDER BY` inside `OVER` can have two columns, separated by a comma, like in the example."},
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
            "skill": "Python",
            "xp": 200,
            "coffee": 6,
            "story": [
                ("system", "Friday, 16:45 · #incidents"),
                ("jonas", "🔴 Hi data team. I'm Jonas from QA. Our tests use your generator, and they fail randomly. Every time we run it, we get different data, so we can't compare the results."),
                ("jonas", "Same command, different players, different bets. We can't release on Monday like this."),
                ("lena", "I'll take the incident with you. We need the generator to be **deterministic**: same seed, same data, every single time."),
            ],
            "body": md("""
                A generator that gives **exactly** the same data every time is very useful: tests can be repeated, bugs can be reproduced, and benchmarks are fair. Such a program is called **deterministic**. Yours isn't, yet.

                ## Why does the data change?

                The code is the same on every run, so something **outside the code** must be different. In your generator, it's three things:

                | what | why it changes | the fix |
                |---|---|---|
                | `random` | every run starts from another random point | `random.seed(42)`: the same start gives the same numbers, in the same order |
                | Faker | it has random numbers of its own | `Faker.seed(42)` |
                | `datetime.now()` | the clock never stops | one fixed date for the whole script |

                The number 42 is called the **seed**. Any number works, as long as it's the same one.

                ## Step 1. Give your script options

                QA wants to choose the seed and the size without changing your code. Python's `argparse` reads such options from the command line. In `generator/generate.py`, add `import argparse` at the top. Then put this at the start of `main()`:

                ```python
                    parser = argparse.ArgumentParser()
                    parser.add_argument("--seed", type=int, default=42)
                    parser.add_argument("--players", type=int, default=5000)
                    parser.add_argument("--bets", type=int, default=100_000)
                    parser.add_argument("--as-of", default="2026-11-30")      # the day your data ends
                    args = parser.parse_args()
                ```

                Now `args.players` is the number that comes after `--players`, or 5000 if nobody gives one. Use the options below: `args.players` instead of `1000`, and `args.bets + 1` instead of `100_001`.

                **How to read it:** the parser is a list of the options that your script knows. Each `add_argument` adds one: its name, `type=int` for "this is a whole number", and `default` for "take this one if nobody says anything". `parse_args()` reads what stands behind the script's name in the terminal.

                **Try it.** `argparse` writes a help text for you. In the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

                ```
                python generator/generate.py --help
                ```

                *You should see* your four options, and nothing goes into the database:

                ```
                usage: generate.py [-h] [--seed SEED] [--players PLAYERS] [--bets BETS] [--as-of AS_OF]
                ```

                ## Step 2. Fix the random numbers

                Directly under `args = parser.parse_args()`, before anything random happens:

                ```python
                    random.seed(args.seed)
                    Faker.seed(args.seed)
                ```

                ## Step 3. Stop the clock

                Replace the line `now = datetime.now(timezone.utc)` in `main()` with a fixed moment:

                ```python
                    now = datetime.fromisoformat(args.as_of).replace(tzinfo=timezone.utc)
                ```

                It turns the text `2026-11-30` into a date. (In Python, the dash in `--as-of` becomes an underscore: `args.as_of`.)

                Is that the only place that looks at the clock? Press **Ctrl+F** in VS Code and search for `now(`. **Your turn:** make every place you find use the same fixed `now`. `make_bet` shows you how: it gets `now` from outside.

                ## Step 4. Test it yourself

                Don't let the incident channel find out for you. In the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

                ```
                python generator/generate.py --seed 42 --players 5000 --bets 100000
                ```

                Then run this in DBeaver, and write down the four values:

                ```sql
                SELECT count(*) AS bets,
                       sum(stake) AS stakes,
                       (SELECT string_agg(username, ', ' ORDER BY player_id) FROM players WHERE player_id <= 3) AS first_players,
                       max(placed_at) AS last_bet
                FROM bets;
                ```

                **How to read it:** `string_agg(username, ', ' …)` puts many texts into one, with a comma between them. Here it's the names of the first three players, from a small query of its own in round brackets, like in task 1.7.

                Run the generator **again**, and then the query. All four values must be exactly the same. If not, find the first one in this list that changed:

                | what changed | what to look for |
                |---|---|
                | `stakes` | `random.seed` is missing |
                | `first_players` | `Faker.seed` is missing, or it comes after `make_players` |
                | only `last_bet` | one more place still reads the real clock, or `random.seed` comes after `make_players` |

                ## More things that can change

                You don't have these two problems, but you'll meet them at work:

                - **Automatic ids** (`serial` or `identity` columns) keep counting after you empty a table with `TRUNCATE`. Your script sets the ids itself, so you're safe.
                - **A Python `set`** can have a different order on every run. Loop over a list, or over `sorted(...)`.

                **Team trust: 3 points.** A failed check in steps 2 and 3 of the incident, or a wrong answer in the review, costs one point. The points you keep become your score.
            """),
            "phases": [
                {"title": "Take a snapshot",
                 "text": "Work through steps 1 to 4 above. When two runs give you the same four values, press **Run checks**: the game saves a fingerprint of your data. This step costs no trust, so try it as often as you like.",
                 "check": checks.snapshot, "costs_heart": False},
                {"title": "Run it again",
                 "text": "In the VS Code terminal, run **exactly the same command** again: `python generator/generate.py --seed 42 --players 5000 --bets 100000`. Then run the checks. Every table must be identical, down to each id, name and timestamp.",
                 "check": checks.same_seed, "costs_heart": True},
                {"title": "Try a different seed",
                 "text": "Now change only the seed: `python generator/generate.py --seed 7 --players 5000 --bets 100000`. Then run the checks. Different data proves that your script really uses the option.",
                 "check": checks.new_seed, "costs_heart": True},
                {"title": "Post-incident review", "quiz": True,
                 "text": "The bug is fixed. Every incident ends with a short review: what happened, and what did we learn?"},
            ],
            "quiz": [
                {"id": "r1", "q": "Jonas asks: \"With a fixed seed, placed_at is still different between runs. Why?\"",
                 "options": ["Postgres changes timestamps a little when it saves them",
                             "The dates start from `now()`, and a seed doesn't stop the clock",
                             "Faker has its own random numbers, and it ignores the seed of `random`",
                             "A seed only works for whole numbers, and a timestamp isn't one"],
                 "answer": 1,
                 "explain": "The seed controls random numbers, not the clock. Anything that reads the current time, the network or the file system is an input you have to fix.",
                 "nudge": "What else is different between two runs, apart from randomness?"},
                {"id": "r2", "q": "A teammate runs your pipeline twice on the same input and gets different totals. Which property is missing?",
                 "options": ["Scalability: it should also work with a lot more data",
                             "Determinism: the same input should always give the same output",
                             "Durability: the results should survive a crash",
                             "Atomicity: it should do everything or nothing"],
                 "answer": 1,
                 "explain": "Determinism (together with idempotency, which you'll learn in Level 3) is what lets you trust a re-run.",
                 "nudge": "Same input, different output."},
                {"id": "r3", "q": "Why is reproducible test data so valuable for a data engineer?",
                 "options": ["It's faster to generate, because the computer already knows the numbers",
                             "Tests and benchmarks can compare runs exactly, and bugs can be reproduced",
                             "It looks more like the real data, so the reports are more realistic",
                             "It uses less disk space, because the same rows are saved only once"],
                 "answer": 1,
                 "explain": "When the input is fixed, any change in the output was caused by your code. That's how you know a fix really worked.",
                 "nudge": "Think about testing."},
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
