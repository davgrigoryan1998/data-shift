from ..checks import level9 as checks
from ._md import md

LEVEL = {
    "id": 9,
    "name": "Your Own Project",
    "topic": "Working from a brief, building a pipeline alone, proving that it's right, showing your work",
    "book": "Fundamentals of Data Engineering, Ch. 2 (The Data Engineering Lifecycle), as a checklist for your own design",
    "stage": "Playline opens a fan shop · one data engineer: you",
    "blurb": "The big project. You get a goal and messy data, but no steps. You choose the tools and write the code, and the game only looks at the result. At the end, you have a project of your own to show in an interview.",
    "missions": [
        # ------------------------------------------------------------------ 9.1
        {
            "id": "9.1",
            "type": "lore",
            "title": "No guide this time",
            "skill": "Foundations",
            "xp": 40,
            "coffee": 2,
            "story": [
                ("system", "Monday, 10:00 · #data-team"),
                ("maya", "News! Playline opens a **fan shop**: shirts, scarves, mugs. Another company runs it for us, and they send us files every night. I need the sales numbers."),
                ("lena", "This one is yours. All of it. I'll tell you *what* we need, and you decide *how*."),
                ("jonas", "And I'll try to break it 😈"),
            ],
            "body": md("""
                ## What's different now

                In the other levels, each task told you which file to create and what to write in it. At work, nobody does that. You get a **goal**, some data, and a few people you can ask. A task for a job interview (a "take-home task") works the same way.

                So in this level, the game doesn't look at your code. It runs your program and compares the **result** with the right one. Python with DuckDB, only SQL, or plain Python: everything is fine if the numbers are right.

                ## How to start when nobody tells you how

                1. **Read the brief twice.** Mark what goes in, what comes out, and every rule.
                2. **Ask about what's missing.** Five minutes of questions can save you two days of work.
                3. **Look at the data before you write code.** Count the rows, look for duplicates and for empty values. Every surprise that you find now is a bug that you won't have later.
                4. **Build the smallest version that runs from start to end.** One file in, one number out. It can be wrong! Then add one rule at a time.
                5. **Check each step against something you know.** Take one order and calculate it by hand.

                The fourth point is the most important one. Many people build the first part perfectly and never reach the end. A simple pipeline that runs is something you can improve every day.

                ## When you're stuck

                Being stuck is a normal part of this job, also for seniors. It helps to have a routine:

                - Read the **last line** of the error message first. Is it hard to understand? [Paste the whole message here](#error). The game can read the errors of your own project, too.
                - Make the problem **smaller**: one file, one order, one column.
                - Say out loud what you expect, and what you see. The bug is between these two.
                - Search the documentation for the *thing*, for example "duckdb read json", and not for your whole problem.
                - After 30 minutes without progress, take a break or ask somebody. Say what you want, what you tried, and what happened.

                ## Decisions

                You'll make many small choices: "Do I load everything again, or only the new files?" There's rarely one right answer. But you should be able to say **why** you chose it, and what's bad about it. In an interview, that's worth more than the code.

                ## Your advantage

                If you've ever tested software or data, you already think about what can go wrong. Many people who apply for data jobs show a pipeline that works on a good day. Few show what it does on a **bad** day. Task 9.4 is about exactly that.
            """),
            "objectives": [],
            "quiz": [
                {"id": "q1", "q": "You get a brief for a new pipeline. What do you do first?",
                 "options": ["Choose the tools",
                             "Read it again, and write down what's unclear",
                             "Create the folders and the empty files, so that you have a structure",
                             "Write the tests"],
                 "answer": 1,
                 "explain": "The tools depend on the problem. First you need to know what the problem is.",
                 "nudge": "What if you've misunderstood the goal?"},
                {"id": "q2", "q": "What's a good first version of a pipeline?",
                 "options": ["The loading part, finished and with all its tests, before you begin the next part",
                             "A diagram of the final system, with every table and every column in it",
                             "A very simple one that goes the whole way, from the raw file to an output",
                             "One that handles every special case, so that you never have to change it"],
                 "answer": 2,
                 "explain": "It shows early if the parts fit together. After that, each rule is a small change that you can check.",
                 "nudge": "Which one can you run and improve tomorrow?"},
                {"id": "q3", "q": "The brief says \"sales per day\". Which question is the most important to ask?",
                 "options": ["\"Which day should be at the top of the report, the newest or the oldest?\"",
                             "\"Is there a deadline, and who else is waiting for the report?\"",
                             "\"Which orders count as a sale, and in which time zone does the day start?\"",
                             "\"Which database do you like, and should the report be a CSV or a page?\""],
                 "answer": 2,
                 "explain": "Both answers change the numbers. You can't find them in the data, because they're decisions of the business.",
                 "nudge": "Which answer would change the numbers?"},
                {"id": "q4", "q": "Your total is 3% too high, and you don't know why. What helps the most?",
                 "options": ["Take 3% off, and write a comment that explains it",
                             "Find one day or one order that's wrong, and follow it through each step",
                             "Write the pipeline again, because then you'll find the mistake on the way",
                             "Load all the files again, because something may have been lost"],
                 "answer": 1,
                 "explain": "One wrong order that you can calculate by hand shows you the rule that's missing.",
                 "nudge": "Make the problem smaller."},
                {"id": "q5", "q": "In an interview: \"Why did you load all files again on each run?\" Which answer is the best?",
                 "options": ["\"I had read that most teams do it like this, so I didn't think about it any more.\"",
                             "\"It's always the best way, because then you can be sure that nothing is missing in the end.\"",
                             "\"It's 1 MB, so it takes a second. With 100 GB, I'd only load the new files.\"",
                             "\"Incremental loads are difficult, and I didn't have enough time to do that as well.\""],
                 "answer": 2,
                 "explain": "A reason, the limit of your choice, and what you'd do when things grow. That's how an engineer talks about a decision.",
                 "nudge": "Which answer has a reason, and also says when it would be wrong?"},
            ],
            "hints": [],
            "codex": {"title": "Working without a guide", "text": md("""
                **Read** the brief twice, **ask** what's missing, **look** at the data. Then build the **smallest version** that runs from start to end, and add one rule at a time.

                **Stuck?** Read the last line of the error. Make the problem smaller: one file, one order. Say what you expect and what you see.

                For each decision, know **why** you made it and **when** it would be wrong.
            """)},
            "debrief": [("lena", "Good. No code yet, please. First, let's see what the shop really sends us."),
                        ("jonas", "\"What can go wrong?\" is my favorite question. Take it with you.")],
        },
        # ------------------------------------------------------------------ 9.2
        {
            "id": "9.2",
            "type": "field",
            "title": "Get to know the data",
            "skill": "Foundations",
            "xp": 100,
            "coffee": 3,
            "story": [
                ("system", "Monday, 11:30 · #fan-shop"),
                ("maya", "The first two weeks of orders are here. I'd like to know how much we sell per day and country, and which kind of product sells best."),
                ("sam", "I haven't looked into the files. The shop company says they're \"self-explanatory\". Good luck 🙃"),
                ("lena", "Maya is in a meeting in ten minutes. Ask her the important things first."),
            ],
            "clarify": {
                "npc": "maya",
                "intro": "Maya has time for **3** questions. Which answers will change your numbers?",
                "pick": 3,
                "options": [
                    {"id": "a", "good": True, "text": "Which orders count as a sale?",
                     "reply": ("maya", "Orders that are **paid** or **shipped**. If somebody cancels or returns an order, it's no sale. And a new order isn't paid yet.")},
                    {"id": "b", "good": True, "text": "Which day does an order belong to?",
                     "reply": ("maya", "The day when the customer **ordered**, in **UTC**, like everything in Finance. Not the day when they paid.")},
                    {"id": "c", "good": True, "text": "People in Sweden and Brazil pay in their own currency. How do you want the revenue?",
                     "reply": ("maya", "In **euros**, with the exchange rate of the day of the order. There are no rates at the weekend, so take the last one before it. We do the same in Finance.")},
                    {"id": "d", "good": False, "text": "Should I use Python or SQL?",
                     "reply": ("maya", "I have no idea what that means for me 😄 You decide.")},
                    {"id": "e", "good": False, "text": "Can I get the customers' addresses too?",
                     "reply": ("daniel", "What for? You don't need them for sales per country. The best personal data is the data you never had.")},
                    {"id": "f", "good": False, "text": "Would you like a dashboard with animations?",
                     "reply": ("maya", "Two tables with the right numbers, please.")},
                ],
            },
            "body": md("""
                Look first, build later. In this task, you only read the data and count. You'll need what you find here in the next task.

                ## Step 1. Get the files

                In the VS Code terminal, in the project folder, run:

                ```
                python -m datashift.tools.new_project
                ```

                *You should see* one line:

                ```
                Delivery 481516: 14 order files (2027-01-11 to 2027-01-24), products.csv and rates.csv are in project/input/
                ```

                **How to read it:** the number after "Delivery" is yours. Every player gets different orders, so your numbers are different from everybody else's. If you ever damage a file, run the command again: it brings the same files back, and it never touches your code.

                ## Step 2. Look at one order

                In VS Code, open `project/input/orders_2027-01-12.jsonl`. Every line is one JSON object: an order, the way it looked at one moment.

                - `ordered_at` is when the customer ordered. `changed_at` is when this version of the order was made.
                - `items` is a list, because one order can have several products.

                Also open `products.csv` and `rates.csv`. In `rates.csv`, `per_euro` says how much of a currency you get for 1 euro.

                ## Step 3. Read all files at once

                Use DuckDB, because it can read JSON files directly. In the VS Code terminal, in the project folder, start it:

                ```
                duckdb
                ```

                At the DuckDB prompt (`D`), run this first. Without it, DuckDB shows all times in your computer's time zone:

                ```sql
                SET TimeZone = 'UTC';
                ```

                Now make a view, so you don't have to type the path again and again:

                ```sql
                CREATE VIEW orders AS
                SELECT * FROM read_json('project/input/orders_*.jsonl');
                ```

                Look at everything that happened to one order:

                ```sql
                SELECT order_id, changed_at, status
                FROM orders
                WHERE order_id = 'S100001'
                ORDER BY changed_at;
                ```

                *You should see* a few rows for the same order, for example `new`, then `paid`, then `shipped`. **How to read it:** the files don't have one line per order. They have one line per **change**.

                ## Step 4. Open the list of items

                To count products, you need one row per item. `unnest` does that:

                ```sql
                SELECT order_id, unnest(items, recursive := true)
                FROM orders
                LIMIT 5;
                ```

                `recursive := true` also gives every field of an item its own column. Without it, you'd get one column with the whole item in it.

                *You should see* the columns `order_id`, `sku`, `quantity` and `unit_price`. An `sku` is the shop's short name for a product.

                ## Step 5. Your turn

                Answer the questions below with your own queries. They're about the things that make this data difficult. Type `.quit` when you're done, then press **Run checks**.
            """),
            "objectives": [
                "**Step 1:** the shop's files are in `project/input/`.",
                "**Steps 2–4:** you've looked at the orders, the products and the rates.",
                "**Step 5:** you've answered every question.",
            ],
            "check": checks.data_arrived,
            "questions": [
                {"id": "lines", "kind": "number", "q": "How many **lines** are in all order files together?", "unit": "lines",
                 "answer_fn": checks.count_lines,
                 "explain": "`SELECT count(*) FROM orders;` That's the number to compare with later: if your pipeline reads fewer lines, it has lost some.",
                 "nudge": "The view from step 3 reads all files. Count its rows."},
                {"id": "orders", "kind": "number", "q": "And how many **different orders** are that?", "unit": "orders",
                 "answer_fn": checks.count_orders,
                 "explain": "`SELECT count(DISTINCT order_id) FROM orders;` It's about a third of the lines. If you count every line, you get almost three times the revenue.",
                 "nudge": "Every order has its own `order_id`. Count each one only once."},
                {"id": "newest", "q": "An order has several lines. Which one tells you how the order looks **now**?",
                 "options": ["The last line of this order in the newest file",
                             "The one with the newest `changed_at`",
                             "The first one",
                             "The one with the highest price, because nothing is missing there"],
                 "answer": 1,
                 "explain": "The shop sometimes sends an old line again, days later. So the last line in the files can be an old version, and only `changed_at` tells you the truth.",
                 "nudge": "Can you trust the order of the lines? Which column says when a version was made?"},
                {"id": "staff", "kind": "number", "q": "Playline's own team tests the shop with an address that ends with `@playline.example`. How many **different orders** are from them?", "unit": "orders",
                 "answer_fn": checks.count_staff_orders,
                 "explain": "`SELECT count(DISTINCT order_id) FROM orders WHERE customer.email LIKE '%@playline.example';` Nobody paid for these, so they aren't sales.",
                 "nudge": "The email is inside `customer`, so write `customer.email`. Then use `LIKE`, and count each order once."},
                {"id": "unlisted", "kind": "number", "q": "How many **different products** were ordered that aren't in `products.csv`?", "unit": "products", "answer": 2,
                 "explain": "`SHIRT-RETRO` and `SOCKS-GREEN`. A normal `JOIN` with the products would silently drop them, and their revenue with them.",
                 "nudge": "Get the different `sku` values with `unnest`. Compare them with `SELECT sku FROM 'project/input/products.csv'`, by eye or with `NOT IN`."},
                {"id": "rates", "kind": "number", "q": "The orders are from 11 to 24 January. On how many of these 14 days is there **no exchange rate**?", "unit": "days", "answer": 4,
                 "explain": "Both Saturdays and both Sundays. If you join the rates on the same day, you lose all weekend orders from Sweden and Brazil.",
                 "nudge": "Look at the days in `rates.csv` from 11 January on. Which days of the month are missing?"},
                {"id": "utc", "q": "An order from Brazil says `\"ordered_at\": \"2027-01-11T22:30:00-03:00\"`. On which day does it belong in Maya's report?",
                 "options": ["11 January", "12 January", "10 January", "It depends on when it was paid"],
                 "answer": 1,
                 "explain": "`-03:00` means 3 hours behind UTC. In UTC it's already 01:30 on 12 January, and Finance uses UTC days.",
                 "nudge": "Brazil is 3 hours behind UTC. What time is it in UTC at this moment?"},
            ],
            "hints": [],
            "codex": {"title": "Looking at new data", "text": md("""
                Before you build, find out:

                - **What is one row?** An order, an item, or a change of an order?
                - **Duplicates:** compare `count(*)` with `count(DISTINCT id)`.
                - **What's missing?** Days without data, ids that aren't in the other table.
                - **Test data:** your own team is often in there.
                - **Units:** currency, cents, time zone.

                DuckDB reads JSON lines directly, and `unnest` makes one row per item of a list:

                ```sql
                SET TimeZone = 'UTC';
                SELECT order_id,
                       unnest(items, recursive := true)
                FROM read_json('orders_*.jsonl');
                ```
            """)},
            "debrief": [("jonas", "Old lines that come again, products that nobody told us about, no rates on Sundays… \"Self-explanatory\", they said 😂"),
                        ("lena", "You've found all of that before you wrote a single line of code. That's how it should be.")],
        },
        # ------------------------------------------------------------------ 9.3
        {
            "id": "9.3",
            "type": "field",
            "title": "Build it your way",
            "skill": "Python",
            "xp": 200,
            "coffee": 5,
            "story": [
                ("system", "Tuesday, 09:00 · #fan-shop"),
                ("lena", "Here's the brief. Everything in it is a promise to Maya. Everything that's not in it is your decision."),
                ("maya", "Take the time you need. I'd rather have the right numbers on Friday than wrong ones today."),
                ("jonas", "I'll run it with the files of *another* shop too. So don't write any day or any number into your code 😉"),
            ],
            "body": md("""
                ## The brief

                Write a program in `project/pipeline.py`. It reads a folder with the shop's files, and writes two tables. This is how you run it, in the VS Code terminal, in the project folder:

                ```
                python project/pipeline.py --input project/input --output project/output
                ```

                **Table 1: `daily_sales.csv`**, one row for each day and country that has sales

                | column | meaning |
                |---|---|
                | day | the UTC day of `ordered_at`, like `2027-01-12` |
                | country | like `SE` |
                | orders | how many orders |
                | items | how many pieces: a quantity of 3 counts as 3 |
                | revenue_eur | quantity × price of all items, in euros, 2 decimals |

                **Table 2: `category_sales.csv`**, one row for each category

                | column | meaning |
                |---|---|
                | category | from `products.csv`, or `unknown` if the product isn't in there |
                | items | how many pieces |
                | revenue_eur | in euros, 2 decimals |

                **The rules**

                1. Only the **newest version** of an order counts (`changed_at`).
                2. A sale is an order with the status `paid` or `shipped`.
                3. Orders from `@playline.example` don't count.
                4. Use the exchange rate of the order's UTC day. If this day has none, use the last one before it.
                5. You can run it as often as you like, and the result stays the same.
                6. When new files arrive in the input folder, the next run includes them.

                ## The first ten lines

                These lines read the two options from the command, like your load script in Level 3. You can start with them:

                ```python
                import argparse
                from pathlib import Path

                parser = argparse.ArgumentParser()
                parser.add_argument("--input", type=Path, required=True)
                parser.add_argument("--output", type=Path, required=True)
                args = parser.parse_args()
                args.output.mkdir(parents=True, exist_ok=True)

                print("Reading from", args.input)
                ```

                `type=Path` turns the text from the command into a path, so `args.input / "rates.csv"` is a file in that folder. `required=True` means that the program doesn't start without this option. `mkdir` makes the output folder, also if the folder above it is missing (`parents=True`).

                Always use `args.input` and `args.output` for your paths. The checks use other folders than you do.

                ## If you don't know where to start

                This is one possible way. After each step, run your program and look at the result.

                1. Read all order files, and print the number of lines. You know the right number from 9.2.
                2. Keep the newest version of each order. You know that number too.
                3. Remove what isn't a sale, and count the orders per day and country. Write this to `daily_sales.csv`. Now you have a small pipeline that runs from start to end!
                4. Open the items, and add `items` and the revenue. First only for the countries that pay in euros.
                5. Add the exchange rates, and then the second table.

                You've done most of this before:

                | You need | You've used it in |
                |---|---|
                | reading JSON and removing duplicates | 2.6 |
                | a query inside a Python script | 2.3 and 3.2 |
                | the newest row of each group (`row_number`) | 1.8 and 2.6 |
                | writing a file with `COPY … TO` | 2.3 |
                | plain Python with dictionaries | 1.P2 and 1.P3 |

                The exchange rate of the weekend is new: you need the **last known value**. DuckDB has a join for that, the `ASOF JOIN`. Try it with something small. A coffee costs 2.50 from 4 May, and 2.80 from 8 May. What did Ana pay on 6 May, and Ben on 10 May? Start `duckdb` in the terminal, and paste this:

                ```sql
                WITH prices(day, coffee) AS (
                    VALUES (DATE '2026-05-04', 2.50), (DATE '2026-05-08', 2.80)
                ),
                guests(name, day) AS (
                    VALUES ('Ana', DATE '2026-05-06'), ('Ben', DATE '2026-05-10')
                )
                SELECT g.name, g.day, p.coffee
                FROM guests g
                ASOF LEFT JOIN prices p ON p.day <= g.day
                ORDER BY g.name;
                ```

                *You should see* 2.50 for Ana and 2.80 for Ben, although there's no price for these two days.

                **How to read it:** `VALUES` makes a small table out of the values that you write down. Then, for each guest, the join takes only the **newest** price that isn't after their day. Your rates also have a currency, so your join needs a second condition. Type `.quit` to leave DuckDB.

                In plain Python, it's the same idea: take the newest rate that isn't after the day of the order.

                ## Check yourself first

                Before you press **Run checks**, compare the two tables: the sum of `revenue_eur` must be the same in both, except for a few cents. Then take one order from Sweden, calculate it by hand, and look for it in your data.

                ## What the checks do

                They run your program in a temporary folder, so your own files stay as they are. First with your files, then a second time, and then with the files of a shop that you've never seen. They don't look at your code.
            """),
            "objectives": [
                "`project/pipeline.py` runs with `--input` and `--output`.",
                "Both tables follow all the rules of the brief.",
                "A second run gives the same result, and new files are included.",
            ],
            "check": checks.pipeline,
            "hints": [],
            "codex": {"title": "The last known value", "text": md("""
                Exchange rates and prices often have gaps. For a day without a value, use the **last one before it**. Never use a later one: on that day, nobody knew it yet.

                DuckDB and some other databases have a join for this:

                ```sql
                SELECT o.order_id, r.per_euro
                FROM orders o
                ASOF LEFT JOIN rates r
                  ON r.currency = o.currency
                 AND r.day <= o.day;
                ```

                The last condition finds the newest rate that isn't after the order. `LEFT` keeps orders without any rate, so you can see them.

                In plain Python, with a sorted list:

                ```python
                known = [rate for day, rate in rates
                         if day <= order_day]
                rate = known[-1]
                ```
            """)},
            "debrief": [("maya", "I compared a day with the shop's own invoice. It's the same, to the cent. 🎯"),
                        ("jonas", "It also works with the files of another shop. Hm. I need to try harder."),
                        ("lena", "Nobody told you how, and it works. Remember this moment when you read a job ad and think \"I can't do that\".")],
        },
        # ------------------------------------------------------------------ 9.4
        {
            "id": "9.4",
            "type": "field",
            "title": "Never publish a wrong number",
            "skill": "Reliability",
            "xp": 150,
            "coffee": 4,
            "story": [
                ("system", "Thursday, 14:00 · #fan-shop"),
                ("jonas", "My turn 😈 I cut one of your files in half. Your pipeline said \"done\", and Maya's numbers were too low. Nobody noticed."),
                ("maya", "That's the worst case for me. No numbers is bad. **Wrong** numbers that look right are much worse."),
                ("lena", "So teach it to say no."),
            ],
            "body": md("""
                Everybody can show a pipeline that works with good data. This task makes yours special: it notices broken data, says what's wrong, and doesn't touch the old result.

                ## The brief, part two

                Your program must **stop** in each of these five cases:

                | What happened | The message must have |
                |---|---|
                | A file is cut off in the middle of a line | the day of the file, like `2027-01-24` |
                | The file of a day is missing between two others | the missing day |
                | A quantity is 0 or negative | the `order_id` |
                | There's no exchange rate for a currency | the `order_id` or the currency |
                | An order has a status that nobody knows | the `order_id` or the status |

                "Stop" means three things:

                1. The program ends with an **exit code** that isn't 0. That's how Airflow and other tools know that something failed.
                2. The message says **where** the problem is. "Something went wrong" helps nobody at 3 in the morning.
                3. The output files from the last good run **stay as they are**.

                And of course: a good delivery still goes through, without a false alarm. When the shop sends a repaired file, the next run works again.

                The statuses that you know are `new`, `paid`, `shipped`, `returned` and `cancelled`.

                ## How to stop

                In Python, `sys.exit` with a text prints the text and ends the program with exit code 1:

                ```python
                import sys

                if quantity <= 0:
                    sys.exit(f"Order {order_id} has the quantity {quantity}")
                ```

                An error that you don't catch also ends with exit code 1. If its message already says where the problem is, you don't have to do anything.

                ## First check, then write

                The order inside your program matters: read everything, check everything, calculate, and write the files **at the very end**. If you keep a DuckDB file between two runs, use a transaction, so a broken file doesn't stay in there half loaded. You did that in Level 3.

                ## Try it yourself

                Make a copy of your input folder, and break something in the copy. In the VS Code terminal, in the project folder:

                ```
                Copy-Item -Recurse project/input project/broken
                ```

                Now open a file in `project/broken` in VS Code. Change a quantity to `-2`, save, and run your pipeline with this folder:

                ```
                python project/pipeline.py --input project/broken --output project/output
                ```

                Then ask PowerShell for the exit code of the last program:

                ```
                $LASTEXITCODE
                ```

                *You should see* your own message, and then `1`. If you see `0`, the pipeline thinks that everything is fine.

                **Your turn:** try all five cases. To start again with good files, delete the folder `project/broken` and copy it again.

                ## What the checks do

                They break the data in the same five ways, but in files and orders that they choose. This idea has a name: when you put faults in on purpose to see if your checks find them, it's called **fault injection**.
            """),
            "objectives": [
                "The pipeline stops in all five cases, with an exit code that isn't 0.",
                "The message says where the problem is.",
                "The old output stays, and a repaired delivery works again.",
            ],
            "check": checks.stops_on_broken_data,
            "questions": [
                {"id": "skip", "q": "A colleague says: \"Just skip the broken lines, then it always runs.\" What's the problem?",
                 "options": ["The run takes longer",
                             "The numbers are too low, and nobody knows it",
                             "Python can't go on after a line that it couldn't read",
                             "There's no problem, if the script runs to its end each night"],
                 "answer": 1,
                 "explain": "Skipping can be right, but only if you count the skipped lines, show the number, and stop when there are too many.",
                 "nudge": "What does Maya see on her page?"},
                {"id": "exit", "q": "Your pipeline runs in Airflow every night. How does Airflow know that a run failed?",
                 "options": ["It reads the text that you print, and looks for the word `ERROR`",
                             "It looks at the exit code: 0 is good, everything else is a failure",
                             "It compares the output files with the ones from the night before",
                             "It doesn't: somebody has to look into the log every morning"],
                 "answer": 1,
                 "explain": "So `print(\"ERROR\")` alone isn't enough. The run would be green.",
                 "nudge": "A `BashOperator` starts your program. What does it get back at the end?"},
            ],
            "hints": [],
            "codex": {"title": "Failing the right way", "text": md("""
                Wrong numbers are worse than no numbers. A good pipeline:

                - **checks first**, and writes only at the end
                - ends with an **exit code** that isn't 0
                - says **where** the problem is: file, day, id
                - keeps the **last good result**

                ```python
                import sys
                sys.exit("orders_2027-01-24: cut off")
                ```

                **Fault injection:** break the data on purpose, and see if your checks find it. A check that has never failed may not work at all.
            """)},
            "debrief": [("jonas", "I tried everything. It said no every time, and it even told me which line I had changed. I give up 🏳️"),
                        ("maya", "So if there's a number on my page, I can trust it. That's all I've ever wanted from a data team.")],
        },
        # ------------------------------------------------------------------ 9.5
        {
            "id": "9.5",
            "type": "field",
            "title": "Show your work",
            "skill": "Foundations",
            "xp": 100,
            "coffee": 3,
            "story": [
                ("system", "Friday, 11:00 · #data-team"),
                ("lena", "Imagine that I'm hiring, and I open your project. I have **two minutes**. What do I see?"),
                ("priya", "Honestly? Before I read any code, I read the README. No README, next person."),
            ],
            "body": md("""
                A README is the first page of a project. It answers questions before anybody asks them. For your portfolio, it's more important than the code, because more people read it.

                ## Step 1. Write the README

                In VS Code, create `project/README.md`. It needs these parts. Use your own words, at least 150 in total:

                1. **A title, and what the project does.** Two or three sentences: what goes in, what comes out, who needs it.
                2. **A picture** of the data flow (step 2).
                3. **How to run it.** One line to install (`pip install …`), one line to run. Somebody else should be able to copy both.
                4. **Decisions.** What was difficult in this data, and what did you do? For example the old lines that come again, or the weekend rates. Two or three decisions are enough, each with a reason.
                5. **Data checks.** What does your pipeline check, and what happens with broken data?
                6. **What I'd do next.** Be honest about what's missing. That shows more experience than "it's perfect".

                Start with this, and fill it in:

                ```markdown
                # Fan shop sales pipeline

                (what goes in, what comes out, who needs it)

                ## Run it

                ## Decisions

                ## Data checks

                ## What I'd do next
                ```

                To see how it looks, press `Ctrl+Shift+V` in VS Code.

                ## Step 2. Draw the data flow

                You don't need a drawing program. GitHub turns a text like this into a diagram. It's called **Mermaid**. Put it below your first sentences, and change it, so it shows *your* pipeline:

                ````markdown
                ```mermaid
                flowchart LR
                    A[Order files] --> B[Newest version of each order]
                    B --> C{Checks}
                    C -- broken --> D[Stop, keep the old result]
                    C -- good --> E[daily_sales.csv]
                    C -- good --> F[category_sales.csv]
                ```
                ````

                VS Code may show only the text. On GitHub, it's a real picture.

                ## Step 3. Decide what goes into Git

                The code and the README belong in Git. The output doesn't: everybody can make it again. Create the file `project/.gitignore` with these three lines:

                ```
                output/
                broken/
                __pycache__/
                ```

                The input files can go in this time. They're small, and all the customers are made up. With real customers, you'd **never** do that.

                ## Step 4. Commit

                In the VS Code terminal, in the project folder:

                ```
                git add project
                git status
                ```

                *You should see* your files under "Changes to be committed", for example `new file: project/pipeline.py`, and nothing from `project/output`. Then save them:

                ```
                git commit -m "Add the fan shop pipeline"
                ```

                Now run the checks.

                **What comes next:** in Level 10, your project gets its own place on GitHub, where employers can see it. So read your README once more, like a stranger.
            """),
            "objectives": [
                "**Steps 1–2:** `project/README.md` has all six parts, with a picture.",
                "**Steps 3–4:** your project is in a commit, without the output.",
            ],
            "check": checks.readme,
            "hints": [],
            "codex": {"title": "A README that gets read", "text": md("""
                In two minutes, a reader wants to know:

                - **What** does it do, and for whom?
                - What does it **look** like? One picture.
                - How do I **run** it? Lines to copy.
                - **Why** is it built this way? Two or three decisions with reasons.
                - How do you know it's **right**?
                - What's **missing**?

                Code and README go into Git. Outputs, passwords and real people's data don't.
            """)},
            "debrief": [("priya", "Two minutes, and I know what it does, why, and what's missing. I'd invite you."),
                        ("lena", "Me too. But a project isn't finished when it's on GitHub. It's finished when nobody uses it anymore. Talk to you on Monday 😄")],
        },
        # ------------------------------------------------------------------ 9.B
        {
            "id": "9.B",
            "type": "boss",
            "title": "Incident: the shop has a new version",
            "skill": "Ingestion",
            "xp": 300,
            "coffee": 6,
            "story": [
                ("system", "Thursday, 07:10 · #incidents"),
                ("maya", "There are no new shop numbers since Tuesday. Or are they wrong? I don't know what to believe. I present them at **noon**."),
                ("sam", "The shop company wrote: \"We've updated our system. Everything works as before.\" 🙄"),
                ("lena", "It's your pipeline, and you know it best. Tell us what you need."),
            ],
            "body": md("""
                Every source changes one day, and the message about it comes late or never. Today, nobody gives you the solution.

                **The plan**

                1. **Find out what changed:** get the new files and compare them with the old ones.
                2. **Repair it:** both versions must work, because the old files are still there.
                3. **The interview:** Lena asks you about your project, like somebody who wants to hire you.

                **Team trust: 3 points.** A failed check in step 2, or a wrong answer in the interview, costs one point.
            """),
            "phases": [
                {"title": "Find out what changed",
                 "text": md("""
                    Get the third week. In the VS Code terminal, in the project folder:

                    ```
                    python -m datashift.tools.new_project --next-week
                    ```

                    *You should see* the same delivery number as before, but now with 21 order files, until 2027-01-31.

                    Run your pipeline:

                    ```
                    python project/pipeline.py --input project/input --output project/output
                    ```

                    What happens depends on how you built it. Maybe it stops with an error. Maybe it says that everything is fine, and that's more dangerous. If it runs, compare the last days of `daily_sales.csv` with the days before.

                    Then compare a file from before the change with a new one. Look at one line of `orders_2027-01-26.jsonl` and one line of `orders_2027-01-28.jsonl`, field by field. **Three** things are different. Find them all before you change your code.

                    Run the checks when you're ready. They only look if the new files are there.
                 """),
                 "check": checks.next_week, "costs_heart": False},
                {"title": "Repair it",
                 "text": md("""
                    Change `project/pipeline.py`, so it understands the old **and** the new version. The rules of the brief are the same as before.

                    Three things to think about:

                    - One order can have an old line and a new line. It's still one order.
                    - The day of the change is different for another shop. So don't look at the date. Look at the line itself.
                    - Your checks for broken data must still work, for both versions.

                    A good place for this is right after reading: turn each new line into the old shape, or both into one shape of your own. Then the rest of your code doesn't have to know that there are two versions.

                    **Look before you check.** A failed check costs a trust point here. Compare the sums of `revenue_eur` in both tables. Compare the days of the third week with the days before: a day with 100 times the revenue can't be right.
                 """),
                 "check": checks.new_version, "costs_heart": True},
                {"title": "The interview", "quiz": True,
                 "text": "It's 11:40. Maya has her numbers. Lena closes the door, smiles, and says: \"Let's practice. I'm a stranger, and you've applied for a job. Tell me about this project.\""},
            ],
            "quiz": [
                {"id": "r1", "q": "\"Tell me about your project.\" How do you start?",
                 "options": ["\"I used Python 3.13 and DuckDB. There's a function for each step, a folder for the raw files, and I also wrote tests with pytest.\"",
                             "\"It's just a small thing from a course, so please don't expect too much. I could have done some parts better.\"",
                             "\"Finance needed daily sales out of messy order files. My pipeline gives them the right numbers, and stops when the data is broken.\"",
                             "\"First I created a folder and opened VS Code. Then I installed DuckDB, looked at the files, and began with the function that reads the orders.\""],
                 "answer": 2,
                 "explain": "The problem, what you built, and what makes it good, in two sentences. The tools come after that, when they ask.",
                 "nudge": "Which answer would Maya understand too?"},
                {"id": "r2", "q": "\"How do you know that your numbers are right?\"",
                 "options": ["\"The program ran without errors, and I started it several times to be sure.\"",
                             "\"I followed single orders by hand, and I broke the input to test my checks.\"",
                             "\"They look realistic, and they fit together with the numbers from the week before.\"",
                             "\"A colleague with more experience looked at the code and didn't find any mistakes.\""],
                 "answer": 1,
                 "explain": "Three different kinds of proof. Most candidates can't answer this question well, so it's a good place to stand out.",
                 "nudge": "A program can run without errors and still be wrong. What did you do in 9.3 and 9.4?"},
                {"id": "r3", "q": "\"The shop grows, and now you get 200 GB a day. What would you change?\"",
                 "options": ["\"Nothing. It works, and I'd only change it when somebody complains about the speed.\"",
                             "\"I'd write everything again in Spark, because that's what big companies use for this much data.\"",
                             "\"I'd measure what's slow, and load only new files. If one machine isn't enough, I'd look at a cluster.\"",
                             "\"I'd rent the biggest computer that the cloud has, so that the code can stay exactly as it is now, for ever.\""],
                 "answer": 2,
                 "explain": "Measure first, then the simplest change that helps, and big tools only when you need them. The rules and the checks stay the same.",
                 "nudge": "What do you do before you change something for speed?"},
            ],
            "hints": [],
            "codex": {"title": "When a source changes", "text": md("""
                Every source changes one day. Three habits help:

                - **Turn it into one shape** right after reading. The rest of the code never sees two versions.
                - Look at the **data itself** (a field, a version number), not at the date of the change.
                - Keep the **old version** working, because one day you'll load the old files again.

                Loud changes, like a missing field, stop the pipeline. **Silent** ones are worse: euros become cents, and everything still runs. A check like "is today more than ten times yesterday?" finds them.
            """)},
            "debrief": [
                ("maya", "The numbers were there at noon, and they were right. Nobody in the meeting even knew that there was a problem. Perfect."),
                ("jonas", "And I couldn't break it. Again. I'm a little proud of you, but don't tell anybody."),
                ("lena", "You started this level with an empty folder and a page of rules. Nobody showed you how. You looked, you asked, you built it, you proved it, and you repaired it. **That's the job**, and now you've done it alone. 🎉"),
                ("lena", "There's one more thing that teams ask for: can you change it next month without breaking it? For that, you need tests, a robot, and a home for your project where everybody can see it. That's your next level."),
            ],
            "reward_title": "Project Owner",
        },
    ],
}
