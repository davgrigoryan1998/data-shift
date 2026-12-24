"""The files of Playline's fan shop, for the player's own project (Level 9).

Run from the project folder:
    python -m datashift.tools.new_project               the first two weeks, in project/input/
    python -m datashift.tools.new_project --next-week   one more week (incident 9.B)

Every player gets files of their own: the first run picks a random number and keeps it in project/.delivery.json, and the
same number always gives the same files. So running it again repairs a damaged delivery. It never touches the player's code.

The mess, on purpose (none of it is in the names of the files or columns):
- A file has every order that is new or changed on that day (UTC), so most orders come several times.
- About 2% of the lines are there twice, and some old lines are sent again days later. The newest `changed_at` is the truth.
- `ordered_at` is the customer's local time. Swedish and Brazilian orders aren't in euros.
- There are no exchange rates for Saturdays and Sundays.
- Two products are sold that aren't in products.csv, and Playline's own staff places test orders.
- Level 10 only: some orders have a voucher, so the customer paid less than the prices say.
- From the third week on, the shop has a new version: the country and the price are in other fields.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import random
import secrets

from ..paths import ROOT

PROJECT = ROOT / "project"
INPUT = PROJECT / "input"
NOTE = PROJECT / ".delivery.json"
FIRST = dt.date(2027, 1, 11)              # a Monday
NEW_VERSION = dt.date(2027, 1, 27)        # the Wednesday of the third week
STAFF = "@playline.example"

# country: (share, currency, hours from UTC in winter)
COUNTRIES = {"DE": (24, "EUR", 1), "MT": (20, "EUR", 1), "SE": (18, "SEK", 1), "BR": (16, "BRL", -3), "ES": (12, "EUR", 1), "IE": (10, "EUR", 0)}
START_RATE = {"SEK": 11.2, "BRL": 6.1}    # for 1 euro
# sku: (name, category, price in euros, share)
PRODUCTS = {
    "SHIRT-HOME": ("Home shirt", "shirts", 59, 16), "SHIRT-AWAY": ("Away shirt", "shirts", 59, 11), "SHIRT-KIDS": ("Kids' shirt", "shirts", 39, 8),
    "SCARF-CLASSIC": ("Classic scarf", "scarves", 19, 14), "SCARF-WINTER": ("Winter scarf", "scarves", 24, 9),
    "CAP-GREEN": ("Green cap", "caps", 22, 10), "CAP-BLACK": ("Black cap", "caps", 22, 8),
    "MUG-LOGO": ("Logo mug", "mugs", 12, 12), "MUG-TRAVEL": ("Travel mug", "mugs", 18, 6),
}
NOT_LISTED = {"SHIRT-RETRO": ("Retro shirt", "", 69, 4), "SOCKS-GREEN": ("Green socks", "", 11, 5)}
NAMES = ("anna", "ben", "carla", "dario", "eva", "farid", "gina", "hugo", "ines", "jo", "kim", "leo", "mia", "nils", "olga", "pedro")


def shop(seed: int, first: dt.date, days: int, new_version: dt.date | None = None, per_day: int = 60, vouchers: dt.date | None = None) -> dict[str, str]:
    """All files of a shop that opens on `first`: {file name: text}. The same arguments always give the same files."""
    rnd = random.Random(seed)
    lucky = random.Random(seed + 1)       # a second one, so vouchers don't change anything else
    start = dt.datetime.combine(first, dt.time(), dt.timezone.utc)
    end = start + dt.timedelta(days=days)

    rates, now = [], dict(START_RATE)     # a few days earlier, so there's always a last rate
    for n in range(-5, days):
        day = first + dt.timedelta(days=n)
        for currency in now:
            now[currency] = round(now[currency] * rnd.uniform(0.985, 1.017), 4)
            if day.weekday() < 5:
                rates.append(f"{day},{currency},{now[currency]:.4f}")

    everything = {**PRODUCTS, **NOT_LISTED}
    lines: list[tuple[dt.datetime, str]] = []
    moments = sorted(start + dt.timedelta(seconds=rnd.randrange(days * 86400)) for _ in range(days * per_day))
    for number, t in enumerate(moments, 100001):
        country = rnd.choices(list(COUNTRIES), weights=[c[0] for c in COUNTRIES.values()])[0]
        _, currency, hours = COUNTRIES[country]
        email = f"qa{rnd.randint(1, 3)}{STAFF}" if rnd.random() < 0.025 else f"{rnd.choice(NAMES)}{rnd.randint(1, 900)}@mail.example"
        items = []
        for sku in dict.fromkeys(rnd.choices(list(everything), weights=[p[3] for p in everything.values()], k=rnd.choices([1, 2, 3], [60, 28, 12])[0])):
            price = everything[sku][2] * START_RATE.get(currency, 1)
            items.append([sku, rnd.choices([1, 2, 3], [78, 17, 5])[0], round(price) if currency != "EUR" else price - 0.05])
        story = [("new", t)]
        if rnd.random() < 0.9:
            paid = t + dt.timedelta(minutes=rnd.randint(1, 90))
            story.append(("paid", paid))
            sent = paid + dt.timedelta(hours=rnd.randint(8, 70))
            story.append(("shipped", sent))
            if rnd.random() < 0.1:
                story.append(("returned", sent + dt.timedelta(hours=rnd.randint(40, 150))))
        elif rnd.random() < 0.6:
            story.append(("cancelled", t + dt.timedelta(hours=rnd.randint(1, 48))))
        percent = lucky.choice([10, 20, 50]) if vouchers and t.date() >= vouchers and lucky.random() < 0.3 else 0
        for status, changed in story:
            if status == "paid" and rnd.random() < 0.05:
                items[0][1] += 1          # one more of the same, just before paying
            if changed < end:
                lines.append((changed, _order(number, t, changed, status, email, country, currency, hours, items,
                                              bool(new_version and changed.date() >= new_version), percent)))

    files: dict[str, list[str]] = {f"orders_{first + dt.timedelta(days=n)}.jsonl": [] for n in range(days)}
    for changed, line in sorted(lines):
        today = files[f"orders_{changed.date()}.jsonl"]
        today += [line, line] if rnd.random() < 0.02 else [line]
        later = f"orders_{changed.date() + dt.timedelta(days=rnd.randint(1, 4))}.jsonl"
        if rnd.random() < 0.015 and later in files:
            files[later].append(line)     # sent again, days later
    out = {}
    for name, rows in files.items():
        if rnd.random() < 0.7:            # the old lines aren't always at the top
            rows.insert(rnd.randrange(len(rows) + 1), rows.pop(0))
        out[name] = "\n".join(rows) + "\n"
    out["products.csv"] = "sku,name,category\n" + "".join(f"{sku},{p[0]},{p[1]}\n" for sku, p in PRODUCTS.items())
    out["rates.csv"] = "day,currency,per_euro\n" + "\n".join(rates) + "\n"
    return out


def _order(number, ordered, changed, status, email, country, currency, hours, items, new: bool, percent: int) -> str:
    local = ordered.astimezone(dt.timezone(dt.timedelta(hours=hours)))
    o = {"version": 2} if new else {}
    o |= {"order_id": f"S{number}", "ordered_at": local.isoformat(), "changed_at": changed.strftime("%Y-%m-%dT%H:%M:%SZ"), "status": status}
    o |= ({"customer": {"email": email}, "shipping": {"country": country}} if new else {"customer": {"email": email, "country": country}})
    o |= {"currency": currency, "items": [{"sku": sku, "quantity": q, **({"unit_price_cents": round(p * 100)} if new else {"unit_price": p})}
                                          for sku, q, p in items]}
    if percent:
        o["voucher"] = {"code": f"FAN{percent}", "percent": percent}
    return json.dumps(o, separators=(",", ":"))


def until(files: dict[str, str], last: dt.date) -> dict[str, str]:
    """What the shop had delivered by the evening of this day."""
    out = {}
    for name, text in files.items():
        if name.startswith("orders_") and name > f"orders_{last}.jsonl":
            continue
        if name == "rates.csv":
            head, *rows = text.splitlines(keepends=True)
            text = head + "".join(r for r in rows if r[:10] <= str(last))
        out[name] = text
    return out


def delivery() -> dict | None:
    """The player's number and how many weeks they have, or None before the first run."""
    try:
        note = json.loads(NOTE.read_text(encoding="utf-8"))
        return {"number": int(note["number"]), "weeks": int(note["weeks"])}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def players_files(note: dict) -> dict[str, str]:
    """The files that should be in project/input/."""
    return until(shop(note["number"], FIRST, 21, NEW_VERSION), FIRST + dt.timedelta(days=7 * note["weeks"] - 1))


def deliver(next_week: bool = False) -> str:
    note = delivery() or {"number": secrets.randbelow(900_000) + 100_000, "weeks": 2}
    if next_week:
        note["weeks"] = 3
    INPUT.mkdir(parents=True, exist_ok=True)
    NOTE.write_text(json.dumps(note) + "\n", encoding="utf-8")
    files = players_files(note)
    for name, text in files.items():
        (INPUT / name).write_text(text, encoding="utf-8", newline="\n")
    days = sorted(n[7:17] for n in files if n.startswith("orders_"))
    return (f"Delivery {note['number']}: {len(days)} order files ({days[0]} to {days[-1]}), products.csv and rates.csv "
            "are in project/input/")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Deliver the fan shop's files for your own project.")
    parser.add_argument("--next-week", action="store_true", help="deliver the third week too (incident 9.B)")
    print(deliver(parser.parse_args().next_week))
