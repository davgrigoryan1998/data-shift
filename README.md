# Data Shift

Learn data engineering by playing a game about your first data job.

You join **Playline**, a young online sportsbook and casino, as a data intern. Your colleagues send you real tasks: set up a database, generate realistic data, fix a broken revenue report, solve an incident. Each level is a new stage of the company, and your job title grows from *Data Intern* to *Head of Data*.

The game gives you the tasks and checks your work. **You do the work in real tools on your own computer**: VS Code, the terminal, Docker, Postgres, DBeaver, DuckDB, dbt, Airflow, pytest, GitHub Actions, Spark and Kafka. When you press **Run checks**, the game looks at your real files and your real database.

**No Docker on your computer?** Docker on Windows needs WSL 2, which doesn't install everywhere. Install PostgreSQL for Windows instead (task 0.2 explains how). Every task until Level 6 works with it. (Levels 6, 11 and 12 need Docker.)

The lessons follow *Fundamentals of Data Engineering* (Reis & Housley).

## Start playing

**The easy way:** double-click **Play Data Shift.cmd** in the project folder (or a desktop shortcut to it). The first start sets everything up. The game opens in your browser, and a small minimized window keeps it running: close that window to stop the game.

**From a terminal**, in the project folder:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m datashift
```

The game opens at http://127.0.0.1:8765. After the first time, you only need:

```powershell
.\.venv\Scripts\Activate.ps1
python -m datashift
```

## Task types

| | Type | What you do |
|---|---|---|
| 📘 | **Lesson** | Read a short lesson, then answer scenario questions |
| 🛠 | **Build** | Build something real (containers, scripts, tables). The checks verify it |
| 🔎 | **SQL** | Investigate in DBeaver, save your query in `sql/`, and the checks compare it with the correct answer on your own data |
| 🧩 | **Puzzle** | Make design decisions: place parts of the system in the right place |
| 🚨 | **Incident** | A problem in several steps that uses everything from the level. Don't lose your team's trust! |

- **XP** raises your job title.
- **Stars** (1–3) are your review score for each task. Hints and mistakes cost stars.
- **Coffee ☕** buys hints: "ask a senior".

## You know some of it already?

Level 1 starts from zero, and six of its tasks teach the first Python and SQL, about an hour each. If you know a topic, take the lift: **Show what you know** on the page of the task gives you one small problem, five to eight minutes. When your answer is right, the task is done, with all its XP.

- Your answer is also checked with data that you don't see: a cancelled bet, a player without any deposits, a day without bets.
- If it doesn't work out, you lose nothing. The game names the steps of the guide that explain what was missing, and usually it's one or two of them.
- These tasks have no file in your project, so they aren't in your portfolio. You can still do them on your real tables later.

## Watch it run

A finished query only shows you its result, not what happened on the way. **Watch it run** plays it like a short film, in the order of the database: `FROM` first, then every `JOIN`, `WHERE`, `GROUP BY` and `HAVING`, and only then `SELECT`.

- At every step you see the rows: which ones `WHERE` throws out, who finds no partner in a `JOIN`, who is there three times now, and which rows `GROUP BY` puts on the same pile.
- It says when something is a trap, for example a `count(*)` that counts a player without any bets as 1, or a `WHERE` that makes a `LEFT JOIN` useless.
- The button is on the examples in the guides, in "Show what you know" and in the interview practice, but not during a technical screen. When you hand in an answer there, you can play yours next to a good one.
- In four tasks of Level 1, it also plays **your own file**, on a few small example tables. It never touches your database.
- The first Python tasks have the same button: there, you see line by line what Python remembers. **Watch my script run** plays your own `practice/` scripts, up to the line where one stops with an error.

## When a query or a script fails

`syntax error at or near "WHERE"` is true, but it doesn't help much when you're new. So the game marks the exact place in your query, and says in plain words what's wrong and how to fix it, with the names of your own tables and columns.

- It knows the typical mistakes: one comma too many, a `JOIN` without its `ON`, `"Malta"` instead of `'Malta'`, a column that isn't in the `GROUP BY`, a sum in `WHERE`, clauses in the wrong order, functions from MySQL or SQL Server, and many more.
- A syntax error can have many reasons, so the game tries out its guesses: it repairs a copy of your query and checks that the database can read more of it now. If no guess helps, it only shows you the place.
- What the database says itself always stands below. At work, that's often all you get, so read it every time.
- You see it in the checks of your SQL files, in the interview practice, in "Show what you know" and under "Watch it run". During a technical screen, nobody explains your errors, but after it you see what was wrong.

**Python errors** get the same help, and one thing more: **the values at that moment.** `TypeError: can't multiply sequence by non-int of type 'float'` is hard to understand. `stake = (12, 50)` next to the marked line isn't, and the game adds that the comma in line 2 made two numbers out of `12,50`.

