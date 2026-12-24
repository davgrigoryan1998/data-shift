"""Level 11 checks: cloud storage, access rights and Spark.

The player's lake runs in Docker (cloud/compose.yml). The game only lists and downloads there. To see if a door is closed, it asks for
things that change nothing, even if the lake says yes: "write this file, but only if it isn't there yet", for a file that is there.

What Spark did is in its own diary, the event log in cloud/logs. So the game can see if one worker had to do everything.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import tempfile
from pathlib import Path
from typing import NamedTuple

from .. import lake
from ..paths import ROOT
from ..tools import app_events as app
from .base import NotReady, Report, read_env
from .python_task import _code, run_python, why
from .sqlgrade import duck

COMPOSE = "cloud/compose.yml"
LOGS = ROOT / "cloud" / "logs"
FULL_LOAD = 29                      # 28 days and the players
VALENTINE = "2027-02-14"
SLOTS = app.LIVE_DAYS * 96          # the live collector writes a file every 15 minutes
MAKE = "`python -m datashift.tools.app_events`"
SECONDS = 60


# ---------------------------------------------------------------- small helpers

def _text(path: str) -> str:
    try:
        return (ROOT / path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return ""


def _bare(code: str) -> str:
    """Python code without its comments."""
    return re.sub(r"(?m)#.*$", "", code)


def _included(name: str) -> bool:
    """docker-compose.yml has this file below `include:`."""
    main = _text("docker-compose.yml").replace("\r\n", "\n") + "\n"
    return bool(re.search(r"(?m)^include:\s*\n(?:\s*#.*\n)*(?:\s*-.*\n)*?\s*-\s*(?:path:\s*)?[\"']?(?:\./)?" + re.escape(name).removesuffix(r"\.yml") + r"\.ya?ml", main))


def _n(x) -> str:
    return f"{x:,}"


def _open_lake(rep: Report, who: str = "admin"):
    """(client, everything in the bucket), or None with a line in the report that says what to do."""
    try:
        s3 = lake.client(who)
        return s3, lake.listing(s3)
    except Exception as exc:  # noqa: BLE001 - every problem gets a sentence that helps
        rep.fail("Your lake answers", str(exc) if isinstance(exc, lake.NoLake) else lake.why(exc, who))
        return None


def _no_keys_in_files(rep: Report) -> None:
    env = read_env()
    secrets = [env[k] for k in ("LAKE_SECRET", "LAKE_READER_SECRET") if len(env.get(k, "")) >= 4]
    files = [ROOT / "docker-compose.yml", *(ROOT / "pipelines").glob("*.py"), *(ROOT / "cloud").glob("*.*"), *(ROOT / "cloud" / "jobs").glob("*.py")]
    leaky = [f.relative_to(ROOT).as_posix() for f in files if f.is_file() and any(s in f.read_text(encoding="utf-8", errors="replace") for s in secrets)]
    rep.check("There are no passwords in your code", not leaky,
              f"The password of your lake is in {', '.join(f'`{f}`' for f in leaky)}. Take it from `.env`" if leaky else "They're only in `.env`")


def _local_events(con) -> None:
    """The events on the player's computer, as the view `events`. They're the truth that the lake is compared with."""
    files = list((app.HOME / "events").glob("*/*.parquet"))
    if len(files) < 28:
        raise NotReady(f"The events aren't on your computer. Make them again: {MAKE}")
    con.execute(f"CREATE VIEW events AS SELECT * FROM read_parquet('{(app.HOME / 'events').as_posix()}/*/*.parquet', hive_partitioning = true)")


def _table(s3, rep: Report, there: dict[str, int], name: str, job: str, folder: Path, con) -> set[str] | None:
    """Download marts/<name>/ and make it the view `result`. Returns its columns."""
    keys = [k for k in there if k.startswith(f"marts/{name}/") and k.endswith(".parquet")]
    if not rep.check(f"The table `marts/{name}/` is in your lake", bool(keys),
                     f"{len(keys)} file{'s' if len(keys) > 1 else ''}" if keys else f"Run your job: `docker compose run --rm spark {job}`"):
        return None
    lake.download(s3, keys, folder)
    con.execute(f"CREATE VIEW result AS SELECT * FROM read_parquet('{(folder / 'marts' / name).as_posix()}/**/*.parquet', union_by_name = true)")
    return {r[0].lower() for r in con.execute("DESCRIBE result").fetchall()}


def _columns(rep: Report, have: set[str], want: list[str]) -> bool:
    missing = [c for c in want if c not in have]
    return rep.check(f"It has the columns {', '.join(f'`{c}`' for c in want)}", not missing,
                     f"Missing: {', '.join(f'`{c}`' for c in missing)}" if missing else "")


# ---------------------------------------------------------------- Spark's diary

class Work(NamedTuple):
    """The biggest shuffle of one run: how many records it had, and how many of them the busiest task got."""
    records: int
    biggest: int
    normal: int
    tasks: int


def last_run(name: str) -> Work | None:
    """The newest finished run of the job with this name."""
    if not LOGS.is_dir():
        return None
    for file in sorted((f for f in LOGS.iterdir() if f.is_file() and f.suffix != ".inprogress"), key=lambda f: f.stat().st_mtime, reverse=True):
        stages: dict[int, list[int]] = {}
        title = done = None
        try:
            with file.open(encoding="utf-8") as lines:
                for line in lines:
                    if '"SparkListenerApplicationStart"' in line:
                        title = json.loads(line).get("App Name")
                        if title != name:
                            break
                    elif '"SparkListenerApplicationEnd"' in line:
                        done = True
                    elif '"SparkListenerTaskEnd"' in line:
                        e = json.loads(line)
                        read = (e.get("Task Metrics") or {}).get("Shuffle Read Metrics", {}).get("Total Records Read", 0)
                        stages.setdefault(e["Stage ID"], []).append(read)
        except (OSError, ValueError, KeyError):
            continue
        if title == name and done:
            tasks = max(stages.values(), key=sum, default=[])
            return Work(sum(tasks), max(tasks, default=0), sorted(tasks)[len(tasks) // 2] if tasks else 0, len(tasks))
    return None


# ---------------------------------------------------------------- 11.2

def lake_filled(ctx: dict) -> Report:
    rep = Report()
    included = _included(COMPOSE)
    rep.check(f"`{COMPOSE}` describes your lake, and `docker-compose.yml` includes it", bool(_text(COMPOSE)) and included,
              f"There's no file `{COMPOSE}` yet" if not _text(COMPOSE) else "" if included else "`docker-compose.yml` needs the two lines with `include:` at the top")
    secret = read_env().get("LAKE_SECRET", "")
    if secret and (len(secret) < 8 or secret.lower() in ("rustfsadmin", "password", "12345678")):
        rep.fail("Your root keys are safe", "`LAKE_SECRET` is too easy to guess. Use at least 8 letters and numbers of your own")
    found = _open_lake(rep)
    if not found:
        return rep
    _, there = found
    rep.check("Your lake answers, and has the bucket", True, f"`{lake.bucket()}`")
    local = {f.relative_to(app.HOME).as_posix(): f.stat().st_size for f in app.HOME.rglob("*.parquet")}
    if not rep.check("The events are on your computer", len(local) >= FULL_LOAD, "" if len(local) >= FULL_LOAD else f"Run: {MAKE}"):
        return rep
    missing = [k for k in local if k not in there]
    other = [k for k in local if k in there and there[k] != local[k]]
    odd = next((k for k in there if missing and k.endswith(missing[0])), None)
    detail = f"{len(local)} files"
    if odd:
        detail = f"Your keys look like `{odd}`. They should be `{missing[0]}`: the part after `data/app/`, with `/` between the names"
    elif missing:
        detail = f"{len(missing)} of {len(local)} files are missing, for example `{missing[0]}`. Run `python pipelines/upload_app.py`"
    elif other:
        detail = f"`{other[0]}` has another size in the lake than on your computer. Run your script again: it should send this file"
    rep.check("Every file is in the lake, with the same key and the same size", not missing and not other, detail)
    code = _bare(_text("pipelines/upload_app.py"))
    if rep.check("Script at `pipelines/upload_app.py`", bool(code.strip()), "" if code.strip() else "Create the script there"):
        skips = bool(re.search(r"\bcontinue\b|\bif\b", code)) and bool(re.search(r"st_size|getsize|etag|checksum|md5|sha256", code, re.I))
        rep.check("It skips files that are in the lake already", skips,
                  "The second run sends 0 files" if skips else "It doesn't compare the size yet: `there.get(key)` and `file.stat().st_size`")
    _no_keys_in_files(rep)
    return rep


# ---------------------------------------------------------------- 11.3

def _code_of(action) -> str:
    """What the lake says to this request: "OK", or the short name of the error."""
    from botocore.exceptions import ClientError
    try:
        action()
        return "OK"
    except ClientError as exc:
        return exc.response.get("Error", {}).get("Code") or str(exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode"))


def _doors(rep: Report, there: dict[str, int], opened: tuple[str, ...]) -> bool:
    """Try Priya's key on the doors that should be open, and on the ones that should be closed."""
    env = read_env()
    if env.get("LAKE_READER_KEY") and env.get("LAKE_READER_KEY") == env.get("LAKE_KEY"):
        return rep.fail("Priya has her own key", "`LAKE_READER_KEY` is the root user. Make a new user for her")
    try:
        her = lake.client("reader")
        one = {place: next((k for k in there if k.startswith(place) and k.endswith(".parquet")), None) for place in opened}
        for place in opened:
            listed = _code_of(lambda place=place: her.list_objects_v2(Bucket=lake.bucket(), Prefix=place, MaxKeys=1))
            if listed in ("InvalidAccessKeyId", "SignatureDoesNotMatch"):
                her.list_objects_v2(Bucket=lake.bucket(), Prefix=place, MaxKeys=1)      # the same error again, for the sentence that explains it
            read = _code_of(lambda place=place: her.get_object(Bucket=lake.bucket(), Key=one[place] or place + "x", Range="bytes=0-3"))
            detail = ("" if listed == read == "OK" else
                      f"She can't see the names there. `s3:ListBucket` is for the bucket itself, with `{place}*` in the condition" if listed != "OK" else
                      f"She sees the names, but can't open a file. `s3:GetObject` is for the objects: `…/{place}*`")
            rep.check(f"Priya can list and read `{place}`", listed == read == "OK", detail)
        bucket, players = lake.bucket(), "players/players.parquet"
        seen = _code_of(lambda: her.list_objects_v2(Bucket=bucket, Prefix="players/", MaxKeys=1)) == "OK"
        opens = _code_of(lambda: her.get_object(Bucket=bucket, Key=players, Range="bytes=0-3")) == "OK"
        rep.check("The players' personal data is closed", not seen and not opens,
                  "She can open the file with the players. Look at the first `Resource` in your policy" if opens else
                  "She can't open the file, but she can see its name. The `Condition` of the second part is missing or too wide" if seen else "Access Denied")
        # If this key may write, the lake says that the file exists already. If not, it says "Access Denied". Nothing is written in both cases.
        targets = [k for k in (*one.values(), players) if k]
        writes = [k for k in targets if _code_of(lambda k=k: her.put_object(Bucket=bucket, Key=k, Body=b"", IfNoneMatch="*")) != "AccessDenied"]
        deletes = not writes and any(_code_of(lambda p=p: her.delete_object(Bucket=bucket, Key=f"{p}__no_such_file__")) != "AccessDenied" for p in opened)
        return rep.check("She can't write or delete anything", not writes and not deletes,
                         f"She could replace `{writes[0]}`. Which actions does your policy allow?" if writes else
                         "She could delete files. Which actions does your policy allow?" if deletes else "Access Denied")
    except Exception as exc:  # noqa: BLE001
        return rep.fail("Priya's key works", str(exc) if isinstance(exc, lake.NoLake) else lake.why(exc, "reader"))


