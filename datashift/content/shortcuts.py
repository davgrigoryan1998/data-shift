"""Short ways: one small problem for a task that starts from zero, for players who know its topic already.

Whoever solves it is done with the task. The problems have the same form as the live coding (content/interview.py), and
checks/livecode.py runs them. But nobody is asked anything here: a situation in `asks` has `step` instead of a question,
the step of the guide that explains it.

  npc     who asks for it, and says thank you (`thanks`)
  covers  what the problem shows, in a few words, for the page
  look    the table that's open at the beginning (SQL)
  keep    what the problem can't show, and what the next tasks need: a text, and the step of the guide that has more about it
"""
from __future__ import annotations

from ._md import md

# Small copies of the player's own tables from Level 1, with fewer columns.
PLAYLINE = {
    "id": "playline", "name": "Playline", "person": "Lena Novak",
    "tables": {
        "players": ["player_id INTEGER", "username TEXT", "country TEXT", "signup_channel TEXT"],
        "bets": ["bet_id INTEGER", "player_id INTEGER", "stake NUMERIC(10,2)", "payout NUMERIC(10,2)", "status TEXT", "placed_at TIMESTAMP", "settled_at TIMESTAMP"],
        "transactions": ["transaction_id INTEGER", "player_id INTEGER", "amount NUMERIC(10,2)", "type TEXT", "created_at TIMESTAMP"],
    },
    "notes": {
        "players": "One line for each player.",
        "bets": "`settled_at` is empty as long as a bet waits for its result. `status` is `won`, `lost`, `open` or `cancelled`, and it changes a few minutes later.",
        "transactions": "`type` is `deposit`, `withdrawal` or `bonus`.",
    },
    "data": """
        INSERT INTO players VALUES
          (1, 'anna', 'Malta', 'organic'), (2, 'ben', 'Finland', 'affiliate'), (3, 'carla', 'Spain', 'social_ads'),
          (4, 'david', 'Malta', 'referral'), (5, 'emma', 'Sweden', 'organic'), (6, 'felix', 'Finland', 'organic');
        INSERT INTO bets VALUES
          (101, 1, 10.00, 0, 'lost', '2027-03-01 18:05', '2027-03-01 20:10'), (102, 1, 25.00, 60.00, 'won', '2027-03-01 18:20', '2027-03-01 20:10'),
          (103, 2, 50.00, 0, 'lost', '2027-03-01 19:00', '2027-03-01 21:00'), (104, 4, 35.00, 0, 'lost', '2027-03-01 19:30', '2027-03-01 21:30'),
          (105, 2, 30.00, 72.00, 'won', '2027-03-02 09:15', '2027-03-02 11:00'), (106, 1, 5.55, 0, 'lost', '2027-03-02 10:40', '2027-03-02 12:30'),
          (107, 5, 18.00, 18.00, 'cancelled', '2027-03-02 12:00', '2027-03-02 14:00'), (108, 2, 8.00, 0, 'lost', '2027-03-02 13:10', '2027-03-02 15:00'),
          (109, 3, 60.00, 0, 'lost', '2027-03-02 17:45', '2027-03-02 20:00'), (110, 1, 20.00, 0, 'lost', '2027-03-02 18:00', '2027-03-02 20:00'),
          (111, 2, 15.00, 31.50, 'won', '2027-03-02 18:30', '2027-03-02 20:30'), (112, 4, 20.00, 44.00, 'won', '2027-03-02 19:00', '2027-03-02 21:00'),
          (113, 2, 100.00, 0, 'lost', '2027-03-02 20:15', '2027-03-02 22:00'), (114, 1, 12.50, 0, 'open', '2027-03-03 08:00', NULL),
          (115, 3, 40.00, 0, 'open', '2027-03-03 08:30', NULL), (116, 6, 25.00, 0, 'open', '2027-03-03 09:00', NULL),
          (117, 4, 150.00, 0, 'open', '2027-03-03 07:10', '2027-03-03 09:58'), (118, 5, 75.00, 0, 'open', '2027-03-03 09:45', NULL),
          (119, 2, 90.00, 0, 'open', '2027-03-03 09:50', NULL), (120, 4, 22.00, 0, 'open', '2027-03-03 09:55', NULL);
        INSERT INTO transactions VALUES
          (1, 1, 50.00, 'deposit', '2027-02-27 10:00'), (2, 2, 100.00, 'deposit', '2027-02-27 11:00'), (3, 3, 25.00, 'deposit', '2027-02-27 12:00'),
          (4, 3, 10.00, 'bonus', '2027-02-27 12:01'), (5, 4, 200.00, 'deposit', '2027-02-28 09:00'), (6, 5, 30.00, 'deposit', '2027-02-28 10:00'),
          (7, 6, 15.00, 'deposit', '2027-02-28 11:30'), (8, 1, 20.00, 'withdrawal', '2027-03-01 21:00'), (9, 2, 40.50, 'deposit', '2027-03-02 13:00'),
          (10, 3, 25.00, 'deposit', '2027-03-02 17:30'), (11, 4, 80.00, 'withdrawal', '2027-03-02 22:00'), (12, 6, 5.00, 'bonus', '2027-03-03 08:55');
    """,
}

