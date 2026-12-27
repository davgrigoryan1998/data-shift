"""Level 12 checks: APIs and streaming.

A script that works on a quiet day proves little. So the game tries the player's scripts in a small world of its own: a partner API
that is sometimes busy or broken, and a Kafka that lives in memory. The scripts run on a copy in a temporary folder.

The consumers of 12.5 and 12.B write to a database. For them, the game makes an empty database of its own next to the player's
(its name starts with datashift_check_), and deletes it a few seconds later. The player's own tables are only read.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from contextlib import contextmanager
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Callable, Iterator, NamedTuple

from .. import lake, stream
from ..paths import ROOT
from ..tools import live_bets as app
from ..tools import partner_api as api
from .base import DatabaseError, NotReady, Report, conn_params, connect, read_env
from .level11 import _bare, _included, _n, _open_lake, _text
from .python_task import Run, find_script, run_python, why

FETCH, SYNC = "pipelines/fetch_matches.py", "pipelines/sync_matches.py"
SAVE, REPAIR = "stream/save_bets.py", "stream/repair_dead.py"
COMPOSE = "stream/compose.yml"
MATCHES = "data/partner/matches.jsonl"
TOPIC, DEAD = app.TOPIC, "bets.dead"
FIRST_LOOK, TO_POSTGRES = "first-look", "bets-to-postgres"
WINDOWS = "live_windows"
STAGE = Path(__file__).with_name("rehearse.py")
SECONDS = 45


# ---------------------------------------------------------------- a small world for the player's scripts

@contextmanager
def _copy(folder: str) -> Iterator[Path]:
    """A temporary project with a copy of the player's scripts from one folder."""
    with tempfile.TemporaryDirectory(prefix="datashift-", ignore_cleanup_errors=True) as tmp:
        home = Path(tmp)
        (home / folder).mkdir()
        for f in (ROOT / folder).glob("*.py"):
            shutil.copy(f, home / folder / f.name)
        yield home


@contextmanager
def _partner(matches: list[dict], key: str, mood: Callable | None = None, biggest: int = api.BIGGEST_PAGE):
    """The partner's API with other data, on a free port. Gives its address, and the list of all questions that it got."""
    import uvicorn
    web = api.make_app(matches, key, mood, biggest)
    server = uvicorn.Server(uvicorn.Config(web, host="127.0.0.1", port=0, log_level="critical", access_log=False, lifespan="off"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    limit = time.monotonic() + 10
    while not server.started:
        if time.monotonic() > limit:
            raise RuntimeError("The game's own API didn't start")
        time.sleep(0.01)
    try:
        yield f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}", web.state.seen
    finally:
        server.should_exit = True
        thread.join(5)


def _lines(file: Path) -> list[dict] | None:
    """The matches in a file with one JSON object per line. None: it isn't there, or it isn't JSON."""
    try:
        rows = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines() if line.strip()]
    except (OSError, ValueError):
        return None
    return rows if all(isinstance(r, dict) for r in rows) else None


def _write_lines(file: Path, rows: list[dict]) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def _ids(rows: list[dict]) -> Counter:
    return Counter(str(r.get("match_id")) for r in rows)


class Try(NamedTuple):
    run: Run
    waits: list[float]         # what the script gave to time.sleep()
    rows: list[dict] | None    # what's in matches.jsonl afterwards
    seen: list[api.Seen]


def _try(name: str, matches: list[dict], before: list[dict] | None = None, mood: Callable | None = None, biggest: int = 100, wrong_key: bool = False) -> Try:
    key = "mf-" + os.urandom(8).hex()
    with _copy("pipelines") as home, _partner(matches, key, mood, biggest) as (url, seen):
        if before is not None:
            _write_lines(home / MATCHES, before)
        diary = home / "waits.txt"
        run = run_python(str(STAGE), str(home / name), cwd=home, seconds=10,
                         more={"PARTNER_URL": url, "PARTNER_KEY": "wrong" if wrong_key else key, "DATASHIFT_DIARY": str(diary)})
        waits = [float(x) for x in diary.read_text(encoding="utf-8").split()] if diary.exists() else []
        return Try(run, waits, _lines(home / MATCHES), list(seen))


def _partner_env(rep: Report) -> bool:
    env = read_env()
    missing = [k for k in ("PARTNER_URL", "PARTNER_KEY") if not env.get(k)]
    return rep.check("`.env` has the address and the key of the partner", not missing,
                     f"Missing: {' and '.join(f'`{k}`' for k in missing)}. The key is in the terminal where MatchFeed is running" if missing else "")


def _no_key_in(rep: Report, name: str) -> None:
    key = read_env().get("PARTNER_KEY", "")
    leaky = len(key) >= 6 and key in _text(name)
    rep.check("There's no key in your code", not leaky, "Take it from `.env`, with `os.environ[\"PARTNER_KEY\"]`" if leaky else "")


def _your_matches(rep: Report, want: list[dict], how: str) -> None:
    mine = _lines(ROOT / MATCHES)
    if mine is None:
        rep.fail(f"`{MATCHES}` has the partner's matches", f"The file isn't there, or it isn't one JSON object per line. {how}")
        return
    have, need = _ids(mine), _ids(want)
    lost, twice = need - have, sum(1 for n in have.values() if n > 1)
    rep.check(f"`{MATCHES}` has the partner's matches", not lost and not twice,
              f"{_n(twice)} matches are in the file more than once" if twice else f"{_n(sum(lost.values()))} of {_n(len(need))} are missing. {how}" if lost
              else f"{_n(len(mine))} matches")