def reader_key(ctx: dict) -> Report:
    rep = Report()
    found = _open_lake(rep)
    if found:
        _doors(rep, found[1], ("events/",))
        _no_keys_in_files(rep)
    return rep


# ---------------------------------------------------------------- 11.4

def valentine_bets() -> int:
    con = duck()
    try:
        _local_events(con)
        return con.execute(f"SELECT count(*) FROM events WHERE event_type = 'bet' AND day = '{VALENTINE}'").fetchone()[0]
    finally:
        con.close()


def _uses_reader(rep: Report, name: str) -> str:
    """The code of a script that should only have Priya's keys. Empty if it isn't there."""
    code = _bare(_text(f"pipelines/{name}"))
    if rep.check(f"Script at `pipelines/{name}`", bool(code.strip()), "" if code.strip() else "Create the script there"):
        root = re.search(r"\bLAKE_(KEY|SECRET)\b", code)
        rep.check("It uses Priya's keys", "LAKE_READER_KEY" in code and not root,
                  f"It uses `{root.group()}`, the root key. Reading needs less: take `LAKE_READER_KEY` and `LAKE_READER_SECRET`" if root else
                  "" if "LAKE_READER_KEY" in code else "`LAKE_READER_KEY` isn't in the script")
    return code


def _megabytes(text: str) -> float | None:
    m = re.search(r"([\d.]+)\s*(bytes|[KMGT]i?B)", text)
    return float(m.group(1)) * {"b": 1e-6, "K": 1024e-6, "M": 1.048576, "G": 1073.74, "T": 1.1e6}[m.group(2)[0]] if m else None


