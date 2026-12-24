"""Level 11 on a real (small) cloud: RustFS in Docker, filled the way the guides say.

CloudTest needs Docker, the image rustfs/rustfs:1.1.0 and boto3. What Spark would write is made with DuckDB here, because that's quick.
SparkTest runs the three jobs for real, on all ten million events. It also needs the image apache/spark:4.3.0.
Set DATASHIFT_DOCKER=1 for both. A test never downloads an image.
"""
import json
import re
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import duckdb

from tests import helpers
from tests.helpers import blocks, failed
from tests.solutions11 import (ASK, ASK_GUIDE, COMPACT, DAILY, LIVE_BETS, SESSIONS, SESSIONS_GUIDE, TRY_READER, UPLOAD, UPLOAD_GUIDE, Cloud, both_places, change,
                               policy, ready)
from datashift import lake
from datashift.checks import level11 as check
from datashift.content import MISSIONS
from datashift.paths import ROOT
from datashift.tools import app_events as app

RUSTFS, SPARK = "rustfs/rustfs:1.1.0", "apache/spark:4.3.0"


def script(path: str):
    return check.run_python(path, seconds=60)


class CloudCase(unittest.TestCase):
    number, rows = 1, 300_000
    cloud: Cloud

    @classmethod
    def setUpClass(cls):
        cls.cloud = Cloud(cls.number)
        cls.addClassCleanup(cls.cloud.stop)
        cls.cloud.start()
        cls.s3 = lake.client()
        cls.s3.create_bucket(Bucket="playline-lake", CreateBucketConfiguration={"LocationConstraint": lake.REGION})
        app.february(rows=cls.rows)
        cls.cloud.write("pipelines/upload_app.py", UPLOAD)
        cls.first = script("pipelines/upload_app.py")

    def passes(self, rep):
        self.assertEqual(failed(rep), [])
        self.assertTrue(rep.passed)

    def fails(self, rep, *words):
        bad = failed(rep)
        self.assertTrue(bad, "The checks said yes")
        for w in words:
            self.assertIn(w, " ".join(f"{x[0]} {x[1]}" if isinstance(x, tuple) else str(x) for x in bad))

    def put(self, prefix: str, sql: str, options: str = "") -> None:
        """Make files with DuckDB, and put them where a Spark job would write them. What was there before goes away."""
        self.clear(prefix)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            con = duckdb.connect()
            events = f"read_parquet('{(app.HOME / 'events').as_posix()}/*/*.parquet', hive_partitioning = true)"
            live = f"read_parquet('{tmp}/live/**/*.parquet', hive_partitioning = true, union_by_name = true)"
            if "{live}" in sql:
                keys = list(lake.listing(self.s3, app.LIVE + "/"))
                lake.download(self.s3, keys, Path(tmp) / "live")
            out = Path(tmp) / "out"
            out.mkdir()
            players = (app.HOME / "players/players.parquet").as_posix()
            con.execute(f"COPY ({sql.format(events=events, live=live, players=players)}) TO '{out.as_posix()}{'' if options else '/part-0.parquet'}' (FORMAT parquet{options})")
            con.close()
            for f in out.rglob("*.parquet"):
                self.s3.upload_file(str(f), "playline-lake", prefix + f.relative_to(out).as_posix())

    def clear(self, prefix: str) -> None:
        for key in lake.listing(self.s3, prefix):
            self.s3.delete_object(Bucket="playline-lake", Key=key)

    def diary(self, name: str, tasks: list[int]) -> None:
        lines = [{"Event": "SparkListenerApplicationStart", "App Name": name}] + [
            {"Event": "SparkListenerTaskEnd", "Stage ID": 3, "Task Metrics": {"Shuffle Read Metrics": {"Total Records Read": n}}} for n in tasks] + [
            {"Event": "SparkListenerApplicationEnd"}]
        self.cloud.write("cloud/logs/local-1", "\n".join(json.dumps(x, separators=(",", ":")) for x in lines))


