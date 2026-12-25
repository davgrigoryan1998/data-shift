"""Is everything running that a task needs? The lights must be right, the command must fit, and looking changes nothing.

The last part starts throwaway Postgres containers, so it only runs when you ask for it: set DATASHIFT_DOCKER=1.
"""
import ast
import importlib
import inspect
import os
import re
import socket
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from tests import helpers
from tests.test_server import request
from datashift import game, ready
from datashift.checks import base, doctor
from datashift.content import MISSIONS
from datashift.paths import ROOT

ENV = "POSTGRES_USER=playline\nPOSTGRES_PASSWORD=pw\nPOSTGRES_DB=playline\nPOSTGRES_PORT={}\n"
ONE = "services:\n  db:\n    image: postgres:16\n    env_file: .env\n    ports:\n      - \"5432:5432\"\n\nvolumes:\n  db-data:\n"
WITH_AIRFLOW = ONE.replace("\nvolumes:", "\n  # Level 6\n  airflow:\n    build: ./airflow\n    ports:\n      - \"8080:8080\"\n\nvolumes:")
LAKE = "services:\n  lake:\n    image: rustfs/rustfs:1.1.0\n  spark:\n    image: apache/spark:4.3.0\n"
STREAM = "services:\n  kafka:\n    image: apache/kafka:4.4.0\n"


def put(name: str, text: str) -> None:
    (ROOT / name).parent.mkdir(parents=True, exist_ok=True)
    (ROOT / name).write_text(text, encoding="utf-8")


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Door:
    """A program on a port that says nothing, or one whose door shuts at once, like Docker's while the program behind it isn't ready."""

    def __init__(self, shuts: bool):
        self.server = socket.create_server(("127.0.0.1", 0))
        self.port, self.open, self.shuts = self.server.getsockname()[1], [], shuts
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        while True:
            try:
                s, _ = self.server.accept()
            except OSError:
                return
            s.close() if self.shuts else self.open.append(s)

    def close(self):
        self.server.close()
        for s in self.open:
            s.close()


# ------------------------------------------------------------------ which outside things can the check of a task reach?

GOAL = {"connect": "db", "open_warehouse": "warehouse", "open_lake": "lake", "_health": "airflow"}
STARTS = {("1.2", "db"), ("3.2", "warehouse"), ("6.2", "airflow"), ("12.4", "kafka")}      # the task itself starts or creates it
_trees: dict[str, dict] = {}


def _node(fn):
    """The code of a function of the game."""
    if fn.__module__ not in _trees:
        tree = ast.parse(Path(sys.modules[fn.__module__].__file__).read_text(encoding="utf-8"))
        _trees[fn.__module__] = {n.name: n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    return _trees[fn.__module__].get(fn.__name__)


def _imports(fn, node) -> dict:
    """The names that a function imports only when it runs."""
    out = {}
    for n in ast.walk(node):
        if isinstance(n, ast.ImportFrom):
            where = fn.__module__.rsplit(".", n.level)[0] + ("." + n.module if n.module else "") if n.level else n.module
            if where.startswith("datashift"):
                for a in n.names:
                    out[a.asname or a.name] = getattr(importlib.import_module(where), a.name, None) or sys.modules.get(f"{where}.{a.name}")
    return out


def reached(fn) -> set[str]:
    out, seen, todo = set(), set(), [fn]
    while todo:
        f = inspect.unwrap(todo.pop())
        if not (inspect.isfunction(f) or inspect.isclass(f)) or f in seen or not f.__module__.startswith("datashift"):
            continue
        seen.add(f)
        out |= {GOAL[f.__name__]} if f.__name__ in GOAL else {"kafka"} if f.__module__ == "datashift.stream" else set()
        for cell in getattr(f, "__closure__", None) or ():
            todo += cell.cell_contents if isinstance(cell.cell_contents, (list, tuple)) else [cell.cell_contents]
        if inspect.isclass(f):
            todo += vars(f).values()
        if not (node := _node(f)):
            continue
        names = {**vars(sys.modules[f.__module__]), **_imports(f, node)}
        for n in ast.walk(node):
            if isinstance(n, ast.Name):
                todo.append(names.get(n.id))
            elif isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name):
                todo.append(getattr(names.get(n.value.id), n.attr, None))
    return out


