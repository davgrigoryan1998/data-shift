"""Errors that the player copies out of a tool: the lines that matter, the right place, and the same explanation as in the checks.

The texts in tests/pasted are real. Each file has the player's files first, and then the message, exactly like the tool shows it.
Only the longest logs lost some lines in the middle. For a new error: a new file there, and a new line in CASES."""
import json
import os
import random
import re
import shutil
import socket
import subprocess
import tempfile
import time
import traceback
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from tests import helpers
from tests.test_server import request
from tests.test_pyerrors import STOPPED, UNREADABLE, fail
from tests.test_sqlerrors import HINT, KEYS, MESSAGES, QUERIES, RULES, TABLES, Postgres, marked, position
from datashift import pasted, pyerrors, sqlerrors
from datashift.checks import base, livecode
from datashift.content import MISSIONS
from datashift.content.sample import SAMPLE
from datashift.paths import ROOT

TEXTS = Path(__file__).parent / "pasted"
BY_HAND = "Work it out by hand"
SEMICOLON = "so a `;` at its end stands in the middle", "Delete the `;`"
CONTRACT = "`player_id` is `INTEGER` in the query, and the contract says `BIGINT`", "`cast(player_id as bigint) as player_id`"

# The text, the tool, the place, what's marked there, a part of both sentences, and a part of "How to read it".
CASES = [
    # Python
    ("bet", "python", "`practice/bet.py`, line 6", "mony", "the name `mony`", "`money`?", ""),
    ("colon", "python", "`practice/colon.py`, line 4", '"won"', "the `:` is missing", "Write `:`", ""),
    ("open", "python", "`practice/open.py`, line 1", "[", "nothing closes it", "the `]` at the end of line 3", ""),
    ("clean_all", "python", "`etl/helpers.py`, line 4", 'float(row["stake"])', '`"free"` isn\'t a number', "the right column", "Read it from the end. The last line says what went wrong. Just above it"),
    ("chain", "python", "`etl/chain.py`, line 15", "txt", "the name `txt`", "`text`?", "There are 3 errors in this text"),
    ("load", "python", "`etl/load.py`, line 7, in the query of line 21", "b.stak", "no column `stak` in `bets`", "`b.stake`?", "The database stopped this, not Python"),
    ("duck", "python", "`etl/duck.py`, line 5", '\\"won\\"', "Double quotes are for the names of columns", "`'won'`", "The database stopped this, not Python"),
    ("get", "python", "`etl/get.py`, line 1", "import requests", "isn't installed", "start with `(.venv)`", ""),
    # a script that never started
    ("noscript_name", "python", "", None, "no file `practice/bett.py`", "`practice/bet.py`?", "nothing in your code is wrong"),
    ("noscript_folder", "python", "", None, "no file `bet.py`", "`python practice/bet.py`", "nothing in your code is wrong"),
    ("noscript_twice", "python", "", None, "no file `practice/practice/bet.py`", "go up with `cd ..`", "nothing in your code is wrong"),
    ("pip", "pip", "", None, "a package with the name `fakr`", "`faker`?", ""),
    # pytest
    ("pytest", "pytest", "`fan-shop-pipeline/tests/test_clean.py`, line 7", 'assert clean(row)["stake"] == 12.0', "The code gives `12.5`, and the test wants `12.0`", BY_HAND, "2 tests have a problem here"),
    ("pytest_short", "pytest", "`fan-shop-pipeline/tests/test_clean.py`, line 7", 'assert clean(row)["stake"] == 12.0', "The code gives `12.5`, and the test wants `12.0`", BY_HAND, "2 tests have a problem here"),
    ("pytest_many", "pytest", "`fan-shop-pipeline/tests/test_a.py`, line 60", "tmp_path.joinpth", "no `.joinpth`", "`.joinpath`?", "13 tests have a problem here"),
    ("pytest_import", "pytest", "`fan-shop-pipeline/tests/test_b.py`, line 1", "from pipelin.revenue import share", "the name `pipelin`", "`pipeline`?", "`E` marks the lines"),
    ("pytest_syntax", "pytest", "`fan-shop-pipeline/pipeline/revenue.py`, line 1", ")", "the `:` is missing", "Write `:`", "`E` marks the lines"),
    # databases
    ("psql_prompt", "sql", "Line 1 of your query", "username", "`GROUP BY country` makes one row", "`max(username)`", ""),
    ("pglog", "sql", "Line 1 of your query", "usernme", "no column `usernme`", "`username`?", "`8` counts the letters"),
    ("psql_file", "sql", "", None, "", "", ""),
    # dbt
    ("dbt_two", "dbt", "`dbt/models/staging/stg_bets.sql`, line 5", "stak", "The only `stak` is the new name", "a typing mistake", "There are 3 errors in this text"),
    ("dbt_column", "dbt", "`dbt/models/staging/stg_games.sql`, line 7", ";", *SEMICOLON, "`LINE 11` counts in the SQL that dbt made out of your file"),
    ("dbt_tests", "dbt", "`dbt/models/staging/stg_games.sql`, line 7", ";", *SEMICOLON, "In your file, it's line 7"),
    ("dbt_semicolon", "dbt", "`dbt/models/staging/stg_players.sql`", None, *CONTRACT, "There are 3 errors in this text"),
    ("dbt_table", "dbt", "`dbt/models/staging/stg_players.sql`", None, *CONTRACT, "There are 4 errors in this text"),
    ("dbt_jinja", "dbt", "`dbt/models/marts/dim_players.sql`, line 7", "{{ ref('stg_players') }", "The `{{` isn't closed", "`}}`", ""),
    ("dbt_ref", "dbt", "`dbt/models/staging/stg_players.sql`, line 8", "{{ ref('country_code') }}", "no model and no seed with the name `country_code`", "`country_codes`?", ""),
    ("dbt_source", "dbt", "`dbt/models/staging/stg_players.sql`, line 7", "{{ source('raw', 'player') }}", "no table `player`", "`players`?", ""),
    ("dbt_snapshot", "dbt", "`dbt/snapshots/players_history.yml`, line 7", "updated_at", "the column `updated_at` in `stg_players`, and that model doesn't have it", "`dbt/models/staging/stg_players.sql`", ""),
    ("dbt_comma", "dbt", "`dbt/models/marts/dim_players.sql`, line 6", "registered_at", "There's no comma after it, so `updated_at` is its new name", "between `registered_at` and `updated_at`", "In your file, it's line 6"),
    ("dbt_relation", "dbt", "`dbt/snapshots/players_history.yml`, line 3", "stg_players", "only a word here", "`ref('stg_players')`", ""),
    ("dbt_strategy", "dbt", "`dbt/snapshots/players_history.yml`, line 4", "config:", "`strategy` is missing", "`strategy: timestamp`", ""),
    ("dbt_spaces", "dbt", "`dbt/snapshots/players_history.yml`, line 4", "config:", "The number of spaces at the start of this line", "Give it 4 spaces, like `relation:` has", ""),
    ("dbt_yaml", "dbt", "`dbt/models/staging/_models.yml`, line 4", "-", "After the `-`, there must be a space", "`- name: stg_bets`", "dbt got lost near line 5"),
    ("dbt_dash", "dbt", "`dbt/models/marts/_exposures.yml`, line 5", "label:", "The number of spaces at the start of this line", "Give it 4 spaces, like `name:` has", ""),
    ("dbt_owner", "dbt", "`dbt/models/marts/_exposures.yml`, line 8", "owner: Maya", "`owner:` can't have its value in the same line", "Write `name: Maya` in the line below", ""),
    ("dbt_exposure", "dbt", "`dbt/models/marts/_exposures.yml`, line 12", "ref('mart_daily_markets')", "no model and no seed with the name `mart_daily_markets`", "`mart_daily_market`?", ""),
    ("dbt_twice", "dbt", "`dbt/models/marts/_exposures.yml`, line 14", "name: launch_page", "The name `launch_page` is there twice", "Delete one of them", ""),
    ("dbt_target", "dbt", "`dbt/profiles.yml`, line 8", "rehearsal:", "it starts in the wrong column", "exactly below `dev:`, with 4 spaces", ""),
    ("dbt_copy", "dbt", "`dbt/models/staging/stg_games.sql`", None, "dbt works in the file `rehearsal.duckdb` now, and there's no schema `raw` in it", "`copy data\\warehouse.duckdb data\\rehearsal.duckdb`", "There are 3 errors in this text"),
    ("dbt_changed", "dbt", "`dbt/models/staging/stg_games.sql`, line 1", "category", "The app's table `raw.games` has no column `category`", "`new_name AS category`", "In your file, it's line 1"),
    # Airflow: with its Copy button, and with the mouse
    ("airflow_copy_load", "python", "`pipelines/load.py`, line 6", "RATES[currency]", '`RATES` has no key `"NOK"`', "`RATES.get(currency, …)`", "the log only says `Bash command failed`"),
    ("airflow_mouse_load", "python", "`pipelines/load.py`, line 6", "RATES[currency]", '`RATES` has no key `"NOK"`', "`RATES.get(currency, …)`", "the log only says `Bash command failed`"),
    ("airflow_copy_count", "python", "`airflow/dags/nightly.py`, line 13", 'rows["players"]', '`rows` has no key `"players"`', '`if "players" in rows:`', "Airflow's page shows it the other way round"),
    ("airflow_mouse_count", "python", "`airflow/dags/nightly.py`, line 13", 'rows["players"]', '`rows` has no key `"players"`', '`if "players" in rows:`', "Airflow's page shows it the other way round"),
    ("airflow_copy_missing", "python", "", None, "no file `pipelines/lod.py`", "`pipelines/load.py`?", "nothing in your code is wrong"),
    # Spark
    ("spark_marts", "spark", "`cloud/jobs/marts.py`, line 10", "stak", "no column `stak`", "`stake`?", "Look for `Traceback`"),
    ("spark_sql", "spark", "`cloud/jobs/sql.py`, line 6, in the query of line 5", "stak", "no column `stak`", "`stake`?", "Look for `Traceback`"),
    ("spark_read", "spark", "`cloud/jobs/read.py`, line 4", '"/cloud/lake/bets"', "nothing at `/cloud/lake/bets`", "inside of its container", "Look for `Traceback`"),
    ("spark_typo", "spark", "`cloud/jobs/typo.py`, line 5", "stak", "A DataFrame has no `.stak`", "`.stake`?", "Look for `Traceback`"),
]