@unittest.skipUnless(ready(RUSTFS), "needs DATASHIFT_DOCKER=1, boto3 and the image of RustFS")
class LakeTest(CloudCase):
    def tearDown(self):
        self.cloud.env()
        self.cloud.write("pipelines/upload_app.py", UPLOAD)
        self.cloud.rights(policy())

    def test_upload(self):
        self.assertEqual(self.first.out.strip(), blocks("11.2", "text")[1].strip(), self.first.err)
        self.assertEqual(script("pipelines/upload_app.py").out.strip(), blocks("11.2", "text")[2].strip())
        self.passes(check.lake_filled({}))
        self.cloud.write("pipelines/upload_app.py", UPLOAD_GUIDE)
        self.fails(check.lake_filled({}), "doesn't compare the size")
        self.cloud.write("pipelines/upload_app.py", UPLOAD.replace('os.environ["LAKE_SECRET"]', repr(self.cloud.SECRET)))
        self.fails(check.lake_filled({}), "no passwords in your code", "`pipelines/upload_app.py`")

    def test_upload_mistakes(self):
        one = "events/day=2027-02-03/data_0.parquet"
        self.s3.delete_object(Bucket="playline-lake", Key=one)
        self.fails(check.lake_filled({}), "1 of 29 files are missing", one)
        self.s3.put_object(Bucket="playline-lake", Key="data/app/" + one, Body=b"x")
        self.fails(check.lake_filled({}), f"Your keys look like `data/app/{one}`")
        self.s3.delete_object(Bucket="playline-lake", Key="data/app/" + one)
        self.s3.put_object(Bucket="playline-lake", Key=one, Body=b"half a file")
        self.fails(check.lake_filled({}), "another size")
        self.assertIn("Sent 1 files", script("pipelines/upload_app.py").out)
        self.passes(check.lake_filled({}))

    def test_connection_mistakes(self):
        main = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
        self.cloud.write("docker-compose.yml", main.replace("include:", "# include:").replace("  - cloud", "#  - cloud"))
        self.fails(check.lake_filled({}), "two lines with `include:`")
        self.cloud.write("docker-compose.yml", main)
        for values, words in (({"LAKE_SECRET": "wrong-password-9"}, "`LAKE_SECRET` is not the right password"), ({"LAKE_KEY": "nobody"}, "doesn't know the user in `LAKE_KEY`"),
                              ({"LAKE_BUCKET": "other"}, "no bucket with the name `other`"), ({"LAKE_URL": "http://127.0.0.1:59999"}, "Nothing answers at"),
                              ({"LAKE_SECRET": ""}, "`.env` has no value for `LAKE_SECRET`"), ({"LAKE_SECRET": "password"}, "too easy to guess")):
            with self.subTest(values):
                self.cloud.env(**values)
                self.fails(check.lake_filled({}), words)

    def test_reader(self):
        self.cloud.rights(policy())
        self.cloud.write("pipelines/try_reader.py", TRY_READER)
        self.assertEqual(script("pipelines/try_reader.py").out.strip(), blocks("11.3", "text")[0].strip())
        self.passes(check.reader_key({}))
        self.assertNotIn("events/_test.txt", lake.listing(self.s3))

    def test_reader_mistakes(self):
        before = lake.listing(self.s3)
        open_list = policy()
        del open_list["Statement"][1]["Condition"]
        everything = policy()
        everything["Statement"][0]["Resource"] = ["arn:aws:s3:::playline-lake/*"]
        for rules, words in ((open_list, ["she can see its name", "`Condition`"]), (everything, ["She can open the file with the players"]), (policy(read="s3:*"), ["She could replace"]),
                             (policy(read="s3:ListBucket"), ["can't open a file"]), (policy(see="s3:GetObject"), ["can't see the names"]), (policy(place="event"), ["can't see the names"])):
            with self.subTest(words):
                self.cloud.rights(rules)
                self.fails(check.reader_key({}), *words)
        self.cloud.rights(policy())
        self.cloud.env(LAKE_READER_KEY=self.cloud.ADMIN, LAKE_READER_SECRET=self.cloud.SECRET)
        self.fails(check.reader_key({}), "is the root user")
        self.cloud.env(LAKE_READER_SECRET="wrong-password-9")
        self.fails(check.reader_key({}), "`LAKE_READER_SECRET` is not the right password")
        self.cloud.env(LAKE_READER_KEY="")
        self.fails(check.reader_key({}), "`.env` has no value for `LAKE_READER_KEY`")
        self.assertEqual(lake.listing(self.s3), before)

    def test_ask(self):
        self.cloud.rights(policy())
        self.cloud.write("pipelines/ask_the_lake.py", ASK)
        self.passes(check.cheap_question({}))
        for code, words in ((ASK_GUIDE, ["YOUR QUERY"]), (ASK.replace("LAKE_READER_", "LAKE_"), ["the root key"]),
                            (change(ASK, (" AND day = '2027-02-14'", "")), ["Filter the day"]),
                            (change(ASK, ("WHERE event_type = 'bet' AND day", "WHERE day")), ["`event_type = 'bet'`"]),
                            (ASK + "\nprint(1 / 0)\n", ["The script runs", "ZeroDivisionError"])):
            with self.subTest(words):
                self.cloud.write("pipelines/ask_the_lake.py", code)
                self.fails(check.cheap_question({}), *words)
        q = next(q for q in MISSIONS["11.4"]["questions"] if q["id"] == "valentine")
        self.assertGreater(q["answer_fn"](), 1000)