def cheap_question(ctx: dict) -> Report:
    rep = Report()
    code = _uses_reader(rep, "ask_the_lake.py")
    if not code.strip():
        return rep
    if "YOUR QUERY" in code:
        rep.fail("Your third question is there", "It still says `YOUR QUERY`. Write query 3: like number 2, but for one day")
        return rep
    r = run_python("pipelines/ask_the_lake.py", seconds=SECONDS)
    if not rep.check("The script runs", r.code == 0, "" if r.code == 0 else why(r, "pipelines/ask_the_lake.py")):
        return rep
    third = r.out.split("\n3.")[-1] if "\n3." in r.out else ""
    if not rep.check("It prints the three questions", bool(third), "" if third else "The game looks for the lines that start with `1.`, `2.` and `3.`"):
        return rep
    try:
        want = valentine_bets()
    except NotReady as exc:
        rep.fail("The events are on your computer", str(exc))
        return rep
    got = [int(x) for x in re.findall(r"(?<![\d.])\d+(?![\d.])", third.split("read:")[0])]
    answered = want in got
    rep.check("Question 3 gives the bets of 14 February 2027", answered,
              "" if answered else f"Your answer is {_code(third.split('read:')[0].split('answer:')[-1].strip())}. Filter the day **and** `event_type = 'bet'`, and count the rows first")
    read = _megabytes(third.split("read:")[-1]) if "read:" in third else None
    rep.check("It reads almost nothing", read is not None and read < 2,
              "The line with `read:` is missing" if read is None else f"{read:.1f} MB" + ("" if read < 2 else ". Filter on the column `day`, so DuckDB opens only one file"))
    _no_keys_in_files(rep)
    return rep


