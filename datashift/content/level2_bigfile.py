"""Task 2.P: a file that's bigger than the memory. The player writes a generator with `yield`, logs broken lines, and ends with an exit code.
It comes after the partner feed (2.6), because that's the first JSON Lines file they read, and there it still fits into a list."""
from ..checks import level2_bigfile as checks
from ._md import md

BIGFILE_TASK = {
    "id": "2.P",
    "added_later": True,
    "type": "field",
    "title": "Too big for the server",
    "skill": "Ingestion",
    "xp": 110,
    "coffee": 4,
    "story": [
        ("sam", "Version 4.2.0 of the app is on the first phones since yesterday. Support says it starts faster, but it crashes. Is that true, or do people only write to us when they're angry? 🤔"),
        ("jonas", "My tests are all green. But I can't test every phone in the world. The app writes a log of everything, so the answer is in there. It's just… long. 😬"),
        ("lena", "Two million lines a day. Write a script that can run every night. One warning: our night server has 512 MB of memory. And no, nobody pays for a bigger one."),
    ],
    "body": md("""
        So far, your scripts first put all the data into the memory, and then they work with it. For 1,000 players, that's fine. In this task, you see it go wrong. Then you write it the way that professionals do: a script that needs 10 MB of memory, however long the file is.

        **The result** is `data/lake/app_versions.csv`, with one row for each version of the app that was started at least once:

        | column | what's in it |
        |---|---|
        | `version` | for example `4.2.0` |
        | `starts` | how many lines have the event `start` |
        | `crashes` | how many lines have the event `crash` |
        | `crashes_per_1000` | the crashes for every 1,000 starts, with two digits after the point |
        | `avg_start_ms` | how long a start takes on average, in whole milliseconds |

        ## Step 1. Get the log

        Playline's phones don't really exist, so a small program of the game writes the log of one day. Run it in the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

        ```
        python -m datashift.tools.app_log
        ```

        *You should see* this after a few seconds:

        ```
        Writing one day of the app's log to data/app_log/2026-11-30.jsonl.gz …
        Done in 4 s: 2,000,000 lines, 19 MB. Unpacked, it would be about 210 MB.
        ```

        The `.gz` at the end of the name says that the file is packed with **gzip**. It's like a ZIP file with only one file in it. Logs are almost always stored like this, because they get about ten times smaller. You don't have to unpack it: DuckDB and Python can read it as it is.

        Look at the first lines. Start `duckdb` in the same terminal, and run:

        ```sql
        SELECT * FROM read_json('data/app_log/2026-11-30.jsonl.gz') LIMIT 5;
        ```

        *You should see* five rows with a time, a player, the version of the app, an event and a screen. Most events are a `tap`. The two that you need are `start` and `crash`. A `start` also says how many milliseconds it took (`ms`), but older phones often leave that out. Type `.quit` to leave DuckDB.

        ## Step 2. The simple way, on a small server

        In VS Code, create `pipelines/app_crashes.py`. For now, it only counts the events:

        ```python
        import gzip
        import json

        LOG = "data/app_log/2026-11-30.jsonl.gz"


        def read_events(path):
            events = []
            with gzip.open(path, "rt", encoding="utf-8") as file:
                for line in file:
                    events.append(json.loads(line))
            return events


        def main():
            number = 0
            for event in read_events(LOG):
                number = number + 1
            print(f"{number:,} events")


        if __name__ == "__main__":
            main()
        ```

        **How to read it:** `gzip.open` unpacks the file while Python reads it, and `"rt"` means: read it as text. `json.loads` turns each line into a dictionary. `read_events` puts all of them into a list, and gives that list back.

        Now run it like on the night server. It's the same Python and the same files, but there are only 512 MB of memory:

        ```
        python -m datashift.tools.run_512mb pipelines/app_crashes.py
        ```

        *You should see* a bar that fills up, and after a few seconds:

        ```
        The night server has 512 MB of memory. It runs: python pipelines/app_crashes.py

        Killed

        ✗ After 2 s, the script wanted more than 512 MB. The server has no more, so it stopped it from outside.
        ```

        **How to read it:** `Killed` isn't an error of Python. There's no traceback and no line number, because the server ended the script from outside. In Docker, you see only a number for this: **exit code 137**. When you meet it one day, think of the memory first.

        But the file has only 19 MB! Yes, packed. Unpacked, it's 210 MB. And as a dictionary in the memory of Python, each short line needs about 700 bytes. For two million lines, that's 1.4 GB.

        ## Step 3. One after the other

        You need each event only for a moment: look at it, count it, forget it. So why keep all of them? Here are two small films with the same three lines. First, the way with a list. Press the button, and look at how `events` grows:

        ```python watch
        lines = ["won 24", "lost 0", "won 10"]

        def read_all(lines):
            events = []
            for line in lines:
                events.append(line.split())
            return events

        for event in read_all(lines):
            print(event)
        ```

        And now with `yield`. Look at how Python jumps to and fro between the loop and the function:

        ```python watch
        lines = ["won 24", "lost 0", "won 10"]

        def read_one(lines):
            for line in lines:
                yield line.split()

        for event in read_one(lines):
            print(event)
        ```

        **How to read it:** `return` gives everything back at once, and the function is over. `yield` gives back **one** value, and the function makes a pause. When the loop wants the next value, the function goes on at the same place. So there's never more than one event in the memory.

        A function with `yield` is called a **generator**. (Your *data generator* from task 1.3 has nothing to do with it. It's only the same word.)

        This is the memory of both ways, for the whole log. When you run your own script on the small server, your run comes into this picture, too:

        ```memory
        limit 512
        view A list of all events
        line 0,0 0.2,41 0.4,97 0.6,152 0.9,220 1.1,286 1.3,332 1.5,372 1.7,409 1.9,446 2.1,486 2.3,512
        wrong Every event stays in the list, so the memory grows with every line. After 740,000 of the two million lines, it's full.
        view One event after the other
        line 0,0 0.1,9 0.4,10 0.9,10 1.3,9 1.7,10 2.2,9 2.6,10 3.1,10 3.5,10 3.9,10 4.2,9
        note Each event goes as soon as it's counted. This line would stay just as low for a file that's a hundred times longer.
        ```

        ## Step 4. Change your function

        Only `read_events` changes. The list is gone, and there's a `yield`:

        ```python
        def read_events(path):
            with gzip.open(path, "rt", encoding="utf-8") as file:
                for line in file:
                    yield json.loads(line)
        ```

        `main` stays exactly as it is: a loop doesn't care if it goes through a list or a generator. Run it on the small server again:

        ```
        python -m datashift.tools.run_512mb pipelines/app_crashes.py
        ```

        *You should see* that the bar stays almost empty. But then, the script stops with a traceback, and this at its end:

        ```
        json.decoder.JSONDecodeError: Expecting ',' delimiter: line 2 column 1 (char 49)

        ✗ The script ended after 3 s with exit code 1, so something went wrong. Memory: 10 MB at the highest point.
        ```

        **How to read it:** the memory is solved, with 10 MB. But after more than a million good lines, one line isn't JSON. The log server was restarted while it was writing, so this line stops in the middle.

        Should the whole report fail because of one line in two million? No. Should nobody ever hear about it? Also no.

        ## Step 5. Skip it, count it, and say it

        The script needs a third way: leave out a broken line, but write down which one it was. For that, change the top of your file, down to the end of `read_events`:

        ```python
        import gzip
        import json
        import logging

        LOG = "data/app_log/2026-11-30.jsonl.gz"

        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


        def read_events(path, count):
            with gzip.open(path, "rt", encoding="utf-8") as file:
                for number, line in enumerate(file, start=1):
                    count["all"] += 1
                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError as error:
                        count["broken"] += 1
                        logging.warning("Line %s is broken: %s", number, error)
                        continue
                    yield event
        ```

        And `main` gives it a dictionary for the two numbers:

        ```python
        def main():
            count = {"all": 0, "broken": 0}
            for event in read_events(LOG, count):
                pass        # step 6 comes here
            logging.info("%s lines, %s of them broken", count["all"], count["broken"])
        ```

        **How to read it:**

        - `try` means: do this, and if it stops with the error behind `except`, don't give up, but go on there. `continue` jumps to the next line of the file. Name only the error that you expect. All others should still stop the script, because you don't know them yet.
        - `logging` is the `print` of professionals. It writes the time, and how serious it is: `INFO` is news, `WARNING` means "strange, but I can go on", and `ERROR` means "I can't do my job". So at 3 at night, somebody can search a long log for `ERROR`.
        - `enumerate` counts the lines, so the warning can say which one it is.
        - `count` is a small trick: this generator gives events to the loop, so it writes its two numbers into a dictionary that `main` can see, too.
        - `count["all"] += 1` is short for `count["all"] = count["all"] + 1`.
        - `basicConfig` says once what every message looks like: `%(asctime)s` is the time, `%(levelname)s` is the level, and `%(message)s` is your text. In your text, each `%s` is a gap, and the values behind the comma fill the gaps from left to right.

        Run it on the small server again (press the arrow key **↑** in the terminal, and the command comes back). *You should see* 37 warnings, and then:

        ```
        2026-12-01 08:15:49,075 WARNING Line 1993908 is broken: Invalid control character at: line 1 column 56 (char 55)
        2026-12-01 08:15:49,091 INFO 2000000 lines, 37 of them broken

        ✓ Done in 5 s. Memory: 10 MB at the highest point, of 512 MB.
        ```

        **At work**, the first line of the function often looks like this: `def read_events(path: str, count: dict) -> Iterator[dict]:`. These are **type hints**. They say what goes in (a text and a dictionary) and what comes out (dictionaries, one after the other). Python doesn't check them, but people read them, and VS Code warns you when something doesn't fit. You can write them, but you don't have to.

        ## Step 6. Your turn: the numbers for Sam

        **Your turn.** Replace the `pass` in `main`. Count the starts and the crashes of each version, like you counted in task 1.P2: `starts[version] = starts.get(version, 0) + 1`. For the average, you need two more numbers: the sum of all `ms`, and how many starts have one.

        Think of these three things:

        - Not every `start` has an `ms`. `if "ms" in event:` tells you. A start without it counts as a start, but not for the average.
        - Tomorrow, there can be a new version. So don't write the names of the versions into your script. They come from the log.
        - If no start of a version has an `ms`, there's nothing to divide by. Then leave the cell of its average empty (`""`).

        After the loop, write the file. `csv` is part of Python, so it needs an `import csv` at the top:

        ```python
        with open("data/lake/app_versions.csv", "w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(["version", "starts", "crashes", "crashes_per_1000", "avg_start_ms"])
            for version in sorted(starts):
                writer.writerow([version, starts[version], …])      # the other three are yours
        ```

        **How to read it:** `"w"` means "write": it makes a new file, or empties the old one. The `writer` puts the commas between the values, and each `writerow` is one line of the file. `newline=""` belongs to it: without it, Windows puts an empty line after every row.

        Run it on the small server, and open the file in VS Code. *You should see* four versions. Most phones have 4.1.0, so it has about 116,000 starts. Is Sam's new version really faster? And does it crash more often?

        ## Step 7. When is it too much?

        37 broken lines are no problem. But what if half of the file is broken? Your script would write a result that looks completely normal, and it would be wrong. So it needs a limit: if **more than 1%** of the lines are broken, it logs an `ERROR`, writes **no** result, and ends with exit code 1.

        ```python
        MOST_BROKEN = 0.01
        ```

        ```python
        if count["broken"] > count["all"] * MOST_BROKEN:
            logging.error("%s of %s lines are broken. That's too many, so there's no result.", count["broken"], count["all"])
            sys.exit(1)
        ```

        The first line belongs to the top, below `LOG`, and `sys` needs an `import sys`. Where does the `if` belong? It has to know all lines, and it has to stop the script before there's a wrong result.

        **How to read it:** every program ends with an **exit code**, a number that nobody sees. 0 means "all is well", and everything else means "something went wrong". People read your log, but programs only look at this number. In Level 6, Airflow uses it to decide if it must try again or send an alert.

        You have no file with that many broken lines. So test it the other way round, and move the limit for a moment: change it to `0.00001`, delete `data/lake/app_versions.csv`, and run the script.

        *You should see* your `ERROR` as the last message of the script, `exit code 1` from the server (this time, that's right), and no new file in `data/lake`. Then change the limit back to `0.01`, and run it one last time.

        Now run the checks. They run a copy of your script on other logs: on a longer one, on one with a new version, and on one with too many broken lines.
    """),
    "objectives": [
        "**Step 1:** the log is there.",
        "**Step 4:** `read_events` gives back one event after the other, with `yield`.",
        "**Step 5:** each broken line is in the log, with its number and as a `WARNING`.",
        "**Step 6:** `data/lake/app_versions.csv` has the right numbers for each version.",
        "**Step 7:** with too many broken lines, there's no result, and the exit code is 1.",
        "The memory stays the same, even if the log is five times longer.",
    ],
    "check": checks.big_file,
    "questions": [
        {"id": "list", "q": "Before the loop, a colleague wants to know how many events there are. They write `events = list(read_events(LOG, count))` and then `len(events)`. What happens on the night server?",
         "options": ["It works: `read_events` has a `yield`, so it never needs much memory",
                     "The server kills it: `list()` keeps all the events in the memory",
                     "Python stops with an error, because a generator can't become a list",
                     "`len` is 1, because there's only one event at a time"],
         "answer": 1,
         "explain": "A generator only helps if nobody collects its values. `sorted()` does the same: it needs everything before it can start.",
         "nudge": "What does a list do with all the values that it gets?"},
        {"id": "twice", "q": "A script starts with `events = read_events(LOG, count)`. One loop goes through `events` and counts the starts. Below it, a second loop goes through the same `events` and counts the crashes. How many crashes does it find?",
         "options": ["None: the generator is already at its end",
                     "All of them, because each loop starts again from the top",
                     "Only the one in the last line",
                     "Only those that come after the last start in the file"],
         "answer": 0,
         "explain": "A generator goes through its values once. If you need them again, call the function again: `read_events(LOG, count)`. It then reads the file a second time.",
         "nudge": "In the second film of step 3, what happened to the function after its last `yield`?"},
        {"id": "rate", "q": "Your result says: 4.1.0 had 604 crashes, and 4.2.0 had 535. What do you tell Sam?",
         "options": ["4.1.0 is the problem, because it has the most crashes of all the versions",
                     "Both are about the same: 604 and 535 aren't far enough apart to say anything",
                     "4.2.0 crashes about six times as often, if you count the starts",
                     "Nothing yet: 37 lines are missing, so none of the numbers can be trusted"],
         "answer": 2,
         "explain": "Seven times as many starts belong to 4.1.0, so it also has more crashes. Compare groups of different sizes with a **rate**, and not with a count. Support was right: the new version is faster, and it crashes.",
         "nudge": "How many phones use each version? Look at `starts`, and at `crashes_per_1000`."},
    ],
    "hints": [
        {"cost": 1, "text": "The loop of step 6 has two branches:\n\n```python\nversion = event[\"version\"]\nif event[\"event\"] == \"start\":\n    starts[version] = starts.get(version, 0) + 1\n    if \"ms\" in event:\n        …        # two more numbers\nelif event[\"event\"] == \"crash\":\n    crashes[version] = crashes.get(version, 0) + 1\n```\n\nBefore the loop, each dictionary starts empty: `starts = {}`. In the file, use `crashes.get(version, 0)`: a version without a crash isn't in that dictionary."},
    ],
    "codex": {"title": "Files that are bigger than the memory", "text": md("""
        Don't collect what you can go through. A function with `yield` is a **generator**: it gives back one value, makes a pause, and goes on when the loop wants the next one. So the memory stays the same, for a thousand lines and for a billion. `list()`, `sorted()` and `.read()` need everything at once.

        **Broken lines:** skip them, count them, and log each one with its number. If there are too many, stop without a result. A missing report is better than a wrong one.

        **For the server:** use `logging` with levels, not `print`. End with exit code 0 only if all went well. `Killed` or exit code 137 mostly means: not enough memory.

        **Do you need Python at all?** For a file that's a simple table, often not. DuckDB also reads it piece by piece: `read_json(…, ignore_errors = true)`. Write a generator for everything else, like an API that sends one page after the other.
    """)},
    "debrief": [
        ("sam", "33 crashes in 1,000 starts? OK, that's not \"angry people\". We've stopped 4.2.0 before the other 92% of the phones get it. Thank you. 🙏"),
        ("jonas", "Found it. It crashes when a deposit takes longer than three seconds. My test phone has very good Wi-Fi…"),
        ("lena", "\"How do you process a file that's bigger than your memory?\" I ask that in every interview. Now you don't have to learn an answer. You've done it."),
    ],
}
