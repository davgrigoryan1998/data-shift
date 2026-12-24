"""What a player adds to the guides of Level 11 ("YOUR PART"), and a small cloud to try it on."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request

from tests.helpers import blocks, fresh_root
from datashift.paths import ROOT


def change(code: str, *pairs: tuple[str, str]) -> str:
    for old, new in pairs:
        assert code.count(old) == 1, f"{old!r} is there {code.count(old)} times"
        code = code.replace(old, new)
    return code


LAKE_PART, INCLUDE = blocks("11.2", "yaml")
SPARK_PART, SPARK_VOLUME = blocks("11.5", "yaml")
SPARK_CONF = next(b for b in blocks("11.5", "text") if b.startswith("spark.master"))
COMPOSE = change(LAKE_PART, ("\nvolumes:\n  lake-data:", "\n" + SPARK_PART + "\nvolumes:\n  lake-data:")) + SPARK_VOLUME
DB = "services:\n  db:\n    image: postgres:16\n    environment:\n      POSTGRES_PASSWORD: test\n"

UPLOAD_GUIDE = blocks("11.2", "python")[0]
SKIP = "# YOUR PART: if the lake has this key already, with the same size, go on with the next file\n"
UPLOAD = change(UPLOAD_GUIDE, (SKIP, "if there.get(key) == file.stat().st_size:\n        continue\n"))
TRY_READER = blocks("11.3", "python")[0]
POLICY_GUIDE = blocks("11.3", "json")[0]


def policy(read: str = "s3:GetObject", see: str = "s3:ListBucket", place: str = "events") -> dict:
    parts = POLICY_GUIDE.replace("YOUR-PLACE", place).split("YOUR-ACTION")
    assert len(parts) == 3
    return json.loads(parts[0] + read + parts[1] + see + parts[2])


def both_places() -> dict:
    p = policy()
    p["Statement"][0]["Resource"].append("arn:aws:s3:::playline-lake/events_compact/*")
    p["Statement"][1]["Condition"]["StringLike"]["s3:prefix"].append("events_compact/*")
    return p


ASK_GUIDE = blocks("11.4", "python")[0]
ONE_DAY = "SELECT count(*) AS bets, sum(amount) AS staked\n    FROM {EVENTS}\n    WHERE event_type = 'bet' AND day = '2027-02-14'"
ASK = change(ASK_GUIDE, ("YOUR QUERY", ONE_DAY))

DAILY_GUIDE = blocks("11.5", "python")[0]
DAILY = change(DAILY_GUIDE, ('# YOUR PART: "staked" and "players"\n', 'F.sum(F.when(is_bet, F.col("amount"))).alias("staked"),\n'
                             '            F.countDistinct(F.when(F.col("player_id") > 0, F.col("player_id"))).alias("players"),\n'))
SESSIONS_GUIDE = blocks("11.6", "python")[0]
TOO_LONG = ("p.break_after_minutes\n", "p.break_after_minutes,\n               timestampdiff(MINUTE, v.started_at, v.ended_at) > p.break_after_minutes AS too_long\n")
SESSIONS = change(SESSIONS_GUIDE, TOO_LONG, ("FROM events\n", "FROM events\n            WHERE player_id > 0\n"))
COMPACT_GUIDE = blocks("11.B", "python", phase=1)[0]
COMPACT = change(COMPACT_GUIDE, ("# YOUR PART\n", '(live.dropDuplicates(["event_id"])\n     .repartition("day")\n     .write.mode("overwrite")\n'
                                 '     .partitionBy("day")\n     .parquet(f"{LAKE}/events_compact/"))\n'))
LIVE_BETS = ASK.split("def ask(")[0].replace("/events/*/*.parquet", "/events_compact/*/*.parquet") + (
    'print(connect().execute(f"""\n    SELECT count(*), sum(amount) FROM {EVENTS} WHERE event_type = \'bet\' AND day = \'2027-03-05\'\n""").fetchone())\n')


# ---------------------------------------------------------------- a small cloud, on ports of its own

def ready(*images: str) -> bool:
    """Docker is on, and these images are here already. A test never downloads one."""
    if not (os.environ.get("DATASHIFT_DOCKER") and shutil.which("docker")):
        return False
    try:
        import boto3  # noqa: F401
    except ImportError:
        return False
    return subprocess.run(["docker", "image", "inspect", *images], capture_output=True, timeout=30).returncode == 0


