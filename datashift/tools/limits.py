"""Writes the deposit limits of the players into the player's own database, for task 3.F. Run it from the project folder:

    python -m datashift.tools.limits

It makes the schema `care` with three tables and one old procedure, and it never touches another schema. Everything in it is made up, and always the same.
It can run again at any time: then the schema is as it was at the beginning, and the player's own triggers and tables in it are gone.
"""
from __future__ import annotations

import sys

PLAYERS, LAST_DAY = 5000, "2026-11-30"
TABLES = """
CREATE TABLE care.limits (
    player_id   integer PRIMARY KEY,
    daily_limit numeric(10,2) NOT NULL CHECK (daily_limit > 0),
    changed_at  timestamptz NOT NULL
);
CREATE TABLE care.deposits (
    deposit_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    player_id  integer NOT NULL REFERENCES care.limits (player_id),
    amount     numeric(10,2) NOT NULL CHECK (amount > 0),
    status     text NOT NULL,
    paid_on    date NOT NULL
);
CREATE TABLE care.daily_totals (
    day       date NOT NULL,
    player_id integer NOT NULL,
    euros     numeric(10,2) NOT NULL
);
"""
# Somebody who has left the company wrote this one. It has two mistakes, and the player finds them: it can't run twice, and it counts deposits that failed
PROCEDURE = """
CREATE PROCEDURE care.close_day(the_day date)
LANGUAGE plpgsql AS $$
BEGIN
    -- Viktor, 2021: DON'T RUN THIS TWICE!!!
    INSERT INTO care.daily_totals (day, player_id, euros)
    SELECT paid_on, player_id, sum(amount)
    FROM care.deposits
    WHERE paid_on = the_day
    GROUP BY paid_on, player_id;
END;
$$;
"""
CREATE = TABLES + PROCEDURE
# hashint4 is a die that always shows the same numbers. Players 42, 77 and 78 are the ones in the guide
LIMITS = f"""
INSERT INTO care.limits
SELECT i, CASE i WHEN 42 THEN 50 WHEN 77 THEN 100 WHEN 78 THEN 50 ELSE (ARRAY[20, 50, 50, 100, 100, 100, 200, 200, 500, 1000])[1 + abs(hashint4(i)::bigint) % 10] END,
       timestamptz '2026-08-31 08:00+00' - i * interval '7 minutes'
FROM generate_series(1, {PLAYERS}) AS i
"""
# On a day, somewhat less than half of the players pay something in, once or twice. Nobody gets over the limit, and one of twenty deposits fails
DEPOSITS = f"""
INSERT INTO care.deposits (player_id, amount, status, paid_on)
SELECT l.player_id, round(l.daily_limit * (ARRAY[0.1, 0.2, 0.2, 0.3, 0.5])[1 + abs(hashint4(l.player_id * 97 + d * 31 + n)::bigint) % 5], 2),
       CASE WHEN abs(hashint4(l.player_id * 13 + d * 7 + n)::bigint) % 20 = 0 THEN 'failed' ELSE 'paid' END, date '{LAST_DAY}' - 90 + d
FROM care.limits AS l, generate_series(0, 90) AS d, generate_series(1, 2) AS n
WHERE abs(hashint4(l.player_id * 1009 + d)::bigint) % 100 < 45 AND (n = 1 OR abs(hashint4(l.player_id * 503 + d)::bigint) % 100 < 35)
ORDER BY d, l.player_id, n
"""


def fill(cur) -> int:
    cur.execute("SET LOCAL lock_timeout = '4s'")       # another window with an open transaction would hold this up, and nobody would know why
    cur.execute("DROP SCHEMA IF EXISTS care CASCADE")
    cur.execute("CREATE SCHEMA care")
    cur.execute(CREATE)
    cur.execute(LIMITS)
    cur.execute(DEPOSITS)
    return cur.rowcount


def main() -> None:
    from .app_activity import _connect
    try:
        conn = _connect()
    except Exception as exc:  # noqa: BLE001 - one clear line, no traceback
        sys.exit(f"Could not connect to your database: {str(exc).splitlines()[0]}")
    print("Writing limits and deposits into your database. This takes some seconds …")
    try:
        with conn, conn.cursor() as cur:        # one transaction: all of it happens, or none of it
            n = fill(cur)
        conn = _connect()
        with conn:
            conn.autocommit = True
            conn.execute("ANALYZE care.deposits")
    except Exception as exc:  # noqa: BLE001
        if "lock timeout" in str(exc):
            sys.exit("Nothing was changed. Another window still has an open transaction with these tables. Write ROLLBACK; in it, and try again.")
        sys.exit(f"Nothing was changed. Your database said:\n  {str(exc).strip().splitlines()[0]}")
    print(f"Done. There's a new schema with three tables and a procedure:\n  care.limits          {PLAYERS:,} players, each with a daily limit\n"
          f"  care.deposits        {n:,} deposits, from September to November 2026\n  care.daily_totals    empty\n  care.close_day       an old procedure")


if __name__ == "__main__":
    main()