SHORTCUTS = {
    "1.P1": {
        "kind": "python", "npc": "sam", "minutes": 5, "covers": "Values and their types, f-strings, `if` and `elif`",
        "text": md("""
            Support needs one line for every bet, like `anna gets 30.00 euros`. The money always has two decimals.

            - `won`: the stake times the odds
            - `cancelled`: the player gets the stake back
            - everything else: nothing, so `0.00`

            One thing to know: `stake` comes out of a file, so it arrives as a **text**, like `"12.50"`.
        """),
        "call": "message", "start": "def message(player, stake, odds, status):\n    ",
        "examples": [("anna", "12.50", 2.4, "won")],
        "asks": [
            {"when": "A lost bet", "args": ("carla", "20", 1.8, "lost"), "miss": "Everything that isn't won or cancelled gives `0.00`.", "step": 6},
            {"when": "A cancelled bet", "args": ("ben", "8", 3.25, "cancelled"), "miss": "A cancelled bet gives the stake back, without the odds.", "step": 7},
            {"when": "A bet that's still open", "args": ("dana", "15", 2.0, "open"), "miss": "`else` catches every status that you didn't name.", "step": 6},
        ],
        "solution": md("""
            def message(player, stake, odds, status):
                stake = float(stake)
                if status == "won":
                    money = stake * odds
                elif status == "cancelled":
                    money = stake
                else:
                    money = 0
                return f"{player} gets {money:.2f} euros"
        """),
        "thanks": "That's exactly the line that support needs. You've clearly done this before, so I won't explain an `if` to you 😄",
        "keep": [
            {"text": "Every **new** terminal needs the project's Python. Type `.\\.venv\\Scripts\\Activate.ps1`, and look for `(.venv)` at the start of the line.", "step": 1},
            {"text": "Run your scripts from the project folder, with the folder in the name: `python generator/generate.py`.", "step": 2},
        ],
    },
    "1.P2": {
        "kind": "python", "npc": "sam", "minutes": 5, "covers": "Lists, dictionaries, loops, one number per group",
        "text": md("""
            `bets` is a list, and every bet is a dictionary. How much did **every player** bet? Give back a dictionary with the player's name and the total stake.

            Cancelled bets don't count. A player who only has cancelled bets isn't in the result at all.
        """),
        "call": "stakes", "start": "def stakes(bets):\n    ",
        "examples": [([{"player": "anna", "stake": 12.5, "status": "won"}, {"player": "ben", "stake": 8, "status": "lost"},
                       {"player": "anna", "stake": 20, "status": "open"}, {"player": "ben", "stake": 5, "status": "cancelled"}],)],
        "asks": [
            {"when": "A player who only has a cancelled bet",
             "args": ([{"player": "carla", "stake": 30, "status": "cancelled"}, {"player": "david", "stake": 10, "status": "lost"}],),
             "miss": "Look at the status first. Only a bet that counts makes an entry for its player.", "step": 5},
            {"when": "A day without any bets", "args": ([],), "miss": "An empty list gives an empty dictionary: `{}`.", "step": 6},
        ],
        "solution": md("""
            def stakes(bets):
                total = {}
                for bet in bets:
                    if bet["status"] != "cancelled":
                        player = bet["player"]
                        total[player] = total.get(player, 0) + bet["stake"]
                return total
        """),
        "thanks": "One line per player, and the cancelled bets are out. Support will love you 🙌",
        "keep": [
            {"text": "The scripts of this course group with `counts[key] = counts.get(key, 0) + 1`. If you write it in another way, look at this line once, so that you can read it later.", "step": 6},
        ],
    },
    "1.P3": {
        "kind": "python", "npc": "lena", "minutes": 5, "covers": "Functions that return something, `range`, lists of tuples",
        "text": md("""
            I need test players for our database. Give back a **list** with `n` of them.

            Every player is a tuple: the number, the name and the country. The first number is `start`, and the name is the word player with the number, like `player7`.
        """),
        "call": "make_players", "start": "def make_players(start, n, country):\n    ",
        "examples": [(101, 3, "Malta")],
        "asks": [
            {"when": "Only one player", "args": (7, 1, "Finland"), "miss": "`range(a, b)` stops **before** b.", "step": 6},
            {"when": "No players at all", "args": (1, 0, "Spain"), "miss": "For `n = 0`, give back an empty list.", "step": 6},
        ],
        "solution": md("""
            def make_players(start, n, country):
                players = []
                for number in range(start, start + n):
                    players.append((number, f"player{number}", country))
                return players
        """),
        "thanks": "It works for one player, for three and for none. You know what a function is. Then let's fill a real database with one.",
        "keep": [
            {"text": "The next task builds the data generator, and it uses chance: `random.choice()`, and `random.choices()` with weights.", "step": 3},
            {"text": "It also counts back in time, in UTC: `datetime.now(timezone.utc) - timedelta(days=30)`.", "step": 4},
            {"text": "Scripts here end with `if __name__ == \"__main__\":`. If you don't know what it's for, read this step now.", "step": 6},
        ],
    },
    "1.S1": {
        "kind": "sql", "npc": "lena", "minutes": 5, "covers": "`WHERE`, `NULL`, `ORDER BY`, `LIMIT`", "look": "bets",
        "text": md("""
            Maya worries about the bets that still wait for their result, because we may have to pay them out. For those, `settled_at` is empty. Don't trust the `status`: it changes a few minutes later.

            Which waiting bets have a stake of **20 or more**? She only wants to see the **three** biggest ones.
        """),
        "columns": ["bet_id", "player_id", "stake"], "key": "bet_id",
        "asks": [
            {"when": "Only two waiting bets, and one of them is exactly 20",
             "add": """UPDATE bets SET settled_at = '2027-03-03 12:00' WHERE bet_id IN (115, 116, 118, 119, 120);
                       INSERT INTO bets VALUES (201, 2, 20.00, 0, 'open', '2027-03-03 11:00', NULL)""",
             "miss": "“20 or more” includes 20 itself, so it's `>=`. And a smaller bet doesn't belong in the list, also when the list is short.", "step": 3},
        ],
        "solution": md("""
            SELECT bet_id, player_id, stake
            FROM bets
            WHERE settled_at IS NULL AND stake >= 20
            ORDER BY stake DESC
            LIMIT 3
        """),
        "thanks": "Those three. You know how an empty value works, and most people trip over that one. Next: Maya doesn't want rows, she wants totals.",
        "keep": [
            {"text": "In DBeaver, you write queries in **SQL Editor → New SQL script**. **Ctrl+Enter** runs the query where your cursor is, and an empty line inside a query can cut it in two.", "step": 1},
        ],
    },
    "1.S2": {
        "kind": "sql", "npc": "maya", "minutes": 6, "covers": "`GROUP BY`, `avg` and `count`, `WHERE` or `HAVING`", "look": "bets",
        "text": md("""
            Which players bet often, and how much do they usually bet? One line per player, with the number of bets and the average stake.

            - Count only bets that are **won or lost**.
            - Show only players with **at least three** of them.
            - Round the average to two decimals.
        """),
        "columns": ["player_id", "bets", "avg_stake"], "key": "player_id",
        "asks": [
            {"when": "A player with exactly three of these bets",
             "add": "INSERT INTO bets VALUES (201, 4, 11.00, 0, 'lost', '2027-03-03 11:00', '2027-03-03 13:00')",
             "miss": "“At least three” includes three: `HAVING count(*) >= 3`.", "step": 4},
            {"when": "Two of these bets, and a cancelled one",
             "add": "INSERT INTO bets VALUES (202, 4, 90.00, 90.00, 'cancelled', '2027-03-03 11:00', '2027-03-03 13:00')",
             "miss": "`WHERE` takes bets away **before** the groups are made, and `HAVING` looks at the groups afterwards. Here you need both.", "step": 4},
        ],
        "solution": md("""
            SELECT player_id, count(*) AS bets, round(avg(stake), 2) AS avg_stake
            FROM bets
            WHERE status IN ('won', 'lost')
            GROUP BY player_id
            HAVING count(*) >= 3
        """),
        "thanks": "Short and clear, thank you! Daniel saw it, by the way. He wants something too 😄",
        "keep": [
            {"text": md("""
                **Task 1.G works with a file from here.** So make it now: in VS Code, create `sql/1.S2_bets_by_status.sql` (with the new folder `sql`), and put Maya's report into it:

                ```sql
                SELECT status, count(*) AS bets, sum(stake) AS total_stake
                FROM bets
                GROUP BY status
                ORDER BY bets DESC;
                ```
            """), "step": 6},
        ],
    },
    "1.S3": {
        "kind": "sql", "npc": "daniel", "minutes": 8, "covers": "`LEFT JOIN`, counting with zeros, where to filter", "look": "players",
        "text": md("""
            Can you give me **all** our players, with the number of their deposits and how much money that was?

            Please, really all of them. Somebody who has never paid in is interesting for me, too: I want to see them with 0 and 0.
        """),
        "columns": ["player_id", "username", "deposits", "total_deposited"], "key": "player_id",
        "asks": [
            {"when": "A player who has never paid in", "add": "INSERT INTO players VALUES (7, 'greta', 'Malta', 'organic')",
             "miss": "A `JOIN` loses this player, `count(*)` counts 1 for them, and the sum of nothing is NULL and not 0.", "step": 4},
            {"when": "A player who only got a bonus",
             "add": "INSERT INTO players VALUES (8, 'hugo', 'Spain', 'referral'); INSERT INTO transactions VALUES (21, 8, 10.00, 'bonus', '2027-03-03 10:00')",
             "miss": "A `WHERE` after the join throws this player away. Filter in a `WITH` block before the join, or in the `ON` part.", "step": 5},
        ],
        "solution": md("""
            WITH paid_in AS (
                SELECT player_id, transaction_id, amount
                FROM transactions
                WHERE type = 'deposit'
            )
            SELECT p.player_id, p.username, count(d.transaction_id) AS deposits, round(coalesce(sum(d.amount), 0), 2) AS total_deposited
            FROM players p
            LEFT JOIN paid_in d ON d.player_id = p.player_id
            GROUP BY p.player_id, p.username
        """),
        "thanks": "All of them, and the ones who never paid in have a zero. That's the first list where the numbers add up. Thank you!",
        "keep": [
            {"text": "Your portfolio shows files from your own project, so this task isn't in it. Do you want it there? Then do Daniel's list on your real tables, too. The page of the task stays open.", "step": 6},
        ],
    },
}

COMPANY_BY_ID = {"playline": PLAYLINE}
PROBLEM = {f"show-{mid}": {"id": f"show-{mid}", "company": "playline", **p} for mid, p in SHORTCUTS.items()}