# ---------------------------------------------------------------- 11.5

def first_job(ctx: dict) -> Report:
    rep = Report()
    found = _open_lake(rep)
    if not found:
        return rep
    s3, there = found
    con = duck()
    try:
        with tempfile.TemporaryDirectory(prefix="datashift-lake-", ignore_cleanup_errors=True) as tmp:
            have = _table(s3, rep, there, "daily_activity", "daily_activity.py", Path(tmp), con)
            if have is None or not _columns(rep, have, ["day", "events", "bets", "staked", "players"]):
                return rep
            _local_events(con)
            con.execute("""CREATE TEMP TABLE truth AS SELECT CAST(day AS VARCHAR) AS day, count(*) AS events, count(*) FILTER (event_type = 'bet') AS bets,
                sum(amount) FILTER (event_type = 'bet') AS staked, count(DISTINCT player_id) FILTER (player_id > 0) AS players,
                sum(amount) AS all_money, count(*) FILTER (player_id > 0) AS lines FROM events GROUP BY 1""")
            con.execute("CREATE TEMP TABLE mine AS SELECT strftime(CAST(day AS DATE), '%Y-%m-%d') AS day, events, bets, CAST(staked AS DOUBLE) AS staked, players FROM result")
            rows, days = con.execute("SELECT count(*), count(DISTINCT day) FROM mine").fetchone()
            if not rep.check("There's one row for each day of February", rows == days == 28, f"{rows} rows for {days} days"):
                return rep
            for column, label in (("events", "`events` is right"), ("bets", "`bets` is right"), ("staked", "`staked` is the money of the bets"),
                                  ("players", "`players` counts different players")):
                bad = con.execute(f"""SELECT m.day, m.{column}, t.{column}, t.all_money, t.lines, t.players FROM mine m JOIN truth t USING (day)
                                      WHERE m.{column} IS NULL OR abs(m.{column} - t.{column}) > 0.01 ORDER BY 1 LIMIT 1""").fetchone()
                detail = ""
                if bad:
                    day, got, want, money, lines, players = bad
                    detail = f"On {day} you have {_n(round(got, 2)) if got is not None else 'nothing'}, and right is {_n(round(want, 2))}. "
                    if column == "staked" and got is not None and abs(got - float(money)) < 0.01:
                        detail += "The deposits are in there, too"
                    elif column == "players" and got == players + 1:
                        detail += "That's exactly one too many: the visitors with `player_id` 0"
                    elif column == "players" and got == lines:
                        detail += "You count every event of a player, and not every player once"
                rep.check(label, not bad, detail)
    except NotReady as exc:
        rep.fail("The events are on your computer", str(exc))
    except Exception as exc:  # noqa: BLE001 - for example a column with a strange type
        rep.fail("The table can be read", f"{type(exc).__name__}: {str(exc).splitlines()[0][:200]}")
    finally:
        con.close()
    run = last_run("daily_activity")
    rep.check("Spark's diary of the job is in `cloud/logs`", run is not None,
              f"{run.tasks} tasks in the biggest exchange" if run else "The game finds no finished run with the name `daily_activity`. Look at the lines with `spark.eventLog` in `cloud/spark.conf`")
    _no_keys_in_files(rep)
    return rep


