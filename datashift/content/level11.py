from ..checks import level11 as checks
from ._md import md
from .level11_terraform import TERRAFORM_TASK

LEVEL = {
    "id": 11,
    "name": "Into the Cloud",
    "topic": "Cloud storage (S3), access rights (IAM), servers out of a file (Terraform), and big data with Apache Spark",
    "book": "Fundamentals of Data Engineering, Ch. 3, 6 and 10 (Architecture, Storage, Security)",
    "stage": "Playline's app reports every tap: ten million events in one month",
    "blurb": "One laptop isn't enough anymore. Build a cloud storage that works like Amazon's, give out keys that open only one door, and send ten million events through Apache Spark. All of it runs on your computer, without an account or a credit card.",
    "missions": [
        # ------------------------------------------------------------------ 11.1
        {
            "id": "11.1",
            "type": "lore",
            "title": "Somebody else's computers",
            "skill": "Storage",
            "xp": 40,
            "coffee": 2,
            "story": [
                ("system", "Monday, 09:15 · #data-team"),
                ("sam", "The new app is out! It reports every tap, every search, every bet. February alone has **ten million** events 🚀"),
                ("priya", "And where can I see them?"),
                ("sam", "Ehm. On my laptop?"),
                ("lena", "Then it's time. We're moving to the cloud. First coffee, then the big picture."),
            ],
            "body": md("""
                ## What the cloud is

                The cloud is a building full of computers that belong to somebody else. You rent a small part of them over the internet, and you pay for what you use: by the gigabyte, by the request, or by the second.

                Three companies own most of these buildings: Amazon (**AWS**), Microsoft (**Azure**) and Google (**Google Cloud**). Job ads usually name one of them. The products have different names, but the ideas are the same. If you know one, you can learn the next one quickly:

                | What for | Amazon | Microsoft | Google | In this level |
                |---|---|---|---|---|
                | Files | **S3** | Blob Storage | Cloud Storage | RustFS |
                | Who may do what | **IAM** | Entra ID | IAM | RustFS |
                | Big jobs with Spark | EMR, Glue | Databricks | Dataproc | Spark in Docker |
                | SQL over files | Athena | Synapse, Fabric | BigQuery | DuckDB |

                **Databricks** and **Snowflake** are two more names from job ads. They run on top of all three.

                ## Why you don't need an account here

                A real account needs a credit card, and forgotten services cost money while you sleep. So you'll use **RustFS**: a free program that speaks the same language as Amazon S3. The same Python code works with both. For the real S3, you'd only change the address and the keys.

                ## Files without folders

                The most important service is **object storage**, like S3. It looks like a big folder, but it works in a different way:

                - A **bucket** is the big box. A file in it is called an **object**, and its name is the **key**: `events/day=2027-02-14/data_0.parquet`.
                - There are no real folders. The `/` is just a letter in a long name.
                - You can't change a part of an object. You can only replace it as a whole.
                - You can't rename anything. "Renaming" means: copy it to a new key, and delete the old one.

                ```lesson
                bucket
                ```

                **Try it:** press the three buttons, and watch the number of requests. Then think of a "folder" with a million files.

                **How to read it:** S3 knows only whole objects and their full names. So programs write new files, and they don't change or rename old ones.

                Why do people love it anyway? It never gets full, thousands of computers can read from it at the same time, and it's cheap.

                ## Storage here, computers there

                In your Postgres, the data and the computer that works with it belong together. In the cloud, they're separate. The files wait in S3, and that costs little. When somebody has a question, a program like Athena or Spark starts, reads the files, gives an answer, and stops again. You only pay for the computers while they work.

                Here's one day, with 500 gigabytes of files. Each question reads 80 gigabytes of them. The price of the server is made up, and the other prices are in the next table:

                ```lesson
                rent
                ```

                **Try it:** let people ask more and more often. When does the cheaper side change?

                **How to read it:** a coloured hour is an hour when a computer works, and costs money. On the right, the files are always there, but the computers aren't.

                ## What costs money

                These are the prices of AWS in the US in December 2026, rounded. They're a bit different in each region:

                | You pay for | About |
                |---|---|
                | Keeping files in S3 | $0.023 per gigabyte and month |
                | Reading requests | $0.0004 per 1,000 |
                | Questions with Athena | $5 per terabyte that it reads |
                | Data that leaves the cloud | extra |

                These numbers look tiny. In this level, you'll see how a small mistake makes them big.

                ## Who protects what

                The provider protects the building, the computers and the network. **You** protect your keys, and you decide who can read what. This is called **shared responsibility**. When you read about a data leak in the news, the building was usually fine. Somebody had left a bucket open for everybody, or put a key on GitHub.

                One more choice is yours: the **region**, so the country where your files are. Playline has players in Europe, and their personal data should stay there. So we use `eu-central-1`, which is Amazon's name for Frankfurt.
            """),
            "objectives": ["Read the briefing and answer the questions."],
            "quiz": [
                {"id": "q1", "q": "A colleague wants to rename the \"folder\" `events/` in S3. It has 10,000 files. What really happens?",
                 "options": ["Nothing special, it takes a moment, like on a laptop", "10,000 copies and 10,000 deletes", "S3 makes a new bucket", "The files get smaller"],
                 "answer": 1,
                 "explain": "The folder doesn't exist. It's only the beginning of 10,000 names, and an object can't get a new name. So each one is copied and deleted.",
                 "nudge": "What is a folder in object storage, really?"},
                {"id": "q2", "q": "Playline keeps 2,000 gigabytes in S3. How much does that cost in one month, with the price from the table?",
                 "options": ["About 5 dollars", "About 46 dollars", "About 460 dollars", "About 10,000 dollars"],
                 "answer": 1,
                 "explain": "2,000 × $0.023 = $46. Keeping data is cheap. That's why companies keep the raw files, and why the surprises are in other places.",
                 "nudge": "Gigabytes × the price for one gigabyte."},
                {"id": "q3", "q": "Nobody asks a question at night. What does Playline pay for between midnight and 06:00?",
                 "options": ["For everything, like during the day, because the cloud is never off",
                             "Only for keeping the files",
                             "Nothing at all",
                             "For the computers, but at a lower price than during the day"],
                 "answer": 1,
                 "explain": "Files and computers are separate. In a database server that runs all the time, you pay for the computer at night, too.",
                 "nudge": "What does a file need while nobody reads it?"},
                {"id": "q4", "q": "Everybody on the internet can read a bucket with Playline's customers. Whose job was it to prevent that?",
                 "options": ["Amazon's: it's their computer", "Ours: we decide who can read our data", "Nobody's: that's the risk of the cloud", "The customers'"],
                 "answer": 1,
                 "explain": "The provider protects the building. Who may read your data is your setting. In task 11.3, you'll do exactly this.",
                 "nudge": "Look at the part \"Who protects what\" again."},
                {"id": "q5", "q": "A job ad says: \"Experience with Azure Blob Storage\". You only know S3. What do you say in the interview?",
                 "options": ["Nothing. It's better to wait and see if somebody asks about it, and then to change the topic quickly",
                             "\"I've worked with S3-compatible storage, and the ideas are the same. I'd learn the rest quickly\"",
                             "\"I know Azure very well. I've used Blob Storage in all of my projects, and I like it more than S3\"",
                             "\"Azure is nearly the same as S3, so there's nothing that I'd have to learn. Even the commands are the same\""],
                 "answer": 1,
                 "explain": "It's true, and it shows that you understand the idea behind the names. Never say that you know a tool that you've never opened: the second question will show it.",
                 "nudge": "Which answer is honest, and still helps you?"},
            ],
            "hints": [],
            "codex": {"title": "The cloud in one page", "text": md("""
                **Object storage** (S3) keeps files as **objects** in a **bucket**. The name of an object is its **key**. No real folders, no renaming, no changes in the middle: you replace the whole object.

                **Storage and computing are separate.** Files wait cheaply. Computers start for a question and stop again.

                You pay for **keeping**, for **requests**, for what a question **reads**, and for data that **leaves**.

                **Shared responsibility:** they protect the building. You protect your keys and your settings.

                S3, Blob Storage and Cloud Storage are the same idea with three names.
            """)},
            "debrief": [("lena", "That's really all the theory you need to start. Let's build one."),
                        ("sam", "Please hurry. My laptop is hot 🔥")],
        },
        # ------------------------------------------------------------------ 11.2
        {
            "id": "11.2",
            "type": "field",
            "title": "Your own cloud",
            "skill": "Storage",
            "xp": 110,
            "coffee": 3,
            "story": [
                ("system", "Monday, 11:00 · #data-team"),
                ("lena", "Please get the events off Sam's laptop and into a bucket. And make the upload smart: if the connection breaks after 20 files, I don't want to start again from zero."),
                ("sam", "My laptop says thank you 🙏"),
            ],
            "body": md("""
                In this task, you start a cloud storage on your computer, and move ten million events into it.

                **Before you start:** this level works in the folder of the game again, `data-shift`. Open it in VS Code, and open a terminal there. You should see `(.venv)` at the start of the line, and `data-shift>` at the end. Docker Desktop must be running.

                ## Step 1. Describe your cloud

                Create a new folder `cloud`, next to `pipelines`. In it, create a file `compose.yml`:

                ```yaml
                services:
                  lake:
                    image: rustfs/rustfs:1.1.0
                    environment:
                      RUSTFS_ACCESS_KEY: ${LAKE_KEY}
                      RUSTFS_SECRET_KEY: ${LAKE_SECRET}
                      RUSTFS_REGION: eu-central-1
                    ports:
                      - "127.0.0.1:9000:9000"
                      - "127.0.0.1:9001:9001"
                    volumes:
                      - lake-data:/data

                volumes:
                  lake-data:
                ```

                - RustFS has two doors: **9000** is for programs, and **9001** is a website for people.
                - `${LAKE_KEY}` means: take the value from `.env`. So there's no password in this file.
                - `lake-data` is a volume. Your files are still there after a restart.

                Now tell Docker about the new file. Open the old `docker-compose.yml` in the main folder, and add these two lines at the **very top**, above `services:`

                ```yaml
                include:
                  - cloud/compose.yml
                ```

                `include` means: read this other file, too. Big projects do this, so that no file gets too long.

                ## Step 2. Choose the main keys

                Open `.env`, and add these lines at the end. Think of a password of your own for `LAKE_SECRET`, with at least 8 letters or numbers. Don't use one that you use anywhere else.

                ```
                LAKE_URL=http://127.0.0.1:9000
                LAKE_BUCKET=playline-lake
                LAKE_KEY=playline-admin
                LAKE_SECRET=
                ```

                A user name and a password are called **access key** and **secret key** in the cloud. These two are the **root** keys: they can do everything.

                *Why `127.0.0.1` and not `localhost`?* Both mean "this computer". But on Windows, `localhost` first tries another kind of address, and each new connection can wait two seconds for nothing.

                ## Step 3. Start it, and look around

                In the terminal:

                ```
                docker compose up -d lake
                ```

                The first time, Docker downloads about 290 MB. *You should see* `Started` at the end.

                Open **http://127.0.0.1:9001/rustfs/console/** in your browser. Log in with your `LAKE_KEY` as **Account**, and your `LAKE_SECRET` as **Key**.

                *You should see* a page with the title **Buckets**, and it's empty. Amazon's website for S3 looks a lot like this. Click **Create Bucket**, type the name `playline-lake`, and click **Create**.

                ## Step 4. Get the events from Sam's laptop

                Back in the terminal, install the new library. `boto3` is Amazon's official Python library for the cloud, and you find it in many job ads:

                ```
                python -m pip install -r requirements.txt
                ```

                Now make the events. This takes less than a minute:

                ```
                python -m datashift.tools.app_events
                ```

                *You should see* this at the end:

                ```text
                Wrote 29 files to data/app: 137 MB
                ```

                There's one file for each day of February 2027, in `data/app/events/`, and one file with the players, in `data/app/players/`.

                ## Step 5. Send them to the lake

                Create `pipelines/upload_app.py`. One part is missing, and it's yours:

                ```python
                import os
                from pathlib import Path

                import boto3
                from dotenv import load_dotenv

                load_dotenv()
                SOURCE = Path("data/app")
                BUCKET = os.environ["LAKE_BUCKET"]

                lake = boto3.client(
                    "s3",
                    endpoint_url=os.environ["LAKE_URL"],
                    aws_access_key_id=os.environ["LAKE_KEY"],
                    aws_secret_access_key=os.environ["LAKE_SECRET"],
                    region_name="eu-central-1",
                )


                def in_the_lake():
                    \"\"\"What's in the bucket already: the key of each object, and its size in bytes.\"\"\"
                    found = {}
                    for page in lake.get_paginator("list_objects_v2").paginate(Bucket=BUCKET):
                        for thing in page.get("Contents", []):
                            found[thing["Key"]] = thing["Size"]
                    return found


                there = in_the_lake()
                sent = 0
                for file in sorted(SOURCE.rglob("*.parquet")):
                    key = file.relative_to(SOURCE).as_posix()
                    # YOUR PART: if the lake has this key already, with the same size, go on with the next file
                    lake.upload_file(str(file), BUCKET, key)
                    sent += 1

                print(f"Sent {sent} files. The lake had {len(there)} files before.")
                ```

                - `boto3.client("s3", …)` is the connection. Without the line `endpoint_url`, it would go to the real Amazon.
                - `page.get("Contents", [])` is the list of objects on this page. An empty bucket has no `Contents`, so then you get the empty list `[]`, and the loop has nothing to do.
                - `rglob("*.parquet")` finds all files with this ending, also in the folders below. `relative_to(SOURCE)` cuts off the start of the path, so `data/app/events/…` becomes `events/…`. That's the key in the lake.
                - `list_objects_v2` gives you at most 1,000 names at once. The **paginator** asks again until it has them all. Many people forget this, and then the code works in a test and fails with file number 1,001.
                - `as_posix()` writes the path with `/`, also on Windows.

                **Your part** is two lines. `there.get(key)` gives you the size of the object in the lake, or `None` if it isn't there. `file.stat().st_size` is the size of the file on your computer. If they're the same, `continue` jumps to the next file.

                Run it **twice**:

                ```
                python pipelines/upload_app.py
                ```

                *You should see* this the first time:

                ```text
                Sent 29 files. The lake had 0 files before.
                ```

                And this the second time:

                ```text
                Sent 0 files. The lake had 29 files before.
                ```

                If the second run sends 29 files again, your part doesn't work yet. If the connection breaks in the middle, you can now just start the script again.

                Go back to the website and click your bucket. *You should see* `events/` and `players/`. They look like folders, but now you know better.

                Then run the checks.
            """),
            "objectives": [
                "**Steps 1–3:** your lake is running, and it has a bucket `playline-lake`.",
                "**Step 5:** `pipelines/upload_app.py` has sent all 29 files, with the same size and the same keys.",
                "The script skips files that are already there. There are no passwords in the code or in `compose.yml`.",
            ],
            "check": checks.lake_filled,
            "questions": [
                {"id": "size", "q": "Your script compares only the size. When would that go wrong?",
                 "options": ["Never: a file with new content always has another size",
                             "When a file has new content, but by chance exactly the same size",
                             "When a file is bigger than 1 GB, because S3 cuts it into pieces",
                             "When the lake is empty, because there's nothing to compare with"],
                 "answer": 1,
                 "explain": "It's rare with Parquet, but it happens. To be sure, you compare a **checksum**: a short number that's calculated from the whole content. S3 can keep one for each object.",
                 "nudge": "What do two files with the same size have in common, and what not?"},
                {"id": "change", "q": "Next month, Playline moves to the real Amazon S3. What do you change in `upload_app.py`?",
                 "options": ["The library: `boto3` only works with a server on your own computer",
                             "Only the values in `.env`: the address and the keys",
                             "The loop: the real S3 only takes one file at a time",
                             "The names of the files: in the real S3, they can't have a `/` in them"],
                 "answer": 1,
                 "explain": "The address and the keys come from the environment, so the code stays the same. That's why we don't write them into the script.",
                 "nudge": "Which lines have to do with *where* the lake is?"},
            ],
            "hints": [],
            "codex": {"title": "S3 with Python (boto3)", "text": md("""
                ```python
                s3 = boto3.client("s3",
                    endpoint_url=...)  # not for AWS
                s3.upload_file(path, bucket, key)
                s3.get_object(Bucket=b, Key=k)
                s3.list_objects_v2(Bucket=b,
                    Prefix="events/")
                ```

                - A list has at most **1,000** names. Use a **paginator**.
                - Make uploads **safe to repeat**: skip what's there with the same size (or better, the same checksum).
                - The address and the keys belong in the **environment**.
            """)},
            "debrief": [("sam", "My fan is quiet again. I had forgotten what silence sounds like."),
                        ("lena", "And the second run sends nothing. Very good. Now everybody will want a key...")],
        },
        # ------------------------------------------------------------------ 11.3
        {
            "id": "11.3",
            "type": "field",
            "title": "A key for one door",
            "skill": "Storage",
            "xp": 110,
            "coffee": 3,
            "story": [
                ("system", "Tuesday, 10:20 · #data-team"),
                ("priya", "Can I have the key for the lake? I want to look at the events."),
                ("daniel", "Wait. The same bucket has `players/`, with e-mail addresses and birthdays. She doesn't need those. And nobody should be able to delete anything by accident."),
                ("lena", "Right. Never give away the root keys. Make a key for Priya that opens exactly one door."),
            ],
            "body": md("""
                The keys from the last task can read, change and delete everything. If they get into the wrong hands, all data is gone. So people and programs get their own keys, and each key can only do what it needs. You know this idea from Level 8: it's called **least privilege**.

                In the cloud, a small text says what a key can do: a **policy**. RustFS uses the same format as Amazon, so you can use this text there, too.

                ## Step 1. Write the policy

                Open **http://127.0.0.1:9001/rustfs/console/** and log in. Click **Policies** on the left, and then **New Policy**.

                **Policy Name:** `events-reader`

                **Policy:** delete the `{}` that's in the box, and paste this. It has four gaps, and they're yours:

                ```json
                {
                  "Version": "2012-10-17",
                  "Statement": [
                    {
                      "Effect": "Allow",
                      "Action": ["YOUR-ACTION"],
                      "Resource": ["arn:aws:s3:::playline-lake/YOUR-PLACE/*"]
                    },
                    {
                      "Effect": "Allow",
                      "Action": ["YOUR-ACTION"],
                      "Resource": ["arn:aws:s3:::playline-lake"],
                      "Condition": {"StringLike": {"s3:prefix": ["YOUR-PLACE/*"]}}
                    }
                  ]
                }
                ```

                Read it like a sentence: "**Allow** this **action** on this **resource**." What nobody allows is forbidden.

                - The first part is about **objects**: which ones can Priya open?
                - The second part is about the **bucket**: which names can she see in a list? A program needs this list to find the files.
                - `arn:aws:s3:::` is how every S3 address starts in a policy. The `*` means "everything that starts like this".
                - `2012-10-17` isn't today's date. It's the version of this policy language, and it's always the same.

                Choose the actions from this table. Priya wants to read, and she needs the list:

                | Action | Allows you to |
                |---|---|
                | `s3:GetObject` | read an object |
                | `s3:PutObject` | write or replace an object |
                | `s3:DeleteObject` | delete an object |
                | `s3:ListBucket` | see the names in the bucket |
                | `s3:*` | do everything |

                **Your part:** fill in the two actions and the two places. Then click **Save**. *You should see* `events-reader` in the list of policies.

                (There's also a finished policy with the name `readonly`. Don't take it: it opens **all** doors for reading, also the one to the players.)

                ## Step 2. Make the user

                Click **Users** on the left, and then **Add User**:

                - **User Name:** `priya`
                - **Password:** a new one, with at least 8 letters or numbers
                - **Policy:** choose `events-reader`. A tick shows your choice. The list stays open, so just go on

                Click **Submit**. *You should see* `priya` in the list, with `events-reader` next to it.

                Add her keys to your `.env`, so that your scripts can use them:

                ```
                LAKE_READER_KEY=priya
                LAKE_READER_SECRET=
                ```

                ## Step 3. Try the doors

                Never trust a policy that you haven't tried. The important question isn't only "Does it open the right door?", but also "Do the other doors stay closed?"

                Create `pipelines/try_reader.py`:

                ```python
                import os

                import boto3
                from botocore.exceptions import ClientError
                from dotenv import load_dotenv

                load_dotenv()
                BUCKET = os.environ["LAKE_BUCKET"]

                priya = boto3.client(
                    "s3",
                    endpoint_url=os.environ["LAKE_URL"],
                    aws_access_key_id=os.environ["LAKE_READER_KEY"],
                    aws_secret_access_key=os.environ["LAKE_READER_SECRET"],
                    region_name="eu-central-1",
                )


                def attempt(what, action):
                    try:
                        action()
                        print("allowed:", what)
                    except ClientError as error:
                        print("denied: ", what, "->", error.response["Error"]["Code"])


                attempt("list events/", lambda: priya.list_objects_v2(Bucket=BUCKET, Prefix="events/"))
                attempt("list players/", lambda: priya.list_objects_v2(Bucket=BUCKET, Prefix="players/"))
                attempt("read the players", lambda: priya.get_object(Bucket=BUCKET, Key="players/players.parquet"))
                attempt("write to events/", lambda: priya.put_object(Bucket=BUCKET, Key="events/_test.txt", Body=b"hello"))
                ```

                `lambda:` puts an action into a small package, so that `attempt` can start it later, and catch the error. `ClientError` is what `boto3` raises when the lake says no, and `error.response` has the reason. The `b` in `b"hello"` makes bytes out of the text, because files are made of bytes.

                Run it:

                ```
                python pipelines/try_reader.py
                ```

                *You should see* one open door and three closed ones:

                ```text
                allowed: list events/
                denied:  list players/ -> AccessDenied
                denied:  read the players -> AccessDenied
                denied:  write to events/ -> AccessDenied
                ```

                - **Is a wrong door open?** Change your policy with **Edit** on the page **Policies**, save it, and run the script again. It works immediately.
                - **Does every line say `InvalidAccessKeyId`?** Then the lake doesn't know this user. Compare the name in `.env` with the page **Users**. If you made the user after your first try, the lake still remembers the "no" for some minutes. `docker compose restart lake` helps at once.

                Then run the checks. The game tries the doors, too. It changes nothing in your lake.
            """),
            "objectives": [
                "**Steps 1–2:** the user `priya` has her own keys, and the policy `events-reader`. Her keys are in `.env`.",
                "**Step 3:** Priya can list and read `events/`.",
                "She can't read the players, and she can't write or delete anything.",
            ],
            "check": checks.reader_key,
            "questions": [
                {"id": "github", "q": "A colleague put an access key on GitHub by accident, and deleted it one minute later. What do you do first?",
                 "options": ["Nothing: it's deleted",
                             "Make the repository private",
                             "Switch off this key, and make a new one",
                             "Write an email to GitHub, and ask them to delete the commit for ever"],
                 "answer": 2,
                 "explain": "Programs search GitHub for keys all day, and find them within minutes. The key is also still in Git's history. So it's burned: switch it off first, and then clean up. Changing keys is called **rotating** them.",
                 "nudge": "Does deleting the line help, if somebody has already copied it?"},
                {"id": "wide", "q": "Somebody writes `\"Action\": [\"s3:*\"]` \"so that it just works\". What's the problem?",
                 "options": ["It's slower",
                             "It works, but now this key can delete everything, too",
                             "S3 doesn't know the star",
                             "It costs more, because you pay for every action that's allowed"],
                 "answer": 1,
                 "explain": "A policy that's too wide causes no error, so nobody notices. You only see it when something goes wrong. That's why you also try the doors that should stay closed.",
                 "nudge": "What does the star stand for?"},
            ],
            "hints": [],
            "codex": {"title": "Policies: who may do what", "text": md("""
                A **policy** allows **actions** on **resources**. What nobody allows is forbidden.

                ```json
                {"Effect": "Allow",
                 "Action": ["s3:GetObject"],
                 "Resource": ["arn:aws:s3:::lake/a/*"]}
                ```

                - **Least privilege:** each person and each program gets its own key, for exactly what it needs.
                - `GetObject` is for objects, `ListBucket` is for the bucket.
                - Try the doors that should be **closed**, too.
                - A key that was public for one minute is burned: **rotate** it.

                On AWS, programs often get a **role** instead of a key: rights that last for an hour, with nothing to steal from a file.
            """)},
            "debrief": [("priya", "I tried to open `players/`, just to be sure. *Access Denied.* I feel a bit offended, but also safe 😄"),
                        ("daniel", "I've never been so happy about an error message.")],
        },
        # ------------------------------------------------------------------ 11.4
        {
            "id": "11.4",
            "type": "field",
            "title": "Read less, pay less",
            "skill": "Storage",
            "xp": 90,
            "coffee": 3,
            "story": [
                ("system", "Wednesday, 09:45 · #data-team"),
                ("maya", "I've read that companies pay for every question that they ask in the cloud. For every terabyte! Should I be worried?"),
                ("lena", "Only if we ask badly. Show her, please: the same answer can cost a lot, or almost nothing."),
            ],
            "body": md("""
                In this task, you ask the files in your lake with SQL, and measure how much each question reads. You use Priya's keys, because reading is all you need.

                ## Step 1. A script that measures

                DuckDB can read directly from S3. You don't have to download the files first. Create `pipelines/ask_the_lake.py`:

                ```python
                import os
                import re

                import duckdb
                from dotenv import load_dotenv

                load_dotenv()
                EVENTS = f"read_parquet('s3://{os.environ['LAKE_BUCKET']}/events/*/*.parquet', hive_partitioning = true)"


                def connect():
                    con = duckdb.connect()
                    con.execute("INSTALL httpfs")
                    con.execute("LOAD httpfs")
                    con.execute(f\"\"\"
                        CREATE SECRET lake (
                            TYPE s3,
                            KEY_ID '{os.environ['LAKE_READER_KEY']}',
                            SECRET '{os.environ['LAKE_READER_SECRET']}',
                            ENDPOINT '{os.environ['LAKE_URL'].removeprefix('http://')}',
                            REGION 'eu-central-1',
                            URL_STYLE 'path',
                            USE_SSL false
                        )
                    \"\"\")
                    return con


                def ask(title, query):
                    print(title)
                    print("   answer:", connect().execute(query).fetchone())
                    plan = connect().execute("EXPLAIN ANALYZE " + query).fetchone()[1]
                    size = re.search(r"in: ([\\d.]+ \\w+)", plan).group(1)
                    requests = re.search(r"#GET: (\\d+)", plan).group(1)
                    print("   read:  ", size, "with", requests, "requests")


                ask("1. All columns, all days", f\"\"\"
                    SELECT count(*), max(event_id), max(event_time), max(player_id),
                           max(event_type), max(amount), max(device), max(page)
                    FROM {EVENTS}
                \"\"\")

                ask("2. Two columns, all days", f\"\"\"
                    SELECT count(*) AS bets, sum(amount) AS staked
                    FROM {EVENTS}
                    WHERE event_type = 'bet'
                \"\"\")

                ask("3. Two columns, one day", f\"\"\"
                    YOUR QUERY
                \"\"\")
                ```

                - `httpfs` is the part of DuckDB that reads over the network. The first time, it downloads 17 MB.
                - `CREATE SECRET` tells DuckDB where the lake is, and which keys it should use. DuckDB forgets it when the script ends.
                - `EXPLAIN ANALYZE` runs a query and tells you what it did. We take two numbers from it: how much came in over the network, and with how many requests (`#GET`).
                - `re.search` looks for a pattern in this long text. `\\d+` stands for one or more digits, and `group(1)` is the part that the brackets in the pattern have found.
                - `max(…)` around each column in question 1 has only one reason: DuckDB must really read all of them.
                - Each question gets a new connection. Otherwise DuckDB would remember parts of the last answer, and the comparison wouldn't be fair.

                ## Step 2. Your question

                **Your part:** write query 3. It's the same question as number 2, but only for **14 February 2027**. The name of the folder has become a column: `day`.

                ```
                python pipelines/ask_the_lake.py
                ```

                *You should see* something like this. Your answers for 1 and 2 must be the same. What it read can be a bit different:

                ```text
                1. All columns, all days
                   answer: (10000000, …)
                   read:   127.6 MiB with 113 requests
                2. Two columns, all days
                   answer: (2099235, …)
                   read:   10.8 MiB with 197 requests
                3. Two columns, one day
                   answer: (…)
                   read:   425.6 KiB with 9 requests
                ```

                ## Step 3. Understand the difference

                All three questions look at the same ten million events. But the last one reads about 300 times less than the first one. Two things help here:

                1. **Columns:** in a Parquet file, each column has its own place. DuckDB takes only the ones that you name. With `SELECT *`, it takes them all.
                2. **Partitions:** the day is in the key of the file. So DuckDB opens one file, and doesn't touch the other 27.

                With Athena or BigQuery, this isn't only faster. You pay for what a question reads, so it's also 300 times cheaper.

                Use your numbers for the questions below, and run the checks.
            """),
            "objectives": [
                "`pipelines/ask_the_lake.py` reads from the lake with **Priya's** keys, not with the root keys.",
                "Your third question reads only one day.",
            ],
            "check": checks.cheap_question,
            "questions": [
                {"id": "valentine", "kind": "number", "q": "How many **bets** did players place in the app on 14 February 2027?",
                 "unit": "bets", "answer_fn": checks.valentine_bets,
                 "explain": "And to find out, you read less than half a megabyte.",
                 "nudge": "It's the first number in the answer to your third question. Did you filter `event_type = 'bet'` and the day?"},
                {"id": "bill", "kind": "number", "q": "A dashboard reads a whole table of **2 terabytes** every time it opens. It opens 100 times a day. Athena takes $5 per terabyte. What does this dashboard cost **per day**?",
                 "unit": "dollars", "answer": 1000, "tolerance": 0.001,
                 "explain": "2 TB × $5 × 100 = $1,000 every day. If it read one day out of 400, and a quarter of the columns, it would cost about 60 cents.",
                 "nudge": "First calculate one opening, then 100."},
                {"id": "limit", "q": "\"I only want to look at the table, so I write `SELECT * FROM events LIMIT 10`. That's free, right?\" What do you say?",
                 "options": ["\"Yes, ten rows are almost nothing, and the first terabyte of every month is free anyway\"",
                             "\"Be careful: some systems read all columns of the whole table before they show you ten rows\"",
                             "\"No, `LIMIT` makes it more expensive, because the system has to sort the table first\"",
                             "\"Yes, but only if somebody else has read the same table a short time before you\""],
                 "answer": 1,
                 "explain": "In BigQuery, `LIMIT` normally doesn't make a question cheaper: you pay for all columns that you name. For a quick look, use the free preview, or filter one partition.",
                 "nudge": "Which two things made your question cheap? Is `LIMIT` one of them?"},
            ],
            "hints": [],
            "codex": {"title": "Read less, pay less", "text": md("""
                Cloud SQL (Athena, BigQuery) costs money for what a question **reads**, not for what it shows.

                1. Name the **columns** that you need. No `SELECT *`.
                2. Filter on the **partition** (the day in the path).
                3. Dashboards should read a small, finished table (a **mart**).

                `EXPLAIN ANALYZE` shows what a query really read.

                ```sql
                SELECT count(*), sum(amount)
                FROM read_parquet(
                  's3://lake/events/*/*.parquet',
                  hive_partitioning = true)
                WHERE day = '2027-02-14'
                ```
            """)},
            "debrief": [("maya", "300 times cheaper, for the same answer? I'm printing this and putting it next to the coffee machine."),
                        ("sam", "Please don't look at my old queries.")],
        },
        # ------------------------------------------------------------------ 11.T
        TERRAFORM_TASK,
        # ------------------------------------------------------------------ 11.5
        {
            "id": "11.5",
            "type": "field",
            "title": "Many workers, one job",
            "skill": "Python",
            "xp": 130,
            "coffee": 4,
            "story": [
                ("system", "Thursday, 09:30 · #data-team"),
                ("priya", "Every morning I need the numbers of each day: players, bets, money. DuckDB does it, but what happens next year? Sam says that 20 times more people will use the app."),
                ("lena", "Then one computer isn't enough. That's what **Spark** is for. You write the job once, and it runs on one computer or on a hundred."),
            ],
            "body": md("""
                **Apache Spark** is in a large part of all job ads for data engineers. In this task, you run your first real Spark job.

                ## How Spark works

                Imagine that you have to count the coins in 28 bags. Alone, it takes all day. With four friends, each one takes a bag, counts it, writes the result on a piece of paper, and takes the next bag. At the end, you add up the papers.

                - The **driver** is you: it makes the plan and gives out the work.
                - The **executors** are your friends: they do the work.
                - A **partition** is a bag: a part of the data.
                - A **task** is "count this bag": one partition, one worker.

                Counting is easy, because each friend can work alone. It's harder if you want to know how many coins there are *of each year*. Then the friends first have to exchange coins, so that all coins from 2019 are on one table. This exchange is called a **shuffle**. It goes over the network, and it's the slowest part of almost every Spark job.

                On your computer, Spark runs in one container with four workers. It isn't faster than DuckDB there. With ten million rows, DuckDB would even win. But the same job, without any changes, also runs on a hundred computers with ten **billion** rows.

                ## Step 1. Add Spark to your cloud

                Open `cloud/compose.yml`, and paste this between the `lake` part and the last two lines. `spark:` must start exactly below `lake:`.

                ```yaml
                  spark:
                    image: apache/spark:4.3.0
                    profiles: [jobs]
                    user: root
                    entrypoint: /opt/spark/bin/spark-submit --properties-file /cloud/spark.conf
                    working_dir: /cloud/jobs
                    environment:
                      AWS_ACCESS_KEY_ID: ${LAKE_KEY}
                      AWS_SECRET_ACCESS_KEY: ${LAKE_SECRET}
                    volumes:
                      - .:/cloud
                      - spark-parts:/tmp/ivy

                  spark-history:
                    image: apache/spark:4.3.0
                    profiles: [jobs]
                    user: root
                    command: /opt/spark/bin/spark-class org.apache.spark.deploy.history.HistoryServer
                    environment:
                      SPARK_HISTORY_OPTS: -Dspark.history.fs.logDirectory=/cloud/logs
                    ports:
                      - "127.0.0.1:18080:18080"
                    volumes:
                      - .:/cloud:ro
                ```

                And add one more volume at the end of the file:

                ```yaml
                  spark-parts:
                ```

                - `spark` starts for one job, and stops again when the job is done. `spark-history` is a website that shows you what each job did.
                - `profiles: [jobs]` means: don't start this with a normal `docker compose up`, only when somebody asks for it.
                - `.:/cloud` puts your folder `cloud` into the container.
                - Spark knows the names `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`. Almost every cloud tool looks for them.

                ## Step 2. The settings

                Create two folders in `cloud`: `jobs`, for your programs, and `logs`, for what Spark writes about them. Then create `cloud/spark.conf`:

                ```text
                spark.master                           local[4]
                spark.driver.memory                    2g
                spark.log.level                        ERROR
                spark.sql.session.timeZone             UTC
                spark.sql.adaptive.advisoryPartitionSizeInBytes  4m
                spark.eventLog.enabled                 true
                spark.eventLog.dir                     file:///cloud/logs
                spark.eventLog.compress                false
                spark.eventLog.rolling.enabled         false
                spark.jars.ivy                         /tmp/ivy
                spark.jars.packages                    org.apache.hadoop:hadoop-aws:3.5.0,software.amazon.awssdk:s3-transfer-manager:2.35.4,software.amazon.awssdk:sts:2.35.4,software.amazon.awssdk:apache-client:2.35.4
                spark.jars.excludes                    software.amazon.awssdk:bundle
                spark.hadoop.fs.s3a.endpoint           http://lake:9000
                spark.hadoop.fs.s3a.endpoint.region    eu-central-1
                spark.hadoop.fs.s3a.path.style.access  true
                ```

                You don't have to learn this by heart. In a company, somebody has usually done it already. But these lines are interesting:

                - `local[4]`: no real cluster, but four workers on this computer. In a company, the address of the cluster is here.
                - `spark.jars.packages`: Spark can't talk to S3 by itself. These are the parts that it needs, and it downloads them on the first run (about 20 MB).
                - `http://lake:9000`: inside Docker, your lake isn't at `127.0.0.1`. Its address is the name of the service.
                - `spark.eventLog`: Spark keeps a diary of each job. The website and the game's checks read it.

                ## Step 3. Your first job

                Create `cloud/jobs/daily_activity.py`. One part is missing:

                ```python
                from pyspark.sql import SparkSession
                from pyspark.sql import functions as F

                LAKE = "s3a://playline-lake"

                spark = SparkSession.builder.appName("daily_activity").getOrCreate()

                events = spark.read.parquet(f"{LAKE}/events/")
                is_bet = F.col("event_type") == "bet"

                daily = (
                    events
                    .groupBy("day")
                    .agg(
                        F.count("*").alias("events"),
                        F.count(F.when(is_bet, 1)).alias("bets"),
                        # YOUR PART: "staked" and "players"
                    )
                    .orderBy("day")
                )

                daily.write.mode("overwrite").parquet(f"{LAKE}/marts/daily_activity/")

                spark.read.parquet(f"{LAKE}/marts/daily_activity/").orderBy("day").show(5)
                spark.stop()
                ```

                A **DataFrame** like `events` is a table. `groupBy` and `agg` do the same as `GROUP BY` in SQL, and `F` has the functions. `F.when(is_bet, 1)` means `CASE WHEN … THEN 1 END`.

                - `getOrCreate` starts Spark, or takes the one that's running already.
                - `F.col("event_type")` is a column, and `.alias("events")` gives the result a name, like `AS` in SQL.
                - `.mode("overwrite")` replaces the result of the last run. Without it, the second run stops, because the folder is there already. With `"append"`, everything would be in there twice.

                **Your part:** two more columns, one line each:

                - `staked`: the sum of `amount`, but only for bets. Deposits have an amount, too, and they don't belong here.
                - `players`: how many **different** players were there? The function is `F.countDistinct`. Visitors who aren't logged in have the `player_id` 0, and they aren't players.

                Run it. In the terminal:

                ```
                docker compose run --rm spark daily_activity.py
                ```

                `run` starts the container for one job, and `--rm` removes it afterwards. The first time, Docker downloads Spark (about 810 MB). After that, a run takes about 20 seconds.

                *You should see* more than a hundred lines about the parts that Spark loads. You don't have to read them. At the end, there's your table:

                ```text
                +----------+------+-----+----------+-------+
                |       day|events| bets|    staked|players|
                +----------+------+-----+----------+-------+
                |2027-02-01|352911|73413|1874409.46|  10157|
                ```

                Your first row should have the same numbers. (Only a newer version of DuckDB may have made slightly different events. The checks compare with yours.)

                **Did something go wrong?** Spark's errors are very long, and most of their lines are about Spark itself. Look for the word `Traceback`: below it stands the line of your own file, and the last line of this part says what went wrong. Or copy everything, and [paste it here](#error).

                ## Step 4. Read Spark's diary

                Start the website:

                ```
                docker compose up -d spark-history
                ```

                Open **http://127.0.0.1:18080**. *You should see* your job, `daily_activity`. (Is the list empty? Wait ten seconds, and load the page again.) Click the **App ID**, and then **Stages** at the top.

                A **stage** is a piece of work that the workers can do without an exchange. Between two stages, there's a shuffle: look at the columns **Shuffle Read** and **Shuffle Write**.

                One thing may surprise you: Spark didn't do anything when Python reached the line with `groupBy`. It only wrote down the plan. This is called **lazy**: the work starts when somebody needs a result, here at `write`. Until then, Spark can look at the whole plan and make it better. For example, it saw that you need only four columns, and it never read the others.

                Then run the checks.
            """),
            "objectives": [
                "**Steps 1–2:** Spark runs in Docker, and finds your lake.",
                "**Step 3:** `marts/daily_activity/` in the lake has one row per day, with the right `events`, `bets`, `staked` and `players`.",
                "**Step 4:** Spark's diary of the job is in `cloud/logs`.",
            ],
            "check": checks.first_job,
            "questions": [
                {"id": "lazy", "q": "A colleague's job has ten lines with `filter`, `join` and `groupBy`, but no `write` and no `show`. It's done after two seconds. Why so fast?",
                 "options": ["Spark is just fast: it cuts the work into pieces for all of the workers",
                             "It never did the work, because nobody asked for a result",
                             "The data was still in the memory",
                             "The tables were empty, and Spark doesn't say anything about that"],
                 "answer": 1,
                 "explain": "Spark is lazy. Lines like `filter` only add to the plan (**transformations**). The work starts with `write`, `show`, `count` or `collect` (**actions**).",
                 "nudge": "When does Spark really start to work?"},
                {"id": "shuffle", "q": "Which of these needs a **shuffle**?",
                 "kind": "multi",
                 "options": ["Keep only the events from Malta", "Count the bets of each player", "Change the euros to cents", "Sort all events by time"],
                 "answer": [1, 3],
                 "explain": "To count per player, all lines of one player must come to one worker. To sort, the workers have to agree who takes which part. The other two can be done line by line, by everybody alone.",
                 "nudge": "Which jobs can each friend do alone with their own bag of coins?"},
                {"id": "collect", "q": "Your job has `rows = events.collect()`, and it dies with *out of memory*. What does `collect` do?",
                 "options": ["It keeps all tables of the job in the memory, so that the next step is faster",
                             "It sends all rows from all workers to the driver, so to one computer",
                             "It writes the rows into the lake, and reads all of them again after that",
                             "It sorts the rows on every worker, and that needs a lot of memory"],
                 "answer": 1,
                 "explain": "Then you've got a hundred computers, and one of them has to hold everything. Let the workers write the result, and only collect small tables.",
                 "nudge": "The driver is one single computer."},
            ],
            "hints": [],
            "codex": {"title": "Spark in one page", "text": md("""
                The **driver** plans, the **executors** work. Data is cut into **partitions**, and one **task** works on one of them.

                ```python
                (spark.read.parquet(path)
                  .where("event_type = 'bet'")
                  .groupBy("day")
                  .agg(F.sum("amount"))
                  .write.mode("overwrite")
                  .parquet(out))
                ```

                - **Lazy:** nothing happens until an **action** (`write`, `show`, `count`).
                - **Shuffle:** the workers exchange data, for `groupBy`, `join` and sorting. It's the expensive part.
                - `collect()` brings everything to **one** computer. Only for small results.

                For a few gigabytes, DuckDB is simpler and often faster. Use Spark when one computer isn't enough.
            """)},
            "debrief": [("priya", "Fresh numbers every morning, and next year it still works? 😍"),
                        ("lena", "Ten million rows today, ten billion tomorrow. The same file. That's the point.")],
        },
        # ------------------------------------------------------------------ 11.6
        {
            "id": "11.6",
            "type": "field",
            "title": "One worker does everything",
            "skill": "SQL",
            "xp": 130,
            "coffee": 4,
            "story": [
                ("system", "Friday, 10:10 · #responsible-gaming"),
                ("daniel", "We have to protect players who can't stop. So I need every visit: when it started, when it ended, and if it was longer than the player's own limit."),
                ("sam", "I've got a Spark job for that! It runs. But one worker is always much slower than the others, and nobody knows why 🤷"),
                ("daniel", "And it says that somebody played for **671 hours** without a break. Who is player 0?!"),
            ],
            "body": md("""
                A visit has no beginning and no end in our data. There are only single events. So we need a rule: **when a player does nothing for 30 minutes, the visit is over.** The next event starts a new one. This is called **sessionization**, and it's a popular question in interviews.

                ## Step 1. Run Sam's job

                Spark also understands SQL. Create `cloud/jobs/play_sessions.py`, and paste Sam's job:

                ```python
                from pyspark.sql import SparkSession

                LAKE = "s3a://playline-lake"

                spark = SparkSession.builder.appName("play_sessions").getOrCreate()

                spark.read.parquet(f"{LAKE}/events/").createOrReplaceTempView("events")
                spark.read.parquet(f"{LAKE}/players/").createOrReplaceTempView("players")

                sessions = spark.sql(\"\"\"
                    WITH steps AS (
                        SELECT player_id, event_time,
                               lag(event_time) OVER (PARTITION BY player_id ORDER BY event_time) AS before
                        FROM events
                    ),
                    numbered AS (
                        SELECT player_id, event_time,
                               count(CASE WHEN before IS NULL OR event_time > before + INTERVAL 30 MINUTES THEN 1 END)
                                   OVER (PARTITION BY player_id ORDER BY event_time) AS visit
                        FROM steps
                    ),
                    visits AS (
                        SELECT player_id, visit, min(event_time) AS started_at, max(event_time) AS ended_at, count(*) AS events
                        FROM numbered
                        GROUP BY player_id, visit
                    )
                    SELECT v.player_id, p.country, v.started_at, v.ended_at, v.events,
                           timestampdiff(MINUTE, v.started_at, v.ended_at) AS minutes,
                           p.break_after_minutes
                    FROM visits v
                    LEFT JOIN players p ON p.player_id = v.player_id
                \"\"\")

                sessions.write.mode("overwrite").parquet(f"{LAKE}/marts/play_sessions/")

                spark.read.parquet(f"{LAKE}/marts/play_sessions/").orderBy("minutes", ascending=False).show(5)
                spark.stop()
                ```

                `createOrReplaceTempView` gives a DataFrame a name, so that you can use it in SQL. You know the rest from task 4.F:

                - **steps:** `lag` gets the time of the event before, for each player.
                - **numbered:** a pause of more than 30 minutes counts as 1. The running count gives each visit a number.
                - **visits:** one row per visit, with its first and last event.

                At the end, `timestampdiff(MINUTE, …)` counts the full minutes between two moments.

                ```
                docker compose run --rm spark play_sessions.py
                ```

                *You should see* a strange winner at the top:

                ```text
                |        0|   NULL|2027-02-01 00:00:32|2027-02-28 23:48:50|4006440|  40308|               NULL|
                ```

                One visit with four million events, and 40,308 minutes long. That's all the people who aren't logged in. In our data, they have the same `player_id`: 0.

                ## Step 2. Find the slow worker

                Open **http://127.0.0.1:18080**, click the **App ID** of `play_sessions` (the newest one is at the top), and then **Stages**. The names of the stages look strange, but you don't need them. Click the description of the stage with the longest **Duration**. Look at the table **Summary Metrics**, and at the row **Shuffle Read Size / Records**:

                | Column | Meaning |
                |---|---|
                | Median | what a normal task got |
                | Max | what the biggest task got |

                *You should see* that a normal task got about 470,000 records, and the biggest one more than 4 million.

                Do you remember the shuffle? All lines of one player go to **one** worker. That's no problem for a player with 50 events. But "player 0" has four million. So one worker has a mountain on the table, and the others are done and wait. This is called **skew**, and it's one of the most common reasons for a slow Spark job.

                More computers don't help here: the mountain can't be shared.

                ## Step 3. Repair it

                **Your part:** change the job in two places.

                1. Visits only make sense for real players. So the visitors without a login must go. **Where** do you do this, so that they never go through the shuffle?
                2. Daniel wants one more column at the end: `too_long`. It's true if the visit was longer than the player's `break_after_minutes`.

                Run the job again. *You should see* a normal winner now, with a visit of about three and a half hours, and `too_long` in the last column.

                Look at the newest run on the website, too. The biggest task should have about as many records as the others.

                ## Step 4. The small table

                One more thing about this job. It joins the visits with the players. Normally, a join needs a shuffle on both sides. But the table with the players is small. So Spark sends a full copy of it to every worker, and nobody has to exchange anything. This is a **broadcast join**.

                You can see it on the website: click **SQL / DataFrame** at the top, and then the description of the query with the longest **Duration**. *You should see* a box with the name **BroadcastHashJoin**.

                Then run the checks.
            """),
            "objectives": [
                "**Step 3:** `marts/play_sessions/` in the lake has one row for each visit of a real player, with the right `minutes`.",
                "The new column `too_long` compares each visit with the player's own limit.",
                "In your newest run, no worker has a mountain on the table.",
            ],
            "check": checks.sessions_fixed,
            "questions": [
                {"id": "moved", "q": "Somebody writes the filter `player_id > 0` at the very end of the SQL, after all steps. Spark is just as fast. Why?",
                 "options": ["By chance: with a bigger table, it would be a lot slower",
                             "Spark makes a plan first, and moves the filter to the front",
                             "The filter does nothing, because every `player_id` is bigger than 0",
                             "Every worker has its own filter, so it doesn't matter where it stands"],
                 "answer": 1,
                 "explain": "This is called **predicate pushdown**, and it's possible because Spark is lazy: it sees the whole plan first. It can't do it with every filter. So write it early anyway, also for the people who read your code.",
                 "nudge": "Think about the word *lazy* from the last task."},
                {"id": "aqe", "q": "Your job has skew, and your boss wants to rent 50 more computers. What do you say?",
                 "options": ["\"Good idea: with 50 more computers, each of them has less to do, so the job is a lot faster\"",
                             "\"That doesn't help: one worker gets all the lines of one key. Let me look at this key first\"",
                             "\"Better one computer with a lot of memory: skew only happens when there are many workers\"",
                             "\"Good idea, but we need more partitions as well, or else the new computers have nothing to do\""],
                 "answer": 1,
                 "explain": "First ask: do we need these lines at all? Often it's an empty value, a 0 or a test account. If you do need them, you can cut the big key into pieces (**salting**). For joins, new versions of Spark do this by themselves.",
                 "nudge": "How many workers can take the mountain of one single player?"},
                {"id": "broadcast", "q": "When is a **broadcast join** a good idea?",
                 "options": ["When both tables are huge, because then every worker has something to do",
                             "When one table is small enough for the memory of each worker",
                             "Always, because then there's no shuffle at all",
                             "When the tables have no column in common"],
                 "answer": 1,
                 "explain": "Each worker gets a full copy of the small table. With two huge tables, that would fill up the memory of every worker.",
                 "nudge": "What does each worker have to keep in its memory?"},
            ],
            "hints": [],
            "codex": {"title": "Skew and joins in Spark", "text": md("""
                **Skew:** one key has most of the lines, so one worker does most of the work. Compare **Max** and **Median** in the Spark UI.

                1. Do you need this key? Often it's NULL, 0 or a test. **Filter early.**
                2. If you need it, cut it into pieces (**salting**).
                3. More computers don't help.

                **Broadcast join:** a small table goes to every worker as a copy. No shuffle.

                ```python
                big.join(F.broadcast(small), "id")
                ```

                **Sessions:** `lag` finds the pause, and a running count gives each visit a number.
            """)},
            "debrief": [("daniel", "No more player 0. And now I have a list of people who I should really talk to. Thank you. This matters."),
                        ("sam", "It was a zero. All these weeks, it was a zero 🤦")],
        },
        # ------------------------------------------------------------------ 11.B
        {
            "id": "11.B",
            "type": "boss",
            "title": "Incident: the bill",
            "skill": "Storage",
            "xp": 300,
            "coffee": 6,
            "story": [
                ("system", "Monday, 08:05 · #incidents"),
                ("maya", "The first cloud bill is here. Priya's little live page costs **96 times** more than we planned. NINETY-SIX! What is it doing?!"),
                ("priya", "It only shows today's bets! It asks the lake every ten seconds, that's all 😰"),
                ("sam", "The live events come from my new collector. It works very well. It saves a file every 15 minutes..."),
                ("lena", "Every 15 minutes. Oh no. Can you take this one, please?"),
            ],
            "body": md("""
                The data is small, and the page is simple. But something about it is very expensive.

                **The plan**

                1. **Measure, then repair:** find out what's wrong with the live events, and make a better copy of them.
                2. **It happens again:** new files arrive every day, and some events come late.
                3. **The interview:** Maya brings the bill, and asks questions.

                **Team trust: 3 points.** If your numbers are wrong in step 2, or if you give a wrong answer in the interview, it costs one point.
            """),
            "phases": [
                {"title": "Measure, then repair",
                 "text": md("""
                    First let Sam's collector send its files to your lake. It takes about ten seconds:

                    ```
                    python -m datashift.tools.app_events --live
                    ```

                    *You should see* how many files it sent, and how big they are. Read this line slowly. It's the whole incident.

                    Now you can do the calculation. To answer **one** question about these two weeks, a program has to open every file, and each one is at least one request:

                    | | Now | One file per day |
                    |---|---|---|
                    | Files for 14 days | 1,344 | 14 |
                    | Requests per month, one question every ten seconds | 348 million | 3.6 million |
                    | Price per month | about $140 | about $1.45 |

                    And it gets worse every day, because there are 96 new files. This is the **small files problem**. It's also slow: opening a file takes longer than reading its 15 kilobytes.

                    The solution is **compaction**: a job that reads the many small files, and writes a few big ones. Create `cloud/jobs/compact_live.py`:

                    ```python
                    from pyspark.sql import SparkSession

                    LAKE = "s3a://playline-lake"

                    spark = SparkSession.builder.appName("compact_live").getOrCreate()

                    live = spark.read.parquet(f"{LAKE}/events_live/")

                    # YOUR PART

                    spark.stop()
                    ```

                    **Your part:** write the events to `events_compact/`, so that these three things are true:

                    - There's a folder for each day, and **one file** in it. `.partitionBy("day")` after `.write` makes the folders. But each worker writes its own file into each folder. So first bring all lines of one day to one worker, with `.repartition("day")`.
                    - Each event is there **exactly once**. Sam's collector promises "at least once": when it isn't sure if a file arrived, it sends some events again. `event_id` tells you which event it is, and `.dropDuplicates([…])` keeps one of each.
                    - Nothing else gets lost or changed. The old files in `events_live/` stay as they are.

                    ```
                    docker compose run --rm spark compact_live.py
                    ```

                    Look at `events_compact/` on the website of your lake. Then run the checks.
                 """),
                 "check": checks.compacted, "costs_heart": False},
                {"title": "It happens again",
                 "text": md("""
                    On Tuesday, some phones come back from a weekend in the mountains. Their events from 5 March arrive now:

                    ```
                    python -m datashift.tools.app_events --late
                    ```

                    *You should see* that there's one more file in the folder of 5 March. Some of its events are new, and some had arrived before.

                    So a compaction isn't something that you do once. It must run every day, and it must be safe to repeat.

                    **Your part:**

                    1. Make sure that your job can run **again**, and brings the late events into `events_compact/`. If it stops because the folder is there already, or if it adds everything a second time, change how it writes.
                    2. Run it twice. The result must be the same.
                    3. Repair Priya's page. Create `pipelines/live_bets.py`: it asks the lake for the bets of **one day**, 5 March 2027, and prints one row: how many bets, and how much money. It should read the **compact** files, only this day, and only the columns that it needs. Take your `ask_the_lake.py` as an example.

                    Priya's keys can only open `events/`. Use the root keys for this script? No: go to **Policies** on the website of your lake, and let `events-reader` also read `events_compact/`. A policy can have several places in its lists: `["…/events/*", "…/events_compact/*"]`. And her other doors stay closed.

                    ```
                    python pipelines/live_bets.py
                    ```

                    Then run the checks. The game compares every day, tries Priya's doors again, and runs your script.
                 """),
                 "check": checks.stays_compact, "costs_heart": True},
                {"title": "The interview", "quiz": True,
                 "text": "It's 16:00. The page costs less than two dollars a month now. Maya puts the old bill on your table. \"I don't want to be angry. I want to understand it. So explain it to me.\""},
            ],
            "quiz": [
                {"id": "b1", "q": "\"It was the same data all the time. Why did it cost 96 times more?\"",
                 "options": ["\"The cloud is just expensive, and the prices go up every year. We can't do anything about that.\"",
                             "\"It was in thousands of tiny files, and we pay for each one that we open. Now it's one file per day.\"",
                             "\"Sam's collector was broken, so it saved everything 96 times. Sam has repaired it in the meantime.\"",
                             "\"The page had 96 times more visitors than before. When fewer people look at it, it gets cheaper again.\""],
                 "answer": 1,
                 "explain": "A clear reason, without blaming anybody: the collector did what it should. The files just had the wrong size for reading.",
                 "nudge": "What did we pay for: how much we read, or how often?"},
                {"id": "b2", "q": "\"Why doesn't Sam's collector simply wait, and write one file per day?\"",
                 "options": ["\"Then we'd see today's bets tomorrow. So we write small files quickly, and put them together later.\"",
                             "\"Good idea. Then we don't need the other job any more, and everything gets simpler.\"",
                             "\"The collector can't keep the bets of a whole day, because no computer has that much memory.\"",
                             "\"S3 doesn't allow it: a file that's older than an hour can't be written any more.\""],
                 "answer": 0,
                 "explain": "It's a **trade-off**: fresh data wants small files, and cheap reading wants big ones. With compaction you get both. A usual size for a big file is between 128 MB and 1 GB.",
                 "nudge": "What would Priya's live page show at noon?"},
                {"id": "b3", "q": "\"How do you make sure that no bill surprises me again?\"",
                 "options": ["\"I'll look at the bill at the end of each month, and tell you if something is strange. That takes me only a minute.\"",
                             "\"I'll switch the cloud off at night and at the weekend, because nobody needs it then. That saves more than half.\"",
                             "\"We set a budget with an alert, so we hear about it after a day. And labels show us who causes which costs.\"",
                             "\"That can't happen again: we know the reason now, and the files are put together every night.\""],
                 "answer": 2,
                 "explain": "All three big providers have **budget alerts** and labels (**tags**). It's the first thing to switch on in a new account, also in your own private one.",
                 "nudge": "Which answer finds the problem early, without a person who has to remember it?"},
            ],
            "hints": [],
            "codex": {"title": "Small files and compaction", "text": md("""
                Thousands of tiny files are slow and expensive: you pay for each **request**, and opening takes longer than reading.

                ```python
                (spark.read.parquet(live)
                  .dropDuplicates(["event_id"])
                  .repartition("day")
                  .write.mode("overwrite")
                  .partitionBy("day")
                  .parquet(compact))
                ```

                - Good files have **128 MB to 1 GB**.
                - "**At least once**" means duplicates. Remove them with the ID.
                - Late events come. The job must be **safe to repeat**.
                - Never overwrite the folder that you're reading from.

                **Delta Lake** and **Iceberg** are table formats for lakes. They have compaction built in.

                In a new cloud account, first switch on a **budget alert**.
            """)},
            "debrief": [
                ("maya", "From 140 dollars to less than two. And I understood every word. Can you please explain my phone bill next?"),
                ("priya", "My page is faster, too! I thought it was my internet 😅"),
                ("sam", "At least once. One file per day. I'll put that on a T-shirt."),
                ("lena", "Look at what you've got now: a lake, keys that open one door, and jobs that run on one computer or on a hundred. If a job ad says \"AWS\" and \"Spark\", don't close the page anymore. **You can talk about both, and you've done it.** ☁️"),
                ("lena", "One honest tip: in an interview, say that you worked with S3-compatible storage and Spark on your own computer. Then tell them about the zero, and about the 96. A true story is worth more than a big name."),
                ("sam", "By the way, Maya has a new idea: bets while the match is on. She says it's *a small change*."),
            ],
            "reward_title": "Cloud Walker",
        },
    ],
}
