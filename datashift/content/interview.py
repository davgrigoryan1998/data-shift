"""Live coding: the problems of a technical interview, in SQL and Python, at four companies that don't exist.

Every company has its own small data, so the player learns to read tables that they've never seen before, like in a real interview.

A problem:
  minutes   how long a good candidate needs for it. The clock on the page compares with this
  level     1 warm-up, 2 typical, 3 hard
  task      the task of the course that teaches the idea
  text      what the interviewer says
  asks      questions that a good candidate asks before they write. Each one: q, a (the interviewer's answer), and often a test:
              when   the situation, in a few words, for the report
              add    SQL that puts this situation into the data        (SQL problems)
              args   the arguments of the call, or a function that makes them  (Python problems)
              miss   what went wrong, if the player's answer fails here and nowhere else
  solution  one good answer. The expected results come from it, so nothing is written down twice
  why       how to think about it
  then      (question, answer): what the interviewer asks next
SQL problems also have `columns` (their names in the result) and `key` (the column that names a row).
Python problems have `call` (the function's name), `start` (its first line) and `examples` (arguments that the page shows).
"""
from __future__ import annotations

from ._md import md

COMPANIES = [
    {
        "id": "applebox", "name": "Applebox", "what": "An online shop for things that you don't need every day",
        "who": "nora", "person": "Nora Lindqvist", "role": "Analytics Lead",
        "hello": "Hi, I'm Nora. We sell lamps, backpacks and far too many notebooks. I'll show you some of our tables, and you help me with a few questions. Please think out loud!",
        "tables": {
            "customers": ["customer_id INTEGER", "name TEXT", "country TEXT", "signed_up DATE"],
            "orders": ["order_id INTEGER", "customer_id INTEGER", "ordered_at TIMESTAMP", "status TEXT"],
            "order_items": ["order_id INTEGER", "product TEXT", "quantity INTEGER", "price NUMERIC(8,2)"],
            "payments": ["payment_id INTEGER", "order_id INTEGER", "amount NUMERIC(8,2)"],
        },
        "notes": {"orders": "`status` is `paid`, `cancelled` or `refunded`.", "order_items": "`price` is for one piece.",
                  "payments": "Some customers pay in two parts."},
        "data": """
            INSERT INTO customers VALUES
              (1, 'Ana', 'PT', '2026-11-03'), (2, 'Bruno', 'PT', '2026-11-20'), (3, 'Chloe', 'FR', '2026-12-01'), (4, 'David', 'FR', '2026-12-15'),
              (5, 'Emma', 'DE', '2027-01-04'), (6, 'Felix', 'DE', '2027-01-09'), (7, 'Greta', 'DE', '2027-01-22'), (8, 'Hugo', 'FR', '2027-02-02'),
              (9, 'Iris', 'PT', '2027-02-14'), (10, 'Jan', 'DE', '2027-03-01');
            INSERT INTO orders VALUES
              (101, 1, '2026-11-05 10:12', 'paid'), (102, 1, '2026-11-28 18:40', 'paid'), (103, 2, '2026-12-02 09:05', 'paid'),
              (104, 3, '2026-12-08 14:30', 'paid'), (105, 2, '2026-12-19 20:11', 'cancelled'), (106, 3, '2027-01-05 11:45', 'paid'),
              (107, 5, '2027-01-06 08:20', 'paid'), (108, 6, '2027-01-10 16:55', 'paid'), (109, 4, '2027-01-17 12:00', 'refunded'),
              (110, 5, '2027-02-03 19:30', 'paid'), (111, 6, '2027-02-18 07:45', 'paid'), (112, 8, '2027-02-11 21:15', 'paid'),
              (113, 3, '2027-02-20 10:10', 'paid'), (114, 9, '2027-03-02 13:25', 'paid'), (115, 8, '2027-03-09 17:05', 'paid'),
              (116, 1, '2027-03-15 09:50', 'paid');
            INSERT INTO order_items VALUES
              (101, 'Backpack', 1, 60.00), (101, 'Notebook', 1, 4.00), (102, 'Water bottle', 4, 12.50), (103, 'Desk lamp', 1, 25.00),
              (104, 'Headphones', 1, 90.00), (105, 'Headphones', 2, 90.00), (106, 'Notebook', 2, 4.00), (106, 'Umbrella', 1, 18.00),
              (107, 'Backpack', 2, 60.00), (108, 'Umbrella', 1, 18.00), (108, 'Water bottle', 1, 12.50), (109, 'Backpack', 1, 60.00),
              (110, 'Notebook', 4, 4.00), (111, 'Desk lamp', 2, 25.00), (111, 'Umbrella', 2, 18.00), (112, 'Headphones', 1, 90.00),
              (112, 'Water bottle', 1, 12.50), (113, 'Water bottle', 1, 12.50), (114, 'Backpack', 1, 60.00), (115, 'Umbrella', 2, 18.00),
              (116, 'Desk lamp', 1, 25.00);
            INSERT INTO payments VALUES
              (1, 101, 64.00), (2, 102, 50.00), (3, 103, 25.00), (4, 104, 45.00), (5, 104, 45.00), (6, 106, 26.00), (7, 107, 60.00),
              (8, 107, 50.00), (9, 108, 30.50), (10, 110, 16.00), (11, 111, 50.00), (12, 111, 36.00), (13, 112, 102.50), (14, 113, 12.50),
              (15, 114, 60.00), (16, 115, 30.00), (17, 116, 25.00);
        """,
    },
    {
        "id": "hummi", "name": "Hummi", "what": "A music app for people who sing along",
        "who": "theo", "person": "Theo Marsh", "role": "Senior Data Engineer",
        "hello": "Hey, Theo here. We have songs, listeners, and a lot of plays. I care about how you get to an answer, so talk to me while you work. And ask me anything.",
        "tables": {
            "users": ["user_id INTEGER", "name TEXT", "plan TEXT", "signed_up DATE"],
            "songs": ["song_id INTEGER", "title TEXT", "artist TEXT", "seconds INTEGER"],
            "plays": ["play_id INTEGER", "user_id INTEGER", "song_id INTEGER", "played_at TIMESTAMP", "seconds_played INTEGER"],
        },
        "notes": {"plays": "One line for each time that somebody starts a song. `seconds_played` says how long they listened."},
        "data": """
            INSERT INTO users VALUES
              (1, 'Ada', 'free', '2026-12-01'), (2, 'Ben', 'premium', '2026-12-11'), (3, 'Cem', 'free', '2027-01-15'),
              (4, 'Dora', 'premium', '2027-01-30'), (5, 'Eli', 'free', '2027-02-14'), (6, 'Fay', 'premium', '2027-03-01');
            INSERT INTO songs VALUES
              (1, 'Paper Moon', 'The Lanterns', 201), (2, 'Night Bus', 'Kiro', 185), (3, 'Slow River', 'The Lanterns', 240),
              (4, 'Neon Garden', 'Mila Voss', 199), (5, 'Winter Coat', 'Kiro', 222), (6, 'Old Phone', 'Mila Voss', 178),
              (7, 'Tin Roof', 'Sunday Choir', 230);
            INSERT INTO plays VALUES
              (1, 1, 1, '2027-03-01 08:00', 201), (2, 1, 2, '2027-03-01 08:04', 185), (3, 1, 3, '2027-03-01 08:08', 12),
              (4, 1, 1, '2027-03-01 20:30', 201), (5, 1, 4, '2027-03-02 08:10', 199), (6, 1, 2, '2027-03-03 08:05', 20),
              (7, 1, 5, '2027-03-03 08:06', 222), (8, 1, 1, '2027-03-06 11:00', 201), (9, 1, 6, '2027-03-06 11:20', 178),
              (10, 1, 1, '2027-03-06 11:55', 90), (11, 2, 4, '2027-03-02 22:10', 199), (12, 2, 4, '2027-03-02 22:35', 199),
              (13, 2, 5, '2027-03-03 21:50', 222), (14, 2, 2, '2027-03-04 09:10', 185), (15, 2, 1, '2027-03-05 19:00', 15),
              (16, 2, 3, '2027-03-06 19:30', 240), (17, 3, 1, '2027-03-04 12:00', 201), (18, 3, 1, '2027-03-04 12:10', 8),
              (19, 3, 2, '2027-03-08 12:00', 185), (20, 3, 6, '2027-03-09 12:00', 25), (21, 4, 3, '2027-03-01 18:00', 240),
              (22, 4, 3, '2027-03-02 18:00', 240), (23, 4, 5, '2027-03-02 18:05', 222), (24, 4, 4, '2027-03-09 07:30', 199),
              (25, 4, 2, '2027-03-10 07:30', 185), (26, 4, 1, '2027-03-10 07:35', 201), (27, 5, 6, '2027-03-06 15:00', 178);
        """,
    },
    {
        "id": "kickaway", "name": "Kickaway", "what": "Electric scooters in three cities by the sea",
        "who": "ines", "person": "Ines Duarte", "role": "Data Platform Lead",
        "hello": "Hello, I'm Ines. Our scooters send us data all day long, and sometimes they send nonsense. Let's see how you deal with that.",
        "tables": {
            "scooters": ["scooter_id INTEGER", "city TEXT", "bought_on DATE"],
            "rides": ["ride_id INTEGER", "scooter_id INTEGER", "rider_id INTEGER", "started_at TIMESTAMP", "ended_at TIMESTAMP", "price NUMERIC(6,2)"],
            "status_log": ["scooter_id INTEGER", "status TEXT", "changed_at TIMESTAMP"],
        },
        "notes": {"rides": "`ended_at` is empty while somebody is still riding.",
                  "status_log": "One line each time that the status of a scooter changes: `ready`, `charging` or `broken`."},
        "data": """
            INSERT INTO scooters VALUES
              (1, 'Lisbon', '2026-05-01'), (2, 'Lisbon', '2026-05-01'), (3, 'Porto', '2026-06-15'), (4, 'Porto', '2026-06-15'),
              (5, 'Faro', '2026-09-01'), (6, 'Faro', '2026-09-01');
            INSERT INTO rides VALUES
              (1, 1, 10, '2027-03-05 08:00', '2027-03-05 08:12', 3.40), (2, 2, 11, '2027-03-05 08:05', '2027-03-05 08:25', 5.00),
              (3, 3, 12, '2027-03-05 08:10', '2027-03-05 08:30', 5.00), (4, 1, 13, '2027-03-05 12:20', '2027-03-05 12:35', 4.00),
              (5, 1, 13, '2027-03-05 12:20', '2027-03-05 12:35', 4.00), (6, 4, 14, '2027-03-06 10:00', '2027-03-06 10:40', 9.00),
              (7, 2, 10, '2027-03-06 10:15', '2027-03-06 10:30', 4.00), (8, 3, 15, '2027-03-06 10:20', '2027-03-06 10:50', 7.00),
              (9, 2, 11, '2027-03-06 10:25', '2027-03-06 10:45', 5.00), (10, 1, 12, '2027-03-07 14:00', '2027-03-07 14:20', 5.00),
              (11, 4, 15, '2027-03-07 15:00', '2027-03-07 15:10', 3.00), (12, 4, 15, '2027-03-07 15:00', '2027-03-07 15:10', 3.00),
              (13, 4, 15, '2027-03-07 15:00', '2027-03-07 15:10', 3.00), (14, 3, 10, '2027-03-08 09:00', '2027-03-08 09:30', 7.00),
              (15, 1, 11, '2027-03-08 09:10', '2027-03-08 09:25', 4.00), (16, 2, 14, '2027-03-08 18:00', NULL, NULL);
            INSERT INTO status_log VALUES
              (1, 'ready', '2027-03-01 08:00'), (2, 'ready', '2027-03-01 08:00'), (3, 'ready', '2027-03-01 08:00'), (4, 'ready', '2027-03-01 08:00'),
              (6, 'ready', '2027-03-01 08:00'), (5, 'broken', '2027-03-02 10:00'), (5, 'ready', '2027-03-04 15:00'), (1, 'charging', '2027-03-04 22:00'),
              (1, 'ready', '2027-03-05 06:00'), (3, 'broken', '2027-03-06 11:00'), (3, 'ready', '2027-03-07 09:00'), (5, 'broken', '2027-03-08 12:00'),
              (2, 'broken', '2027-03-08 18:30'), (3, 'charging', '2027-03-08 20:00'), (4, 'charging', '2027-03-08 21:00'), (4, 'ready', '2027-03-08 23:00');
        """,
    },
    {
        "id": "fennbank", "name": "Fennbank", "what": "A small bank that wants to know everything twice",
        "who": "marek", "person": "Marek Toman", "role": "Head of Data Engineering",
        "hello": "Good morning, I'm Marek. In a bank, a wrong number is worse than no number. So take a moment, ask your questions, and then write.",
        "tables": {
            "accounts": ["account_id INTEGER", "owner TEXT", "opened_on DATE"],
            "transactions": ["tx_id INTEGER", "account_id INTEGER", "booked_at TIMESTAMP", "amount NUMERIC(10,2)"],
            "transfers": ["transfer_id INTEGER", "account_id INTEGER", "sent_on DATE", "amount NUMERIC(10,2)", "currency TEXT"],
            "rates": ["currency TEXT", "valid_from DATE", "rate NUMERIC(10,4)"],
            "employees": ["employee_id INTEGER", "name TEXT", "team TEXT", "salary INTEGER", "manager_id INTEGER"],
        },
        "notes": {"transactions": "Always in euros. Money that goes out has a minus.", "transfers": "Money sent to other countries, in their currency.",
                  "rates": "How many euros you get for one dollar, one pound and so on. A rate is valid from this day on, until there's a newer one.",
                  "employees": "`manager_id` is the `employee_id` of the boss."},
        "data": """
            INSERT INTO accounts VALUES (1, 'Novak', '2026-01-10'), (2, 'Svoboda', '2026-03-22'), (3, 'Dvorak', '2026-07-05'), (4, 'Cerny', '2027-02-01');
            INSERT INTO transactions VALUES
              (1, 1, '2027-02-01 09:00', 1000.00), (2, 1, '2027-02-03 12:30', -45.50), (3, 1, '2027-02-03 12:34', -20.00), (4, 1, '2027-02-03 12:39', -80.00),
              (5, 1, '2027-02-15 08:00', -300.00), (6, 2, '2027-02-01 10:00', 500.00), (7, 2, '2027-02-05 17:00', -60.00), (8, 2, '2027-02-05 17:06', -60.00),
              (9, 2, '2027-02-05 17:30', -60.00), (10, 3, '2027-02-02 11:00', 250.00), (11, 3, '2027-02-02 11:02', 100.00), (12, 3, '2027-02-02 11:05', 75.00),
              (13, 3, '2027-02-20 14:00', -400.00), (14, 4, '2027-02-10 08:00', 80.00), (15, 4, '2027-02-10 22:58', -10.00), (16, 4, '2027-02-10 23:59', -15.00),
              (17, 4, '2027-02-11 00:03', -12.00), (18, 4, '2027-02-11 00:08', -9.00);
            INSERT INTO transfers VALUES
              (1, 1, '2027-01-10', 100.00, 'USD'), (2, 1, '2027-02-10', 100.00, 'USD'), (3, 1, '2027-02-12', 50.00, 'EUR'), (4, 2, '2027-01-20', 5000.00, 'CZK'),
              (5, 2, '2027-03-02', 2000.00, 'CZK'), (6, 3, '2027-02-28', 80.00, 'GBP'), (7, 3, '2027-03-05', 80.00, 'GBP');
            INSERT INTO rates VALUES
              ('USD', '2027-01-01', 0.90), ('USD', '2027-02-01', 0.92), ('USD', '2027-03-01', 0.91), ('CZK', '2027-01-01', 0.040), ('CZK', '2027-03-01', 0.041),
              ('GBP', '2027-01-01', 1.15), ('GBP', '2027-03-03', 1.20);
            INSERT INTO employees VALUES
              (1, 'Vera', 'Board', 9800, NULL), (2, 'Karel', 'Data', 7200, 1), (3, 'Olga', 'Payments', 7600, 1), (4, 'Petr', 'Data', 5400, 2),
              (5, 'Jana', 'Data', 7500, 2), (6, 'Tomas', 'Payments', 5200, 3), (7, 'Lucie', 'Payments', 7700, 3), (8, 'Milan', 'Data', 4300, 4),
              (9, 'Eva', 'Data', 4300, 4), (10, 'Adam', 'Payments', 3900, 6);
        """,
    },
]