# ---------------------------------------------------------------- 11.6

SESSIONS = """
    CREATE TEMP TABLE truth AS
    WITH steps AS (
        SELECT player_id, event_time, event_time - lag(event_time) OVER (PARTITION BY player_id ORDER BY event_time) AS pause
        FROM events WHERE player_id > 0),
    numbered AS (
        SELECT player_id, event_time, count(*) FILTER (pause IS NULL OR pause > INTERVAL 30 MINUTES) OVER (PARTITION BY player_id ORDER BY event_time) AS visit
        FROM steps)
    SELECT player_id, visit, count(*) AS events, date_diff('second', min(event_time), max(event_time)) // 60 AS minutes FROM numbered GROUP BY 1, 2"""


def sessions_fixed(ctx: dict) -> Report:
    rep = Report()
    found = _open_lake(rep)
    if not found:
        return rep
    s3, there = found
    con = duck()
    try:
        with tempfile.TemporaryDirectory(prefix="datashift-lake-", ignore_cleanup_errors=True) as tmp:
            have = _table(s3, rep, there, "play_sessions", "play_sessions.py", Path(tmp), con)
            if have is None or not _columns(rep, have, ["player_id", "started_at", "ended_at", "minutes", "break_after_minutes", "too_long"]):
                return rep
            con.execute("CREATE TEMP TABLE mine AS SELECT * FROM result")
            nobody = con.execute("SELECT count(*) FROM mine WHERE player_id = 0 OR player_id IS NULL").fetchone()[0]
            rep.check("Every visit belongs to a real player", not nobody,
                      f"{_n(nobody)} visit{'s' if nobody > 1 else ''} of \"player 0\". These are the people without a login" if nobody else "")
            _local_events(con)
            con.execute(SESSIONS)
            q = "SELECT count(*), sum(minutes), count(DISTINCT player_id) FROM {} WHERE player_id > 0"
            mine, truth = (con.execute(q.format(t)).fetchone() for t in ("mine", "truth"))
            same = mine[0] == truth[0] and mine[2] == truth[2] and abs((mine[1] or 0) - truth[1]) <= truth[0] * 0.01
            rep.check("The visits are right", same, f"{_n(truth[0])} visits of {_n(truth[2])} players" if same else
                      f"You have {_n(mine[0])} visits of {_n(mine[2])} players, and right is {_n(truth[0])} of {_n(truth[2])}" if mine[0] != truth[0] or mine[2] != truth[2] else
                      "The number of visits is right, but not their `minutes`")
            wrong = con.execute("""SELECT minutes, break_after_minutes, CAST(too_long AS VARCHAR) FROM mine
                                   WHERE player_id > 0 AND (too_long IS NULL OR CAST(too_long AS BOOLEAN) <> (minutes > break_after_minutes))
                                   ORDER BY abs(minutes - break_after_minutes) DESC LIMIT 1""").fetchone()
            rep.check("`too_long` compares each visit with the player's own limit", not wrong,
                      f"A visit of {wrong[0]} minutes with a limit of {wrong[1]} has `too_long` = {wrong[2]}" if wrong else
                      f"{_n(con.execute('SELECT count(*) FROM mine WHERE CAST(too_long AS BOOLEAN)').fetchone()[0])} visits were too long")
    except NotReady as exc:
        rep.fail("The events are on your computer", str(exc))
    except Exception as exc:  # noqa: BLE001
        rep.fail("The table can be read", f"{type(exc).__name__}: {str(exc).splitlines()[0][:200]}")
    finally:
        con.close()
    run = last_run("play_sessions")
    if not run:
        rep.fail("No worker has a mountain on the table", "The game finds no finished run with the name `play_sessions` in `cloud/logs`")
    else:
        fair = run.biggest < 1_500_000
        rep.check("No worker has a mountain on the table", fair, f"In your newest run, the biggest task got {_n(run.biggest)} records, and a normal one {_n(run.normal)}" + (
            "" if fair else ". The visitors without a login still go through the shuffle. Filter them out in the first step"))
    return rep