# The 13 tests that fail in pytest_many: what's marked, and a part of both sentences.
PYTEST = {
    "ERROR at setup of test_fixture": ("tmp_path.joinpth", "no `.joinpth`", "`.joinpath`?"),
    "ERROR at setup of test_no_fixture": ("def test_no_fixture(tmp_dir):", "nothing with the name `tmp_dir`", "`@pytest.fixture`"),
    "test_decimals": ('assert revenue(ORDERS, {"EUR": 1})[0][1] == 0.3', "only the last digit isn't", "`== pytest.approx(0.3)`"),
    "test_list": ('assert revenue(ORDERS, {"EUR": 1}) == [("2026-12-01", 0.4)]', "The entry with the index 0 is different (the first one)", BY_HAND),
    "test_dict": ('assert newest(ORDERS)[0] == {"id": 1, "day": "2026-12-01", "price": 0.1, "currency": "SEK", "status": "paid"}', "One key has another value. The code gives `{'currency': 'EUR'}`", BY_HAND),
    "test_missing_rate": ('rates[order["currency"]]', '`rates` has no key `"EUR"`. It has `"SEK"`', '`rates.get(order["currency"], …)`'),
    "test_length": ("assert len(newest(ORDERS)) == 3", "The code gives `2`, and the test wants `3`", BY_HAND),
    "test_in": ('assert "2026-12-02" in [day for day, _ in revenue(ORDERS, {"EUR": 1})]', "`'2026-12-02'` isn't in `['2026-12-01']`", BY_HAND),
    "test_message": ('assert total > 0.5, "too small"', "This isn't true: `0.25 > 0.5`", BY_HAND),
    "test_zero": ("part / whole", "`whole` is 0 here", "`part / whole if whole else 0`"),
    "test_text": ("assert str(share(1, 4)) == 0.25", "`'0.25'` is a text, and `0.25` is a number", "`float(…)`"),
    "test_none": ('assert ORDERS.sort(key=lambda o: o["id"])', 'This gave `None`, and for `assert`, that means "no"', "`.sort()`"),
    "test_raises": ("with pytest.raises(KeyError):", "expects an error here (`KeyError`)", "`raise`"),
}

# Every error in the long texts of dbt.
DBT = [
    ("dbt_two", "stg_games", "`dbt/models/staging/stg_games.sql`, line 7", ";", *SEMICOLON),
    ("dbt_changed", "stg_players", "`dbt/models/staging/stg_players.sql`, line 3", "p.signup_channel", "The app's table `raw.players` has no column `signup_channel`", "`DESCRIBE raw.players;`"),
    ("dbt_two", "stg_players", "`dbt/models/staging/stg_players.sql`, line 3", "p.usernme", "no column `usernme`", "`p.username`?"),
    ("dbt_table", "dim_players", "`dbt/models/marts/dim_players.sql`, line 7", "stg_playrs", "no table `stg_playrs`", "`stg_players`? Write `{{ ref('stg_players') }}`"),
    ("dbt_table", "fct_bets", "`dbt/models/marts/fct_bets.sql`, line 11", "form", "no word `form`", "Write `FROM`"),
    ("dbt_tests", "accepted_values_stg_bets_bet_id__1__2", "`dbt/models/staging/_models.yml`", None, "This isn't a mistake in your SQL. The test found 99998 rows that break its rule", "Look at them: the query of the test is in `dbt/target/compiled/"),
]


def parts(name: str) -> tuple[dict[str, str], str]:
    """A file of tests/pasted: the player's files, and the message."""
    found = re.split(r"^### (.+)\n", (TEXTS / f"{name}.txt").read_text(encoding="utf-8"), flags=re.M)[1:]
    files = dict(zip(found[::2], found[1::2]))
    return files, files.pop("message")


def put(path: Path | str, text: str, home: Path = ROOT) -> Path:
    file = home / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text, encoding="utf-8")
    return file


# Nobody reached the database: the words of psycopg, DuckDB, psql and DBeaver, and what the page says about them.
SERVER = 'connection to server at "localhost" (::1), port 5432 failed: '
REFUSED = "Connection refused (0x0000274D/10061)\n\tIs the server running on that host and accepting TCP/IP connections?"
CLOSED = "server closed the connection unexpectedly\n\tThis probably means the server terminated abnormally\n\tbefore or while processing the request."
SLOW = "psycopg.errors.ConnectionTimeout: connection timeout expired"
PSYCOPG = "psycopg.OperationalError: connection failed: "
DUCK = '_duckdb.IOException: IO Error: Unable to connect to Postgres at "host=localhost port=5432 dbname=playline user=playline connect_timeout=5": '
OFF = "Nobody answers at `localhost`, port `5432`. So the database isn't running.", "run `docker compose up -d` in the project folder"
AWAY = [
    (PSYCOPG + SERVER + REFUSED, *OFF),
    (DUCK + SERVER + REFUSED + "\n" + SERVER.replace("::1", "127.0.0.1") + REFUSED, *OFF),
    ("psql: error: " + SERVER + REFUSED.replace(" (0x0000274D/10061)", ""), *OFF),
    (SLOW, "Nobody answered in time. So the database isn't running.", OFF[1]),
    (SLOW + "\nMultiple connection attempts failed. All failures were:\n- host: 'localhost', port: 5432, hostaddr: '::1': connection timeout expired\n- host: 'localhost', port: 5432, hostaddr: '127.0.0.1': connection timeout expired", *OFF),
    ("Connection to localhost:5432 refused. Check that the hostname and port are correct and that the postmaster is accepting TCP/IP connections.", *OFF),
    ("Подключение по адресу localhost:5432 отклонено. Проверьте, что хост и порт указаны правильно и что postmaster принимает TCP/IP-соединения.", *OFF),
    ("localhost:5432 への接続が拒絶されました。ホスト名とポート番号が正しいことと、postmaster がTCP/IP接続を受け付けていることを確認してください。", *OFF),
    (PSYCOPG + SERVER.replace("5432", "5423") + REFUSED, "Nobody answers at `localhost`, port `5423`.", "Your database uses the port `5432`."),
    ("psycopg.OperationalError: failed to resolve host 'db': [Errno 11001] getaddrinfo failed", "`db` is an address inside of Docker", "the address is `localhost`"),
    (DUCK.replace("localhost", "db") + 'could not translate host name "db" to address: Name or service not known', "`db` is an address inside of Docker", "the address is `localhost`"),
    ("psycopg.OperationalError: failed to resolve host 'localhots': [Errno 11001] getaddrinfo failed", "no computer with the name `localhots`", "Look for a typing mistake"),
    (PSYCOPG + SERVER + 'FATAL:  password authentication failed for user "playline"', "doesn't accept this password for the user `playline`", "Compare it with `POSTGRES_PASSWORD`"),
    (DUCK + SERVER + 'FATAL:  password authentication failed for user "postgres"', "doesn't accept this password for the user `postgres`", "In your `.env`, the user is `playline`."),
    ('SQL Error [28P01]: FATAL: password authentication failed for user "postgres"', "doesn't accept this password for the user `postgres`", "In your `.env`, the user is `playline`."),
    (PSYCOPG + SERVER + "fe_sendauth: no password supplied", "wants a password", "`load_dotenv()`"),
    ("The server requested SCRAM-based authentication, but no password was provided.", "wants a password", "`POSTGRES_PASSWORD`"),
    (DUCK + SERVER + "fe_sendauth: no password supplied", "wants a password", "`PGPASSWORD`"),
    (PSYCOPG + SERVER + 'FATAL:  database "playlin" does not exist', "it has no database with the name `playlin`", "In your `.env`, the name is `playline`."),
    ('FATAL: database "playline" does not exist', "it has no database with the name `playline`", "only when it starts for the first time"),
    ('psql: error: connection to server on socket "/var/run/postgresql/.s.PGSQL.5432" failed: FATAL:  role "postgres" does not exist', "it has no user with the name `postgres`", "In your `.env`, the name is `playline`."),
    (PSYCOPG + SERVER + "FATAL:  the database system is starting up", "The database is just starting.", "Wait a few seconds"),
    (PSYCOPG + SERVER + CLOSED, "The database is just starting.", "Wait a few seconds"),            # Docker opens the port before Postgres is ready
    ("psycopg.OperationalError: consuming input failed: " + CLOSED, "stopped while your script was working", "and then your script once more"),
    ("psycopg.errors.AdminShutdown: terminating connection due to administrator command", "stopped while your script was working", "and then your script once more"),
]


