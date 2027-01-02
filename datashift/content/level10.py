from ..checks import level10 as checks
from ._md import md

LEVEL = {
    "id": 10,
    "name": "Ship It Safely",
    "topic": "Automated tests with pytest, pull requests, CI and CD with GitHub Actions",
    "book": "Fundamentals of Data Engineering, Ch. 2 (DataOps and Software Engineering)",
    "stage": "Playline has a real data platform: 12 engineers change it every day",
    "blurb": "Your pipeline works today. Will it still work after the next change? Write tests that catch real bugs, let a robot on GitHub run them for every change, and publish your report automatically. At the end, you have a public project with a green check and a live page.",
    "missions": [
        # ------------------------------------------------------------------ 10.1
        {
            "id": "10.1",
            "type": "lore",
            "title": "Change without fear",
            "skill": "Reliability",
            "xp": 40,
            "coffee": 2,
            "story": [
                ("system", "Monday, 09:40 · #data-team"),
                ("priya", "Small question: who dares to touch the revenue pipeline? It has a tiny bug, but the last time somebody changed it, three reports broke 😬"),
                ("jonas", "That's what happens when the only test is \"it worked on my computer\"."),
                ("lena", "We're twelve engineers now. If everybody is afraid of changes, nothing gets better. Let's fix that first."),
            ],
            "body": md("""
                ## The problem

                Writing code is the easy part. The difficult part comes later: you change one line, and something else breaks, in a place where you didn't look. If nobody notices, the wrong number is on a page the next morning.

                You can check everything by hand after each change. You'll do it the first time, and maybe the second time. After that, you won't.

                So we let the computer do it. A **test** is a small program that runs your code with an input that you know, and compares the result with the answer that you expect.

                ## What a good test looks like

                Every test has three parts:

                1. **Prepare:** make a tiny input. Two orders are enough, not two thousand.
                2. **Run** the code.
                3. **Compare** the result with the right answer, which you calculated yourself.

                And one more rule: one test checks **one** thing. You see why in this picture. The function adds up the sales of a day, without the orders of the staff and without returned orders:

                ```lesson
                testing
                ```

                **Try it:** break the code in three ways. First without tests, then with one big test, and then with three small ones.

                **How to read it:** with a good name, a red test already tells you what's broken: `test_staff_orders_do_not_count`. And the inputs are so small that you can calculate the right answer in your head.

                ## Tests of code and tests of data

                You've already written tests in dbt, and checks inside your own pipeline. They aren't the same thing:

                | | Test of the **code** | Check of the **data** |
                |---|---|---|
                | Question | "Did I break my program?" | "Is today's file broken?" |
                | Input | small and made up | the real data |
                | When | before a change goes live | on every run |
                | Tool | pytest | dbt tests, your checks from 9.4 |

                You need both. Perfect code can't repair a broken file, and a perfect file doesn't help if the code is wrong.

                ## CI: a robot runs the tests

                Tests only help if somebody runs them. **Continuous integration (CI)** means that a computer on the internet does it after every change. It takes a fresh copy of your code, installs everything, and runs all tests. The result is a green check or a red cross, and everybody in the team can see it.

                The robot starts with an empty computer, so it also finds the oldest problem of all: "It works on my computer." If you forgot to commit a file, it doesn't work on the robot's computer.

                ## CD: the change goes live by itself

                **Continuous delivery (CD)** is the next step. When the tests are green and the change is on the main line, the robot also publishes it: it copies the code to a server, builds a container, or updates a page. Nobody copies files by hand, so nobody can forget one.

                ## How a change travels

                1. You make a **branch** and change something.
                2. You open a **pull request**: "Please add my change to the main line."
                3. The robot runs the tests. A colleague reads the change.
                4. Everything is green? You **merge** it.
                5. The robot publishes the new version.

                ```lesson
                travel
                ```

                **Try it:** send each of the three changes, first with a robot, and then without one.

                **How to read it:** the robot doesn't make your code better. It only makes sure that a mistake stops at step 3, where nobody is hurt by it.

                Most data teams work like this today. After this level, you do too.
            """),
            "objectives": [],
            "quiz": [
                {"id": "q1", "q": "What's a good input for a test of your pipeline?",
                 "options": ["All orders of last year, because then every case is in there",
                             "Two small orders that you made up, because then you know the right answer",
                             "Random orders, because you'd never think of them yourself",
                             "Yesterday's file, because it's the newest real data"],
                 "answer": 1,
                 "explain": "With two orders, you can calculate the answer in your head. With a real file, you'd need the pipeline to know the answer, and that's what you want to test.",
                 "nudge": "How do you know which result is right?"},
                {"id": "q2", "q": "The shop sends a file that is cut off in the middle. What finds that?",
                 "options": ["The tests of the code, because they run before each merge",
                             "A check inside the pipeline, when it reads the file",
                             "The pull request",
                             "Nothing: a file that's cut off looks like any other file"],
                 "answer": 1,
                 "explain": "The code is fine, and the data is broken. Only a check that runs with the real data can see that. A test of the code can prove that this check works.",
                 "nudge": "Did the code change, or the data?"},
                {"id": "q3", "q": "All tests pass on your computer, but they fail on the robot's computer. What's the most likely reason?",
                 "options": ["The robot is slower, so some of the tests don't finish in time",
                             "Your computer has something that isn't in the commit",
                             "GitHub changed the ends of the lines, so Python reads the code in another way",
                             "The robot runs the tests in another order each time"],
                 "answer": 1,
                 "explain": "The robot only has what's in Git, and what's in your list of libraries. That's annoying for a minute, and very useful.",
                 "nudge": "What does the robot have, and what doesn't it have?"},
                {"id": "q4", "q": "A colleague changed a rule on purpose: returned orders now count as sales. One test fails. What do you do?",
                 "options": ["Delete the test",
                             "Change the test in the same pull request, and say why",
                             "Merge it anyway, and repair the test in a pull request of its own",
                             "Undo the change"],
                 "answer": 1,
                 "explain": "The test did its job: it noticed that a rule changed. A reviewer sees both changes together and can ask Maya if she really wants this.",
                 "nudge": "The test describes the old rule. Is the old rule still right?"},
                {"id": "q5", "q": "What does **continuous delivery** add to continuous integration?",
                 "options": ["The tests also run on the data of the day, and not only on small examples",
                             "After the merge, the new version is published automatically",
                             "There's a second branch, and people only see the version from there",
                             "A person looks at every version before the users get it"],
                 "answer": 1,
                 "explain": "CI answers \"Is this change safe?\". CD answers \"How does it get to the users?\".",
                 "nudge": "The tests are green, and the change is merged. What's still missing until somebody can use it?"},
            ],
            "hints": [],
            "codex": {"title": "Tests, CI and CD", "text": md("""
                A **test** has three parts: prepare a tiny input, run the code, compare the result. One test checks one thing.

                **Tests of code** use made-up data and run before a change goes live. **Checks of data** use the real data and run every time. You need both.

                **CI** (continuous integration): a computer takes a fresh copy and runs all tests after every change. **CD** (continuous delivery): after the merge, it also publishes the new version.

                The way of a change: branch → pull request → tests and review → merge → published.
            """)},
            "debrief": [("jonas", "I've waited years for this meeting. Tests! Robots! 🤖"),
                        ("lena", "Let's start with the project that you know best: your own.")],
        },
        # ------------------------------------------------------------------ 10.2
        {
            "id": "10.2",
            "type": "field",
            "title": "A home of its own",
            "skill": "Tools",
            "xp": 80,
            "coffee": 3,
            "story": [
                ("system", "Monday, 11:00 · #data-team"),
                ("lena", "Your fan shop pipeline still lives in a corner of another project. Give it its own repository. Then other people can find it, and the robot can work with it."),
                ("sam", "And please try it on an \"empty\" computer. Half of the projects I download don't even start 🙄"),
            ],
            "body": md("""
                In this task, your project moves to a folder of its own and to GitHub. You need a free account on [github.com](https://github.com).

                ## Step 1. Copy the project out of the game

                In the VS Code terminal, in the project folder of the game (`data-shift`), run these two lines:

                ```
                New-Item -ItemType Directory -Force ../fan-shop-pipeline
                Copy-Item -Recurse -Force project/* ../fan-shop-pipeline
                ```

                Now there's a new folder `fan-shop-pipeline` **next to** `data-shift`. The game looks for it exactly there, so keep this name. If you made this folder in task 9.5, it gets your newest files.

                Open it in a **second** VS Code window: **File → New Window**, then **File → Open Folder**, and choose `fan-shop-pipeline`. In this window, open a terminal.

                *You should see* a line that ends with `fan-shop-pipeline>`. **From now on, all commands of this level run here.** Look at the end of this line before you type.

                ## Step 2. Give it its own Python

                Every project needs its own libraries, in its own versions. So it gets its own `.venv`, like the game has one:

                ```
                python -m venv .venv
                .\\.venv\\Scripts\\Activate.ps1
                ```

                The first line needs a few seconds. *You should see* `(.venv)` at the start of the line. If VS Code asks whether you want to use the new environment for this folder, say yes.

                This Python is empty: it knows nothing about DuckDB.

                ## Step 3. Write down what it needs

                In this folder, create the file `requirements.txt`, with one library in each line:

                ```
                duckdb
                pytest
                ```

                `pytest` is for the next task. Look at the `import` lines in your `pipeline.py`: does it use other libraries that don't belong to Python itself? Add them. If you don't use DuckDB, leave it out.

                Install them:

                ```
                python -m pip install -r requirements.txt
                ```

                *You should see* a line that starts with `Successfully installed`, with the names from your file and a few more that they need.

                Now check that your pipeline still runs. The path is shorter, because you're already in the project:

                ```
                python pipeline.py --input input --output output
                ```

                Does your `README.md` still show the old command? Change it there, too.

                ## Step 4. Tell Git what to leave out

                Your `.gitignore` from 9.5 needs two more lines. `.venv` has thousands of files that everybody can install again:

                ```
                output/
                broken/
                __pycache__/
                .venv/
                *.duckdb
                ```

                ## Step 5. The first commit

                ```
                git init -b main
                git add .
                git status
                ```

                **How to read it:** *You should see* `pipeline.py`, `README.md`, `requirements.txt`, `.gitignore` and the files in `input/`. You should **not** see `.venv` or `output`. If you do, look at step 4 again.

                If this folder already was a repository, the first line changes nothing.

                ```
                git commit -m "Add the fan shop pipeline"
                ```

                ## Step 6. Put it on GitHub

                1. Open [github.com/new](https://github.com/new). The name is `fan-shop-pipeline`.
                2. Choose **Public**. Then employers can see it, and the page that you publish in 10.6 is free.
                3. Leave everything else empty: no README, no `.gitignore`. You already have them.
                4. Click **Create repository**.

                GitHub shows you an address. Use it in the first line, with your own name:

                ```
                git remote add origin https://github.com/YOUR-NAME/fan-shop-pipeline.git
                git push -u origin main
                ```

                The first time, a window opens, and you sign in to GitHub there. *You should see* this line at the end: `branch 'main' set up to track 'origin/main'`.

                **How to read it:** `git remote add` tells Git where the shared copy is, and gives it the name `origin`. `git push -u` sends your commits there, and remembers the place. From then on, `git push` alone is enough.

                If Git says `remote origin already exists`, use `git remote set-url origin` with the address instead of the first line.

                Reload the page on GitHub. Your README is there, and the diagram is a real picture now.

                ## Step 7. Run the checks

                Now run the checks. The game takes only what's in your last commit, puts it into an empty folder, and tries to run it. That's what Sam does with your project, too.
            """),
            "objectives": [
                "**Steps 1–3:** `fan-shop-pipeline` has its own `.venv` and a `requirements.txt`.",
                "**Steps 4–5:** a clean copy of your last commit runs, with the right numbers.",
                "**Step 6:** the project is on GitHub.",
            ],
            "check": checks.own_repository,
            "questions": [
                {"id": "why_req", "q": "Why does a project need a `requirements.txt`? Your computer already has all the libraries.",
                 "options": ["It makes Python start faster, because it only loads what's in the list",
                             "A new computer doesn't have them. With this file, one command installs everything",
                             "Git needs it, because it can't save the libraries themselves",
                             "It protects the libraries, so that nobody can change their code"],
                 "answer": 1,
                 "explain": "A colleague, a server, the robot in 10.5: they all start with an empty Python.",
                 "nudge": "Think of somebody who downloads your project today."},
                {"id": "pin", "q": "Many teams write `duckdb==1.4.2` and not only `duckdb`. What's the reason?",
                 "options": ["Then everybody has the same version, until you change it",
                             "It's faster, because pip doesn't have to look for the newest version",
                             "They've tested all the versions, and this one had the fewest mistakes",
                             "Without a number, pip installs all versions, one after the other"],
                 "answer": 0,
                 "explain": "This is called **pinning**. You update the version when you want to, in a pull request, with your tests to help you.",
                 "nudge": "What happens if DuckDB changes something next week, and somebody installs your project then?"},
            ],
            "hints": [],
            "codex": {"title": "A project that runs everywhere", "text": md("""
                One project, one folder, one repository, one `.venv`.

                ```
                python -m venv .venv
                .\\.venv\\Scripts\\Activate.ps1
                python -m pip install -r requirements.txt
                ```

                - `requirements.txt` lists every library that the code imports. A **pinned** version (`duckdb==1.4.2`) is the same for everybody.
                - `.gitignore` leaves out what everybody can make again: `.venv/`, `output/`.
                - The real test is a **clean copy** of the last commit, on a computer that knows nothing about you.
            """)},
            "debrief": [("sam", "Downloaded it, two commands, and it runs. This never happens to me 🥲"),
                        ("jonas", "It has a home. Now let's make sure that nobody breaks the furniture.")],
        },
        # ------------------------------------------------------------------ 10.3
        {
            "id": "10.3",
            "type": "field",
            "title": "Your first tests",
            "skill": "Python",
            "xp": 120,
            "coffee": 4,
            "story": [
                ("system", "Tuesday, 10:15 · #fan-shop"),
                ("jonas", "When I test something, I don't look at the code first. I look at the **promise**: what should come out if I put this in?"),
                ("lena", "Your brief from 9.3 is full of promises. Turn them into tests, one by one."),
            ],
            "body": md("""
                **Where:** everything happens in your own project, in the VS Code window of `fan-shop-pipeline`. The terminal line starts with `(.venv)` and ends with `fan-shop-pipeline>`.

                ## Step 1. See green, then see red

                Create a folder `tests`, and in it the file `test_pipeline.py`. Start with a test that has nothing to do with your pipeline:

                ```python
                def test_plus():
                    assert 1 + 1 == 2
                ```

                `assert` means "this must be true". Run all tests:

                ```
                python -m pytest
                ```

                *You should see* a line in green at the end:

                ```
                1 passed in 0.02s
                ```

                **Why did pytest find it?** Because of the names. It looks for files called `test_….py`, and in them for functions called `test_…`.

                Now change the `2` to a `3`, save, and run it again. *You should see* this in red:

                ```
                    def test_plus():
                >       assert 1 + 1 == 3
                E       assert (1 + 1) == 3

                1 failed in 0.05s
                ```

                **How to read it:** `>` shows the line that failed. The lines with `E` show what pytest found there. In the last line, you see how many tests failed. Always look at a red test once. A test that can't fail is worth nothing.

                ## Step 2. Tools for your tests

                Your pipeline reads files and writes files. So a test needs a small folder with small files. These helpers do the boring part. **Delete everything** in `test_pipeline.py`, and put this in:

                ```python
                import csv
                import json
                import subprocess
                import sys
                from pathlib import Path

                PIPELINE = Path(__file__).parent.parent / "pipeline.py"

                PRODUCTS = "sku,name,category\\nMUG-LOGO,Logo mug,mugs\\nCAP-GREEN,Green cap,caps\\n"
                RATES = "day,currency,per_euro\\n2027-01-08,SEK,10\\n2027-01-11,SEK,20\\n2027-01-12,SEK,25\\n"


                def order(**changes):
                    \"""A normal paid order. A test only says what's special about its own order.\"""
                    normal = {
                        "order_id": "S1",
                        "ordered_at": "2027-01-12T10:00:00+00:00",
                        "changed_at": "2027-01-12T10:05:00Z",
                        "status": "paid",
                        "customer": {"email": "anna@mail.example", "country": "DE"},
                        "currency": "EUR",
                        "items": [{"sku": "MUG-LOGO", "quantity": 1, "unit_price": 10}],
                    }
                    return {**normal, **changes}


                def run(folder, *orders, day="2027-01-12"):
                    \"""Write the orders into the file of one day, and run the pipeline like in the terminal.\"""
                    data = folder / "input"
                    data.mkdir(exist_ok=True)
                    lines = [o if isinstance(o, str) else json.dumps(o) for o in orders]
                    (data / f"orders_{day}.jsonl").write_text("\\n".join(lines) + "\\n", encoding="utf-8")
                    (data / "products.csv").write_text(PRODUCTS, encoding="utf-8")
                    (data / "rates.csv").write_text(RATES, encoding="utf-8")
                    # "-X utf8" is only there so that signs like € or ✅ in your messages arrive correctly.
                    command = [sys.executable, "-X", "utf8", str(PIPELINE),
                               "--input", str(data), "--output", str(folder / "output")]
                    return subprocess.run(command, capture_output=True, encoding="utf-8")


                def table(folder, name):
                    \"""One of the two output files, as a list of dictionaries. The numbers are real numbers.\"""
                    words = ("day", "country", "category")
                    with open(folder / "output" / name, encoding="utf-8") as f:
                        return [{k: v if k in words else float(v) for k, v in row.items()}
                                for row in csv.DictReader(f)]
                ```

                You don't have to know every line by heart. This is what the three functions do for you:

                | Function | What it does |
                |---|---|
                | `order(status="new")` | makes a normal order, but with the status `new` |
                | `run(folder, order(), …)` | writes the orders into a file and runs your pipeline |
                | `table(folder, "daily_sales.csv")` | reads a result |

                **Do you want to know how they work?** These are the new pieces:

                - `**changes` collects everything that you write as `name=value` in the brackets, and makes a dictionary out of it. `{**normal, **changes}` puts two dictionaries together, and the second one wins. So `order(status="new")` is the normal order with another status.
                - `*orders` collects all the other values into a list. So you can give `run` one order, or five.
                - `Path(__file__)` is this file itself. `.parent` is its folder, and `.parent.parent` is the one above it, where your `pipeline.py` is. A `/` between a path and a name goes one step deeper.
                - `subprocess.run` starts another program, here your pipeline, and waits until it's done. Then `returncode` is its exit code, `stdout` is what it printed, and `stderr` has its error messages.

                ## Step 3. The first real test

                Add this at the end of the file:

                ```python
                def test_one_order(tmp_path):
                    result = run(tmp_path, order())

                    assert result.returncode == 0, result.stderr
                    assert table(tmp_path, "daily_sales.csv") == [
                        {"day": "2027-01-12", "country": "DE", "orders": 1, "items": 1, "revenue_eur": 10},
                    ]
                ```

                `tmp_path` is a present from pytest: an empty folder that belongs only to this test. So two tests can never disturb each other.

                Run `python -m pytest`. *You should see* `1 passed`. If it's red, read the lines with `E`: the text after `returncode` is the error message of your own pipeline. You can also [paste all of it here](#error).

                ## Step 4. Only the newest version counts

                The next promise from the brief. An order comes twice, first `paid` and later `shipped`. It's still one order:

                ```python
                def test_only_the_newest_version_counts(tmp_path):
                    run(tmp_path,
                        order(status="paid", changed_at="2027-01-12T10:05:00Z"),
                        order(status="shipped", changed_at="2027-01-12T18:00:00Z"))

                    assert table(tmp_path, "daily_sales.csv")[0]["orders"] == 1
                ```

                The name of the test says the rule. If it fails in a year, you know what's broken before you read any code.

                ## Step 5. Your turn

                Write two more tests in the same way:

                - An order from Playline's own team (`qa1@playline.example`) doesn't count.
                - A `cancelled` order doesn't count.

                **A tip:** put a second, normal order into each of these tests, with another `order_id`. Then there's always one row in the result, and you can check that `orders` is 1.

                Run `python -m pytest`. *You should see* `4 passed`.

                ## Step 6. Save it

                ```
                git add .
                git commit -m "Add the first tests"
                git push
                ```

                Now run the checks. The game does something mean: it swaps your pipeline for an **impostor**, a program that looks right but has one bug. Your tests should notice.
            """),
            "objectives": [
                "**Steps 1–3:** `python -m pytest` runs your pipeline with a made-up order.",
                "**Steps 4–5:** there are at least 4 tests, and they catch three impostors.",
            ],
            "check": checks.first_tests,
            "questions": [
                {"id": "red", "q": "You write a new test, and it's green right away. What should you do?",
                 "options": ["Go on with the next one, because green means that the code is right",
                             "Break the code for a moment, and look if it turns red",
                             "Run it ten times",
                             "Delete it, because a test that's green right away tests something old"],
                 "answer": 1,
                 "explain": "Maybe the test checks nothing at all. You only trust a test after you've seen it fail.",
                 "nudge": "What if you forgot the `assert`?"},
                {"id": "tmp", "q": "Why does every test get its own empty folder (`tmp_path`)?",
                 "options": ["It's faster, because an empty folder is quicker to read",
                             "So the files of one test can't change the result of another one",
                             "Because the pipeline can only run once in the same folder",
                             "So that you can look at the files of each test afterwards"],
                 "answer": 1,
                 "explain": "Tests must not depend on each other. If they do, they fail or pass depending on the order in which they run, and nobody understands why.",
                 "nudge": "What would happen if yesterday's test left an order in the folder?"},
            ],
            "hints": [],
            "codex": {"title": "pytest in one page", "text": md("""
                Files are called `tests/test_….py`, functions `test_…`. Run them with `python -m pytest`.

                ```python
                def test_staff_does_not_count(tmp_path):
                    run(tmp_path, order(), staff_order)

                    row = table(tmp_path, DAILY)[0]
                    assert row["orders"] == 1
                ```

                - `assert` must be true, or the test fails.
                - `tmp_path` is an empty folder for one test.
                - In the output, `>` is the line that failed, and `E` shows the values.

                | Command | What it does |
                |---|---|
                | `python -m pytest -x` | stops at the first failure |
                | `python -m pytest -k staff` | only tests with this word in the name |
            """)},
            "debrief": [("jonas", "Three impostors, three times red. You think like a tester. That's a compliment!"),
                        ("lena", "And the best part: tomorrow you get the same answer in one second, without thinking.")],
        },
        # ------------------------------------------------------------------ 10.4
        {
            "id": "10.4",
            "type": "field",
            "title": "Unmask the impostors",
            "skill": "Reliability",
            "xp": 160,
            "coffee": 5,
            "story": [
                ("system", "Wednesday, 13:30 · #fan-shop"),
                ("jonas", "I've written twenty copies of your pipeline. They all run without an error. But each of them has **one bug** 😈"),
                ("jonas", "Can your tests tell them from the real one?"),
                ("lena", "This is the real question for every test suite. Not \"How many tests?\", but \"Which bugs would they catch?\""),
            ],
            "body": md("""
                Four green tests feel good. But how much do they protect you? You find out by putting in bugs on purpose and counting how many your tests notice. In 9.4, you did this with broken data. With broken **code**, it's called **mutation testing**.

                ## The rules of the game

                The game has 20 impostors. Each one follows the whole brief, except for one bug. You need tests that are green for a right pipeline and red for every impostor.

                One more condition: your tests must also say yes to the game's own **right** pipeline. So test what the brief promises, and nothing else: not your own wording, and not the names of your functions.

                ## Step 1. Many cases, one test

                Three statuses are no sale. You could write three tests that are almost the same. pytest has something better. Add this line at the top of `test_pipeline.py`, below the other imports:

                ```python
                import pytest
                ```

                Then replace your test for cancelled orders with this one:

                ```python
                @pytest.mark.parametrize("status", ["new", "cancelled", "returned"])
                def test_this_status_is_no_sale(tmp_path, status):
                    run(tmp_path, order(), order(order_id="S2", status=status))

                    assert table(tmp_path, "daily_sales.csv")[0]["orders"] == 1
                ```

                `parametrize` runs the same test once for each value. The `@` in front means that this line belongs to the function below it, and gives it something extra.

                *You should see* two more tests than before.

                ## Step 2. Test the numbers

                Now go through the rules of the brief. For each one, ask: "Which small order would show the difference between right and wrong?" These are the ideas. Writing the tests is **your turn**:

                | Promise | An order that shows it |
                |---|---|
                | `changed_at` decides, not the order of the lines | the newer line comes **first** in the file |
                | The day is in UTC | `"2027-01-12T23:30:00-03:00"` belongs to the 13th |
                | Revenue is in euros | 100 kronor on 12 January, at a rate of 25 |
                | No rate at the weekend: take the last one | an order from Sweden on Saturday, 9 January, with the rate from Friday |
                | Unknown products count as `unknown` | a `sku` that isn't in `PRODUCTS`, and a look at `category_sales.csv` |
                | A quantity of 3 is 3 pieces and 3 times the price | look at `items` **and** `revenue_eur` |
                | Two products in one order are still one order | two entries in `items` |
                | The new version of the shop has cents | `shipping`, `version` and `unit_price_cents`, like in the files from 9.B |
                | A second run changes nothing | call `run` twice with the same order |

                The rates for your tests are in `RATES`, at the top of the file. For a day other than 12 January, tell `run` the day of the file: `run(tmp_path, order(…), day="2027-01-09")`.

                ## Step 3. Test the bad days

                Your pipeline must stop with broken data. That's a promise too, so it needs a test. Here's the first one:

                ```python
                def test_it_stops_when_a_quantity_is_negative(tmp_path):
                    items = [{"sku": "MUG-LOGO", "quantity": -2, "unit_price": 10}]
                    result = run(tmp_path, order(order_id="S7", items=items))

                    assert result.returncode != 0
                    assert "S7" in result.stdout + result.stderr
                ```

                **Your turn** for the other cases from 9.4:

                | Broken | How to make it |
                |---|---|
                | A line is cut off | `run` also takes a text instead of an order: `run(tmp_path, order(), '{"order_id": "S2", "ord')` |
                | The file of a day is missing | call `run` for the 12th, and then for the 14th |
                | A currency without a rate | `currency="USD"` |
                | A status that nobody knows | `status="refunded"` |
                | The old result must stay | a good run for the 12th, then a broken one for the 13th, and then look at the table again |

                Only check **that** it stops, and that the message has the place in it: the day or the `order_id`. Another good pipeline may use other words.

                ## Step 4. Run the checks early

                You don't have to finish everything first. Run the checks after a few tests. The report shows which impostors are still free, and what each one does wrong. It takes up to half a minute, because the game runs your tests more than twenty times.

                When you've got them all, save your work:

                ```
                git add .
                git commit -m "Test every rule of the brief"
                git push
                ```
            """),
            "objectives": [
                "Your tests pass with your pipeline, and with the game's own right one.",
                "They catch all 20 impostors.",
            ],
            "check": checks.strong_tests,
            "questions": [
                {"id": "coverage", "q": "A tool says: \"Your tests run 100% of the lines of your code.\" Does that mean that they find every bug?",
                 "options": ["Yes: if every line has run, there's no place left for a bug",
                             "No. A line can run in a test without anybody checking its result",
                             "Yes, but only if all the tests were written before the code",
                             "No: a tool can't count the lines in a function correctly"],
                 "answer": 1,
                 "explain": "This number is called **coverage**. It shows which code was never tested. It doesn't show if your `assert` lines are any good. Impostors do.",
                 "nudge": "Imagine a test that runs the whole pipeline, but has no `assert`."},
                {"id": "wording", "q": "Why is `assert \"S7\" in result.stderr` better than comparing the whole message?",
                 "options": ["It's faster, because Python can stop after the first two letters",
                             "The test stays green when somebody improves the wording",
                             "The message is different on every computer, so you can't compare it",
                             "It also finds the mistakes that have nothing to do with S7"],
                 "answer": 1,
                 "explain": "A test that turns red without a real problem costs trust. After the third false alarm, people stop looking.",
                 "nudge": "What happens when you correct a typing mistake in the message?"},
            ],
            "hints": [],
            "codex": {"title": "Tests that catch bugs", "text": md("""
                Don't count tests. Count the **bugs that they'd catch**. Put a bug into the code on purpose and look if a test turns red (**mutation testing**).

                One test, many cases:

                ```python
                @pytest.mark.parametrize(
                    "status", ["new", "cancelled"])
                def test_no_sale(tmp_path, status):
                    ...
                ```

                - For each rule, find the **smallest input** that shows right and wrong.
                - Look at the edges: midnight, weekends, zero, the second run.
                - Test the bad days too: does it stop, and does it say where?
                - Test the promise, not the wording. A false alarm costs trust.

                **Coverage** only shows which lines ran, not if anybody checked the result.
            """)},
            "debrief": [("jonas", "Twenty out of twenty. I'm out of ideas, and that doesn't happen often."),
                        ("priya", "So I can change something, and if I break it, I know after ten seconds? Where was this last year?!")],
        },
        # ------------------------------------------------------------------ 10.5
        {
            "id": "10.5",
            "type": "field",
            "title": "A robot checks every change",
            "skill": "Tools",
            "xp": 130,
            "coffee": 4,
            "story": [
                ("system", "Thursday, 09:20 · #data-team"),
                ("priya", "I changed one line in a pipeline yesterday. I forgot to run the tests. Guess what happened 🙈"),
                ("lena", "That's not your fault. If something is important, a person shouldn't have to remember it."),
                ("sam", "Time for the robot 🤖"),
            ],
            "body": md("""
                GitHub can run your tests for you. The service is called **GitHub Actions**, and it's free for public projects. You describe what to do in a file, a **workflow**, and GitHub does it after every change.

                **Where:** in the VS Code window of `fan-shop-pipeline`.

                ## Step 1. Make a branch

                From now on, nothing goes directly to `main`. Start with a branch:

                ```
                git switch -c add-ci
                ```

                ## Step 2. Write the workflow

                Create the file `.github/workflows/ci.yml`. The folders must have exactly these names, with the dot at the start:

                ```yaml
                name: CI

                on:
                  push:
                    branches: [main]
                  pull_request:

                jobs:
                  test:
                    runs-on: ubuntu-latest
                    steps:
                      - uses: actions/checkout@v7
                      - uses: actions/setup-python@v7
                        with:
                          python-version: "3.13"
                      - run: python -m pip install -r requirements.txt
                      - run: python -m pytest
                ```

                This format is YAML, like your Docker Compose file. The spaces at the start of a line matter, and tabs aren't allowed.

                **How to read it:**

                | Line | Meaning |
                |---|---|
                | `on:` | **When?** After a push to `main`, and for every pull request |
                | `runs-on:` | **Where?** On a fresh Linux computer. GitHub deletes it afterwards |
                | `uses: actions/checkout@v7` | Get a copy of my code. Without this step, the computer is empty |
                | `uses: actions/setup-python@v7` | Install Python in this version |
                | `run:` | A command, like in your terminal |

                ## Step 3. Send it to GitHub

                ```
                git add .
                git commit -m "Run the tests on GitHub"
                git push -u origin add-ci
                ```

                ## Step 4. Open a pull request

                Open your project on GitHub. There's a yellow bar with the button **Compare & pull request**. Click it, write one sentence about *why* you made this change, and click **Create pull request**.

                *You should see* your robot at the bottom of the page: first a yellow dot, and after about a minute **All checks have passed**.

                ## Step 5. Break something on purpose

                You don't trust a test before you've seen it fail, and it's the same with a robot. In `pipeline.py`, change a rule, for example the domain `@playline.example` to `@playline.com`. Then:

                ```
                git commit -am "Break it on purpose"
                git push
                ```

                Look at your pull request again. *You should see* a red cross and **Some checks were not successful**. Click on the failed check, and open the step with `pytest`.

                **How to read it:** it's the same output as in your terminal. Look for the lines with `E`, and the name of the test that failed.

                Now repair it. This command makes a new commit that takes back the last one:

                ```
                git revert --no-edit HEAD
                git push
                ```

                After a minute, the pull request is green again.

                ## Step 6. Merge

                Click **Merge pull request**, then **Confirm merge**. The change is now on `main` on GitHub, but not on your computer yet. Get it:

                ```
                git switch main
                git pull
                ```

                *You should see* `ci.yml` in the list of new files.

                ## Step 7. Lock the door (optional)

                On GitHub, you can make this a rule for everybody, also for yourself. Open **Settings → Rules → Rulesets**, and make a new **branch ruleset** for your default branch. Choose **Require a pull request before merging** and **Require status checks to pass**, and add the check `test`. After that, nobody can merge a red change.

                Many teams have this rule. The game doesn't check it.

                ## Step 8. One question, then the checks

                The game takes a clean copy of `main` and runs the commands from your workflow. Then it opens the public list of runs of your repository on GitHub and looks for the green check of your newest commit. It needs no password for that. If your repository is private, you look yourself.
            """),
            "objectives": [
                "**Steps 1–3:** `.github/workflows/ci.yml` runs your tests.",
                "**Steps 4–5:** you've seen the robot say no, and then yes.",
                "**Step 6:** the pull request is merged, and `main` is on your computer.",
            ],
            "check": checks.robot,
            "questions": [
                {"id": "quotes", "q": "Why does the workflow say `python-version: \"3.13\"` with quotes? Think of version 3.10.",
                 "options": ["Without them, YAML makes the number 3.1 out of 3.10",
                             "Without them, GitHub always takes the newest version of Python",
                             "YAML only accepts texts, so every value needs quotes",
                             "It's only a question of style, and both ways do the same"],
                 "answer": 0,
                 "explain": "This one has cost many people an afternoon: the robot looks for Python 3.1. Versions are texts, not numbers.",
                 "nudge": "What's left of the number 3.10 when you remove zeros that change nothing?"},
                {"id": "secret", "q": "One day, your workflow needs the password of a database. Where do you put it?",
                 "options": ["Into `ci.yml`, because only the robot reads this file",
                             "Into **Settings → Secrets**, and the workflow reads it from there",
                             "Into `.env`, and then you commit this file only once",
                             "Into a private branch, and the workflow reads it from there"],
                 "answer": 1,
                 "explain": "Everybody can read the workflow file. GitHub keeps secrets hidden, also in the log. It's the same idea as `.env`.",
                 "nudge": "Who can read the files of a public project?"},
                {"id": "dbt", "q": "Your team's dbt project should get a robot, too. What should it do for each pull request?",
                 "options": ["Run `dbt build` in production, because only there is the real data",
                             "Run `dbt build` in a separate test database or schema, so production isn't touched",
                             "Run `dbt compile`, because then dbt has looked at all of the data",
                             "Run only the tests of the models that nobody has changed"],
                 "answer": 1,
                 "explain": "It builds the models and runs the tests, but in a place where nobody reads the result. Production only gets changes that are merged.",
                 "nudge": "The change isn't reviewed yet. Who should see its result?"},
            ],
            "hints": [],
            "codex": {"title": "GitHub Actions", "text": md("""
                A **workflow** is a file in `.github/workflows/`. It says when and where:

                ```yaml
                on:
                  push:
                    branches: [main]
                  pull_request:
                jobs:
                  test:
                    runs-on: ubuntu-latest
                ```

                And then what, step by step:

                ```yaml
                steps:
                  - uses: actions/checkout@v7
                  - uses: actions/setup-python@v7
                    with:
                      python-version: "3.13"
                  - run: pip install -r requirements.txt
                  - run: python -m pytest
                ```

                - Every run starts on an **empty** computer.
                - YAML needs spaces, not tabs. Put versions in quotes.
                - Passwords go into **Settings → Secrets**, never into the file.
                - Red? Open the failed step. It's the same output as in your terminal.
            """)},
            "debrief": [("priya", "I broke something, and the robot told me before anybody else saw it. I think I love it."),
                        ("lena", "Now add your colleagues' eyes to that: in a team, somebody else reads the change before you merge it.")],
        },
        # ------------------------------------------------------------------ 10.6
        {
            "id": "10.6",
            "type": "field",
            "title": "Published with every merge",
            "skill": "Tools",
            "xp": 130,
            "coffee": 4,
            "story": [
                ("system", "Friday, 10:00 · #fan-shop"),
                ("maya", "I love that your numbers are right. But do I really have to ask you for a file every time? 😅"),
                ("lena", "Let the robot publish them. When a change is merged and the tests are green, the page updates itself. That's the \"CD\" in CI/CD."),
            ],
            "body": md("""
                In this task, your pipeline gets a public web page that updates itself. The service is **GitHub Pages**, and it's free for public projects. All customers in your data are made up, so you may show it to everybody.

                With real company data, you'd never use a public page. The way is the same, only the last step goes to an internal server.

                **Where:** in the VS Code window of `fan-shop-pipeline`.

                ## Step 1. Switch Pages on

                On GitHub, open your project, then **Settings → Pages**. Under **Source**, choose **GitHub Actions**. That's all. Without this, the last step of the robot fails.

                ## Step 2. A script that makes the page

                Start a new branch:

                ```
                git switch -c publish-report
                ```

                Create `report.py`:

                ```python
                import csv
                from html import escape
                from pathlib import Path


                def read(name):
                    with open(Path("output") / name, encoding="utf-8") as f:
                        return list(csv.DictReader(f))


                def table(rows):
                    head = "".join(f"<th>{escape(name)}</th>" for name in rows[0])
                    body = "".join("<tr>" + "".join(f"<td>{escape(v)}</td>" for v in row.values()) + "</tr>" for row in rows)
                    return f"<table><tr>{head}</tr>{body}</table>"


                daily = read("daily_sales.csv")
                total = sum(float(row["revenue_eur"]) for row in daily)
                last_day = max(row["day"] for row in daily)

                html = f\"""<!doctype html>
                <html lang="en">
                <head>
                <meta charset="utf-8">
                <title>Fan shop sales</title>
                <style>
                  body {{ font-family: sans-serif; max-width: 700px; margin: 40px auto; }}
                  th, td {{ padding: 4px 14px; text-align: left; }}
                </style>
                </head>
                <body>
                <h1>Fan shop sales</h1>
                <p>Revenue until {last_day} (UTC days): <b>€{total:,.2f}</b></p>
                {table(daily)}
                </body>
                </html>\"""

                Path("site").mkdir(exist_ok=True)
                Path("site/index.html").write_text(html, encoding="utf-8")
                print("Wrote site/index.html")
                ```

                In this text, `{{` and `}}` stand for normal curly brackets, because single ones are for Python. `€{total:,.2f}` writes the money with two decimals and a comma after every three digits.

                **Your turn:** Maya also wants to see the categories. Read `category_sales.csv`, and show this table **above** the days, with a small title.

                Try it. The first line makes the numbers, the second one makes the page:

                ```
                python pipeline.py --input input --output output
                python report.py
                ```

                Open `site/index.html` in your browser. Do you like it? Change the colors if you want. It's your page.

                Add `site/` to your `.gitignore`, because the robot makes this folder itself.

                ## Step 3. A second job for the robot

                Add this at the end of `.github/workflows/ci.yml`. The word `publish` stands exactly below the word `test`, so it starts with two spaces:

                ```yaml
                  publish:
                    needs: test
                    if: github.ref == 'refs/heads/main'
                    runs-on: ubuntu-latest
                    permissions:
                      contents: read
                      pages: write
                      id-token: write
                    environment:
                      name: github-pages
                      url: ${{ steps.deploy.outputs.page_url }}
                    steps:
                      - uses: actions/checkout@v7
                      - uses: actions/setup-python@v7
                        with:
                          python-version: "3.13"
                      - run: python -m pip install -r requirements.txt
                      - run: python pipeline.py --input input --output output
                      - run: python report.py
                      - uses: actions/upload-pages-artifact@v5
                        with:
                          path: site
                      - id: deploy
                        uses: actions/deploy-pages@v5
                ```

                **How to read it:**

                | Line | Meaning |
                |---|---|
                | `needs: test` | Wait for the tests. If they're red, this job never starts |
                | `if: github.ref == …` | Only for `main`. A pull request isn't merged yet, so it mustn't change the page |
                | `permissions:` | What this job is allowed to do, and nothing more |
                | `upload-pages-artifact` | Pack the folder `site` |
                | `deploy-pages` | Put it on the internet |
                | `id: deploy` and `${{ … }}` | The step gets a name, so another line can ask it for the address of your page. That's where the link on GitHub comes from |

                If your pipeline stops because of broken data, the job stops too, and the old page stays online. That's your work from 9.4.

                ## Step 4. Send it through the same door

                ```
                git add .
                git commit -m "Publish the report after every merge"
                git push -u origin publish-report
                ```

                Open the pull request on GitHub. *You should see* that `test` is green, and that `publish` is **skipped**. That's right: it isn't merged yet.

                Merge it. Then open the page **Actions** of your project. There's a new run with two boxes, `test` and `publish`. When both are green, there's a link in the second box. Click it, and there's your page. 🎉

                Get the change on your computer:

                ```
                git switch main
                git pull
                ```

                ## Step 5. Show it

                On the first page of your project on GitHub, click the gear next to **About**, and tick **Use your GitHub Pages website**. Now everybody who opens your project sees the link. It's also a good link for your CV.

                Then run the checks.
            """),
            "objectives": [
                "**Step 2:** `report.py` makes a page with the total and both tables.",
                "**Step 3:** the job `publish` waits for the tests and only runs on `main`.",
                "**Step 4:** the page is online.",
            ],
            "check": checks.published,
            "questions": [
                {"id": "needs", "q": "Somebody deletes the line `needs: test`. What changes?",
                 "options": ["Nothing: GitHub always runs the tests before everything else",
                             "The page is published even when the tests are red",
                             "The page isn't published anymore, because the job waits for ever",
                             "The tests run twice, once for each of the two jobs"],
                 "answer": 1,
                 "explain": "Without it, both jobs start at the same time. The tests would still turn red, but the wrong page would already be online.",
                 "nudge": "What does the job `publish` wait for?"},
                {"id": "rollback", "q": "You merged a change, and now there's a mistake on the page. What's the fastest safe way back?",
                 "options": ["Repair the page by hand on the server",
                             "Revert the change with a pull request",
                             "Write a new version quickly, and merge it without the tests this once",
                             "Take the page offline until you know where the mistake is"],
                 "answer": 1,
                 "explain": "The way back is the same as the way forward, so it's quick and boring. Look for the mistake afterwards, when nobody is waiting.",
                 "nudge": "Git still has the version from before. How does it get online?"},
            ],
            "hints": [],
            "codex": {"title": "Continuous delivery", "text": md("""
                After the merge, the robot publishes the new version. Three lines keep it safe:

                ```yaml
                publish:
                  needs: test
                  if: github.ref == 'refs/heads/main'
                  permissions:
                    pages: write
                    id-token: write
                ```

                - `needs`: no publishing when the tests are red.
                - `if`: only from the main line, never from a pull request.
                - `permissions`: only what this job needs.

                **A way back:** revert the change with a pull request, and the old version goes online again. Never repair things by hand on the server, because the next merge would overwrite it.
            """)},
            "debrief": [("maya", "I have the link on my phone! And I didn't have to ask anybody. This is how I imagined it."),
                        ("lena", "Do you see what you have now? Code, tests, a robot, a live page. Many teams in real companies don't have all four.")],
        },
        # ------------------------------------------------------------------ 10.B
        {
            "id": "10.B",
            "type": "boss",
            "title": "Incident: more money than in the bank",
            "skill": "Reliability",
            "xp": 300,
            "coffee": 6,
            "story": [
                ("system", "Tuesday, 08:30 · #incidents"),
                ("maya", "Your report says we earned more than there is in our bank account. The difference gets bigger every day. All your checks are green. **What's going on?**"),
                ("priya", "Ehm. Marketing started **vouchers** last week. Did nobody tell you? 😳"),
                ("jonas", "Don't touch the pipeline yet! First, write a test that shows the bug."),
            ],
            "body": md("""
                Your tests are green, and the number is still wrong. How can that be? Tests only check the rules that you knew when you wrote them. Now there's a new rule.

                **The plan**

                1. **Show the bug with a test:** it must be red, and for the right reason.
                2. **Repair it,** and bring it to `main` with a pull request.
                3. **The interview:** Lena asks you how your team works.

                **Team trust: 3 points.** If the numbers or the tests are wrong in step 2, or if you give a wrong answer in the interview, it costs one point. A problem with Git or GitHub costs nothing.
            """),
            "phases": [
                {"title": "Show the bug with a test",
                 "text": md("""
                    Some orders have one more field now, next to `status` and `currency`:

                    ```json
                    "voucher": {"code": "FAN20", "percent": 20}
                    ```

                    **The new rule from Maya:** the customer pays 20 percent less for the whole order. So all items of this order bring in 20 percent less money, in both tables. The number of orders and items stays the same. Orders without a voucher don't have this field.

                    In your own project, start with a fresh branch:

                    ```
                    git switch main
                    git pull
                    git switch -c vouchers
                    ```

                    **Your turn:** in `tests/test_pipeline.py`, add a test for an order with a voucher. Your helper makes this easy: `order(voucher={"code": "FAN20", "percent": 20})`. Calculate the right revenue in your head, and check it in **both** tables.

                    **Don't change `pipeline.py` yet.** Run the tests:

                    ```
                    python -m pytest
                    ```

                    *You should see* one test that fails, with a line like `E       assert 10.0 == 8`. All the others still pass. This red test is your proof: you've understood the bug, and you'll know when it's gone.

                    Save it, then run the checks:

                    ```
                    git add .
                    git commit -m "Add a failing test for vouchers"
                    ```
                 """),
                 "check": checks.failing_test_first, "costs_heart": False},
                {"title": "Repair it and ship it",
                 "text": md("""
                    Now change `pipeline.py`, until all tests are green. Think about these two things:

                    - Both tables need the new rule.
                    - Most orders have no voucher. In plain Python, `order.get("voucher")` gives you `None` for them, and `order["voucher"]` stops with an error. In DuckDB, a field that's missing in **all** files is no column at all. So say which columns you expect, with `columns = {…}` in `read_json`.

                    **Look before you check.** Run `python -m pytest`. If something else turns red now, you're glad that you have the other tests.

                    Then take the normal way:

                    1. Commit, and `git push -u origin vouchers`.
                    2. Open a pull request. In the description, say what was wrong, and since when.
                    3. Wait for the green check, and merge it.
                    4. Run `git switch main` and `git pull`.

                    Run the checks. The game tries your pipeline with the orders of a shop that you've never seen, and then it looks at your main line.
                 """),
                 "check": checks.vouchers_fixed, "costs_heart": True},
                {"title": "The interview", "quiz": True,
                 "text": "It's 15:00, and the numbers match the bank to the cent. Lena brings two cups of coffee. \"One more round. I'm the stranger again, and I've seen the green check on your project.\""},
            ],
            "quiz": [
                {"id": "r1", "q": "\"Your tests were green, but the revenue was wrong. So what are the tests good for?\"",
                 "options": ["\"You're right, they didn't help here. From now on, I'll look at the numbers myself, every morning before you do.\"",
                             "\"The bug came from the marketing team, because nobody told us about the vouchers. The tests did what they should.\"",
                             "\"Tests protect the rules that we know. This one was new. Now it has a test, too, so this bug can't come back.\"",
                             "\"I need many more tests. With five hundred of them, something like this can't happen any more.\""],
                 "answer": 2,
                 "explain": "Honest about the limits, and clear about the value. You also showed the habit that they're looking for: a test for every bug.",
                 "nudge": "Which answer says what tests can do, and also what they can't do?"},
                {"id": "r2", "q": "\"It's five minutes before an important meeting. Your fix is ready, but one test is red. What do you do?\"",
                 "options": ["\"I merge it, because the meeting is more important, and I look at the test right after it. It's probably only the wording.\"",
                             "\"I delete the test, because the fix is more important, and I write a better one tomorrow.\"",
                             "\"I don't merge it. I tell the people in the meeting that the number is wrong, and by how much.\"",
                             "\"I change the number on the page by hand, so that it's right in the meeting, and I repair the code after that.\""],
                 "answer": 2,
                 "explain": "A red test means \"I don't know if this is safe\". A known mistake that everybody has heard about is better than a surprise.",
                 "nudge": "What do the people in the meeting need, really?"},
                {"id": "r3", "q": "\"How would you stop something like the vouchers from surprising you next time?\"",
                 "options": ["\"I'd look at every order by hand before the page is published, at least in the first months.\"",
                             "\"I'd compare our revenue with the payments, and agree with the shop that they tell us about changes.\"",
                             "\"I'd ask the shop's team not to use vouchers any more, because they make the calculation too difficult.\"",
                             "\"That can't happen again, because now there's a test for vouchers, and the robot runs it every time.\""],
                 "answer": 1,
                 "explain": "A comparison with a second source finds what no test of the code can see. And an agreement about the data is a **contract**, like in Level 5. One for the machine, one for the people.",
                 "nudge": "Maya found it with her bank account. Could a computer do this, too?"},
            ],
            "hints": [],
            "codex": {"title": "A test for every bug", "text": md("""
                When somebody reports a bug:

                1. Write a **test that fails** because of it. Now you've proved that you understand it.
                2. **Repair** the code, until the test is green.
                3. Send both together, in one **pull request**.

                This is called a **regression test**: the same bug can't come back without anybody noticing.

                Tests only know the rules that you knew. To find **new** surprises, compare your result with a second source, like the bank, and agree with the team that sends the data.
            """)},
            "debrief": [
                ("maya", "The same number on your page and in our bank account. I've printed it and put it on my wall. No joke."),
                ("jonas", "A red test first, then the fix. I might cry a little 🥲"),
                ("priya", "You know that new people here now copy *your* project when they start something? No pressure 😄"),
                ("lena", "When you started this level, nobody here dared to change anything. Now a robot says yes or no in one minute. You did that. You can take data from any source, build with it, prove that it's right, and ship it. **You're ready.** 🎉"),
                ("lena", "Put the link to your project in your CV, and practice with the mock interview on your Career page. Then apply, even if you don't have everything on the list. Almost nobody does."),
                ("lena", "And while you wait for the answers: many job ads also say \"cloud\" and \"Spark\". There's one more floor above us, and it has no walls. ☁️"),
            ],
            "reward_title": "Release Captain",
        },
    ],
}
