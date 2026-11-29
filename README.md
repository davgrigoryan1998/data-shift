# Data Shift

Learn data engineering by playing a game about your first data job.

You join **Playline**, a young online sportsbook and casino, as a data intern. Your colleagues send you real tasks: set up a database, generate realistic data, fix a broken revenue report, solve an incident. Each level is a new stage of the company, and your job title grows from *Data Intern* to *Head of Data*.

The game gives you the tasks and checks your work. **You do the work in real tools on your own computer**: VS Code, the terminal, Docker, Postgres and DBeaver, and later dbt, Airflow and a cloud warehouse. When you press **Run checks**, the game looks at your real files and your real database.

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

## Roadmap

| Level | Name | Topic | Status |
|---|---|---|---|
| 0 | Onboarding | What a data engineer does, your tools | playable |
| 1 | The First Database | Source systems, Postgres, SQL | playable |
| 2 | Storage and File Formats | CSV, JSON, Parquet, partitions | coming soon |
| 3 | Moving Data | Batch ingestion, incremental loads, idempotency | coming soon |
| 4 | The Data Warehouse | Cloud warehouse, advanced SQL, query cost | coming soon |
| 5 | Data Modeling with dbt | Staging, tests, star schema, history | coming soon |
| 6 | Automation with Airflow | Scheduling, dependencies, retries | coming soon |
| 7 | Data Quality and Incidents | Checks, alerts, contracts | coming soon |
| 8 | Launch Day | Dashboards, security, presenting your work | coming soon |

## Project folders

```
data-shift/
├── datashift/    the game: local server, checks, content, web app
├── generator/    YOUR data generator (Level 1)
├── sql/          YOUR SQL queries, checked by the game
├── notes/        YOUR notes for each task
├── .env          YOUR database settings (never committed)
└── .datashift/   your saved progress (never committed)
```

## Safety

- The game server only listens on `127.0.0.1` (your own computer).
- Checks never change anything: database queries run in read-only sessions, and file checks only read.
- `.env` and your saved progress are in `.gitignore`. Keep it that way.