DAILY_SQL = """SELECT day, count(*) AS events, count(*) FILTER (event_type = 'bet') AS bets, sum(amount) FILTER (event_type = 'bet') AS staked,
    count(DISTINCT player_id) FILTER (player_id > 0) AS players FROM {events} GROUP BY 1"""
SESSIONS_SQL = """WITH g AS (SELECT player_id, event_time, event_time - lag(event_time) OVER (PARTITION BY player_id ORDER BY event_time) AS pause FROM {events} WHERE player_id > 0),
    n AS (SELECT *, count(*) FILTER (pause IS NULL OR pause > INTERVAL 30 MINUTES) OVER (PARTITION BY player_id ORDER BY event_time) AS visit FROM g),
    v AS (SELECT player_id, visit, min(event_time) AS started_at, max(event_time) AS ended_at, count(*) AS events FROM n GROUP BY 1, 2),
    m AS (SELECT v.*, date_diff('second', started_at, ended_at) // 60 AS minutes, break_after_minutes FROM v LEFT JOIN read_parquet('{players}') USING (player_id))
    SELECT * EXCLUDE (visit), minutes > break_after_minutes AS too_long FROM m"""
COMPACT_SQL = "SELECT DISTINCT * FROM {live}"
BY_DAY = ", PARTITION_BY (day)"