# ---------------------------------------------------------------- 11.B

def _compare(rep: Report, late: bool) -> dict[str, int] | None:
    """Is events_compact/ the same as events_live/, but with one file per day and every event once?"""
    found = _open_lake(rep)
    if not found:
        return None
    s3, there = found
    live = [k for k in there if k.startswith(app.LIVE + "/") and k.endswith(".parquet")]
    if len([k for k in live if k != app.LATE]) < SLOTS:
        rep.fail("Sam's small files are still there", f"There are {_n(len(live))}, and it should be {_n(SLOTS)}. Send them again: `python -m datashift.tools.app_events --live`")
        return None
    if late and not rep.check("The late events have arrived", app.LATE in there, "" if app.LATE in there else "Run: `python -m datashift.tools.app_events --late`"):
        return None
    compact = [k for k in there if k.startswith("events_compact/") and k.endswith(".parquet")]
    if not rep.check("`events_compact/` is in your lake", bool(compact), "" if compact else "Run your job: `docker compose run --rm spark compact_live.py`"):
        return None
    days = sorted({m.group(1) for k in live if (m := re.search(r"/day=([\d-]+)/", k))})
    files = {d: sum(f"/day={d}/" in k for k in compact) for d in days}
    many = [d for d, n in files.items() if n > 1]
    none = [d for d, n in files.items() if n == 0]
    ok = rep.check("There's a folder for each day, with one file in it", not many and not none,
                   f"{len(compact)} files instead of {_n(len(live))}" if not many and not none else
                   f"Your files aren't in folders like `events_compact/day={days[0]}/`. Use `.partitionBy(\"day\")` after `.write`" if len(none) == len(days) else
                   f"There's nothing for {none[0]}" if none else
                   f"{files[many[0]]} files for {many[0]}. Bring the lines of one day to one worker first: `.repartition(\"day\")`")
    if len(none) == len(days):
        return None
    con = duck()
    try:
        with tempfile.TemporaryDirectory(prefix="datashift-lake-", ignore_cleanup_errors=True) as tmp:
            folder = Path(tmp)
            lake.download(s3, live + compact, folder)
            for view, place in (("live", app.LIVE), ("compact", "events_compact")):
                con.execute(f"CREATE VIEW {view} AS SELECT * FROM read_parquet('{(folder / place).as_posix()}/*/*.parquet', hive_partitioning = true, union_by_name = true)")
            have, want = ({r[0].lower() for r in con.execute(f"DESCRIBE {v}").fetchall()} for v in ("compact", "live"))
            if not _columns(rep, have, sorted(want)):
                return None
            sums = "SELECT CAST(day AS VARCHAR), count(*), count(DISTINCT event_id), sum(amount) FILTER (event_type = 'bet') FROM (SELECT DISTINCT * FROM {}) GROUP BY 1"
            mine, true = ({r[0]: r[1:] for r in con.execute(sums.format(view)).fetchall()} for view in ("compact", "live"))
            twice = con.execute("SELECT count(*) - count(DISTINCT event_id) FROM compact").fetchone()[0]
            rep.check("Every event is there only once", not twice, f"{_n(twice)} events are there more than once. `event_id` tells you which ones" if twice else "")
            bad = next((d for d in sorted(true) if d in mine and (mine[d][1], mine[d][2]) != (true[d][1], true[d][2])), None)
            rep.check("No event got lost or changed", bad is None and ok, f"{_n(sum(t[1] for t in true.values()))} events" if bad is None and ok else
                      "First look at the line above" if bad is None else
                      f"On {bad} the amounts of your bets are different from the ones in Sam's files" if mine[bad][1] == true[bad][1] else
                      f"On {bad} you have {_n(mine[bad][1])} different events, and Sam's files have {_n(true[bad][1])}" + (
                          ". Run your job again, now that the late file is there" if late and bad == app.LATE_DAY and mine[bad][1] < true[bad][1] else ""))
    except Exception as exc:  # noqa: BLE001
        rep.fail("The files can be read", f"{type(exc).__name__}: {str(exc).splitlines()[0][:200]}")
        return None
    finally:
        con.close()
    rep.extra["day"] = true.get(app.LATE_DAY)
    return there