# ---------------------------------------------------------------- 12.2

ENDLESS = 60        # questions, for 257 matches. Six are enough


def matches_fetched(ctx: dict) -> Report:
    rep = Report()
    _partner_env(rep)
    if not find_script(rep, FETCH):
        return rep
    _no_key_in(rep, FETCH)
    patient = re.search(r"\btimeout\s*=\s*\(?\s*\d", _bare(_text(FETCH)))
    rep.check("No question waits forever", bool(patient), "" if patient else "Without `timeout=…`, `requests` waits until the end of the world. Give it 10 seconds")

    others = api.morning(257, seed=random.randrange(10_000))
    count = [0]

    def enough(_request) -> api.No | None:
        count[0] += 1
        return api.No(500, "enough", "That's enough.") if count[0] > ENDLESS else None

    t = _try(FETCH, others, mood=enough, biggest=50)
    label = "In a test with 257 other matches, your script gets them all"
    if len(t.seen) > ENDLESS:
        rep.fail(label, "It asked again and again, and didn't stop. " + (
            "It always asks for the first page. Did you put the cursor into `params`?" if all("cursor" not in s.params for s in t.seen) else
            "On the last page, `next_cursor` is `None`. That's when it should stop"))
        return rep
    if t.run.code or t.run.stopped:
        rep.fail(label, why(t.run, FETCH))
        return rep
    if t.rows is None:
        rep.fail(label, f"It ended, but it didn't write `{MATCHES}` with one JSON object per line")
        return rep
    have, need = _ids(t.rows), _ids(others)
    rep.check(label, have == need and _same(t.rows, others),
              "" if have == need and _same(t.rows, others)
              else "It got only the first page: 50 of 257 matches. What does the answer say in `next_cursor`?" if len(t.rows) == 50
              else f"{_n(sum((need - have).values()))} are missing, and {_n(sum((have - need).values()))} are too many" if have != need
              else "All of them are there, but some values are different. Save each match just as the API sends it")

    t = _try(FETCH, others[:5], wrong_key=True)
    loud = t.run.code != 0 and not t.run.stopped
    rep.check("With a wrong key, it stops with an error", loud,
              "" if loud else why(t.run, FETCH) if t.run.stopped else "The API said 401, but your script went on as if everything was fine. `answer.raise_for_status()` turns a \"no\" into an error")
    _your_matches(rep, api.morning(), f"Start MatchFeed in another terminal, then run `python {FETCH}`")
    return rep


def _same(a: list[dict], b: list[dict]) -> bool:
    def pack(rows: list[dict]) -> list[str]:
        return sorted(json.dumps(r, sort_keys=True) for r in rows)
    return pack(a) == pack(b)


def cancelled() -> int:
    """How many matches are cancelled in the player's own file."""
    rows = _lines(ROOT / MATCHES)
    if not rows:
        raise NotReady(f"The file `{MATCHES}` isn't there yet. First finish your script and run it")
    return sum(1 for r in rows if r.get("status") == "cancelled")


# ---------------------------------------------------------------- 12.3

ASKED = 37      # seconds, in Retry-After. Nobody waits that long by accident


def _bad_day() -> Callable:
    """The second question comes too soon, and then the server has a problem, three times."""
    count = [0]

    def mood(_request) -> api.No | None:
        count[0] += 1
        if count[0] == 2:
            return api.No(429, "too_many_requests", "Slow down, please.", {"Retry-After": str(ASKED)})
        if count[0] in (4, 5, 6):
            return api.No((503, 500, 502)[count[0] - 4], "unavailable", "We have a problem. Please try again later.")
        return None
    return mood