@unittest.skipUnless(ready(RUSTFS), "needs DATASHIFT_DOCKER=1, boto3 and the image of RustFS")
class MartsTest(CloudCase):
    """What the jobs of 11.5 and 11.6 write, right and wrong."""
    number = 2

    def test_daily(self):
        self.fails(check.first_job({}), "Run your job", "daily_activity.py")
        self.diary("daily_activity", [10, 10])
        self.put("marts/daily_activity/", DAILY_SQL)
        self.passes(check.first_job({}))
        for old, new, words in (("sum(amount) FILTER (event_type = 'bet')", "sum(amount)", "The deposits are in there, too"),
                                ("FILTER (player_id > 0)", "", "exactly one too many"), ("count(DISTINCT player_id)", "count(player_id)", "not every player once"),
                                ("AS staked", "AS money", "Missing: `staked`"), ("GROUP BY 1", "WHERE day < '2027-02-20' GROUP BY 1", "19 rows for 19 days")):
            with self.subTest(words):
                self.put("marts/daily_activity/", change(DAILY_SQL, (old, new)))
                self.fails(check.first_job({}), words)
        self.put("marts/daily_activity/", DAILY_SQL)
        self.diary("another_job", [10])
        self.fails(check.first_job({}), "no finished run with the name `daily_activity`")

    def test_sessions(self):
        self.diary("play_sessions", [500_000] * 11 + [600_000])
        self.put("marts/play_sessions/", SESSIONS_SQL)
        self.passes(check.sessions_fixed({}))
        everybody = change(SESSIONS_SQL, (" WHERE player_id > 0", ""))
        for sql, words in ((everybody, ['1 visit of "player 0"']), (change(SESSIONS_SQL, ("INTERVAL 30 MINUTES", "INTERVAL 3 MINUTES")), ["You have", "and right is"]),
                           (change(SESSIONS_SQL, ("minutes > break_after_minutes", "minutes < break_after_minutes")), ["`too_long`"]),
                           (change(SESSIONS_SQL, ("// 60", "// 3600")), ["not their `minutes`"]),
                           (change(SESSIONS_SQL, (", minutes > break_after_minutes AS too_long", "")), ["Missing: `too_long`"])):
            with self.subTest(words):
                self.put("marts/play_sessions/", sql)
                self.fails(check.sessions_fixed({}), *words)
        self.put("marts/play_sessions/", SESSIONS_SQL)
        self.diary("play_sessions", [500_000] * 11 + [4_012_040])
        self.fails(check.sessions_fixed({}), "4,012,040 records", "a normal one 500,000")


@unittest.skipUnless(ready(RUSTFS), "needs DATASHIFT_DOCKER=1, boto3 and the image of RustFS")
class SmallFilesTest(CloudCase):
    """What the job of 11.B writes, right and wrong. Five days are enough here."""
    number = 6

    def setUp(self):
        for target, values in ((app, {"LIVE_DAYS": 5, "LIVE_ROWS": 100_000}), (check, {"SLOTS": 5 * 96})):
            patch = mock.patch.multiple(target, **values)
            patch.start()
            self.addCleanup(patch.stop)

    def test_compact(self):
        self.fails(check.compacted({}), "Send them again")
        with self.assertRaisesRegex(lake.NoLake, "--live"):
            app.to_lake(late=True)
        said = app.to_lake(late=False)
        self.assertIn(f"{check.SLOTS:,} files", said)
        self.fails(check.compacted({}), "compact_live.py")
        self.put("events_compact/", COMPACT_SQL, BY_DAY)
        self.passes(check.compacted({}))
        self.fails(check.stays_compact({}), "The late events have arrived")
        for sql, options, words in (("SELECT * FROM {live}", BY_DAY, "more than once"), (COMPACT_SQL, "", ".partitionBy"), (COMPACT_SQL + " WHERE day < '2027-03-05'", BY_DAY, "nothing for 2027-03-05"),
                                    (COMPACT_SQL + " WHERE event_type <> 'deposit'", BY_DAY, "different events")):
            with self.subTest(words):
                self.put("events_compact/", sql, options)
                self.fails(check.compacted({}), words)
        self.put("events_compact/", "SELECT * FROM {live}", BY_DAY)     # one mistake, so only one line may be red
        self.assertEqual(len(failed(check.compacted({}))), 1)
        self.put("events_compact/", COMPACT_SQL.replace("*", "* REPLACE (CAST(amount * 2 AS DECIMAL(10, 2)) AS amount)", 1), BY_DAY)
        self.fails(check.compacted({}), "the amounts of your bets")
        self.put("events_compact/", COMPACT_SQL, BY_DAY)
        key = next(k for k in lake.listing(self.s3, "events_compact/day=2027-03-02/"))
        self.s3.copy_object(Bucket="playline-lake", Key=key.replace(".parquet", "-b.parquet"), CopySource={"Bucket": "playline-lake", "Key": key})
        self.fails(check.compacted({}), "2 files for 2027-03-02", ".repartition")


