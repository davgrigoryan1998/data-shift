"""Level 12: the partner's API, a consumer that survives a crash, and Spark on a stream.

ApiTest needs only the library requests. The other classes need confluent-kafka and DATASHIFT_DOCKER=1:
SaveTest, SaveMistakesTest, PoisonTest and RepairTest use Postgres, and the small Kafka that librdkafka has inside.
KafkaTest and WindowsTest need the images of Kafka and RustFS, and LiveSparkTest also needs Spark. A test never downloads an image.
"""
import datetime as dt
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import duckdb
import uvicorn

from tests import helpers, solutions11, solutions12 as s12
from tests.helpers import blocks, failed
from tests.solutions11 import change
from datashift import lake, stream
from datashift.checks import level12 as check
from datashift.checks.python_task import run_python
from datashift.content import MISSIONS
from datashift.paths import ROOT
from datashift.tools import live_bets as app, partner_api as api

try:
    import requests  # noqa: F401
except ImportError:
    requests = None
try:
    import confluent_kafka
except ImportError:
    confluent_kafka = None

POSTGRES, KAFKA, PAGE, RUSTFS, SPARK = "postgres:16", "apache/kafka:4.4.0", "kafbat/kafka-ui:v1.5.1", "rustfs/rustfs:1.1.0", "apache/spark:4.3.0"


def ready(*images: str) -> bool:
    return bool(confluent_kafka) and bool(os.environ.get("DATASHIFT_DOCKER") and shutil.which("docker")) and (
        subprocess.run(["docker", "image", "inspect", *images], capture_output=True, timeout=30).returncode == 0)


def write(path: str, text: str) -> None:
    (ROOT / path).parent.mkdir(parents=True, exist_ok=True)
    (ROOT / path).write_text(text, encoding="utf-8")


class Case(unittest.TestCase):
    def passes(self, rep):
        self.assertEqual(failed(rep), [])
        self.assertTrue(rep.passed)

    def fails(self, rep, *words):
        bad = " ".join(f"{i['label']} {i['detail']}" for i in rep.items if not i["ok"])
        self.assertTrue(bad, "The checks said yes")
        for w in words:
            self.assertIn(w, bad)


# ---------------------------------------------------------------- 12.2 and 12.3

