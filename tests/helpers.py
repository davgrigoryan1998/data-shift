"""Shared test helpers: a fake source database in DuckDB, and patches that point the checks at it."""
from __future__ import annotations

import os
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import duckdb

from datashift.paths import ROOT

REPO = Path(__file__).resolve().parent.parent


def remove(path: Path) -> None:
    """Delete a file or folder in a temporary place. Git makes its files read-only, and Windows won't delete those."""
    def writable(func, name, _exc):
        os.chmod(name, 0o700)
        func(name)
    if path.is_dir():
        shutil.rmtree(path, **{"onexc" if sys.version_info >= (3, 12) else "onerror": writable})
    else:
        path.unlink()


def fresh_root(*dirs: str) -> Path:
    """Empty the temporary project folder (keeping nothing), copy the partner feed in, and create folders."""
    for p in ROOT.iterdir():
        remove(p)
    shutil.copytree(REPO / "inbox", ROOT / "inbox")
    for d in dirs:
        (ROOT / d).mkdir(parents=True, exist_ok=True)
    return ROOT


def make_source(n: int = 20000) -> duckdb.DuckDBPyConnection:
    """A Playline bets table like the one Level 1 asks for: about a year of bets, mostly settled, some open."""
    src = duckdb.connect()
    src.execute("SET TimeZone = 'UTC'")
    src.execute(f"""
        CREATE TABLE bets AS
        SELECT i AS bet_id, 1 + (i * 7) % 900 AS player_id, 1 + i % 20 AS game_id,
               CAST(1 + (i % 50) * 0.5 AS DECIMAL(10,2)) AS stake,
               CAST(0 AS DECIMAL(10,2)) AS payout,
               CASE WHEN i % 5 = 0 THEN 'won' WHEN i % 7 = 0 THEN 'open' WHEN i % 23 = 0 THEN 'cancelled' ELSE 'lost' END AS status,
               TIMESTAMPTZ '2025-11-01 00:00:00+00' + to_seconds(i * 1571) AS placed_at
        FROM range(1, {n} + 1) t(i)""")
    src.execute("ALTER TABLE bets ADD COLUMN settled_at TIMESTAMPTZ")
    src.execute("ALTER TABLE bets ADD COLUMN updated_at TIMESTAMPTZ")
    src.execute("""UPDATE bets SET payout = CASE WHEN status = 'won' THEN stake * 2 ELSE 0 END,
                   settled_at = CASE WHEN status = 'open' THEN NULL ELSE placed_at + INTERVAL 2 HOUR END,
                   updated_at = CASE WHEN status = 'open' THEN placed_at ELSE placed_at + INTERVAL 2 HOUR END""")
    return src


class FakeConn:
    """Stands in for a psycopg connection in checks that only use it as a context manager."""

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def pg_to_duck(sql: str) -> str:
    """The few Postgres-only bits of the reference queries, in DuckDB dialect."""
    import re
    sql = re.sub(r"to_char\(([\w.]+), 'YYYY-MM-DD'\)", r"strftime(\1, '%Y-%m-%d')", sql)
    return re.sub(r"to_char\(([\w.]+), 'YYYY-MM'\)", r"strftime(\1, '%Y-%m')", sql)


def add_players(src, n: int = 900) -> None:
    """A players table to go with make_source(): ids 1..n, registered over two years, three countries."""
    src.execute(f"""
        CREATE TABLE players AS
        SELECT i AS player_id, 'user' || i AS username, 'user' || i || '@example.com' AS email,
               CASE i % 3 WHEN 0 THEN 'Malta' WHEN 1 THEN 'Estonia' ELSE 'Brazil' END AS country,
               CASE i % 2 WHEN 0 THEN 'organic' ELSE 'affiliate' END AS signup_channel,
               TIMESTAMPTZ '2024-11-01 00:00:00+00' + to_seconds(i * 70000) AS registered_at,
               TIMESTAMPTZ '2024-11-01 00:00:00+00' + to_seconds(i * 70000) AS updated_at
        FROM range(1, {n} + 1) t(i)""")
    src.execute("""CREATE TABLE games AS SELECT i AS game_id, 'Game ' || i AS name,
                   CASE WHEN i % 2 = 0 THEN 'slots' ELSE 'football' END AS category, CAST(0.10 AS DECIMAL(10,2)) AS min_stake
                   FROM range(1, 21) t(i)""")


