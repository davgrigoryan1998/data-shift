"""Task 11.T: a server out of a file. GuideTest follows the guide with the real Terraform and a real Postgres, under names of its own.

It needs DATASHIFT_DOCKER=1, and Terraform: on the PATH, or in the folder DATASHIFT_TERRAFORM. To work without a download, TF_CLI_CONFIG_FILE can
name a file with a `filesystem_mirror` for the two providers. All other tests need neither of them."""
import json
import os
import re
import socket
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from tests import helpers
from tests.test_level4_events import swap
from tests.test_server import request
from datashift import blueprint, pasted, shellerrors, tferrors
from datashift.checks import level11_terraform as check
from datashift.content import MISSIONS
from datashift.content.market import SKILL
from datashift.paths import ROOT
from datashift.tools import late_change

TASK = MISSIONS["11.T"]
GUIDE = TASK["body"]
VARS, MAIN, DATABASE, LIFECYCLE = helpers.blocks("11.T", "hcl")
PRIYA = re.search(r"```hcl\n(.*?)```", TASK["hints"][0]["text"], re.S)[1]
IGNORE = next(b for b in helpers.blocks("11.T", "text") if ".tfvars" in b)
COMMANDS = helpers.blocks("11.T", "powershell")
MESSAGES = {name: text.strip("\n") for name, text in re.findall(r"^## (\w+)\n(.*?)(?=^## |\Z)", (Path(__file__).parent / "terraform.txt").read_text(encoding="utf-8"), re.S | re.M)}
ME = f"dstest{os.getpid()}"
FOLDER = os.environ.get("DATASHIFT_TERRAFORM", "")


def main_tf(text: str) -> None:
    (ROOT / "infra").mkdir(exist_ok=True)
    (ROOT / blueprint.MAIN).write_text(text, encoding="utf-8")


def change(kind: str, before: dict | None, after: dict | None, *acts: str, name: str = "x", **more) -> dict:
    return {"address": f"{kind}.{name}", "mode": "managed", "type": kind, "name": name, "change": {"actions": list(acts), "before": before, "after": after, **more}}


DISK = {"name": "playline-reports-data"}
BOX = {"name": "playline-reports-db", "image": "postgres:16", "restart": "no", "volumes": [{"volume_name": DISK["name"]}], "ports": [{"external": 5441}], "env": ["POSTGRES_PASSWORD=very-secret-1"]}
GRANT = {"role": "priya", "privileges": ["SELECT"]}