@unittest.skipUnless(requests, "needs the library requests")
class ApiTest(Case):
    KEY = "mf-only-for-tests"

    @classmethod
    def setUpClass(cls):
        helpers.fresh_root("pipelines")
        cls.matches = []
        cls.app = api.make_app(cls.matches, cls.KEY)
        cls.server = uvicorn.Server(uvicorn.Config(cls.app, host="127.0.0.1", port=0, log_level="critical"))
        threading.Thread(target=cls.server.run, daemon=True).start()
        while not cls.server.started:
            time.sleep(0.01)
        cls.addClassCleanup(setattr, cls.server, "should_exit", True)
        port = cls.server.servers[0].sockets[0].getsockname()[1]
        write(".env", f"PARTNER_URL=http://127.0.0.1:{port}\nPARTNER_KEY={cls.KEY}\n")

    def knows(self, matches: list[dict]) -> None:
        self.app.state.matches = matches

    def fetch(self, *changes, code=None):
        write(check.FETCH, change(code or s12.FETCH, *changes))
        return check.matches_fetched({})

    def sync(self, *changes):
        write(check.SYNC, change(s12.SYNC, *changes))
        return check.matches_synced({})

    def test_the_way_through(self):
        self.knows(api.morning())
        write(check.FETCH, s12.FETCH)
        self.fails(check.matches_fetched({}), "`data/partner/matches.jsonl` has the partner's matches")
        self.assertEqual(run_python(check.FETCH).out, blocks("12.2", "text")[1])
        self.passes(check.matches_fetched({}))
        self.assertEqual(check.cancelled(), sum(m["status"] == "cancelled" for m in api.morning()))

        self.knows(api.match_day(api.morning()))
        write(check.SYNC, s12.SYNC)
        self.fails(check.matches_synced({}), "21 of 1,255 are missing", "--match-day")
        r = run_python(check.SYNC)
        self.assertEqual(r.out.strip(), blocks("12.3", "text")[0].strip().splitlines()[-1].strip(), r.err)
        self.passes(check.matches_synced({}))
        self.assertRegex(run_python(check.SYNC).out, r"^[12] changes since .* 1,255 matches now")
        self.passes(check.matches_fetched({}))

    def test_fetch_mistakes(self):
        self.fails(self.fetch(code=s12.FETCH_GUIDE), "only the first page: 50 of 257")
        self.fails(self.fetch(('    params["cursor"] = page["next_cursor"]\n', "")), "didn't stop", "first page")
        self.fails(self.fetch(('    if page["next_cursor"] is None:\n        break\n', "")), "didn't stop")
        self.fails(self.fetch(("    answer.raise_for_status()\n", ""), ('page["data"]', 'page.get("data", [])'), ('if page["next_cursor"] is', 'if page.get("next_cursor") is')), "With a wrong key, it stops with an error")
        self.fails(self.fetch((", timeout=10", "")), "No question waits forever")
        self.fails(self.fetch(('os.environ["PARTNER_KEY"]', repr(self.KEY))), "There's no key in your code")
        self.fails(self.fetch(("json.dumps(match)", 'json.dumps({"match_id": match["match_id"]})')), "some values are different")
        self.fails(self.fetch(('TARGET.open("w"', 'open("elsewhere.jsonl", "w"')), "didn't write `data/partner/matches.jsonl`")

    def test_a_wrong_key_and_no_end(self):
        """A script that never stops asking hasn't gone on "as if everything was fine"."""
        real = check._try

        def endless(*args, wrong_key=False, **more):
            t = real(*args, wrong_key=wrong_key, **more)
            return t._replace(run=t.run._replace(code=1, err="", stopped=True)) if wrong_key else t

        with mock.patch.object(check, "_try", endless):
            bad = failed(self.fetch())
        self.assertIn("didn't come to an end", str(bad))
        self.assertNotIn("everything was fine", str(bad))

    def test_sync_mistakes(self):
        wait, after = s12.WAIT[1], s12.RETRY_AFTER[1]
        self.fails(self.sync((wait, "wait = 1 + random.random() / 9")), "waits longer and longer", "twice as long")
        self.fails(self.sync((after, "pass")), "`Retry-After: 37`")
        self.fails(self.sync(("        changed += 1\n        " + s12.REPLACE[1], "        changed += 1")), "On a bad day", "21 matches are missing")
        self.fails(self.sync(("            time.sleep(wait)\n", "            pass\n")), "It doesn't wait between the tries")

    def test_more_sync_mistakes(self):
        self.fails(self.sync((', "updated_since": newest', "")), "had no `updated_since`")
        self.fails(self.sync(("elif answer.status_code < 500:\n                answer.raise_for_status()", "elif answer.status_code < 400:")), "After a `401`, it doesn't try again")
        self.fails(self.sync(("TRIES = 6", "TRIES = 1")), "It gave up after the first `429`")
        self.fails(self.sync(("TRIES = 6", "TRIES = 10**6"), ("2 ** attempt", "2 ** min(attempt, 5)")), "It tried", "five or six tries")
        self.fails(self.sync(("matches = {}\n", 'matches = {}\nold = TARGET.read_text()\nTARGET.write_text("")\n'), ("with TARGET.open(encoding=\"utf-8\") as file:\n    for line in file:", "if True:\n    for line in old.splitlines():")),
                   "Then the old file is still complete")

    def test_the_real_server(self):
        with mock.patch.object(api.time, "monotonic") as clock:
            busy = api.Busy()
            for start in (100, 200):        # after a quiet moment, everything begins again
                got = []
                for second in (0, 0, 0, 0, 1, 5, 5):
                    clock.return_value = start + second
                    no = busy(None)
                    got.append(no.status if no else 200)
                    if no and no.status == 429:
                        self.assertEqual(int(no.headers["Retry-After"]), 4 - second)
                self.assertEqual(got, [200, 503, 200, 429, 429, 200, 200])
        morning, evening = api.morning(), api.match_day(api.morning())
        self.assertEqual((len(morning), len(evening)), (1234, 1255))
        self.assertEqual(morning, api.morning())
        for m in morning:
            self.assertLessEqual(m["updated_at"], "2027-03-13T12:00:00Z")
        with tempfile.TemporaryDirectory() as tmp:
            key = api.my_key(Path(tmp) / "a" / "key.txt")
            self.assertEqual(key, api.my_key(Path(tmp) / "a" / "key.txt"))


