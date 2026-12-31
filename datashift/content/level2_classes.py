"""Task 2.C: three copied scripts become one small program with classes. The player writes a dataclass, a parent class and one child for each studio.
It comes after the big log (2.P), because the children give back their rounds with `yield`."""
import json

from ..checks import level2_classes as checks
from ..studios import stripes
from ._md import md

CLASSES_TASK = {
    "id": "2.C",
    "added_later": True,
    "type": "field",
    "title": "Copy, paste, pay",
    "skill": "Python",
    "xp": 110,
    "coffee": 4,
    "story": [
        ("maya", "Something strange has happened. An accountant of Blue Kettle, one of our game studios, called me. They say that we pay them **too much**. Who calls to get *less* money? 😳"),
        ("sam", "Oh no. In March, I repaired something in one of the scripts for the studios. It was about cancelled rounds. Wait… there's more than one script? 🙈"),
        ("lena", "There are three. Somebody copied the first one, and then copied the copy. And this week, a fourth studio starts. Please make one program out of them, before somebody copies it again."),
    ],
    "body": md("""
        Playline doesn't make its own casino games. They come from game studios, and every studio gets a share of the money that players lose in its games. Three small scripts work out these fees every month.

        In this task, you turn them into one program with **classes**. You'll meet classes in almost every Python project at work, and in many interviews. So first of all, you learn to read them. And then you see what they're good for: a new studio costs you ten lines, and a repaired bug is repaired for everybody.

        **The result** is `data/lake/studio_fees.csv`, with one row for each studio:

        | column | what's in it |
        |---|---|
        | `studio` | for example `Blue Kettle` |
        | `month` | `2026-11` |
        | `fee` | what we pay, in euros |

        ## Step 1. Three scripts, one after the other

        A small program of the game brings you the files. Run it in the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

        ```
        python -m datashift.tools.studio_files
        ```

        *You should see:*

        ```
        Writing the rounds of four game studios for November 2026 …
        Done.
          data/studios/       one file for each studio
          pipelines/studios/  3 scripts: blue_kettle.py, paper_lantern.py, tiny_comet.py
        ```

        Now run the three old scripts. Write down their numbers, you need them at the end:

        ```
        python pipelines/studios/blue_kettle.py
        python pipelines/studios/paper_lantern.py
        python pipelines/studios/tiny_comet.py
        ```

        *You should see* one line from each script. The first one is `Blue Kettle gets 1,698.06 euros`.

        Are these scripts really the same? VS Code can compare two files for you. In the list of files on the left, right-click `blue_kettle.py`, and choose **Select for Compare**. Then right-click `paper_lantern.py`, and choose **Compare with Selected**.

        *You should see* both files side by side, and every line that's different has a colour. This is the same picture for all three. Point at a line to read it:

        ```copies
        STRIPES
        ```

        **How to read it:** grey lines are the same in all three scripts. Blue lines do the same job in other words, because every studio has its own file format. But the green lines are only in one script. When a game crashes, the round is **cancelled**, and the player gets the money back. Nobody has lost anything, so there's no fee for it. Sam repaired that in one script, and didn't know about its two copies.

        ## Step 2. One shape for every round

        The studios call the same thing `bet_cents`, `stake` and `bet`. Your program needs **one** name for it. For that, you describe what a round is. In VS Code, create `pipelines/studio_fees.py`:

        ```python
        from dataclasses import dataclass
        from decimal import Decimal


        @dataclass
        class Round:
            round_id: str
            stake: Decimal
            win: Decimal
            cancelled: bool


        r = Round("bk-1", Decimal("2.50"), Decimal("1.00"))
        print(r)
        ```

        **How to read it:** `class` makes a new kind of thing, like a form with empty boxes. Here, it has four boxes, and they're called **fields**. Behind each colon stands a **type hint**: it says what belongs into the box. `Round(…)` fills in one form, and that's an **object**. `@dataclass` stands above it, and saves you some boring code.

        **Why `Decimal` and not a normal number?** Try `print(0.1 + 0.2)` in Python: it says `0.30000000000000004`. Normal numbers with a point (`float`) are only almost exact. That's fine for a temperature, but not for money. A `Decimal` counts exactly, like you on paper. Write the number in quotes, `Decimal("2.50")`, so Python never makes a `float` out of it first.

        Run it:

        ```
        python pipelines/studio_fees.py
        ```

        *You should see* an error:

        ```
        TypeError: Round.__init__() missing 1 required positional argument: 'cancelled'
        ```

        That's what you want! A dictionary without `cancelled` is a normal dictionary, and the mistake costs money for months. A `Round` without `cancelled` doesn't exist. So now, nobody can forget it, whatever studio comes next.

        Add the missing value, and run it again:

        ```python
        r = Round("bk-1", Decimal("2.50"), Decimal("1.00"), False)
        ```

        *You should see* `Round(round_id='bk-1', stake=Decimal('2.50'), win=Decimal('1.00'), cancelled=False)`.

        There's one more present. On a new line, type `r.` in VS Code, and wait a moment. It shows you the four fields, because it knows now what a round is. Then delete this line, and the two lines with `r`, too.

        ## Step 3. What is `self`?

        A class can also have functions of its own. They're called **methods**, and their first parameter is always `self`. That's the word where most people get lost, so watch it run:

        ```python watch
        class Studio:
            def __init__(self, name, share):
                self.name = name
                self.share = share

            def fee(self, lost):
                return lost * self.share

        kettle = Studio("Blue Kettle", 0.12)
        comet = Studio("Tiny Comet", 0.15)
        print(kettle.fee(1000))
        print(comet.fee(1000))
        ```

        **How to read it:**

        - There's one class, and there are two objects of it. Each of them has its own `name` and its own `share`.
        - `__init__` runs when a new object is made. It fills in the fields.
        - **`self` is the object in front of the point.** In `kettle.fee(1000)`, `self` is `kettle`. In `comet.fee(1000)`, it's `comet`. That's why the same line gives 120 the first time and 150 the second time.

        You write `self` in the brackets of `def`, but never when you call the method. Python fills it in for you.

        ## Step 4. A parent, and its first child

        The three studios have something in common: how the fee is worked out. And one thing is different: how their file is read. For that, a class can have a **parent**. Look at where Python finds each method:

        ```python watch
        class Studio:
            def fee(self):
                return self.lost() * 0.1

        class BlueKettle(Studio):
            def lost(self):
                return 500

        class TinyComet(Studio):
            def lost(self):
                return 800

        for studio in [BlueKettle(), TinyComet()]:
            print(studio.fee())
        ```

        **How to read it:** `class BlueKettle(Studio)` means that a `BlueKettle` is a `Studio`, so it can do everything that a `Studio` can. Python first looks for a method in the class of the object. If it isn't there, it asks the parent. This is called **inheritance**.

        Now the real thing. These two lines go to the top of your file:

        ```python
        import csv
        from collections.abc import Iterator
        ```

        And this comes below `Round`:

        ```python
        class Studio:
            name = ""
            share = Decimal("0")

            def __init__(self, month: str):
                self.month = month

            def rounds(self) -> Iterator[Round]:
                raise NotImplementedError("Every studio has to read its own file")

            def fee(self) -> Decimal:
                lost = Decimal("0")
                for r in self.rounds():
                    if not r.cancelled:
                        lost += r.stake - r.win
                return round(lost * self.share, 2)


        class BlueKettle(Studio):
            name = "Blue Kettle"
            share = Decimal("0.12")

            def rounds(self):
                path = f"data/studios/blue_kettle_{self.month}.csv"
                with open(path, newline="", encoding="utf-8") as file:
                    for row in csv.DictReader(file):
                        yield Round(
                            round_id=row["round_id"],
                            stake=Decimal(row["bet_cents"]) / 100,
                            win=Decimal(row["win_cents"]) / 100,
                            cancelled=row["state"] == "cancelled",
                        )


        print(BlueKettle("2026-11").fee())
        ```

        **How to read it:**

        - `Studio` has the rule about the fee, and the rule about cancelled rounds. They're only here, once.
        - `name` and `share` stand right under `class`, so they're the same for all objects of this class. The parent leaves them empty, and every child writes its own.
        - `rounds` in the parent only raises an error. It says to the next developer: this part is your job.
        - `rounds` in the child gives back one `Round` after the other, with `yield` like in task 2.P. `-> Iterator[Round]` in the parent is the type hint for exactly that.
        - `csv.DictReader` reads a CSV file line by line, and makes a dictionary of each one. The names come from the first line of the file, so `row["bet_cents"]` is the value in the column `bet_cents`. It's always text, and `Decimal(…)` makes a number out of it.
        - `row["state"] == "cancelled"` is a question, and its answer is `True` or `False`.

        Run the file. *You should see* `1290.44`. The old script said 1,698.06. So the accountant was right!

        This is the family that you've built so far. The game reads it from your file, whenever you come back to this page. Press `fee()` or `rounds()` on a child to see where Python finds the method:

        ```family
        own
        ```

        ## Step 5. Your turn: the other two

        **Your turn.** Replace the last line (the `print`) with two more children: `PaperLantern` with a share of `0.10`, and `TinyComet` with `0.15`. Each of them needs a `name`, a `share` and its own `rounds`, and nothing else. The old scripts show you how to read the files, so take these lines from there.

        - The file of Paper Lantern needs an `import json` at the top. Its `cancelled` is already `true` or `false`.
        - Tiny Comet has a column `status`. Open its file, and look for the word that isn't `OK`.
        - Don't write a `fee` for them. They have one: the one of their parent.

        At the end of the file, this part runs all of them:

        ```python
        def main():
            month = "2026-11"
            studios = [BlueKettle(month), PaperLantern(month), TinyComet(month)]
            with open("data/lake/studio_fees.csv", "w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(["studio", "month", "fee"])
                for studio in studios:
                    fee = studio.fee()
                    print(f"{studio.name}: {fee:,} euros")
                    writer.writerow([studio.name, month, fee])


        if __name__ == "__main__":
            main()
        ```

        **How to read it:** the loop doesn't know which studio it has. It only says `studio.fee()`, and each object knows by itself what to do. So you'll never need an `if studio.name == "Tiny Comet"`.

        Run it. *You should see* three fees. Paper Lantern still gets 1,311.49, because its script was right. The other two get less than before.

        ## Step 6. The fourth studio, with a rule of its own

        This week, the first games of Owl & Oak came online. Open `data/studios/owl_and_oak_2026-11.jsonl`, and look at the first lines. It's another format again: the amounts are in cents, and a cancelled round is called `refunded`.

        **Your turn.** Write the class `OwlAndOak`, with the name `Owl & Oak` and a share of `0.08`. Put it into the list in `main`, and run the file. *You should see* `Owl & Oak: 243.60 euros`.

        But their contract has one more sentence: \"at least 500 euros a month\". No other studio has this rule, so it doesn't belong into the parent. A child can have its own version of a method, and still ask the parent for help. Add this to `OwlAndOak`:

        ```python
            def fee(self):
                return max(super().fee(), Decimal("500.00"))
        ```

        **How to read it:** `super()` means the parent. So this says: work out the fee like for everybody else, and then take 500 if it's less than that. `max` gives back the bigger one of two numbers.

        Run it again. *You should see* `Owl & Oak: 500.00 euros`. Look at the family above, too: `OwlAndOak` now has its own `fee`, and it asks the parent.

        ## Step 7. Clean up

        Delete the folder `pipelines/studios` with the three old scripts. Nobody needs them now, and an old script that still lies around is the next one that somebody repairs by mistake.

        And should you write classes for everything from now on? No. Most of your scripts are fine with functions:

        | you have | take |
        |---|---|
        | one job: something goes in, something comes out | a function |
        | values that belong together, and nobody should forget one | a `@dataclass` |
        | several things that do the same, and one step is different | a parent and its children |

        Answer the question, and run the checks. They use your classes for another month, and they add a fifth studio that you've never seen.
    """).replace("STRIPES", json.dumps(stripes(), ensure_ascii=False)),
    "objectives": [
        "**Step 1:** the files of the four studios are there.",
        "**Step 2:** `Round` is a dataclass with four fields, and nobody can leave out `cancelled`.",
        "**Step 4:** `Studio` works out the fee, without the cancelled rounds.",
        "**Steps 4 to 6:** four children read their own files, for every month.",
        "**Step 5:** the rule about cancelled rounds is in one place, and not in the children.",
        "**Step 6:** `data/lake/studio_fees.csv` has the right fee for each of the four studios.",
        "**Step 7:** the old scripts are gone.",
    ],
    "check": checks.studio_fees,
    "questions": [
        {"id": "paid", "q": "Maya asks: \"So what exactly was wrong with the fees for November?\" What do you tell her?",
         "options": ["Blue Kettle got €407.62 too much, and Tiny Comet €585.74. The third fee was right",
                     "All three studios got too much money, because every script counted the cancelled rounds",
                     "Paper Lantern got too little, because its script left out some of the rounds",
                     "Only Tiny Comet was wrong: the old script couldn't read numbers with a comma"],
         "answer": 0,
         "explain": "That's almost €1,000 in one month, for two forgotten lines. Every copy of your code is one more place where a repair can be missing.",
         "nudge": "Compare your three numbers from step 1 with what your program says now."},
        {"id": "self", "q": "You call `OwlAndOak(\"2026-11\").fee()`. It calls `super().fee()`, and in there stands `self.rounds()`. Which `rounds` runs?",
         "options": ["The one of `Studio`",
                     "The one of `OwlAndOak`, because `self` is still the same object",
                     "The one of `BlueKettle`, because that's the first child in the file",
                     "Both of them: first the one of the parent, and then the one of the child"],
         "answer": 1,
         "explain": "`self` never changes on the way through the family. Python always starts to look at the class of the object, and only then goes to the parent.",
         "nudge": "Press `fee()` on `OwlAndOak` in the picture of step 4, and follow the light."},
        {"id": "when", "q": "A colleague asks you to look at their class. Its `__init__` stores a path, and it has one method, `load`. The program makes one object of it, and calls `load` once. What do you say?",
         "options": ["Give it a parent class now, so that other loaders can come later",
                     "Put `@dataclass` above it, because without that, a class isn't complete",
                     "A function `load(path)` does the same, and it's easier to read",
                     "Very good: in real projects, all of the code belongs into classes"],
         "answer": 2,
         "explain": "A class is worth it when there's more than one object, or more than one kind of them. If there's only one job, a function is enough. That's a good answer in an interview, too: many people only say why classes are great.",
         "nudge": "Look at the table above. How many jobs does this class have?"},
    ],
    "hints": [
        {"cost": 1, "text": "All children look the same. Only the way to read the file and the names on the right side are different:\n\n```python\nclass PaperLantern(Studio):\n    name = \"Paper Lantern\"\n    share = Decimal(\"0.10\")\n\n    def rounds(self):\n        with open(f\"data/studios/paper_lantern_{self.month}.jsonl\", encoding=\"utf-8\") as file:\n            for line in file:\n                row = json.loads(line)\n                yield Round(\n                    round_id=row[\"id\"],\n                    stake=…,\n                    win=…,\n                    cancelled=row[\"cancelled\"],\n                )\n```\n\nThe amounts of Owl & Oak are whole numbers in cents. `Decimal(row[\"paid_in\"]) / 100` turns them into euros."},
    ],
    "codex": {"title": "Classes, without the big words", "text": md("""
        A **class** is a plan, and an **object** is one thing that's made from it. **Fields** are its values, and **methods** are its functions. `self` is the object in front of the point: in `kettle.fee()`, it's `kettle`.

        - `@dataclass` is for values that belong together. Nobody can forget a field, and `print` shows all of them. With `@dataclass(frozen=True)`, nobody can change them later.
        - **Inheritance:** a child has everything that its parent has, and can replace some of it. `super()` asks the parent.
        - **Type hints** (`stake: Decimal`, `-> int`) are for people and for VS Code. Python doesn't check them.

        **Be careful with lists right under `class`:** with `rounds = []` there, all objects share the same list. Make it in `__init__`: `self.rounds = []`.

        **You'll see it again:** Airflow's operators are children of a class with the name `BaseOperator`. `ABC` and `@abstractmethod` are the strict version of `raise NotImplementedError`: then Python doesn't even let you make a child that has forgotten its method.

        **When not?** One job is a function. And two levels of parents are usually one too many: nobody finds anything anymore.
    """)},
    "debrief": [
        ("maya", "€993.36 too much, only in November. And it started in March! Blue Kettle gets flowers from me for this phone call. 💐"),
        ("jonas", "When Sam repaired it, I tested it. On Paper Lantern. Nobody told me that there were two copies… Now there's one place to test."),
        ("lena", "Owl & Oak took you how long? Fifteen lines, and no copied bug. In interviews, they'll ask you what inheritance is. Don't learn a definition: tell them this story."),
    ],
}
