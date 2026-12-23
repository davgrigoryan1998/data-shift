"""Two very different solutions of the project in Level 9, written like a player would. The checks must accept both.

PLAIN reads everything again on each run, with nothing but Python. WAREHOUSE keeps a DuckDB file and only loads new files.
"""

PLAIN = '''
import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

STATUSES = {"new", "paid", "shipped", "returned", "cancelled"}


def read_orders(folder):
    """The newest version of every order."""
    files = sorted(folder.glob("orders_*.jsonl"))
    days = [date.fromisoformat(f.stem[7:]) for f in files]
    for day, following in zip(days, days[1:]):
        if following - day != timedelta(days=1):
            sys.exit(f"The file for {day + timedelta(days=1)} is missing")
    newest = {}
    for file in files:
        for number, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
            try:
                order = json.loads(line)
            except json.JSONDecodeError:
                sys.exit(f"{file.name}, line {number} isn't complete")
            old = newest.get(order["order_id"])
            if old is None or order["changed_at"] > old["changed_at"]:
                newest[order["order_id"]] = order
    return newest.values()


def read_rates(folder):
    rates = defaultdict(list)
    with open(folder / "rates.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rates[row["currency"]].append((row["day"], float(row["per_euro"])))
    return rates


def rate_for(rates, currency, day, order_id):
    if currency == "EUR":
        return 1
    known = [rate for d, rate in sorted(rates[currency]) if d <= day]
    if not known:
        sys.exit(f"No rate for {currency} on {day} (order {order_id})")
    return known[-1]


def write(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([header, *rows])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    with open(args.input / "products.csv", encoding="utf-8") as f:
        category = {row["sku"]: row["category"] for row in csv.DictReader(f)}
    rates = read_rates(args.input)
    daily = defaultdict(lambda: [0, 0, 0.0])
    groups = defaultdict(lambda: [0, 0.0])
    for order in read_orders(args.input):
        if order["status"] not in STATUSES:
            sys.exit(f"Order {order['order_id']} has an unknown status: {order['status']}")
        for item in order["items"]:
            if item["quantity"] <= 0:
                sys.exit(f"Order {order['order_id']} has the quantity {item['quantity']}")
        day = str(datetime.fromisoformat(order["ordered_at"]).astimezone(timezone.utc).date())
        rate = rate_for(rates, order["currency"], day, order["order_id"])
        if order["status"] not in ("paid", "shipped") or order["customer"]["email"].endswith("@playline.example"):
            continue
        row = daily[day, order["customer"]["country"]]
        row[0] += 1
        for item in order["items"]:
            money = item["quantity"] * item["unit_price"] / rate
            row[1] += item["quantity"]
            row[2] += money
            group = groups[category.get(item["sku"], "unknown")]
            group[0] += item["quantity"]
            group[1] += money

    args.output.mkdir(parents=True, exist_ok=True)
    write(args.output / "daily_sales.csv", ["day", "country", "orders", "items", "revenue_eur"],
          [[*key, n, items, round(money, 2)] for key, (n, items, money) in sorted(daily.items())])
    write(args.output / "category_sales.csv", ["category", "items", "revenue_eur"],
          [[key, items, round(money, 2)] for key, (items, money) in sorted(groups.items())])
    print(f"{sum(n for n, _, _ in daily.values()):,} orders on {len({day for day, _ in daily})} days")


if __name__ == "__main__":
    main()
'''

# What 9.B asks for: both versions of the shop, side by side.
PLAIN_V2 = (PLAIN.replace('order["customer"]["country"]', '(order.get("shipping") or order["customer"])["country"]')
            .replace('item["quantity"] * item["unit_price"] / rate',
                     'item["quantity"] * (item["unit_price_cents"] / 100 if order.get("version") == 2 else item["unit_price"]) / rate'))