class LiveBetsTest(Case):
    def test_the_same_every_time(self):
        for name, part in app.PARTS.items():
            one = app.messages(name)
            self.assertEqual(one, app.messages(name))
            good = {check._bet(m.value)["bet_id"] for m in one if check._bet(m.value)}
            more = app.VERY_LATE if name == "extra-time" else 0
            self.assertEqual(len(good), 100 * part.minutes + more)
            self.assertEqual(sum(check._bet(m.value) is None for m in one), app.BROKEN if name == "new-app" else 0)
        late = [m.minute - (dt.datetime.fromisoformat(b["placed_at"]).replace(tzinfo=None) - app.PARTS["first-half"].start).total_seconds() / 60
                for m in app.messages("first-half") if (b := json.loads(m.value))]
        self.assertLess(max(late), 10, "Nobody is later than the watermark")

    def test_what_is_a_bet(self):
        bet = json.loads(app.messages("first-half")[0].value)
        text = lambda **more: json.dumps(bet | more).encode()
        self.assertEqual(str(check._bet(text(stake="12,50"))["stake"]), "12.50")
        for bad in (b"{", b"[]", b"7", b"", text(stake=None), text(player_id=None), text(stake="many"), text(bet_id="")):
            self.assertIsNone(check._bet(bad), bad)
        self.assertEqual(check._repairable(text(player_id=None), "17")["player_id"], 17)
        for value, key in ((text(player_id=None), None), (text(player_id=None, stake=None), "17"), (text(), "17"), (b"{", "17")):
            self.assertIsNone(check._repairable(value, key))


# ---------------------------------------------------------------- 12.5 and 12.B, with a Kafka in memory