class WordsTest(unittest.TestCase):
    """What a plan means, without Terraform."""

    def one(self, *changes: dict, drift: tuple = ()) -> list[dict]:
        return blueprint.parts({"resource_changes": list(changes), "resource_drift": [{"address": x} for x in drift]})

    def test_new_and_the_same(self):
        got = self.one(change("docker_container", None, BOX, "create"), change("docker_volume", DISK, DISK, "no-op"))
        self.assertEqual([(p["kind"], p["do"], p["bad"]) for p in got], [("disk", "same", False), ("server", "new", False)])
        self.assertEqual(got[1]["more"]["port"], 5441)
        self.assertEqual(blueprint.says(got)["title"], "Plan: 1 to add, 0 to change, 0 to destroy")
        self.assertIn("nothing to do", blueprint.says(got[:1])["text"])

    def test_the_three_wishes(self):
        one = self.one(change("docker_container", BOX, {**BOX, "restart": "unless-stopped"}, "update"))[0]
        self.assertEqual((one["do"], one["bad"], one["changes"]), ("change", False, [{"name": "restart", "was": "no", "will": "unless-stopped"}]))
        two = self.one(change("docker_container", BOX, {**BOX, "name": "reports-db"}, "delete", "create"), change("docker_volume", DISK, DISK, "no-op"))
        self.assertIn("so it stays", two[1]["say"])
        self.assertFalse(blueprint.says(two)["bad"])
        three = self.one(change("docker_container", BOX, {**BOX, "volumes": [{"volume_name": "reports-data"}]}, "delete", "create"), change("docker_volume", DISK, {"name": "reports-data"}, "delete", "create"))
        self.assertTrue(three[0]["bad"])
        self.assertIn("all tables would be gone", three[0]["say"])
        self.assertIn("its disk is deleted, too", three[1]["say"])
        self.assertIn("deletes data", blueprint.says(three)["title"])
        self.assertIn("the disk `reports-data`", blueprint.says(three)["text"])
        four = self.one(change("postgresql_database", {"name": "reports"}, {"name": "reports"}, "no-op"), change("docker_volume", DISK, {"name": "reports-data"}, "delete", "create"))
        self.assertEqual([(p["kind"], p["do"], p["bad"]) for p in four], [("disk", "replace", True), ("database", "lost", True)])
        self.assertEqual((three[0]["changes"], three[1]["changes"]), ([{"name": "name", "was": "playline-reports-data", "will": "reports-data"}], []))

    def test_a_server_without_a_disk(self):
        got = self.one(change("docker_container", {**BOX, "volumes": []}, {**BOX, "volumes": [], "name": "reports-db"}, "delete", "create"))[0]
        self.assertTrue(got["bad"])

    def test_by_hand(self):
        real = {**GRANT, "privileges": ["DELETE", "INSERT", "SELECT"]}
        got = self.one(change("postgresql_grant", real, GRANT, "update"), drift=("postgresql_grant.x",))[0]
        self.assertIn("`priya` also has `DELETE` and `INSERT`", got["say"])
        self.assertEqual((got["more"]["file"], got["more"]["real"]), (["SELECT"], ["DELETE", "INSERT", "SELECT"]))
        newer = self.one(change("postgresql_grant", {**GRANT, "privileges": []}, GRANT, "update"), drift=("postgresql_grant.x",))[0]
        self.assertIn("the table is newer than the right", newer["say"])
        mine = self.one(change("postgresql_grant", GRANT, {**GRANT, "privileges": ["INSERT", "SELECT"]}, "update"))[0]
        self.assertEqual(mine["say"], "`apply` would give `priya` `INSERT`.")

    def test_something_leaves_the_file(self):
        got = self.one(change("postgresql_database", {"name": "reports"}, None, "delete"))
        self.assertTrue(got[0]["bad"])
        self.assertIn("no longer in your file", got[0]["say"])

    def test_no_password_comes_out(self):
        got = self.one(change("docker_container", BOX, {**BOX, "env": ["POSTGRES_PASSWORD=very-secret-2"]}, "delete", "create", before_sensitive={"env": True}, after_sensitive={"env": True}),
                       change("postgresql_role", {"name": "priya", "password": "very-secret-3"}, {"name": "priya", "password": "very-secret-4"}, "update", before_sensitive={"password": True}, after_sensitive={"password": True}))
        self.assertNotIn("very-secret", json.dumps(got))
        self.assertEqual(got[1]["changes"], [{"name": "password", "was": "secret", "will": "a new secret"}])
        open_ = self.one(change("docker_container", BOX, {**BOX, "env": ["POSTGRES_PASSWORD=very-secret-2"]}, "delete", "create"))        # written into main.tf as a text
        self.assertNotIn("very-secret", json.dumps(open_))

    def test_marks_deep_in_a_list(self):
        self.assertFalse(blueprint._secret({"ports": [{}], "tags": [False, False]}, "tags"))
        self.assertTrue(blueprint._secret({"ports": [{"ip": True}]}, "ports"))
        got = self.one(change("docker_container", BOX, {**BOX, "restart": "always"}, "update", before_sensitive={"restart": [False]}, after_sensitive={"env": True}))[0]
        self.assertEqual(got["changes"], [{"name": "restart", "was": "no", "will": "always"}])

    def test_the_guard(self):
        self.assertTrue(blueprint.guarded("docker_volume", "data", guarded(MAIN)))
        self.assertFalse(blueprint.guarded("docker_volume", "data", MAIN))
        self.assertFalse(blueprint.guarded("docker_container", "server", guarded(MAIN)))
        self.assertIn("another-name", check._other_disk(guarded(MAIN)))
        self.assertEqual(check._other_disk(MAIN).count("playline-reports-data"), 0)
        self.assertIn("playline-reports-db", check._other_disk(MAIN))

    def test_the_task_fits_together(self):
        self.assertEqual(SKILL["terraform"]["tasks"], ["11.T"])
        for name in ("tasks",):
            self.assertNotIn(name, SKILL["pulumi"])
        self.assertIn("11.T", [m for m in MISSIONS][[m for m in MISSIONS].index("11.4"):][:2])


