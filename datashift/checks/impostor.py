"""A complete fan shop pipeline that follows the brief of Level 9, or one that has a single bug (Level 10).

The game copies this file over the player's pipeline.py, in a temporary folder, writes the name of a bug into the line below,
and runs the player's own tests. The tests must say yes without a bug, and no to every bug.

It runs with the Python of the player's project, so it only uses the standard library and knows nothing about the game.
"""
import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

BUG = ""

STATUSES = ("new", "paid", "shipped", "returned", "cancelled")


def stop(bug: str, message: str) -> None:
    """End the run, except when this is the case that the bug overlooks."""
    if BUG != bug:
        sys.exit(message)


def read_orders(folder: Path) -> list[dict]:
    files = sorted(folder.glob("orders_*.jsonl"))
    days = [date.fromisoformat(f.stem[7:17]) for f in files]
    for day, following in zip(days, days[1:]):
        for n in range(1, (following - day).days):
            stop("gap", f"The file orders_{day + timedelta(days=n)}.jsonl is missing")
    newest: dict = {}
    for file in files:
        for number, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                order = json.loads(line)
            except json.JSONDecodeError:
                stop("cut", f"{file.name}: line {number} isn't complete")
                continue
            key = (file.name, number) if BUG == "all" else order["order_id"]
            if key not in newest or BUG == "last" or order["changed_at"] > newest[key]["changed_at"]:
                newest[key] = order
    return list(newest.values())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if BUG == "early":
        write(args.output, {}, {})

    with open(args.input / "products.csv", encoding="utf-8-sig", newline="") as f:
        category = {row["sku"].strip(): row["category"].strip() for row in csv.DictReader(f)}
    rates = defaultdict(list)
    with open(args.input / "rates.csv", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            rates[row["currency"].strip()].append((row["day"].strip(), float(row["per_euro"])))

    daily = defaultdict(lambda: [0, 0, 0.0])
    groups = defaultdict(lambda: [0, 0.0])
    for order in read_orders(args.input):
        name, status = order["order_id"], order["status"]
        day_in_file = str(datetime.fromisoformat(order["ordered_at"].replace("Z", "+00:00")).astimezone(timezone.utc).date())
        where = f"(order {name}, status {status}, {order['currency']}, {day_in_file})"
        if status not in STATUSES:
            stop("status_unknown", f"Unknown status {where}")
        for item in order["items"]:
            if item["quantity"] <= 0:
                stop("negative", f"The quantity is {item['quantity']} {where}")
        known = [(1.0)] if order["currency"] == "EUR" else [r for d, r in sorted(rates[order["currency"]]) if d <= day_in_file]
        if not known:
            stop("currency", f"No exchange rate {where}")
            continue

        sold = STATUSES if BUG == "status" else ("new", "paid", "shipped") if BUG == "unpaid" else ("paid", "shipped")
        if status not in sold or (order["customer"]["email"].endswith("@playline.example") and BUG != "staff"):
            continue
        if BUG == "weekend" and order["currency"] != "EUR" and day_in_file not in {d for d, _ in rates[order["currency"]]}:
            continue
        rate = 1.0 if BUG == "no_rate" else known[-1]
        day = order["ordered_at"][:10] if BUG == "local" else day_in_file
        percent = 0 if BUG == "voucher" else (order.get("voucher") or {}).get("percent", 0)
        items = [i for i in order["items"] if BUG != "unlisted" or i["sku"] in category]
        if not items:
            continue
        row = daily[day, (order.get("shipping") or order["customer"])["country"]]
        row[0] += len(items) if BUG == "rows" else 1
        for item in items:
            quantity = 1 if BUG == "one_each" else item["quantity"]
            price = item["unit_price"] if "unit_price" in item else item["unit_price_cents"] / (1 if BUG == "cents" else 100)
            money = quantity * price * (100 - percent) / 100
            money = money * rate if BUG == "times" else money / rate
            row[1] += quantity
            row[2] += money
            group = groups[category.get(item["sku"], "unknown")]
            group[0] += quantity
            group[1] += money
    write(args.output, daily, groups)
    print("Done")


def write(folder: Path, daily: dict, groups: dict) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name, header, rows in (
            ("daily_sales.csv", ["day", "country", "orders", "items", "revenue_eur"],
             [[*key, n, items, round(money, 2)] for key, (n, items, money) in sorted(daily.items())]),
            ("category_sales.csv", ["category", "items", "revenue_eur"],
             [[key, items, round(money, 2)] for key, (items, money) in sorted(groups.items())])):
        again = BUG == "twice" and (folder / name).exists()
        with open(folder / name, "a" if again else "w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows(rows if again else [header, *rows])


if __name__ == "__main__":
    main()