def compacted(ctx: dict) -> Report:
    rep = Report()
    _compare(rep, late=False)
    _no_keys_in_files(rep)
    return rep


def stays_compact(ctx: dict) -> Report:
    rep = Report()
    there = _compare(rep, late=True)
    if there is None:
        return rep
    _doors(rep, there, ("events/", "events_compact/"))
    code = _uses_reader(rep, "live_bets.py")
    if code.strip():
        reads = "events_compact" in code and app.LIVE not in code
        rep.check("Priya's page reads the compact files", reads, "" if reads else "It should read `events_compact/`, and not `events_live/`")
        r = run_python("pipelines/live_bets.py", seconds=SECONDS)
        if rep.check("The script runs", r.code == 0, "" if r.code == 0 else why(r, "pipelines/live_bets.py")):
            _live_answer(rep, r.out)
    _no_keys_in_files(rep)
    return rep


def _live_answer(rep: Report, out: str) -> None:
    con = duck()
    try:
        s3 = lake.client()
        with tempfile.TemporaryDirectory(prefix="datashift-lake-", ignore_cleanup_errors=True) as tmp:
            keys = [k for k in lake.listing(s3, f"{app.LIVE}/day={app.LATE_DAY}/") if k.endswith(".parquet")]
            lake.download(s3, keys, Path(tmp))
            bets, money = con.execute(f"""SELECT count(*), sum(amount) FROM (SELECT DISTINCT * FROM read_parquet('{Path(tmp).as_posix()}/**/*.parquet'))
                                          WHERE event_type = 'bet'""").fetchone()
    finally:
        con.close()
    numbers = [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", out)]
    right = float(bets) in numbers and any(abs(x - float(money)) < 0.01 for x in numbers)
    day = dt.date.fromisoformat(app.LATE_DAY)
    rep.check(f"It prints the bets and the money of {day.day} {day:%B %Y}", right,
              f"{_n(bets)} bets" if right else f"It printed {_code(out.strip()) if out.strip() else 'nothing'}. Right is one row with {_n(bets)} bets and {_n(money)} euros")