- It knows the typical mistakes: a missing `:` or bracket, wrong spaces at the start of a line, a text where a number should be, a function without its `return`, a key that isn't in the dictionary, and many more. If it doesn't know one, it shows you the place and the values.
- The values are those of the round in which the script stopped. If only one of a thousand rows is wrong, you see that row.
- To see the values, the game runs your script from tasks 1.P1 to 1.P3 a second time, and only after an error. The scripts of the later levels write files or tables, so the game doesn't run them again for this. There, you get the place and the reason without the values.
- The last line of Python's own message always stays, too.

**Errors from everywhere else.** Most errors don't happen in the game: they stand in DBeaver, in the terminal, or in a long log. Copy the whole text, press **Paste an error message** on the page of your task (or open **Help**), and paste it there.

- First you see the few lines that matter: what went wrong, and where. A log of Spark can have hundreds of lines, and two of them tell you the reason.
- Below them, you get the same explanation as in the checks, the line of your own file with a button that opens it in VS Code, and a tip on how to read such a message without the game.
- It works with Python, PostgreSQL (in DBeaver, in `psql` or in a script), DuckDB, dbt, pytest, Airflow, Spark, pip, Docker and the command line of Linux and Windows, also with the files of your own project in Level 10.
- DBeaver only says `Position: 17`. Paste your query, too, and the game marks the word.
- When a table refuses a row (`duplicate key value …`, `violates foreign key constraint`), the message is enough. The game says which value is there twice, or what is missing in the other table.
- A slow query isn't an error, but the same window helps: run the query in Postgres with `EXPLAIN (ANALYZE, BUFFERS)` in front, and paste the plan. You see its steps in their real order, how many rows each one reads and keeps, and what makes it slow.
- Is the database switched off, or the password wrong? Then your code is fine, and the game says that, and what to do.
- It never runs your code for this. It only reads: the text, your files, and the names of your tables. Nothing leaves your computer.

## Back after a break

Nobody learns every day. After two days or more, the home page begins with **Welcome back**: your last three tasks in one sentence each, and the place where you stopped, down to the step.

- The important words are covered. Try to remember each one before you press it: that brings back more than reading does.
- **Is everything running?** After a restart of the computer, your database is off, and the first command of a task fails with an error about something else. So the game looks first, here and on the page of every task that needs something: Docker, the database, Airflow, the warehouse file, the lake or Kafka. If one of them is off, you see the exact command, and the light turns green by itself when it runs.

## Daily review

Every finished task unlocks a few **review cards**: short new questions about its ideas. The game uses spaced repetition: a card you know comes back after 3, 7, 14 and 30 days, and a card you miss comes back tomorrow. Up to 10 cards a day, about five minutes.

- Finishing your review keeps your **🔥 streak** going and earns coffee (one extra for a perfect review). Days with nothing due don't break the streak.
- Each right answer is worth XP, so remembering counts, not just showing up.
- Cards marked **🎤** are typical junior data engineer interview questions. The Career page shows how many you know well.
- **🧊 Streak freezes** cost 3 coffee each (you can hold 2). Each one saves your streak for one missed day.

## The game sees your work

In ten tasks of Level 1, in every building task of Levels 2 and 3, and in 4.2, 4.3 and 4.4, a line under your next step says what the game sees while you work: "There's a file `bet.py`. Move it into the folder `practice`", "on your disk it's still empty", "4 games so far, so 16 more to go", "24 month folders with 100,000 bets", "Terminal B waits for Terminal A. Write `COMMIT;` in A, and it goes on".