def matches_synced(ctx: dict) -> Report:
    rep = Report()
    if not find_script(rep, SYNC):
        return rep
    _no_key_in(rep, SYNC)
    seed = random.randrange(10_000)
    before = api.morning(420, seed=seed)
    after = api.match_day(before, seed=seed + 1)
    newest = max(m["updated_at"] for m in before)
    changed = sum(m["updated_at"] >= newest for m in after)

    t = _try(SYNC, after, before, _bad_day(), biggest=60)
    label = f"On a bad day (one 429 and three server errors), your script still gets all {changed} changes"
    asked = [s for s in t.seen if s.path == "/v1/matches"]
    if t.run.code or t.run.stopped:
        last = asked[-1].status if asked else None
        rep.fail(label, ("It gave up after the first `429`. " if last == 429 else f"It gave up after a `{last}`. " if last and last >= 500 else "") + why(t.run, SYNC))
        return rep
    whole = t.rows is not None and _same(t.rows, after)
    if not whole:
        have = _ids(t.rows or [])
        old = {json.dumps(m, sort_keys=True) for m in after} - {json.dumps(m, sort_keys=True) for m in t.rows or []}
        detail = (f"`{MATCHES}` is empty, or it isn't one JSON object per line anymore" if not t.rows
                  else f"{_n(sum(1 for n in have.values() if n > 1))} matches are in the file more than once. A new version must replace the old one" if max(have.values()) > 1
                  else f"{_n(len(after) - len(have))} matches are missing. Don't forget the ones that didn't change" if len(have) < len(after)
                  else f"{_n(len(old))} matches still have their old values")
        rep.fail(label, detail)
    else:
        rep.check(label, True)
    if asked:
        since = asked[0].params.get("updated_since")
        exact = since is not None and since.rstrip("Z")[:19] == newest.rstrip("Z")
        rep.check("It asks only for what's new", exact, "" if exact else
                  "Its first question had no `updated_since`, so it downloads everything again" if since is None else
                  f"The newest match in the file changed at `{newest}`, and your script asked for changes since `{since}`")
    long = any(w >= ASKED for w in t.waits)
    rep.check("After a `429`, it waits as long as the server asks", long, "" if long else
              f"The server said `Retry-After: {ASKED}`, and your longest wait was {max(t.waits, default=0):.1f} seconds")

    down = _try(SYNC, after, before, lambda _r: api.No(503, "unavailable", "We have a problem. Please try again later."))
    tries = len(down.seen)
    label = "If the partner stays down, it waits longer and longer, and then gives up"
    if down.run.stopped or tries > 15:
        rep.fail(label, f"It tried {_n(tries)} times" + (" and didn't stop" if down.run.stopped else "") + ". After five or six tries, let the error win")
    elif tries < 3:
        rep.fail(label, "It tried only once" if tries == 1 else f"It tried only {tries} times")
    elif down.run.code == 0:
        rep.fail(label, "It gave up, but without an error. Then nobody hears about it: let the script end with the error")
    else:
        w = [x for x in down.waits if x > 0]
        grows = len(w) >= 2 and max(w) >= 1.8 * w[0]
        rep.check(label, grows, f"{tries} tries, with waits of {', '.join(f'{x:.1f}' for x in w)} seconds" if grows else
                  "It doesn't wait between the tries" if not w else f"Its waits were {', '.join(f'{x:.1f}' for x in w)} seconds. Make each one about twice as long as the last one")
    kept = down.rows is not None and _same(down.rows, before)
    rep.check("Then the old file is still complete", kept, "" if kept else
              "After a failed run, the old matches were gone. Get everything first, and only then replace the file")

    no = _try(SYNC, after, before, wrong_key=True)
    once = len(no.seen) == 1 and no.run.code != 0
    rep.check("After a `401`, it doesn't try again", once, "" if once else
              f"It asked {len(no.seen)} times with the same wrong key. Only `429` and the `5…` errors get better with time" if len(no.seen) > 1 else
              "It ended without an error, and nobody would know that the key is wrong")
    _your_matches(rep, api.match_day(api.morning()), f"Start MatchFeed with `--match-day`, then run `python {SYNC}`")
    return rep


# ---------------------------------------------------------------- the player's Kafka

def _topic(rep: Report, name: str = TOPIC) -> list[stream.Message] | None:
    """All messages of a topic, or None with a line in the report that says what to do."""
    try:
        if not stream.partitions(name):
            rep.fail(f"Your Kafka has a topic `{name}`", "There's no topic with this name yet. Create it with `./kafka-topics.sh`")
            return None
        return stream.read(name)
    except stream.NoKafka as exc:
        rep.fail("Your Kafka answers", str(exc))
        return None


def _bet(value: bytes) -> dict | None:
    """The bet in a message, if the message has everything. A stake like "12,50" is fine: everybody can see what it means."""
    try:
        b = json.loads(value)
        stake = Decimal(str(b["stake"]).replace(",", "."))
        good = isinstance(b["player_id"], int) and all(b.get(k) for k in ("bet_id", "match_id", "pick", "odds", "placed_at"))
        return b | {"stake": stake} if good and stake.is_finite() else None
    except (ValueError, KeyError, TypeError, InvalidOperation):
        return None


def _bets(messages: list[stream.Message]) -> dict[str, dict]:
    found = (_bet(m.value) for m in messages)
    return {b["bet_id"]: b for b in found if b}


def _number(bet_id: str) -> int:
    digits = re.sub(r"\D", "", bet_id)
    return int(digits) if digits else -1


def _from(name: str, bets: dict[str, dict]) -> dict[str, dict]:
    first = app.PARTS[name].first_id
    return {k: b for k, b in bets.items() if first <= _number(k) < first + 100_000}


def _sent(rep: Report, name: str, messages: list[stream.Message]) -> bool:
    have, want = len(_from(name, _bets(messages))), app.PER_MINUTE * app.PARTS[name].minutes
    return rep.check(f"The bets of the part `{name}` are in the topic", have >= want,
                     f"{_n(have)} bets" if have >= want else f"There are {_n(have)} of {_n(want)}. Run `python -m datashift.tools.live_bets {name}` to the end")


# ---------------------------------------------------------------- 12.4