def guarded(text: str) -> str:
    return swap(text, ('  name = "playline-reports-data"\n', '  name = "playline-reports-data"\n\n' + LIFECYCLE))


# The message, the line, a part of what it says, and a part of the repair
SAYS = {
    "quote": (29, "double quotes", '`"`'), "unclosed": (71, "no `}` at its end", "no partner"), "dup": (78, "two blocks with the same name", "Delete one"), "eq": (74, "the beginning of a block", "`=` is missing"),
    "open": (76, "none at its end", "same line"), "arg": (30, "no argument `imagee`", "`image`?"), "ref": (42, 'no block `resource "docker_volume" "dat"`', "letter by letter"), "attr": (42, "nothing with the name `nam`", "`name`?"),
    "novar": (68, "`var.password_priya`", '`variable "password_priya"'), "type": (65, "`postgresql_user`", "`postgresql_role`?"), "miss": (71, "`database` is missing", "`database = …`"), "block": (35, "no block `port`", "`ports`?"),
    "list": (76, "`privileges` wants a list", "square brackets"), "bare": (75, "`table` has no quotes", '`"table"`'), "value": (75, "`object_type` can't be `tables`", "`table`"), "nocfg": (0, "no `.tf` file", "-chdir=infra"),
    "noinit": (0, "**providers**", "-chdir=infra init"), "novalue": (19, "has no value", "terraform.tfvars"), "guard": (24, "`prevent_destroy`", "`forces replacement`"), "dockeroff": (24, "can't reach Docker", "Docker Desktop"),
    "password": (61, "doesn't take the password of `postgres`", "write the old one"), "stopped": (61, "Nobody answers", "docker start"), "conflict": (28, "already a container `dstry-db`", "docker rm -f dstry-db"),
    "port": (28, "uses the port 5447", "`external`"), "image": (28, "can't get this image", "`postgres:16`"), "typo": (0, "no command `aply`", "`terraform apply`?"), "colours": (42, "nothing with the name `nam`", "`name`?"),
}


class ErrorsTest(unittest.TestCase):
    def test_every_message(self):
        self.assertEqual(set(SAYS), set(MESSAGES))
        helpers.fresh_root()
        for name, (line, what, fix) in SAYS.items():
            got = pasted.read(MESSAGES[name])
            with self.subTest(name):
                self.assertEqual(got["kind"], "terraform")
                self.assertEqual(got["where"], f"`infra/main.tf`, line {line}" if line else "")
                self.assertIn(what, got["why"]["what"])
                self.assertIn(fix, got["why"]["fix"])
                self.assertEqual((got["why"]["what"] + got["why"]["fix"]).count("`") % 2, 0)
                self.assertTrue(got["how"])
                self.assertTrue([r for r in got["rows"] if r.get("flag") == "what"], got["rows"])

    def test_like_in_the_terminal(self):
        """With the line that Terraform draws on the left side, and in the middle of a plan."""
        for name in ("arg", "stopped", "conflict"):
            framed = "╷\n" + "\n".join("│ " + x for x in MESSAGES[name].strip().splitlines()) + "\n╵"
            got = pasted.read("PS C:\\x> terraform -chdir=infra apply\ndocker_volume.data: Refreshing state... [id=x]\n" + framed)
            self.assertIn(SAYS[name][1], got["why"]["what"], name)

    def test_it_opens_the_file(self):
        helpers.fresh_root()
        main_tf(MAIN)
        self.assertTrue(pasted.read(MESSAGES["attr"])["open"].endswith("/infra/main.tf:42"))

    def test_other_errors_stay_theirs(self):
        for text in ("Error: something else", "Runtime Error\n  Error: cannot do it", 'Error response from daemon: Conflict. The container name "/x" is already in use by container "9f".', "fatal: not a git repository"):
            self.assertNotEqual((pasted.read(text) or {}).get("kind"), "terraform", text)

    def test_a_terminal_that_does_not_know_it_yet(self):
        got = pasted.read("terraform : The term 'terraform' is not recognized as the name of a cmdlet, function, script file, or operable program.")
        self.assertEqual(got["kind"], "windows")
        self.assertIn("terraform", got["why"]["what"])
        self.assertIn("terraform", shellerrors.MINE)