- When the result of a step is there, the step gets its tick by itself. You can take a tick away, or set one yourself.
- In 3.E, 3.T, 3.P and 3.F, it asks your database: which indexes, parts, triggers and open transactions are there? It compares them with your files, so it notices when a line has only run in DBeaver, or only stands in the file.
- In 3.G, it asks Git about the two repositories. In 4.3 and 4.4, it tries your saved query on a few made-up bets in the memory, so it can say "2 cohorts are still too young" while you write.
- What the game can't see (your terminal, a query that only reads) gets no tick from it. It also never opens your warehouse file in the background, because your own script couldn't write into it at that moment.
- It looks every few seconds while the page is on your screen, so put it next to VS Code.

## When you're stuck

Open **Help** in the sidebar and press **Check my setup**. The setup doctor checks Python, Git, Docker, your container, `.env`, the database port and login, and DBeaver, and explains each problem with its fix. Below it are answers to the most frequent problems.

Do you have an error message? Paste it into the box at the top of the same page, and the game explains it (see "When a query or a script fails"). It also knows about 100 frequent problems, from Python and Docker to Airflow, Spark and Kafka, and shows you the answer to yours.

## More ways to practise

- **❓ Clarify the request.** Some colleagues ask for vague things ("our biggest players", "the usual numbers"). Before the task starts, you choose which questions to ask. Good questions make the task clear; useless ones cost a star.
- **📟 On call.** Every day, up to three short alerts from #alerts: a broken query, a bad pipeline, a leaked secret. Take one, find the bug, one answer only. Alerts unlock as you learn the ideas behind them.
- **🎤 Interview practice.** The four parts of a real interview. You can start on your first day; only the quick questions need a few finished tasks.
  - **Your experience.** Write two openers ("Tell me about yourself") and six short stories from your own work: bad data that you found, something that you made better, a mistake, and so on. While you type, the game checks what a computer can check: how long it takes to say it, if it's about you or about "we", if there's a number at the end. Then sit down with somebody from one of the four companies: they ask, you choose the story that fits, and you tell it out loud, with a clock and, if you like, a recording that never leaves the page. The game can't judge how you speak, so it asks you afterwards what you really said.
  - **Quick questions.** Six questions from the ideas you've unlocked, 45 seconds each. They don't change your review cards.
  - **Live coding.** 40 short problems in SQL and Python at four companies, the way they come in a real technical interview: a short question, a few tables, a shared editor and a clock. Ask the interviewer what isn't clear, because the answer is checked with data that you don't see: ties, empty values, days without any data. After each problem, you see a good solution, how to think about it, and the question that usually comes next. Solved problems come back after a week, or after three days if you were slow.
    **Technical screens** put two SQL problems and one in Python on one clock, 20 to 40 minutes. Two of three, and you're through.
  - **Design round.** "How would you build this?" Four cases, about 30 minutes each: a daily report, payments for artists, a live map, one balance out of three systems. You have time for four questions, then you choose your tables, put a pipeline together, and answer what happens when it runs twice, when data comes late or when it grows. The questions depend on your design. At the end, you see what the interviewer wrote down, with a reason for every choice and one good way to explain it.
