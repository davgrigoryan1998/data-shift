"""Writes the wallets of the players into the player's own database, for task 3.T. Run it from the project folder:

    python -m datashift.tools.wallets

It makes the schema `wallet` with two tables, and it never touches another table. All owners and amounts are made up, and always the same.
It can run again at any time: then everything is as it was at the beginning, also after a wrong payout.
"""
from __future__ import annotations

import datetime as dt
import random
import sys

MIA, LEO = 1, 2                             # the two wallets for the experiments. The job only has to do with the others
FIRST, WALLETS, WITH_BONUS = 101, 400, 287  # the wallets 101 to 500, and how many of them wait for a bonus
TWO, THREE = 58, 14                         # so many of them wait for two bonuses, and for three
OLD = 160                                   # bonuses that were paid long ago
CREATE = """
CREATE TABLE wallet.accounts (
    account_id integer PRIMARY KEY,
    owner      text NOT NULL UNIQUE,
    balance    numeric(10,2) NOT NULL CHECK (balance >= 0)
);
CREATE TABLE wallet.payouts (
    payout_id  integer PRIMARY KEY,
    account_id integer NOT NULL REFERENCES wallet.accounts (account_id),
    amount     numeric(10,2) NOT NULL CHECK (amount > 0),
    created_at timestamptz NOT NULL,
    paid_at    timestamptz
);
"""


def accounts() -> list[tuple]:
    """(account_id, owner, balance)"""
    rnd = random.Random(31)
    return [(MIA, "mia", 100), (LEO, "leo", 50)] + [(i, f"player_{i}", rnd.randint(0, 400) / 2) for i in range(FIRST, FIRST + WALLETS)]


def payouts() -> list[tuple]:
    """(payout_id, account_id, amount, created_at, paid_at). The old ones are already in the balances."""
    rnd = random.Random(32)
    ids = range(FIRST, FIRST + WALLETS)
    summer, now = dt.datetime(2026, 8, 3, 9, tzinfo=dt.timezone.utc), dt.datetime(2026, 11, 28, 8, tzinfo=dt.timezone.utc)
    old = [(rnd.choice(ids), rnd.choice((5, 10, 15)), summer + dt.timedelta(minutes=37 * n), summer + dt.timedelta(days=7)) for n in range(OLD)]
    lucky = rnd.sample(ids, WITH_BONUS)
    waiting = lucky + lucky[:TWO + THREE] + lucky[:THREE]
    rnd.shuffle(waiting)
    new = [(who, rnd.choice((5, 10, 15, 20)), now + dt.timedelta(minutes=n), None) for n, who in enumerate(waiting)]
    return [(n, *row) for n, row in enumerate(old + new, 1)]


def right() -> dict[int, float]:
    """The balance of every wallet after the job: each waiting bonus exactly once."""
    out = {i: float(b) for i, _, b in accounts() if i >= FIRST}
    for _, who, amount, _, paid in payouts():
        out[who] += 0 if paid else amount
    return out


def fill(cur) -> tuple[int, int]:
    """Write both tables with an open cursor. Returns the number of waiting bonuses and what they are worth."""
    # Another window with an open transaction would hold this up, and nobody would know why.
    cur.execute("SET LOCAL lock_timeout = '4s'")
    cur.execute("CREATE SCHEMA IF NOT EXISTS wallet")
    cur.execute("DROP TABLE IF EXISTS wallet.payouts, wallet.accounts")
    cur.execute(CREATE)
    for table, rows in (("accounts", accounts()), ("payouts", payouts())):
        with cur.copy(f"COPY wallet.{table} FROM STDIN") as copy:
            for row in rows:
                copy.write_row(row)
    waiting = [p[2] for p in payouts() if p[4] is None]
    return len(waiting), sum(waiting)


def main() -> None:
    from .app_activity import _connect
    try:
        conn = _connect()
    except Exception as exc:  # noqa: BLE001 - one clear line, no traceback
        sys.exit(f"Could not connect to your database: {str(exc).splitlines()[0]}")
    print("Writing the wallets into your database …")
    try:
        with conn, conn.cursor() as cur:        # one transaction: all of it happens, or none of it
            n, euros = fill(cur)
    except Exception as exc:  # noqa: BLE001
        if "lock timeout" in str(exc):
            sys.exit("Nothing was changed. Another window still has an open transaction with these tables. Write ROLLBACK; in it, and try again.")
        sys.exit(f"Nothing was changed. Your database said:\n  {str(exc).strip().splitlines()[0]}")
    print(f"Done. There's a new schema with two tables:\n  wallet.accounts    {WALLETS + 2} wallets\n  wallet.payouts     {OLD} old bonuses, and {n} that are waiting (€{euros:,})")


if __name__ == "__main__":
    main()