class ConsumerCase(Case):
    """The player's Kafka is a second small Kafka in memory here."""
    parts: tuple[str, ...] = ()

    @classmethod
    def setUpClass(cls):
        helpers.fresh_root("stream")
        helpers.start_postgres(cls)
        broker = subprocess.Popen([sys.executable, str(check.STAGE), "--broker"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        cls.addClassCleanup(lambda: (broker.kill(), broker.wait(10), broker.stdin.close(), broker.stdout.close()))
        with (ROOT / ".env").open("a") as env:
            env.write(f"KAFKA_URL={broker.stdout.readline().strip()}\n")
        for name in cls.parts:
            app.send(name, stream.address(), fast=True)

    def consume(self, seconds: float = 25) -> str:
        """Run the player's consumer in the player's folder, until nothing is waiting anymore."""
        with tempfile.TemporaryFile() as out:
            p = subprocess.Popen([sys.executable, "-u", str(check.STAGE), check.SAVE], cwd=ROOT, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                                 env={**os.environ, "DATASHIFT_GROUP": check.TO_POSTGRES, "PYTHONIOENCODING": "utf-8"})
            stop = time.monotonic() + seconds
            while time.monotonic() < stop and p.poll() is None:
                left = stream.waiting(check.TO_POSTGRES, app.TOPIC)
                if left is not None and not sum(left.values()):
                    break
                time.sleep(0.2)
            p.kill()
            p.wait()
            out.seek(0)
            return out.read().decode("utf-8", "replace")

    def save(self, *changes, code=None):
        write(check.SAVE, change(code or s12.SAVE, *changes))
        return check.bets_saved({})

    def ask_db(self, sql: str):
        from datashift.checks import base
        with base.connect() as c:
            return c.execute(sql).fetchone()[0]

    def clean(self):
        """The game's own databases are gone."""
        from datashift.checks import base
        with base.connect() as c:
            self.assertEqual(c.execute("SELECT datname FROM pg_database WHERE datname LIKE 'datashift%'").fetchall(), [])


NEEDS = "needs DATASHIFT_DOCKER=1, confluent-kafka and the image of Postgres"


@unittest.skipUnless(ready(POSTGRES), NEEDS)
class SaveTest(ConsumerCase):
    parts = ("first-half", "second-half")

    def test_the_way_through(self):
        self.fails(self.save(), "Your table `live.bets` has every bet", "Start `python stream/save_bets.py`")
        out = self.consume()
        self.assertIn("9,102 messages saved", out)
        self.passes(self.save())
        self.assertEqual(check.repeats(), 102)
        self.assertEqual(check.messages_in_topic(), 9102)
        self.clean()


@unittest.skipUnless(ready(POSTGRES), NEEDS)
class SaveMistakesTest(ConsumerCase):
    def test_lost(self):
        self.fails(self.save((s12.COMMITS[1], "consumer.commit(asynchronous=False)\n        db.commit()\n")),
                   "only after the bets are in the database", "First `db.commit()`")
        self.fails(self.save((s12.COMMITS[1], "consumer.commit(asynchronous=False)\n        db.commit()\n"), (
            "        with db.cursor() as cur:\n            cur.executemany(INSERT, bets)\n", ""), ("        db.commit()\n        total", "        with db.cursor() as cur:\n            cur.executemany(INSERT, bets)\n        db.commit()\n        total")),
                   "only after the bets are in the database", "First `db.commit()`")
        self.fails(self.save(('    "enable.auto.commit": False,\n', "")), "only after the bets are in the database", "Switch off the automatic commit")

    def test_nothing_comes(self):
        self.fails(self.save(('    "auto.offset.reset": "earliest",\n', "")), "It read nothing", "auto.offset.reset")
        self.fails(self.save(("connect_timeout=5", "connect_timeout=5, nothing=1")), "starts and makes the table", "Python stopped in line")
        self.clean()

    def test_twice(self):
        self.fails(self.save((s12.SKIP[1], s12.SKIP[0])), "Killed in the middle", "UniqueViolation")
        self.fails(self.save(("        db.commit()\n        consumer.commit", "        consumer.commit")), "it never saved them", "Is there a `db.commit()`?")

    def test_no_bookmark(self):
        self.fails(self.save(("        consumer.commit(asynchronous=False)\n", "")), "all messages are marked as done")
        with mock.patch.dict(sys.modules, {"confluent_kafka": None}):
            self.fails(check.bets_saved({}), "`confluent-kafka` isn't installed yet")


@unittest.skipUnless(ready(POSTGRES), NEEDS)
class PoisonTest(ConsumerCase):
    parts = ("new-app",)

    def patient(self, *changes, **options):
        write(check.SAVE, s12.patient(*changes, **options))
        return check.keeps_going({})

    def test_the_way_through(self):
        write(check.SAVE, s12.SAVE)
        self.assertRegex(self.consume(), r"(InvalidTextRepresentation|JSONDecodeError|KeyError|ProgrammingError|NotNullViolation)")
        self.fails(check.keeps_going({}), "your consumer keeps going", "Python stopped in line")
        self.fails(self.patient(), "Your table `live.bets` has every bet")
        self.consume()
        self.passes(self.patient())
        self.clean()


@unittest.skipUnless(ready(POSTGRES), NEEDS)
class DeadLettersTest(ConsumerCase):
    """In a class of its own, because it needs a Kafka that nobody has read yet."""
    parts = ("new-app",)

    def test_the_dead_letters(self):
        write(check.SAVE, s12.patient())
        self.consume()
        write(check.REPAIR, s12.REPAIR)
        self.fails(check.dead_repaired({}), "5 of 5 are missing")
        r = run_python(check.REPAIR, seconds=30)
        self.assertEqual(r.out.strip(), "Repaired 5 bets.", r.err)
        self.fails(check.dead_repaired({}), "no lag")
        self.consume()
        self.passes(check.dead_repaired({}))
        self.assertEqual(self.ask_db("SELECT count(*) FROM live.bets WHERE bet_id LIKE 'B-49%'"), 5)
        self.clean()


@unittest.skipUnless(ready(POSTGRES), NEEDS)
class PoisonMistakesTest(PoisonTest):
    parts = ()
    test_the_way_through = None

    def test_the_comma(self):
        self.fails(self.patient(comma=False), "your consumer keeps going")
        self.fails(self.patient(('.replace(",", ".")', '.replace(",", "")')), "`\"12,50\"` becomes 12.50", "wrong value")

    def test_the_bookmark(self):
        self.fails(self.patient(trap=True), "only broken messages")
        self.fails(self.patient(flush=False), "really sent before")

    def test_the_letters(self):
        self.fails(self.patient(("        key=message.key(),\n", "")), "They still have their key")
        self.fails(self.patient(("        value=message.value(),\n", '        value=str(problem),\n')), "without a change")
        self.fails(self.patient(("                put_aside(message, problem)\n", "                pass\n")), "14 of 14 aren't there")


@unittest.skipUnless(ready(POSTGRES), NEEDS)
class RepairMistakesTest(ConsumerCase):
    def repair(self, *changes):
        write(check.REPAIR, change(s12.REPAIR, *changes))
        return check.dead_repaired({})

    def test_mistakes(self):
        self.fails(self.repair(("        missing = {field for field in FIELDS if bet.get(field) is None}\n        if missing != {\"player_id\"}:\n            continue\n", "")), "no broken message back", "still broken")
        self.fails(self.repair(("int(message.key())", "1")), "have the wrong player")
        self.fails(self.repair(("int(message.key())", "message.key().decode()")), "still broken")

    def test_more_mistakes(self):
        self.fails(self.repair(('"bets", key=message.key(), ', '"bets", ')), "They have their key again")
        self.fails(self.repair(("            continue\n        missing", "            raise\n        missing")), "comes to an end", "JSONDecodeError")


# ---------------------------------------------------------------- with a real Kafka

class Live(solutions11.Cloud):
    """The lake of Level 11 and the Kafka of Level 12, on ports of their own."""

    def __init__(self, number: int):
        super().__init__(number)
        self.kafka = self.port + 5

    def env(self, **more: str) -> None:
        super().env(KAFKA_URL=f"127.0.0.1:{self.kafka}", **more)

    def start(self) -> None:
        super().start()
        write("stream/compose.yml", s12.KAFKA_PART.replace("127.0.0.1:9092", f"127.0.0.1:{self.kafka}").replace("127.0.0.1:8085", f"127.0.0.1:{self.port + 6}"))
        write("docker-compose.yml", s12.INCLUDE + "\n" + solutions11.DB)
        lines = solutions11.SPARK_CONF.splitlines()
        write("cloud/spark.conf", "\n".join(line + s12.CONNECTOR.strip() if line.startswith("spark.jars.packages") else line for line in lines) + "\n")
        self.compose("up", "-d", "kafka", *self.more)
        for _ in range(60):
            try:
                stream.partitions("nothing")
                return
            except stream.NoKafka:
                time.sleep(0.5)
        raise RuntimeError("Kafka didn't start")

    more: tuple[str, ...] = ()

    def stop(self) -> None:
        self.compose("--profile", "jobs", "rm", "-s", "-f", "-v", ok=False)       # Kafka's image also makes volumes without a name
        super().stop()
        subprocess.run(["docker", "volume", "rm", f"{self.name}_kafka-data"], capture_output=True, timeout=30)

    def guide(self, command: str) -> str:
        """A command from a guide, the way a player types it."""
        words = command.split()
        assert words[:4] == ["docker", "compose", "exec", "kafka"], command
        return self.compose("exec", "-T", *words[3:])


def command(mid: str, *words: str, phase: int = 0) -> str:
    found = [c.strip() for c in blocks(mid, phase=phase) if all(w in c for w in words)]
    assert len(set(found)) == 1, (mid, words, found)
    return found[0]


@unittest.skipUnless(ready(KAFKA, PAGE, RUSTFS), "needs DATASHIFT_DOCKER=1, confluent-kafka, boto3 and the images of Kafka, its page and RustFS")
class KafkaTest(Case):
    @classmethod
    def setUpClass(cls):
        cls.live = Live(6)
        cls.live.more = ("kafka-ui",)
        cls.addClassCleanup(cls.live.stop)
        cls.live.start()

    def test_the_guides(self):
        self.fails(check.kafka_filled({}), "There's no topic with this name yet")
        self.assertIn("Created topic bets.", self.live.guide(command("12.4", "--create")))
        self.fails(check.kafka_filled({}), "There are 0 of 4,500")
        out = subprocess.run([sys.executable, "-m", "datashift.tools.live_bets", "first-half", "--fast"], cwd=Path(__file__).parents[1], capture_output=True, text=True,
                             env={**os.environ, "DATASHIFT_ROOT": str(ROOT)}, timeout=60)
        self.assertIn("Done: 4,555 messages", out.stdout, out.stderr)
        self.fails(check.kafka_filled({}), "Kafka doesn't know the group `first-look`")
        write("stream/first_look.py", s12.FIRST_LOOK)
        one, two = (run_python("stream/first_look.py", seconds=40) for _ in range(2))
        self.assertRegex(one.out, r"^partition \d, offset \d+: \{\"bet_id\": \"B-1", one.err)
        self.assertEqual((len(one.out.splitlines()), len(two.out.splitlines())), (5, 5))
        self.assertFalse(set(one.out.splitlines()) & set(two.out.splitlines()), "The second run goes on")
        self.passes(check.kafka_filled({}))
        self.assertEqual(check.messages_in_topic(), 4555)
        self.assertIn(check.partition_of_player(), (0, 1, 2))

        ask = command("12.5", "--describe").replace("bets-to-postgres", "first-look")
        shown = self.live.guide(ask)
        for word in ("has no active members", "CURRENT-OFFSET", "LOG-END-OFFSET", "LAG"):
            self.assertIn(word, shown)
        self.assertEqual(sum(stream.waiting("first-look", "bets").values()), 4545)
        self.live.guide(command("12.5", "--reset-offsets").replace("bets-to-postgres", "first-look"))
        self.assertEqual(sum(stream.waiting("first-look", "bets").values()), 4555)
        self.assertIn("Created topic bets.dead.", self.live.guide(command("12.B", "--create", phase=1)))
        self.assertEqual(stream.read("bets.dead"), [])
        write("stream/compose.yml", "")
        self.fails(check.kafka_filled({}), "There's no file `stream/compose.yml` yet")


@unittest.skipUnless(ready(RUSTFS), "needs DATASHIFT_DOCKER=1, confluent-kafka, boto3 and the image of RustFS")
class WindowsTest(Case):
    """What Spark would write, made with DuckDB. So it's quick to try many mistakes."""

    @classmethod
    def setUpClass(cls):
        cls.cloud = solutions11.Cloud(7)
        cls.addClassCleanup(cls.cloud.stop)
        cls.cloud.start()
        broker = subprocess.Popen([sys.executable, str(check.STAGE), "--broker"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        cls.addClassCleanup(lambda: (broker.kill(), broker.wait(10), broker.stdin.close(), broker.stdout.close()))
        cls.cloud.env(KAFKA_URL=broker.stdout.readline().strip())
        cls.s3 = lake.client()
        cls.s3.create_bucket(Bucket="playline-lake", CreateBucketConfiguration={"LocationConstraint": lake.REGION})
        for name in ("first-half", "second-half", "extra-time"):
            app.send(name, stream.address(), fast=True)
        cls.truth: dict = {}
        for k, b in check._bets(stream.read("bets")).items():
            if not check._very_late(k):
                n, money = cls.truth.get(check._window(b), (0, 0))
                cls.truth[check._window(b)] = (n + 1, money + b["stake"])

    def result(self, rows, checkpoint: bool = True):
        for key in lake.listing(self.s3):
            self.s3.delete_object(Bucket="playline-lake", Key=key)
        if checkpoint:
            self.s3.put_object(Bucket="playline-lake", Key="checkpoints/live_windows/offsets/0", Body=b"x")
        if rows:
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
                con = duckdb.connect()
                con.execute("CREATE TABLE t (window_start TIMESTAMP, bets BIGINT, staked DECIMAL(20, 2))")
                con.executemany("INSERT INTO t VALUES (?, ?, ?)", [(w, n, money) for w, (n, money) in rows])
                con.execute(f"COPY t TO '{Path(tmp).as_posix()}/a.parquet' (FORMAT parquet)")
                con.close()
                self.s3.upload_file(f"{tmp}/a.parquet", "playline-lake", "marts/live_windows/part-0.parquet")
        return check.windows_counted({})

    def test_results(self):
        last = dt.datetime(2027, 3, 13, 20, 55)
        good = [(w, v) for w, v in sorted(self.truth.items()) if w <= last]
        self.assertEqual(len(good), 21)
        self.passes(self.result(good))
        self.assertEqual(check.too_late(), app.VERY_LATE)
        self.fails(self.result([]), "Your job has written `marts/live_windows/`")
        self.fails(self.result(good, checkpoint=False), "It has a checkpoint")
        self.fails(self.result(good * 2), "Each window is there once", "21 windows", "checkpoints/live_windows/")
        self.fails(self.result(good[:15]), "The last one starts at 20:25", "run the job again")
        self.fails(self.result(good[:3] + good[4:]), "no window that starts at 19:15")
        self.fails(self.result(sorted(self.truth.items())), "is your watermark long enough")
        self.fails(self.result([(w, (n + 4, m)) for w, (n, m) in good]), "You count some bets twice")
        self.fails(self.result([(w, (n - 4, m)) for w, (n, m) in good]), "Late bets are missing")
        self.fails(self.result([(w, (n, m + 1)) for w, (n, m) in good]), "but the money isn't")
        # after the incident's bets, Saturday's last windows are closed, too
        everything = sorted(self.truth.items())
        app.send("new-app", stream.address(), fast=True)
        self.passes(self.result(good))
        self.passes(self.result(everything))
        sunday = dt.datetime(2027, 3, 14, 15, 40)
        self.fails(self.result([*everything, (sunday, (1, 1))]), "The window from 15:40 is closed already", "is your watermark long enough")


@unittest.skipUnless(ready(KAFKA, RUSTFS, SPARK), "needs DATASHIFT_DOCKER=1, confluent-kafka, boto3 and the images of Kafka, RustFS and Spark")
class LiveSparkTest(Case):
    def test_the_real_job(self):
        live = Live(8)
        self.addCleanup(live.stop)
        live.start()
        lake.client().create_bucket(Bucket="playline-lake", CreateBucketConfiguration={"LocationConstraint": lake.REGION})
        live.guide(command("12.4", "--create"))
        for name in ("first-half", "second-half"):
            app.send(name, stream.address(), fast=True)
        write("cloud/jobs/live_windows.py", s12.WINDOWS)
        run = command("12.6", "docker", "live_windows.py").split()
        self.assertEqual(run[:4], ["docker", "compose", "run", "--rm"])
        one = live.compose("run", "--rm", "-T", *run[4:], seconds=110)
        for line in blocks("12.6", "text")[1].strip().splitlines():
            self.assertIn(line.strip(), one)
        self.assertIn("|2027-03-13 20:25:00|", one)
        self.assertNotIn("|2027-03-13 20:30:00|", one)
        app.send("extra-time", stream.address(), fast=True)
        self.fails(check.windows_counted({}), "The last one starts at 20:25")
        two = live.compose("run", "--rm", "-T", *run[4:])
        self.assertIn("Read 3,033 new messages", two)
        self.assertIn("|2027-03-13 20:55:00|", two)
        self.assertNotIn("|2027-03-13 21:00:00|", two)
        self.passes(check.windows_counted({}))
        self.assertEqual(check.too_late(), app.VERY_LATE)


class ContentTest(Case):
    def test_the_guides_fit_together(self):
        for name in ("FETCH", "SYNC", "FIRST_LOOK", "SAVE", "WINDOWS", "REPAIR"):
            compile(getattr(s12, name), name, "exec")
        compile(s12.patient(), "patient", "exec")
        self.assertIn(f"5 of the {app.BROKEN}", MISSIONS["12.B"]["phases"][1]["text"])
        port = int(re.search(r"127\.0\.0\.1:(\d+)/docs", MISSIONS["12.2"]["body"]).group(1))
        self.assertEqual(port, api.PORT)
        self.assertIn(f"KAFKA_URL={stream.DEFAULT}", MISSIONS["12.4"]["body"])

    def test_no_kafka(self):
        helpers.fresh_root("stream")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            write(".env", f"KAFKA_URL=127.0.0.1:{sock.getsockname()[1]}\n")
            if confluent_kafka:
                self.fails(check.kafka_filled({}), "docker compose up -d kafka", "There's no file `stream/compose.yml` yet")
                write(".env", "KAFKA_URL=localhost\n")
                self.fails(check.windows_counted({}), "should look like")
        with mock.patch.dict(sys.modules, {"confluent_kafka": None}):
            self.fails(check.kafka_filled({}), "python -m pip install -r requirements.txt")
            with self.assertRaises(check.NotReady):
                check.messages_in_topic()


if __name__ == "__main__":
    unittest.main()
