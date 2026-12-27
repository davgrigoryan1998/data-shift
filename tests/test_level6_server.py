"""Task 6.L: the old Linux server, its checks, the picture of a pipe, and the errors of the command line in plain words.

The first classes need no Docker: they use a small copy of the server in memory. RealServerTest starts the real one under another
name, and types the commands of the guide on it, with the usual mistakes in between (set DATASHIFT_DOCKER=1).
"""
import base64
import datetime as dt
import os
import re
import subprocess
import time
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

from tests import helpers
from tests.helpers import blocks, failed
from datashift import pasted, shellerrors
from datashift.checks import level6_server as checks
from datashift.content import MISSIONS
from datashift.paths import ROOT
from datashift.tools import old_server

TODAY = dt.date(2026, 12, 25)
MESSAGES = {part.partition("\n")[0]: part.partition("\n")[2].rstrip() for part in (Path(__file__).parent / "shell.txt").read_text(encoding="utf-8").split("\n## ")[1:]}
CLEAN = """#!/bin/bash
# Compresses the logs of the app that are older than 7 days. Nobody may delete them!
set -euo pipefail
cd /srv/reports

find logs/app -name "*.log" -mtime +7 -exec gzip {} +
"""
LABELS = {"disk": "The disk has space again", "trace": "The forgotten program has stopped", "start": "Cron can start `export.sh`", "stop": "`export.sh` stops when something goes wrong",
          "files": "The bookkeeping has a complete file for every day", "key": "Only the owner can read `config/bank.key`", "mine": f"Your script `{checks.SCRIPT}` does what Lena asked for",
          "there": "The same script is on the server, and it can start", "logs": "The old logs are compressed, and none is lost"}

# Which message, who says it, a part of what's wrong, and a part of what helps.
SAYS = [
    ("no x", "linux", "You may not start `export.sh`", "`chmod +x export.sh`"),
    ("no x at night", "linux", "You may not start `/srv/reports/export.sh`", "`chmod +x"),
    ("crlf", "linux", "`export.sh` is there, but Linux can't find the program in its first line", r"`sed -i 's/\r$//' export.sh`"),
    ("crlf in sh", "linux", "isn't there, or Linux can't find the program", "Is the file there"),
    ("crlf with bash", "linux", "has Windows line ends", r"`sed -i 's/\r$//' clean_logs.sh`"),
    ("unset", "linux", "the variable `loggs`", "`set -u`"),
    ("typo in a script", "linux", "the name `fnd` here. It's in line 2 of `/tmp/f.sh`", "`find`?"),
    ("no editor", "linux", "There's no `nano` here", "`sed -i`"),
    ("wrong side", "linux", "you're on the server, and `docker` is on your own one", "a second terminal"),
    ("no file", "linux", "no file or folder `nope.txt`", "`pwd`"),
    ("no log", "linux", "no file or folder `/var/log/report/export.log`", "press **Tab**"),
    ("ls", "linux", "no file or folder `nope`", "`pwd`"),
    ("cd", "linux", "no file or folder `nope`", "`pwd`"),
    ("cd into a file", "linux", "`export.sh` is a file", "`cat export.sh`"),
    ("not copied", "linux", "no file or folder `/tmp/clean_logs.sh`", "`docker cp server/clean_logs.sh reports-01:/tmp/`"),
    ("rm a folder", "linux", "`logs` is a folder", "there's no way back"),
    ("find nothing", "linux", "no file or folder `logs/ap`", "`pwd`"),
    ("find exec", "linux", "where the command after `-exec` ends", "`-exec gzip {} +`"),
    ("find quotes", "linux", "replaced the `*`", '`-name "*.log"`'),
    ("chmod", "linux", "`/etc/cron.d/reports` belongs to another user", "`sudo`"),
    ("kill gone", "linux", "no program with the number 99999", "`ps aux | grep`"),
    ("kill other", "linux", "The program 1 belongs to another user", "the owner in the first column"),
    ("kill name", "linux", "the number of the program, and not its name", "`ps aux | grep trace`"),
    ("read", "linux", "You may not open `/etc/shadow`", "`whoami`"),
    ("write", "linux", "You may not open `/etc/x`", "`whoami`"),
    ("cd not allowed", "linux", "You may not go into the folder `/root`", "another user"),
    ("full", "linux", "The disk is full", "`df -h`"),
    ("gzip twice", "linux", "is compressed already", '-name "*.log"'),
    ("gzip there", "linux", "already a file `/tmp/a.log.gz`", "`ls -l`"),
    ("no container", "docker", "The server `reports-01` isn't running", "`python -m datashift.tools.old_server`"),
    ("other container", "docker", "no container with the name `report-01`", "`reports-01`?"),
    ("no user", "docker", "no user with the name `dat`", "`docker exec -it -u data reports-01 bash`"),
    ("cp to srv", "docker", "`docker cp` can't reach this folder", "to `/tmp` first"),
    ("cp to srv, too", "docker", "`docker cp` can't reach this folder", "to `/tmp` first"),
    ("cp nothing", "docker", "no file `clean_log.sh` on your own computer", "in the project folder"),
    ("docker off", "docker", "Docker isn't running", "**Docker Desktop**"),
    ("linux on windows", "windows", "`chmod` only works on Linux", "`docker exec -it -u data reports-01 bash`"),
    ("not installed", "windows", "can't find the program `duckdb`", "close VS Code completely"),
    ("cmd", "windows", "with the name `dokcer`", "`docker`?"),
    ("killed", "linux", "The system stopped this program from outside", "piece by piece"),
    ("killed in a script", "linux", "The system stopped this program from outside", "Task 2.P"),
    ("killed in Docker", "linux", "Almost always, the reason is the memory", "give it more memory"),
]