@unittest.skipUnless(ready(RUSTFS), "needs DATASHIFT_DOCKER=1, boto3 and the image of RustFS")
class LateEventsTest(CloudCase):
    """The second step of 11.B: late events, Priya's rights, and her page."""
    number = 8

    def test_late(self):
        app.to_lake(late=False)
        self.put("events_compact/", COMPACT_SQL, BY_DAY)
        self.assertRegex(app.to_lake(late=True), r"\d+ new events, and \d+ that had arrived before")
        self.cloud.rights(policy())
        self.cloud.write("pipelines/live_bets.py", LIVE_BETS)
        self.fails(check.stays_compact({}), "Run your job again, now that the late file is there", "`events_compact/`")
        self.put("events_compact/", COMPACT_SQL, BY_DAY)
        self.cloud.rights(both_places())
        self.passes(check.stays_compact({}))
        self.cloud.write("pipelines/live_bets.py", LIVE_BETS.replace("events_compact", "events_live"))
        self.fails(check.stays_compact({}), "and not `events_live/`")
        self.cloud.write("pipelines/live_bets.py", LIVE_BETS.replace("2027-03-05", "2027-03-06"))
        self.fails(check.stays_compact({}), "It prints the bets and the money of 5 March 2027", "Right is one row")


@unittest.skipUnless(ready(RUSTFS, SPARK), "needs DATASHIFT_DOCKER=1, boto3, and the images of RustFS and Spark")
class SparkCase(CloudCase):
    rows = app.ROWS

    def job(self, name: str, code: str, ok: bool = True) -> str:
        self.cloud.write(f"cloud/jobs/{name}", code)
        start = time.time()
        out = self.cloud.compose("run", "--rm", "-T", "spark", name, ok=ok)
        print(f"\n{name} took {time.time() - start:.0f} s")
        return out


class FirstJobTest(SparkCase):
    number = 3

    def test_numbers_of_the_guide(self):
        """The guides show real numbers. A player with the same events must get exactly these."""
        self.cloud.rights(policy())
        self.cloud.write("pipelines/ask_the_lake.py", ASK)
        out = script("pipelines/ask_the_lake.py").out
        shown = blocks("11.4", "text")[0]
        for line in re.findall(r"answer: \((\d+)", shown):
            self.assertIn(f"answer: ({line},", out)
        print("\n" + out)
        self.passes(check.cheap_question({}))

    def test_daily(self):
        out = self.job("daily_activity.py", DAILY)
        row = next(line for line in blocks("11.5", "text")[1].splitlines() if "2027-02-01" in line)
        self.assertIn(row, out)
        self.passes(check.first_job({}))
        self.cloud.compose("up", "-d", "spark-history")


class SessionsTest(SparkCase):
    number = 4

    def test_sessions(self):
        out = self.job("play_sessions.py", SESSIONS_GUIDE)
        self.assertIn(blocks("11.6", "text")[0].strip(), out)
        run = check.last_run("play_sessions")
        print("\nbefore:", run)
        self.fails(check.sessions_fixed({}), "Missing: `too_long`")
        self.assertGreater(run.biggest, 4_000_000)          # one worker has the mountain
        out = self.job("play_sessions.py", SESSIONS)
        print("after: ", check.last_run("play_sessions"), "\n" + "\n".join(out.splitlines()[-9:]))
        self.passes(check.sessions_fixed({}))


class CompactTest(SparkCase):
    number, rows = 5, 300_000

    def test_compact(self):
        print("\n" + app.to_lake(late=False))
        self.job("compact_live.py", COMPACT)
        self.passes(check.compacted({}))
        print(app.to_lake(late=True))
        self.job("compact_live.py", COMPACT)
        self.cloud.rights(both_places())
        self.cloud.write("pipelines/live_bets.py", LIVE_BETS)
        self.passes(check.stays_compact({}))


class ContentTest(unittest.TestCase):
    def test_numbers_fit(self):
        self.assertEqual(check.SLOTS, 1344)
        text = MISSIONS["11.B"]["phases"][0]["text"]
        month = 30 * 24 * 360 * check.SLOTS
        self.assertEqual(round(month / 1e6), 348)
        self.assertEqual(round(month / 1000 * 0.0004), 139)
        for words in ("1,344", "348 million", "3.6 million", "about $1.45"):
            self.assertIn(words, text)
