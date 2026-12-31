"""Writes the page views of the app into the player's own database, for task 3.P. Run it from the project folder:

    python -m datashift.tools.page_views

It makes the schema `log` with one big table, and it never touches another schema. Everything in it is made up, and always the same.
It can run again at any time: then the schema is as it was at the beginning, and the player's own tables in it are gone.
"""
from __future__ import annotations

import datetime as dt
import sys

# One row each time somebody opens a page of the app. Playline grows, so every month has more of them. All months are in UTC
MONTHS = {"2026-01": 61_000, "2026-02": 64_000, "2026-03": 74_000, "2026-04": 79_000, "2026-05": 88_000, "2026-06": 93_000,
          "2026-07": 98_000, "2026-08": 107_000, "2026-09": 115_000, "2026-10": 128_000, "2026-11": 139_000}
CREATE = """
CREATE TABLE log.page_views (
    view_id   bigint PRIMARY KEY,
    player_id integer NOT NULL,
    page      text NOT NULL,
    viewed_at timestamptz NOT NULL
);
"""
# The rows of one month are spread evenly over it. hashint8 is a die that always shows the same numbers
FILL = """
INSERT INTO log.page_views
SELECT {before} + i, 1 + abs(hashint8(i + {before})::bigint) % 5000,
       (ARRAY['home', 'home', 'home', 'game', 'game', 'game', 'game', 'wallet', 'promo', 'help'])[1 + abs(hashint8(i * 31 + {before})::bigint) % 10],
       timestamptz '{first} 00:00+00' + (i - 0.5) / {n} * (timestamptz '{end} 00:00+00' - timestamptz '{first} 00:00+00')
FROM generate_series(1, {n}) AS i
"""


def after(month: str) -> str:
    """The month that comes next: 2026-12 -> 2027-01"""
    return (dt.date.fromisoformat(month + "-28") + dt.timedelta(days=4)).strftime("%Y-%m")


def fill(cur) -> int:
    cur.execute("SET LOCAL lock_timeout = '4s'")       # another window with an open transaction would hold this up, and nobody would know why
    cur.execute("DROP SCHEMA IF EXISTS log CASCADE")
    cur.execute("CREATE SCHEMA log")
    cur.execute(CREATE)
    before = 0
    for month, n in MONTHS.items():
        cur.execute(FILL.format(before=before, n=n, first=month + "-01", end=after(month) + "-01"))
        before += n
    return before


def main() -> None:
    from .app_activity import _connect
    try:
        conn = _connect()
    except Exception as exc:  # noqa: BLE001 - one clear line, no traceback
        sys.exit(f"Could not connect to your database: {str(exc).splitlines()[0]}")
    print("Writing a million page views into your database. This takes some seconds …")
    try:
        with conn, conn.cursor() as cur:        # one transaction: all of it happens, or none of it
            n = fill(cur)
    except Exception as exc:  # noqa: BLE001
        if "lock timeout" in str(exc):
            sys.exit("Nothing was changed. Another window still has an open transaction with these tables. Write ROLLBACK; in it, and try again.")
        sys.exit(f"Nothing was changed. Your database said:\n  {str(exc).strip().splitlines()[0]}")
    print(f"Done. There's a new schema with one table:\n  log.page_views    {n:,} rows, from January to November 2026")


if __name__ == "__main__":
    main()