class MissingTest(unittest.TestCase):
    """The picture and the check before everything is there."""

    def setUp(self):
        helpers.fresh_root()

    def test_the_way_there(self):
        with mock.patch.object(blueprint, "find_program", return_value=None):
            self.assertIn("step 1", blueprint.picture()["missing"])
        with mock.patch.object(blueprint, "find_program", return_value="terraform"):
            self.assertIn("no file `infra/main.tf`", blueprint.picture()["missing"])
            main_tf(MAIN)
            self.assertIn("-chdir=infra init", blueprint.picture()["missing"])

    def test_errors_in_the_picture(self):
        main_tf(MAIN)
        for name, guard in (("attr", False), ("guard", True)):
            with mock.patch.object(blueprint, "plan", return_value=blueprint.Plan(None, MESSAGES[name])):
                got = blueprint.picture()["error"]
            self.assertEqual((got["guard"], got["where"]), (guard, f"`infra/main.tf`, line {SAYS[name][0]}"))
        with mock.patch.object(blueprint, "plan", return_value=blueprint.Plan(None, "strange")):
            self.assertIn("read its last lines", blueprint.picture()["error"]["fix"])

    def test_the_page_gets_it(self):
        from datashift import game
        data = {"resource_changes": [change("docker_volume", None, DISK, "create")]}
        with mock.patch.object(game, "_require_open"), mock.patch.object(blueprint, "plan", return_value=blueprint.Plan(data, "")):
            self.assertEqual(request("POST", "/api/missions/11.T/blueprint")[1]["parts"][0]["kind"], "disk")
            self.assertEqual(request("POST", "/api/missions/11.4/blueprint")[0], 400)
            self.assertEqual(request("GET", "/api/missions/11.T/blueprint")[0], 404)
            self.assertEqual(request("POST", "/api/missions/11.T/blueprint", sec_fetch_site="cross-site")[0], 403)

    def test_the_check(self):
        with mock.patch.object(check, "find_program", return_value=None):
            self.assertIn("winget", helpers.failed(check.server(None))[0][1])
        with mock.patch.object(check, "find_program", return_value="terraform"):
            self.assertIn("step 2", helpers.failed(check.server(None))[0][1])
            main_tf(MAIN)
            with mock.patch.object(blueprint, "plan", return_value=blueprint.Plan(None, MESSAGES["ref"])):
                self.assertIn("(`infra/main.tf`, line 42)", helpers.failed(check.server(None))[0][1])
            data = {"resource_changes": [change("docker_volume", None, DISK, "create"), change("docker_container", None, BOX, "create")]}
            with mock.patch.object(blueprint, "plan", return_value=blueprint.Plan(data, "")):
                self.assertIn("the database and the user `priya` and her right to read", helpers.failed(check.server(None))[0][1])


HAS = blueprint.find_program("terraform") if not FOLDER else FOLDER