# ---------------------------------------------------------------- SQL

SQL = [
    # ------------------------------------------------ Applebox
    {
        "id": "ab-never", "company": "applebox", "title": "They never bought anything", "minutes": 4, "level": 1, "pattern": "Rows without a partner", "task": "1.S3",
        "text": "Some people make an account and then never order. Which customers have **no order at all**?",
        "columns": ["customer_id", "name"], "key": "customer_id",
        "asks": [
            {"q": "Is `customer_id` always filled in, in `orders`?", "a": "Good that you ask. No. People can order as a guest, and then it's empty.",
             "when": "An order from a guest, without a `customer_id`",
             "add": "INSERT INTO orders VALUES (201, NULL, '2027-03-16 10:00', 'paid')",
             "miss": "`NOT IN` finds nobody as soon as there's one NULL in its list. Use a `LEFT JOIN … IS NULL` or `NOT EXISTS`."},
            {"q": "What about somebody who only has a cancelled order?", "a": "They did order something. So they don't belong in this list.",
             "when": "A customer with only a cancelled order",
             "add": "INSERT INTO orders VALUES (202, 7, '2027-03-16 11:00', 'cancelled')",
             "miss": "This customer has ordered something. The status doesn't matter here."},
        ],
        "solution": """
            SELECT c.customer_id, c.name
            FROM customers c
            LEFT JOIN orders o ON o.customer_id = c.customer_id
            WHERE o.order_id IS NULL
        """,
        "why": "A `LEFT JOIN` keeps every customer. Where there's no order, all columns of `orders` are NULL, and those are the lines that you want. This is called an **anti-join**. `NOT EXISTS` does the same.",
        "then": ("Why is `NOT IN (SELECT customer_id FROM orders)` dangerous?",
                 "Because one NULL in the list is enough, and the query gives back nothing at all. For SQL, \"7 is not NULL\" is unknown, and not true."),
    },
    {
        "id": "ab-spent", "company": "applebox", "title": "Our best customers", "minutes": 5, "level": 1, "pattern": "Group and filter", "task": "1.S2",
        "text": "Which customers have spent **more than 100 euros**? Only paid orders count.",
        "columns": ["customer_id", "spent"], "key": "customer_id",
        "asks": [
            {"q": "Is `price` for one piece, or for the whole line?", "a": "For one piece. Four bottles for 12.50 are 50 euros."},
            {"q": "Is somebody with exactly 100 euros in the list?", "a": "No. More than 100.",
             "when": "A customer with exactly 100 euros",
             "add": "INSERT INTO orders VALUES (203, 7, '2027-03-16 12:00', 'paid'); INSERT INTO order_items VALUES (203, 'Desk lamp', 4, 25.00)",
             "miss": "It should be more than 100, so `>` and not `>=`."},
        ],
        "solution": """
            SELECT o.customer_id, sum(i.quantity * i.price) AS spent
            FROM orders o
            JOIN order_items i ON i.order_id = o.order_id
            WHERE o.status = 'paid'
            GROUP BY o.customer_id
            HAVING sum(i.quantity * i.price) > 100
        """,
        "why": "`WHERE` looks at single lines, before they're grouped: that's the place for the status. `HAVING` looks at the finished groups: that's the place for the sum.",
        "then": ("Could you write `HAVING spent > 100`?",
                 "Not in Postgres: it works out `HAVING` before the names in `SELECT` exist. Some other databases, like MySQL and DuckDB, allow it. Repeating the sum works everywhere."),
    },
    {
        "id": "ab-growth", "company": "applebox", "title": "Month after month", "minutes": 7, "level": 2, "pattern": "Compare with the line before", "task": "1.8",
        "text": ("For each month: how much money did we make with paid orders, and by **how many percent** did it change against the month before?\n\n"
                 "Give the month as its first day, like `2027-01-01`, and the change with one decimal."),
        "columns": ["month", "revenue", "change_pct"], "key": "month",
        "asks": [
            {"q": "What should the first month show?", "a": "NULL. There's nothing to compare it with."},
            {"q": "Is there more than one year in the data?", "a": "Yes. We're not that new.",
             "when": "Orders from March of two different years",
             "add": "INSERT INTO orders VALUES (204, 1, '2026-03-10 09:00', 'paid'); INSERT INTO order_items VALUES (204, 'Backpack', 1, 60.00)",
             "miss": "March 2026 and March 2027 are two different months. `date_trunc('month', …)` keeps the year, and `extract(month from …)` loses it."},
        ],
        "solution": """
            WITH monthly AS (
              SELECT date_trunc('month', o.ordered_at)::date AS month,
                     sum(i.quantity * i.price) AS revenue
              FROM orders o
              JOIN order_items i ON i.order_id = o.order_id
              WHERE o.status = 'paid'
              GROUP BY 1
            ), compared AS (
              SELECT month, revenue, lag(revenue) OVER (ORDER BY month) AS before
              FROM monthly
            )
            SELECT month, revenue, round(100.0 * (revenue - before) / before, 1) AS change_pct
            FROM compared
        """,
        "why": "Two steps: first one line for each month, then `lag()` brings the number of the line before next to it. The change is always divided by the **old** value.",
        "then": ("And if there was a month without any order?",
                 "Then `lag()` would take the month before that one, and the change would be wrong. First make a list of all months with `generate_series`, and join the revenue to it."),
    },
    {
        "id": "ab-top", "company": "applebox", "title": "The favourite of every country", "minutes": 8, "level": 2, "pattern": "Top of each group", "task": "1.8",
        "text": "What's the **best-selling product in each country**? Count the pieces, not the money. Only paid orders count.",
        "columns": ["country", "product", "pieces"], "key": "country",
        "asks": [
            {"q": "What if two products have the same number of pieces?", "a": "Then show me both.",
             "when": "Two favourites with the same number of pieces",
             "add": "INSERT INTO orders VALUES (206, 5, '2027-03-16 13:00', 'paid'); INSERT INTO order_items VALUES (206, 'Umbrella', 1, 18.00)",
             "miss": "`ROW_NUMBER` picks one of them by chance. `RANK` gives both of them the 1."},
            {"q": "Do cancelled orders count?", "a": "No. Nobody got those things.",
             "when": "A big order that was cancelled",
             "add": "INSERT INTO orders VALUES (205, 2, '2027-03-16 14:00', 'cancelled'); INSERT INTO order_items VALUES (205, 'Headphones', 9, 90.00)",
             "miss": "Only paid orders count: `WHERE status = 'paid'`."},
        ],
        "solution": """
            WITH sold AS (
              SELECT c.country, i.product, sum(i.quantity) AS pieces
              FROM orders o
              JOIN customers c ON c.customer_id = o.customer_id
              JOIN order_items i ON i.order_id = o.order_id
              WHERE o.status = 'paid'
              GROUP BY c.country, i.product
            ), ranked AS (
              SELECT *, rank() OVER (PARTITION BY country ORDER BY pieces DESC) AS place
              FROM sold
            )
            SELECT country, product, pieces
            FROM ranked
            WHERE place = 1
        """,
        "why": "\"The top … of each …\" is one of the most frequent patterns in interviews: first group, then `RANK() OVER (PARTITION BY …)`, then keep place 1. You need the second step because `WHERE` can't see a window function of the same `SELECT`.",
        "then": ("What's the difference between RANK, DENSE_RANK and ROW_NUMBER?",
                 "For the points 10, 10, 8: `RANK` gives 1, 1, 3. `DENSE_RANK` gives 1, 1, 2. `ROW_NUMBER` gives 1, 2, 3, and which 10 comes first is chance."),
    },
    {
        "id": "ab-missing", "company": "applebox", "title": "The missing money", "minutes": 9, "level": 2, "pattern": "Join without doubling", "task": "1.7",
        "text": ("For some paid orders, the payments don't add up to the price of the order. **Which orders are these**, what did they cost (`ordered`), and how much was paid (`paid`)?"),
        "columns": ["order_id", "ordered", "paid"], "key": "order_id",
        "asks": [
            {"q": "Can one order have more than one payment?", "a": "Yes. Some people pay in two parts. And of course, an order can have more than one product."},
            {"q": "What if there's no payment at all?", "a": "That's the worst case! Then `paid` is 0, and I want to see the order.",
             "when": "A paid order without any payment",
             "add": "INSERT INTO orders VALUES (207, 9, '2027-03-16 15:00', 'paid'); INSERT INTO order_items VALUES (207, 'Umbrella', 1, 18.00)",
             "miss": "A normal `JOIN` loses this order. Take a `LEFT JOIN`, and `coalesce(…, 0)`, because `18 <> NULL` isn't true."},
        ],
        "solution": """
            WITH cost AS (
              SELECT order_id, sum(quantity * price) AS ordered
              FROM order_items GROUP BY order_id
            ), money AS (
              SELECT order_id, sum(amount) AS paid
              FROM payments GROUP BY order_id
            )
            SELECT o.order_id, c.ordered, coalesce(m.paid, 0) AS paid
            FROM orders o
            JOIN cost c ON c.order_id = o.order_id
            LEFT JOIN money m ON m.order_id = o.order_id
            WHERE o.status = 'paid' AND c.ordered <> coalesce(m.paid, 0)
        """,
        "why": "If you join products and payments directly, an order with two payments counts its products twice. This is the **fan-out** trap. So first make one line for each order in both tables, and join after that.",
        "then": ("How would you notice a fan-out if nobody told you?",
                 "Count the lines before and after each join. If a join on `order_id` gives you more lines than orders, something was doubled. A sum that's suddenly higher is the second sign."),
    },
    {
        "id": "ab-return", "company": "applebox", "title": "Do they come back?", "minutes": 12, "level": 3, "pattern": "Cohorts", "task": "4.4",
        "text": ("For each country: how many customers have bought something (`buyers`), and how many of them **bought again within 30 days** of their first order (`came_back`)?\n\n"
                 "Only paid orders count. Give the share in percent, too, with one decimal (`pct`)."),
        "columns": ["country", "buyers", "came_back", "pct"], "key": "country",
        "asks": [
            {"q": "Are exactly 30 days still inside?", "a": "Yes. Up to 30 days, and 30 is fine.",
             "when": "A second order after exactly 30 days",
             "add": "INSERT INTO orders VALUES (208, 10, '2027-03-01 10:00', 'paid'), (209, 10, '2027-03-31 10:00', 'paid')",
             "miss": "30 days are still inside: `<=` and not `<`."},
            {"q": "What if somebody's very first order was cancelled?", "a": "Then it doesn't count. Start with the first paid one.",
             "when": "A first order that was cancelled",
             "add": "INSERT INTO orders VALUES (210, 7, '2027-01-02 10:00', 'cancelled'), (211, 7, '2027-02-20 10:00', 'paid'), (212, 7, '2027-03-10 10:00', 'paid')",
             "miss": "The 30 days start with the first **paid** order. Filter by status before you look for the first one."},
        ],
        "solution": """
            WITH paid AS (
              SELECT customer_id, ordered_at,
                     min(ordered_at) OVER (PARTITION BY customer_id) AS first_at
              FROM orders
              WHERE status = 'paid'
            ), buyers AS (
              SELECT customer_id,
                     bool_or(ordered_at > first_at
                             AND ordered_at <= first_at + interval '30 days') AS again
              FROM paid
              GROUP BY customer_id
            )
            SELECT c.country, count(*) AS buyers,
                   count(*) FILTER (WHERE b.again) AS came_back,
                   round(100.0 * count(*) FILTER (WHERE b.again) / count(*), 1) AS pct
            FROM buyers b
            JOIN customers c ON c.customer_id = b.customer_id
            GROUP BY c.country
        """,
        "why": "First find the start of each customer, then ask one yes-or-no question for each customer, and only then count by country. With one line for each customer, nothing can be counted twice.",
        "then": ("March isn't over yet. What's wrong with comparing the customers of March with those of January?",
                 "The customers of March didn't have 30 days yet, so their share is too low. Leave out everybody whose first order is less than 30 days ago."),
    },
    # ------------------------------------------------ Hummi
    {
        "id": "hu-plays", "company": "hummi", "title": "Every song counts", "minutes": 4, "level": 1, "pattern": "Count with zeros", "task": "1.S3",
        "text": "How often was **each song** played? Songs that nobody has played should be there too, with 0.",
        "columns": ["song_id", "title", "plays"], "key": "song_id",
        "asks": [
            {"q": "Does it count if somebody stops after five seconds?", "a": "For this list, yes. Count every line."},
            {"q": "Can two songs have the same title?", "a": "Oh yes, that happens all the time.",
             "when": "Two songs with the same title",
             "add": "INSERT INTO songs VALUES (8, 'Night Bus', 'Sunday Choir', 190); INSERT INTO plays VALUES (30, 6, 8, '2027-03-10 09:00', 190)",
             "miss": "They're two different songs. Group by `song_id`, not only by the title."},
        ],
        "solution": """
            SELECT s.song_id, s.title, count(p.play_id) AS plays
            FROM songs s
            LEFT JOIN plays p ON p.song_id = s.song_id
            GROUP BY s.song_id, s.title
        """,
        "why": "Start with the table that must be complete, and `LEFT JOIN` the other one. Then count a column of the second table: `count(p.play_id)` leaves out NULL. `count(*)` counts lines, and a song without plays has one line.",
        "then": ("What's the difference between COUNT(*), COUNT(x) and COUNT(DISTINCT x)?",
                 "`COUNT(*)` counts lines. `COUNT(x)` counts the lines where x isn't NULL. `COUNT(DISTINCT x)` counts how many different values there are, also without NULL."),
    },
    {
        "id": "hu-skips", "company": "hummi", "title": "Next, please", "minutes": 6, "level": 1, "pattern": "A share in percent", "task": "4.2",
        "text": ("When somebody stops a song after **less than 30 seconds**, we call it a skip.\n\n"
                 "For each artist: how many plays do they have, and how many percent of them are skips? One decimal, please. Leave out artists who were never played."),
        "columns": ["artist", "plays", "skip_pct"], "key": "artist",
        "asks": [
            {"q": "Are exactly 30 seconds a skip?", "a": "No. Less than 30.",
             "when": "A play of exactly 30 seconds",
             "add": "INSERT INTO plays VALUES (30, 6, 2, '2027-03-10 09:00', 30)",
             "miss": "30 seconds aren't a skip: `< 30` and not `<= 30`."},
            {"q": "Can `seconds_played` be empty?", "a": "Yes, when the app crashes. Then forget this play completely.",
             "when": "A play where the app crashed",
             "add": "INSERT INTO plays VALUES (31, 6, 5, '2027-03-10 09:10', NULL)",
             "miss": "`seconds_played` is NULL here. It isn't a skip, and it shouldn't be in the number of plays either."},
        ],
        "solution": """
            SELECT s.artist, count(*) AS plays,
                   round(100.0 * count(*) FILTER (WHERE p.seconds_played < 30) / count(*), 1) AS skip_pct
            FROM plays p
            JOIN songs s ON s.song_id = p.song_id
            WHERE p.seconds_played IS NOT NULL
            GROUP BY s.artist
        """,
        "why": "Count the skips and all plays in the same group, and divide. `100.0` and not `100`: in Postgres, a whole number divided by a whole number loses everything after the point, so `1 / 8` is 0.",
        "then": ("How would you write this without FILTER?",
                 "`sum(CASE WHEN p.seconds_played < 30 THEN 1 ELSE 0 END)`. It works in every database. `FILTER` is easier to read, but not every database has it."),
    },
    {
        "id": "hu-last", "company": "hummi", "title": "The last song", "minutes": 7, "level": 2, "pattern": "The newest line of each group", "task": "2.5",
        "text": "What did **each user listen to last**, and when? People who have never listened to anything don't have to be there.",
        "columns": ["user_id", "title", "played_at"], "key": "user_id",
        "asks": [
            {"q": "Can one user have two plays at the same moment?", "a": "Yes, with a phone and a laptop. Then take the one with the higher `play_id`.",
             "when": "Two plays at the same moment",
             "add": "INSERT INTO plays VALUES (32, 5, 2, '2027-03-06 15:00', 60), (31, 4, 6, '2027-03-10 07:35', 60)",
             "miss": "Your query needs a second rule: `ORDER BY played_at DESC, play_id DESC`. Without it, it's chance, or you get both."},
        ],
        "solution": """
            WITH numbered AS (
              SELECT user_id, song_id, played_at,
                     row_number() OVER (PARTITION BY user_id
                                        ORDER BY played_at DESC, play_id DESC) AS n
              FROM plays
            )
            SELECT n.user_id, s.title, n.played_at
            FROM numbered n
            JOIN songs s ON s.song_id = n.song_id
            WHERE n.n = 1
        """,
        "why": "`max(played_at)` tells you when, but not which song. `ROW_NUMBER` puts the lines of each user in order, and you keep number 1 with all its columns. Data engineers use the same query to remove old versions of a row.",
        "then": ("Do you know a shorter way in Postgres?",
                 "`SELECT DISTINCT ON (user_id) … ORDER BY user_id, played_at DESC, play_id DESC`. It keeps the first line for each user. It's very practical, but it only works in Postgres and a few other databases."),
    },
    {
        "id": "hu-average", "company": "hummi", "title": "A calmer line", "minutes": 12, "level": 3, "pattern": "Days without data", "task": "4.3",
        "text": ("For **every day from 1 to 10 March 2027**: how many different people listened to music? And what's the average over this day and the six days before it, with one decimal (`avg_7d`)?\n\n"
                 "For the first days, take the average of the days that are there. Start with 1 March."),
        "columns": ["day", "listeners", "avg_7d"], "key": "day",
        "asks": [
            {"q": "What if nobody listens on a day?", "a": "Then it's 0, and the day must be there. It also counts for the average.",
             "when": "One more day without any play",
             "add": "DELETE FROM plays WHERE played_at::date = '2027-03-05'",
             "miss": "Days without plays must be there with 0. Make a list of all days first, with `generate_series`."},
            {"q": "Does somebody with five plays on one day count five times?", "a": "No. One person is one listener."},
        ],
        "solution": """
            WITH days AS (
              SELECT d::date AS day
              FROM generate_series(timestamp '2027-03-01', timestamp '2027-03-10',
                                   interval '1 day') AS g(d)
            ), daily AS (
              SELECT days.day, count(DISTINCT p.user_id) AS listeners
              FROM days
              LEFT JOIN plays p ON p.played_at::date = days.day
              GROUP BY days.day
            )
            SELECT day, listeners,
                   round(avg(listeners) OVER (ORDER BY day
                         ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 1) AS avg_7d
            FROM daily
        """,
        "why": "\"The last seven **lines**\" are only \"the last seven **days**\" if no day is missing. So the list of days comes first, then the count, and the window function at the end.",
        "then": ("Why isn't this number the same as the number of different listeners in seven days?",
                 "The average counts a person on every day again. For different people in seven days, you must count `DISTINCT user_id` over the whole week, and you can't get this number from the daily numbers."),
    },
    {
        "id": "hu-streak", "company": "hummi", "title": "Day after day", "minutes": 12, "level": 3, "pattern": "Gaps and islands", "task": "4.3",
        "text": "What's the **longest streak** of every user: the most days in a row on which they listened to something?",
        "columns": ["user_id", "days"], "key": "user_id",
        "asks": [
            {"q": "Two songs on the same day are still one day, right?", "a": "Right."},
            {"q": "Does a streak go on into the next month?", "a": "Of course. 28 February and 1 March are two days in a row.",
             "when": "A streak over the end of a month",
             "add": ("INSERT INTO plays VALUES (40, 6, 1, '2027-02-27 10:00', 201), (41, 6, 1, '2027-02-28 10:00', 201), "
                     "(42, 6, 1, '2027-03-01 10:00', 201), (43, 6, 1, '2027-03-02 10:00', 201)"),
             "miss": "Work with whole dates. The number of the day jumps from 28 to 1 when a new month starts."},
        ],
        "solution": """
            WITH days AS (
              SELECT DISTINCT user_id, played_at::date AS day
              FROM plays
            ), islands AS (
              SELECT user_id, day,
                     day - row_number() OVER (PARTITION BY user_id ORDER BY day)::int AS island
              FROM days
            ), streaks AS (
              SELECT user_id, island, count(*) AS days
              FROM islands
              GROUP BY user_id, island
            )
            SELECT user_id, max(days) AS days
            FROM streaks
            GROUP BY user_id
        """,
        "why": "The trick: take the number of the line away from the date. While the days follow each other, both grow by one, so the result **stays the same**. After a gap, it's a new date. So each streak has a date of its own, and you can group by it.",
        "then": ("Can you do it without this trick?",
                 "Yes: `lag(day)` finds the day before. If it isn't yesterday, a new streak begins (1, otherwise 0). A running total of these ones gives each streak a number."),
    },
    {
        "id": "hu-sessions", "company": "hummi", "title": "One sitting", "minutes": 12, "level": 3, "pattern": "Sessions", "task": "11.6",
        "text": ("When somebody starts the next song **more than 30 minutes** after the start of the one before, we say that a new session begins.\n\n"
                 "How many sessions does each user have?"),
        "columns": ["user_id", "sessions"], "key": "user_id",
        "asks": [
            {"q": "And after exactly 30 minutes?", "a": "Still the same session.",
             "when": "Exactly 30 minutes between two songs",
             "add": "INSERT INTO plays VALUES (33, 5, 1, '2027-03-06 15:30', 201)",
             "miss": "30 minutes are still the same session: `>` and not `>=`."},
            {"q": "Does midnight end a session?", "a": "No. Our best customers don't look at the clock.",
             "when": "A session that goes on after midnight",
             "add": "INSERT INTO plays VALUES (34, 3, 1, '2027-03-09 23:50', 201), (35, 3, 2, '2027-03-10 00:05', 185)",
             "miss": "Look for the song before with `PARTITION BY user_id` only, and not by day."},
        ],
        "solution": """
            WITH steps AS (
              SELECT user_id, played_at,
                     lag(played_at) OVER (PARTITION BY user_id ORDER BY played_at) AS before
              FROM plays
            )
            SELECT user_id, count(*) AS sessions
            FROM steps
            WHERE before IS NULL OR played_at - before > interval '30 minutes'
            GROUP BY user_id
        """,
        "why": "Every session has exactly one first song. So you don't have to build the sessions, only to count their first songs: there's no song before, or it's too long ago.",
        "then": ("And if I want to know how long each session is?",
                 "Then each play needs the number of its session: a running total, `sum(CASE WHEN it is a first song THEN 1 ELSE 0 END) OVER (PARTITION BY user_id ORDER BY played_at)`. After that, group by user and number, and take the first and last time."),
    },
    # ------------------------------------------------ Kickaway
    {
        "id": "ki-doubles", "company": "kickaway", "title": "Twice in the table", "minutes": 4, "level": 1, "pattern": "Find doubles", "task": "2.5",
        "text": ("Our app sometimes sends a ride twice. The copy gets its own `ride_id`, but rider, scooter and start are the same.\n\n"
                 "Find these rides. How many **times** is each one there?"),
        "columns": ["rider_id", "scooter_id", "started_at", "times"], "key": "rider_id",
        "asks": [
            {"q": "Can somebody take the same scooter twice on one day?", "a": "Sure. That's not a mistake.",
             "when": "The same rider on the same scooter, an hour later",
             "add": "INSERT INTO rides VALUES (17, 3, 10, '2027-03-08 10:30', '2027-03-08 10:40', 3.00)",
             "miss": "These are two real rides. Compare the whole start time, not only the day."},
        ],
        "solution": """
            SELECT rider_id, scooter_id, started_at, count(*) AS times
            FROM rides
            GROUP BY rider_id, scooter_id, started_at
            HAVING count(*) > 1
        """,
        "why": "Group by everything that makes a ride the same ride, and keep the groups with more than one line. This is also the first query to run on every new table: is the key really unique?",
        "then": ("How do you delete the copies, and keep one of each?",
                 "Give the lines of each group a number with `ROW_NUMBER() OVER (PARTITION BY rider_id, scooter_id, started_at ORDER BY ride_id)`, and delete everything with a number above 1. Look at these lines with a `SELECT` first."),
    },
    {
        "id": "ki-weekend", "company": "kickaway", "title": "Work or beach?", "minutes": 6, "level": 1, "pattern": "Count in columns", "task": "4.2",
        "text": ("For each city: how many rides start on a **weekday** (Monday to Friday), and how many on the **weekend**?\n\n"
                 "I want one line for each city, also for cities without any rides."),
        "columns": ["city", "weekday_rides", "weekend_rides"], "key": "city",
        "asks": [
            {"q": "Should I leave out the double rides?", "a": "Not today. Count every line."},
            {"q": "What if a ride starts on Sunday and ends on Monday?", "a": "The start counts.",
             "when": "A ride from Sunday night to Monday",
             "add": "INSERT INTO rides VALUES (18, 5, 20, '2027-03-07 23:50', '2027-03-08 00:10', 5.00)",
             "miss": "The start counts, so look at `started_at`. And Sunday belongs to the weekend: it's 7 in `isodow`, but 0 in `dow`."},
        ],
        "solution": """
            SELECT s.city,
                   count(*) FILTER (WHERE extract(isodow FROM r.started_at) < 6) AS weekday_rides,
                   count(*) FILTER (WHERE extract(isodow FROM r.started_at) >= 6) AS weekend_rides
            FROM scooters s
            LEFT JOIN rides r ON r.scooter_id = s.scooter_id
            GROUP BY s.city
        """,
        "why": "You count the same lines twice, each time with another condition. Many people call this a **pivot**: values from lines become columns. In `isodow`, Monday is 1 and Sunday is 7.",
        "then": ("Why does this count 0 for Faro, although the LEFT JOIN gives it a line?",
                 "In this line, `started_at` is NULL. Then the condition is unknown, and `FILTER` only lets lines through where it's true."),
    },
    {
        "id": "ki-status", "company": "kickaway", "title": "Right now", "minutes": 7, "level": 2, "pattern": "The newest line of each group", "task": "2.5",
        "text": "How many scooters are `ready`, how many are `charging`, and how many are `broken` **at the moment**?",
        "columns": ["status", "scooters"], "key": "status",
        "asks": [
            {"q": "Are the lines in `status_log` in the right order?", "a": "Not always. A scooter without internet sends its lines later. `changed_at` is right.",
             "when": "A line that arrived much too late",
             "add": "INSERT INTO status_log VALUES (6, 'broken', '2027-02-20 10:00'), (6, 'broken', '2027-02-21 10:00')",
             "miss": "The last line in the table isn't always the newest one. Go by `changed_at`."},
            {"q": "What about a new scooter without any line?", "a": "Leave it out. It's still in its box.",
             "when": "A new scooter without a status",
             "add": "INSERT INTO scooters VALUES (7, 'Faro', '2027-03-08')",
             "miss": "This scooter has no status, so it shouldn't be in the result."},
        ],
        "solution": """
            WITH numbered AS (
              SELECT scooter_id, status,
                     row_number() OVER (PARTITION BY scooter_id
                                        ORDER BY changed_at DESC) AS n
              FROM status_log
            )
            SELECT status, count(*) AS scooters
            FROM numbered
            WHERE n = 1
            GROUP BY status
        """,
        "why": "Two questions in one: first \"what's the newest line of each scooter?\", then \"how many of each kind?\". If you group too early, you count the past, too.",
        "then": ("The table has 500 million lines. How do you make this fast?",
                 "Keep a small second table with only the current status, and update it with every new line. Or, in Postgres, an index on `(scooter_id, changed_at DESC)`. In a warehouse, partitions by day don't help much here, because the newest line of a scooter can be old."),
    },
    {
        "id": "ki-broken", "company": "kickaway", "title": "Out of order", "minutes": 9, "level": 2, "pattern": "From one status to the next", "task": "1.8",
        "text": ("How many **hours was each scooter broken**? A status is true until the next line of the same scooter.\n\n"
                 "I made this copy of the data on 10 March 2027 at 00:00. If a scooter is still broken, count until then. Leave out scooters that were never broken."),
        "columns": ["scooter_id", "hours"], "key": "scooter_id",
        "asks": [
            {"q": "Can the same status come twice in a row?", "a": "Yes. Then nothing has changed, and it's still broken.",
             "when": "`broken` twice in a row",
             "add": "INSERT INTO status_log VALUES (2, 'broken', '2027-03-09 06:00')",
             "miss": "Each `broken` ends with the **next** line, no matter what it says. Then no hour is counted twice."},
            {"q": "How exact do you need the hours?", "a": "Half an hour matters: 29.5 is right, and 29 isn't."},
        ],
        "solution": """
            WITH steps AS (
              SELECT scooter_id, status, changed_at,
                     coalesce(lead(changed_at) OVER (PARTITION BY scooter_id ORDER BY changed_at),
                              timestamp '2027-03-10 00:00') AS until
              FROM status_log
            )
            SELECT scooter_id, sum(extract(epoch FROM until - changed_at)) / 3600.0 AS hours
            FROM steps
            WHERE status = 'broken'
            GROUP BY scooter_id
        """,
        "why": "The log only says when something begins. `lead()` brings the next line next to it, and that's the end. For the last line there's no next one, so `coalesce` puts in the time of the copy. Filter by status only **after** `lead()`.",
        "then": ("What happens if you write WHERE status = 'broken' in the first step?",
                 "Then `lead()` only sees the broken lines, and jumps to the next time that it broke. All the hours in between would count as broken, too."),
    },
    {
        "id": "ki-overlap", "company": "kickaway", "title": "Two riders, one scooter", "minutes": 10, "level": 3, "pattern": "Times that overlap", "task": "7.4",
        "text": ("Nobody can ride a scooter that somebody else is riding. But our data says so! Find all **pairs of rides on the same scooter that overlap**.\n\n"
                 "Show each pair once, with the smaller `ride_id` in `ride_a`. The double rides from our app are such pairs, too."),
        "columns": ["ride_a", "ride_b"], "key": "ride_a",
        "asks": [
            {"q": "One ride ends at 10:20, and the next one starts at 10:20. Is that an overlap?", "a": "No, that's fine. That was just quick.",
             "when": "A ride that starts when another one ends",
             "add": ("INSERT INTO rides VALUES (18, 6, 20, '2027-03-08 10:00', '2027-03-08 10:20', 5.00), "
                     "(19, 6, 21, '2027-03-08 10:20', '2027-03-08 10:40', 5.00)"),
             "miss": "Here nobody waits, and nobody overlaps: use `<` and not `<=`, and not `BETWEEN`."},
            {"q": "And if a ride hasn't ended yet?", "a": "Then it's still going on, and it overlaps with everything that starts later on this scooter.",
             "when": "A ride that hasn't ended yet",
             "add": "INSERT INTO rides VALUES (20, 2, 12, '2027-03-08 18:10', '2027-03-08 18:20', 3.00)",
             "miss": "`ended_at` is NULL here, and a comparison with NULL is never true. Put in a time far away: `coalesce(ended_at, 'infinity')`."},
        ],
        "solution": """
            SELECT a.ride_id AS ride_a, b.ride_id AS ride_b
            FROM rides a
            JOIN rides b ON b.scooter_id = a.scooter_id
                        AND b.ride_id > a.ride_id
                        AND a.started_at < coalesce(b.ended_at, 'infinity')
                        AND b.started_at < coalesce(a.ended_at, 'infinity')
        """,
        "why": "Two times overlap when **each one starts before the other one ends**. This one rule covers all cases, also a short ride inside a long one. Join the table with itself, and `b.ride_id > a.ride_id` keeps each pair once.",
        "then": ("This join compares every ride of a scooter with every other one. What if there are millions?",
                 "If you only need to know that something overlaps, `lag()` is enough: sort by start, and compare each ride with the latest end so far. That's one pass over the data."),
    },
    {
        "id": "ki-rush", "company": "kickaway", "title": "Rush hour", "minutes": 12, "level": 3, "pattern": "How many at once", "task": "1.8",
        "text": ("How many rides were going on **at the same moment** at most, and when did we first have so many?\n\n"
                 "One line: the moment (`moment`) and the number (`rides`)."),
        "columns": ["moment", "rides"], "key": "moment",
        "asks": [
            {"q": "One ride ends in the same second in which another one starts. Were they both going on?", "a": "No. First one ends, then the other one starts.",
             "when": "One ride ends, and another one starts at the same moment",
             "add": "INSERT INTO rides VALUES (21, 5, 22, '2027-03-06 10:30', '2027-03-06 10:35', 2.50)",
             "miss": "At the same moment, the end (−1) must come before the start (+1). Put the change into the `ORDER BY`, too."},
            {"q": "Should I leave out the double rides?", "a": "Not today. Count every line."},
        ],
        "solution": """
            WITH changes AS (
              SELECT started_at AS moment, 1 AS change FROM rides
              UNION ALL
              SELECT ended_at, -1 FROM rides WHERE ended_at IS NOT NULL
            ), counted AS (
              SELECT moment, sum(change) OVER (ORDER BY moment, change
                                               ROWS UNBOUNDED PRECEDING) AS rides
              FROM changes
            )
            SELECT moment, rides
            FROM counted
            ORDER BY rides DESC, moment
            LIMIT 1
        """,
        "why": "Forget the rides, and think of a door: every start is +1, every end is −1. Put all of them in one list, sort by time, and the running total says how many are inside.",
        "then": ("Where else can you use this idea?",
                 "Everywhere where things have a start and an end: servers that run at once, people in a building, open support tickets, hotel rooms."),
    },
    # ------------------------------------------------ Fennbank
    {
        "id": "fe-second", "company": "fennbank", "title": "Number two", "minutes": 4, "level": 1, "pattern": "The n-th value", "task": "1.8",
        "text": "What's the **second highest salary** in the bank? Just the number.",
        "columns": ["salary"], "key": "salary",
        "asks": [
            {"q": "What if two people share the highest salary?", "a": "Then I want the next lower one. The second highest **number**.",
             "when": "Two people with the highest salary",
             "add": "INSERT INTO employees VALUES (11, 'Zita', 'Board', 9800, 1)",
             "miss": "The second line has the same salary as the first one. Take each salary only once: `DISTINCT` or `DENSE_RANK`."},
        ],
        "solution": """
            SELECT max(salary) AS salary
            FROM employees
            WHERE salary < (SELECT max(salary) FROM employees)
        """,
        "why": "The highest salary below the highest one. It's short, and it can't be fooled by two people with the same salary. `SELECT DISTINCT salary … ORDER BY salary DESC LIMIT 1 OFFSET 1` is just as good.",
        "then": ("And the second highest salary in every team?",
                 "`DENSE_RANK() OVER (PARTITION BY team ORDER BY salary DESC)`, and then keep place 2. Most interviewers go from the first question to this one."),
    },
    {
        "id": "fe-manager", "company": "fennbank", "title": "More than the boss", "minutes": 5, "level": 1, "pattern": "A table joined with itself", "task": "1.7",
        "text": "Which employees earn **more than their own manager**? Show both names.",
        "columns": ["employee", "manager"], "key": "employee",
        "asks": [
            {"q": "And if they earn the same?", "a": "Then they're not in the list.",
             "when": "Somebody who earns as much as the boss",
             "add": "INSERT INTO employees VALUES (11, 'Filip', 'Data', 7200, 2)",
             "miss": "It should be more, so `>` and not `>=`."},
            {"q": "What about people without a manager?", "a": "Only Vera has none. Leave her out."},
        ],
        "solution": """
            SELECT e.name AS employee, m.name AS manager
            FROM employees e
            JOIN employees m ON m.employee_id = e.manager_id
            WHERE e.salary > m.salary
        """,
        "why": "The same table plays two roles, so it's there twice: once as `e` for the employees, and once as `m` for the managers. Good short names are half of the answer.",
        "then": ("How do you show everybody, also Vera without a manager?",
                 "With a `LEFT JOIN` and without the `WHERE`. Then the name of her manager is NULL."),
    },
    {
        "id": "fe-balance", "company": "fennbank", "title": "What's left", "minutes": 6, "level": 2, "pattern": "Running total", "task": "1.8",
        "text": "What was the **balance of the account after each transaction**? Every account starts with 0.",
        "columns": ["tx_id", "account_id", "balance"], "key": "tx_id",
        "asks": [
            {"q": "Can two transactions have the same time?", "a": "In a bank? Every day. Then the smaller `tx_id` comes first.",
             "when": "Two transactions at the same moment",
             "add": "INSERT INTO transactions VALUES (19, 2, '2027-02-05 17:30', -5.00)",
             "miss": "With `ORDER BY booked_at` alone, both lines show the balance after the second one. Write `ORDER BY booked_at, tx_id`."},
        ],
        "solution": """
            SELECT tx_id, account_id,
                   sum(amount) OVER (PARTITION BY account_id
                                     ORDER BY booked_at, tx_id) AS balance
            FROM transactions
        """,
        "why": "`sum() OVER (… ORDER BY …)` adds up everything from the first line to this one. `PARTITION BY` starts again for each account. The `ORDER BY` must be exact: lines with the same place are added together.",
        "then": ("Why do lines with the same time get the same sum?",
                 "Without a frame, the window goes up to the current **value**, not to the current line: `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`. With `ROWS` instead of `RANGE`, it goes line by line."),
    },
    {
        "id": "fe-quick", "company": "fennbank", "title": "Three quick payments", "minutes": 9, "level": 2, "pattern": "Compare with the line before", "task": "1.8",
        "text": ("When money goes out of an account **three times within 10 minutes**, somebody may have stolen the card.\n\n"
                 "Which accounts have this pattern? Show each account once."),
        "columns": ["account_id"], "key": "account_id",
        "asks": [
            {"q": "Does it count if money comes in?", "a": "No. Only money that goes out: a minus."},
            {"q": "Are exactly 10 minutes between the first and the third one inside?", "a": "Yes. Better one alarm too many.",
             "when": "Exactly 10 minutes from the first to the third payment",
             "add": ("INSERT INTO transactions VALUES (20, 2, '2027-02-06 09:00', -5.00), (21, 2, '2027-02-06 09:04', -5.00), "
                     "(22, 2, '2027-02-06 09:10', -5.00)"),
             "miss": "10 minutes are still inside: `<=` and not `<`."},
            {"q": "Can other money come in between the three payments?", "a": "Yes. It doesn't change anything: three times out is three times out.",
             "when": "Money that comes in between two payments",
             "add": ("INSERT INTO transactions VALUES (23, 2, '2027-02-07 10:00', -5.00), (24, 2, '2027-02-07 10:01', 1.00), "
                     "(25, 2, '2027-02-07 10:02', -5.00), (26, 2, '2027-02-07 10:03', 1.00), (27, 2, '2027-02-07 10:04', -5.00), "
                     "(28, 3, '2027-02-07 10:00', -5.00), (29, 3, '2027-02-07 10:02', 1.00), (30, 3, '2027-02-07 10:03', -5.00)"),
             "miss": "Take only the money that goes out **before** you look back with `lag()`. Otherwise, the wrong line is two lines above."},
        ],
        "solution": """
            WITH spent AS (
              SELECT account_id, booked_at,
                     lag(booked_at, 2) OVER (PARTITION BY account_id
                                             ORDER BY booked_at) AS two_before
              FROM transactions
              WHERE amount < 0
            )
            SELECT DISTINCT account_id
            FROM spent
            WHERE booked_at - two_before <= interval '10 minutes'
        """,
        "why": "You don't have to look at groups of three. For each payment, `lag(…, 2)` finds the one **two lines above**. If it's not older than 10 minutes, there are three of them.",
        "then": ("Why not group by ten-minute blocks, like 12:30 to 12:40?",
                 "Because three payments at 12:38, 12:41 and 12:43 would be cut into two blocks, and nobody would see them."),
    },
    {
        "id": "fe-rates", "company": "fennbank", "title": "All in euros", "minutes": 11, "level": 3, "pattern": "The value of that day", "task": "5.H",
        "text": ("How many **euros** did each account send to other countries in total? Use the rate of the day on which the money was sent, and round the result to two decimals.\n\n"
                 "`rates` only has a new line when a rate changes."),
        "columns": ["account_id", "euros"], "key": "account_id",
        "asks": [
            {"q": "There's no rate for euros in the table. Is that right?", "a": "Yes. One euro is one euro. Please don't lose those transfers."},
            {"q": "Which rate counts on the day on which it changes?", "a": "The new one. It's valid from that day on.",
             "when": "A transfer on the day of a new rate",
             "add": "INSERT INTO transfers VALUES (8, 2, '2027-03-01', 1000.00, 'CZK')",
             "miss": "The new rate is already valid on its first day: `valid_from <= sent_on`, and the end of the old one is not included."},
        ],
        "solution": """
            WITH periods AS (
              SELECT currency, rate, valid_from,
                     lead(valid_from) OVER (PARTITION BY currency ORDER BY valid_from) AS valid_to
              FROM rates
            )
            SELECT t.account_id, round(sum(t.amount * coalesce(p.rate, 1)), 2) AS euros
            FROM transfers t
            LEFT JOIN periods p ON p.currency = t.currency
                               AND t.sent_on >= p.valid_from
                               AND (t.sent_on < p.valid_to OR p.valid_to IS NULL)
            GROUP BY t.account_id
        """,
        "why": "First give every rate an end: the start of the next one. Then each transfer fits exactly **one** period, and the join can't double anything. Tables with history (`valid_from`, `valid_to`) work in the same way.",
        "then": ("Is `coalesce(rate, 1)` safe?",
                 "Not really. If somebody sends money in a currency without a rate, it counts as euros, and nobody notices. Better: `CASE WHEN currency = 'EUR' THEN 1 ELSE rate END`, and a check that no other rate is missing."),
    },
    {
        "id": "fe-team", "company": "fennbank", "title": "All the way down", "minutes": 12, "level": 3, "pattern": "A tree", "task": "3.4",
        "text": ("How many people work **below each manager**? Count the people who report to them directly, and also everybody further down.\n\n"
                 "Show only people who have somebody below them."),
        "columns": ["name", "people"], "key": "name",
        "asks": [
            {"q": "How many levels are there?", "a": "Four today. But I don't want to change the query when we grow.",
             "when": "One more level",
             "add": "INSERT INTO employees VALUES (11, 'Nela', 'Data', 3800, 8), (12, 'Radek', 'Data', 3500, 11)",
             "miss": "Your query knows only a fixed number of levels. `WITH RECURSIVE` goes down until there's nobody left."},
        ],
        "solution": """
            WITH RECURSIVE below AS (
              SELECT manager_id AS boss, employee_id
              FROM employees
              WHERE manager_id IS NOT NULL
              UNION ALL
              SELECT b.boss, e.employee_id
              FROM below b
              JOIN employees e ON e.manager_id = b.employee_id
            )
            SELECT m.name, count(*) AS people
            FROM below b
            JOIN employees m ON m.employee_id = b.boss
            GROUP BY m.employee_id, m.name
        """,
        "why": "A recursive query has two parts: the start (everybody and their direct boss), and a step that runs again and again (the people below those people, but the **same** boss). It ends when a step finds nobody new.",
        "then": ("What happens if two people are each other's manager by mistake?",
                 "Then the query never ends. `UNION` instead of `UNION ALL` helps here, because a pair that's already there isn't added again. Or you count the levels, and stop at 20, for example."),
    },
]


