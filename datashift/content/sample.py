"""Playline in small: the tables under "Watch it run" for SQL.

The player's own database has thousands of rows, far too many to follow with your eyes. These tables have the same columns, and few rows,
but one of every kind that matters: Anna never made a bet (she's the one from the guide of 1.S3), Greta never paid anything in, Hugo only got
a bonus, and his only bet is more than 30 days old. The dates move with the calendar, so "the last 30 days" works, too."""

SAMPLE = {
    "id": "sample",
    "tables": {
        "players": ["player_id INTEGER", "username TEXT", "country TEXT", "signup_channel TEXT"],
        "games": ["game_id INTEGER", "name TEXT", "category TEXT", "min_stake NUMERIC(10,2)"],
        "bets": ["bet_id INTEGER", "player_id INTEGER", "game_id INTEGER", "stake NUMERIC(10,2)", "payout NUMERIC(10,2)", "status TEXT", "placed_at TIMESTAMP", "settled_at TIMESTAMP"],
        "transactions": ["transaction_id INTEGER", "player_id INTEGER", "amount NUMERIC(10,2)", "type TEXT", "created_at TIMESTAMP"],
    },
    "notes": {},
    "data": """
        INSERT INTO players VALUES
          (1, 'anna', 'Malta', 'organic'), (2, 'ben', 'Finland', 'affiliate'), (3, 'carla', 'Spain', 'social_ads'), (4, 'david', 'Malta', 'referral'),
          (5, 'emma', 'Sweden', 'organic'), (6, 'felix', 'Finland', 'organic'), (7, 'greta', 'Finland', 'affiliate'), (8, 'hugo', 'Spain', 'social_ads');
        INSERT INTO games VALUES
          (1, 'Premier League', 'football', 1.00), (2, 'Dragon Gold', 'slots', 0.10), (3, 'Wimbledon', 'tennis', 1.00), (4, 'Royal Roulette', 'roulette', 0.50),
          (5, 'La Liga', 'football', 1.00), (6, 'Viking Reels', 'slots', 0.20), (7, 'Lucky Sevens', 'slots', 0.50), (8, 'Blackjack Pro', 'blackjack', 5.00);
        INSERT INTO bets SELECT bet_id, player_id, game_id, stake, payout, status, current_date - days + placed::TIME, current_date - days + settled::TIME FROM (VALUES
          (101, 8, 1, 35.00, 0, 'lost', 45, '18:00', '20:00'), (102, 2, 1, 10.00, 0, 'lost', 9, '18:05', '20:10'), (103, 2, 2, 5.00, 12.50, 'won', 9, '18:20', '18:21'),
          (104, 3, 1, 20.00, 0, 'lost', 8, '19:00', '21:00'), (105, 4, 3, 120.00, 0, 'lost', 7, '13:30', '16:10'), (106, 5, 2, 2.50, 0, 'lost', 7, '22:15', '22:16'),
          (107, 6, 1, 15.00, 33.00, 'won', 6, '17:45', '20:00'), (108, 2, 5, 30.00, 0, 'lost', 6, '20:40', '22:45'), (109, 7, 6, 1.00, 0, 'lost', 5, '09:10', '09:11'),
          (110, 4, 1, 50.00, 95.00, 'won', 5, '18:30', '20:30'), (111, 3, 2, 4.00, 4.00, 'cancelled', 4, '12:00', '12:05'), (112, 6, 7, 8.00, 0, 'lost', 4, '21:20', '21:21'),
          (113, 2, 1, 100.00, 0, 'lost', 3, '18:00', '20:00'), (114, 7, 4, 12.50, 25.00, 'won', 3, '23:05', '23:06'), (115, 5, 5, 25.00, 0, 'lost', 2, '20:15', '22:10'),
          (116, 4, 2, 6.00, 0, 'lost', 2, '22:30', '22:31'), (117, 6, 6, 3.00, 0, 'open', 1, '08:00', NULL), (118, 2, 8, 150.00, 0, 'open', 1, '08:30', NULL),
          (119, 3, 1, 40.00, 0, 'open', 1, '09:00', NULL)
        ) AS b(bet_id, player_id, game_id, stake, payout, status, days, placed, settled);
        INSERT INTO transactions SELECT transaction_id, player_id, amount, type, current_date - days + TIME '10:00' FROM (VALUES
          (1, 1, 50.00, 'deposit', 12), (2, 2, 100.00, 'deposit', 11), (3, 3, 25.00, 'deposit', 10), (4, 3, 10.00, 'bonus', 10), (5, 4, 200.00, 'deposit', 9), (6, 5, 30.00, 'deposit', 8),
          (7, 6, 15.00, 'deposit', 7), (8, 2, 20.00, 'withdrawal', 6), (9, 2, 40.50, 'deposit', 4), (10, 8, 5.00, 'bonus', 4), (11, 4, 80.00, 'withdrawal', 3), (12, 6, 20.00, 'deposit', 2)
        ) AS t(transaction_id, player_id, amount, type, days);
    """,
}