def kafka_filled(ctx: dict) -> Report:
    rep = Report()
    there, inside = bool(_text(COMPOSE)), _included(COMPOSE)
    rep.check(f"`{COMPOSE}` describes your Kafka, and `docker-compose.yml` includes it", there and inside,
              f"There's no file `{COMPOSE}` yet" if not there else "" if inside else f"`docker-compose.yml` needs the line `- {COMPOSE}` below `include:`")
    rep.check("`.env` has the address of your Kafka", bool(read_env().get("KAFKA_URL")),
              "" if read_env().get("KAFKA_URL") else f"Add the line `KAFKA_URL={stream.DEFAULT}`")
    messages = _topic(rep)
    if messages is None:
        return rep
    parts = stream.partitions(TOPIC)
    rep.check("The topic `bets` has 3 partitions", parts == 3, "" if parts == 3 else
              f"It has {parts}. Delete the topic with `./kafka-topics.sh --bootstrap-server kafka:19092 --delete --topic bets`, and create it again")
    _sent(rep, "first-half", messages)
    try:
        read = stream.waiting(FIRST_LOOK, TOPIC) is not None
    except stream.NoKafka as exc:
        rep.fail("Your first consumer has read some bets", str(exc))
        return rep
    rep.check("Your first consumer has read some bets", read, "" if read else
              f"Kafka doesn't know the group `{FIRST_LOOK}` yet. Run `python stream/first_look.py`, and let it end by itself")
    return rep


def _all_messages() -> list[stream.Message]:
    try:
        found = stream.read(TOPIC) if stream.partitions(TOPIC) else []
    except stream.NoKafka as exc:
        raise NotReady(str(exc)) from exc
    if not found:
        raise NotReady("There's nothing in your topic `bets` yet")
    return found


def messages_in_topic() -> int:
    return len(_all_messages())


SOMEBODY = "7"


def partition_of_player() -> int:
    where = Counter(m.partition for m in _all_messages() if m.key == SOMEBODY)
    if not where:
        raise NotReady("There are no bets of this player in your topic yet")
    return where.most_common(1)[0][0]


def repeats() -> int:
    """How many messages have a bet that was in the topic before."""
    ids = Counter(b["bet_id"] for b in (_bet(m.value) for m in _all_messages()) if b)
    return sum(ids.values()) - len(ids)


# ---------------------------------------------------------------- 12.5 and 12.B: a consumer on the stage

class NoStage(Exception):
    """The game can't build its small world here. The text says why."""