- **📌 Job ads.** Paste a real job ad (Career → Job ads), and the game compares it with what you've done here and at work:
  - What you can show already, with a sentence to say and the tasks that prove it. What you know something close to (you've built a warehouse with DuckDB, and they use Snowflake), with an honest sentence that never claims more. What comes in which level, and what the course doesn't teach.
  - After which level the ad starts to fit you, the conditions (place, years, language, pay), what's between the lines ("dynamic environment"), questions to ask them, and lines for your CV from finished tasks.
  - Where you are with each job. Ten days after you've applied, the game reminds you to write to them.
  - What your own ads ask for most, next to a study of 6,877 ads from May 2026.
  - It reads ads in English, and simple ones in Russian. The reader works with fixed rules, without AI, so press the marked words and check if it understood the ad.
- **🗓️ Your plan.** Say how many hours you have in a normal week, and every level gets a date: when Level 1 is done, when job ads start to fit you, when the whole course is done.
  - You choose hours, not days. All dates count again from today, so a week without time only moves the plan, and there's nothing to catch up on.
  - The whole course is about 113 hours of work. That number and the time of every task are guesses. After three finished tasks, the game uses your own speed.
  - **How much time do you have now?** On the home page, choose 15 minutes, 30 minutes, one hour or two, and the game picks what fits: review cards, an alert, and the next steps of your task. It remembers which steps you've ticked.
- **📄 Portfolio.** On the Career page, the game writes `PORTFOLIO.md`: what you built, with links to your own code. Commit it with your work.

## Roadmap

| Level | Name | Topic | Status |
|---|---|---|---|
| 0 | Onboarding | What a data engineer does, your tools | playable |
| 1 | The First Database | Source systems, Postgres, Python from zero (first script to functions), SQL from zero (`SELECT` to `LEFT JOIN`), Git (commits and branches) | playable |
| 2 | Storage and File Formats | CSV, JSON, Parquet, partitions, DuckDB, files that are bigger than the memory, Python classes, pandas, idempotency | playable |
| 3 | Moving Data | Full and incremental loads into a DuckDB warehouse, watermarks, upserts, slow queries and indexes, transactions and locks, partitioned tables, Git in a team (conflicts, lost commits), reconciliation, CDC | playable |
| 4 | The Data Warehouse | How warehouses work and charge, window frames, cohort retention, comparing two versions of a report, app events in JSON (visits and a funnel), streaks in the player's own time zone, recursive queries (trees, circles and connected accounts), A/B tests, the numbers of a casino (NGR and RTP), marts | playable |
| 5 | Data Modeling with dbt | dbt staging and marts, tests, one big sheet into tables with keys and rules (normal forms), star schema, history with snapshots (SCD type 2), seeds, data contracts | playable |
| 6 | Automation with Airflow | Airflow in Docker, DAGs, schedules, retries, Linux on the command line (a server with a full disk), alerts, clearing failed runs | playable |
| 7 | Data Quality and Incidents | dbt source freshness, volume checks, test severity and stored failures, quarantines, incident triage | playable |
| 8 | Launch Day | Access rights and personal data in Postgres, forgetting a person in every copy (GDPR, regular expressions), a mart and a report page for the business, who reads what (lineage) and a rehearsal for changes in a source, time zones, presenting your work | playable |
| 9 | Your Own Project | The big project: a brief instead of a guide, your own pipeline for messy data, fault injection, a README for employers, a source that changes | playable |
| 10 | Ship It Safely | Tests with pytest that catch real bugs, pull requests, CI and CD with GitHub Actions, a public project with a live page | playable |
| 11 | Into the Cloud | S3-compatible storage with boto3, access policies, cheap queries on a data lake, a server built with Terraform, Apache Spark on ten million events: shuffles, skew, small files | playable |
| 12 | The Live Room | A partner's API with pages, limits and bad days, Apache Kafka, a consumer that survives a crash, Spark Structured Streaming with windows and watermarks, dead letters | playable |

## Project folders

```
data-shift/
├── datashift/    the game: local server, checks, content, web app
├── practice/     YOUR first Python scripts (Level 1)
├── generator/    YOUR data generator (Level 1)
├── pipelines/    YOUR export and cleaning scripts (Level 2+)
├── sql/          YOUR SQL queries, checked by the game
├── dbt/          YOUR dbt project (Level 5)
├── airflow/      YOUR Airflow image and DAGs (Level 6)
├── infra/        YOUR server out of a file: Terraform (Task 11.T)
├── cloud/        YOUR own small cloud: its settings and your Spark jobs (Level 11)
├── stream/       YOUR Kafka and the programs that read from it (Level 12)
├── project/      YOUR own project (Level 9). In Level 10, it moves to its own folder, ../fan-shop-pipeline
├── inbox/        files that partners send to Playline (input for some tasks)
├── data/         YOUR data lake, warehouse and other data files (never committed)
├── tests/        the game's own test suite
├── .env          YOUR database settings (never committed)
└── .datashift/   your saved progress (never committed)
```

## Safety

- The game server only listens on `127.0.0.1` (your own computer), and it ignores requests from other websites open in your browser.
- **Reset progress** (Career page) backs up your progress in `.datashift/backups/` first, and you can bring it back on the same page. Your own stories, your job ads and the hours you've worked stay with you.
- The lights on the page of a task ("Is everything running?") only look: they ask a port on your own computer, log in to your database, or open the warehouse file for a moment. They never start anything.
- Checks never change your files or your data: database queries run in read-only sessions, the warehouse is opened read-only, and file checks only read.
- Three tasks in Level 1 (1.P1 to 1.P3) run a script of yours: `practice/bet.py`, `practice/bets.py` and `practice/players.py`. They run the same way as in your terminal, and the game stops them after a few seconds. "Watch my script run" does the same when you press the button.
- While the page of one of these three tasks is open, the game also runs that script each time you save it, to say which steps are done. It never starts `generator/generate.py` for this: it only reads the text of the file. Git and your database are only asked, and Git's own files stay as they are.
- Task 2.P runs copies of your `pipelines/app_crashes.py` on small logs of the game's own, in a temporary folder. Its "night server" (`python -m datashift.tools.run_512mb`) is only a normal program on your computer that ends your script when it wants more than 512 MB of memory.
- Task 2.C runs a copy of your `pipelines/studio_fees.py` on files for other months, in a temporary folder. The picture of your classes only reads the text of the file. All its game studios are made up.
- Task 2.D runs copies of your `pipelines/goodwill.py` in a temporary folder: the check on files of another month, and the picture in the guide on a copy of yours, again after every change. The picture stops after each line to look at the tables. All its players are made up.
- Task 3.G makes a practice repository of its own: `data/night-report.git`, and your copy, the folder `night-report` next to `data-shift`. If it's already there, nothing is written over it. The check and the picture only read them, and your own project's history isn't touched.
- Task 3.T writes two tables with made-up wallets into a new schema of your own database, `wallet`. Its live picture only reads who's connected, who has an open transaction and who waits. For the check, your job runs in a small empty database next to yours (`datashift_check_…`), which the game deletes some seconds later.
- Task 3.P writes a table with a million made-up page views into another schema of its own, `log` (about 80 MB, and you drop it at the end). Its live picture reads the parts and asks Postgres for the plans of three queries. The check tries your two files in the same kind of small empty database as in 3.T.
- Task 3.F writes made-up deposits and limits into a schema of its own, `care` (about 20 MB). Its live pictures only read: which triggers there are, the newest lines of your log, and what your stored report says. The check tries your three files in the same kind of small empty database as in 3.T.
- Task 4.D writes a file of its own, `data/two_reports.duckdb`, and never touches your warehouse. Its check and its picture run your two files, `sql/4.D_new_report.sql` and `sql/4.D_compare.sql`, on a copy of the bets in the memory. There, they can't read or write any other file.
- Task 4.F does the same with the events of an app: `data/app_taps.duckdb`, and your files `sql/4.F_events.sql`, `sql/4.F_visits.sql` and `sql/4.F_funnel.sql`. All its players are made up.
- Task 4.S works the same way: `data/streaks.duckdb`, and your files `sql/4.S_days.sql`, `sql/4.S_streaks.sql` and `sql/4.S_calendar.sql`. All its players and bets are made up.
- And so does Task 4.R: `data/invites.duckdb`, and your files `sql/4.R_tree.sql`, `sql/4.R_circles.sql` and `sql/4.R_groups.sql`. A recursive query can run forever, so the game stops every file after ten seconds.
- Task 4.A works in the same way, too: `data/page_test.duckdb`, and your files `sql/4.A_groups.sql` and `sql/4.A_results.sql`. The check also runs a copy of your script `pipelines/shuffle_test.py` in a temporary folder, on two tests where the answer is known. All players are made up.
- Task 4.N, too: `data/net_revenue.duckdb`, and your files `sql/4.N_money.sql`, `sql/4.N_ngr.sql` and `sql/4.N_rtp.sql`. All its players, games and tax rates are made up.
- The pictures of your database in tasks 1.3 and 1.5 only read your tables: how many rows there are, how they're spread, and one row that chance picks. The pictures in the lessons 1.1, 1.4, 4.1, 5.1, 6.1, 7.1, 8.1, 10.1, 11.1 and 12.1 are made up, and read nothing.
- Task 5.N writes one table into a new schema of your own database, `promo.sheet`, and nothing else. The map with your tables, and its eight accidents, only read the rules of these tables: no accident is really tried.
- Task 8.F writes players into a folder of its own, `data/forget`, and your script `pipelines/forget_player.py` changes only these. The picture and the check read this folder. Then the check runs a copy of your script in a temporary folder, on other players. All of them are made up.
- Task 8.L reads dbt's own files and your warehouse. Its last picture and its check build your models in memory, from your newest bets, and never write into your warehouse. The copy for your rehearsals, `data/rehearsal.duckdb`, is made by you, and you delete it at the end. The check also runs copies of your `pipelines/what_changed.py` in temporary folders, on two small warehouses of another company.
- Your own stories (Interview → Your experience) are private: they're only in the game's save file (`.datashift/save.json`), which Git ignores, and they never go into `PORTFOLIO.md`. A recording of your voice stays in the memory of the page until you leave it.
- Your job ads are in the same file, and just as private: which company you write to is nobody else's business. The game reads them on your computer and sends nothing to the internet.
- The game counts how long you work: it notices when you click, scroll or type on its own pages, and nothing else. These minutes stay in the save file, too.
- The interview practice and "Show what you know" run what you type in their editor. SQL runs in a database in memory that can't open files, and Python runs in an empty temporary folder. Both are stopped after five seconds. "Watch it run" uses the same kind of database in memory for your queries.
- Task 6.L starts `reports-01`, an old Linux server for you to repair. It's a container without a network, with a disk of 48 MB that lives in memory, and nothing of your project is in it. `docker stop reports-01` removes it.
- Level 9 runs your own `project/pipeline.py`, on copies of your files in a temporary folder. The game stops it after a minute.
- Level 10 works with your own repository next to this folder, `../fan-shop-pipeline`. The game reads it, and runs your pipeline and your tests in temporary copies. For the last three tasks, it also opens two public addresses, without any login: the list of runs of your repository on GitHub, and your published page.
- Level 11 starts an S3-compatible storage (RustFS) and Apache Spark in Docker, on your own computer only: all ports are bound to `127.0.0.1`. No account, no credit card, no bill. The checks only read, or try doors in a way that changes nothing.
- Task 11.T builds a small Postgres in Docker with Terraform, on `127.0.0.1:5441`. The game only asks Terraform for a plan, on copies of your files in a temporary folder that it deletes at once. Your passwords and your state never leave the game's server. Only `python -m datashift.tools.late_change`, which you start yourself, changes something: two rights of the user `priya` on this small server.
- Level 12 starts Apache Kafka and a website for it in Docker, also only on `127.0.0.1`. The partner's API is a small web server on your own computer, and it runs only while you want it to.
- Level 12 also runs copies of your scripts against a small API and a small Kafka of the game's own. For the consumers, it makes an empty database next to yours (`datashift_check_…`) and deletes it some seconds later. Only these checks and the ones of 3.T and 3.P ever write anything to your Postgres, and your own tables are only read.
- One tool does write to your database, and only when you run it: `python -m datashift.tools.app_activity` (Levels 3, 5 and 7) acts like Playline's app: bets come in and get settled, players sign up or move to another country.
- `.env` and your saved progress are in `.gitignore`. Keep it that way.

## For developers

Run the test suite from the project folder:

```powershell
python -m unittest discover -s tests -t . -v
```

The tests run in a temporary folder (`DATASHIFT_ROOT`), so your files and progress are never touched. Checks that need Postgres use an in-memory DuckDB stand-in. The guides of Levels 1 to 4 and of Task 5.H can also be tested on a real Postgres: with `DATASHIFT_DOCKER=1`, `tests.test_level1`, `tests.test_level8` and `tests.test_guides` start throwaway containers and run every script and query the way a player would. Task 1.G is tested on throwaway Git repositories with their own settings. Most tests of Task 2.D need pandas, and they're skipped without it. The tests of Levels 5, 7 and 8 run real dbt: install `dbt-duckdb` (or point `DATASHIFT_DBT` at a dbt executable), otherwise they're skipped. The tests of Level 10 build a throwaway repository with its own Python, use a folder as "GitHub", and run a small stand-in for pytest. To use the real one, set `DATASHIFT_PYTEST` to a folder that has it (`pip install --target <folder> pytest`). The tests of Level 11 also need `DATASHIFT_DOCKER=1`, `boto3`, and the images `rustfs/rustfs:1.1.0` and `apache/spark:4.3.0`. They start throwaway clouds on their own ports, and run every script and Spark job of the guides. Run the Spark tests one after the other: each one needs about 2 GB of memory. `tests.test_level11_terraform` also needs Terraform, on the `PATH` or in the folder `DATASHIFT_TERRAFORM`. The tests of Level 12 need `requests` and `confluent-kafka`, and most of them only Postgres in Docker: the Kafka for them lives in memory. Two classes use the real one (`apache/kafka:4.4.0`, `kafbat/kafka-ui:v1.5.1`), and one of them also Spark.
