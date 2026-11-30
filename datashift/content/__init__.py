"""All game content: levels, missions, colleagues, review cards."""
from . import level0, level1, level2
from .review import REVIEW

COMPANY = {"name": "Playline", "tagline": "Online sportsbook & casino"}

# Colleagues who talk to you in the task chat. "system" lines are channel/time markers.
NPCS = {
    "system": {"name": "", "role": "", "initials": "", "color": "system"},
    "lena": {"name": "Lena Novak", "role": "Data Team Lead", "initials": "LN", "color": "teal"},
    "sam": {"name": "Sam Okafor", "role": "Backend Developer", "initials": "SO", "color": "blue"},
    "maya": {"name": "Maya Chen", "role": "Head of Finance", "initials": "MC", "color": "amber"},
    "daniel": {"name": "Daniel Ruiz", "role": "Risk & Responsible Gaming", "initials": "DR", "color": "violet"},
    "jonas": {"name": "Jonas Berg", "role": "QA Engineer", "initials": "JB", "color": "rose"},
    "priya": {"name": "Priya Nair", "role": "Data Analyst", "initials": "PN", "color": "cyan"},
}

# Levels shown on the roadmap but not built yet.
FUTURE = [
    {"id": 3, "name": "Moving Data", "topic": "Batch ingestion, incremental loads, CDC", "book": "Ch. 7",
     "stage": "Playline: 60 people · 50,000 players"},
    {"id": 4, "name": "The Data Warehouse", "topic": "Cloud warehouse, advanced SQL, query cost", "book": "Ch. 3 and 8",
     "stage": "Playline: 90 people · 120,000 players"},
    {"id": 5, "name": "Data Modeling with dbt", "topic": "Staging, tests, star schema, history", "book": "Ch. 8",
     "stage": "Playline: 130 people · 250,000 players"},
    {"id": 6, "name": "Automation with Airflow", "topic": "Scheduling, dependencies, retries", "book": "Ch. 2 and 3",
     "stage": "Playline: 180 people · 500,000 players"},
    {"id": 7, "name": "Data Quality and Incidents", "topic": "Checks, alerts, contracts, incident response", "book": "Ch. 2",
     "stage": "Playline: 250 people · 1,000,000 players"},
    {"id": 8, "name": "Launch Day", "topic": "Dashboards, security, presenting your work", "book": "Ch. 9 and 10",
     "stage": "Playline goes international"},
]

LEVELS = [level0.LEVEL, level1.LEVEL, level2.LEVEL] + [
    {**f, "missions": [], "sealed": True, "blurb": "Coming soon. This level opens in a later update."} for f in FUTURE
]

MISSIONS = {m["id"]: m for lvl in LEVELS for m in lvl["missions"]}
for lvl in LEVELS:
    for m in lvl["missions"]:
        m["level"] = lvl["id"]
for _mid, _cards in REVIEW.items():
    MISSIONS[_mid]["review"] = _cards