class Stage:
    """A Kafka in memory, an empty database, and the player's consumer."""

    def __init__(self, home: Path, script: str):
        self.home, self.script, self.name = home, script, f"datashift_check_{os.getpid()}_{random.randrange(10**6)}"
        self.programs: list[subprocess.Popen] = []
        self.admin = self.db = self.lock = None

    def __enter__(self) -> Stage:
        try:
            import confluent_kafka  # noqa: F401
        except ImportError:
            raise NoStage("The library `confluent-kafka` isn't installed yet. Run: `python -m pip install -r requirements.txt`") from None
        try:
            connect().close()               # with a message that helps, if the database is off
        except DatabaseError as exc:
            raise NoStage(str(exc)) from exc
        import psycopg
        self.p = conn_params()
        try:
            self.admin = psycopg.connect(**self.p, autocommit=True)
            self.admin.execute(f"CREATE DATABASE {self.name}")
            self.db = psycopg.connect(**{**self.p, "dbname": self.name}, autocommit=True)
        except psycopg.Error as exc:
            self.__exit__()
            raise NoStage(f"The game needs a small database of its own for this test, and Postgres said: {str(exc).strip().splitlines()[0]}") from exc
        broker = subprocess.Popen([sys.executable, str(STAGE), "--broker"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self.programs.append(broker)
        self.at = broker.stdout.readline().strip()
        if not self.at:
            self.__exit__()
            raise NoStage("The game's small Kafka didn't start. Try again")
        return self

    def __exit__(self, *_exc) -> None:
        import psycopg
        for p in reversed(self.programs):
            p.kill()
            p.wait(10)
            for pipe in (p.stdin, p.stdout):
                if pipe:
                    try:
                        pipe.close()
                    except OSError:
                        pass
        for c in (self.lock, self.db):
            if c:
                c.close()
        if self.admin:
            try:
                self.admin.execute(f"DROP DATABASE IF EXISTS {self.name} WITH (FORCE)")
            except psycopg.Error:
                pass
            self.admin.close()

    def send(self, topic: str, messages: list[tuple]) -> None:
        """Messages as (key, value) or (key, value, headers)."""
        from confluent_kafka import Producer
        p = Producer({"bootstrap.servers": self.at, "log_level": 0})
        for m in messages:
            p.produce(topic, key=m[0], value=m[1], headers=m[2] if len(m) > 2 else None)
        if p.flush(15):
            raise NoStage("The game's small Kafka is too slow. Is your computer very busy? Try again")

    def start(self, group: str) -> subprocess.Popen:
        env = {**os.environ, **{k: v for k, v in read_env().items() if k.startswith("POSTGRES_")}, "POSTGRES_DB": self.name, "KAFKA_URL": self.at,
               "DATASHIFT_GROUP": group, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1", "PYTHON_COLORS": "0", "NO_COLOR": "1"}
        self.log = self.home / f"{group}.txt"
        with self.log.open("wb") as out:
            p = subprocess.Popen([sys.executable, "-u", str(STAGE), str(self.home / self.script)], cwd=self.home, env=env, stdin=subprocess.DEVNULL,
                                 stdout=out, stderr=subprocess.STDOUT)
        self.programs.append(p)
        return p

    def said(self) -> str:
        return self.log.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")

    def why(self) -> str:
        return why(Run(1, "", self.said(), False), self.script)

    def table(self) -> bool:
        return self.db.execute("SELECT to_regclass('live.bets')").fetchone()[0] is not None

    def count(self) -> int:
        return self.db.execute("SELECT count(*) FROM live.bets").fetchone()[0] if self.table() else 0

    def hold_the_commit(self) -> None:
        """From now on, each COMMIT of new bets has to wait, and until then nothing is saved. That's the gap that the task is about."""
        import psycopg
        self.lock = psycopg.connect(**{**self.p, "dbname": self.name}, autocommit=True)
        self.lock.execute("SELECT pg_advisory_lock(12)")
        self.db.execute("""
            CREATE FUNCTION public.wait_at_the_end() RETURNS trigger LANGUAGE plpgsql AS
            $$ BEGIN PERFORM pg_advisory_xact_lock_shared(12); RETURN NULL; END $$;
            CREATE CONSTRAINT TRIGGER slow AFTER INSERT ON live.bets DEFERRABLE INITIALLY DEFERRED
            FOR EACH ROW EXECUTE FUNCTION public.wait_at_the_end()""")

    def let_it_commit(self) -> None:
        self.lock.close()
        self.lock = None

    def somebody_waits(self) -> bool:
        return bool(self.admin.execute("SELECT count(*) FROM pg_stat_activity WHERE datname = %s AND wait_event_type = 'Lock'", (self.name,)).fetchone()[0])

    def done(self, group: str) -> int:
        """How many messages this group has marked as done."""
        left = stream.waiting(group, TOPIC, self.at)
        return 0 if left is None else sum(high - low for low, high in stream.ends(TOPIC, self.at).values()) - sum(left.values())


def _wait(until: Callable[[], bool], seconds: float, program: subprocess.Popen | None = None) -> bool:
    limit = time.monotonic() + seconds
    while time.monotonic() < limit:
        if until():
            return True
        if program and program.poll() is not None:
            return until()
        time.sleep(0.05)
    return False


def _table_is(stage: Stage, want: dict[str, dict]) -> str:
    """What's wrong with live.bets in the game's own database. Empty: it's perfect."""
    rows = stage.db.execute("SELECT bet_id, player_id, stake FROM live.bets").fetchall()
    have = Counter(r[0] for r in rows)
    if any(n > 1 for n in have.values()):
        return f"{_n(sum(1 for n in have.values() if n > 1))} bets are in the table more than once"
    if len(want.keys() - have.keys()):
        return f"{_n(len(want.keys() - have.keys()))} of {_n(len(want))} bets are missing"
    if have.keys() - want.keys():
        return f"{_n(len(have.keys() - want.keys()))} bets are in the table that shouldn't be there"
    wrong = [r for r in rows if r[1] != want[r[0]]["player_id"] or Decimal(str(r[2])) != want[r[0]]["stake"]]
    if wrong:
        r = wrong[0]
        return f"{_n(len(wrong))} bets have a wrong value. For example, the stake of `{r[0]}` is {want[r[0]]['stake']}, and your table says {r[2]}"
    return ""


def bets_saved(ctx: dict) -> Report:
    rep = Report()
    if not find_script(rep, SAVE):
        return rep
    try:
        with _copy("stream") as home, Stage(home, SAVE) as stage:
            _crash_test(rep, stage)
    except (NoStage, stream.NoKafka) as exc:
        rep.fail("The game can try your consumer", str(exc))
        return rep
    if rep.passed:
        _your_table(rep, ("first-half", "second-half"))
    return rep


def _crash_test(rep: Report, stage: Stage) -> None:
    part = list(dict.fromkeys((m.key, m.value) for m in app.messages("second-half")[:1200]))
    todo = part + part[:100]                                    # the last ones are there for the second time
    want = {b["bet_id"]: b for b in (_bet(value) for _key, value in todo)}
    stage.send(TOPIC, todo)

    label = "In the game's test, your consumer starts and makes the table `live.bets`"
    one = stage.start("test-1")
    if not _wait(stage.table, 15, one):
        rep.fail(label, stage.why() if one.poll() is not None else "After 15 seconds, there was no table `live.bets`")
        return
    rep.check(label, True)
    stage.hold_the_commit()
    label = "It tells Kafka \"done\" only after the bets are in the database"
    if not _wait(stage.somebody_waits, 15, one):
        label = "It reads the bets and saves them"
        done = stage.done("test-1")
        rep.fail(label, stage.why() if one.poll() is not None else
                 f"It marked {_n(done)} messages as done, but it never saved them. Is there a `db.commit()`?" if done else
                 "It read nothing. A new group starts at the end of the topic, if you don't say `\"auto.offset.reset\": \"earliest\"`")
        return
    time.sleep(0.8)
    early = stage.done("test-1")
    one.kill()                                                  # the crash. The first bets are saved a moment later, but Kafka doesn't know it
    one.wait(10)
    stage.let_it_commit()
    if not rep.check(label, not early, "" if not early else
                     f"The database was slow, and nothing was saved yet. But {_n(early)} messages were marked as done already. After a crash, they'd be lost. " + (
                         "Switch off the automatic commit: `\"enable.auto.commit\": False`" if not re.search(r"enable\.auto\.commit[\"']\s*:\s*False", _bare(_text(SAVE)))
                         else "First `db.commit()`, then `consumer.commit(…)`")):
        return

    label = "Killed in the middle and started again, it has every bet exactly once"
    two = stage.start("test-2")                                 # nothing was marked as done, so a new group is at the same place
    everything = _wait(lambda: stage.count() >= len(want) and stage.done("test-2") >= len(todo), 20, two)
    if two.poll() is not None:
        rep.fail(label, "It stopped by itself. " + stage.why())
        return
    wrong = _table_is(stage, want)
    if rep.check(label, not wrong, wrong or f"{_n(len(want))} bets from {_n(len(todo))} messages"):
        rep.check("At the end, all messages are marked as done", everything, "" if everything else
                  "It saves the bets, but Kafka never hears about it. After the next start, it would read everything again. Is there a `consumer.commit(asynchronous=False)`?")


def _your_table(rep: Report, parts: tuple[str, ...]) -> list[stream.Message] | None:
    """The player's own topic and the player's own table: does everything arrive?"""
    messages = _topic(rep)
    if messages is None:
        return None
    if not all([_sent(rep, name, messages) for name in parts]):
        return None
    want = _bets(messages)
    try:
        conn = connect()
    except DatabaseError as exc:
        rep.fail("Your table `live.bets` has the bets", str(exc))
        return None
    try:
        there = conn.execute("SELECT to_regclass('live.bets')").fetchone()[0]
        have = dict(conn.execute("SELECT bet_id, stake FROM live.bets").fetchall()) if there else {}
    finally:
        conn.close()
    start = f"Start `python {SAVE}`, and let it run until no new lines come"
    lost = want.keys() - have.keys()
    wrong = [k for k in want.keys() & have.keys() if Decimal(str(have[k])) != want[k]["stake"]]
    ok = rep.check("Your table `live.bets` has every bet from your topic", not lost and not wrong,
                   start if not have else f"{_n(len(lost))} of {_n(len(want))} are missing. {start}" if lost
                   else f"{_n(len(wrong))} bets have a wrong stake" if wrong else f"{_n(len(want))} bets, from {_n(len(messages))} messages")
    left = stream.waiting(TO_POSTGRES, TOPIC)
    lag = None if left is None else sum(left.values())
    rep.check("Your consumer has no lag", lag == 0, f"Kafka doesn't know a group `{TO_POSTGRES}`" if lag is None else
              f"{_n(lag)} messages are waiting. {start}" if lag else "0 messages are waiting")
    return messages if ok else None


# ---------------------------------------------------------------- 12.6

def _window(b: dict) -> dt.datetime:
    t = dt.datetime.fromisoformat(b["placed_at"]).replace(tzinfo=None, second=0, microsecond=0)
    return t.replace(minute=t.minute // 5 * 5)


def _windows() -> dict[dt.datetime, list[tuple[int, Decimal]]]:
    """The player's table marts/live_windows: for each window, its rows (there should be one)."""
    from .sqlgrade import duck
    s3 = lake.client()
    keys = [k for k in lake.listing(s3, f"marts/{WINDOWS}/") if k.endswith(".parquet")]
    out: dict[dt.datetime, list[tuple[int, Decimal]]] = {}
    if not keys:
        return out
    with tempfile.TemporaryDirectory(prefix="datashift-lake-", ignore_cleanup_errors=True) as tmp:
        lake.download(s3, keys, Path(tmp))
        con = duck()
        try:
            con.execute("SET TimeZone = 'UTC'")
            for start, bets, staked in con.execute(f"""SELECT window_start::TIMESTAMPTZ::TIMESTAMP, bets, staked
                                                       FROM read_parquet('{Path(tmp).as_posix()}/marts/{WINDOWS}/**/*.parquet')""").fetchall():
                out.setdefault(start, []).append((int(bets), Decimal(str(staked or 0))))
        finally:
            con.close()
    return out


def _very_late(k: str) -> bool:
    return 0 <= _number(k) - app.PARTS["extra-time"].first_id - 90_000 < 10_000


OVER = f"Start over: on the website of your lake, delete the folders `marts/{WINDOWS}/` **and** `checkpoints/{WINDOWS}/`. Then run the job again"


def windows_counted(ctx: dict) -> Report:
    import duckdb
    rep = Report()
    messages = _topic(rep)
    if messages is None or not all([_sent(rep, name, messages) for name in ("first-half", "second-half", "extra-time")]):
        return rep
    opened = _open_lake(rep)
    if opened is None:
        return rep
    there = opened[1]
    run = "Run it: `docker compose run --rm spark live_windows.py`"
    try:
        have = _windows()
    except duckdb.Error as exc:
        rep.fail(f"`marts/{WINDOWS}/` has the columns `window_start`, `bets` and `staked`", str(exc).splitlines()[0])
        return rep
    if not rep.check(f"Your job has written `marts/{WINDOWS}/`", bool(have), f"{len(have)} windows" if have else run):
        return rep
    note = any(k.startswith(f"checkpoints/{WINDOWS}/") for k in there)
    rep.check("It has a checkpoint in the lake", note, "" if note else f"There's nothing at `checkpoints/{WINDOWS}/`. What did you give to `checkpointLocation`?")
    twice = [w for w, rows in have.items() if len(rows) > 1]
    if not rep.check("Each window is there once", not twice, f"{len(twice)} windows are there more than once: the job has forgotten what it did before. {OVER}" if twice else ""):
        return rep

    bets = _bets(messages)
    normal: dict[dt.datetime, list[dict]] = {}
    for k, b in bets.items():
        if not _very_late(k):
            normal.setdefault(_window(b), []).append(b)
    saturday = [w for w in sorted(normal) if w < dt.datetime(2027, 3, 13, 21, 0)]
    # A window may be closed when it ended ten minutes before the newest bet in the topic. The incident's bets close Saturday's last ones
    watermark = max(dt.datetime.fromisoformat(b["placed_at"]).replace(tzinfo=None) for b in bets.values()) - dt.timedelta(minutes=10)
    open_ones = [w for w in have if w + dt.timedelta(minutes=5) > watermark]
    missing = [w for w in saturday if w not in have]
    rep.check("All windows from 19:00 to 21:00 are closed", not missing,
              f"The last one starts at {max(have):%H:%M}. The bets of the extra time came later: run the job again" if missing and not [w for w in missing if w < max(have)]
              else f"There's no window that starts at {missing[0]:%H:%M}" if missing else "")
    late = "" if not open_ones else f"The window from {min(open_ones):%H:%M} is closed already. Some phones are ten minutes late: is your watermark long enough?"
    rep.check("It waits ten minutes for late phones", not open_ones, late)

    def wrong(w: dt.datetime) -> bool:
        return have[w][0] != (len(normal[w]), sum(b["stake"] for b in normal[w]))
    off = [w for w in saturday if w in have and wrong(w)]
    detail = ""
    if off:
        w = off[0]
        raw = [b for b in (_bet(m.value) for m in messages) if b and _window(b) == w]
        got, right = have[w][0], len(normal[w])
        detail = f"The window from {w:%H:%M} has {right} bets, and your table says {got[0]}. " + (
            "You count some bets twice: `dropDuplicatesWithinWatermark` must come before `groupBy`. " if right < got[0] <= len(raw)
            else "The number of bets is right, but the money isn't. " if got[0] == right
            else "Late bets are missing. Is the watermark ten minutes long? " if got[0] < right else "") + OVER
    rep.check("The numbers of each window are right", not off, detail or f"{len(saturday)} windows, without the bets that came more than ten minutes late")
    return rep


def too_late() -> int:
    """How many bets of the window 19:20 are in the topic, but not in the player's table in the lake."""
    late = dt.datetime(2027, 3, 13, 19, 20)
    truth = sum(1 for b in _bets(_all_messages()).values() if _window(b) == late)
    try:
        have = _windows()
    except Exception as exc:  # noqa: BLE001 - every problem gets a sentence that helps
        raise NotReady(str(exc) if isinstance(exc, lake.NoLake) else lake.why(exc)) from exc
    if late not in have:
        raise NotReady("Your table in the lake doesn't have the window from 19:20 yet")
    return truth - have[late][0][0]


# ---------------------------------------------------------------- 12.B

def _sunday() -> tuple[list[tuple], dict[str, dict], list[tuple]]:
    """A smaller Sunday for the stage: (messages, the bets that should arrive, the messages that nobody can save)."""
    good, commas, broken = [], [], []
    for m in app.messages("new-app"):
        b = _bet(m.value)
        (broken if b is None else commas if b"," in m.value.split(b'"stake": ')[1].split(b', "')[0] else good).append(m)
    chosen = sorted(good[:500] + commas[:40] + broken, key=lambda m: m.minute)
    return ([(m.key, m.value) for m in chosen], {b["bet_id"]: b for b in (_bet(m.value) for m in chosen) if b}, [(m.key, m.value) for m in broken])


def keeps_going(ctx: dict) -> Report:
    rep = Report()
    if not find_script(rep, SAVE):
        return rep
    try:
        with _copy("stream") as home, Stage(home, SAVE) as stage:
            _poison_test(rep, stage)
    except (NoStage, stream.NoKafka) as exc:
        rep.fail("The game can try your consumer", str(exc))
        return rep
    if not rep.passed:
        return rep
    messages = _your_table(rep, ("new-app",))
    if messages is None:
        return rep
    dead = _topic(rep, DEAD)
    if dead is not None:
        _all_dead(rep, f"Your topic `{DEAD}` has every broken message", [m.value for m in messages if _bet(m.value) is None], dead)
    return rep


def _all_dead(rep: Report, label: str, broken: list[bytes], dead: list[stream.Message]) -> bool:
    want, have = set(broken), {m.value for m in dead}
    lost, healthy = want - have, [m for m in dead if _bet(m.value) is not None]
    changed = have - want
    return rep.check(label, not lost and not healthy,
                     f"{len(healthy)} of the messages there are fine, and should be in the table. For example: `{healthy[0].value.decode('utf-8', 'replace')[:90]}…`" if healthy
                     else f"{len(lost)} of {len(want)} aren't there" + (". Send `message.value()` as it is, without a change" if changed else "") if lost
                     else f"{len(want)} messages")


def _poison_test(rep: Report, stage: Stage) -> None:
    todo, want, broken = _sunday()
    stage.send(TOPIC, todo)
    label = "In a test with broken messages, your consumer keeps going"
    p = stage.start("test-1")
    everything = _wait(lambda: stage.done("test-1") >= len(todo), 20, p)
    if p.poll() is not None:
        rep.fail(label, stage.why())
        return
    if not rep.check(label, everything, "" if everything else f"After 20 seconds, it had marked {_n(stage.done('test-1'))} of {_n(len(todo))} messages as done"):
        return
    wrong = _table_is(stage, want)
    rep.check("Every good bet is saved, and `\"12,50\"` becomes 12.50", not wrong, wrong or f"{_n(len(want))} bets")
    dead = stream.read(DEAD, stage.at) if stream.partitions(DEAD, stage.at) else []
    if not _all_dead(rep, f"The {len(broken)} broken messages of the test are in `{DEAD}`", [v for _k, v in broken], dead):
        return
    keys = {v: k for k, v in broken}
    kept = all(m.key == keys.get(m.value) for m in dead)
    rep.check("They still have their key", kept, "" if kept else "The key is lost. Give it to `produce`, too: `key=message.key()`. You'll need it soon")
    stage.send(TOPIC, broken[:3])
    moves = _wait(lambda: stage.done("test-1") >= len(todo) + 3, 8, p)
    rep.check("If a group has only broken messages, the bookmark moves, too", moves, "" if moves else
              stage.why() if p.poll() is not None else "It doesn't, so the same messages come again after each restart. `continue` is only right if there were no messages at all")
    noted = all(m.headers for m in dead)
    rep.check("A header says what was wrong", noted, "" if noted else "Add `headers={\"error\": …}`. In three weeks, nobody will remember what the problem was")
    safe = re.search(r"\.flush\(", _bare(_text(SAVE)))
    rep.check("They're really sent before you say \"done\"", bool(safe), "" if safe else
              "`produce` only puts a message into a box in the memory. Call `flush()` on your producer before `consumer.commit(…)`")


def _repairable(value: bytes, key: str | None) -> dict | None:
    """The bet, if only the player is missing, and the key still knows who it was."""
    try:
        b = json.loads(value)
    except ValueError:
        return None
    if not isinstance(b, dict) or b.get("player_id") is not None or not key or not key.isdigit():
        return None
    return _bet(json.dumps(b | {"player_id": int(key)}).encode())


def dead_repaired(ctx: dict) -> Report:
    rep = Report()
    if not find_script(rep, REPAIR):
        return rep
    _todo, _want, broken = _sunday()
    want = {b["bet_id"]: b for b in (_repairable(v, k) for k, v in broken) if b}
    try:
        with _copy("stream") as home, Stage(home, REPAIR) as stage:
            stage.send(DEAD, [(k, v, {"error": b"test"}) for k, v in broken])
            p = stage.start("test-1")
            label = "In a test, your script reads the dead letters and comes to an end"
            try:
                p.wait(30)
            except subprocess.TimeoutExpired:
                rep.fail(label, "After 30 seconds, it was still running. If `consume` gives you nothing for five seconds, you've seen everything: leave the loop")
                return rep
            if not rep.check(label, p.returncode == 0, "" if p.returncode == 0 else stage.why()):
                return rep
            back = stream.read(TOPIC, stage.at) if stream.partitions(TOPIC, stage.at) else []
    except (NoStage, stream.NoKafka) as exc:
        rep.fail("The game can try your script", str(exc))
        return rep
    good = _bets(back)
    bad = [m for m in back if _bet(m.value) is None]
    rep.check("It sends no broken message back", not bad, f"{len(bad)} messages in `{TOPIC}` are still broken. They'd come back as dead letters, again and again. "
              f"For example: `{bad[0].value.decode('utf-8', 'replace')[:90]}…`" if bad else "")
    wrong = [k for k in good if k in want and good[k]["player_id"] != want[k]["player_id"]]
    lost = want.keys() - good.keys()
    rep.check(f"It repairs the {len(want)} bets where only the player is missing", not lost and not wrong,
              f"{len(lost)} of them didn't come back to `{TOPIC}`" if lost else f"{len(wrong)} have the wrong player. The key of the message is the number of the player" if wrong else "")
    keyed = all(m.key == str(good[b["bet_id"]]["player_id"]) for m in back if (b := _bet(m.value)))
    if good:
        rep.check("They have their key again", keyed, "" if keyed else "Without the key, the bets of one player land in different partitions, and their order is lost")
    if not rep.passed:
        return rep

    messages, dead = _topic(rep), _topic(rep, DEAD)
    if messages is None or dead is None:
        return rep
    mine = {b["bet_id"] for b in (_repairable(m.value, m.key) for m in dead) if b}
    try:
        conn = connect()
        have = {r[0] for r in conn.execute("SELECT bet_id FROM live.bets WHERE bet_id = ANY(%s)", (list(mine),)).fetchall()}
        conn.close()
    except DatabaseError as exc:
        rep.fail("The repaired bets are in your table", str(exc))
        return rep
    rep.check("The repaired bets are in your table `live.bets`", mine <= have and bool(mine),
              f"{len(mine)} bets" if mine and mine <= have else f"{len(mine - have)} of {len(mine)} are missing. Run `python {REPAIR}`, and then `python {SAVE}`")
    left = stream.waiting(TO_POSTGRES, TOPIC)
    lag = sum(left.values()) if left else 0
    rep.check("Your consumer has no lag", not lag, f"{_n(lag)} messages are waiting. Start `python {SAVE}`" if lag else "0 messages are waiting")
    return rep