class NeedsTest(unittest.TestCase):
    def test_the_list_names_real_tasks_in_their_order(self):
        order = list(MISSIONS)
        for thing, tasks in ready.NEEDS.items():
            self.assertEqual(tasks.split(), sorted(set(tasks.split()), key=order.index), thing)
        self.assertEqual(set(ready.NEEDS), set(ready.NAMES))
        self.assertEqual(set(ready.NEEDS), set(ready.LOOK))
        self.assertEqual(ready.OF["1.1"], [])
        self.assertEqual(ready.OF["12.6"], ["db", "lake", "kafka"])

    def test_no_task_is_forgotten(self):
        """What the checks of a task can reach, the task needs. So a new task with a database has its light, too."""
        found = 0
        for mid, m in MISSIONS.items():
            parts = [m, *m.get("phases", []), m["sql"] if isinstance(m.get("sql"), dict) else {}]
            for thing in set().union(*(reached(f) for part in parts for f in part.values() if callable(f)), set()):
                found += 1
                if (mid, thing) not in STARTS:
                    self.assertIn(thing, ready.OF[mid], mid)
        self.assertGreater(found, 45)

    def test_the_page_knows_the_names(self):
        page = (helpers.REPO / "datashift" / "web" / "back.js").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"(\w+): \"", re.search(r"const NAMES = \{(.*?)\}", page)[1]), list(ready.NAMES))
        self.assertEqual({m["id"]: m["needs"] for lvl in game.payload()["levels"] for m in lvl["missions"]}, ready.OF)