def arrow(con, sql: str):
    res = con.execute(sql)
    return res.fetch_arrow_table() if hasattr(res, "fetch_arrow_table") else res.to_arrow_table()


def run_in_root(con, sql: str) -> list:
    """Run SQL with relative paths resolved from the temporary project folder, like a player's script would."""
    import os
    cwd = os.getcwd()
    os.chdir(ROOT)
    try:
        return con.execute(sql).fetchall()
    finally:
        os.chdir(cwd)


def blocks(mid: str, lang: str = "", phase: int = 0) -> list[str]:
    """The code blocks of a task's guide (or of step 1, 2, 3… of an incident) in one language ("" = terminal commands),
    without the indentation of a list."""
    from datashift.content import MISSIONS
    text = MISSIONS[mid]["phases"][phase - 1]["text"] if phase else MISSIONS[mid]["body"]
    found = re.findall(r"^( *)```(\w*)(?: watch)?\n(.*?)^ *```", text, re.S | re.M)
    return [re.sub(f"^{pad}", "", code, flags=re.M) for pad, kind, code in found if kind == lang]


def clean_feed() -> str:
    """pipelines/clean_feed.py after 2.6: the query of step 3, changed like step 4 says, in the guide's frame."""
    query = blocks("2.6", "sql")[3].strip().rstrip(";")
    query = query[:query.index("\nWHERE")] + "\nWHERE test IS NOT TRUE"
    query = query.replace("SELECT round_id,", "SELECT DISTINCT round_id, ts AS played_at, schema_version, coalesce(game.code, game_code) AS game_code,\n"
                          "       CAST(coalesce(CAST(win.amount AS DECIMAL(10,2)), win_cents / 100, 0) AS DECIMAL(10,2)) AS win,")
    frame = blocks("2.6", "python")[0]
    assert "-- your query goes here" in frame
    return frame.replace("-- your query goes here", query)


def tries(mid: str) -> list[list[str]]:
    """The lines of a guide that try one function: python -c "from generator.generate import *; print(…)". Without the word python."""
    import shlex
    return [shlex.split(b)[1:] for b in blocks(mid) if b.startswith('python -c "')]