# The same for task 4.D: the report of the old system and the new one. Player 1 has the same numbers in both, player 2 other ones, 3 is only
# in the old report, 5 only in the new one, and 4 has a country in one of them and none in the other.
REPORTS = {
    "id": "reports",
    "tables": {
        "old_report": ["player_id INTEGER", "country TEXT", "bets INTEGER", "staked NUMERIC(10,2)"],
        "new_report": ["player_id INTEGER", "country TEXT", "bets INTEGER", "staked NUMERIC(10,2)"],
    },
    "notes": {},
    "data": """
        INSERT INTO old_report VALUES (1, 'Malta', 3, 45.00), (2, 'Finland', 5, 60.00), (3, 'Spain', 2, 20.00), (4, 'unknown', 1, 10.00);
        INSERT INTO new_report VALUES (1, 'Malta', 3, 45.00), (2, 'Finland', 4, 50.00), (4, NULL, 1, 10.00), (5, 'Sweden', 1, 5.00);
    """,
}

# The same for task 4.F: a few taps in the app. The new version (5.0) has the player in another place. Player 7 comes twice. Player 8 has a pause of
# exactly 30 minutes, so that's one visit. In `numbered_events`, player 7 taps two times on the same way to pay.
TAPS = {
    "id": "taps",
    "tables": {
        "raw_events": ["event JSON"],
        "events": ["player_id INTEGER", "happened_at TIMESTAMP", "name TEXT"],
        "marked": ["player_id INTEGER", "happened_at TIMESTAMP", "is_new INTEGER"],
        "numbered_events": ["player_id INTEGER", "visit INTEGER", "name TEXT"],
    },
    "notes": {},
    "data": """
        INSERT INTO raw_events VALUES
          ('{"name": "app_open", "player_id": 7, "app": {"version": "4.9"}}'), ('{"name": "game_open", "player_id": 7, "app": {"version": "4.9"}}'),
          ('{"name": "app_open", "player_id": 9, "app": {"version": "4.9"}}'), ('{"name": "app_open", "player": {"id": 8}, "app": {"version": "5.0"}}');
        INSERT INTO events VALUES
          (7, '2026-12-12 18:00', 'app_open'), (8, '2026-12-12 18:02', 'app_open'), (7, '2026-12-12 18:04', 'deposit_open'), (8, '2026-12-12 18:32', 'game_open'),
          (7, '2026-12-12 19:10', 'app_open'), (7, '2026-12-12 19:12', 'game_open');
        INSERT INTO marked VALUES
          (7, '2026-12-12 18:00', 1), (7, '2026-12-12 18:04', 0), (7, '2026-12-12 19:10', 1), (7, '2026-12-12 19:12', 0), (8, '2026-12-12 18:02', 1), (8, '2026-12-12 18:32', 0);
        INSERT INTO numbered_events VALUES
          (7, 1, 'app_open'), (7, 1, 'deposit_open'), (7, 1, 'deposit_method'), (7, 1, 'deposit_method'), (7, 2, 'app_open'), (7, 2, 'game_open'), (8, 1, 'deposit_open');
    """,
}

# For task 4.S: days in a row. Player 7 has two streaks, of three days and of two, and player 8 has one. On 3 March, nobody from Malta played.
STREAKS = {
    "id": "streaks",
    "tables": {
        "player_days": ["player_id INTEGER", "day DATE"],
        "numbered": ["player_id INTEGER", "day DATE", "n INTEGER"],
        "islands": ["player_id INTEGER", "day DATE", "n INTEGER", "island DATE"],
        "calendar": ["day DATE"],
        "from_malta": ["player_id INTEGER", "day DATE"],
    },
    "notes": {},
    "data": """
        INSERT INTO player_days VALUES (7, '2026-03-02'), (7, '2026-03-03'), (7, '2026-03-04'), (7, '2026-03-07'), (7, '2026-03-08'), (8, '2026-03-03'), (8, '2026-03-04');
        INSERT INTO numbered SELECT player_id, day, row_number() OVER (PARTITION BY player_id ORDER BY day) FROM player_days ORDER BY 1, 2;
        INSERT INTO islands SELECT *, day - n FROM numbered ORDER BY 1, 2;
        INSERT INTO calendar VALUES ('2026-03-01'), ('2026-03-02'), ('2026-03-03'), ('2026-03-04');
        INSERT INTO from_malta VALUES (4, '2026-03-01'), (9, '2026-03-01'), (4, '2026-03-02'), (4, '2026-03-04'), (9, '2026-03-04');
    """,
}