@unittest.skipUnless(os.environ.get("DATASHIFT_DOCKER") and HAS, "needs DATASHIFT_DOCKER=1 and Terraform")
class GuideTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        helpers.fresh_root()
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            cls.port = str(s.getsockname()[1])
        for p in (mock.patch.dict(os.environ, {"PATH": FOLDER + os.pathsep + os.environ["PATH"], "CHECKPOINT_DISABLE": "1"}), mock.patch.object(check, "DISK", cls.mine(check.DISK)), mock.patch.object(check, "SERVER", cls.mine(check.SERVER))):
            p.start()
            cls.addClassCleanup(p.stop)
        cls.addClassCleanup(subprocess.run, ["docker", "volume", "rm", cls.mine("playline-reports-data"), cls.mine("reports-data")], capture_output=True, timeout=60)
        cls.addClassCleanup(subprocess.run, ["docker", "rm", "-f", cls.mine("playline-reports-db"), cls.mine("reports-db")], capture_output=True, timeout=60)

    @classmethod
    def mine(cls, text: str) -> str:
        """The names and the port of this test, so that it never touches the player's own server."""
        return re.sub(r"\b(?:playline-)?(reports-d(?:b|ata))\b", lambda m: f"{ME}-{'long-' if m[0].startswith('playline') else ''}{m[1]}", text).replace("5441", cls.port)

    def write(self, text: str) -> str:
        main_tf(self.mine(text))
        return text

    def run_(self, *cmd: str, ok: bool = True) -> str:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, cwd=ROOT, input="yes\n",
                           env={**os.environ, "DATASHIFT_ROOT": str(ROOT), "PYTHONPATH": str(helpers.REPO), "PYTHONDONTWRITEBYTECODE": "1"})
        said = re.sub(r"\x1b\[[\d;]*m", "", p.stdout + p.stderr)
        self.assertEqual(p.returncode == 0, ok, said[-1500:])
        return said

    def tf(self, what: str, ok: bool = True) -> str:
        self.assertIn(f"terraform -chdir=infra {what}\n", COMMANDS)
        return self.run_("terraform", "-chdir=infra", what, ok=ok)

    def docker(self, start: str, ok: bool = True) -> str:
        """A docker command of the guide: container, then what comes after -c."""
        found = [m for c in COMMANDS if (m := re.match(r'docker exec (\S+) psql -U (\w+) -d reports -c "(.+)"\n$', c)) and f"{m[1]} {m[2]} {m[3]}".startswith(start)]
        self.assertEqual(len(found), 1, start)
        return self.run_("docker", "exec", self.mine(found[0][1]), "psql", "-U", found[0][2], "-d", "reports", "-c", found[0][3], ok=ok)

    def picture(self) -> dict:
        got = blueprint.picture()
        self.assertNotIn("choose-", json.dumps(got))
        return got

    def failing(self) -> dict:
        return dict(helpers.failed(check.server(None)))

    def test_the_whole_way(self):
        for name in ("winget install Hashicorp.Terraform\n", "terraform version\n"):
            self.assertIn(name, COMMANDS)
        # step 2
        self.run_("git", "init", "-q")
        (ROOT / "infra").mkdir()
        (ROOT / "infra/terraform.tfvars").write_text(swap(VARS, ("YOUR-PASSWORD", "choose-one-1"), ("ANOTHER-PASSWORD", "choose-two-2")), encoding="utf-8")
        text = self.write(MAIN)
        # step 3
        self.assertIn("Terraform has been successfully initialized!", self.tf("init"))
        self.assertIn("Plan: 2 to add, 0 to change, 0 to destroy.", self.tf("plan"))
        self.assertEqual([p["do"] for p in self.picture()["parts"]], ["new", "new"])
        self.assertIn("Apply complete! Resources: 2 added, 0 changed, 0 destroyed.", self.tf("apply"))
        self.assertIn("No changes.", self.tf("apply"))
        self.assertIn("are the same", self.picture()["says"]["title"])
        self.assertIn("the database and the user", list(self.failing().values())[0])
        # step 4
        text = self.write(text + "\n" + DATABASE)
        self.assertIn("1 added", self.tf("apply"))
        self.assertIn("SELECT 30", self.docker("playline-reports-db postgres CREATE"))
        text = self.write(text + "\n" + PRIYA)
        self.assertIn("Plan: 2 to add", self.tf("plan"))
        self.assertIn("2 added", self.tf("apply"))
        self.assertIn(" 30\n", self.docker("playline-reports-db priya SELECT"))
        self.assertIn("ERROR:  permission denied for table revenue", self.docker("playline-reports-db priya DELETE", ok=False))
        # step 5
        said = self.run_(sys.executable, "-X", "utf8", "-m", "datashift.tools.late_change")
        self.assertTrue(said.endswith("Can you find it?\n"))
        self.assertNotRegex(said, "INSERT|DELETE|GRANT")
        shown = next(b for b in helpers.blocks("11.T", "text") if "privileges" in b)
        self.assertIn(shown, self.tf("plan"))
        got = self.picture()
        self.assertIn("also has `DELETE` and `INSERT`", next(p["say"] for p in got["parts"] if p["kind"] == "right"))
        bad = self.failing()
        self.assertIn("`DELETE`, `INSERT`", bad["Priya can read, and nothing else"])
        self.assertIn("changed this by hand", bad[check.ALL_BUILT])
        self.assertIn("1 changed", self.tf("apply"))
        self.assertIn("No changes", self.tf("plan"))
        # step 6
        one = swap(text, ("  wait  = true\n", '  wait  = true\n  restart = "unless-stopped"\n'))
        two = swap(one, ('"playline-reports-db"', '"reports-db"'))
        three = swap(one, ('"playline-reports-data"', '"reports-data"'))
        for new, numbers, title in ((one, "Plan: 0 to add, 1 to change, 0 to destroy.", "Plan: 0 to add, 1"), (two, "Plan: 1 to add, 0 to change, 1 to destroy.", "Plan: 1 to add"), (three, "Plan: 2 to add, 0 to change, 2 to destroy.", "Stop")):
            self.write(new)
            said = self.tf("plan")
            self.assertIn(numbers, said)
            self.assertEqual("forces replacement" in said, new is not one)
            self.assertTrue(self.picture()["says"]["title"].startswith(title))
        self.assertIn("deletes data", self.failing()[check.ALL_BUILT])
        text = self.write(two)
        self.assertIn("1 added, 0 changed, 1 destroyed", self.tf("apply"))
        self.assertIn(" 30\n", self.docker("reports-db priya SELECT"))
        self.assertEqual(set(self.failing()), {check.GUARD, "Your passwords stay out of Git"})
        # step 7
        text = self.write(guarded(text))
        self.assertIn("No changes.", self.tf("apply"))
        self.write(swap(text, ('"playline-reports-data"', '"reports-data"')))
        self.assertIn("Error: Instance cannot be destroyed", self.tf("plan", ok=False))
        self.assertTrue(self.picture()["error"]["guard"])
        self.write(text)
        self.assertTrue(any(p["guard"] for p in self.picture()["parts"]))
        (ROOT / ".gitignore").write_text(IGNORE, encoding="utf-8")
        self.assertIn("choose-one-1", (ROOT / "infra/terraform.tfstate").read_text(encoding="utf-8"))
        before = {p: (p.stat().st_mtime_ns, p.stat().st_size) for p in (ROOT / "infra").rglob("*") if p.is_file()}
        rep = check.server(None)
        self.assertTrue(rep.passed, helpers.failed(rep))
        self.assertEqual({p: (p.stat().st_mtime_ns, p.stat().st_size) for p in (ROOT / "infra").rglob("*") if p.is_file()}, before)        # nothing has changed, and there's no lock
        self.assertNotIn("choose-", json.dumps(rep.to_dict()))
        self.mistakes(text)
        # the end: only without the guard
        self.assertIn("terraform -chdir=infra destroy", GUIDE)
        self.assertIn("Instance cannot be destroyed", self.run_("terraform", "-chdir=infra", "destroy", ok=False))
        self.write(two)
        self.assertIn("Destroy complete! Resources: 5 destroyed.", self.run_("terraform", "-chdir=infra", "destroy"))

    def mistakes(self, text: str) -> None:
        server = self.mine("reports-db")
        # a password in the file
        self.write(swap(text, ("password = var.priya_password", 'password = "choose-two-2"')))
        self.assertIn("goes to Git", self.failing()["Your passwords stay out of Git"])
        self.write(text)
        # a table that's newer than the right
        late_change.psql(server, "reports", "CREATE TABLE later AS SELECT 1 AS x")
        bad = self.failing()
        self.assertIn("She can't read `later`", bad["Priya can read, and nothing else"])
        self.assertIn("newer than the right", bad[check.ALL_BUILT])
        late_change.psql(server, "reports", "DROP TABLE later")
        late_change.psql(server, "reports", "DELETE FROM revenue WHERE day > '2026-11-10'")
        self.assertIn("it has 10", list(self.failing().values())[0])
        late_change.psql(server, "reports", "INSERT INTO revenue SELECT day::date, 1000 FROM generate_series(timestamp '2026-11-11', '2026-11-30', '1 day') AS day")
        late_change.psql(server, "reports", "ALTER ROLE priya SUPERUSER")
        self.assertIn("administrator", self.failing()["Priya can read, and nothing else"])
        late_change.psql(server, "reports", "ALTER ROLE priya NOSUPERUSER")
        # after a restart of the computer. And if the server is gone, the command from the explanation brings it back, with its data
        subprocess.run(["docker", "stop", server], capture_output=True, timeout=60)
        self.assertIn("Nobody answers", self.picture()["error"]["what"])
        self.assertIn("Nobody answers", list(self.failing().values())[0])
        subprocess.run(["docker", "rm", "-f", server], capture_output=True, timeout=60)
        fix = re.search(r'`terraform -chdir=infra apply \\?"(-target=\S+?)\\?"`', self.picture()["error"]["fix"])
        self.run_("terraform", "-chdir=infra", "apply", fix[1])
        rep = check.server(None)
        self.assertTrue(rep.passed, helpers.failed(rep))


if __name__ == "__main__":
    unittest.main()