class PastedCase(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root("practice", "etl", "sql")
        folder = tempfile.TemporaryDirectory(prefix="datashift-test-")
        self.addCleanup(folder.cleanup)
        self.shop = Path(folder.name).resolve() / "fan-shop-pipeline"
        self.enterContext(mock.patch.object(pasted, "SHOP", self.shop))
        self.enterContext(mock.patch.object(fail, "folder", str(ROOT / "practice"), create=True))

    def case(self, name: str) -> str:
        """The message, and the files that it's about are in the project."""
        files, text = parts(name)
        home = self.shop if name.startswith("pytest") else ROOT
        for path, content in files.items():
            put(path, content, home)
        return text.replace("<ROOT\\\\>", str(home).replace("\\", "\\\\")).replace("<ROOT>", str(home))

    def read(self, text: str, code: str = "", tables=None) -> dict:
        """Like the page, but read() itself would hide every crash."""
        out = pasted._read(text, code, tables) or {**pasted._answer(""), "rows": []}
        json.dumps(out)
        why = out["why"] or {"what": "", "fix": ""}
        for said in (out["how"], out["note"], out["where"], why["what"], why["fix"]):
            self.assertEqual(said.count("`") % 2, 0, said)
        for said in (out["how"], out["note"], why["what"]):
            self.assertRegex(said, r"^$|[.?]$")
        self.assertEqual(sum(row.get("flag") == "what" for row in out["rows"]), 1 if out["kind"] else 0)
        return out

    def says(self, out: dict, where: str, mark: str | None, what: str, fix: str) -> None:
        self.assertEqual(out["where"], where)
        why = out["why"] or {"what": "", "fix": "", "lines": []}
        self.assertIn(what, why["what"])
        self.assertIn(fix, why["fix"])
        self.assertEqual(marked(why), mark)


class RealTextsTest(PastedCase):
    def test_what_it_says(self):
        for name, kind, where, mark, what, fix, how in CASES:
            with self.subTest(name):
                out = self.read(self.case(name))
                self.says(out, where, mark, what, fix)
                self.assertEqual(out["kind"], kind)
                self.assertIn(how, out["how"])
                self.assertEqual(out["needs"], "" if what else "query")
                self.assertEqual(out["note"], "")
        self.assertEqual({c[0] for c in CASES}, {f.stem for f in TEXTS.iterdir()})

    def test_the_lines_that_matter(self):
        """The page shows a few lines of a long text. The two with a flag are always there, and no line gets lost."""
        for name, kind, where, *_ in CASES:
            with self.subTest(name):
                text = self.case(name)
                out = self.read(text)
                rows = out["rows"]
                self.assertEqual(sum(row.get("more", 1) for row in rows), sum(1 for line in pasted._clean(text) if line.strip()))
                self.assertLessEqual(len(rows), 14)
                self.assertFalse(any("more" in a and "more" in b for a, b in zip(rows, rows[1:])))
                flags = {row["flag"]: row["text"] for row in rows if row.get("flag")}
                self.assertIn(out["said"].split("\n")[0].partition(": ")[2] or out["said"], flags["what"])
                if kind == "sql":
                    self.assertRegex(flags.get("where", "LINE 1: "), r"^LINE 1: ")
                elif name in ("dbt_relation", "dbt_strategy", "dbt_target"):          # dbt doesn't name the file, so the game looked for it
                    self.assertNotIn("where", flags)
                elif where and not re.search(r"depends on|FilePath\(", flags["what"]):         # there, both stand in one line
                    file = re.match(r"`(?:dbt/models/|fan-shop-pipeline/)?(.+?)`", where)[1].rpartition("/")[2]
                    self.assertIn(file, flags["where"])
                    if (line := re.search(r"line (\d+)$", where)) and kind != "dbt":
                        self.assertRegex(flags["where"], rf"(?::|line ){line[1]}\b")

    def test_it_opens_the_file(self):
        out = self.read(self.case("bet"))
        self.assertEqual(out["open"], f"{(ROOT / 'practice' / 'bet.py').resolve().as_posix()}:6")
        self.assertTrue(self.read(self.case("dbt_semicolon"))["open"].endswith("/dbt/models/staging/stg_players.sql:1"))
        self.assertEqual(self.read(self.case("pip"))["open"], "")

    def test_the_same_text_from_another_place(self):
        """A browser, a terminal and an editor don't copy line ends in the same way."""
        for name, *_ in CASES:
            text = self.case(name)
            want = self.read(text)
            for changed in (text.replace("\n", "\r\n"), text.replace("\n", "\r"), "\ufeff" + text, text.replace("\n", "   \n"), "\n\n" + text + "\n\n", text.rstrip("\n")):
                self.assertEqual(self.read(changed), want, name)

    def test_the_colours_of_a_terminal(self):
        text = self.case("bet")
        self.assertEqual(self.read(re.sub(r"(NameError|line 6)", "\x1b[1;35m\\1\x1b[0m", text)), self.read(text))

    def test_every_test_that_failed(self):
        text = self.case("pytest_many")
        found = re.split(r"(?m)^_{3,} (.+?) _{3,}$", text)
        self.assertEqual(set(found[1::2]), set(PYTEST))
        for name, part in zip(found[1::2], found[2::2]):
            with self.subTest(name):
                out = self.read(f"____ {name} ____\n{part}")
                self.says(out, out["where"], *PYTEST[name])
        # pytest shows what the function got, so the page can show it, too
        out = self.read(f"____ test_zero ____\n{found[found.index('test_zero') + 1]}")
        self.assertEqual([(v["name"], v["is"]) for v in out["why"]["values"]], [("part", "1"), ("whole", "0")])

    def test_the_spaces_of_a_yaml_file(self):
        good = "version: 2\n\nmodels:\n  - name: a   # my model\n    description: >\n      One line,\n        and more\n"
        for text, says in ((good, None), ("a:\n  b: 1\n c: 2", (3, 2, "b:")), ("a:\n  - name: x\n    b: 1\n   c: 2", (4, 4, "b:")), ("a:\n  - name: x\n      b: 1", (3, 4, "name:")),
                           ("a:\n  - name: x\n  b: 1", (3, 4, "name:")), ("a:\n  - b: 1\n    c: 2\n  - b: 3\nd:\n  - e: 1\n  f: 2", (7, 4, "e:")),
                           ("a:\n- b: 1\n  c:\n  - 1\n  - 2\nd: 1", None), ("a:\n  b:\n    - unique\n    - not_null\n  c: 1\n\n# end\nd:\n  - e", None), ("a: 1\n  b: 2", (2, 0, "a:")), ("", None)):
            self.assertEqual(pasted._levels(text.split("\n")), says, text)
        for files in (parts(name)[0] for name, tool, *_ in CASES if tool == "dbt" and name not in ("dbt_spaces", "dbt_dash")):      # and no false alarm in a real file
            for path, text in files.items():
                if path.endswith(".yml"):
                    self.assertIsNone(pasted._levels(text.replace("-name", "- name").split("\n")), path)
        for mid, m in MISSIONS.items():
            for text in re.findall(r"^ *```yaml\n(.*?)^ *```", str(m.get("body", "")), re.S | re.M):
                self.assertIsNone(pasted._levels(text.rstrip().split("\n")), mid)

    def test_a_snapshot_without_its_file(self):
        """The same messages, when the project doesn't have the mistake (any more)."""
        for name in ("dbt_snapshot", "dbt_relation", "dbt_strategy", "dbt_spaces", "dbt_dash", "dbt_owner", "dbt_exposure", "dbt_twice", "dbt_target", "dbt_copy", "dbt_changed"):
            helpers.fresh_root("dbt")
            out = self.read(parts(name)[1])
            self.assertEqual((out["kind"], (out["why"] or {"lines": []})["lines"]), ("dbt", []), name)

    def test_an_exposure_that_dbt_refuses(self):
        """Task 8.L. dbt says the same thing about every mistake: Invalid exposures config."""
        text, file = self.case("dbt_owner"), ROOT / "dbt" / "models" / "marts" / "_exposures.yml"
        good = file.read_text(encoding="utf-8").replace("    owner: Maya", "    owner:\n      name: Maya")
        def refuses(says: str, now: str, name: str = "launch_page") -> dict:
            file.write_text(now, encoding="utf-8")
            return self.read(text.replace("'name': 'launch_page'", f"'name': '{name}'").replace("at path ['owner']: 'Maya' is not of type 'object'", says))
        cases = (("at path []: 'owner' is a required property", good.replace("    owner:\n      name: Maya\n", ""), 4, "name: launch_page", "`launch_page` has no `owner:`", "with a `name:` in the line below"),
                 ("at path ['owner']: None is not of type 'object'", good.replace("      name: Maya", "    name: Maya"), 8, "owner:", "There's nothing below `owner:`", "with two more spaces"),
                 ("at path []: Additional properties are not allowed ('owners' was unexpected)", good.replace("owner:", "owners:"), 8, "owners:", "dbt doesn't know the word `owners:`", "Do you mean `owner:`?"),
                 ("at path []: Additional properties are not allowed ('email' was unexpected)", good.replace("      name: Maya", "      name: Maya\n    email: maya@playline.example"), 10, "email: maya@playline.example", "the word `email:`", "Then it needs other spaces"),
                 ("at path ['type']: 'dashbord' is not one of ['dashboard', 'notebook', 'analysis', 'ml', 'application']", good.replace("type: dashboard", "type: dashbord"), 6, "type: dashbord", "`dashbord` as a `type`", "Do you mean `dashboard`? It has to be one of these: `dashboard`, `notebook`"),
                 ("at path ['type']: 'page' is not one of ['dashboard', 'notebook', 'analysis', 'ml', 'application']", good.replace("type: dashboard", "type: page"), 6, "type: page", "`page` as a `type`", "It has to be one of these"),
                 ("at path ['depends_on']: \"ref('mart_daily_market')\" is not of type 'array'", good.replace("depends_on:\n      - ref", "depends_on: ref"), 10, "depends_on: ref('mart_daily_market')", "`depends_on:` is a list", "`- ref('mart_daily_market')`"),
                 ("at path ['tags']: 5 is not valid under any of the given schemas", good, 4, "name: launch_page", "dbt can't use `launch_page` like this: 5 is not valid", "Compare it with the example"))
        for says, now, line, mark, what, fix in cases:
            with self.subTest(says):
                self.assertNotEqual(now, good if "tags" not in says else "")
                self.says(refuses(says, now), f"`dbt/models/marts/_exposures.yml`, line {line}", mark, what, fix)
                if "tags" not in says:          # repaired since then
                    out = refuses(says, good)
                    self.assertEqual((out["why"], "has changed since this message" in out["note"]), (None, True))
        # the entry is the second one in the file, so it's not the line of the first one
        second = good.replace("      name: Priya\n", "")
        self.says(refuses("at path ['owner']: None is not of type 'object'", second, "games_report"), "`dbt/models/marts/_exposures.yml`, line 15", "owner:", "There's nothing below `owner:`", "two more spaces")
        for name in ("games_report", "bets_report"):            # it has an owner now, and the other one isn't there any more
            self.assertIn("has changed", refuses("at path []: 'owner' is a required property", good, name)["note"])

    def test_a_name_that_is_there_twice(self):
        text = self.case("dbt_twice")
        file = ROOT / "dbt" / "models" / "marts" / "_exposures.yml"
        file.write_text(file.read_text(encoding="utf-8").replace("- name: launch_page", "- name: games_report", 1), encoding="utf-8")
        self.assertIn("is only there once now", self.read(text)["note"])
        # two files with the name of one model
        models = """Compilation Error
  dbt found two models with the name "stg_games".

  Since these resources have the same name, dbt will be unable to find the correct resource
  when looking for ref("stg_games").

  To fix this, change the name of one of these resources:
  - model.playline.stg_games (models\\marts\\stg_games.sql)
  - model.playline.stg_games (models\\staging\\stg_games.sql)"""
        self.says(self.read(models), "`models\\marts\\stg_games.sql`", None, "There are two files for the name `stg_games`", "Delete one of them")
        for folder in ("marts", "staging"):
            put(f"dbt/models/{folder}/stg_games.sql", "select 1 as one")
        self.says(self.read(models), "`dbt/models/marts/stg_games.sql`", None, "`dbt/models/marts/stg_games.sql` and `dbt/models/staging/stg_games.sql`", "Delete one of them")

    def test_a_target_that_isnt_there(self):
        text, file = self.case("dbt_target"), ROOT / "dbt" / "profiles.yml"
        profiles = file.read_text(encoding="utf-8")
        inside = profiles[profiles.index("      rehearsal:"):]
        good = profiles.replace(inside, "".join(row[2:] + "\n" for row in inside.rstrip().split("\n")))
        file.write_text(profiles.replace(inside, "".join(row[4:] + "\n" for row in inside.rstrip().split("\n"))), encoding="utf-8")
        self.says(self.read(text), "`dbt/profiles.yml`, line 8", "rehearsal:", "it starts in the wrong column", "exactly below `dev:`, with 4 spaces")
        file.write_text(profiles.replace(inside, ""), encoding="utf-8")
        self.says(self.read(text), "`dbt/profiles.yml`", None, "no output with the name `rehearsal`", "Add it below `outputs:`, exactly below `dev:`")
        file.write_text(good, encoding="utf-8")
        self.assertIn("has changed since this message", self.read(text)["note"])
        self.says(self.read(text.replace("'rehearsal'", "'rehersal'").replace("   - dev", "   - dev\n   - rehearsal")), "`dbt/profiles.yml`", None, "no output with the name `rehersal`", "Do you mean `rehearsal`?")

    def test_every_error_of_dbt(self):
        for name, model, where, mark, what, fix in DBT:
            with self.subTest(f"{name}: {model}"):
                part = next(p for p in re.split(r"(?m)^(?=.*?ERROR.*?: in )", self.case(name)) if re.match(rf".*?: in \w+ {model} ", p))
                self.says(self.read(part), where, mark, what, fix)

    def test_a_line_that_prints_the_values(self):
        """The message says that a key is missing, but not what was there instead. A print says it."""
        for name, want in (("airflow_copy_load", {"line": 6, "code": '    print(f"{RATES=} {currency=}")'}), ("clean_all", {"line": 2, "code": '    print(f"{row=}")'}), ("bet", None), ("load", None), ("colon", None)):
            with self.subTest(name):
                self.assertEqual(self.read(self.case(name))["look"], want)
        # and it works: the line really prints what's in the names
        text = self.case("airflow_copy_load")
        look = self.read(text)["look"]
        rows = (ROOT / "pipelines" / "load.py").read_text(encoding="utf-8").split("\n")
        rows.insert(look["line"] - 1, look["code"])
        run = subprocess.run([os.sys.executable, "-c", "\n".join(rows)], capture_output=True, text=True, timeout=60)
        self.assertIn("RATES={'EUR': 1.0, 'SEK': 0.09} currency='NOK'", run.stdout)
        self.assertIn("KeyError: 'NOK'", run.stderr)


class OnlyAPartTest(PastedCase):
    """Many people copy only the last line, because it looks like the message."""

    def test_the_end(self):
        for text in ("NameError: name 'mony' is not defined", "KeyError: 'NOK'", "ValueError: could not convert string to float: 'free'"):
            out = self.read(text)
            self.assertEqual((out["kind"], out["needs"], out["why"]), ("python", "more", None))
            self.assertIn("copy everything from `Traceback` on", out["note"])
        self.assertIn("the short list at the end", self.read("FAILED tests/test_clean.py::test_stake - assert 12.5 == 12.0")["note"])

    def test_without_the_end(self):
        text = self.case("bet")
        out = self.read(text[:text.index("NameError")])
        self.assertEqual((out["kind"], out["needs"]), ("python", "more"))
        self.assertIn("The last line is missing", out["note"])

    def test_the_end_of_a_database_error_is_enough(self):
        """psycopg shows the query, and the player can paste it."""
        text = 'psycopg.errors.UndefinedColumn: column "usernme" does not exist\nLINE 1: SELECT usernme FROM players\n               ^\nHINT:  Perhaps you meant to reference the column "players.username".'
        self.assertEqual(self.read(text)["needs"], "query")
        self.says(self.read(text, "SELECT usernme FROM players"), "Line 1 of your query", "usernme", "no column `usernme`", "`username`?")

    def test_a_small_window_breaks_long_lines(self):
        text = self.case("bet").replace("bet.py\", line 6", "bet\n.py\", line 6")
        self.assertIn("`money`?", self.read(text)["why"]["fix"])

    def test_no_error_at_all(self):
        for text in ("", " \n ", "airflow", "how do I start docker", "SELECT * FROM bets", "print('hello')", "Loading 2 bets ...\nDone.", "x" * 5000, "\x00\x01"):
            self.assertEqual(self.read(text)["kind"], "", text[:40])

    def test_docker_is_not_running(self):
        """The reader and the list of frequent problems both know it, and they give the same advice."""
        a = self.read("ERROR: Cannot connect to the Docker daemon")
        self.assertEqual(a["kind"], "docker")
        self.assertIn("**Docker Desktop**", a["why"]["fix"])
        self.assertIn("Engine running", a["why"]["fix"])

    def test_what_the_frequent_problems_know(self):
        """These aren't about a query, and the list below explains them already."""
        for text in ("ERROR: failed to solve: process \"/bin/sh -c pip install x\" did not complete successfully: exit code: 1",
                     "FATAL:  sorry, too many clients already", 'FATAL:  no pg_hba.conf entry for host "172.18.0.1", user "playline", database "playline", no encryption',
                     "Error: Process completed with exit code 1.", "Error: Invalid value for '--profiles-dir': Path 'C:\\Users\\x\\.dbt' does not exist."):
            self.assertEqual(self.read(text)["kind"], "", text)
        for text in ('IO Error: Cannot open file "C:\\x\\data\\warehouse.duckdb": The process cannot access the file because it is being used by another process.',
                     'IO Error: No files found that match the pattern "data/lake/bets/*/*.parquet"', 'IO Error: Cannot open file "/opt/project/data/warehouse.duckdb": Permission denied'):
            self.assertEqual({k: v for k, v in self.read(text).items() if k in ("kind", "needs", "note", "why")}, {"kind": "sql", "needs": "", "note": "", "why": None})


class DatabaseTest(PastedCase):
    """DBeaver only says a number: Position: 17. The game finds the word, if the query is there."""

    def dbeaver(self, sql: str, message: str, at: int | None, hint: str = "", ends: int = 1) -> str:
        """DBeaver counts a line end of Windows as two letters."""
        at = at and at + (ends - 1) * sql.count("\n", 0, at - 1)
        return f"SQL Error [42601]: ERROR: {message}" + (f"\n  Hint: {hint}" if hint else "") + (f"\n  Position: {at}" if at else "")

    def test_every_message_of_postgres(self):
        tables = lambda: TABLES         # noqa: E731
        for sql, message, at, mark, what, fix in MESSAGES:
            for spread, more in ((sql, 0), (sql.replace(" ", "\n", 2), 0), (f"\n{sql}\n", 1)):
                n = (p := position(sql, at)) and p + more
                want = sqlerrors._explain(spread, Postgres(message, n), tables)
                for ends in (1, 2):
                    with self.subTest(sql=spread, ends=ends):
                        out = self.read(self.dbeaver(spread, message, n, ends=ends), spread, tables)
                        self.assertEqual({k: out["why"][k] for k in ("what", "fix", "lines")}, {k: want[k] for k in ("what", "fix", "lines")})
                        self.assertEqual((out["kind"], out["needs"], out["note"]), ("sql", "", ""))

    def test_the_query_can_be_one_of_many(self):
        """DBeaver runs one query of an editor, and most people paste the whole editor."""
        for sql, message, at, mark, what, fix in MESSAGES:
            if ";" in sql or "unterminated" in message:
                continue
            many = f"SELECT 1;\n\n-- the second one\n{sql};\n\nSELECT 2;\n"
            with self.subTest(sql):
                out = self.read(self.dbeaver(sql, message, position(sql, at)), many, lambda: TABLES)
                self.assertIn(what, out["why"]["what"])
                self.assertIn(fix, out["why"]["fix"])
                if mark and at:
                    self.assertEqual((marked(out["why"]), out["where"]), (mark, "Line 4 of your query"))

    def test_a_table_says_no(self):
        """The reason stands in the second line, and nobody needs the query for it. DBeaver, psql and Python write this line in different ways."""
        for sql, message, detail, what, fix in KEYS:
            if 'relation "' in message and "does not exist" in message:
                continue
            want = sqlerrors._explain("", Postgres(message, None, detail=detail), None)
            lines = f": {detail}" if detail else ""
            for name, text in (("DBeaver", f"SQL Error [23505]: ERROR: {message}" + f"\n  Detail{lines}" * bool(detail)),
                               ("DBeaver in Russian", f"SQL Error [23505]: ERROR: {message}" + f"\n  Подробности{lines}" * bool(detail)),
                               ("psql", f"ERROR:  {message}" + f"\nDETAIL: {lines[1:]}" * bool(detail)),
                               ("Python", f"psycopg.errors.IntegrityError: {message}" + f"\nDETAIL: {lines[1:]}" * bool(detail))):
                with self.subTest(name, message=message):
                    out = self.read(text)
                    self.assertEqual((out["needs"], out["note"], {k: out["why"][k] for k in ("what", "fix")}), ("", "", {k: want[k] for k in ("what", "fix")}))
                    if name != "Python":
                        self.assertEqual([row["flag"] for row in out["rows"] if row.get("flag")], ["what", "detail"] if detail else ["what"])
                    self.assertIn(what, self.read(text, sql)["why"]["what"])

    def test_a_table_says_no_to_a_script(self):
        """The first program of Level 1: Faker has made the same name twice. The query isn't in this line, so only the message helps."""
        code = "import psycopg\n\n\ndef save(cur, insert, players):\n    cur.executemany(insert, players)\n"
        put("generator/generate.py", code)
        text = (f'Traceback (most recent call last):\n  File "{ROOT}\\generator\\generate.py", line 5, in save\n    cur.executemany(insert, players)\n'
                "psycopg.errors.UniqueViolation: duplicate key value violates unique constraint \"players_username_key\"\nDETAIL:  Key (username)=(anna12) already exists.")
        out = self.read(text)
        self.assertIn("`username` must be different in every row, and `anna12` is already there", out["why"]["what"])
        self.assertEqual(out["needs"], "")
        self.assertTrue(out["open"].endswith("generator/generate.py:5"), out["open"])

    def test_without_the_query(self):
        out = self.read(self.dbeaver("SELECT usernme FROM players", 'column "usernme" does not exist', 8, HINT))
        self.assertEqual((out["needs"], out["where"], out["why"]), ("query", "Letter 8 of your query", None))
        self.assertEqual([row["flag"] for row in out["rows"]], ["what", "hint", "where"])
        self.assertIn("`8` counts the letters", out["how"])

    def test_the_wrong_query(self):
        """An explanation of another query would send the player to a word that's right."""
        text = self.dbeaver("SELECT country, usernme FROM players", 'column "usernme" does not exist', 17)
        for sql in ("SELECT 1", "SELECT stake, status FROM bets WHERE stake > 5", "SELECT usernme, name AS usernme FROM players", "print(5)", "x"):
            with self.subTest(sql):
                out = self.read(text, sql, lambda: TABLES)
                self.assertEqual((out["needs"], out["why"]), ("query", None))
                self.assertIn("This isn't the query of this message", out["note"])
        wrong = total = 0
        for i, (sql, message, at, *_) in enumerate(MESSAGES):
            for other, *_ in MESSAGES[i + 1:i + 8]:
                total += 1
                out = self.read(self.dbeaver(sql, message, position(sql, at)), other, lambda: TABLES)
                wrong += bool(out["why"] and out["why"]["lines"] and not out["note"])
        self.assertLess(wrong, total * 0.02)            # two queries can have the same word at the same place

    def test_a_text_that_is_not_json(self):
        """The message names no word, but at its place there must be a text in quotes."""
        sql = "SELECT '{a: 1}'::json"
        text = self.dbeaver(sql, "invalid input syntax for type json", 8)
        self.assertIn("isn't JSON", self.read(text, sql, lambda: TABLES)["why"]["what"])
        self.assertIsNone(self.read(text, "SELECT stake FROM bets", lambda: TABLES)["why"])

    def test_a_key_of_json_without_quotes(self):
        """DuckDB names no place for it. The game looks for the arrow in the files of today."""
        helpers.fresh_root("sql")
        text = 'D .read sql/a.sql\nBinder Error: Column "event_id" referenced that exists in the SELECT clause - but this column cannot be referenced before it is defined'
        self.assertEqual(self.read(text)["needs"], "query")
        put("sql/a.sql", "SELECT event ->> event_id AS event_id\nFROM raw_events;")
        out = self.read(text)
        self.assertIn("a key of the JSON", out["why"]["what"])
        self.assertIn("`sql/a.sql`, line 1", out["where"])

    def test_a_length_of_time_without_its_unit(self):
        error = "Conversion Error: Unimplemented type for cast (INTEGER -> INTERVAL)"
        self.assertIn("a number and no unit", self.read(error)["why"]["what"])
        self.assertIn("the view that it reads", self.read("D SELECT count(*) FROM numbered_events;\n" + error)["why"]["fix"])
        self.assertIn("`INTERVAL 30` doesn't say", self.read("D SELECT INTERVAL 30;\n" + error)["why"]["what"])
        self.assertIsNone(self.read("Conversion Error: Unimplemented type for cast (INTEGER -> DATE)")["why"])

    def test_the_word_has_moved(self):
        """The player has changed something above it since then. If the name stands only once in the query, nothing else can be meant."""
        text = self.dbeaver("SELECT country, usernme FROM players", 'column "usernme" does not exist', 17)
        out = self.read(text, "SELECT usernme\nFROM players", lambda: TABLES)
        self.says(out, "Line 1 of your query", "usernme", "no column `usernme`", "`username`?")
        self.assertIn("This isn't exactly the query of the message", out["note"])

    def test_the_game_finds_the_query_in_a_file(self):
        put("sql/1.4_players.sql", "-- task 1.4\n\nSELECT country, usernme\nFROM players;\n")
        text = self.dbeaver("SELECT country, usernme\nFROM players", 'column "usernme" does not exist', 17)
        out = self.read(text, "", lambda: TABLES)
        self.says(out, "`sql/1.4_players.sql`, line 3", "usernme", "no column `usernme`", "`username`?")
        self.assertIn("The game found this query in `sql/1.4_players.sql`. Did you run another one?", out["note"])
        self.assertEqual(out["needs"], "query")
        old = time.time() - 2 * 86_400
        os.utime(ROOT / "sql" / "1.4_players.sql", (old, old))          # nobody runs a file of last week by accident
        self.assertIsNone(self.read(text, "", lambda: TABLES)["why"])

    def test_every_message_of_duckdb(self):
        """In its own terminal, in a script and in DBeaver, the words around the message are different. The explanation isn't."""
        import duckdb
        for sql, *_ in QUERIES:
            with self.subTest(sql), livecode.database("sample") as con:
                with self.assertRaises(duckdb.Error) as said:
                    con.execute(sql).fetchall()
                message = str(said.exception)
                want = sqlerrors._explain(sql, message, None)
                for text in (message, message.replace("Error: ", "Error:\n", 1), "SQL Error: java.sql.SQLException: " + message):
                    out = self.read(text, sql)
                    self.assertEqual((out["kind"], out["needs"], out["note"]), ("sql", "", ""))
                    self.assertEqual({k: out["why"][k] for k in ("what", "fix", "lines")}, {k: want[k] for k in ("what", "fix", "lines")})

    def test_the_query_above_the_message(self):
        """In a terminal, the query stands there already."""
        for prompt in ("", "D ", "playline=# ", "memory D "):
            text = f"{prompt}SELECT 1;\n{prompt}SELECT username\nFROM player;\nERROR:  relation \"player\" does not exist\nLINE 2: FROM player;\n             ^"
            with self.subTest(prompt):
                self.says(self.read(text, "", lambda: TABLES), "Line 2 of your query", "player", "no table `player`", "`players`?")

    def test_other_languages(self):
        """PostgreSQL and DBeaver speak the language of the computer. The numbers and names are still there."""
        out = self.read('SQL Error [42703]: ОШИБКА: столбец "usernme" не существует\n  Позиция: 8', "SELECT usernme FROM players")
        self.assertEqual((out["kind"], marked(out["why"])), ("sql", "usernme"))

    def test_a_quote_that_dbeaver_finds_first(self):
        sql = "SELECT * FROM players WHERE country = 'Malta"
        text = f"SQL Error [42601]: Unterminated string literal started at position {sql.index(chr(39))} in SQL {sql}. Expected  char"
        self.says(self.read(text), "Line 1 of your query", "'Malta", "no quote at its end", "second `'`")


class AwayTest(PastedCase):
    """The database is off, or it says no to the login. Then the query isn't wrong, and the page doesn't ask for it."""
    SCRIPT = 'import os\n\n\ndef connect():\n    return open_database()\n\n\nwith connect() as con:\n    pass\n'

    def setUp(self):
        super().setUp()
        put(".env", "POSTGRES_USER=playline\nPOSTGRES_PASSWORD=test-only\nPOSTGRES_DB=playline\n")
        put("docker-compose.yml", "services:\n  db:\n    image: postgres:16\n")
        put("pipelines/load.py", self.SCRIPT)

    def script(self, message: str, home: str) -> str:
        return f'Traceback (most recent call last):\n  File "{home}pipelines/load.py", line 8, in <module>\n    with connect() as con:\n         ~~~~~~~^^\n' \
               f'  File "{home}pipelines/load.py", line 5, in connect\n    return open_database()\n{message}\n'

    def test_the_message_alone(self):
        for message, what, fix in AWAY:
            for text in (message, f"Loading ...\n\n{message}\n"):
                with self.subTest(text):
                    out = self.read(text)
                    self.says(out, "", None, what, fix)
                    self.assertEqual((out["kind"], out["needs"], out["note"]), ("sql", "", ""))
                    self.assertIn(out["said"], text)

    def test_in_a_script(self):
        for message, what, fix in AWAY:
            if re.match(r"_?\w+\.[\w.]+: ", message):
                with self.subTest(message):
                    out = self.read(self.script(message, f"{ROOT}{os.sep}"))
                    if "`db`" in what:          # here it's clear that the script didn't run in a container
                        what, fix = "Your own computer doesn't know it.", "the address is `localhost`."
                    self.says(out, "`pipelines/load.py`, line 5", None, what, fix)
                    self.assertEqual((out["kind"], out["needs"], out["note"], out["look"]), ("python", "", "", None))
                    self.assertNotIn("mistake is in the query", out["how"])

    def test_in_the_container_of_airflow(self):
        """There, `localhost` is another place, and Docker surely runs."""
        for message, what, fix in ((DUCK.replace("localhost", "db") + 'could not translate host name "db" to address: Name or service not known', "The database isn't running.", "`docker compose start db`"),
                                   (PSYCOPG + SERVER.replace("localhost", "db") + REFUSED, "The container of the database runs, but the database in it isn't ready yet.", "`docker compose logs db`"),
                                   (PSYCOPG + SERVER.replace("localhost", "db").replace("5432", "5433") + REFUSED, "From one container to another, the database always has the port `5432`.", '`POSTGRES_PORT: "5432"`'),
                                   (PSYCOPG + SERVER + REFUSED, "`localhost` is the container itself", "`POSTGRES_HOST: db`")):
            log = [*self.script(message, "/opt/project/").strip().split("\n"), "Command exited with return code 1"]
            text = "\n".join(f"[2026-12-25T06:20:15.081476Z] INFO - {line}" for line in log)
            for end in ("", "\n[2026-12-25T06:20:15.088494Z] ERROR - Task failed with exceptionAirflowException: Bash command failed. The command returned a non-zero exit code 1."):
                with self.subTest(message, end=end):
                    out = self.read(text + end)
                    self.says(out, "`pipelines/load.py`, line 5", None, what, fix)
                    self.assertEqual("the log only says `Bash command failed`" in out["how"], bool(end))

    def test_the_task_that_shows_how(self):
        """`like in task 6.2`: what stands there in backticks is really in this guide."""
        fixes = [self.read(self.script(PSYCOPG + SERVER.replace("localhost", host).replace("5432", port) + REFUSED, "/opt/project/"))["why"]["fix"] for host, port in (("localhost", "5432"), ("db", "5433"))]
        for fix in fixes:
            guide = str(MISSIONS[re.search(r"like in task (\d+\.\w+)", fix)[1]]).replace("\\'", "'").replace("'", '"')
            words = re.findall(r"`([^`]+)`", fix)
            self.assertGreater(len(words), 2)
            for word in words:
                self.assertIn(word.replace("docker compose up -d", "docker compose up"), guide)

    def test_the_port_of_this_project(self):
        put(".env", "POSTGRES_PORT=5433\n")
        self.assertEqual(self.read(PSYCOPG + SERVER + REFUSED)["why"]["fix"], "Your database uses the port `5433`, like your `.env` says.")
        self.assertIn("Open **Docker Desktop**", self.read(PSYCOPG + SERVER.replace("5432", "5433") + REFUSED)["why"]["fix"])

    def test_a_database_without_docker(self):
        self.assertNotIn("**Services**", self.read(PSYCOPG + SERVER + REFUSED)["why"]["fix"])
        (ROOT / "docker-compose.yml").unlink()
        self.assertIn("open the program **Services**", self.read(PSYCOPG + SERVER + REFUSED)["why"]["fix"])

    def test_other_programs_that_nobody_reaches(self):
        for text in ("requests.exceptions.ConnectionError: HTTPConnectionPool(host='127.0.0.1', port=8770): Max retries exceeded with url: /v1/matches (Caused by NewConnectionError(\"Failed to establish a new connection: [WinError 10061] No connection could be made because the target machine actively refused it\"))",
                     "%3|1798097148.870|FAIL|rdkafka#consumer-1| [thrd:127.0.0.1:9092/bootstrap]: 127.0.0.1:9092/bootstrap: Connect to ipv4#127.0.0.1:9092 failed: Connection refused (after 2047ms in state CONNECT)",
                     'botocore.exceptions.EndpointConnectionError: Could not connect to the endpoint URL: "http://127.0.0.1:9000/"', "net::ERR_CONNECTION_REFUSED",
                     "_duckdb.IOException: IO Error: Could not connect to server error for HTTP GET to 'http://127.0.0.1:9000/playline-lake/?encoding-type=url'",
                     'ERROR:  database "playlin" does not exist', "SELECT 'connection refused' FROM logs"):
            self.assertIsNone(pasted._away(text), text)

    def test_the_last_error_counts(self):
        """In a long log, the database was off for a moment, and the real mistake came later. Or the other way round."""
        off, wrong = "FATAL:  the database system is starting up", 'ERROR:  column "usernme" does not exist at character 8\nSTATEMENT:  SELECT usernme FROM players'
        log = lambda *parts: "\n".join(f"2026-12-25 06:20:1{i}.081 UTC [{70 + i}] {part}" for i, part in enumerate(parts))         # noqa: E731
        self.assertIn("no column `usernme`", self.read(log(off, wrong), "", lambda: TABLES)["why"]["what"])
        self.assertIn("just starting", self.read(log(wrong, off), "", lambda: TABLES)["why"]["what"])


class PythonTest(PastedCase):
    def test_the_same_as_in_the_checks(self):
        """Every example of test_pyerrors, but now the game only has the text, and the file that it names."""
        for code, *_ in UNREADABLE + STOPPED:
            with self.subTest(code):
                text, seen = fail(code)
                out = self.read(text)
                self.assertEqual(out["kind"], "python")
                # Python doesn't mark a whole line with ^^^. Then the game has to find the place on its own, and it can, or it can't
                wants = [pyerrors._explain(code, text, "answer.py", known, False) for known in ({**seen, "values": []} if seen else None, None)]
                self.assertTrue(any(out["where"].startswith(f"`practice/answer.py`, line {want['lines'][-1]['n']}") for want in wants))
                self.assertIn(out["why"]["lines"], [want["lines"] for want in wants])
                if "No module named" not in text:           # there, it says more about the place where the library is missing
                    self.assertIn((out["why"]["what"], out["why"]["fix"]), [(want["what"], want["fix"]) for want in wants])

    def test_the_script_is_somewhere_else(self):
        """Then the page asks for it. It never opens a file outside of the project on its own."""
        code = 'money = 5\nprint(f"{mony:.2f}")'
        text = fail(code)[0].replace(str(ROOT / "practice"), "C:\\Users\\anna\\Desktop")
        out = self.read(text)
        self.assertEqual((out["needs"], out["where"], out["open"], out["why"]), ("script", "`answer.py`, line 2", "", None))
        self.says(self.read(text, code), "`answer.py`, line 2", "mony", "the name `mony`", "`money`?")
        self.assertIn("`money`?", self.read(text, code.replace("\n", "\r\n"))["why"]["fix"])
        for wrong in ("x = 1\nprint(x)\n", "print(mony)", "SELECT 1", "((("):
            out = self.read(text, wrong)
            self.assertEqual((out["needs"], out["why"]), ("script", None))
            self.assertIn("This isn't the script of this message: in the message, line 2 is `print(f\"{mony:.2f}\")`", out["note"])

    def test_the_file_has_changed(self):
        text = self.case("bet")
        file = ROOT / "practice" / "bet.py"
        file.write_text("# new\n" + file.read_text(encoding="utf-8"), encoding="utf-8")
        out = self.read(text)
        self.assertIsNone(out["why"])
        self.assertIn("`practice/bet.py` has changed since this message: line 6 looks different now", out["note"])
        text = self.case("colon")
        put("practice/colon.py", parts("colon")[0]["practice/colon.py"].replace('== "won"', '== "won":'))
        self.assertIn("has changed since this message", self.read(text)["note"])

    def test_the_games_own_scripts(self):
        text = f'Traceback (most recent call last):\n  File "{ROOT}\\datashift\\game.py", line 5, in x\n    y\nKeyError: 1'
        self.assertIn("one of the game's own scripts, not out of your code", self.read(text)["note"])

    def test_a_query_in_a_script(self):
        """The mistake is marked in the script, also when a part of the query comes from a name."""
        for code, mark, where in (('import duckdb\ncon = duckdb.connect()\ncon.execute("CREATE TABLE bets (stake INT)")\ncon.sql("SELECT stak FROM bets")\n', "stak", "line 4"),
                                  ('import duckdb\nQUERY = """\nSELECT stake,\n       stak\nFROM (SELECT 5 AS stake)\n"""\nduckdb.sql(QUERY)\n', "stak", "line 4, in the query of line 7"),
                                  ('import duckdb\nn = 5\nduckdb.sql(f"SELECT stak FROM (SELECT {n} AS stake) WHERE stake > {n * 2}")\n', "stak", "line 3"),
                                  ('import duckdb\nduckdb.sql("""\n    SELECT 1 AS a,,\n    2 AS b""")\n', ",,", "line 3, in the query of line 2")):
            with self.subTest(code):
                text = fail(code)[0]
                out = self.read(text)
                self.assertEqual((out["where"], marked(out["why"])), (f"`practice/answer.py`, {where}", mark))
                self.assertIn("The database stopped this, not Python", out["how"])

    def test_a_query_that_ends_too_early(self):
        """PostgreSQL points behind the last letter. With \"\"\" in a line of its own, that's an empty line: LINE 4, and nothing else."""
        put("etl/load.py", 'import psycopg\n\nconn = psycopg.connect("")\nconn.execute("""\n    SELECT *\n    FROM bets WHERE\n""")\n')
        text = (f'Traceback (most recent call last):\n  File "{ROOT / "etl" / "load.py"}", line 4, in <module>\n    conn.execute("""\n    ~~~~~~~~~~~~^^^^\n'
                "psycopg.errors.SyntaxError: syntax error at end of input\nLINE 4: \n        ^")
        self.says(self.read(text), "`etl/load.py`, line 6, in the query of line 4", "WHERE", "The query stops after `WHERE`", "")

    def test_only_the_query_is_enough(self):
        """The page asks for the script, but the query is what matters here."""
        text = self.case("load")
        query = re.search(r'"""\n?(SELECT.+?)"""', parts("load")[0]["etl/load.py"], re.S)[1]
        self.says(self.read(text, query, lambda: TABLES), "Line 2 of your query", "b.stak", "no column `stak`", "`b.stake`?")


class LibraryTest(PastedCase):
    """`No module named …`: there are many Pythons, and the path of the script says in which one it's missing."""

    def missing(self, name: str, path: str, code: str | None = None) -> dict:
        code = code or f"import {name}\n"
        if path.startswith("<"):
            path = str(put(path[1:], code, self.shop if path.startswith("<tests") or path.startswith("<pipeline") else ROOT))
        return self.read(f'Traceback (most recent call last):\n  File "{path}", line 1, in <module>\n    {code.split(chr(10))[0]}\nModuleNotFoundError: No module named \'{name}\'')

    def test_a_library_of_the_course(self):
        why = self.missing("duckdb", "<etl/load.py")["why"]
        self.assertIn("isn't installed in the Python that ran this script", why["what"])
        self.assertIn("`(.venv)`", why["fix"])
        self.assertIn("`python -m pip install -r requirements.txt`.", why["fix"])
        self.assertIn("with a line for `python-dotenv` in this file", self.missing("dotenv", "<pipeline/load.py")["why"]["fix"])
        listed = {re.split(r"[\[=<>~]", line)[0].lower() for line in (helpers.REPO / "requirements.txt").read_text(encoding="utf-8").splitlines() if line and line[0] not in "#-"}
        self.assertLessEqual({pyerrors.PACKAGE.get(n, n).strip('"').partition("[")[0].lower() for n in pasted.COURSE}, listed | {"pyarrow"})

    def test_a_container(self):
        why = self.missing("requests", "/opt/project/pipelines/load.py")["why"]
        self.assertIn("isn't in the container", why["what"])
        self.assertIn("`requests` into the line with `pip install`", why["fix"])
        self.assertIn("It's only in the container of Spark", self.missing("pyspark", "<cloud/jobs/x.py")["why"]["what"])
        self.assertIn("It's only in the container of Airflow", self.missing("airflow", "<airflow/dags/x.py")["why"]["what"])

    def test_a_typing_mistake_or_a_library_that_nobody_knows(self):
        self.assertIn("`requests`?", self.missing("requsts", "<etl/load.py")["why"]["fix"])
        for path in ("<etl/load.py", "C:\\Users\\anna\\Desktop\\x.py"):         # nobody needs the script for this
            out = self.missing("surely_not_there", path)
            self.assertIn("Look for a typing mistake first", out["why"]["fix"])
            self.assertEqual(out["needs"], "")

    def test_the_players_own_files(self):
        put("etl/helpers.py", "x = 1\n")
        put("pipeline/revenue.py", "x = 1\n", self.shop)
        why = self.missing("helpers", "<etl/later/load.py")["why"]
        self.assertIn("`helpers` is your own", why["what"])
        self.assertIn("Start it from the folder `etl`, and with `-m`: `python -m later.load`", why["fix"])
        self.assertIn("`pipeline`?", self.missing("pipelin", "<pipeline/load.py", "from pipelin.revenue import x\n")["why"]["fix"])


class TypedLineTest(PastedCase):
    """The lines with python -c that try one function (1.3, 1.5, 3.2, 8.4), with the usual mistakes. The messages are real."""

    def typed(self, mid: str = "1.3", cwd=None) -> dict:
        return self.read(helpers.try_it(helpers.tries(mid)[0], cwd))

    def setUp(self):
        super().setUp()
        for f in ("generator", "pipelines"):
            shutil.rmtree(ROOT / f, ignore_errors=True)

    def test_the_mistakes(self):
        out = self.typed()
        self.assertIn("no folder `generator` in your project yet", out["why"]["what"])
        self.assertEqual(out["where"], "The line that you typed after `python -c`")
        (ROOT / "generator").mkdir()
        self.assertIn("no file `generator/generate.py`", self.typed()["why"]["what"])
        put("generator/generate.py", "import random\n")
        out = self.typed()
        self.assertIn("no `make_players` in `generator/generate.py`", out["why"]["what"])
        self.assertIn("**Ctrl+S**", out["why"]["fix"])
        put("generator/generate.py", "def make_player(n):\n    return n\n")
        self.assertIn("`make_player`?", self.typed()["why"]["fix"])
        out = self.typed(cwd=ROOT / "generator")
        self.assertIn("a folder of your project", out["why"]["what"])
        self.assertIn(f'cd "{ROOT}"', out["why"]["fix"])

    def test_it_is_there_now(self):
        put("generator/generate.py", "x = 1\n")
        text = helpers.try_it(helpers.tries("1.3")[0])
        put("generator/generate.py", "def make_players(n):\n    return n\n")
        out = self.read(text)
        self.assertIsNone(out["why"])
        self.assertIn("is in `generator/generate.py` now", out["note"])

    def test_nobody_installs_a_folder(self):
        """There are packages with these names on PyPI, and they're not from this course."""
        for name in ("generator", "pipelines", "practice"):
            why = self.read(f"Traceback (most recent call last):\n  File \"<string>\", line 1, in <module>\nModuleNotFoundError: No module named '{name}'")["why"]
            self.assertNotIn("pip install", why["what"] + why["fix"])

    def test_a_mistake_in_the_file(self):
        """Then the place in the file counts, and not the line in the terminal."""
        put("generator/generate.py", "def make_players(n):\n    return m\n")
        out = self.typed()
        self.assertEqual(out["where"], "`generator/generate.py`, line 2")
        self.assertIn("`m`", out["why"]["what"])

    def test_without_the_line(self):
        """Python 3.12 and older don't show what stood in the line."""
        out = self.read("Traceback (most recent call last):\n  File \"<string>\", line 1, in <module>\nNameError: name 'make_bet' is not defined")
        self.assertIn("**Ctrl+S**", out["why"]["fix"])
        self.assertEqual(out["needs"], "")


class SafeTest(PastedCase):
    def test_only_files_of_the_project(self):
        """A text can name every file of the computer. The game only opens the player's own ones."""
        put(".venv/Lib/site-packages/x/y.py", "secret = 1\n")
        put(".datashift/x.py", "secret = 1\n")
        put("datashift/x.py", "secret = 1\n")
        put("practice/notes.txt", "secret = 1\n")
        outside = put("x.py", "secret = 1\n", self.shop.parent)
        paths = [f"{ROOT}\\.venv\\Lib\\site-packages\\x\\y.py", f"{ROOT}\\.datashift\\x.py", f"{ROOT}\\datashift\\x.py", f"{ROOT}\\practice\\notes.txt", str(outside), f"{ROOT}\\practice\\..\\..\\{outside.parent.name}\\x.py",
                 "/etc/passwd", "/etc/passwd.py", "\\\\server\\share\\x.py", "C:x.py", "CON.py", "a|b?.py", "x" * 3000 + ".py", "C:\\", ".py", "..\\x.py"]
        with mock.patch.object(pasted, "_text", side_effect=AssertionError("it reads a file")):
            for path in paths:
                for text in (f'Traceback (most recent call last):\n  File "{path}", line 1, in <module>\n    secret = 1\nNameError: name \'x\' is not defined', f"{path}:1: NameError\nE   NameError: x", f"[ERROR]: in model x ({path})\n  Parser Error: x"):
                    with self.subTest(text):
                        self.assertEqual(self.read(text)["open"], "")

    def test_it_never_runs_the_code(self):
        code = 'open("ran.txt", "w").write("x")\nprint(mony)\n'
        put("practice/answer.py", code)
        text = f'Traceback (most recent call last):\n  File "{ROOT}\\practice\\answer.py", line 2, in <module>\n    print(mony)\n          ^^^^\nNameError: name \'mony\' is not defined'
        here = os.getcwd()
        os.chdir(ROOT)
        self.addCleanup(os.chdir, here)
        for given in ("", code):
            self.assertTrue(self.read(text, given)["why"]["what"])
        self.assertFalse((ROOT / "ran.txt").exists())

    def test_a_mistake_in_here_hides_nothing(self):
        """The page still has the frequent problems."""
        with mock.patch.object(pasted, "_python", side_effect=IndexError):
            out = pasted.read(self.case("bet"))
        self.assertEqual((out["kind"], out["rows"], out["why"]), ("", [], None))
        self.assertEqual(set(out), set(pasted.read(self.case("bet"))))

    def test_very_long_texts(self):
        """A log can have a million letters. The end counts, and nobody wants to wait."""
        log = "26/12/25 06:17:11 INFO SparkContext: nothing special\n" * 20_000
        for name in ("bet", "spark_marts", "dbt_two", "pytest_many", "airflow_copy_load", "psql_prompt"):
            text = self.case(name)
            start = time.perf_counter()
            out = pasted.read(log + text)
            took = time.perf_counter() - start
            with self.subTest(name):
                self.assertEqual(out["why"], self.read(text)["why"])
                self.assertLess(took, 5)
        deep = 'Traceback (most recent call last):\n' + f'  File "{ROOT}\\practice\\bet.py", line 6, in x\n    x()\n' * 3000 + "RecursionError: maximum recursion depth exceeded"
        start = time.perf_counter()
        pasted.read(deep, "x" * 100_000 + "\n" * 50_000)
        self.assertLess(time.perf_counter() - start, 5)

    def test_strange_long_lines(self):
        """The rules look for a place in the whole text. One word without an end mustn't make them slow."""
        server = 'connection to server at "'
        for part in ("x", "a.b-", "1:", "[::1]:5432 ", "[", server, server + 'x", port 1 failed: ', "connection timeout expired ", 'FATAL: database "', "FATAL:  x\n", 'File "', "_ ", "LINE 1: ", "E   "):
            for text in (part * (pasted.MOST // len(part)), "localhost:5432 " + part * (pasted.MOST // len(part)) + "TCP/IP"):
                with self.subTest(text[:50]):
                    start = time.perf_counter()
                    pasted.read(text)
                    self.assertLess(time.perf_counter() - start, 5)

    def test_thousands_of_broken_texts(self):
        """Half a line, two texts in one, a wrong script: an answer or none, but never a crash."""
        rng = random.Random(7)
        texts = [self.case(name) for name, *_ in CASES]
        scripts = [content for name, *_ in CASES for content in parts(name)[0].values()] + ["SELECT * FROM bets", ""]
        until, n = time.perf_counter() + 12, 0
        while time.perf_counter() < until:
            text = rng.choice(texts)
            rows = text.split("\n")
            for _ in range(rng.randint(1, 4)):
                a, b = sorted(rng.choices(range(len(rows) + 1), k=2))
                kind = rng.randrange(6)
                if kind == 0:
                    del rows[a:b]
                elif kind == 1:
                    rows = rows[a:] + rows[:a]
                elif kind == 2 and a < len(rows):
                    rows[a] = rows[a][:rng.randint(0, 40)]
                elif kind == 3:
                    rows[a:a] = rng.choice(texts).split("\n")[-rng.randint(1, 12):]
                elif kind == 4 and a < len(rows):
                    rows[a] = "".join(c for c in rows[a] if rng.random() > 0.1)
                elif a < len(rows):
                    rows[a] = re.sub(r"\d+", lambda m: str(rng.choice((0, 1, 7, 99, 10**9))), rows[a])
            code = rng.choice(scripts) if rng.random() < 0.3 else ""
            try:
                json.dumps(pasted._read("\n".join(rows), code, lambda: TABLES))
            except Exception:  # noqa: BLE001 - say which text it was
                self.fail(f"{traceback.format_exc()}\n{'-' * 70}\n{chr(10).join(rows)}\n{'-' * 70}\n{code}")
            n += 1
        self.assertGreater(n, 300)


class PageTest(PastedCase):
    def test_a_database_that_is_switched_off(self):
        """Without the names of the tables, the explanation still works. And finding out takes a second, so it doesn't ask again at once."""
        text = 'ERROR:  column "usernme" does not exist\nLINE 1: SELECT usernme FROM players;\n               ^'
        with mock.patch.object(pasted, "_off", 0.0), mock.patch.object(base, "connect", side_effect=base.DatabaseError("off")) as asked:
            first, second = pasted.explain(text), pasted.explain(text)
            self.assertEqual(asked.call_count, 1)
            self.assertEqual(first, second)
            self.assertIn("no column `usernme`", first["why"]["what"])
        with mock.patch.object(pasted, "_off", 0.0), mock.patch.object(base, "connect", side_effect=base.DatabaseError("off")) as asked:
            pasted.explain(self.case("bet"))
            asked.assert_not_called()           # a script needs no tables

    def test_the_page_asks_the_server(self):
        text = self.case("bet")
        ask = lambda **body: request("POST", "/api/explain", json.dumps(body).encode(), content_type="application/json")         # noqa: E731
        with mock.patch.object(pasted, "_off", 0.0), mock.patch.object(base, "connect", side_effect=base.DatabaseError("off")):
            self.assertEqual(ask(text=text), (200, pasted.explain(text)))
            self.assertIn("`money`?", ask(text=text.replace("practice", "elsewhere"), code=parts("bet")[0]["practice/bet.py"])[1]["why"]["fix"])
            self.assertEqual(ask(text="airflow")[1]["kind"], "")
            self.assertEqual(ask(code="SELECT 1")[0], 422)

    def test_the_example_on_the_page(self):
        page = (helpers.REPO / "datashift" / "web" / "errors.js").read_text(encoding="utf-8")
        out = self.read(json.loads(re.search(r'const EXAMPLE = (".*");', page)[1]), "", lambda: TABLES)
        self.says(out, "Line 1 of your query", "contry", "no column `contry`", "`country`?")
        tools = set(re.findall(r'(\w+): "', re.search(r"const TOOL = \{(.*?)\}", page)[1]))
        self.assertLessEqual({kind for _, kind, *_ in CASES}, tools)

    def test_the_names_of_the_real_tables(self):
        text = "SQL Error [42P01]: ERROR: relation \"playrs\" does not exist\n  Position: 15"
        with mock.patch.object(pasted, "_off", 0.0), mock.patch.object(base, "connect"), mock.patch.object(sqlerrors, "tables_of", return_value=lambda: TABLES):
            self.assertIn("`players`?", pasted.explain(text, "SELECT * FROM playrs")["why"]["fix"])


@unittest.skipUnless(os.environ.get("DATASHIFT_DOCKER"), "needs Docker: set DATASHIFT_DOCKER=1 to run it")
class RealPostgresTest(PastedCase):
    """What psql and psycopg really write about the wrong queries of test_sqlerrors."""

    @classmethod
    def setUpClass(cls):
        helpers.fresh_root()
        helpers.start_postgres(cls)
        cls.env = (ROOT / ".env").read_text()
        import psycopg
        with psycopg.connect(**base.conn_params(), autocommit=True) as conn:
            for table, columns in SAMPLE["tables"].items():
                conn.execute(f"CREATE TABLE {table} ({', '.join(columns)})")
            conn.execute(SAMPLE["data"])

    def setUp(self):
        super().setUp()
        put(".env", self.env)

    def test_psql(self):
        name = f"datashift-test-{os.getpid()}-{type(self).__name__.lower()}"
        ask = lambda sql: subprocess.run(["docker", "exec", name, "psql", "-U", "test", "-d", "test", "-c", "SET default_transaction_read_only = on", "-c", sql],         # noqa: E731
                                         capture_output=True, text=True, encoding="utf-8", timeout=60).stderr
        with ThreadPoolExecutor(4) as pool:
            texts = list(pool.map(ask, [m[0] for m in MESSAGES]))
        with base.connect() as conn:
            tables = sqlerrors.tables_of(conn)
            for (sql, message, at, mark, what, fix), text in zip(MESSAGES, texts):
                with self.subTest(sql):
                    out = self.read(text, sql, tables)
                    self.assertEqual((out["kind"], out["needs"], out["said"]), ("sql", "", message))
                    self.assertIn(what, out["why"]["what"])
                    self.assertIn(fix, out["why"]["fix"])
                    self.assertEqual(marked(out["why"]), mark)

    def test_psql_when_a_table_says_no(self):
        """Every message in one go: psql says all of them, and takes nothing back but the row itself."""
        name = f"datashift-test-{os.getpid()}-{type(self).__name__.lower()}"
        ask = lambda sql: subprocess.run(["docker", "exec", name, "psql", "-U", "test", "-d", "test", "-c", f"BEGIN; {RULES}", "-c", sql, "-c", "ROLLBACK"],         # noqa: E731
                                         capture_output=True, text=True, encoding="utf-8", timeout=60).stderr
        with ThreadPoolExecutor(4) as pool:
            for (sql, message, detail, what, fix), text in zip(KEYS, pool.map(ask, [k[0] for k in KEYS])):
                with self.subTest(sql):
                    out = self.read(text, sql, lambda: {"teams": ["name"]})
                    self.assertEqual((out["kind"], out["needs"], out["said"]), ("sql", "", message))
                    self.assertIn(what, out["why"]["what"])
                    self.assertIn(fix, out["why"]["fix"])

    def test_a_script_with_psycopg(self):
        for sql, message, at, mark, what, fix in MESSAGES:
            spread = sql.replace(" ", "\n    ", 1) if at and "'" not in sql.split(" ")[1] else sql
            code = f'from datashift.checks import base\nQUERY = """\n{spread}\n"""\nwith base.connect() as con:\n    con.execute(QUERY).fetchall()\n'
            if '"' in sql:
                continue            # \" would be another test
            with self.subTest(sql):
                with base.connect() as conn:
                    out = self.read(fail(code)[0], "", sqlerrors.tables_of(conn))
                self.assertIn(what, out["why"]["what"])
                self.assertIn(fix, out["why"]["fix"])

    def test_nobody_reaches_the_database(self):
        """The real words for the table AWAY: the wrong port, name, password, database and user."""
        import duckdb
        import psycopg
        good = {k: v for k, v in base.conn_params().items() if k != "connect_timeout"} | {"host": "127.0.0.1"}
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            closed = free.getsockname()[1]

        def says(program: str, changed: dict) -> str:
            address = {k: v for k, v in (good | changed).items() if v is not None}
            with duckdb.connect() as con, self.assertRaises((psycopg.Error, duckdb.Error)) as caught:
                if program == "psycopg":
                    psycopg.connect(**address, connect_timeout=2)
                con.execute("INSTALL postgres; LOAD postgres")
                con.execute(f"ATTACH '{' '.join(f'{k}={v}' for k, v in address.items())} connect_timeout=2' AS pg (TYPE postgres, READ_ONLY)")
            return "".join(traceback.format_exception_only(caught.exception))

        jobs = [(program, changed, what, fix) for program in ("psycopg", "duckdb") for changed, what, fix in (
            ({"port": closed}, "Nobody answer", "`"),
            ({"host": "no-such-host.invalid"}, "no computer with the name `no-such-host.invalid`", "your own database is at `localhost`"),
            ({"password": "wrong"}, "doesn't accept this password for the user `test`", "Compare it with"),
            ({"password": None}, "wants a password", "PASSWORD"),
            ({"dbname": "playlin"}, "it has no database with the name `playlin`", "In your `.env`, the name is `test`."),
            ({"user": "somebody"}, "doesn't accept this password for the user `somebody`", "In your `.env`, the user is `test`."))]
        with ThreadPoolExecutor(4) as pool:
            texts = list(pool.map(lambda job: says(*job[:2]), jobs))
        for (program, changed, what, fix), text in zip(jobs, texts):
            with self.subTest(program, changed=changed):
                out = self.read(text)
                self.assertEqual((out["kind"], out["needs"]), ("sql", ""))
                self.assertIn(what, out["why"]["what"])
                self.assertIn(fix.lower(), out["why"]["fix"].lower())
        name = f"datashift-test-{os.getpid()}-{type(self).__name__.lower()}"
        for args, what in ((["-U", "test", "-d", "playlin"], "it has no database with the name `playlin`"), (["-U", "somebody", "-d", "test"], "it has no user with the name `somebody`"),
                           (["-U", "test", "-h", "localhost", "-p", "5999"], "Nobody answers at `localhost`, port `5999`")):
            with self.subTest(args):
                text = subprocess.run(["docker", "exec", name, "psql", *args, "-c", "SELECT 1"], capture_output=True, text=True, encoding="utf-8", timeout=60).stderr
                self.assertIn(what, self.read(text)["why"]["what"])


if __name__ == "__main__":
    unittest.main()