# For task 4.R: recursive queries. 1 is the top of a tree with four players, and 7, 8 and 9 have invited each other. In `pairs`, 1, 2 and 3 are connected, and so are 5 and 6.
INVITES = {
    "id": "invites",
    "tables": {
        "players": ["player_id INTEGER", "invited_by INTEGER"],
        "pairs": ["player_id INTEGER", "other INTEGER"],
    },
    "notes": {},
    "data": """
        INSERT INTO players VALUES (1, NULL), (2, 1), (3, 1), (4, 2), (5, 4), (7, 9), (8, 7), (9, 8);
        INSERT INTO pairs VALUES (1, 2), (2, 1), (2, 3), (3, 2), (5, 6), (6, 5);
    """,
}

# For task 4.A: an A/B test. Player 3 got both pages, 2 and 5 never came back (5 was only there before the test), and 4 came back too late.
ABTEST = {
    "id": "abtest",
    "tables": {
        "assigned": ["player_id INTEGER", "variant TEXT", "opened_at TIMESTAMP"],
        "test_groups": ["player_id INTEGER", "variant TEXT", "started_on DATE"],
        "visits": ["player_id INTEGER", "day DATE"],
    },
    "notes": {},
    "data": """
        INSERT INTO assigned VALUES (1, 'A', '2026-11-02 09:10'), (2, 'B', '2026-11-02 12:30'), (3, 'A', '2026-11-03 18:00'), (1, 'A', '2026-11-04 20:15'),
          (4, 'A', '2026-11-04 21:40'), (3, 'B', '2026-11-06 08:05'), (5, 'B', '2026-11-06 19:20'), (6, 'B', '2026-11-07 10:00'), (6, 'B', '2026-11-08 22:45');
        INSERT INTO test_groups VALUES (1, 'A', '2026-11-02'), (2, 'B', '2026-11-02'), (4, 'A', '2026-11-04'), (5, 'B', '2026-11-06'), (6, 'B', '2026-11-07');
        INSERT INTO visits VALUES (1, '2026-11-02'), (1, '2026-11-04'), (2, '2026-11-02'), (4, '2026-11-04'), (4, '2026-11-13'),
          (5, '2026-11-01'), (5, '2026-11-06'), (6, '2026-11-07'), (6, '2026-11-08'), (6, '2026-11-14');
    """,
}

# For task 4.N: from GGR to NGR. Player 7 has three rounds and two bonuses, Germany has two tax rates, and `two_rounds` shows why a ratio needs the sums.
REVENUE = {
    "id": "revenue",
    "tables": {
        "rounds": ["player_id INTEGER", "stake DECIMAL(10,2)", "payout DECIMAL(10,2)"],
        "bonuses": ["player_id INTEGER", "amount DECIMAL(10,2)"],
        "money": ["country TEXT", "month DATE", "ggr DECIMAL(10,2)"],
        "tax_rates": ["country TEXT", "rate DECIMAL(4,2)", "valid_from DATE", "valid_to DATE"],
        "two_rounds": ["game TEXT", "stake DECIMAL(10,2)", "payout DECIMAL(10,2)"],
    },
    "notes": {},
    "data": """
        INSERT INTO rounds VALUES (7, 10, 0), (7, 5, 10), (7, 20, 0);
        INSERT INTO bonuses VALUES (7, 5), (7, 10);
        INSERT INTO money VALUES ('Germany', '2026-09-01', 759), ('Germany', '2026-10-01', 1596), ('Malta', '2026-10-01', 658);
        INSERT INTO tax_rates VALUES ('Germany', 0.20, '2026-01-01', '2026-10-01'), ('Germany', 0.25, '2026-10-01', NULL), ('Malta', 0.05, '2026-01-01', NULL);
        INSERT INTO two_rounds VALUES ('Moon Mail', 1, 2), ('Moon Mail', 10, 0);
    """,
}