class ShellErrorsTest(unittest.TestCase):
    def test_every_message_has_the_right_explanation(self):
        self.assertEqual([s[0] for s in SAYS], list(MESSAGES))
        for name, kind, what, fix in SAYS:
            with self.subTest(name):
                answer = pasted.read(MESSAGES[name])
                self.assertEqual(answer["kind"], kind)
                self.assertIn(what, answer["why"]["what"])
                self.assertIn(fix, answer["why"]["fix"])
                self.assertEqual(answer["how"], shellerrors.HOW["killed" if name.startswith("killed") else kind])
                marked = [r for r in answer["rows"] if r.get("flag") == "what"]
                self.assertEqual([r["text"].strip() for r in marked], [answer["said"][:700]])

    def test_a_missing_folder_in_a_container_is_something_else(self):
        why = pasted.read("Error response from daemon: Could not find the file /tpm/ in container reports-01")["why"]
        self.assertEqual(why["what"], "The container has no `/tpm/`.")

    def test_old_bash_and_russian_windows(self):
        self.assertIn("Windows line ends", pasted.read("bash: ./a.sh: /bin/bash^M: bad interpreter: No such file or directory")["why"]["what"])
        self.assertIn("only works on Linux", pasted.read('chmod : Имя "chmod" не распознано как имя командлета, функции, файла сценария или выполняемой программы.')["why"]["what"])

    def test_normal_text_is_no_error(self):
        for text in ("total 8\n-rwxr-xr-x 1 data data 282 Dec 22 11:20 trace.sh", "data@reports-01:/srv/reports$ ls\nconfig  export.sh", "Permission denied is what it said, I think", "done: 0 bets"):
            self.assertEqual(pasted.read(text)["kind"], "", text)

    def test_what_a_command_of_airflow_said(self):
        log = (Path(__file__).parent / "pasted" / "airflow_copy_load.txt").read_text(encoding="utf-8")
        self.assertNotEqual(pasted.read(log)["kind"], "linux")          # the log of Airflow stays the log of Airflow


class PipeTest(unittest.TestCase):
    """The lines in the picture have to be what the commands really give."""

    def test_the_picture_tells_the_truth(self):
        views = []
        for line in blocks("6.L", "pipe")[0].splitlines():
            word, _, text = line.partition(" ")
            if word in ("run", "without"):
                views.append((text, []))
            elif word == "out":
                views[-1][1].append(text)
        cat, grep, cut, first, uniq, last, without = views
        self.assertEqual([v[0] for v in views[1:6]], ['grep " ERROR "', "cut -d' ' -f4", "sort", "uniq -c", "sort -rn"])
        self.assertEqual(grep[1], [x for x in cat[1] if " ERROR " in x])
        self.assertEqual(cut[1], [x.split(" ")[3] for x in grep[1]])
        self.assertEqual(first[1], sorted(cut[1]))
        count = Counter(cut[1])
        self.assertEqual(uniq[1], [f"{count[x]} {x}" for x in sorted(count)])
        self.assertEqual(last[1], [f"{n} {x}" for x, n in count.most_common()])
        self.assertEqual(without[1], [f"1 {x}" for x in cut[1]])
        self.assertTrue(all(a != b for a, b in zip(cut[1], cut[1][1:])))
        self.assertIn("grep \" ERROR \" $log | cut -d' ' -f4 | sort | uniq -c | sort -rn", MISSIONS["6.L"]["body"])