class Cloud:
    """The player's files from task 11.2 on, but on other ports and with another name, so a real lake is never touched."""
    ADMIN, SECRET, READER = "test-admin", "test-only-1234", "test-reader-1234"

    def __init__(self, number: int):
        self.name = f"datashift-cloud-test-{number}"
        self.port = 59000 + number * 10
        self.ports = {"9000:9000": f"{self.port}:9000", "9001:9001": f"{self.port + 1}:9001", "18080:18080": f"{self.port + 2}:18080"}

    def compose(self, *args: str, ok: bool = True, seconds: float = 100) -> str:
        r = subprocess.run(["docker", "compose", "-p", self.name, *args], cwd=ROOT, capture_output=True, encoding="utf-8", errors="replace", timeout=seconds,
                           stdin=subprocess.DEVNULL)
        if ok and r.returncode:
            raise AssertionError(f"docker compose {' '.join(args)}\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}")
        return r.stdout + r.stderr

    def write(self, path: str, text: str) -> None:
        (ROOT / path).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / path).write_text(text, encoding="utf-8")

    def env(self, **more: str) -> None:
        values = {"LAKE_URL": f"http://127.0.0.1:{self.port}", "LAKE_BUCKET": "playline-lake", "LAKE_KEY": self.ADMIN, "LAKE_SECRET": self.SECRET,
                  "LAKE_READER_KEY": "priya", "LAKE_READER_SECRET": self.READER, **more}
        self.write(".env", "".join(f"{k}={v}\n" for k, v in values.items()))

    def start(self) -> None:
        fresh_root("pipelines", "cloud/jobs", "cloud/logs")
        self.env()
        text = COMPOSE
        for old, new in self.ports.items():
            assert text.count(f"127.0.0.1:{old}") == 1, old
            text = text.replace(f"127.0.0.1:{old}", f"127.0.0.1:{new}")
        self.write("cloud/compose.yml", change(text, ("  spark-parts:\n", "  spark-parts:\n    name: datashift-test-spark-parts\n")) if text.endswith("  spark-parts:\n") else text)
        self.write("cloud/spark.conf", SPARK_CONF)
        self.write("docker-compose.yml", INCLUDE + "\n" + DB)
        self.stop()
        self.compose("up", "-d", "lake")
        self.wait()

    def wait(self) -> None:
        for _ in range(60):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{self.port}/", timeout=2)
                return
            except urllib.error.HTTPError:
                return              # an answer, even if it's "no"
            except OSError:
                time.sleep(0.5)
        raise AssertionError("The lake didn't start")

    def stop(self) -> None:
        self.compose("--profile", "jobs", "down", "--remove-orphans", "-t", "2", ok=False)
        subprocess.run(["docker", "volume", "rm", f"{self.name}_lake-data"], capture_output=True, timeout=30)

    def admin(self, method: str, path: str, body: dict | None = None) -> None:
        """What the website of the lake does when the player clicks Save or Submit."""
        from botocore.auth import SigV4Auth
        from botocore.awsrequest import AWSRequest
        from botocore.credentials import Credentials
        data = json.dumps(body).encode() if body is not None else b""
        r = AWSRequest(method=method, url=f"http://127.0.0.1:{self.port}/rustfs/admin/v3{path}", data=data,
                       headers={"Content-Type": "application/json", "x-amz-content-sha256": hashlib.sha256(data).hexdigest()})
        SigV4Auth(Credentials(self.ADMIN, self.SECRET), "s3", "eu-central-1").add_auth(r)
        urllib.request.urlopen(urllib.request.Request(r.url, data=data or None, headers=dict(r.headers), method=method), timeout=10).read()

    def rights(self, rules: dict, user: str = "priya") -> None:
        self.admin("PUT", "/add-canned-policy?name=events-reader", rules)
        self.admin("PUT", f"/add-user?accessKey={user}", {"secretKey": self.READER, "status": "enabled"})
        self.admin("PUT", f"/set-user-or-group-policy?policyName=events-reader&userOrGroup={user}&isGroup=false")
