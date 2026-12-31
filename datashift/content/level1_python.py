"""Level 1, the Python warm-up (1.P1 to 1.P3): from print() to a function that makes players, right before task 1.3.

The player writes three small scripts in practice/. The game runs them, and tries them with values of its own.
Examples marked "python watch" can be played step by step on the page (see datashift/watch.py).

`added_later`: these tasks were added after the first players finished Level 1. They don't lock anyone who is already past them.
"""
from ..checks import python_task as checks
from ._md import md


def _money(v: float) -> str:
    return f"{v:.2f}" if v else "0"


# The bets of 1.P2, written the way the guide shows them. The checks compare the player's list with the same data.
BETS = "bets = [\n" + "".join(
    f'    {{"player": "{b["player"]}", "stake": {_money(b["stake"])}, "status": "{b["status"]}", "payout": {_money(b["payout"])}}},\n'
    for b in checks.TODAY) + "]"

PYTHON_TASKS = [
    # ------------------------------------------------------------------ 1.P1
    {
        "id": "1.P1",
        "added_later": True,
        "type": "field",
        "title": "Your first Python script",
        "skill": "Python",
        "xp": 40,
        "coffee": 2,
        "story": [
            ("lena", "The database runs, but it's empty. Next we'll fill it with a thousand fake players. Nobody types those by hand: a **Python** script does it."),
            ("lena", "You'll use two languages every day here. SQL asks the questions, and Python does the work. Never written a line of it? Perfect, then we start from zero, in three short tasks."),
            ("sam", "I have a nice small one to start with. Support asks me all day: \"What do I get if my bet wins?\" I still do it in my head, and I'm not good at it 🙈"),
        ],
        "body": md("""
            A **script** is a text file with instructions. Python reads it from top to bottom and does what each line says. That's really all there is to it.

            The examples in these three tasks are short, so **type them yourself**. It's slower than copying, but that's how they stay in your head.

            ## Step 1. Turn on the project's Python

            **Why:** the folder `.venv` holds a Python that belongs only to this project, with every library that your scripts will need. It's called a **virtual environment**. You turn it on once in every new terminal.

            **Where:** in VS Code, with the `data-shift` folder open, like in task 1.2. Open a terminal with **Terminal → New Terminal** and type:

            ```
            .\\.venv\\Scripts\\Activate.ps1
            ```

            *You should see* `(.venv)` at the start of the line. It has to be there every time you run a script, so look for it.

            If PowerShell says *running scripts is disabled on this system*, type `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, press Enter, and try again. You do this only once.

            ## Step 2. Create a script and run it

            **Where:** in VS Code, in the file list on the left.

            1. Right-click an empty spot in the list, choose **New Folder…** and call it `practice`.
            2. Right-click the `practice` folder, choose **New File…** and call it `bet.py`. The `.py` at the end says that it's Python.
            3. Type this line into the file, and save it with **Ctrl+S**:

            ```python
            print("Hello, Playline!")
            ```

            VS Code may offer to install the **Python** extension from Microsoft. Say yes: it marks mistakes while you type.

            Now run your script. In the terminal, type:

            ```
            python practice/bet.py
            ```

            *You should see:* `Hello, Playline!`

            `print` shows something in the terminal. Two habits that save you a lot of time:

            - **Save before you run.** Python reads the file on your disk, not the one on your screen. A dot ● on the file's tab means "not saved yet".
            - **Press ↑ in the terminal.** It brings back your last command, so you never have to type it twice.

            ## Step 3. Give names to values

            Sam's question: Anna bet 12.50 euros on **odds** of 2.4, and she won. What does she get? Odds say how many times the stake comes back when a bet wins.

            Delete the line in your file, and type these:

            ```python
            player = "anna"
            stake = 12.50
            odds = 2.4
            money = stake * odds

            print(player, money)
            ```

            Save it and run it again. *You should see:* `anna 30.0`

            **How to read it:** `stake = 12.50` means "from now on, `stake` stands for 12.50". A name like this is called a **variable**. The `*` multiplies, and `/` divides.

            Every value has a type:

            | you write | its type | what it is |
            |---|---|---|
            | `"anna"` | `str` (string) | text, always in quotes |
            | `12.50` | `float` | a number with decimals, always with a **point**, never with a comma |
            | `7` | `int` (integer) | a whole number |

            ## Step 4. Make a sentence

            **Why:** you can't send `anna 30.0` to a player.

            Replace the last line of your script with this one, and run it:

            ```python
            print(f"{player} gets {money:.2f} euros")
            ```

            *You should see:* `anna gets 30.00 euros`

            The `f` before the quote makes it an **f-string**: a text with holes. Python fills every `{ }` with the value of the name inside. The `:.2f` means "with two decimals", the way people write money.

            ## Step 5. Break it on purpose

            **Why:** every programmer sees errors, all day long. You don't have to avoid them. You have to be able to read them.

            In the last line, change `money` to `mony`, save the file, and run it. *You should see something like this:*

            ```
            Traceback (most recent call last):
              File "C:\\Users\\…\\data-shift\\practice\\bet.py", line 6, in <module>
                print(f"{player} gets {mony:.2f} euros")
                                       ^^^^
            NameError: name 'mony' is not defined. Did you mean: 'money'?
            ```

            Read it **from the bottom up**:

            1. **The last line says what's wrong.** Python doesn't know the name `mony`. It even guesses what you meant.
            2. **The line with `File` says where:** in `bet.py`, in line 6. VS Code shows the line numbers on the left.

            Now let the game read it, too. Mark the whole message in the terminal with the mouse, copy it with **Ctrl+C**, and [paste it here](#error). *You should see* the two lines that matter, the place in your file, and what's wrong in plain words.

            This works with every error in this course, also with SQL and with the tools of the next levels. You find the same button on every task page: **Paste an error message**, or just **Error?** in a small window.

            Put the right name back, and run it until your sentence is there again. These four will visit you often:

            | the last line starts with | it usually means |
            |---|---|
            | `NameError` | a typing mistake in a name, or a text without its quotes |
            | `SyntaxError` | a bracket, a quote or a `:` is missing, in this line or in the one above |
            | `IndentationError` | the spaces at the start of a line are wrong (you'll meet them in step 6) |
            | `TypeError` | two values that don't fit together, like a text and a number |

            ## Step 6. Decide with if

            **Why:** Anna's bet can also lose, and then she gets nothing. So the script has to look at the result first.

            Change your script, so that it looks like this:

            ```python watch
            player = "anna"
            stake = 12.50
            odds = 2.4
            status = "won"

            if status == "won":
                money = stake * odds
            else:
                money = 0

            print(f"{player} gets {money:.2f} euros")
            ```

            Press **Watch it run** at the top of this code. You'll see line by line what Python does, and which lines it never reads.

            - `==` asks a question: are these two the same? A single `=` gives a name to a value.
            - The lines that belong to the `if` start with **four spaces**. In VS Code, press **Tab** once. These spaces aren't decoration: they tell Python where the block ends.
            - `if …` and `else` end with a `:`.

            Run your script. Then change `"won"` to `"lost"` and run it again. *You should see:* `anna gets 0.00 euros`

            ## Step 7. Your turn: Ben's bet

            Sam has a real case for you. Ben bet **8** euros on odds of **3.25**, and the match was **cancelled**, because it rained all day. When a match is cancelled, the player gets the stake back.

            **Your turn:** change your script for Ben.

            1. Give the four names at the top Ben's values. His `status` is `"cancelled"`.
            2. Add a third case between the `if` part and the `else` part. It starts with `elif`, which is short for "else, if":

            ```python
            elif status == "cancelled":
                money = ...
            ```

            Python doesn't know what the `...` should be. You do. *You should see:* `ben gets 8.00 euros`

            Is it something else? [Watch your own script run](#my-film): the game plays your file like the film in step 6, with your values.

            ## Step 8. Run the checks

            Press **Run checks**. The game runs your script, the same way you do. Then it tries three other bets: it puts other values at the top, and looks at what your script says. Your file stays as it is.
        """),
        "objectives": [
            "**Steps 1–2:** `(.venv)` is on, and `practice/bet.py` runs without an error.",
            "**Step 5:** you broke your script on purpose, and you can read what Python says about it.",
            "**Step 7:** the script knows what a player gets when a bet is won, lost or cancelled.",
            "**Step 8:** you've answered the questions in the steps, and all checks are green.",
        ],
        "script": "practice/bet.py",
        "check": checks.first_script,
        "questions": [
            {"id": "carla", "kind": "number", "q": "Another player bets **17.35** euros on odds of **3.4** and **wins**. How much does your script say?", "unit": "euros",
             "answer": 58.99,
             "explain": "17.35 × 3.4 = 58.99. You changed three values at the top, and the rest of the script did its work. That's the difference between a script and a calculator.",
             "nudge": "Change `stake`, `odds` and `status` at the top of your script, save it, and run it. Don't forget: a point, not a comma."},
            {"id": "text", "q": "What does `print(\"5\" * 3)` show?",
             "options": ["`15`", "`555`", "An error, because you can't multiply a text", "`5 5 5`"],
             "answer": 1,
             "explain": "`\"5\"` is in quotes, so it's a text, and `*` repeats a text. Numbers from files and web pages often arrive as text. `int(\"5\")` or `float(\"5.50\")` turns them into numbers.",
             "nudge": "Try it: one line in a new file is enough. Look at the quotes around the 5."},
            {"id": "braces", "q": "Imagine you run a script like yours, and the sentence comes out without the values. What's wrong in the `print` line?",
             "shows": [["You expect", "anna gets 30.00 euros"], ["The terminal shows", "{player} gets {money:.2f} euros"]],
             "options": ["`player` and `money` don't have a value yet", "The `f` before the first quote is missing",
                         "The curly brackets should be round ones", "`print` can't show variables"],
             "answer": 1,
             "explain": "Without the `f`, it's an ordinary text, and Python shows it exactly as you wrote it. No error, no warning. Only your eyes can find this one.",
             "nudge": "What makes a text with holes different from an ordinary text? Look at the line above, letter by letter."},
            {"id": "comma", "q": "In many countries, people write 12,50 with a comma. What does Python do with the line `stake = 12,50`?",
             "options": ["It reads it as 12.50, because it knows both ways to write a number",
                         "It stops with an error in this line, and says that the comma is wrong",
                         "It makes two numbers out of it, 12 and 50, without an error",
                         "It only takes the 12, and ignores everything after the comma"],
             "answer": 2,
             "explain": "In Python, a comma stands between two values. So this line is fine, and the error comes in another line, where you use `stake`. The line in the error message is where Python *noticed* the problem. The mistake can be higher up.",
             "nudge": "Try it in your script, and compare two lines: the one with the comma, and the one in the error message."},
        ],
        "hints": [],
        "codex": {"title": "Python: values, sentences and if", "text": md("""
            ```python
            # = gives a name to a value
            stake = 12.50
            print(f"{stake:.2f} euros")

            # == asks: is it the same?
            if status == "won":
                money = stake * odds
            elif status == "cancelled":
                money = stake
            else:
                money = 0
            ```

            The four spaces show Python which lines belong to the `if`.

            **An error? Read it from the bottom up.** The last line says what's wrong. The line with `File` says where Python noticed it.

            `"5"` is a text, `5` is a number. `int("5")` and `float("5.50")` turn text into numbers.
        """)},
        "debrief": [
            ("sam", "Eight euros back for Ben, and I can finally stop doing this in my head. Thank you! 🙌"),
            ("lena", "You wrote a script, you broke it, and you repaired it. That's most of the job, honestly. Next: not one bet, but many."),
        ],
    },
    # ------------------------------------------------------------------ 1.P2
    {
        "id": "1.P2",
        "added_later": True,
        "type": "field",
        "title": "Ten bets, one loop",
        "skill": "Python",
        "xp": 50,
        "coffee": 2,
        "story": [
            ("sam", "Your script was so good that support wants more 😄 These are ten bets from this morning. How much did people bet? How much do we keep? And who bets the most?"),
            ("lena", "Ten bets today, a hundred thousand next week. So you explain it to Python only once, for **one** bet, and it does the same with all the others. That's a **loop**, and data engineers live in loops."),
        ],
        "body": md("""
            Real data is never one value. It's a table: many rows, and every row has the same columns. In this task you'll keep a small table in Python, go through it row by row, and answer questions about it.

            **Where:** everything goes into a new file, `practice/bets.py`. You run it in the VS Code terminal, with `(.venv)` at the start of the line.

            ## Step 1. A list of bets

            In VS Code, right-click the `practice` folder, choose **New File…** and call it `bets.py`. These lines are long, so this time you can copy them:

            ```python
            THE_BETS

            print(len(bets))
            ```

            Save it and run it:

            ```
            python practice/bets.py
            ```

            *You should see:* `10`

            **How to read it:**

            - Square brackets `[ ]` make a **list**: many values in a fixed order, with commas between them.
            - Curly brackets `{ }` make a **dictionary**: values with names. Here, every dictionary is one bet, like one row of a table, and the names are the columns.
            - So `bets` is a list of ten dictionaries: a small table. `len()` counts what's in it.

            ## Step 2. Take one bet out

            Type these lines at the end of your file, and run it:

            ```python
            print(bets[0])
            print(bets[0]["player"])
            print(bets[-1]["stake"])
            ```

            *You should see* the `10` again, and below it the whole first bet, then `anna`, then `12.0`.

            **Why is the `10` still there?** Python always runs the whole file, from the first line to the last. So the `print` from step 1 shows its `10` every time. In all the next steps, the new lines are at the **bottom**.

            - **Python counts from 0.** The first bet is `bets[0]`, and the tenth is `bets[9]`. `bets[10]` doesn't exist, and Python says `IndexError: list index out of range`.
            - `bets[-1]` is the last one, no matter how long the list is.
            - In a dictionary you don't use a position, you use the name: `["player"]`. It has to be exactly the same as in the data. `["Player"]` gives a `KeyError`.

            ## Step 3. The same for every bet: for

            Delete the three lines from step 2, and write a loop:

            ```python
            for bet in bets:
                print(bet["player"], bet["stake"])
            ```

            *You should see* ten lines below the `10`, from `anna 5.0` to `dario 12.0`.

            **How to read it:** "for every bet in the list, do the lines below". The name `bet` is your choice. In every round, it stands for the next bet of the list. The four spaces work like in an `if`: they show what belongs to the loop.

            ## Step 4. Add them up

            **Why:** "How much in total?" is the question you'll hear most often.

            Look at a small example first, with only three stakes. You don't have to type this one. Press **Watch it run**, and keep an eye on `total`:

            ```python watch
            stakes = [5, 20, 2.5]

            total = 0
            for stake in stakes:
                total = total + stake

            print(total)
            ```

            `total = total + stake` looks wrong if you remember your math lessons. Read it from right to left: take the old total, add this stake, and call the result `total` again. The short way to write the same is `total += stake`.

            Now with your ten bets. Delete the loop from step 3, and write:

            ```python
            total = 0
            for bet in bets:
                total += bet["stake"]

            print(f"All stakes: {total:.2f}")
            ```

            *You should see,* below the `10`: `All stakes: 109.00`

            Every loop that adds something up has these three parts: **before** the loop you start at zero, **in** the loop you add, and **after** the loop you show the result.

            ## Step 5. Only some of them

            **Why:** Sam wants to know what Playline keeps. Only finished bets count, the won and the lost ones. And from their stakes, you take away what was paid out to the players.

            An `if` in the loop picks the right bets. Add this at the end of your file:

            ```python
            kept = 0
            for bet in bets:
                if bet["status"] == "won" or bet["status"] == "lost":
                    kept += bet["stake"] - bet["payout"]

            print(f"Playline keeps: {kept:.2f}")
            ```

            *You should see* a new line at the bottom: `Playline keeps: 8.30`

            The last line in the loop starts with **eight** spaces: four for the `for`, and four more for the `if`. This number, stakes minus payouts, is called **GGR** (gross gaming revenue). You'll meet it again in almost every report.

            Each of the two questions below needs a small loop of its own. Write it at the end of your file, run the file, and type the number that you see. Afterwards you can leave these loops in the file or delete them. The checks don't mind.

            ## Step 6. One number per group

            **Why:** "How many bets per status?" needs a counter for `won`, one for `lost`, and maybe more. A dictionary can hold them all, and it grows when a new status comes.

            Watch this small example first:

            ```python watch
            statuses = ["won", "lost", "lost"]

            counts = {}
            for status in statuses:
                counts[status] = counts.get(status, 0) + 1

            print(counts)
            ```

            **How to read it:** the line in the loop does three things. Go from right to left:

            - `counts.get(status, 0)` is the number that we have for this status so far. If there isn't one yet, it's 0.
            - `+ 1` counts this bet too.
            - `counts[status] = …` keeps the new number under the name of the status.

            Now with your ten bets, at the end of your file:

            ```python
            counts = {}
            for bet in bets:
                status = bet["status"]
                counts[status] = counts.get(status, 0) + 1

            print(counts)
            ```

            *You should see,* at the bottom: `{'won': 3, 'lost': 5, 'cancelled': 1, 'open': 1}`

            Python shows text in single quotes here. `'won'` and `"won"` are the same thing.

            ## Step 7. Your turn: who bets the most?

            **Your turn:** find the **total stake of every player**, and call the dictionary `stakes`. Write it at the end of your file. It's the loop from step 6 with two changes: the group isn't the status, it's the player, and you don't add 1, you add the stake.

            Then show one line per player, with this second loop below it:

            ```python
            for player, stake in stakes.items():
                print(f"{player}: {stake:.2f}")
            ```

            `.items()` gives you both parts of every entry: the name and the number.

            *You should see* four new lines at the bottom, one for each player. The first one is `anna: 12.50`.

            If a number is wrong, don't guess. [Watch your own script run](#my-film), and click the line that adds the stake: with every click, you're one round further, and you see what's in `stakes` at that moment.

            ## Step 8. Run the checks

            Press **Run checks**. The game runs your script and reads the four lines. Then it does what happens to every script at work: it comes back with tomorrow's bets, and runs it again.
        """).replace("THE_BETS", BETS),
        "objectives": [
            "**Step 1:** `practice/bets.py` has the ten bets in the list `bets`, and it runs without an error.",
            "**Steps 4–6:** you've added up all stakes, only some of them, and one number per status.",
            "**Step 7:** the script shows the total stake of every player, and it still works when the bets change.",
            "**Step 8:** you've answered the questions in the steps, and all checks are green.",
        ],
        "script": "practice/bets.py",
        "check": checks.bets_in_a_loop,
        "questions": [
            {"id": "tenplus", "kind": "number", "q": "How many of the ten bets have a stake of **10 or more**?", "unit": "bets",
             "answer": sum(b["stake"] >= 10 for b in checks.TODAY),
             "explain": "Start a counter at 0, and in the loop: `if bet[\"stake\"] >= 10:` and then `big += 1`. The bet of exactly 10.00 counts too, so it's `>=` and not `>`.",
             "nudge": "Take the loop from above. Change the question behind the `if`, and add 1 instead of the money. \"10 or more\" includes exactly 10."},
            {"id": "lost", "kind": "number", "q": "How much money did the players bet on the bets that they **lost**?", "unit": "euros",
             "answer": round(sum(b["stake"] for b in checks.TODAY if b["status"] == "lost"), 2),
             "explain": "The same loop with only one status: `if bet[\"status\"] == \"lost\":` and then `lost += bet[\"stake\"]`.",
             "nudge": "It's the sum of the stakes, but only of the bets with the status `lost`. The payout doesn't matter here."},
            {"id": "tab", "q": "Imagine you press **Tab** before the last `print`, so it starts with four spaces, like the line above it. What do you see now?",
             "options": ["The same as before: one line with 109.00",
                         "Ten lines, and the total grows from line to line",
                         "An error, because `print` can't stand there",
                         "Ten lines, and each of them says 109.00"],
             "answer": 1,
             "explain": "Now the `print` belongs to the loop, so it runs once for every bet. That's also a good trick when a result looks wrong: put a `print` in the loop, and watch where it goes wrong. Have you tried it in your file? Then take the four spaces away again.",
             "nudge": "Try it. What do four spaces tell Python?"},
            {"id": "get", "q": "Why does this loop use `counts.get(status, 0)`, and not just `counts[status]`?",
             "options": ["It's faster, because Python doesn't have to look through the whole dictionary",
                         "The first time, the status isn't in there yet, and that would be a `KeyError`",
                         "`counts[status]` only works if the keys of the dictionary are numbers",
                         "`counts[status]` would give the status back, and not its number"],
             "answer": 1,
             "explain": "At the start, `counts` is empty. `.get(status, 0)` says \"or 0, if you don't have it\", so the first bet of every status works like all the others.",
             "nudge": "Watch the film again. What's in `counts` when the first `lost` comes?"},
        ],
        "hints": [],
        "codex": {"title": "Python: lists, dictionaries and loops", "text": md("""
            ```python
            # before the loop: start at zero
            total = 0
            for stake in stakes:
                # in the loop: for every value
                if stake >= 5:
                    total += stake
            # after the loop: show the result
            print(total)
            ```

            - **List:** `stakes = [5, 20, 2.5]`. `stakes[0]` is the first value, and `stakes[-1]` the last.
            - **Dictionary:** `bet = {"player": "anna"}`. `bet["player"]` gives you the value.

            **One number per group** needs a dictionary:

            ```python
            counts[status] = counts.get(status, 0) + 1
            ```

            A list of dictionaries is a small table: every dictionary is a row, and the names are the columns.
        """)},
        "debrief": [
            ("sam", "So Carla bets the most, and we earned 8 euros and 30 cents this morning. I'll tell the boss we're rich 💸"),
            ("lena", "And your script doesn't care if it's ten bets or ten thousand. One piece is still missing before you can make your own players. Come, I'll show you."),
        ],
    },
    # ------------------------------------------------------------------ 1.P3
    {
        "id": "1.P3",
        "added_later": True,
        "type": "field",
        "title": "A function that makes players",
        "skill": "Python",
        "xp": 60,
        "coffee": 3,
        "story": [
            ("lena", "Now the last piece. A **function** is like a small machine: you put something in, it works, and something comes out. You build it once, and you use it as often as you like."),
            ("lena", "Build me one that makes a fake player. In the next task, you'll run it a thousand times and fill the database with it. And I'll test it with my own numbers, so make it a good one 😉"),
        ],
        "body": md("""
            Your first two scripts ran once, from top to bottom. A **function** gives a name to a few lines of code, so you can use them again and again, each time with other values. Every script that you'll write at Playline is made of functions.

            **Where:** in a new file, `practice/players.py`. You run it in the VS Code terminal, with `(.venv)` at the start of the line.

            ## Step 1. Build a function and use it

            Create the file `practice/players.py`, and type:

            ```python watch
            def payout(stake, odds):
                result = round(stake * odds, 2)
                return result

            anna = payout(12.50, 2.4)
            ben = payout(8, 3.25)
            print(anna, ben)
            ```

            Save it and run it:

            ```
            python practice/players.py
            ```

            *You should see:* `30.0 26.0`

            Then press **Watch it run** at the top of the code, and look at how Python jumps into the function and back.

            - `def payout(stake, odds):` describes the machine. Nothing is calculated yet.
            - `stake` and `odds` are its **parameters**: two empty places. The values come later.
            - `payout(12.50, 2.4)` **calls** the function. Only now do the lines inside run, with these two values.
            - `return` sends the result back to the line that called. There it gets the name `anna`.
            - `round(…, 2)` rounds to two decimals.

            ## Step 2. return isn't print

            **Why:** everybody mixes them up once. So do it now, on purpose. In your function, change `return result` to `print(result)`, and run the file.

            *You should see:*

            ```
            30.0
            26.0
            None None
            ```

            **How to read it:** `print` shows a value on the screen, and then the value is gone. The function gave nothing back, so `anna` and `ben` stand for `None`. That's Python's word for "nothing here".

            A person needs `print`. The rest of your program needs `return`.

            ## Step 3. Let chance decide

            A fake player needs a country, and it should come by chance. You don't need the code from steps 1 and 2 anymore. Delete everything in the file, and type:

            ```python
            import random

            COUNTRIES = ["Malta", "Estonia", "Finland", "Ireland"]
            WEIGHTS = [50, 25, 15, 10]

            print(random.choice(COUNTRIES))
            print(random.choices(COUNTRIES, weights=WEIGHTS)[0])
            print(random.uniform(1, 730))
            ```

            Run it five or six times. *You should see* other values every time, and Malta most often in the second line.

            - `import random` opens a toolbox that comes with Python. Imports go at the top of the file.
            - `random.choice(…)` takes one value out of a list. All of them have the same chance.
            - `random.choices(…, weights=…)` gives some values a better chance, here Malta. More about it below.
            - `random.uniform(1, 730)` is any number between 1 and 730, with decimals.
            - Names in CAPITALS are a habit. They say: this is a setting, and the script never changes it.

            **The line with the weights, piece by piece.** Read it from the inside to the outside:

            **First,** `random.choices(COUNTRIES, weights=WEIGHTS)` puts your two lists next to each other, the first with the first, the second with the second. Imagine a bag with 100 balls. Python takes one out without looking:

            | country | weight | balls in the bag |
            |---|---|---|
            | Malta | 50 | 50 of 100 |
            | Estonia | 25 | 25 of 100 |
            | Finland | 15 | 15 of 100 |
            | Ireland | 10 | 10 of 100 |

            **Then** `[0]` takes the country out of a list. `random.choices` can pick many values at once, so it always gives back a **list**, even for one value: `['Malta']`. You want only the text `Malta`, and that's the first value, like `bets[0]` in task 1.P2.
            **At the end,** `print(…)` shows it.

            **See it for yourself:** delete the `[0]`, and run the file. Now the second line has square brackets, like `['Malta']`. You can leave it like this. Only in your own function, in step 5, you'll need the `[0]`.

            **Don't mix them up:** `choice` without an s gives you one value, and all have the same chance. `choices` with an s knows weights, and gives you a list.

            Never call one of your own files `random.py`. `import random` would open *your* file, and not the toolbox.

            ## Step 4. Calculate with time

            Add a second import under `import random`:

            ```python
            from datetime import datetime, timedelta, timezone
            ```

            And these lines at the end of the file:

            ```python
            now = datetime.now(timezone.utc)
            print(now)
            print(now - timedelta(days=30))
            ```

            *You should see* the three lines from step 3, and below them two moments: this one, and the same time 30 days ago. They look like `2026-12-29 09:14:05.123456+00:00`.

            - `datetime.now(timezone.utc)` is this moment in **UTC**, the world's common time. It can be a few hours away from the clock on your wall, and that's the point: a bet from Malta and a bet from Brazil have to be on the same clock. The `+00:00` at the end says that it's UTC.
            - `timedelta(days=30)` is a length of time. You can add it to a moment, or take it away.

            ## Step 5. Your turn: make one player

            Keep the two imports and the two lists, and delete all the lines below them. Then write this function:

            ```python
            def make_player(player_id):
                now = datetime.now(timezone.utc)
                username = ...
                country = ...
                registered = ...
                return (player_id, username, country, registered)
            ```

            **Your turn:** replace the three `...` with your own code. Everything you need is in steps 3 and 4, and in the f-strings of task 1.P1.

            | name | what it should be |
            |---|---|
            | `username` | the word player and the number, for example `player7` |
            | `country` | one of the four countries by chance, and Malta most often |
            | `registered` | when the player signed up: a random number of days ago, between 1 and 730 |

            The round brackets in the last line make a **tuple**: a few values that belong together, like one row of a table. You take them out by position, like in a list. The difference is that a tuple never changes.

            **Try it.** If you run the file now, nothing appears, because nobody calls the function yet. So add this line at the very end, without spaces in front of it:

            ```python
            print(make_player(7))
            ```

            Run the file. *You should see* one line like this, with another country and another date:

            ```
            (7, 'player7', 'Malta', datetime.datetime(2025, 10, 17, 6, 2, 41, 318204, tzinfo=datetime.timezone.utc))
            ```

            **How to read it:** these are the four values of your player, in the order of the `return`. The last one looks long, but it's only the sign-up: year, month, day, hour, minute, second and so on.

            ## Step 6. Make five of them

            **Why:** one function makes a player, and a second one uses it. Watch first how a list grows in a loop:

            ```python watch
            players = []
            for number in range(1, 4):
                players.append(f"player{number}")

            print(players)
            ```

            - `range(1, 4)` gives 1, 2 and 3. The last number isn't included.
            - `append` puts one more value at the end of the list.

            Now delete the line `print(make_player(7))`: it was only for trying. Then add this at the end of your file:

            ```python
            def main():
                players = []
                for player_id in range(1, 6):
                    players.append(make_player(player_id))

                for player in players:
                    print(player[0], player[1], player[2], player[3].date())


            if __name__ == "__main__":
                main()
            ```

            Run it. *You should see* five lines like these, with other countries and dates:

            ```
            1 player1 Malta 2026-02-11
            2 player2 Estonia 2025-07-30
            3 player3 Malta 2026-09-04
            4 player4 Finland 2025-03-18
            5 player5 Malta 2026-06-25
            ```

            **Why does the date look different now?** In step 5, it was `datetime.datetime(2025, 10, 17, …)`. It's still the same kind of value, and only the way Python shows it has changed:

            | what you print | what you see |
            |---|---|
            | the whole tuple: `player` | `(7, 'player7', 'Malta', datetime.datetime(2025, 10, 17, 6, 2, …))` |
            | only the sign-up: `player[3]` | `2025-10-17 06:02:41.318204+00:00` |
            | only its day: `player[3].date()` | `2025-10-17` |

            - Inside a tuple or a list, Python shows every value the way you'd write it in code. That's why the texts have quotes there, too.
            - `.date()` keeps the day and drops the time.
            - The order is year, month, day. So nobody mixes up the day and the month, and the dates are easy to sort.

            Your file has two functions now, and one calls the other. To see how Python jumps between them: [Watch your own script run](#my-film).

            **What are the last two lines for?** They mean: "run `main()`, but only when somebody starts *this* file". Another script can import your file to use `make_player`, and then the five lines don't appear. Almost every script at work ends like this.

            ## Step 7. Run the checks

            Press **Run checks**. The game imports your file, calls `make_player` 500 times with its own numbers, and looks at the players: the right ids, no name twice, enough people from Malta, and nobody from the future.

            Code that tries out other code like this is called a **test**. In a company, hundreds of tests run every time somebody changes something.
        """),
        "objectives": [
            "**Step 2:** you've seen what happens when a function prints, and doesn't return.",
            "**Step 5:** `make_player(player_id)` in `practice/players.py` gives back id, username, country and sign-up.",
            "**Step 6:** the file shows five players when you start it, and nothing when another program imports it.",
            "**Step 7:** you've answered the questions in the steps, and all checks are green.",
        ],
        "script": "practice/players.py",
        "check": checks.make_players,
        "questions": [
            {"id": "range", "kind": "number", "q": "In the next task, you'll write `range(1, 1001)`. How many numbers does it give?", "unit": "numbers",
             "answer": 1000,
             "explain": "1, 2, 3 … 1000. The 1001 isn't included. That's why you'll often see a `+ 1`: `range(1, n + 1)` goes up to `n`.",
             "nudge": "`range(1, 4)` gives 1, 2 and 3. That's three numbers, not four. Or ask Python: `print(len(range(1, 1001)))`."},
            {"id": "silent", "q": "A colleague's file has only one function in it: `def payout(stake, odds): …`. They run it, and nothing happens. No error either. Why?",
             "options": ["Python can't find the function, because the file has another name",
                         "`def` only describes the function, and nobody calls it",
                         "Functions only work after another file has imported them",
                         "The function has a `return`, but no `print`, so it can't show its result"],
             "answer": 1,
             "explain": "A machine that nobody switches on does nothing. The function needs a call below it, like `print(payout(10, 2))`.",
             "nudge": "Watch the film again. When do the lines inside the function run for the first time?"},
            {"id": "none", "q": "A function ends with `print(total)`, and it has no `return`. What does `x` stand for after `x = my_function()`?",
             "options": ["The total", "`None`", "`0`", "It doesn't exist, and Python stops with an error"],
             "answer": 1,
             "explain": "The total was on the screen, but it never came back to your program. A function without `return` always gives back `None`, and often you only notice it much later.",
             "nudge": "What did you see in the third line above?"},
            {"id": "index", "q": "After `player = make_player(7)`, how do you get the country?",
             "options": ["`player[3]`", "`player[\"country\"]`", "`player[2]`", "`country(player)`"],
             "answer": 2,
             "explain": "It's the third value of the tuple, and Python counts from 0: id 0, username 1, country 2, sign-up 3. A name like `[\"country\"]` only works with a dictionary.",
             "nudge": "A tuple has positions, no names. Which number does the first value have?"},
        ],
        "hints": [],
        "codex": {"title": "Python: functions, chance and time", "text": md("""
            ```python
            # describe it: nothing runs yet
            def payout(stake, odds):
                return round(stake * odds, 2)

            # call it: now it runs
            anna = payout(12.50, 2.4)
            ```

            **return** gives a value to your program. **print** shows it to a person. Without `return`, a function gives back `None`.

            `random.choice(list)` takes one value by chance, and `random.choices(list, weights=…)[0]` gives some values a better chance.

            `datetime.now(timezone.utc) - timedelta(days=30)` is the moment 30 days ago, in UTC.

            `if __name__ == "__main__":` runs `main()` only when you start the file yourself, and not when another file imports it.
        """)},
        "debrief": [
            ("lena", "Five hundred players, no name twice, and nobody from the future. That's a good machine."),
            ("lena", "Values, loops, functions: that's the Python behind almost every script here. The rest is libraries. Ready to fill the database?"),
        ],
    },
]