class ServerFilesTest(unittest.TestCase):
    """What's on the server, before anybody starts it."""

    @classmethod
    def setUpClass(cls):
        cls.files = {path: (data, mode, when) for path, data, mode, when in old_server.files(TODAY)}

    def test_they_nearly_fill_the_disk(self):
        used = sum(-(-len(d) // 4096) * 4096 for p, (d, *_) in self.files.items() if p.startswith("srv/"))
        self.assertTrue(0 < old_server.DISK - used < 400_000, old_server.DISK - used)
        sizes = sorted((len(d), p) for p, (d, *_) in self.files.items())
        self.assertEqual(sizes[-1][1], "srv/reports/logs/trace.log")

    def test_the_wallet_has_the_most_errors_and_no_shortcut_finds_it(self):
        lines = [x.split(" ", 5) for x in self.files["srv/reports/logs/app/app-2026-12-24.log"][0].decode().splitlines()]
        most = lambda rows: Counter(x[3] for x in rows).most_common(2)             # noqa: E731
        first, second = most([x for x in lines if x[2] == "ERROR"])
        self.assertEqual(first[0], "wallet")
        self.assertGreater(first[1], 1.5 * second[1])
        self.assertEqual(most(lines)[0][0], "games")                                 # without grep
        self.assertEqual(most([x for x in lines if x[2] == "WARN"])[0][0], "login")  # the wrong word
        question = next(q for q in MISSIONS["6.L"]["questions"] if q["id"] == "errors")
        self.assertEqual(question["options"][question["answer"]], "wallet")
        self.assertEqual(sum(" ERROR " in " ".join(x) for x in lines), sum(x[2] == "ERROR" for x in lines))

    def test_the_last_three_nights_went_wrong(self):
        bets = Counter(line.partition(";")[0] for line in self.files["srv/reports/incoming/bets.csv"][0].decode().splitlines())
        self.assertEqual(len(bets), old_server.BET_DAYS)
        self.assertTrue(all(3_600 <= n < 4_500 for n in bets.values()))
        out = {p[21:31]: d.count(b"\n") for p, (d, *_) in self.files.items() if p.startswith("srv/reports/out/")}
        good = {day for day, n in out.items() if n == bets[day]}
        self.assertEqual(sorted(set(bets) - good), ["2026-12-22", "2026-12-23", "2026-12-24"])
        self.assertTrue(0 < out["2026-12-22"] < bets["2026-12-22"] / 2)
        self.assertEqual(out["2026-12-23"], 0)
        self.assertNotIn("2026-12-24", out)
        log = self.files["var/log/reports/export.log"][0].decode()
        self.assertEqual(log.count("No space left on device"), 2)
        self.assertTrue(log.endswith("export.sh: Permission denied\n"))
        self.assertIn(f"done: {out['2026-12-22']} bets", log)

    def test_the_same_day_gives_the_same_server(self):
        self.assertEqual([x[:3] for x in old_server.files(TODAY)], [(p, d, m) for p, (d, m, _) in self.files.items()])
        script = self.files["srv/reports/export.sh"]
        self.assertIn(b"#!/bin/bash\r\n", script[0])
        self.assertEqual(script[1], 0o644)

    def test_the_image_of_the_player(self):
        helpers.fresh_root()
        self.assertEqual(old_server._image(), "postgres:16")
        for text, image in (("services:\n  db:\n    image: postgres:17\n", "postgres:17"), ("services:\n  db:\n    image: \"postgres:16.4\"\n", "postgres:16.4"),
                            ("services:\n  db:\n    image: postgres:16-alpine\n", "postgres:16"), ("services:\n  db:\n    build: .\n", "postgres:16")):
            (ROOT / "docker-compose.yml").write_text(text, encoding="utf-8")
            self.assertEqual(old_server._image(), image)


class Server:
    """The server as a dictionary: path below /srv/reports -> [text, rights, owner, age in days]. `look()` says what the real one would say."""

    def __init__(self):
        born = dt.datetime.combine(TODAY, dt.time(12), dt.timezone.utc).timestamp()
        self.born, self.now, self.full, self.trace, self.held = born, born + 600, 100, "31", False
        self.files = {p.removeprefix("srv/reports/"): [d, m, "data", (born - w.timestamp()) / 86_400] for p, d, m, w in FILES if p.startswith("srv/reports/")}

    def solved(self):
        self.full, self.trace = 27, ""
        del self.files["logs/trace.log"]
        script = self.files["export.sh"]
        script[0], script[1] = script[0].replace(b"\r", b"").replace(b"#!/bin/bash\n", b"#!/bin/bash\nset -euo pipefail\n"), 0o755
        for day in ("2026-12-22", "2026-12-23", "2026-12-24"):
            self.files[f"out/bets_{day}.csv"] = [b"".join(x for x in self.files["incoming/bets.csv"][0].splitlines(True) if x.startswith(day.encode())), 0o644, "data", 0]
        self.files["config/bank.key"][1] = 0o600
        self.files["clean_logs.sh"] = [CLEAN.encode(), 0o755, "data", 0]
        for name in [n for n, f in self.files.items() if n.startswith("logs/app/") and f[3] > 8]:
            self.pack(name)
        (ROOT / "server").mkdir(exist_ok=True)
        (ROOT / checks.SCRIPT).write_text(CLEAN, encoding="utf-8", newline="\r\n")         # like on Windows. Only the one on the server has to be right
        return self

    def pack(self, name):
        self.files[name + ".gz"] = self.files.pop(name)

    def look(self):
        facts = {"now": [[str(int(self.now))]], "born": [[str(int(self.born))]], "full": [[str(self.full)]], "trace": [[self.trace]] if self.trace else [],
                 "held": [["/srv/reports/logs/trace.log", "(deleted)"]] if self.held else [], "file": [], "day": [], "out": [], "zip": [], "text": []}
        for name, (data, mode, owner, age) in self.files.items():
            facts["file"].append([f"{mode:o}", owner, str(len(data)), str(self.born - age * 86_400), name])
            if name.startswith("out/"):
                facts["out"].append([str(data.count(b"\n")), str(sum(x.startswith(name[9:19].encode()) for x in data.splitlines())), name])
            if name.endswith(".gz"):
                facts["zip"].append([str(len(data)), name])
            if name in ("export.sh", "clean_logs.sh"):
                facts["text"].append([name, base64.b64encode(data).decode()])
        facts["day"] = [[day, str(n)] for day, n in Counter(x.partition(b";")[0].decode() for x in self.files["incoming/bets.csv"][0].splitlines()).items()]
        return facts


FILES = old_server.files(TODAY)


class ChecksTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root()
        self.server = Server().solved()

    def report(self):
        with mock.patch.object(checks, "_look", lambda: self.server and self.server.look()):
            return checks.server({})

    def wrong(self, line: str, *words: str) -> None:
        """Exactly this line fails, and says that."""
        rep = self.report()
        bad = [i for i in rep.items if not i["ok"]]
        self.assertEqual([i["label"] for i in bad], [LABELS[line]], [i["detail"] for i in bad])
        for w in words:
            self.assertIn(w, bad[0]["detail"])

    def change(self, name: str, old: str, new: str) -> None:
        f = self.server.files[name]
        self.assertIn(old.encode(), f[0])
        f[0] = f[0].replace(old.encode(), new.encode())

    def script(self, old: str, new: str) -> None:
        """The same change in the project and on the server."""
        self.assertIn(old, CLEAN)
        (ROOT / checks.SCRIPT).write_text(CLEAN.replace(old, new), encoding="utf-8")
        self.server.files["clean_logs.sh"][0] = CLEAN.replace(old, new).encode()

    def test_everything_right(self):
        rep = self.report()
        self.assertEqual(failed(rep), [])
        self.assertTrue(rep.passed)
        self.assertEqual(set(LABELS.values()) | {"The server `reports-01` is running"}, {i["label"] for i in rep.items})

    def test_nothing_done(self):
        self.server = Server()
        (ROOT / checks.SCRIPT).unlink()
        rep = self.report()
        self.assertEqual([i["label"] for i in rep.items if i["ok"]], ["The server `reports-01` is running"])            # nothing is green for free

    def test_no_server(self):
        self.server = None
        rep = self.report()
        self.assertFalse(rep.passed)
        self.assertIn(checks.START, rep.items[0]["detail"])

    def test_the_program_and_its_file(self):
        self.server.trace = "57"
        self.wrong("trace", "`kill 57`", "it fills the disk again")
        self.server.held = True
        self.wrong("trace", "`du` doesn't see the file anymore", "`kill 57`")
        self.server.trace, self.server.held = "", False
        self.server.files["logs/trace.log"] = [b"x" * 25 * 1024 * 1024, 0o644, "data", 0]
        self.wrong("disk", "still takes 25 MB")
        del self.server.files["logs/trace.log"]
        self.server.full = 91
        self.wrong("disk", "91%")

    def test_the_export_script(self):
        self.server.files["export.sh"][1] = 0o644
        self.wrong("start", "`chmod +x export.sh`")
        self.server.files["export.sh"][1] = 0o755
        self.change("export.sh", "\n", "\r\n")
        self.wrong("start", "Windows line ends", r"`sed -i 's/\r$//' export.sh`")
        self.change("export.sh", "\r\n", "\n")
        self.change("export.sh", "#!/bin/bash\nset -euo pipefail\n", "set -euo pipefail\n#!/bin/bash\n")
        self.wrong("start", "Its first line")
        self.change("export.sh", "set -euo pipefail\n#!/bin/bash\n", "#!/bin/bash\n")
        self.wrong("stop", "second line")
        self.change("export.sh", "#!/bin/bash\n", "#!/bin/bash\n# set -e would be good\n")
        self.wrong("stop", "second line")
        self.change("export.sh", "bets\"\n", "bets\"\nset -e\n")
        self.wrong("stop", "above the `grep`")

    def test_other_ways_to_stop_a_script(self):
        for way in ("set -e", "set -eu", "set -o errexit", "set -u -e", "  set -exo pipefail"):
            self.server = Server().solved()
            self.change("export.sh", "set -euo pipefail", way)
            self.assertEqual(failed(self.report()), [], way)
        self.change("export.sh", "#!/bin/bash\n  set -exo pipefail\n", "#!/bin/bash -e\n")
        self.assertEqual(failed(self.report()), [])

    def test_the_files_of_the_bookkeeping(self):
        out, whole = self.server.files, self.server.files["out/bets_2026-12-22.csv"][0]
        out["out/bets_2026-12-22.csv"][0] = whole[:9 * 4096]
        self.wrong("files", "`out/bets_2026-12-22.csv` has 1,", "`./export.sh 2026-12-22`", "A half file is the worst")
        out["out/bets_2026-12-22.csv"][0] = whole + whole
        self.wrong("files", "but that day had")
        out["out/bets_2026-12-22.csv"][0] = out["out/bets_2026-12-23.csv"][0]          # the bets of another day
        self.wrong("files", "`./export.sh 2026-12-22`")
        out["out/bets_2026-12-22.csv"][0] = whole
        gone = out.pop("out/bets_2026-12-24.csv")
        self.wrong("files", "`out/bets_2026-12-24.csv` is missing", "`./export.sh 2026-12-24`")
        out["out/bets_2026-12-24.csv"] = gone
        out["out/bets_2030-01-01.csv"] = [b"", 0o644, "data", 0]
        self.wrong("files", "from your experiment", "`rm out/bets_2030-01-01.csv`")
        del out["out/bets_2030-01-01.csv"]
        out["out/bets_2026-12-24.csv"][2] = "root"
        self.wrong("files", "belongs to `root`", "`-u data`", "chown -R data:data /srv/reports")

    def test_the_key(self):
        key = self.server.files["config/bank.key"]
        for mode, word in ((0o644, "644"), (0o640, "640"), (0o604, "604"), (0o611, "use it"), (0o000, "Now nobody can read it")):
            key[1] = mode
            self.wrong("key", word, "`chmod 600 config/bank.key`")
        for mode in (0o600, 0o400, 0o700):
            key[1] = mode
            self.assertEqual(failed(self.report()), [], oct(mode))

    def test_the_own_script(self):
        find = 'find logs/app -name "*.log" -mtime +7 -exec gzip {} +'
        for old, new, words in (
            ("#!/bin/bash\n", "", "first line"),
            ("set -euo pipefail\n", "", "no `set -euo pipefail`"),
            ("-exec gzip {} +", "-delete", "keep every log"),
            ("gzip {}", "rm {}", "keep every log"),
            (find, "", "no `find` yet"),
            ("cd /srv/reports\n", "", "home folder"),
            ("-mtime +7 ", "", "needs `-mtime +7`"),
            ("-mtime +7", "-mtime 7", "exactly 7 days"),
            ("-mtime +7", "-mtime +14", "says `-mtime +14`"),
            ("-mtime +7", "-mtime -7", "says `-mtime -7`"),
            ('-name "*.log" ', "", "compressed already"),
            ('"*.log"', '"*.log*"', "compressed already"),
            ('"*.log"', "*.log", "Without quotes"),
            (" -exec gzip {} +", "", "doesn't compress them"),
            ("logs/app", "logs", "in `logs/app`"),
        ):
            with self.subTest(new or f"without {old}"):
                self.script(old, new)
                rep = self.report()
                bad = next(i for i in rep.items if i["label"] == LABELS["mine"])
                self.assertFalse(bad["ok"])
                self.assertIn(words, bad["detail"])

    def test_other_ways_to_write_it(self):
        find = 'find logs/app -name "*.log" -mtime +7 -exec gzip {} +'
        for new in ("find logs/app -name '*.log' -mtime +7 -exec gzip {} \\;", 'find logs/app -type f -mtime +7 -name "app-*.log" -print0 | xargs -0 -r gzip',
                    'find /srv/reports/logs/app -name "*.log" -mtime +7 | while read -r f; do gzip "$f"; done', 'find logs/app \\\n  -name "*.log" -mtime +7 \\\n  -exec gzip {} +'):
            self.script(find, new)
            self.assertEqual(failed(self.report()), [], new)
        self.script("cd /srv/reports\n\n" + find, 'find /srv/reports/logs/app -name "*.log" -mtime +7 -exec gzip {} +')
        self.assertEqual(failed(self.report()), [])

    def test_the_copy_on_the_server(self):
        copy = self.server.files["clean_logs.sh"]
        copy[0] = CLEAN.replace("\n", "\r\n").encode()
        self.wrong("there", "click **CRLF**")
        copy[0] = CLEAN.replace("+7", "+3").encode()
        self.wrong("there", "another version")
        copy[:2] = CLEAN.encode(), 0o644
        self.wrong("there", "`chmod +x clean_logs.sh`")
        del self.server.files["clean_logs.sh"]
        self.wrong("there", "`docker cp server/clean_logs.sh reports-01:/tmp/`")

    def test_the_old_logs(self):
        logs = self.server.files
        logs["logs/app/app-2026-12-10.log"] = logs.pop("logs/app/app-2026-12-10.log.gz")
        self.wrong("logs", "older than 7 days", "`./clean_logs.sh`")
        self.server.pack("logs/app/app-2026-12-10.log")
        self.server.pack("logs/app/app-2026-12-22.log")
        self.wrong("logs", "`gunzip logs/app/app-2026-12-22.log.gz`")
        logs["logs/app/app-2026-12-22.log"] = logs["logs/app/app-2026-12-22.log.gz"]
        self.wrong("logs", "there twice", "`-k`")
        del logs["logs/app/app-2026-12-22.log.gz"]
        self.assertEqual(failed(self.report()), [])
        cut = logs["logs/app/app-2026-12-22.log"]
        logs["logs/app/app-2026-12-22.log"] = [b"", *cut[1:]]
        self.wrong("logs", "a part of the log is missing", "--new")
        del logs["logs/app/app-2026-12-22.log"]
        self.wrong("logs", "is gone", "`rm` deletes it")

    def test_the_task_can_wait_until_tomorrow(self):
        """The logs get older while the player sleeps. That's no mistake, and one more compressed log isn't one either."""
        self.server.now += 1.5 * 86_400
        self.assertEqual(failed(self.report()), [])
        self.server.pack("logs/app/app-2026-12-17.log")
        self.assertEqual(failed(self.report()), [])


class ToolTest(unittest.TestCase):
    def main(self, *args: str, state: str, info: int = 0) -> tuple[int, list[str], str]:
        import contextlib
        import io
        done, out = [], io.StringIO()
        fake = lambda *a, **k: done.append(a[0]) or subprocess.CompletedProcess(a, info if a[0] == "info" else 0, b"", b"")            # noqa: E731
        with mock.patch.object(old_server, "docker", fake), mock.patch.object(old_server, "state", lambda: state), \
                mock.patch.object(old_server, "start", lambda: done.append("START")), mock.patch("sys.argv", ["old_server", *args]), contextlib.redirect_stdout(out):
            return old_server.main(), done, out.getvalue()

    def test_a_running_server_stays_as_it_is(self):
        code, done, out = self.main(state="running")
        self.assertEqual((code, done), (0, ["info"]))
        self.assertIn("is running already", out)
        self.assertIn("docker exec -it -u data reports-01 bash", out)

    def test_a_new_one_only_when_the_player_says_so(self):
        self.assertEqual(self.main("--new", state="running")[1], ["info", "rm", "START"])
        self.assertEqual(self.main(state="")[1], ["info", "START"])
        self.assertEqual(self.main(state="exited")[1], ["info", "rm", "START"])

    def test_docker_is_off(self):
        code, done, out = self.main(state="", info=1)
        self.assertEqual((code, done), (1, ["info"]))
        self.assertIn("Start Docker Desktop", out)


@unittest.skipUnless(os.environ.get("DATASHIFT_DOCKER") == "1", "set DATASHIFT_DOCKER=1 to run it (it needs Docker)")
class RealServerTest(unittest.TestCase):
    """The real server, under a name of its own: the player's `reports-01` stays untouched."""

    @classmethod
    def setUpClass(cls):
        helpers.fresh_root("server")
        patch = mock.patch.object(old_server, "NAME", f"datashift-test-{os.getpid()}")
        patch.start()
        cls.addClassCleanup(patch.stop)
        cls.addClassCleanup(lambda: old_server.docker("rm", "-f", "-v", old_server.NAME))
        old_server.start()

    def sh(self, command: str, user: str = "data") -> str:
        """Type it on the server, in /srv/reports. Like in a real terminal, the errors belong to the output."""
        p = old_server.docker("exec", "-i", "-u", user, "-w", "/srv/reports", old_server.NAME, "bash", "-c", f"exec 2>&1\n{command}", timeout=60)
        return p.stdout.decode("utf-8", "replace")

    def detail(self, line: str) -> str:
        item = next(i for i in checks.server({}).items if i["label"] == LABELS[line])
        return "" if item["ok"] else item["detail"]

    def test_the_guide(self):
        days = [str(dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=n)) for n in (3, 2, 1)]
        steps = [b.replace("2026-12-22 2026-12-23 2026-12-24", " ".join(days)).replace("2026-12-22", days[0]) for b in blocks("6.L", "bash")]
        look, tail, df, du, ps, kill, rm, first, count, run, chmod, head, sed, experiment, stop, again, key, narrow, find, own, copy, zgrep, cron = steps

        # 1 and 2: look around
        out = self.sh(look)
        self.assertIn("/srv/reports", self.sh("pwd"))
        self.assertRegex(out, r"-rw-r--r-- 1 data data +\d+ .+ export\.sh\n")
        self.assertRegex(out, r"-rwxr-xr-x 1 data data +\d+ .+ trace\.sh\n")
        out = self.sh(tail).splitlines()
        self.assertEqual(out[-1], "/bin/sh: 1: /srv/reports/export.sh: Permission denied")
        self.assertEqual([x.split()[-1] for x in out if "export for" in x], days[:2])
        self.assertRegex(self.sh(df), r" 100% /srv")

        # What the log says is what really happens: the message of `grep` on a full disk
        self.assertIn("grep: write error: No space left on device", self.sh("grep ';' incoming/bets.csv > out/try.csv; rm out/try.csv"))
        self.assertIn("/bin/sh: 1: /srv/reports/export.sh: Permission denied", self.sh("/bin/sh -c /srv/reports/export.sh").replace("sh: 1:", "/bin/sh: 1:").replace("/bin//bin/", "/bin/"))

        # 3: the wrong order first
        self.assertIn("./logs/trace.log", self.sh(du).splitlines()[3])
        out = self.sh(ps)
        self.assertIn("ONLY FOR FIVE MINUTES!", out)
        pid = re.search(r"^data +(\d+) .+/bin/bash /srv/reports/trace\.sh$", out, re.M)[1]
        self.sh("rm logs/trace.log")
        self.assertRegex(self.sh(df), r" (100|9\d)% /srv")
        self.assertIn("`du` doesn't see the file anymore", self.detail("trace"))
        self.assertEqual(self.sh(kill.replace("31", pid)), "")
        time.sleep(1.2)
        out = self.sh(rm)
        self.assertNotIn("/bin/bash /srv/reports/trace.sh", out)
        self.assertRegex(out, r" (4\d|5\d)% /srv")
        self.assertEqual((self.detail("trace"), self.detail("disk")), ("", ""))

        # 4: count
        out = self.sh(f"{first}\n{count}").splitlines()
        self.assertTrue(out[0].endswith(f"app-{days[2]}.log"), out[0])
        self.assertRegex(out[4], r"^1[34]\d\d\d logs/app/")
        self.assertRegex(out[5], r"^ +\d+ wallet$")
        self.assertEqual(len(out), 10)

        # 5: three problems, one behind the other
        self.assertIn("./export.sh: Permission denied", self.sh(run))
        self.assertIn("./export.sh: cannot execute: required file not found", self.sh(chmod))
        self.assertIn("Windows line ends", self.detail("start"))
        self.assertEqual(self.sh(head).strip(), "#!/bin/bash^M$")
        self.assertRegex(self.sh(sed), r"done: (3[6-9]|4[0-4])\d\d bets")
        self.assertEqual(self.detail("start"), "")
        out = self.sh(experiment).splitlines()
        self.assertTrue(out[1].endswith("done: 0 bets"), out)
        self.assertEqual(out[2], "0")
        self.assertIn("still goes on after a mistake", self.detail("stop"))
        out = self.sh(stop)
        self.assertIn("#!/bin/bash\nset -euo pipefail\n", out)
        self.assertNotIn("done", out)
        self.assertTrue(out.endswith("\n1\n"), out)
        self.assertEqual(self.detail("stop"), "")
        self.sh(f"./export.sh {days[1]}; ./export.sh {days[2]}")
        self.assertIn("from your experiment", self.detail("files"))
        counts = [int(x.split()[0]) for x in self.sh(again).splitlines() if x.strip().startswith(tuple("0123456789")) and "out/bets_" in x and "export" not in x]
        self.assertEqual(len(counts), 10)
        self.assertTrue(all(3_600 <= n < 4_500 for n in counts), counts)
        self.assertEqual(self.detail("files"), "")
        self.sh("touch x", user="root")
        self.sh(f"rm out/bets_{days[1]}.csv; ./export.sh {days[1]}", user="root")
        self.assertIn("belongs to `root`", self.detail("files"))
        old_server.docker("exec", old_server.NAME, "chown", "-R", "data:data", "/srv/reports")
        self.assertEqual(self.detail("files"), "")
        self.assertIn("-rw-r--r-- 1 data data", self.sh(key))
        self.assertIn("644", self.detail("key"))
        self.sh(narrow)
        self.assertEqual(self.detail("key"), "")

        # 6: the own script, first with the line ends of Windows
        self.assertEqual(len(self.sh(find).split()), 12)
        self.assertIn("12 logs are older", self.detail("logs"))
        code = own.replace("# your find command, with -exec", 'find logs/app -name "*.log" -mtime +7 -exec gzip {} +')
        for ends, wrong in (("\r\n", True), ("\n", False)):
            (ROOT / checks.SCRIPT).write_text(code, encoding="utf-8", newline=ends)
            p = old_server.docker("cp", str(ROOT / checks.SCRIPT), f"{old_server.NAME}:/tmp/")
            self.assertEqual(p.returncode, 0, p.stderr)
            out = self.sh(copy)
            self.assertEqual("cannot execute: required file not found" in out, wrong, out)
            self.assertEqual("CRLF" in self.detail("there"), wrong)
        self.assertEqual((out.count(".log.gz\n"), out.count(".log\n")), (12, 8))
        self.assertRegex(out, r" (2\d|3[0-2])% /srv")
        self.assertEqual(self.sh("./clean_logs.sh; echo $?"), "0\n")                        # the second time, there's nothing to do
        self.assertEqual(len(self.sh(zgrep).splitlines()), 12)
        self.assertIn("2>&1", self.sh(cron))

        rep = checks.server({})
        self.assertEqual(failed(rep), [])
        self.assertTrue(rep.passed)

        # Cron starts it in the home folder. That's what the `cd` is for
        self.assertEqual(self.sh("cd ~ && /srv/reports/clean_logs.sh; echo $?"), "0\n")
        self.assertIn("No such file or directory", self.sh('cd ~ && find logs/app -name "*.log"'))


if __name__ == "__main__":
    unittest.main()
