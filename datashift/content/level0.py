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

                Some things matter at *every* stage: **security, data management, DataOps, data architecture, orchestration and software engineering**. They're called undercurrents, because they run below all five stages, like a current under the water. You'll meet all of them in Level 1.

                ## Two styles of work

                These ideas come from *Fundamentals of Data Engineering*, a well-known book by Joe Reis and Matt Housley. It also describes two types of data engineers. **Type A** (A for *abstraction*) engineers use ready-made, managed tools and avoid building things they can buy. **Type B** (B for *build*) engineers build their own systems when nothing on the market fits. Most teams mix both. Good engineers know when building is worth the cost.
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
                You need five programs. You probably have some of them already, so look first, and install only what's missing.

                | Program | What you'll use it for |
                |---|---|
                | **Python** | Your scripts. You have it, because this game runs on it |
                | **Git** | Saves the history of everything you build |
                | **VS Code** | Writing code and running commands, in one window |
                | **Docker Desktop** | Runs the company's database on your computer, and later Airflow |
                | **DBeaver** | Shows you the database: you look at tables and write SQL there |

                ## Step 1. See what's missing

                Scroll down and press **Run checks**. The game looks for the programs on your computer.

                *You should see* a green tick for every program you have, and a red cross for the others. Failed checks cost nothing here, so run them as often as you like. Then do only the steps you need.

                ## Step 2. Git and VS Code

                **Git:** on [git-scm.com](https://git-scm.com/install/windows), click *Git for Windows/x64 Setup*. The installer asks many questions. The default answers are fine.

                **VS Code:** get it from [code.visualstudio.com](https://code.visualstudio.com/download). In the installer, on the page *Select Additional Tasks*, keep **Add to PATH** ticked. PATH is the list of folders where Windows looks for programs. Without it, neither your terminal nor the game can find VS Code.

                ## Step 3. WSL 2, the ground that Docker stands on

                Docker runs Linux programs, and your computer runs Windows. **WSL 2** is a small Linux inside Windows that makes it possible.

                Right-click the Start button and choose **Terminal (Admin)**. On Windows 10, it's called *Windows PowerShell (Admin)*. Windows asks if you're sure: click **Yes**. Then run:

                ```
                wsl --install --no-distribution
                ```

                `--no-distribution` means: no extra Linux system like Ubuntu. Docker brings its own.

                Now **restart Windows**, even if nobody asks you to. Then open a terminal again (a normal one is enough) and check:

                ```
                wsl --version
                ```

                *You should see* a list of versions, and in the first line something like `WSL version: 3.0.5.0`. Docker needs 2.1.5 or newer.

                ## Step 4. Docker Desktop

                Docker has two versions for Windows. To see which one is yours, open **Settings → System → About** in Windows, and look at *System type*:

                | System type | Your version |
                |---|---|
                | x64-based processor: Intel or AMD, so most computers | **x86_64** |
                | ARM-based processor: Snapdragon | **Arm** |

                Download it from [docs.docker.com](https://docs.docker.com/desktop/setup/install/windows-install/), and keep the default options in the installer. If it asks which *backend* you want, choose **WSL 2**. Then open Docker Desktop from the Start menu. It shows its agreement (it's free for learning and personal use). You don't need an account, so you can skip the sign-in.

                Wait until the bottom left corner says *Engine running*. Now let it prove that it works. Open a **new** terminal, because the old one doesn't know Docker yet:

                ```
                docker run --rm hello-world
                ```

                *You should see* a short text that starts with `Hello from Docker!`.

                **How to read it:** Docker downloaded a tiny package (an **image**), started it as a **container**, showed its message, and deleted the container again (`--rm`). In task 1.2 you'll do the same with a whole database.

                ## Step 5. DBeaver

                Get **DBeaver Community** from [dbeaver.io/download](https://dbeaver.io/download/): the *EXE* for Windows, or the version in the Microsoft Store. Keep the default options.

                ## Step 6. Run the checks

                Press **Run checks** again. Is there still a red cross? The line under it says what to do. If a program showed you an error, [paste the message here](#error), and the game tells you what it means.

                ## Plan B: Docker doesn't work on this computer

                On some computers WSL won't install: old Windows versions, preview updates, company laptops. Don't let that stop you. Install **PostgreSQL for Windows** instead of steps 3 and 4. It's the same database, without Docker, and every task until Level 6 works with it. You can add Docker later.

                1. Download the installer from [postgresql.org/download/windows](https://www.postgresql.org/download/windows/) (version 16 or newer).
                2. Keep the default components and port 5432. Choose a strong password for the `postgres` user and **write it down**.
                3. You can skip *Stack Builder* at the end.
            """),
            "objectives": [
                "**Step 2:** Git and VS Code are installed, and the terminal finds them.",
                "**Steps 3–4:** WSL 2 and Docker Desktop are installed, and Docker says *Engine running*. (Or Plan B: PostgreSQL for Windows is running.)",
                "**Step 5:** DBeaver Community is installed.",
            ],
            "check": checks.laptop_setup,
            "hints": [],
            "codex": {"title": "Your toolbox", "text": md("""
                - **Docker**: runs software in containers that you can delete and rebuild in seconds. (No Docker yet? A normal PostgreSQL install works until Level 6.)
                - **DBeaver**: a SQL client. Connect to databases, look at tables, run queries.
                - **Git**: version history for your code.
                - **Python**: the most common language for data engineering scripts.
            """)},
            "debrief": [("lena", "Your laptop is ready. Tomorrow we build our own copy of the app's database. That's where all our data starts.")],
        },
    ],
}
