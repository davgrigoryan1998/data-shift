"""All game content: levels, missions, colleagues, review cards."""
from . import level0, level1, level2, level3, level4, level5, level6, level7, level8, level9, level10, level11, level12
from .review import REVIEW

COMPANY = {"name": "Playline", "tagline": "Online sportsbook & casino"}

# Colleagues who talk to you in the task chat. "system" lines are channel/time markers.
NPCS = {
    "system": {"name": "", "role": ""},
    "lena": {"name": "Lena Novak", "role": "Data Team Lead"},
    "sam": {"name": "Sam Okafor", "role": "Backend Developer"},
    "maya": {"name": "Maya Chen", "role": "Head of Finance"},
    "daniel": {"name": "Daniel Ruiz", "role": "Risk & Responsible Gaming"},
    "jonas": {"name": "Jonas Berg", "role": "QA Engineer"},
    "priya": {"name": "Priya Nair", "role": "Data Analyst"},
}

# Levels shown on the roadmap but not built yet.
FUTURE: list[dict] = []

LEVELS = [level0.LEVEL, level1.LEVEL, level2.LEVEL, level3.LEVEL, level4.LEVEL, level5.LEVEL, level6.LEVEL, level7.LEVEL,
          level8.LEVEL, level9.LEVEL, level10.LEVEL, level11.LEVEL, level12.LEVEL] + [
    {**f, "missions": [], "sealed": True, "blurb": "Coming soon. This level opens in a later update."} for f in FUTURE
]

MISSIONS = {m["id"]: m for lvl in LEVELS for m in lvl["missions"]}
for lvl in LEVELS:
    for m in lvl["missions"]:
        m["level"] = lvl["id"]
for _mid, _cards in REVIEW.items():
    MISSIONS[_mid]["review"] = _cards
