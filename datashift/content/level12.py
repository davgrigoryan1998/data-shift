from ..checks import level12 as checks
from ._md import md

LEVEL = {
    "id": 12,
    "name": "The Live Room",
    "topic": "Data from APIs, and data that never stops: Kafka and streaming",
    "book": "Fundamentals of Data Engineering, Ch. 5 and 7 (Source Systems, Ingestion)",
    "stage": "Live betting starts: the odds change while people bet",
    "blurb": "Until now, the data waited for you. Now it comes all the time. Get matches from a partner's API that is sometimes busy and sometimes broken. Then run your own Kafka, save every bet exactly once, even after a crash, and count live bets while the match is still on.",
    "missions": [
        # ------------------------------------------------------------------ 12.1
        {
            "id": "12.1",
            "type": "lore",
            "title": "Ask, or be told",
            "skill": "Ingestion",
            "xp": 40,
            "coffee": 2,
            "story": [
                ("system", "Monday, 09:30 · #data-team"),
                ("maya", "Great news! From Saturday, people can bet **while the match is on**. We buy the odds from a partner, MatchFeed."),
                ("sam", "The odds change every few seconds. And all our players bet at the same moment, when somebody scores 😬"),
                ("priya", "My reports are from last night. That's a bit late for a match that's on *now*."),
                ("lena", "So we need two new things: data from somebody else's system, and data that never stops. Coffee first."),
            ],
            "body": md("""
                ## Two ways to get news

                You're waiting for a parcel. You can call the post office every hour: "Is it there yet?" Or they send you a message when it arrives.

                Data works the same way:

                - **Pull:** you ask, and you get an answer. That's how an **API** works. You decide when to ask, but between two questions you know nothing.
                - **Push:** somebody tells you when something happens. That's how **webhooks** and **streams** work. You hear it at once, but you must always be ready to listen.

                ## Asking: how an API works

                An **API** is a door for programs. Most of them speak **HTTP**, like your browser. You send a **request** to an address, and you get a **response** with a number and some text, usually JSON.

                The number is the **status code**. The first digit tells you whose turn it is:

                | Code | Meaning | What your program should do |
                |---|---|---|
                | `200` | Here you are | Go on |
                | `401`, `403` | I don't know you, or you're not allowed to see this | Stop. Look at your key |
                | `404` | There's no such thing | Stop. Look at the address |
                | `429` | Too many questions | Wait, then ask again |
                | `500`, `503` | *Our* problem, sorry | Wait, then ask again |

                So a `4…` usually means that **you** did something wrong, and the same question will get the same answer. A `5…` means that **they** have a problem, and it may be gone in a minute. `429` is the exception: you only have to slow down.

                ```lesson
                codes
                ```

                **Try it:** for each number, let your program stop, and then let it ask again. Two of the numbers want the first answer, and two want the second.

                **How to read it:** before your program asks again, ask yourself one question: can the answer be different in a minute?

                ## Three things that surprise beginners

                **Pages.** An API never gives you a million rows at once. It gives you the first 100, and a sign that there are more:

                ```lesson
                pages
                ```

                **Try it:** start with 80 customers and a script that asks once. Everything is fine, so your test is green. Then let the partner grow.

                **How to read it:** `next_cursor` is the sign. If it has a value, there's another page. The dangerous thing about a forgotten page is that there's no error.

                **Limits.** You may only ask so many questions per minute. This is called a **rate limit**, and `429` tells you that you've reached it.

                **Bad days.** The network breaks, and servers restart. A program that runs every night *will* meet such a night.

                ## Being told: webhooks and streams

                With a **webhook**, you give the other company an address, and their system sends a request to it when something happens. Payment companies do this. It's simple, but if your server is off at that moment, the news can get lost.

                For very many events, companies put something in the middle: a **stream**. The most famous one is **Apache Kafka**. Think of a diary that many people can read:

                - Programs write events at the end. They're called **producers**. Nobody changes or deletes a line.
                - Other programs read, each one at its own speed. They're called **consumers**. Each one has its own bookmark.
                - The lines stay there for some days. If a consumer was off for an hour, it just goes on where it stopped.

                That's the big difference to a normal queue, where a message is gone after somebody has read it.

                Here are both ways next to each other, with made-up payments:

                ```lesson
                diary
                ```

                **Try it,** in this order:

                1. Let three payments come in.
                2. Switch your program off, and let three more come in.
                3. Switch it on again. Who has all six?
                4. Let the report read. What happens to the lines in the diary?

                **How to read it:** the numbers in the diary are the line numbers, and Kafka calls them **offsets**. They start at 0. The purple bars are the bookmarks: they show how far each reader has come.

                ## Batch or stream?

                A **batch** job works on a pile of data, for example once per night. A **streaming** job works on events as they come in. Streaming sounds more modern, but it's also more work: it runs day and night, and somebody must repair it at 3 a.m.

                So ask one question first: **what does somebody do with the number, and how quickly?** If a person looks at it once per morning, a batch per night is enough. If a program must stop a fraud in ten seconds, you need a stream. And there's a lot in between: a small batch every five minutes is often the best answer.
            """),
            "objectives": ["Read the introduction.", "Answer the quiz."],
            "quiz": [
                {"id": "code", "q": "Your program asks an API and gets the status `401`. What should it do?",
                 "options": ["Try again some times, and wait a little longer after each try",
                             "Wait one minute and try again",
                             "Stop with an error, because the key isn't right",
                             "Go on with the next page, because `401` is only a warning"],
                 "answer": 2,
                 "explain": "The same question with the same key gets the same answer. Many APIs even block you if you try a wrong key too often.",
                 "nudge": "Will the answer be different in one minute, if nobody changes the key?"},
                {"id": "pages", "q": "A script asks a partner for all customers. It always gets exactly 100, and there's no error. What do you think?",
                 "options": ["The partner has exactly 100 customers", "The script reads only the first page", "The network is slow", "The key is wrong"],
                 "answer": 1,
                 "explain": "A round number like 100, 500 or 1,000 is always suspicious. Look for a sign of the next page: `next`, `cursor`, `has_more`, or a link.",
                 "nudge": "Is 100 a number that happens by accident?"},
                {"id": "queue", "q": "What's special about Kafka, compared with a normal queue?",
                 "options": ["A message stays there after somebody has read it, and others can read it, too",
                             "A message goes to exactly one reader, and to nobody else",
                             "It needs no computer of its own, because it runs inside of your program",
                             "It sorts the messages of all partitions by time before you read them"],
                 "answer": 0,
                 "explain": "Each consumer has its own bookmark. So finance, risk and marketing can read the same bets, each one at its own speed. And you can go back and read again.",
                 "nudge": "Think of the diary with many bookmarks."},
                {"id": "need", "q": "Maya looks at one report every Monday morning. She asks: \"Can we have it in real time?\" What's a good first answer?",
                 "options": ["\"Yes, we'll build a stream for it. That's the modern way, and everybody does it.\"",
                             "\"No, a report can't be in real time, because the data has to be loaded first.\"",
                             "\"Only if we buy new computers, because a stream needs a lot more memory.\"",
                             "\"What would you do differently, if the number was fresher?\""],
                 "answer": 3,
                 "explain": "Often the answer is \"nothing\", and then a batch per night is cheaper and safer. But sometimes you find out what somebody really needs.",
                 "nudge": "Which answer helps you to find out how fresh the number must be?"},
                {"id": "hook", "q": "A payment company sends you a webhook for each payment. Your server was off for ten minutes. What's the danger?",
                 "options": ["None: a webhook waits until your server is there again",
                             "The payments of these ten minutes may be missing in your data",
                             "The payments are cancelled, because nobody has said yes to them",
                             "All payments of the day come a second time, to be safe"],
                 "answer": 1,
                 "explain": "Good companies try again some times, but you can't be sure. So many teams use both: the webhook for speed, and once per day a question to the API: \"What happened yesterday?\"",
                 "nudge": "Who was there to listen?"},
            ],
            "hints": [],
            "codex": {"title": "APIs and streams in one page", "text": md("""
                - **Pull:** you ask an **API**. **Push:** a **webhook** or a **stream** tells you.
                - `4…`: your mistake, don't repeat it. `5…` and `429`: wait, and try again.
                - APIs have **pages** and **rate limits**. A round number of rows is suspicious.
                - **Kafka** is a diary: producers write at the end, and each consumer has its own bookmark. Messages stay for some days.
                - **Batch or stream?** Ask what somebody does with the number, and how quickly.
            """)},
            "debrief": [("maya", "So not everything has to be real time? That's the first cheap answer I've ever got from IT."),
                        ("lena", "Live odds do, though. Saturday, 19:00. Let's start with the partner.")],
        },
        # ------------------------------------------------------------------ 12.2
        {
            "id": "12.2",
            "type": "field",
            "title": "The partner's door",
            "skill": "Ingestion",
            "xp": 100,
            "coffee": 3,
            "story": [
                ("system", "Tuesday, 10:05 · #data-team"),
                ("lena", "MatchFeed has opened our account. We can get all matches from their API. The file with the documentation is a website, very modern."),
                ("jonas", "I've tried it already. I got 50 matches. Is that all? Football seems smaller than I thought."),
                ("lena", "No, Jonas. That's only page one. Can you please write a proper script?"),
            ],
            "body": md("""
                MatchFeed is a company that we made up. But its API is a real one: a small web server that runs on your computer, and behaves like the ones out there.

                ## Step 1. Open the partner's door

                You need two terminals today: one for the partner, and one for you. In VS Code, open a new terminal with the **+** at the top right of the terminal window. There, type:

                ```
                python -m datashift.tools.partner_api
                ```

                *You should see* an address and a key that is only yours:

                ```text
                  MatchFeed is running. Stop it with Ctrl+C.

                  Documentation:  http://127.0.0.1:8770/docs
                  Your API key:   mf-…
                ```

                Leave this terminal open. It will show you a line for each question that somebody asks. (Does it say "No module named fastapi"? Then your `.venv` isn't active in the new terminal: `.venv\\Scripts\\Activate.ps1`.)

                ## Step 2. Keep the key

                Open `.env`, and add these two lines at the end, with your key from the terminal:

                ```
                PARTNER_URL=http://127.0.0.1:8770
                PARTNER_KEY=
                ```

                An **API key** is like a password: whoever has it, can ask in your name. So it never goes into the code.

                ## Step 3. Ask your first questions by hand

                Open **http://127.0.0.1:8770/docs** in your browser. *You should see* a page with the title **MatchFeed API**. Many APIs have a page like this one. You can read what's possible, and also try it out.

                1. Click **GET /v1/matches**, then **Try it out**, then the blue button **Execute**. *You should see* the code `401` below: you haven't shown your key yet.
                2. Click **Authorize** at the top right, paste your key, click **Authorize** again, and close the window. Now click **Execute** again. *You should see* `200`, and matches in JSON.
                3. Scroll to the end of the answer. There's `next_cursor`, with a strange text. That's the sign that there are more pages.

                Look at your first terminal, too. Each of your questions is there, with its status code.

                ## Step 4. Write the script

                `requests` is the most popular Python library for HTTP. Install it in your second terminal:

                ```
                python -m pip install -r requirements.txt
                ```

                Create `pipelines/fetch_matches.py`. One part is missing:

                ```python
                import json
                import os
                from pathlib import Path

                import requests
                from dotenv import load_dotenv

                load_dotenv()
                URL = os.environ["PARTNER_URL"] + "/v1/matches"
                TARGET = Path("data/partner/matches.jsonl")

                session = requests.Session()
                session.headers["X-API-Key"] = os.environ["PARTNER_KEY"]


                def ask(params):
                    \"\"\"One question, one page.\"\"\"
                    answer = session.get(URL, params=params, timeout=10)
                    answer.raise_for_status()
                    return answer.json()


                matches = []
                pages = 0
                params = {"limit": 100}
                while True:
                    page = ask(params)
                    pages += 1
                    matches += page["data"]
                    # YOUR PART: was this the last page? Then leave the loop. If not, ask for the next one
                    break

                TARGET.parent.mkdir(parents=True, exist_ok=True)
                with TARGET.open("w", encoding="utf-8") as file:
                    for match in matches:
                        file.write(json.dumps(match) + "\\n")

                print(f"Saved {len(matches):,} matches from {pages} pages.")
                ```

                - A `Session` keeps the connection open, and sends your key with every question.
                - `params` is the part of the address after the `?`. `{"limit": 100}` becomes `?limit=100`.
                - `timeout=10`: if there's no answer after ten seconds, stop with an error. Without this, a script can hang for hours, and nobody notices.
                - `raise_for_status()` turns a "no" (`4…` or `5…`) into an error. Without it, your script would go on with the text of the error, as if it was data.
                - `matches += page["data"]` adds all matches of this page to the end of the list.
                - We save one JSON object per line, exactly as we got it. This format is called **JSON Lines**. If we find a mistake in our own code later, we still have the original.

                **Your part:** the `break` at the end always leaves the loop after the first page. Change this. `page["next_cursor"]` is the text from step 3, or `None` on the last page. If there's a next page, put the text into `params["cursor"]`, and the loop asks again.

                Run it:

                ```
                python pipelines/fetch_matches.py
                ```

                *You should see*:

                ```text
                Saved 1,234 matches from 13 pages.
                ```

                Does it run forever? Look at the other terminal. If all lines are the same, without a `cursor`, your script asks for the first page again and again. Stop it with `Ctrl+C`.

                Open `data/partner/matches.jsonl` in VS Code and look around. Then run the checks. The game runs your script, too, with an API of its own, other matches and smaller pages.
            """),
            "objectives": [
                "**Step 2:** the address and the key of the partner are in `.env`, and nowhere else.",
                "**Step 4:** `pipelines/fetch_matches.py` gets all pages, and saves 1,234 matches.",
                "A wrong key stops the script with an error.",
            ],
            "check": checks.matches_fetched,
            "questions": [
                {"id": "cancelled", "kind": "number", "q": "How many of the matches in your file have the status `cancelled`?",
                 "unit": "matches", "answer_fn": checks.cancelled,
                 "explain": "Nobody can win or lose a bet on them: the players get their money back.",
                 "nudge": "Press `Ctrl+F` in VS Code and search for `\"status\": \"cancelled\"`. It shows you how often it's there. DuckDB can read the file, too: `SELECT status, count(*) FROM 'data/partner/matches.jsonl' GROUP BY 1`."},
                {"id": "cursor", "q": "Some APIs have page numbers: `?page=2`. MatchFeed has a cursor. Between your page 1 and your page 2, a match changes and moves in the list. What can happen with page numbers?",
                 "options": ["Nothing: a page always has the same rows, as long as you use the same number",
                             "The API stops with an error, because the list isn't the same any more",
                             "All rows move by one place, and you miss a match or get one twice",
                             "Page 2 gets bigger, because the match is added to it at the end"],
                 "answer": 2,
                 "explain": "\"Page 2\" means \"rows 101 to 200 of the list as it is *now*\". A cursor means \"everything after this match\", so it doesn't matter what happens before it.",
                 "nudge": "Row 101 is taken away from the end, and put to the start. Which row is number 101 now, and did you see it?"},
                {"id": "raw", "q": "Why do we save the answer exactly as it is, and not only the columns that we need today?",
                 "options": ["JSON is faster to read than a table, so all of the later steps are faster",
                             "Then we have the original, if we need another column or find a mistake",
                             "The partner wants to see that we didn't change anything in their data",
                             "It needs less space than a table, because the columns have no types"],
                 "answer": 1,
                 "explain": "This is the raw layer from Level 2 again. An API only tells you how things are now. If you didn't save last month's odds, nobody can give them back to you.",
                 "nudge": "Can you ask the API what the odds were last month?"},
            ],
            "hints": [],
            "codex": {"title": "Get data from an API", "text": md("""
                ```python
                s = requests.Session()
                s.headers["X-API-Key"] = key
                while True:
                    r = s.get(url, params=params,
                              timeout=10)
                    r.raise_for_status()
                    page = r.json()
                    rows += page["data"]
                    if not page["next_cursor"]:
                        break
                    params["cursor"] = (
                        page["next_cursor"])
                ```

                - Always a **timeout**, always `raise_for_status()`.
                - Go through **all pages**. A cursor is safer than page numbers.
                - Save the answer **raw**. The key lives in the environment.
            """)},
            "debrief": [("jonas", "1,234 matches! Football is big again."),
                        ("sam", "Wait until Saturday evening. Then everybody asks them at the same time, and their server gets... let's say, emotional.")],
        },
        # ------------------------------------------------------------------ 12.3
        {
            "id": "12.3",
            "type": "field",
            "title": "Saturday evening",
            "skill": "Reliability",
            "xp": 120,
            "coffee": 4,
            "story": [
                ("system", "Saturday, 19:02 · #data-team"),
                ("priya", "Kick-off! 24 matches at the same time. But our odds are from lunch 😱"),
                ("jonas", "I run the script again and again, and it always stops. Sometimes `429`, sometimes `503`. It's not even the same error!"),
                ("lena", "Everybody asks MatchFeed at the moment. Our script needs better manners: ask for less, wait if they're busy, and don't give up at once."),
            ],
            "body": md("""
                Your script works on a quiet morning. But it gives up at the first problem, and it downloads all matches again, even if only a few have changed. Tonight, both are a problem.

                ## Step 1. See the problem

                In the terminal of MatchFeed, stop the server with `Ctrl+C`. Then start it again, and now it's Saturday evening:

                ```
                python -m datashift.tools.partner_api --match-day
                ```

                In your other terminal, run the script from the last task:

                ```
                python pipelines/fetch_matches.py
                ```

                *You should see* a long error. Its last line says `503 Server Error: Service Unavailable`. Run it again at once, and you may see `429 Client Error: Too Many Requests` instead. This partner lets you ask three questions in four seconds, and sometimes it has a problem of its own.

                ## Step 2. The rules of a good guest

                - **`429`:** the answer has a header `Retry-After`, with a number of seconds. Wait that long. Not shorter.
                - **`5…`, or no answer at all:** wait and try again. But wait longer each time: 1 second, 2, 4, 8… This is called **exponential backoff**. A server with a problem doesn't get better if everybody knocks at the door every second.
                - **A bit of luck:** add a random part of a second to each wait. This is called **jitter**. Without it, a thousand programs that failed together would all come back in the same moment, and break the server again.
                - **All other `4…`:** don't try again. The question is wrong.
                - **Stop at some point.** After six tries, end with an error, so that somebody hears about it.

                ## Step 3. Ask only for what's new

                Each match has `updated_at`: when it changed for the last time. The newest one in your file tells you how fresh your file is. Then you can ask the partner: "What has changed **since then**?" You know this idea from Level 3, with your own database. It's called an **incremental load**.

                Create `pipelines/sync_matches.py`. There are three parts for you:

                ```python
                import json
                import os
                import random
                import time
                from pathlib import Path

                import requests
                from dotenv import load_dotenv

                load_dotenv()
                URL = os.environ["PARTNER_URL"] + "/v1/matches"
                TARGET = Path("data/partner/matches.jsonl")
                TRIES = 6

                session = requests.Session()
                session.headers["X-API-Key"] = os.environ["PARTNER_KEY"]


                def ask(params):
                    \"\"\"One question. If the partner is busy or has a problem, wait and try again.\"\"\"
                    for attempt in range(TRIES):
                        wait = 1 + random.random()  # YOUR PART 1: twice as long after each try
                        try:
                            answer = session.get(URL, params=params, timeout=10)
                            if answer.status_code == 429:
                                pass  # YOUR PART 2: how long does the partner want you to wait?
                            elif answer.status_code < 500:
                                answer.raise_for_status()
                                return answer.json()
                            problem = f"Status {answer.status_code}"
                        except (requests.ConnectionError, requests.Timeout):
                            problem = "No answer"
                        if attempt + 1 < TRIES:
                            print(f"  {problem}. Waiting {wait:.1f} seconds")
                            time.sleep(wait)
                    raise SystemExit(f"{problem}, {TRIES} times. The partner is down.")


                matches = {}
                with TARGET.open(encoding="utf-8") as file:
                    for line in file:
                        match = json.loads(line)
                        matches[match["match_id"]] = match

                newest = max(match["updated_at"] for match in matches.values())
                changed = 0
                params = {"limit": 100, "updated_since": newest}
                while True:
                    page = ask(params)
                    for match in page["data"]:
                        changed += 1
                        # YOUR PART 3: the new version of a match replaces the old one
                    if page["next_cursor"] is None:
                        break
                    params["cursor"] = page["next_cursor"]

                new_file = TARGET.with_suffix(".new")
                with new_file.open("w", encoding="utf-8") as file:
                    for match in matches.values():
                        file.write(json.dumps(match) + "\\n")
                new_file.replace(TARGET)

                print(f"{changed} changes since {newest}. The file has {len(matches):,} matches now.")
                ```

                - `matches` is a dictionary with the ID as the key. So there's always only one version of each match.
                - `elif answer.status_code < 500`: here come the good answers, and also `401` and `404`. For those, `raise_for_status()` stops the script at once.
                - `new_file.replace(TARGET)`: we first write a second file, and then swap them in one moment. If the script breaks in the middle, the old file is still complete.
                - `raise SystemExit(…)` prints the text and ends the script with an error, like `sys.exit` in 9.4.

                **Your parts:**

                1. `attempt` counts 0, 1, 2, 3… In Python, `2 ** attempt` is 1, 2, 4, 8… Use it for `wait`, and keep the random part.
                2. Replace `pass`: set `wait` to the number in `answer.headers["Retry-After"]`. A header is always text, so you need `int(…)`.
                3. One line. Put `match` into the dictionary `matches`.

                Run it:

                ```
                python pipelines/sync_matches.py
                ```

                *You should see* something like this. The waits can be different:

                ```text
                  Status 503. Waiting 1.4 seconds
                  Status 429. Waiting 3.0 seconds
                333 changes since 2027-03-13T11:58:40Z. The file has 1,255 matches now.
                ```

                Two problems, and you still have everything. Run it once more. *You should see* only one or two changes now. Why not zero? That's the question below.

                Then run the checks. The game tries your script on a very bad evening: with a long `Retry-After`, with a server that never comes back, and with a wrong key.
            """),
            "objectives": [
                "`pipelines/sync_matches.py` asks only for changes, and your file has all 1,255 matches in their newest version.",
                "It waits as long as `Retry-After` says. After a `5…`, each wait is longer than the last one.",
                "It gives up after some tries, and it never repeats a `401`. The old file stays complete.",
            ],
            "check": checks.matches_synced,
            "questions": [
                {"id": "same", "q": "On the second run, nothing has changed, but you still get one or two matches. Why is it good that the API says \"at this time **or later**\", and not only \"later\"?",
                 "options": ["It's a small mistake of the partner, but it doesn't do any harm",
                             "With \"later\", you could miss a second match from the same second",
                             "The API must always send something, or your script would stop with an error",
                             "Then you can see that the connection works, also when nothing has changed"],
                 "answer": 1,
                 "explain": "It's better to get one match twice than to lose one. And twice is no problem, because your dictionary keeps one version of each.",
                 "nudge": "You read at 12:00:00. Half a second later, still in 12:00:00, another match changes."},
                {"id": "jitter", "q": "1,000 phones lose their connection to a server at the same moment. All of them try again after exactly 1, 2, 4 and 8 seconds. What's the problem?",
                 "options": ["8 seconds is too long: most people close the app before that",
                             "There's no problem: after 15 seconds, all of them have had their turn",
                             "They all come back in the same moments, and the server breaks again and again",
                             "They need more tries, because the server may be off for an hour"],
                 "answer": 2,
                 "explain": "This has its own name: **thundering herd**. With a random part in each wait, the 1,000 questions spread out.",
                 "nudge": "What does the server see at second 1, at second 2 and at second 4?"},
                {"id": "post", "q": "Another API lets you **pay** money to a player: `POST /payments`. You send it, and get no answer, only a timeout. Can you simply try again?",
                 "options": ["Yes: a timeout means that the server didn't get the question",
                             "Yes, but only once, because two tries are never too many",
                             "Careful: maybe the money was sent, and only the answer got lost",
                             "No: after a timeout, the API doesn't take the same payment any more"],
                 "answer": 2,
                 "explain": "Reading twice is harmless. Paying twice isn't. Good APIs take an **idempotency key**: the same key a second time means \"I already know this one\", and nothing happens.",
                 "nudge": "Where could the connection have broken: before the payment, or after it?"},
            ],
            "hints": [],
            "codex": {"title": "Retries with good manners", "text": md("""
                | Answer | Do |
                |---|---|
                | `429` | wait for `Retry-After` |
                | `5…`, timeout | wait 1, 2, 4, 8 s + random |
                | other `4…` | stop, it's your mistake |

                - **Exponential backoff:** each wait is twice as long. **Jitter:** a random part.
                - Give up after some tries, **with an error**.
                - Ask only for changes (`updated_since`), with "this time **or later**", and let the new version replace the old one.
                - Write a new file, then swap it with `replace()`.
                - Repeating a payment needs an **idempotency key**.
            """)},
            "debrief": [("priya", "The odds are fresh! And the script says \"waiting 2.7 seconds\". It's more polite than most people here."),
                        ("jonas", "I also wait 2.7 seconds before I answer Maya. It's called jitter."),
                        ("sam", "Now to our own data. The bets of tonight come in faster than any of your scripts can ask.")],
        },
        # ------------------------------------------------------------------ 12.4
        {
            "id": "12.4",
            "type": "field",
            "title": "The diary that never ends",
            "skill": "Ingestion",
            "xp": 110,
            "coffee": 3,
            "story": [
                ("system", "Monday, 11:00 · #data-team"),
                ("sam", "On Saturday, we had 100 bets per minute. Risk, finance and Priya's page all wanted them at once. My poor database!"),
                ("daniel", "And I still got them too late. If somebody bets a lot of money in ten minutes, I want to know it in the eleventh. Not on Monday."),
                ("lena", "So the app shouldn't send its bets to five places. It should write them into **one** diary, and everybody reads it. Time for Kafka."),
            ],
            "body": md("""
                **Apache Kafka** is one of the most wanted names in job ads for data engineers. Today you run your own one.

                ## Step 1. Add Kafka to your cloud

                Create a new folder `stream`, next to `pipelines` and `cloud`. In it, create a file `compose.yml`:

                ```yaml
                services:
                  kafka:
                    image: apache/kafka:4.4.0
                    working_dir: /opt/kafka/bin
                    environment:
                      KAFKA_NODE_ID: 1
                      KAFKA_PROCESS_ROLES: broker,controller
                      KAFKA_CONTROLLER_QUORUM_VOTERS: 1@localhost:9093
                      KAFKA_CONTROLLER_LISTENER_NAMES: CONTROLLER
                      KAFKA_LISTENERS: LAPTOP://:9092,DOCKER://:19092,CONTROLLER://:9093
                      KAFKA_ADVERTISED_LISTENERS: LAPTOP://127.0.0.1:9092,DOCKER://kafka:19092
                      KAFKA_LISTENER_SECURITY_PROTOCOL_MAP: LAPTOP:PLAINTEXT,DOCKER:PLAINTEXT,CONTROLLER:PLAINTEXT
                      KAFKA_INTER_BROKER_LISTENER_NAME: DOCKER
                      KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR: 1
                      KAFKA_AUTO_CREATE_TOPICS_ENABLE: "false"
                      KAFKA_LOG_DIRS: /var/lib/kafka/data
                      KAFKA_HEAP_OPTS: -Xmx512m
                    ports:
                      - "127.0.0.1:9092:9092"
                    volumes:
                      - kafka-data:/var/lib/kafka/data

                  kafka-ui:
                    image: kafbat/kafka-ui:v1.5.1
                    environment:
                      KAFKA_CLUSTERS_0_NAME: playline
                      KAFKA_CLUSTERS_0_BOOTSTRAPSERVERS: kafka:19092
                    ports:
                      - "127.0.0.1:8085:8080"
                    depends_on:
                      - kafka

                volumes:
                  kafka-data:
                ```

                That's a lot of settings, and nobody knows them by heart. Only one thing is worth a closer look, because it costs beginners a whole evening: Kafka has **two doors**.

                - `LAPTOP` is for programs on your computer. They find Kafka at `127.0.0.1:9092`.
                - `DOCKER` is for other containers, like Spark. For them, Kafka's address is `kafka:19092`.

                When a program connects, Kafka answers: "Good. From now on, please use *this* address." That's the line `ADVERTISED_LISTENERS`. If the address is wrong for this program, the first contact works, and everything after it fails.

                `kafka-ui` is a website that shows you what's in Kafka. And `AUTO_CREATE_TOPICS_ENABLE: "false"` means: if somebody makes a mistake in a name, they get an error, and not a new, empty topic.

                Now tell Docker about the new file. In the `docker-compose.yml` of the main folder, add one line to the list at the top:

                ```yaml
                include:
                  - cloud/compose.yml
                  - stream/compose.yml
                ```

                And add the address to `.env`:

                ```
                KAFKA_URL=127.0.0.1:9092
                ```

                Start both. In the terminal:

                ```
                docker compose up -d kafka kafka-ui
                ```

                The first time, Docker downloads about 460 MB. *You should see* `Started` for both.

                ## Step 2. Create a topic

                A **topic** is one diary, for one kind of event. Ours is for bets:

                ```
                docker compose exec kafka ./kafka-topics.sh --bootstrap-server kafka:19092 --create --topic bets --partitions 3
                ```

                `docker compose exec kafka …` runs a command inside the container. *You should see* `Created topic bets.` (Are there some lines with `WARN … could not be established` first? Then Kafka is still starting. The command waits for it.)

                **Three partitions** means: the diary has three volumes, and three readers can work at the same time. With one partition, a second reader would have nothing to do.

                ## Step 3. Kick-off

                Install the library for Python. It's called `confluent-kafka`, because the company Confluent makes it:

                ```
                python -m pip install -r requirements.txt
                ```

                Now play Saturday's first half again. It takes about 50 seconds, because one minute of the match takes one second:

                ```
                python -m datashift.tools.live_bets first-half
                ```

                While it runs, open **http://127.0.0.1:8085** in your browser. Click **Topics**, then **bets**, then **Messages**. *You should see* bets in JSON, and more of them each time that you load the page again.

                Look at one line in the table:

                - **Partition** and **offset** are the address of a message: volume 2, line 417. The offset only grows, and a message never changes its place.
                - **Key** is the ID of the player. Kafka calculates the partition from the key. So **all bets of one player are always in the same partition**, and there, they're in the right order. Between two partitions, Kafka promises no order at all.

                Wait until the terminal says `Done`.

                ## Step 4. Your first consumer

                Create `stream/first_look.py`:

                ```python
                import os

                from confluent_kafka import Consumer
                from dotenv import load_dotenv

                load_dotenv()
                consumer = Consumer({
                    "bootstrap.servers": os.environ["KAFKA_URL"],
                    "group.id": "first-look",
                    "auto.offset.reset": "earliest",
                })
                consumer.subscribe(["bets"])

                seen = 0
                while seen < 5:
                    message = consumer.poll(1.0)
                    if message is None:
                        continue
                    if message.error():
                        raise SystemExit(message.error())
                    print(f"partition {message.partition()}, offset {message.offset()}: {message.value().decode()}")
                    seen += 1

                consumer.close()
                ```

                - `group.id` is the name on the bookmark. Kafka remembers for each **group** how far it has read.
                - `auto.offset.reset` is only for a group without a bookmark: `earliest` starts at the first line, and `latest` waits for new ones.
                - `poll(1.0)` waits up to one second for the next message. `None` means: nothing yet.
                - Kafka knows nothing about JSON or text. A message is only bytes, and `.decode()` makes text out of them.

                Run it **twice**. Each time, it takes some seconds until Kafka has given it its partitions:

                ```
                python stream/first_look.py
                ```

                *You should see* five bets, for example:

                ```text
                partition 0, offset 0: {"bet_id": "B-103474", "player_id": 16, …
                partition 0, offset 1: …
                ```

                Look closely at the offsets of the second run. Then answer the questions, and run the checks.
            """),
            "objectives": [
                "**Step 1:** your Kafka is running. It's described in `stream/compose.yml`.",
                "**Steps 2 and 3:** the topic `bets` has 3 partitions, and the bets of the first half.",
                "**Step 4:** your first consumer has read some of them.",
            ],
            "check": checks.kafka_filled,
            "questions": [
                {"id": "count", "kind": "number", "q": "How many messages are in the topic `bets`?",
                 "unit": "messages", "answer_fn": checks.messages_in_topic,
                 "explain": "The players placed 4,500 bets in the first half, but there are more messages than that. When the app isn't sure if a bet arrived, it sends it again. Remember this for the next task.",
                 "nudge": "On the website, click **Topics**. The table has a column for the number of messages."},
                {"id": "player", "kind": "number", "q": "In which partition are the bets of the player with the ID **7**?",
                 "unit": "", "answer_fn": checks.partition_of_player,
                 "explain": "All of them are in this one. If you find a message with this key in another partition, look again: maybe it's 70 or 17.",
                 "nudge": "On the page **Messages**, type `\"player_id\": 7,` into the search field."},
                {"id": "again", "q": "You ran `first_look.py` a second time. Why didn't it show the same five bets?",
                 "options": ["Kafka deletes a message after somebody has read it",
                             "Kafka shows five other messages each time, so that you see different examples",
                             "The group `first-look` has a bookmark, and goes on from there",
                             "The app had sent new bets, and Kafka always shows the newest ones first"],
                 "answer": 2,
                 "explain": "The messages are still there. With another `group.id`, you'd start at the first line again. That's how five teams can read the same diary, without disturbing each other.",
                 "nudge": "What did you tell Kafka about yourself, before you asked for messages?"},
                {"id": "slow", "q": "Your consumer is too slow for three partitions. You start more copies of it, with the same `group.id`. How many copies can work at the same time?",
                 "options": ["Only one, because they all have the same `group.id`",
                             "Three: each partition has exactly one reader in a group",
                             "As many as you want, because Kafka shares the messages between them",
                             "Two, because one of the three has to lead the group"],
                 "answer": 1,
                 "explain": "Copy number four would just wait, until another one stops. So the number of partitions is the limit for your speed. That's why you think about it when you create the topic.",
                 "nudge": "Three volumes of a diary, and one bookmark for each. How many people can read?"},
            ],
            "hints": [],
            "codex": {"title": "Kafka in one page", "text": md("""
                - **Topic:** a diary for one kind of event. **Partition:** one of its volumes. **Offset:** the line.
                - Same **key**, same partition, right **order**. No order between partitions.
                - **Consumer group:** readers who share the work and one bookmark per partition.
                - Messages stay after reading, normally for 7 days.

                ```python
                c = Consumer({
                  "bootstrap.servers": address,
                  "group.id": "my-group",
                  "auto.offset.reset": "earliest"})
                c.subscribe(["bets"])
                m = c.poll(1.0)
                ```

                Connection works, and then it fails? Look at `ADVERTISED_LISTENERS`.
            """)},
            "debrief": [("daniel", "So I can have my own bookmark? And nobody has to do anything for me?"),
                        ("sam", "Exactly. I write each bet once, and I don't care who reads it. My database says thank you."),
                        ("lena", "Now let's save them. All of them. Once.")],
        },
        # ------------------------------------------------------------------ 12.5
        {
            "id": "12.5",
            "type": "field",
            "title": "Every bet, exactly once",
            "skill": "Reliability",
            "xp": 150,
            "coffee": 4,
            "story": [
                ("system", "Tuesday, 14:20 · #data-team"),
                ("maya", "I need tonight's bets in a normal table. And please, not one bet missing, and not one bet twice. This is money."),
                ("jonas", "And if the program crashes in the middle?"),
                ("lena", "It *will* crash. Computers restart, and networks break. So we build it so that a crash is boring."),
            ],
            "body": md("""
                Your consumer reads a bet from Kafka, and writes it to Postgres. Two steps, and between them, the computer can switch off. This small gap is the most important question of the whole level:

                | The order | A crash in the gap means |
                |---|---|
                | First move the bookmark, then save | The bet is **lost**. Nobody will read it again |
                | First save, then move the bookmark | The bet comes **twice**. After the restart, you read it again |

                Lost is lost. But "twice" is a problem that you can solve: if the bet is in the table already, do nothing. So the recipe is: **save first, then move the bookmark, and make the saving safe to repeat.** The first two parts are called **at least once**. Together with the third, the table looks as if each bet came exactly once.

                ## Step 1. Write the consumer

                Create `stream/save_bets.py`. It has two parts for you:

                ```python
                import json
                import os

                import psycopg
                from confluent_kafka import Consumer
                from dotenv import load_dotenv

                load_dotenv()

                db = psycopg.connect(
                    host="localhost",
                    port=os.getenv("POSTGRES_PORT", "5432"),
                    dbname=os.environ["POSTGRES_DB"],
                    user=os.environ["POSTGRES_USER"],
                    password=os.environ["POSTGRES_PASSWORD"],
                    connect_timeout=5,
                )
                db.execute("CREATE SCHEMA IF NOT EXISTS live")
                db.execute(\"\"\"
                    CREATE TABLE IF NOT EXISTS live.bets (
                        bet_id     text PRIMARY KEY,
                        player_id  integer NOT NULL,
                        match_id   text NOT NULL,
                        pick       text NOT NULL,
                        stake      numeric(10, 2) NOT NULL,
                        odds       numeric(6, 2) NOT NULL,
                        placed_at  timestamptz NOT NULL,
                        saved_at   timestamptz NOT NULL DEFAULT now()
                    )
                \"\"\")
                db.commit()

                # YOUR PART 1: a bet that's in the table already must be no problem
                INSERT = \"\"\"
                    INSERT INTO live.bets (bet_id, player_id, match_id, pick, stake, odds, placed_at)
                    VALUES (%(bet_id)s, %(player_id)s, %(match_id)s, %(pick)s, %(stake)s, %(odds)s, %(placed_at)s)
                \"\"\"

                consumer = Consumer({
                    "bootstrap.servers": os.environ["KAFKA_URL"],
                    "group.id": "bets-to-postgres",
                    "auto.offset.reset": "earliest",
                    "enable.auto.commit": False,
                })
                consumer.subscribe(["bets"])

                print("Waiting for bets. Stop with Ctrl+C.")
                total = 0
                try:
                    while True:
                        bets = []
                        for message in consumer.consume(200, timeout=1.0):
                            if message.error():
                                raise SystemExit(message.error())
                            bets.append(json.loads(message.value()))
                        if not bets:
                            continue
                        with db.cursor() as cur:
                            cur.executemany(INSERT, bets)
                        # YOUR PART 2: two lines, in the right order
                        total += len(bets)
                        print(f"{total:,} messages saved. The last bet is from {bets[-1]['placed_at']}")
                except KeyboardInterrupt:
                    print("Stopped.")
                finally:
                    consumer.close()
                    db.close()
                ```

                - `consume(200, timeout=1.0)` gives you up to 200 messages at once. Saving them together is much faster than one by one.
                - `except KeyboardInterrupt` catches your `Ctrl+C`, so the program ends without a long error. The lines below `finally` run in every case, also when the program stops with an error. There, the consumer says goodbye to Kafka.
                - `%(stake)s` takes the value with the name `stake` from each bet. Never put values into the SQL yourself.
                - `"enable.auto.commit": False`: normally, the library moves the bookmark by itself, every five seconds. It doesn't know if your database was quick enough. So we switch this off.

                **Your parts:**

                1. Complete the `INSERT`. You did this in Level 3: `ON CONFLICT (…) DO NOTHING` skips a row whose key is there already.
                2. There are two lines, and each one says "done" to somebody: `db.commit()` tells Postgres to really keep the rows, and `consumer.commit(asynchronous=False)` tells Kafka to move the bookmark. Which one comes first?

                ## Step 2. Let it run during the match

                Is Postgres running? If not: `docker compose up -d`. Then start your consumer:

                ```
                python stream/save_bets.py
                ```

                *You should see* it save the first half quickly. The bets were waiting in Kafka. Then it's quiet, but the program doesn't end: it waits for more.

                Open a second terminal, and start the second half:

                ```
                python -m datashift.tools.live_bets second-half
                ```

                Now your first terminal shows the bets as they come in, second by second. This is streaming!

                ## Step 3. Crash

                While the second half is still running, stop your consumer with `Ctrl+C`. The app doesn't notice, and sends more bets. How many are waiting for you? Ask Kafka, in the first terminal:

                ```
                docker compose exec kafka ./kafka-consumer-groups.sh --bootstrap-server kafka:19092 --describe --group bets-to-postgres
                ```

                *You should see* a table with one line per partition. (`Consumer group 'bets-to-postgres' has no active members` above it is right: you've just stopped it.) Three columns are important:

                - `CURRENT-OFFSET`: your bookmark.
                - `LOG-END-OFFSET`: the end of the diary.
                - `LAG`: the difference. That's how many messages are waiting. **The lag is the number that every streaming team watches.** If it grows and grows, the consumer is too slow, or it's broken.

                Start your consumer again. *You should see* that it goes on where it stopped, and soon there's nothing left. Ask for the lag once more: it's 0. (Always stop it with `Ctrl+C`. If you close the terminal instead, Kafka doesn't know that your consumer is gone, and the next one has to wait up to 45 seconds.)

                ## Step 4. Read everything again

                Now the hardest test. We put the bookmark back to the first line, and your consumer reads all bets a second time. Stop the consumer with `Ctrl+C`, and then:

                ```
                docker compose exec kafka ./kafka-consumer-groups.sh --bootstrap-server kafka:19092 --group bets-to-postgres --topic bets --reset-offsets --to-earliest --execute
                ```

                In DBeaver, look at your table before and after. (Is the schema `live` not there? Right-click the database, and then **Refresh**.)

                ```sql
                SELECT count(*), sum(stake) FROM live.bets;
                ```

                *You should see* 9,000 bets. Start your consumer, let it read everything again, and ask once more. If the numbers are the same, a crash can't hurt you anymore.

                In real life, this is called a **replay**. You need it when you find a mistake in your code, and want to calculate everything again.

                Then run the checks. The game starts your consumer with a small Kafka in the memory and an empty database of its own, makes the database slow, and kills the program in the middle. It takes about 15 seconds. Your own table is only read.
            """),
            "objectives": [
                "`stream/save_bets.py` saves first, and moves the bookmark afterwards.",
                "Killed in the middle and started again, it has every bet exactly once.",
                "Your table `live.bets` has all bets of both halves, and the lag is 0.",
            ],
            "check": checks.bets_saved,
            "questions": [
                {"id": "doubles", "kind": "number", "q": "How many messages in your topic `bets` are **repeats** of a bet that was there before?",
                 "unit": "messages", "answer_fn": checks.repeats,
                 "explain": "The app promises \"at least once\", like almost every system. Without your `ON CONFLICT`, each of them would be a crash, or a bet that counts twice.",
                 "nudge": "You know how many messages are in the topic, and how many bets are in your table."},
                {"id": "gap", "q": "The bets are in the database, and `db.commit()` is done. Then the power goes off, **before** the line `consumer.commit(…)`. What happens after the restart?",
                 "options": ["The last bets are lost",
                             "The last bets are in the table twice, and you have to delete them by hand",
                             "The consumer stops, because its bookmark and the table don't fit together",
                             "The consumer reads the last bets again, and `ON CONFLICT` skips them"],
                 "answer": 3,
                 "explain": "That's the good side of the gap. The other order would lose them, and nobody would notice.",
                 "nudge": "Where's the bookmark, and what's in the table?"},
                {"id": "lag", "q": "At 20:00, the lag is 200. At 20:05 it's 900, and at 20:10 it's 2,400. What does this tell you?",
                 "options": ["Everything is fine: a lag of some thousand messages is normal on a match day",
                             "The bets come in faster than you can save them. The table gets older and older",
                             "The table has 2,400 wrong rows, and somebody has to repair them",
                             "2,400 bets are lost, because Kafka deletes what nobody has read"],
                 "answer": 1,
                 "explain": "Nothing is lost, but it's late. One number says little here. What counts is whether it **grows**. Then you save bigger groups at once, or start a second copy.",
                 "nudge": "In which direction do the numbers go?"},
            ],
            "hints": [],
            "codex": {"title": "At least once, and safe to repeat", "text": md("""
                1. Read some messages.
                2. **Save** them: `db.commit()`.
                3. **Then** move the bookmark: `consumer.commit(asynchronous=False)`.
                4. Make saving **safe to repeat**: `ON CONFLICT (id) DO NOTHING`.

                The other order **loses** data. Set `"enable.auto.commit": False`.

                **Lag** is how many messages are waiting:

                ```
                kafka-consumer-groups.sh
                  --bootstrap-server kafka:19092
                  --describe --group my-group
                ```

                A **replay** puts the bookmark back: `--reset-offsets --to-earliest --execute`.
            """)},
            "debrief": [("jonas", "I tried to break it. I stopped it eleven times. 9,000 bets, every time. I'm a bit disappointed."),
                        ("maya", "I'm not."),
                        ("daniel", "Can I see how much money comes in per five minutes? While it's happening?")],
        },
        # ------------------------------------------------------------------ 12.6
        {
            "id": "12.6",
            "type": "field",
            "title": "Five minutes at a time",
            "skill": "Modeling",
            "xp": 140,
            "coffee": 4,
            "story": [
                ("system", "Wednesday, 10:40 · #data-team"),
                ("daniel", "I need one line for every five minutes: how many bets, and how much money. If a line looks strange, I look at the match."),
                ("sam", "Easy. Count what arrives in five minutes, write it down, next!"),
                ("lena", "And the phone in the train tunnel? It sends the bet from 19:23 at 19:31. Which line does it belong to?"),
                ("sam", "...I'll get coffee."),
            ],
            "body": md("""
                Each bet has two times: when the player **placed** it, and when it **arrived**. They're called **event time** and **processing time**. Daniel wants to know when people bet, so we count by event time. But then there's a difficult question: when is a line finished? A bet from 19:23 could still come at 19:31.

                The answer is a promise: "We wait for ten minutes, and then the line is closed." This promise is called a **watermark**. If the newest bet that we've seen is from 19:45, the watermark is at 19:35. All windows that ended before 19:35 are closed and written. Whatever comes later for them is ignored.

                A long watermark means more complete numbers, but later. A short one means quick numbers, but some bets are missing. There's no perfect answer.

                ## Step 1. Teach Spark to read Kafka

                Spark has a part for this, called **Structured Streaming**. It only needs the connector to Kafka. Open `cloud/spark.conf`, and find the long line `spark.jars.packages`. Add this at its **end**, directly after the last word, without a space:

                ```text
                ,org.apache.spark:spark-sql-kafka-0-10_2.13:4.3.0
                ```

                ## Step 2. Write the job

                Create `cloud/jobs/live_windows.py`. There are two parts for you:

                ```python
                from pyspark.sql import SparkSession
                from pyspark.sql import functions as F

                LAKE = "s3a://playline-lake"
                SHAPE = "bet_id STRING, player_id INT, match_id STRING, pick STRING, stake DECIMAL(10, 2), odds DECIMAL(6, 2), placed_at TIMESTAMP"

                spark = SparkSession.builder.appName("live_windows").getOrCreate()
                spark.conf.set("spark.sql.shuffle.partitions", 4)

                messages = (
                    spark.readStream.format("kafka")
                    .option("kafka.bootstrap.servers", "kafka:19092")
                    .option("subscribe", "bets")
                    .option("startingOffsets", "earliest")
                    .option("maxOffsetsPerTrigger", 2000)
                    .load()
                )
                bets = (
                    messages
                    .select(F.from_json(F.col("value").cast("string"), SHAPE).alias("bet"))
                    .select("bet.*")
                )

                windows = (
                    bets
                    # YOUR PART 1: the watermark. Wait ten minutes for late bets
                    .dropDuplicatesWithinWatermark(["bet_id"])
                    # YOUR PART 2: one group for every five minutes, with "bets" and "staked"
                    .select(F.col("window.start").alias("window_start"), "bets", "staked")
                )

                query = (
                    windows.writeStream
                    .format("parquet")
                    .outputMode("append")
                    .option("path", f"{LAKE}/marts/live_windows/")
                    .option("checkpointLocation", f"{LAKE}/checkpoints/live_windows/")
                    .trigger(availableNow=True)
                    .start()
                )
                query.awaitTermination()

                read = sum(step["numInputRows"] for step in query.recentProgress)
                print(f"Read {read:,} new messages in {len(query.recentProgress)} steps.")
                spark.read.parquet(f"{LAKE}/marts/live_windows/").orderBy("window_start").show(50, truncate=False)
                spark.stop()
                ```

                It looks almost like your job from Level 11. That's the idea of Structured Streaming: you write a normal query, and Spark runs it again and again, on whatever is new. These lines are different:

                - `readStream` and `writeStream`, and not `read` and `write`.
                - `from_json` turns the text of the message into columns.
                - `dropDuplicatesWithinWatermark` keeps each `bet_id` once. Spark can't remember all bets forever, so it only remembers them for as long as the watermark says.
                - `F.window` makes a column called `window`, with a `start` and an `end`. That's why the line below your part takes `window.start`.
                - `maxOffsetsPerTrigger`: take 2,000 messages at a time. So the watermark moves in small steps, as it would on a live evening.
                - `outputMode("append")`: write a window once, when it's closed, and never touch it again.
                - `checkpointLocation`: Spark's own bookmark. It also keeps the windows that are still open. After a crash, Spark goes on from here.
                - `trigger(availableNow=True)`: work on everything that's new, and then stop. A stream that never stops costs money all day. Many companies start such a job every ten minutes instead.

                **Your parts:**

                1. One line: `.withWatermark(…, …)`. It needs the name of the column with the event time, and how long we wait, as text: `"10 minutes"`.
                2. Two lines. First `.groupBy(F.window(…, …))`: also with the name of the column, and the length of a window, `"5 minutes"`. Then `.agg(…)` with the number of bets, called `bets`, and the sum of `stake`, called `staked`.

                ## Step 3. Run it

                Your lake and Kafka must be running: `docker compose up -d lake kafka`. Then:

                ```
                docker compose run --rm spark live_windows.py
                ```

                The first time, Spark downloads the new part (about 11 MB). *You should see* at the end:

                ```text
                Read 9,102 new messages in 6 steps.
                +-------------------+----+--------+
                |window_start       |bets|staked  |
                +-------------------+----+--------+
                |2027-03-13 19:00:00|479 |9321.08 |
                |2027-03-13 19:05:00|523 |9615.49 |
                ```

                The last line starts at **20:25**. But the match went on until 20:45! The newest bet is from 20:44, so the watermark is at 20:34, and the window from 20:30 to 20:35 is still open. Spark keeps it in the checkpoint, and waits.

                ## Step 4. Extra time

                Send the last bets of the evening, and let your own consumer save them, too. (Stop it with `Ctrl+C`, when no new lines come.)

                ```
                python -m datashift.tools.live_bets extra-time
                ```

                ```
                python stream/save_bets.py
                ```

                Now run the Spark job again. *You should see* that it reads only the 3,033 **new** messages, and that the old lines are still there. The table goes until 20:55 now.

                ## Step 5. Compare

                You have the same bets in two places. Ask Postgres for the same table, in DBeaver:

                ```sql
                SELECT date_bin('5 minutes', placed_at, '2027-03-13 00:00+00') AS window_start,
                       count(*) AS bets, sum(stake) AS staked
                FROM live.bets
                GROUP BY 1
                ORDER BY 1;
                ```

                `date_bin` puts each time into its box of five minutes. The last value says where the counting starts. `GROUP BY 1` means: by the first column.

                (DBeaver may show the times in your own time zone. The order is the same.) One line is different from Spark's. Some phones came back only in extra time, with bets from the **first half**. For Spark, this window was closed long ago.

                That's normal, and it's why many companies have both: a quick number from the stream, and a complete one from a batch job in the night.

                **Did you make a mistake in the job, and nothing changes when you run it again?** That's the checkpoint: Spark thinks that it has read everything. To start over, open the website of your lake, http://127.0.0.1:9001/rustfs/console/, and then your bucket. Click `checkpoints`, then the three dots next to `live_windows`, and then **Delete**. Do the same with `live_windows` in `marts`. You need to delete **both**. Then run the job again.

                Answer the question, and run the checks.
            """),
            "objectives": [
                "`cloud/jobs/live_windows.py` counts bets and money for every five minutes, by the time when they were placed.",
                "It waits ten minutes for late phones, and counts each bet once.",
                "All windows from 19:00 to 21:00 are in `marts/live_windows/`.",
            ],
            "check": checks.windows_counted,
            "questions": [
                {"id": "late", "kind": "number", "q": "How many bets does Postgres have for the window that starts at **19:20** (UTC), that Spark's table doesn't have?",
                 "unit": "bets", "answer_fn": checks.too_late,
                 "explain": "They were placed around 19:22, and arrived after 20:45. No useful watermark would wait that long. But the money is real, so the final report must come from the complete table.",
                 "nudge": "Compare the line 19:20 in both tables. If DBeaver shows other hours, count from the top: it's the fifth line."},
                {"id": "third", "q": "You start the Spark job a third time, and nobody has sent new bets. What will it say?",
                 "options": ["It counts everything again, and every line is there twice", "It stops with an error", "\"Read 0 new messages\", and the table stays the same", "The table is empty"],
                 "answer": 2,
                 "explain": "The checkpoint knows how far it has read, and what it has written. Try it! If you deleted only the checkpoint, and not the table, every line would be there twice.",
                 "nudge": "Who remembers what the job did before?"},
                {"id": "long", "q": "Daniel asks: \"Why don't we wait for two hours? Then the numbers are complete!\" What's the price?",
                 "options": ["Every line appears two hours later, and Spark must keep many more open windows",
                             "None: Spark needs the same memory, and the page is just as fast",
                             "The bets that come late would be counted in two windows",
                             "Spark would have to read the whole topic again every two hours"],
                 "answer": 0,
                 "explain": "He wanted to see something strange **while it's happening**. Two hours later, the match is over. The watermark is always a trade: complete or quick.",
                 "nudge": "When can Spark write the line for 19:20, if it waits for two hours?"},
            ],
            "hints": [],
            "codex": {"title": "Windows, watermarks, checkpoints", "text": md("""
                ```python
                (stream
                  .withWatermark("placed_at",
                                 "10 minutes")
                  .dropDuplicatesWithinWatermark(
                      ["bet_id"])
                  .groupBy(F.window("placed_at",
                                    "5 minutes"))
                  .agg(F.count("*")))
                ```

                - **Event time:** when it happened. **Processing time:** when it arrived.
                - **Watermark:** how long you wait for late events. Newest event minus ten minutes.
                - **Checkpoint:** Spark's bookmark, with the open windows.
                - `availableNow=True`: do what's new, then stop.
                - To start over, delete the **output and the checkpoint**.
            """)},
            "debrief": [("daniel", "19:25: more than 10,000 euros in five minutes. That was the penalty! I can *see* the penalty!"),
                        ("lena", "And you know which number is quick, and which one is complete. Many people mix them up for years."),
                        ("sam", "By the way, the new app goes live on Sunday. I've changed almost nothing.")],
        },
        # ------------------------------------------------------------------ 12.B
        {
            "id": "12.B",
            "type": "boss",
            "title": "Incident: the poison message",
            "skill": "Reliability",
            "xp": 300,
            "coffee": 6,
            "story": [
                ("system", "Sunday, 15:24 · #incidents"),
                ("daniel", "The bets have stopped! My page is standing still since 15:00. The match is on, people are betting, and I'm **blind**."),
                ("jonas", "I've restarted the consumer. It runs for one second, and dies. I've restarted it nine times now."),
                ("sam", "The new app version went live at 15:00. But I've changed almost nothing! Only the number format. And a small thing with the login. And..."),
                ("lena", "Sam. Stop typing. Can you take this one, please? The bets are safe in Kafka, but the lag grows every second."),
            ],
            "body": md("""
                One bad message, and the whole pipeline stands still: the consumer reads it, crashes, starts again, and reads the **same** message again. This is called a **poison message** or a **poison pill**.

                **The plan**

                1. **Keep going:** save what you can, and put the broken messages aside.
                2. **The dead letters:** some of them can be repaired.
                3. **The interview:** Maya wants to know what happened.

                **Team trust: 3 points.** If your numbers are wrong in step 2, or if you give a wrong answer in the interview, it costs one point.
            """),
            "phases": [
                {"title": "Keep going",
                 "text": md("""
                    First see it with your own eyes. Send the bets of Sunday, and start your consumer:

                    ```
                    python -m datashift.tools.live_bets new-app --fast
                    ```

                    ```
                    python stream/save_bets.py
                    ```

                    *You should see* a long error. Look near its end, for the line that starts with `psycopg.errors` or `json.decoder`: it says what's wrong with the first bad message. Start your consumer again: the same error. Now look at the lag, and remember the number:

                    ```
                    docker compose exec kafka ./kafka-consumer-groups.sh --bootstrap-server kafka:19092 --describe --group bets-to-postgres
                    ```

                    There are two kinds of bad messages:

                    - **A stake like `"12,50"`:** it's text, and it has a comma. But everybody can see what it means. Repair it and save it.
                    - **Really broken ones:** half a message, no player, or no stake. Nobody can save them. But don't throw them away! Send them to a second topic, `bets.dead`, and go on with the next one. This is called a **dead letter queue**, like the room in the post office for letters without an address.

                    Create the topic:

                    ```
                    docker compose exec kafka ./kafka-topics.sh --bootstrap-server kafka:19092 --create --topic bets.dead --partitions 1
                    ```

                    *You should see* `Created topic bets.dead.` The warning above it is only about the dot in the name.

                    Now change `stream/save_bets.py`. At the top, import `Producer`, too:

                    ```python
                    from confluent_kafka import Consumer, Producer
                    ```

                    Above the line `print("Waiting for bets…")`, add:

                    ```python
                    producer = Producer({"bootstrap.servers": os.environ["KAFKA_URL"]})
                    FIELDS = ("bet_id", "player_id", "match_id", "pick", "stake", "odds", "placed_at")


                    def read_bet(message):
                        \"\"\"The bet in a message. If it's broken, this raises a ValueError.\"\"\"
                        bet = json.loads(message.value())
                        for field in FIELDS:
                            if bet.get(field) is None:
                                raise ValueError(f"no {field}")
                        # YOUR PART 1: turn a stake like "12,50" into the number 12.5
                        return bet


                    def put_aside(message, problem):
                        \"\"\"Send a broken message to the dead letters, with a note about the reason.\"\"\"
                        producer.produce(
                            "bets.dead",
                            key=message.key(),
                            value=message.value(),
                            headers={"error": str(problem), "from": f"{message.partition()}/{message.offset()}"},
                        )
                        print(f"  Put aside: {problem}")
                    ```

                    And in the loop, replace the line `bets.append(json.loads(message.value()))` with this:

                    ```python
                                try:
                                    bets.append(read_bet(message))
                                except ValueError as problem:
                                    put_aside(message, problem)
                    ```

                    **How to read it:** `raise ValueError(…)` says "this bet is broken", and the loop catches it with `except ValueError`. Half a message lands there too: the error of `json.loads` is a special kind of `ValueError`. All other errors still stop the program, and that's good. If the database is down, no bet is broken.

                    **Your parts:**

                    1. The comma. `str(…)` makes text of any value, `.replace(",", ".")` changes the comma, and `float(…)` makes a number again.
                    2. `produce` only puts a message into a box in the memory, and it's sent a moment later. If your program dies in this moment, the message is gone. `producer.flush()` waits until everything has really arrived. Where does it belong? Think of the gap in the last task: what must be safe, **before** the bookmark moves?
                    3. There's a trap in the loop: `if not bets: continue`. If a group has only broken messages, the bookmark doesn't move, and they come again and again. Let the loop go on only if there were no **messages** at all. (Save the result of `consume` in a variable first. And the last `print` uses `bets[-1]`, which needs at least one bet.)

                    Start your consumer again, and let it run until no new lines come. The lag must be 0. On the website, look at the topic `bets.dead`. Click on a message, and you can also read its headers.

                    Then run the checks. The game sends a small Sunday to your consumer, in a Kafka and a database of its own.
                 """),
                 "check": checks.keeps_going, "costs_heart": False},
                {"title": "The dead letters",
                 "text": md("""
                    Daniel can see again. But some bets are still missing, and each of them is somebody's money.

                    Look at the dead letters on the website: topic `bets.dead`, page **Messages**. There are three kinds. For half a message or a missing stake, only Sam can help: he has to look into the logs of the app. But look at the ones with the error `no player_id`. Look at their **key**.

                    The app uses the player's ID as the key of each message. So for these, we know who it was!

                    **Your part:** create `stream/repair_dead.py`, all by yourself this time. You have all the pieces in your other two scripts. It should:

                    1. Read all messages from `bets.dead`, with a new `group.id`, like `repair-dead`, from the first line.
                    2. Try to understand each one as JSON. If that's not possible, go on with the next one.
                    3. If **only** `player_id` is missing, take it from the key. In a bet, it's a number, so you need `int(…)`.
                    4. Send the repaired bet back to the topic `bets`, with its key. (`json.dumps(bet)` makes text of it.) Your normal consumer will save it. So there's still only **one** place that writes to the table.
                    5. Come to an end: if `consume(100, timeout=5.0)` gives you an empty list, you've seen everything. Then call `producer.flush()`, close the consumer, and print how many bets you repaired.

                    Never send a message back that's still broken! It would come back as a dead letter, and then again, forever.

                    ```
                    python stream/repair_dead.py
                    ```

                    *You should see* that you repaired 5 of the 14. Then start `stream/save_bets.py` once more, so that they get into the table, and stop it when it's quiet.

                    And if somebody runs your repair script twice? Its bookmark is at the end, so it finds nothing new. Even if it sent the bets again, `ON CONFLICT` would skip them. Everything fits together.

                    Then run the checks.
                 """),
                 "check": checks.dead_repaired, "costs_heart": True},
                {"title": "The interview", "quiz": True,
                 "text": "It's 17:30. All good bets are in the table, and Sam has a list with the nine broken ones. Maya comes in with a cup of tea. \"I've heard that one message has stopped everything. How is that possible?\""},
            ],
            "quiz": [
                {"id": "b1", "q": "\"One bad message out of thousands. Why did *everything* stop?\"",
                 "options": ["\"Kafka was full, because so many people were betting. Now it has more space, so this can't happen again.\"",
                             "\"The program crashed at this message, again and again. Now it puts such messages aside and goes on.\"",
                             "\"Sam changed something in the app without telling us. We've talked about it, and it won't happen again.\"",
                             "\"There were too many bets for one program. Now there are three copies of it, so it's fast enough.\""],
                 "answer": 1,
                 "explain": "The reason, and what's different now, in two sentences. And no name of a guilty person.",
                 "nudge": "What did Jonas see, nine times?"},
                {"id": "b2", "q": "\"Couldn't we simply skip the bad ones? Fourteen bets, who cares?\"",
                 "options": ["\"Yes, that's the easiest way. Fourteen out of thousands is less than one percent, and nobody will ever notice.\"",
                             "\"No, we must never go on without a message. It's better if everything stops until each of them is repaired.\"",
                             "\"We could ask the fourteen players to place their bets again. Most of them will still know what they wanted.\"",
                             "\"Each one is somebody's money. We put them aside with a note, repaired five of them, and Sam looks for the other nine.\""],
                 "answer": 3,
                 "explain": "Skipping without a note is **silent data loss**: nobody knows that something is missing. And if everything stops for one message, one phone can switch off the company.",
                 "nudge": "What happens if one of the 14 bets won 2,000 euros?"},
                {"id": "b3", "q": "\"For 24 minutes, nobody but Daniel noticed. How do we hear about it earlier next time?\"",
                 "options": ["\"We measure the lag every minute, and somebody gets a message if it keeps growing.\"",
                             "\"Daniel looks at the page more often, and calls us as soon as something is strange.\"",
                             "\"We restart the program every hour, so it can never be stuck for longer than that.\"",
                             "\"We look if the program is still running. As long as it's on, everything is fine.\""],
                 "answer": 0,
                 "explain": "**Lag** and the number of **dead letters** are the two most important alarms of a streaming team. A program that's running can still be stuck, so \"is it on?\" isn't enough.",
                 "nudge": "Which number was growing, the whole time?"},
                {"id": "b4", "q": "\"And how do we stop Sam's next small change from breaking our data?\"",
                 "options": ["\"Nobody changes the app any more without a meeting of all the teams, also for the smallest things.\"",
                             "\"We agree on the shape of a bet, and the app checks it before it sends something.\"",
                             "\"Our program gets a rule for every shape that has ever come, and we add the new ones each week.\"",
                             "\"We look at the messages of the day every evening, and write to Sam if something is different.\""],
                 "answer": 1,
                 "explain": "This is a **data contract**, and you know it from Level 5. For Kafka, there's a tool for it, the **schema registry**: it says no to a message with the wrong shape, before it gets into the topic.",
                 "nudge": "Where would you like to catch the mistake: before the message is in Kafka, or after it?"},
            ],
            "hints": [],
            "codex": {"title": "Poison messages and dead letters", "text": md("""
                One message that always crashes the consumer stops everything behind it.

                1. **Repair** what's clear (`"12,50"`).
                2. Send the rest to a **dead letter** topic: same key, same value, and a header with the reason.
                3. `flush()` the producer, **then** move the bookmark.
                4. Repair the dead letters later, and send them back to the **normal** topic.

                Two alarms: the **lag** grows, or there's a new dead letter.

                A **data contract** (for Kafka: a **schema registry**) stops wrong messages at the door.
            """)},
            "debrief": [
                ("daniel", "I can see again. Thank you. And I have a new favourite word: dead letter queue."),
                ("sam", "I've found seven of the nine in my logs. And I've written a test for the number format. Before the weekend, this time."),
                ("maya", "24 minutes. Next time, I want to hear it from you, before I hear it from Daniel. But well done."),
                ("lena", "APIs, Kafka, streaming with Spark. When an interviewer asks \"What if the consumer crashes in the middle?\", most people start to guess. **You've seen it happen, and you know which commit comes first.** 📡"),
            ],
            "reward_title": "Stream Keeper",
        },
    ],
}