# ---------------------------------------------------------------- Python

def _many_orders():
    n = 60_000
    return [{"order_id": i, "customer_id": n - i} for i in range(n)], [{"customer_id": i, "name": f"C{i}"} for i in range(1, n + 1)]


PYTHON = [
    # ------------------------------------------------ Applebox
    {
        "id": "ab-revenue", "company": "applebox", "title": "Money for each product", "minutes": 5, "level": 1, "pattern": "Add up in a dictionary", "task": "1.P2",
        "text": ("`items` is a list of order lines, and each line is a dictionary. Give back **a dictionary with the revenue of each product**.\n\n"
                 "The revenue of a line is `quantity` times `price`."),
        "call": "revenue", "start": "def revenue(items):\n    ",
        "examples": [([{"product": "Notebook", "quantity": 3, "price": 4.0}, {"product": "Umbrella", "quantity": 1, "price": 18.0},
                       {"product": "Notebook", "quantity": 2, "price": 4.0}],)],
        "asks": [
            {"q": "Is `quantity` always there?", "a": "No. Old lines don't have it. Then it's one piece.",
             "when": "A line without `quantity`", "args": ([{"product": "Backpack", "price": 60.0}, {"product": "Backpack", "quantity": 2, "price": 60.0}],),
             "miss": "`line.get(\"quantity\", 1)` gives 1 if it isn't there."},
            {"q": "Can the list be empty?", "a": "Yes, at three in the morning. Then the dictionary is empty, too.",
             "when": "An empty list", "args": ([],), "miss": "For an empty list, give back an empty dictionary."},
        ],
        "solution": """
            def revenue(items):
                total = {}
                for line in items:
                    money = line.get("quantity", 1) * line["price"]
                    total[line["product"]] = total.get(line["product"], 0) + money
                return total
        """,
        "why": "This is `GROUP BY` in Python: a dictionary with one key for each group. `total.get(key, 0)` helps when a product comes for the first time. `defaultdict(float)` from `collections` does the same.",
        "then": ("Why is 0.1 + 0.2 not exactly 0.3, and what do you do with money?",
                 "Python stores such numbers in binary, and 0.1 has no exact form there. For money, use whole cents, or `Decimal` from the module `decimal`."),
    },
    {
        "id": "ab-latest", "company": "applebox", "title": "Only the newest price", "minutes": 7, "level": 1, "pattern": "Keep the newest", "task": "2.5",
        "text": ("A product is in the list again each time that its price changes. Keep only **the newest record of each `id`**, and give back a list, sorted by `id`.\n\n"
                 "`updated` is text like `2027-03-01T10:00`, so you can compare it with `<` and `>`."),
        "call": "latest", "start": "def latest(records):\n    ",
        "examples": [([{"id": 2, "price": 18.0, "updated": "2027-03-01T10:00"}, {"id": 1, "price": 4.0, "updated": "2027-03-01T10:00"},
                       {"id": 1, "price": 4.5, "updated": "2027-03-05T09:00"}],)],
        "asks": [
            {"q": "Are the records in the order of time?", "a": "Don't trust that.",
             "when": "The newest record comes first in the list",
             "args": ([{"id": 7, "price": 25.0, "updated": "2027-03-09T08:00"}, {"id": 7, "price": 20.0, "updated": "2027-02-01T08:00"},
                       {"id": 3, "price": 9.0, "updated": "2027-02-02T08:00"}],),
             "miss": "You keep the last one in the list. Compare `updated` before you replace a record."},
            {"q": "Can two records of one product have the same time?", "a": "Yes. Then the later one in the list is right.",
             "when": "Two records with the same time",
             "args": ([{"id": 5, "price": 10.0, "updated": "2027-03-01T10:00"}, {"id": 5, "price": 11.0, "updated": "2027-03-01T10:00"}],),
             "miss": "When the times are the same, the later one in the list wins: `>=` and not `>`."},
        ],
        "solution": """
            def latest(records):
                newest = {}
                for r in records:
                    old = newest.get(r["id"])
                    if old is None or r["updated"] >= old["updated"]:
                        newest[r["id"]] = r
                return [newest[key] for key in sorted(newest)]
        """,
        "why": "One pass over the list, and a dictionary that remembers the best record so far for each `id`. It's the same job as `ROW_NUMBER … WHERE n = 1` in SQL.",
        "then": ("How much memory does this need for a file with 100 million lines?",
                 "Only as much as there are different products, not lines. If you also read the file line by line, it works for very big files."),
    },
    {
        "id": "ab-compare", "company": "applebox", "title": "What's different today?", "minutes": 8, "level": 2, "pattern": "Compare two versions", "task": "7.2",
        "text": ("You get two price lists: yesterday's and today's. Each one is a dictionary with the price of each product.\n\n"
                 "Give back a dictionary with three **sorted** lists of names: `added`, `removed` and `changed`."),
        "call": "compare", "start": "def compare(old, new):\n    ",
        "examples": [({"Umbrella": 18.0, "Notebook": 4.0, "Desk lamp": 25.0}, {"Umbrella": 18.0, "Notebook": 4.5, "Backpack": 60.0})],
        "asks": [
            {"q": "Can a price be 0?", "a": "Yes. We give stickers away for free.",
             "when": "A product that's free", "args": ({"Sticker": 0, "Pen": 2.0, "Mug": 5.0}, {"Sticker": 0, "Pen": 0, "Card": 0}),
             "miss": "0 counts as \"nothing\" in an `if`. Ask `if name in new`, and not `if new.get(name)`."},
            {"q": "What if nothing has changed?", "a": "Then I get three empty lists.",
             "when": "Two lists that are the same", "args": ({"Pen": 2.0}, {"Pen": 2.0}), "miss": "The three keys must always be there, also with empty lists."},
        ],
        "solution": """
            def compare(old, new):
                both = old.keys() & new.keys()
                return {
                    "added": sorted(new.keys() - old.keys()),
                    "removed": sorted(old.keys() - new.keys()),
                    "changed": sorted(name for name in both if old[name] != new[name]),
                }
        """,
        "why": "The keys of a dictionary work like a set: `-` gives what's only on one side, and `&` what's on both. That says exactly what you mean, without any loops.",
        "then": ("Where do data engineers need this?",
                 "In every incremental load without an `updated_at`: you compare yesterday's copy with today's, and get inserts, deletes and updates. It's called a snapshot diff."),
    },
    {
        "id": "ab-names", "company": "applebox", "title": "Who ordered this?", "minutes": 8, "level": 2, "pattern": "A join in Python", "task": "1.7",
        "text": ("You have a list of orders and a list of customers. For each order, give back a pair: `(order_id, name)`. Keep the order of `orders`."),
        "call": "add_names", "start": "def add_names(orders, customers):\n    ",
        "examples": [([{"order_id": 101, "customer_id": 1}, {"order_id": 103, "customer_id": 2}, {"order_id": 102, "customer_id": 1}],
                      [{"customer_id": 1, "name": "Ana"}, {"customer_id": 2, "name": "Bruno"}])],
        "asks": [
            {"q": "What if the customer isn't in the list?", "a": "Then the name is `None`. But don't lose the order.",
             "when": "An order from an unknown customer", "args": ([{"order_id": 200, "customer_id": 99}], [{"customer_id": 1, "name": "Ana"}]),
             "miss": "`names.get(customer_id)` gives `None` if there's nobody. `names[customer_id]` stops the program."},
            {"q": "How long are the lists?", "a": "Long. Think of 60,000 orders and 60,000 customers.",
             "when": "60,000 orders and 60,000 customers", "args": _many_orders,
             "miss": "A loop inside a loop is 60,000 × 60,000 = 3.6 billion steps. Put the customers into a dictionary first: then each name takes one step."},
        ],
        "solution": """
            def add_names(orders, customers):
                names = {c["customer_id"]: c["name"] for c in customers}
                return [(o["order_id"], names.get(o["customer_id"])) for o in orders]
        """,
        "why": "First a dictionary from one side, then one pass over the other side. Databases do the same, and call it a **hash join**. Two short passes instead of a loop inside a loop.",
        "then": ("How do you say this with big O?",
                 "The loop inside a loop is O(n × m). With the dictionary, it's O(n + m): each list is read once."),
    },
    # ------------------------------------------------ Hummi
    {
        "id": "hu-charts", "company": "hummi", "title": "The charts", "minutes": 6, "level": 1, "pattern": "Count and sort", "task": "1.P2",
        "text": "`plays` is a list with the title of every song that was played. Give back **the `n` titles with the most plays**, the most played one first.",
        "call": "charts", "start": "def charts(plays, n):\n    ",
        "examples": [(["Night Bus", "Paper Moon", "Old Phone", "Paper Moon", "Night Bus", "Paper Moon"], 2)],
        "asks": [
            {"q": "What if two songs have the same number of plays?", "a": "Then by alphabet.",
             "when": "Songs with the same number of plays", "args": (["Winter Coat", "Slow River", "Neon Garden", "Winter Coat", "Slow River", "Neon Garden", "Tin Roof"], 2),
             "miss": "`most_common` keeps the order in which the songs came. Sort by two things: `key=lambda t: (-count[t], t)`."},
            {"q": "What if there are fewer than `n` songs?", "a": "Then give me all of them.",
             "when": "Fewer songs than `n`", "args": (["Tin Roof"], 5), "miss": "A slice like `[:n]` is fine here. `range(n)` goes too far."},
        ],
        "solution": """
            from collections import Counter

            def charts(plays, n):
                count = Counter(plays)
                return sorted(count, key=lambda title: (-count[title], title))[:n]
        """,
        "why": "`Counter` counts in one line. The sort key is a pair: the minus turns the count around, so the biggest comes first, and the title decides when the counts are equal.",
        "then": ("There are ten million songs, and you only need the first ten. Is there a better way than to sort all of them?",
                 "`heapq.nsmallest(n, count, key=…)`. It only remembers the best n so far, and doesn't sort the rest."),
    },
    {
        "id": "hu-logs", "company": "hummi", "title": "Read the log", "minutes": 8, "level": 1, "pattern": "Read messy text", "task": "2.6",
        "text": ("Each line of our log looks like this: date, time, level, message.\n\n"
                 "```text\n2027-03-13 19:00:04 ERROR player: Connection lost\n```\n\n"
                 "Give back two things: a dictionary that says how often each level is there (`INFO`, `WARN` or `ERROR`), and **the number of broken lines**. A line is broken if its third word isn't one of the three levels."),
        "call": "count_levels", "start": "def count_levels(lines):\n    ",
        "examples": [(["2027-03-13 19:00:04 ERROR player: Connection lost", "2027-03-13 19:00:05 INFO player: Connected",
                       "2027-03-13 19:00:09 INFO search: 12 results", "java.lang.NullPointerException at line 7"],)],
        "asks": [
            {"q": "Can a line be empty?", "a": "Yes. That's a broken line, too.",
             "when": "Empty and very short lines", "args": (["", "hello", "2027-03-13 19:00:05 WARN disk: 91 % full"],),
             "miss": "A short line has no third word. Look at the length of `line.split()` before you take `[2]`."},
            {"q": "Can the word ERROR also be in a message?", "a": "Oh yes. Our users write such things.",
             "when": "A message with the word ERROR in it", "args": (["2027-03-13 19:01:00 INFO search: ERROR 404 remix", "2027-03-13 19:02:00 INFO search: no WARN, no ERROR"],),
             "miss": "Only the third word counts. `if \"ERROR\" in line` also finds it in the message."},
        ],
        "solution": """
            def count_levels(lines):
                levels, broken = {}, 0
                for line in lines:
                    words = line.split()
                    if len(words) >= 3 and words[2] in ("INFO", "WARN", "ERROR"):
                        levels[words[2]] = levels.get(words[2], 0) + 1
                    else:
                        broken += 1
                return levels, broken
        """,
        "why": "Cut the line into words, check that there are enough, and look at the right place. Broken lines aren't ignored, they're **counted**: if this number jumps from 3 to 3,000, you want to know it.",
        "then": ("The file has 50 GB. Does your function still work?",
                 "Yes, if `lines` is the open file and not a list: `with open(path) as f: count_levels(f)`. Python reads one line at a time, and only the counts stay in memory."),
    },
    {
        "id": "hu-flatten", "company": "hummi", "title": "Flat, please", "minutes": 9, "level": 2, "pattern": "Nested JSON", "task": "2.6",
        "text": ("Our app sends dictionaries inside dictionaries. A table needs simple columns. **Make them flat**, with a dot between the names:\n\n"
                 "`{\"user\": {\"id\": 7}}` becomes `{\"user.id\": 7}`."),
        "call": "flatten", "start": "def flatten(data):\n    ",
        "examples": [({"event": "play", "user": {"id": 7, "plan": "free"}, "song": {"id": 2}},)],
        "asks": [
            {"q": "How deep can it go?", "a": "I've seen five levels. Don't count on a number.",
             "when": "Dictionaries in dictionaries in dictionaries", "args": ({"a": {"b": {"c": {"d": {"e": 1}}, "f": 2}}},),
             "miss": "It must work for any depth. A function that calls itself does that."},
            {"q": "Can there be lists in it?", "a": "Yes. Leave them as they are.",
             "when": "A list inside", "args": ({"song": {"id": 2, "tags": ["pop", "night"]}},), "miss": "Only a `dict` is opened. Everything else is a value."},
            {"q": "What about values like None, 0 or False?", "a": "Those are values. Keep them.",
             "when": "Values like None, 0 and False", "args": ({"user": {"name": None, "age": 0, "admin": False}},),
             "miss": "`if value` throws away None, 0 and False. Ask `isinstance(value, dict)`."},
        ],
        "solution": """
            def flatten(data, before=""):
                flat = {}
                for key, value in data.items():
                    if isinstance(value, dict):
                        flat.update(flatten(value, f"{before}{key}."))
                    else:
                        flat[before + key] = value
                return flat
        """,
        "why": "If the value is a dictionary, the function calls **itself** and gives the beginning of the name along. If not, it's a value, and the name is complete. This is called recursion.",
        "then": ("What's the problem if a key already has a dot in it?",
                 "`{\"a.b\": 1, \"a\": {\"b\": 2}}` would give the same name twice, and one value is lost. Ask which character never appears in the keys, or check for doubles."),
    },
    {
        "id": "hu-sittings", "company": "hummi", "title": "From songs to sessions", "minutes": 9, "level": 2, "pattern": "Sessions", "task": "11.6",
        "text": ("`minutes` says when one user started a song, as minutes since midnight. If the next song starts **more than 30 minutes** after the one before, a new session begins.\n\n"
                 "Give back a list of sessions. Each one is a pair: its first and its last start."),
        "call": "sessions", "start": "def sessions(minutes):\n    ",
        "examples": [([480, 484, 488, 1230, 1255],)],
        "asks": [
            {"q": "Is the list sorted?", "a": "No. Phones send their data when they want to.",
             "when": "A list that isn't sorted", "args": ([700, 100, 710, 120],), "miss": "Sort the list first."},
            {"q": "And exactly 30 minutes?", "a": "Still the same session.",
             "when": "Exactly 30 minutes", "args": ([100, 130, 160, 191],), "miss": "30 minutes are still the same session: `> 30` and not `>= 30`."},
            {"q": "What if there are no songs?", "a": "Then there are no sessions: an empty list.",
             "when": "No songs at all", "args": ([],), "miss": "An empty list has no first element. Think of it before you write `[0]`."},
        ],
        "solution": """
            def sessions(minutes):
                found = []
                for m in sorted(minutes):
                    if found and m - found[-1][1] <= 30:
                        found[-1] = (found[-1][0], m)
                    else:
                        found.append((m, m))
                return found
        """,
        "why": "Go through the sorted times and only look at the **last** session: does this song belong to it, or does a new one begin? `if found and …` also covers the first song and the empty list.",
        "then": ("Why `sorted(minutes)` and not `minutes.sort()`?",
                 "`minutes.sort()` changes the list of whoever called you. That's a surprise that nobody likes. `sorted()` makes a new list."),
    },
    # ------------------------------------------------ Kickaway
    {
        "id": "ki-batches", "company": "kickaway", "title": "In small pieces", "minutes": 5, "level": 1, "pattern": "Batches", "task": "3.2",
        "text": "Our database takes at most `size` rows at once. **Cut the list `rows` into pieces** of this size, and give back a list of lists.",
        "call": "batches", "start": "def batches(rows, size):\n    ",
        "examples": [([1, 2, 3, 4, 5, 6, 7], 3)],
        "asks": [
            {"q": "What if the last piece isn't full?", "a": "Then it's shorter. But don't lose it, like in the example."},
            {"q": "And if everything fits exactly?", "a": "Then there's no empty piece at the end.",
             "when": "Four rows in pieces of two", "args": ([1, 2, 3, 4], 2), "miss": "There shouldn't be an empty list at the end."},
            {"q": "What about an empty list?", "a": "No rows, no pieces: an empty list.",
             "when": "An empty list", "args": ([], 3), "miss": "Without rows, there isn't even one empty piece."},
        ],
        "solution": """
            def batches(rows, size):
                return [rows[i:i + size] for i in range(0, len(rows), size)]
        """,
        "why": "`range` with a third number jumps from start to start: 0, 3, 6. A slice may go over the end of the list, so the last piece needs no special case.",
        "then": ("And if `rows` is too big for the memory?",
                 "Then write a generator: collect rows in a list, `yield` it when it's full, and don't forget the rest at the end. Python 3.12 has this built in, too: `itertools.batched`."),
    },
    {
        "id": "ki-busy", "company": "kickaway", "title": "Busy times", "minutes": 9, "level": 2, "pattern": "Merge times", "task": "4.3",
        "text": ("Each ride of a scooter is a pair of a start and an end. Some of them overlap. **Merge them**, so that you get the times when the scooter was busy, in the right order."),
        "call": "busy", "start": "def busy(rides):\n    ",
        "examples": [([(8, 10), (9, 12), (15, 16)],)],
        "asks": [
            {"q": "Are the rides sorted?", "a": "No.",
             "when": "Rides that aren't sorted", "args": ([(15, 18), (1, 3), (17, 20), (2, 5)],), "miss": "Sort them by their start first. Then you only have to look at the one before."},
            {"q": "Can a short ride be inside a long one?", "a": "Yes, strange things happen.",
             "when": "A short ride inside a long one", "args": ([(1, 10), (2, 3), (9, 11)],), "miss": "The end is the **bigger** of the two ends: `max(old_end, end)`. The last ride doesn't always end last."},
            {"q": "One ride ends at 10, and the next one starts at 10. Is that one busy time or two?", "a": "One. Nobody had time to charge it.",
             "when": "One ride ends when the next one starts", "args": ([(8, 10), (10, 12)],), "miss": "They touch, so it's one busy time: `<=` and not `<`."},
        ],
        "solution": """
            def busy(rides):
                merged = []
                for start, end in sorted(rides):
                    if merged and start <= merged[-1][1]:
                        merged[-1] = (merged[-1][0], max(merged[-1][1], end))
                    else:
                        merged.append((start, end))
                return merged
        """,
        "why": "After sorting by the start, a ride can only touch the **last** busy time in your list. So you compare with one element, and not with all of them.",
        "then": ("What's the slowest part of your answer?",
                 "The sorting: O(n log n). The loop after it goes over the list once, O(n)."),
    },
    {
        "id": "ki-gaps", "company": "kickaway", "title": "Lost rides", "minutes": 8, "level": 2, "pattern": "Find gaps", "task": "7.2",
        "text": ("The rides have the numbers 1, 2, 3 and so on. But some never arrived. **Which numbers are missing** between the smallest and the biggest one?\n\n"
                 "Give back a list of pairs: the first and the last number of each gap."),
        "call": "gaps", "start": "def gaps(ids):\n    ",
        "examples": [([1, 2, 5, 9],)],
        "asks": [
            {"q": "What if only one number is missing?", "a": "Then the pair has the same number twice.",
             "when": "Only one number is missing", "args": ([6, 8],), "miss": "If two neighbours are 2 apart, one number is missing already: `b - a > 1`."},
            {"q": "Can a number be there twice, or in the wrong order?", "a": "Both. You know our app by now.",
             "when": "Numbers twice, and in the wrong order", "args": ([9, 3, 3, 4, 9, 8],), "miss": "Start with `sorted(set(ids))`. Then every number is there once, and in order."},
            {"q": "And if no ride arrived at all?", "a": "Then there's no gap, either: an empty list.",
             "when": "No numbers at all", "args": ([],), "miss": "For an empty list, give back an empty list. `min([])` stops the program."},
        ],
        "solution": """
            def gaps(ids):
                have = sorted(set(ids))
                return [(a + 1, b - 1) for a, b in zip(have, have[1:]) if b - a > 1]
        """,
        "why": "`zip(have, have[1:])` gives you each number with its neighbour. If they're more than 1 apart, there's a gap between them. It's the same idea as `lag()` in SQL.",
        "then": ("Why not build a set of all numbers, and take away the ones that you have?",
                 "It works for small numbers. But if the numbers go up to two billion, that set needs far more memory than your computer has. With neighbours, only the numbers that exist matter."),
    },
    {
        "id": "ki-moving", "company": "kickaway", "title": "The last few prices", "minutes": 10, "level": 3, "pattern": "Sliding window", "task": "4.3",
        "text": ("For each place in the list `prices`, give back the **average of this price and the ones before it, `n` prices in total**. At the beginning there are fewer: take the ones that are there."),
        "call": "moving", "start": "def moving(prices, n):\n    ",
        "examples": [([4, 6, 8, 10], 2)],
        "asks": [
            {"q": "Can `n` be bigger than the list?", "a": "Yes. Then it's the average of everything so far.",
             "when": "A window that's bigger than the list", "args": ([3, 5, 10], 100), "miss": "Take the average of the prices that are there, and divide by **their** number."},
            {"q": "How big are the list and the window?", "a": "200,000 prices, and a window of 20,000.",
             "when": "200,000 prices and a window of 20,000", "args": lambda: ([(i * 7919) % 101 for i in range(200_000)], 20_000),
             "miss": "You add up 20,000 prices again for each place: 4 billion steps. Keep the sum: add the new price, and take away the one that leaves the window."},
        ],
        "solution": """
            def moving(prices, n):
                result, total = [], 0
                for i, price in enumerate(prices):
                    total += price
                    if i >= n:
                        total -= prices[i - n]
                    result.append(total / min(i + 1, n))
                return result
        """,
        "why": "From one place to the next, only two prices change: one comes in, and one goes out. So you don't add up the whole window again, you only correct the sum. This is a **sliding window**.",
        "then": ("What can go wrong with this sum after a million decimal numbers?",
                 "Each step can make a tiny rounding error, and they add up. For money, work in whole cents. Or calculate the sum again from time to time."),
    },
    # ------------------------------------------------ Fennbank
    {
        "id": "fe-brackets", "company": "fennbank", "title": "Every bracket has a partner", "minutes": 8, "level": 2, "pattern": "Stack", "task": "1.P3",
        "text": ("People write formulas in our reports. **Is every bracket closed again, in the right order?** Give back `True` or `False`.\n\n"
                 "The brackets are `()`, `[]` and `{}`. All other characters don't matter."),
        "call": "balanced", "start": "def balanced(text):\n    ",
        "examples": [("sum(amount[1] * 2)",), ("sum(amount",)],
        "asks": [
            {"q": "Is `([)]` fine?", "a": "No. The last one that was opened must be closed first.",
             "when": "`([)]`: closed in the wrong order", "args": ("([)]",), "miss": "It isn't enough to count. Remember the open brackets in a list, and compare with the last one."},
            {"q": "What about a closing bracket that nobody has opened?", "a": "`a)` isn't fine, either.",
             "when": "`a)`: closed, but never opened", "args": ("a)",), "miss": "There's nothing open yet. Look if your list is empty before you take something out."},
            {"q": "And a text without any brackets?", "a": "Then nothing is wrong: `True`.",
             "when": "A text without brackets", "args": ("",), "miss": "Nothing is open at the end, and that's all that counts."},
        ],
        "solution": """
            def balanced(text):
                partner = {")": "(", "]": "[", "}": "{"}
                opened = []
                for c in text:
                    if c in partner.values():
                        opened.append(c)
                    elif c in partner:
                        if not opened or opened.pop() != partner[c]:
                            return False
                return not opened
        """,
        "why": "Put every open bracket on a pile. A closing one must fit the one on top. At the end, the pile must be empty. This pile is called a **stack**, and a Python list is one: `append` and `pop`.",
        "then": ("Where does a data engineer meet a stack?",
                 "In every program that reads JSON or SQL: something opens, other things open inside, and they close in the opposite order. The call stack in a Python error is one, too."),
    },
    {
        "id": "fe-pair", "company": "fennbank", "title": "Two that fit", "minutes": 8, "level": 2, "pattern": "Remember what you've seen", "task": "1.P2",
        "text": ("A customer paid `total` cents with two payments, and we've lost the note. **Which two amounts in the list add up to `total`?** Give back their places in the list, the smaller one first.\n\n"
                 "There's never more than one such pair. If there's none, give back `None`."),
        "call": "find_pair", "start": "def find_pair(amounts, total):\n    ",
        "examples": [([1200, 450, 800, 3000], 1250)],
        "asks": [
            {"q": "Can I take the same payment twice?", "a": "No. They're two different payments.",
             "when": "Half of the total is there only once", "args": ([500, 300, 900], 1000), "miss": "500 + 500 would fit, but there's only one 500. Look for the partner **before** you remember the new amount."},
            {"q": "Can two payments have the same amount?", "a": "Yes.",
             "when": "Two payments with the same amount", "args": ([700, 500, 500], 1000), "miss": "Here it's really there twice: places 1 and 2."},
            {"q": "How long is the list?", "a": "Up to 60,000 payments.",
             "when": "60,000 payments without a pair", "args": lambda: (list(range(0, 120_000, 2)), 119_999),
             "miss": "Every amount with every other one: that's 1.8 billion pairs. Go through the list once, and remember in a dictionary which amounts you've already seen."},
        ],
        "solution": """
            def find_pair(amounts, total):
                seen = {}
                for i, amount in enumerate(amounts):
                    if total - amount in seen:
                        return seen[total - amount], i
                    seen[amount] = i
                return None
        """,
        "why": "For each amount, you know exactly which partner you need. A dictionary says in one step if you've already seen it, and where. It's one of the most famous interview questions, and it's called \"Two Sum\".",
        "then": ("What does it cost to be faster?",
                 "Memory. The loop inside a loop needs O(n²) time and no extra memory. The dictionary needs O(n) time and O(n) memory. Almost always, that's a good deal."),
    },
    {
        "id": "fe-rows", "company": "fennbank", "title": "All problems at once", "minutes": 10, "level": 2, "pattern": "Check the data", "task": "7.2",
        "text": ("Other banks send us files, and all values are text. For each row, look for three problems:\n\n"
                 "- `no id`: the `id` is empty\n- `bad amount`: the `amount` isn't a number\n- `unknown currency`: the `currency` isn't EUR, USD or CZK\n\n"
                 "Give back a list of pairs: the number of the row (the first one is 1) and the problem. Look at all rows, and **don't stop at the first problem**."),
        "call": "problems", "start": "def problems(rows):\n    ",
        "examples": [([{"id": "a1", "amount": "12.50", "currency": "EUR"}, {"id": "", "amount": "7", "currency": "EUR"},
                       {"id": "a3", "amount": "ten", "currency": "USD"}],)],
        "asks": [
            {"q": "Can one row have more than one problem?", "a": "Yes. Then I want all of them, in the order from above.",
             "when": "A row with three problems", "args": ([{"id": "", "amount": "?", "currency": "XYZ"}],), "miss": "Use three separate `if`s. With `elif`, you only find the first problem."},
            {"q": "Is an amount with a minus fine?", "a": "Yes, that's money that goes out.",
             "when": "An amount with a minus", "args": ([{"id": "a1", "amount": "-12.50", "currency": "CZK"}],), "miss": "`isdigit()` says no to a minus and to a point. Try `float(amount)`, and catch the `ValueError`."},
            {"q": "Can a field be missing completely?", "a": "Yes. Then it's as if it were empty.",
             "when": "A row where fields are missing", "args": ([{"id": "a1", "currency": "EUR"}, {"amount": "5", "currency": "EUR"}, {"id": "a3", "amount": "5"}],), "miss": "`row[\"amount\"]` stops the program if it isn't there. `row.get(\"amount\", \"\")` doesn't."},
        ],
        "solution": """
            def problems(rows):
                found = []
                for number, row in enumerate(rows, start=1):
                    if not row.get("id"):
                        found.append((number, "no id"))
                    try:
                        float(row.get("amount", ""))
                    except ValueError:
                        found.append((number, "bad amount"))
                    if row.get("currency") not in ("EUR", "USD", "CZK"):
                        found.append((number, "unknown currency"))
                return found
        """,
        "why": "The partner wants to repair the file **once**, so they need all problems at the same time. Each rule stands alone, and `enumerate(…, start=1)` counts the rows like a person.",
        "then": ("What do you do with a file that has three bad rows out of a million?",
                 "It's a question for the business. Often: load the good rows, put the bad ones aside in a table of their own with the reason, and raise an alarm if there are more than, say, 1 %."),
    },
    {
        "id": "fe-limit", "company": "fennbank", "title": "Not so fast", "minutes": 11, "level": 3, "pattern": "Sliding window", "task": "12.3",
        "text": ("Our API allows **at most 3 requests within 10 seconds**. `times` says when the requests come, in seconds, already sorted.\n\n"
                 "For each request, say if it's allowed: give back a list of `True` and `False`."),
        "call": "allowed", "start": "def allowed(times):\n    ",
        "examples": [([1, 2, 3, 4, 20],)],
        "asks": [
            {"q": "Does a refused request count for the limit?", "a": "No. Only the ones that we let in.",
             "when": "A refused request, and then one more", "args": ([0, 3, 6, 9, 11, 14, 17],), "miss": "A refused request shouldn't be remembered. Otherwise, somebody who asks too often never gets in again."},
            {"q": "The first request was at 0. Is it still inside at second 10?", "a": "No. After exactly 10 seconds, it's out.",
             "when": "Exactly 10 seconds later", "args": ([0, 0, 0, 10],), "miss": "After exactly 10 seconds, the old request doesn't count anymore: remove it if `now - old >= 10`."},
        ],
        "solution": """
            from collections import deque

            def allowed(times):
                inside, answers = deque(), []
                for now in times:
                    while inside and now - inside[0] >= 10:
                        inside.popleft()
                    ok = len(inside) < 3
                    if ok:
                        inside.append(now)
                    answers.append(ok)
                return answers
        """,
        "why": "Remember only the requests that still count. Old ones leave at the front, new ones come in at the back: that's a queue. `deque` is made for it, because `list.pop(0)` has to move all the others.",
        "then": ("There are 20 servers behind this API. Where do you keep the list?",
                 "Not in the memory of one server: then each one allows 3. It has to be in one place for all of them, for example in Redis."),
    },
]

PROBLEMS = [{**p, "kind": "sql"} for p in SQL] + [{**p, "kind": "python"} for p in PYTHON]
for _p in PROBLEMS:
    _p["solution"] = md(_p["solution"]).strip()
PROBLEM = {p["id"]: p for p in PROBLEMS}
COMPANY_BY_ID = {c["id"]: c for c in COMPANIES}

# What a good candidate does, in this order. The page shows it before the clock starts.
STEPS = [
    ("Say it again", "Repeat the question in your own words: \"So you want one line for each customer, right?\""),
    ("Ask", "What about ties, empty values, days without data? Every problem here has at least one such trap."),
    ("Say your plan", "One or two sentences before you write: \"First I group by month, then I compare with `lag`.\""),
    ("Write and test", "Run it early. Then try it with a strange case, and say out loud what you expect."),
]