class ReadyCase(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root()

    def lights(self, mid: str, **states) -> dict:
        """Look at a task, with these answers instead of real ones: True, or what it says while it's off."""
        states.setdefault("docker", True)
        look = {i: (lambda x=x: (True, "on", None) if x is True else x if isinstance(x, tuple) else (False, "off", None)) for i, x in states.items()}
        with mock.patch.dict(ready.LOOK, look), mock.patch.object(ready, "_docker", look["docker"]), mock.patch.object(ready, "find_native_postgres", lambda: None):
            return ready.look(mid)


class HowTest(ReadyCase):
    def command(self, r: dict) -> str:
        return re.search(r"```\n(.+)\n```", r["how"][-1]["text"])[1]

    def test_everything_is_on(self):
        self.assertEqual(self.lights("1.3", db=True), {"things": [{"id": "db", "name": "The database", "on": True, "now": "on", "soon": False}], "ok": True, "how": []})
        self.assertEqual(self.lights("0.1"), {"things": [], "ok": True, "how": []})

    def test_only_the_database_in_the_file(self):
        put("docker-compose.yml", ONE)
        r = self.lights("1.3", db=False)
        self.assertEqual((r["ok"], [s["title"] for s in r["how"]]), (False, ["Start the database"]))
        self.assertEqual(self.command(r), "docker compose up -d")

    def test_only_what_is_off_and_only_what_the_task_needs(self):
        put("docker-compose.yml", WITH_AIRFLOW)
        self.assertEqual(self.command(self.lights("5.B", db=False, warehouse=True)), "docker compose up -d db")
        self.assertEqual(self.command(self.lights("6.3", db=True, airflow=False, warehouse=True)), "docker compose up -d airflow")
        self.assertEqual(self.command(self.lights("6.3", db=False, airflow=False, warehouse=True)), "docker compose up -d")
        put("cloud/compose.yml", LAKE)
        put("stream/compose.yml", STREAM)
        r = self.lights("12.6", db=False, lake=False, kafka=False)
        self.assertEqual((r["how"][0]["title"], self.command(r)), ("Start the database, the lake and Kafka", "docker compose up -d db lake kafka"))

    def test_the_service_has_another_name(self):
        put("docker-compose.yml", WITH_AIRFLOW.replace("  db:\n", "  postgres:\n"))
        self.assertEqual(self.command(self.lights("1.3", db=False)), "docker compose up -d postgres")
        put("docker-compose.yml", WITH_AIRFLOW.replace("  airflow:\n", "  scheduler:\n"))      # it doesn't know which one that is
        self.assertEqual(self.command(self.lights("6.3", db=True, airflow=False, warehouse=True)), "docker compose up -d")

    def test_files_of_windows(self):
        """Saved by an editor with \\r\\n and a byte order mark, and with comments."""
        (ROOT / "docker-compose.yml").write_bytes(b"\xef\xbb\xbf" + WITH_AIRFLOW.replace("services:", "services:   # mine").replace("  db:\n", "  db: # the database\n").replace("\n", "\r\n").encode())
        self.assertEqual(sorted(ready._services()), ["airflow", "db"])

    def test_docker_itself_is_off(self):
        put("docker-compose.yml", ONE)
        r = self.lights("1.3", db=False, docker=False)
        self.assertEqual([s["title"] for s in r["how"]], ["Start Docker Desktop", "Start the database"])
        self.assertEqual([s["title"] for s in self.lights("6.L", docker=False)["how"]], ["Start Docker Desktop"])

    def test_no_compose_file(self):
        self.assertEqual([s["title"] for s in self.lights("1.3", db=False)["how"]], ["Find your `docker-compose.yml`"])

    def test_postgres_for_windows(self):
        """Plan B has no Docker at all: so nobody tells these players to start it."""
        with mock.patch.dict(ready.LOOK, db=lambda: (False, "off", None), docker=lambda: (False, "not installed", "Install it.")), \
                mock.patch.object(ready, "_docker", side_effect=AssertionError), mock.patch.object(ready, "find_native_postgres", lambda: "psql.exe"):
            r = ready.look("1.3")
            self.assertEqual([s["title"] for s in r["how"]], ["Start PostgreSQL"])
            self.assertIn("**Services**", r["how"][0]["text"])
            self.assertEqual(ready.look("1.2"), {"things": [], "ok": True, "how": []})

    def test_starting_is_not_off(self):
        put("docker-compose.yml", WITH_AIRFLOW)
        r = self.lights("6.3", db=True, airflow=(False, ready.SOON, "Airflow is starting."), warehouse=True)
        self.assertEqual([(t["id"], t["on"], t["soon"]) for t in r["things"]], [("db", True, False), ("airflow", False, True), ("warehouse", True, False)])
        self.assertEqual(r["how"], [{"title": "Airflow", "text": "Airflow is starting."}])       # and no command: it runs already

    def test_the_server(self):
        self.assertEqual(request("GET", "/api/ready/0.1"), (200, {"things": [], "ok": True, "how": []}))
        self.assertGreaterEqual(request("GET", "/api/ready/99.9")[0], 400)


class LookTest(ReadyCase):
    """The real looks, at doors of this test."""

    def door(self, shuts: bool = False) -> Door:
        d = Door(shuts)
        self.addCleanup(d.close)
        return d

    def test_three_kinds_of_doors(self):
        self.assertIs(ready._alive(free_port()), False)
        self.assertIs(ready._alive(self.door().port), True)
        self.assertIs(ready._alive(self.door(shuts=True).port), None)
        self.assertEqual(ready._port(self.door(shuts=True).port)(), (False, "is starting", "It's starting. Give it half a minute."))

    def test_the_database_is_off(self):
        put(".env", ENV.format(free_port()))
        self.assertEqual(ready._db(), (False, "off", None))

    def test_the_database_is_starting(self):
        put(".env", ENV.format(self.door(shuts=True).port))
        self.assertEqual(ready._db(), (False, ready.SOON, "The database is starting. Give it some seconds."))

    def test_what_the_database_says(self):
        put(".env", ENV.format(5432))
        for patch in (mock.patch.object(ready, "answers", lambda _p: True), mock.patch.object(base, "answers", lambda _p: True)):
            patch.start()
            self.addCleanup(patch.stop)
        head = 'connection failed: connection to server at "127.0.0.1", port 5432 failed: '
        for said, now, text in (("FATAL:  the database system is starting up", ready.SOON, "is starting"),
                                ("could not receive data from server: Software caused connection abort (0x00002745/10053)", ready.SOON, "is starting"),
                                ("server closed the connection unexpectedly", ready.SOON, "is starting"),
                                ('FATAL:  password authentication failed for user "playline"', "answers, but you can't log in", "refused your user name or password"),
                                ('FATAL:  database "playline" does not exist', "answers, but you can't log in", "createdb -U playline playline`")):
            with self.subTest(said), mock.patch("psycopg.connect", side_effect=OSError(head + said)):
                on, is_now, what = ready._db()
                self.assertEqual((on, is_now), (False, now))
                self.assertIn(text, what)
                self.assertNotIn("Is your database running?", what)

    def test_a_wrong_password(self):
        p = {"user": "playline", "dbname": "sports"}
        put("docker-compose.yml", ONE.replace("  db:\n", "  postgres:\n"))
        self.assertIn('\ndocker compose exec postgres psql -U playline -d sports -c "\\password"\n', ready._login(p))
        (ROOT / "docker-compose.yml").unlink()
        with mock.patch.object(ready, "find_native_postgres", lambda: "psql.exe"):
            self.assertIn("chose in its installer", ready._login(p))
            self.assertNotIn("docker", ready._login(p))

    def test_nobody_has_to_delete_the_database(self):
        """A wrong password once led to `down -v`. In Level 1, that costs an hour. In Level 7, it costs everything."""
        put(".env", ENV.format(5432))
        for said in ('password authentication failed for user "playline"', 'database "playline" does not exist', 'role "playline" does not exist'):
            self.assertNotIn("down -v", " ".join(doctor._db_problem(said)), said)
        self.assertIn('`docker compose exec db psql -U playline -d playline -c "\\password"`', doctor._db_problem("password authentication failed")[1])
        self.assertNotIn("down -v", (helpers.REPO / "datashift" / "web" / "help.js").read_text(encoding="utf-8").split("password authentication failed", 1)[1].split("\n", 1)[0])

    def test_the_warehouse(self):
        self.assertEqual(ready._warehouse()[:2], (False, "can't be opened"))
        import duckdb
        (ROOT / "data").mkdir()
        duckdb.connect(str(ROOT / "data" / "warehouse.duckdb")).close()
        self.assertEqual(ready._warehouse(), (True, "free", None))

    def test_the_answer_of_docker(self):
        for answer, on, now in (((0, "29.9.3"), True, "engine 29.9.3"), ((1, "error during connect: ... dockerDesktopLinuxEngine"), False, "off"),
                                ((0, "error"), False, "off"), ((None, ""), False, "not installed"), ((-1, ""), False, ready.SOON)):
            with self.subTest(answer), mock.patch.object(ready, "run", lambda *_a, **_k: answer):
                self.assertEqual(ready._docker()[:2], (on, now))

    def test_looking_changes_no_file(self):
        put(".env", ENV.format(free_port()))
        put("docker-compose.yml", ONE)
        game.save(game.load())
        before = {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in ROOT.rglob("*") if p.is_file()}
        self.lights("1.3", db=ready._db())
        self.assertEqual({p: (p.stat().st_mtime_ns, p.read_bytes()) for p in ROOT.rglob("*") if p.is_file()}, before)


@unittest.skipUnless(os.environ.get("DATASHIFT_DOCKER") == "1", "set DATASHIFT_DOCKER=1 to run it (it needs Docker)")
class RealPostgresTest(unittest.TestCase):
    """The words of a real Postgres, from the first second to the last, and the repair of a wrong password."""

    @classmethod
    def setUpClass(cls):
        helpers.fresh_root()
        cls.name, cls.port = f"datashift-test-{os.getpid()}-ready", free_port()
        cls.env = f"POSTGRES_USER=playline\nPOSTGRES_PASSWORD=first\nPOSTGRES_DB=playline\nPOSTGRES_PORT={cls.port}\n"
        put(".env", cls.env)
        cls.addClassCleanup(subprocess.run, ["docker", "rm", "-f", "-v", cls.name], capture_output=True)

    def docker(self, *args: str, **more) -> subprocess.CompletedProcess:
        return subprocess.run(["docker", *args], capture_output=True, text=True, timeout=60, **more)

    def watch(self, *args: str) -> list[str]:
        """What the light says, again and again, until the command is through and the light is green."""
        p, seen, end = subprocess.Popen(["docker", *args], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL), [], time.time() + 45
        while time.time() < end:
            on, now, what = ready._db()
            seen += [] if seen and seen[-1] == now else [now]
            self.assertTrue(on or now in ("off", ready.SOON), (now, what))
            if on and p.wait() == 0:
                return seen
            time.sleep(0.1)
        self.fail(f"not ready after 45 seconds: {seen}")

    def test_the_whole_story(self):
        self.assertEqual(ready._db(), (False, "off", None))
        seen = self.watch("run", "-d", "--name", self.name, "-p", f"127.0.0.1:{self.port}:5432", "-e", "POSTGRES_USER=playline", "-e", "POSTGRES_PASSWORD=first", "-e", "POSTGRES_DB=playline", "postgres:16")
        self.assertEqual(seen[-1], f"answers on port {self.port}")
        self.docker("stop", "-t", "5", self.name)
        self.assertEqual(ready._db(), (False, "off", None))
        self.watch("start", self.name)

        with base.connect() as conn:
            self.assertEqual(conn.execute("SELECT current_user").fetchone(), ("playline",))
        put(".env", self.env.replace("first", "second"))
        on, now, what = ready._db()
        self.assertEqual((on, now), (False, "answers, but you can't log in"))
        self.assertIn("Your tables stay", what)
        # The repair from the advice, without its `docker compose`, and with a terminal that types.
        command = re.search(r"\ndocker compose exec db (psql .+?)\n", what)[1]
        self.docker("exec", self.name, "psql", "-U", "playline", "-d", "playline", "-c", "CREATE TABLE stays (id int)")
        typed = "{ sleep 1; echo second; sleep 1; echo second; sleep 1; } | timeout 8 script -qec " + "'" + command + "' /dev/null"
        out = self.docker("exec", self.name, "bash", "-c", typed).stdout
        self.assertIn('Enter new password for user "playline"', out)
        self.assertEqual(ready._db(), (True, f"answers on port {self.port}", None))
        with base.connect() as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM stays").fetchone(), (0,))

        # The name of the database is wrong, or it was never created
        put(".env", self.env.replace("first", "second").replace("DB=playline", "DB=sports"))
        what = ready._db()[2]
        self.docker("exec", self.name, *re.search(r"`docker compose exec db (createdb .+?)`", what)[1].split())
        self.assertTrue(ready._db()[0])


if __name__ == "__main__":
    unittest.main()