def try_it(args: list[str], cwd=None) -> str:
    """Runs such a line in the project folder. Gives back what the terminal shows, errors too."""
    import os
    import subprocess
    import sys
    p = subprocess.run([sys.executable, *args], cwd=cwd or ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    return (p.stdout + p.stderr).strip()


GAMES = ["Champions League", "La Liga", "Roland Garros", "NBA Finals", "Lucky Sevens", "Viking Reels", "Blackjack Pro", "Serie A",
         "US Open", "Euro Cup", "Pirate Bay", "Fruit Party", "Mega Wheel", "Speed Roulette", "Bundesliga", "Copa America"]
MAKE_TRANSACTION = '''
def make_transaction(transaction_id, players, now):
    player = random.choice(players)
    kind = random.choices(["deposit", "withdrawal", "bonus"], weights=[60, 30, 10])[0]
    return (transaction_id, player[0], round(random.uniform(5, 500), 2), kind, player[5] + (now - player[5]) * random.random())
'''


def generator(task: str) -> str:
    """generator/generate.py as the guides build it, after task 1.3, 1.5 or 1.B, with the player's own parts filled in."""
    def put(code: str, old: str, new: str) -> str:
        assert code.count(old) == 1, f"{old!r} is there {code.count(old)} times"
        return code.replace(old, new)

    *pieces, old_main = blocks("1.3", "python")
    if task == "1.3":
        return "\n\n".join([*pieces, old_main])
    tables, games, make_bet, main = blocks("1.5", "python")
    last = '    (4, "Royal Roulette", "roulette", 0.50),\n'
    kinds = ["football", "tennis", "slots", "roulette"]
    games = put(games, last, last + "".join(f'    ({i}, "{name}", "{kinds[i % 4]}", 0.50),\n' for i, name in enumerate(GAMES, 5)))
    tail = old_main[old_main.index("if __name__"):]
    code = "\n\n".join([*pieces, tables, games, make_bet, MAKE_TRANSACTION, main, tail])
    if task == "1.5":
        return code
    options, seeds, clock = blocks("1.B", "python")
    code = put(code, "def main():\n    now = datetime.now(timezone.utc)\n", "def main():\n" + options + seeds + clock)
    code = put(code, "def make_players(n):\n    now = datetime.now(timezone.utc)\n", "def make_players(n, now):\n")
    code = put(code, "make_players(1000)", "make_players(args.players, now)")
    return "import argparse\n" + put(code, "100_001", "args.bets + 1")


def failed(rep) -> list[tuple]:
    return [(c["label"], c["detail"]) for c in rep.items if not c["ok"]]


DBT_EXE = os.environ.get("DATASHIFT_DBT") or shutil.which("dbt")


class DbtProject:
    """For test classes that work in the temporary project's dbt folder with real dbt, like a player does."""

    def write(self, rel: str, text: str) -> None:
        p = ROOT / "dbt" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def dbt(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([DBT_EXE, *args, "--no-use-colors"], cwd=ROOT / "dbt", capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=300)

    def build(self) -> subprocess.CompletedProcess:
        out = self.dbt("build")
        self.assertEqual(out.returncode, 0, out.stdout[-3000:])
        return out

    def passes(self, rep) -> None:
        self.assertEqual(failed(rep), [])
        self.assertTrue(rep.passed)

    def ask(self, sql: str) -> list[tuple]:
        """A query at the prompt of `duckdb -readonly data/warehouse.duckdb`."""
        with duckdb.connect(str(ROOT / "data" / "warehouse.duckdb"), read_only=True) as con:
            return con.execute(sql).fetchall()

    def shows(self, sample: str, out: subprocess.CompletedProcess) -> None:
        """dbt really prints the lines that the guide shows (apart from the order, the dots and the seconds)."""
        printed = [re.sub(r"^[\d:]+ +", "", line).strip() for line in out.stdout.splitlines()]
        for line in sample.strip().splitlines():
            want = re.sub(r"^\d+ of \d+ ", "", line.strip()).split(" ...")[0].split("...")[0].split(" …")[0].strip()
            self.assertTrue(any(want in got for got in printed), f"{want!r} isn't in dbt's output:\n" + "\n".join(printed[-30:]))


def start_postgres(cls) -> None:
    """A throwaway Postgres for one test class: its own name, a free port, no volume. Settings go to the test's .env."""
    from datashift.checks import base
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    (ROOT / ".env").write_text(f"POSTGRES_USER=test\nPOSTGRES_PASSWORD=test-only\nPOSTGRES_DB=test\nPOSTGRES_PORT={port}\n")
    name = f"datashift-test-{os.getpid()}-{cls.__name__.lower()}"
    subprocess.run(["docker", "run", "-d", "--rm", "--name", name, "--env-file", str(ROOT / ".env"),
                    "-p", f"127.0.0.1:{port}:5432", "-p", f"[::1]:{port}:5432", "postgres:16"],
                   check=True, capture_output=True, timeout=300)
    cls.addClassCleanup(subprocess.run, ["docker", "stop", name], capture_output=True, timeout=60)
    for _ in range(60):
        try:
            base.connect().close()
            return
        except base.DatabaseError:
            time.sleep(0.5)
    raise RuntimeError("The test database didn't start")