WAREHOUSE = '''
import argparse
import re
import sys
from datetime import date, timedelta
from pathlib import Path

import duckdb

parser = argparse.ArgumentParser()
parser.add_argument("--input", required=True)
parser.add_argument("--output", required=True)
args = parser.parse_args()
source, target = Path(args.input), Path(args.output)
target.mkdir(parents=True, exist_ok=True)

con = duckdb.connect(str(target / "shop.duckdb"))
con.execute("SET TimeZone = 'UTC'")
con.execute("CREATE TABLE IF NOT EXISTS loaded (file TEXT PRIMARY KEY)")
con.execute("""CREATE TABLE IF NOT EXISTS lines (file TEXT, order_id TEXT, ordered_at TIMESTAMPTZ, changed_at TIMESTAMPTZ, status TEXT,
               email TEXT, country TEXT, currency TEXT, items STRUCT(sku TEXT, quantity INTEGER, unit_price DOUBLE)[])""")

files = sorted(source.glob("orders_*.jsonl"))
days = [date.fromisoformat(re.search(r"\\d{4}-\\d\\d-\\d\\d", f.name).group()) for f in files]
gaps = [d + timedelta(days=1) for d, after in zip(days, days[1:]) if after - d > timedelta(days=1)]
if gaps:
    sys.exit(f"Missing: the file of {gaps[0]}")

con.execute("BEGIN")
known = {name for (name,) in con.execute("SELECT file FROM loaded").fetchall()}
for file in files:
    if file.name in known:
        continue
    con.execute("""INSERT INTO lines
        SELECT ?, order_id, ordered_at, changed_at, status, customer.email, customer.country, currency, items
        FROM read_json(?, format = 'newline_delimited', columns = {order_id: 'TEXT', ordered_at: 'TIMESTAMPTZ', changed_at: 'TIMESTAMPTZ',
             status: 'TEXT', customer: 'STRUCT(email TEXT, country TEXT)', currency: 'TEXT',
             items: 'STRUCT(sku TEXT, quantity INTEGER, unit_price DOUBLE)[]'})""", [file.name, str(file)])
    con.execute("INSERT INTO loaded VALUES (?)", [file.name])

con.execute("""CREATE OR REPLACE TEMP TABLE sales AS
    WITH newest AS (
        SELECT * FROM lines QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY changed_at DESC) = 1
    ), orders AS (
        SELECT *, CAST(ordered_at AT TIME ZONE 'UTC' AS DATE) AS day FROM newest WHERE NOT ends_with(email, '@playline.example')
    ), rates AS (
        SELECT * FROM read_csv(?) UNION ALL SELECT DATE '2000-01-01', 'EUR', 1
    ), items AS (SELECT * EXCLUDE (items), unnest(items) AS item FROM orders)
    SELECT i.day, i.country, i.order_id, i.status, i.currency, r.per_euro, coalesce(p.category, 'unknown') AS category,
           item.quantity AS quantity, item.quantity * item.unit_price / r.per_euro AS money
    FROM items i ASOF LEFT JOIN rates r ON r.currency = i.currency AND r.day <= i.day
    LEFT JOIN read_csv(?) p ON p.sku = item.sku""", [str(source / "rates.csv"), str(source / "products.csv")])

for problem, rule in (("has an unknown status", "status NOT IN ('new', 'paid', 'shipped', 'returned', 'cancelled')"),
                      ("has a wrong quantity", "quantity <= 0"), ("has no exchange rate", "per_euro IS NULL")):
    bad = con.execute(f"SELECT DISTINCT order_id FROM sales WHERE {rule} LIMIT 5").fetchall()
    if bad:
        con.execute("ROLLBACK")
        sys.exit(f"{', '.join(o for (o,) in bad)} {problem}")

for name, sql in (("daily_sales", "SELECT day, country, count(DISTINCT order_id) AS orders, sum(quantity) AS items, round(sum(money), 2) AS revenue_eur"),
                  ("category_sales", "SELECT category, sum(quantity) AS items, round(sum(money), 2) AS revenue_eur")):
    con.execute(f"COPY ({sql} FROM sales WHERE status IN ('paid', 'shipped') GROUP BY ALL ORDER BY ALL) TO '{(target / name).as_posix()}.csv' (HEADER)")
con.execute("COMMIT")
print("Done:", len(files), "files")
'''
