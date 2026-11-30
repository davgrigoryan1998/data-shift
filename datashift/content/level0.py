from ..checks import level0 as checks
from ._md import md

LEVEL = {
    "id": 0,
    "name": "Onboarding",
    "topic": "Your first day at Playline",
    "book": "Fundamentals of Data Engineering, Ch. 1",
    "stage": "Playline today: 12 people · 4,000 players",
    "blurb": "Welcome to Playline, a young online sportsbook and casino. Today you learn what a data engineer does, and you set up your laptop.",
    "missions": [
        {
            "id": "0.1",
            "type": "lore",
            "title": "What does a data engineer do?",
            "skill": "Foundations",
            "xp": 30,
            "coffee": 2,
            "story": [
                ("system", "Monday, 09:00 · #data-team"),
                ("lena", "Hi, and welcome to Playline! 👋 I'm Lena, I lead the data team. Well… right now the data team is me and you."),
                ("lena", "Players love our app, but we have a problem: nobody trusts our numbers. Finance has one revenue number, Marketing has another. That's why we hired you."),
                ("lena", "Before we touch anything, let's make sure you know what the job really is. Read this and answer a few questions."),
            ],
            "body": md("""
                ## The job in one sentence

                A **data engineer** builds and runs the systems that take raw data from where it is created and turn it into reliable information that other people can use: analysts, data scientists, dashboards and machine learning models.

                You usually don't decide *which* questions the business asks. You make sure the answers arrive **correct, on time and in one piece**.

                ## Upstream and downstream

                - **Upstream** are the people and systems that *create* data: the app developers, the payment provider, external APIs. You depend on them, and they can break your work without knowing it.
                - **Downstream** are the people who *use* data: analysts, the finance team, data scientists. They depend on you.

                A good data engineer talks to both sides. Many data problems start with a conversation that never happened.

                ## The data lifecycle: five stages

                1. **Generation**: where data is created (an app's database, sensors, APIs, files).
                2. **Storage**: where data is kept, at every step after that.
                3. **Ingestion**: moving data from the source into your data platform.
                4. **Transformation**: cleaning, joining and reshaping data so it becomes useful.
                5. **Serving**: giving data to people and systems: dashboards, ML models, other apps.

                ## Six undercurrents

                These matter at *every* stage: **security, data management, DataOps, data architecture, orchestration and software engineering**. You'll meet all of them in Level 1.

                ## Two styles of work

                The book describes two types. **Type A** (A for *abstraction*) data engineers use ready-made, managed tools and avoid building things they can buy. **Type B** (B for *build*) data engineers build their own systems when nothing on the market fits. Most teams mix both. Good engineers know when building is worth the cost.
            """),
            "quiz": [
                {"id": "q1", "q": "The revenue dashboard shows wrong totals because the data behind it has duplicate rows. Who usually owns fixing the pipeline that feeds it?",
                 "options": ["The analyst who built the dashboard", "The data engineer", "The developer who built the betting app", "The head of finance"],
                 "answer": 1,
                 "explain": "The analyst owns the question and the chart. The data engineer owns the pipeline that delivers the data, and that's where the duplicates came from.",
                 "nudge": "Think about who owns the road the data travels on, not where it ends up."},
                {"id": "q2", "q": "Our betting app saves every bet in its Postgres database the moment the player clicks 'Place bet'. Which stage of the lifecycle is this?",
                 "options": ["Ingestion", "Storage", "Generation", "Serving"],
                 "answer": 2,
                 "explain": "The app's database is a source system: this is where the data is created. Later, your pipeline will ingest it from there.",
                 "nudge": "Is the data moving, or is it being created?"},
                {"id": "q3", "q": "Removing duplicate bets and joining them to players is which stage?",
                 "options": ["Transformation", "Ingestion", "Generation", "Serving"],
                 "answer": 0,
                 "explain": "Cleaning, joining and reshaping data is transformation.",
                 "nudge": "The data isn't moving or being shown yet. It's being changed."},
                {"id": "q4", "q": "You keep the database password out of your Git repository. Which undercurrent is this?",
                 "options": ["Orchestration", "Data architecture", "Software engineering", "Security"],
                 "answer": 3,
                 "explain": "Protecting passwords and access is security. It matters at every stage, not only one.",
                 "nudge": "Who are you protecting the password from?"},
                {"id": "q5", "q": "Your team chooses a fully managed cloud warehouse and a ready-made ingestion tool instead of building their own. Which style is this?",
                 "options": ["Type A, abstraction", "Type B, build", "Neither", "Type B, because they still build a pipeline"],
                 "answer": 0,
                 "explain": "Type A engineers use managed tools where they can and build only when they must. It's usually a good default for a small team.",
                 "nudge": "A is for abstraction, B is for build."},
            ],
            "hints": [],
            "codex": {"title": "The data lifecycle", "text": md("""
                **Five stages**: generation → storage → ingestion → transformation → serving.

                **Six undercurrents**: security, data management, DataOps, data architecture, orchestration, software engineering.

                **Upstream** creates the data and can break your work. **Downstream** uses the data and depends on you.

                **Type A** uses managed tools (abstraction). **Type B** builds its own systems.
            """)},
            "debrief": [("lena", "Perfect, you've got the big picture. Now let's get your laptop ready. Real work needs real tools.")],
        },
        {
            "id": "0.2",
            "type": "field",
            "title": "Set up your laptop",
            "skill": "Tools",
            "xp": 40,
            "coffee": 3,
            "story": [
                ("lena", "IT gave you a laptop, but it's empty. A data engineer needs a few tools every day."),
                ("lena", "Install what's missing, then press **Run checks**. The checks look at your real computer, so there's no way to fake it 😉"),
            ],
            "body": md("""
                | Tool | What it's for | Status |
                |---|---|---|
                | Python 3.10+ | Your scripts, and this game | you have it |
                | Git | Saves the history of everything you build | you have it |
                | VS Code | Writing code | you have it |
                | **Docker Desktop** | Runs Postgres (and later Airflow) in containers | install it |
                | **DBeaver Community** | A desktop app for databases: browse tables and run SQL | install it |

                ## Plan B: no Docker on this computer?

                Docker on Windows needs **WSL 2**, and on some computers WSL won't install (old Windows builds, preview updates, company laptops). Don't let that stop you. Install **PostgreSQL for Windows** instead: it runs as a normal Windows service, and every task until Level 6 works with it. You can add Docker later.

                1. Download the installer from **postgresql.org/download/windows** (choose version 16 or newer).
                2. Keep the default components and port 5432. Choose a strong password for the `postgres` user and **write it down**.
                3. You can skip *Stack Builder* at the end.
            """),
            "objectives": [
                "Install **WSL 2**: open PowerShell *as administrator*, run `wsl --install`, then restart Windows.",
                "Install **Docker Desktop** from docs.docker.com/desktop/setup/install/windows-install. Start it and wait until it says *Engine running*.",
                "*Plan B, only if WSL or Docker won't work:* install **PostgreSQL for Windows** instead (see above).",
                "Install **DBeaver Community** from dbeaver.io/download (keep the default options).",
                "Press **Run checks**.",
            ],
            "check": checks.laptop_setup,
            "hints": [
                {"cost": 1, "text": "Docker says WSL 2 is missing or too old: open PowerShell as administrator, run `wsl --update`, restart Windows, then start Docker Desktop again. `wsl --install` fails with an error like `0xc1900401`? That's Windows, not you. Use Plan B and come back to Docker later."},
                {"cost": 1, "text": "Docker is installed but the engine isn't running: open Docker Desktop from the Start menu and wait until the status in the bottom-left corner turns green. The check talks to the engine, not to the app window."},
                {"cost": 1, "text": "DBeaver is installed but not found: the check looks in the normal install folders. Reinstall with the default options, or add DBeaver's folder to your PATH."},
            ],
            "codex": {"title": "Your toolbox", "text": md("""
                - **Docker**: runs software in containers that you can delete and rebuild in seconds. (No Docker yet? A normal PostgreSQL install works until Level 6.)
                - **DBeaver**: a SQL client. Connect to databases, look at tables, run queries.
                - **Git**: version history for your code and notes.
                - **Python**: the most common language for data engineering scripts.
            """)},
            "debrief": [("lena", "Your laptop is ready. Tomorrow we build our own copy of the app's database. That's where all our data starts.")],
        },
    ],
}
