"""Task 11.T: a server out of a file. Terraform itself says if the file and the server are the same (blueprint.py), and Postgres says what Priya may do.

The check changes nothing. To see if the guard works, it asks for a plan with another name for the disk, and never runs it."""
from __future__ import annotations

import re

from .. import blueprint, tferrors
from ..paths import ROOT
from ..tools.late_change import names, psql
from .base import Report, find_program
from .git_task import git

DISK, SERVER = "playline-reports-data", "reports-db"
WANTED = {"docker_volume": "the disk", "docker_container": "the server", "postgresql_database": "the database", "postgresql_role": "the user `priya`", "postgresql_grant": "her right to read"}
ALL_BUILT = "Everything is built, and it's exactly as your file says"
GUARD = "Nobody can delete the disk by accident"
RIGHTS = """SELECT c.relname, has_table_privilege(r.oid, c.oid, 'SELECT'), array_to_string(ARRAY(SELECT p FROM unnest(ARRAY['INSERT', 'UPDATE', 'DELETE', 'TRUNCATE']) p WHERE has_table_privilege(r.oid, c.oid, p)), ' '), r.rolsuper
FROM pg_class c CROSS JOIN pg_roles r WHERE c.relkind = 'r' AND c.relnamespace = 'public'::regnamespace AND r.rolname = '{}' ORDER BY 1"""


def _other_disk(text: str) -> str:
    """The same file, but the disk has another name."""
    return re.sub(r'(?ms)(^resource\s+"docker_volume"\s+"[^"]+"\s*{.*?^\s*name\s*=\s*)("[^"\n]*"|[^\n]+)', r'\1"datashift-another-name"', text, count=1)


def _passwords() -> list[str]:
    try:
        text = (ROOT / "infra" / "terraform.tfvars").read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return []
    return [x for x in re.findall(r'(?m)^\s*\w+\s*=\s*"([^"\n]+)"', text) if len(x) > 3]


def server(ctx) -> Report:
    rep = Report()
    if not rep.check("Terraform is installed", bool(find_program("terraform")), "Install it in step 1: `winget install Hashicorp.Terraform`"):
        return rep
    if not rep.check("`infra/main.tf` is there", bool(blueprint.main_file().strip()), "Write it in step 2."):
        return rep
    p = blueprint.plan()
    readable = "Terraform can read your file, and reach your server"
    if p.data is None:
        found = tferrors.read(p.said.splitlines())
        rep.fail(readable, p.missing or (f"`{found.said[:200]}`" + (f" (`infra/{found.file}`, line {found.line})" if found.file else "") + f". {found.advice.what} {found.advice.fix}" if found
                                         else f"Terraform stops with an error. Run `{tferrors.PLAN}` to see it."))
        return rep
    rep.check(readable, True)
    planned = [r["type"] for r in p.data.get("resource_changes", []) if r.get("mode") == "managed" and r["change"]["actions"] != ["delete"]]
    missing = [words for kind, words in WANTED.items() if kind not in planned]
    if not rep.check("The disk, the server, the database, Priya and her right are all in the file", not missing, f"There's no `resource` for {' and '.join(missing)}. You write them in steps 2 and 4."):
        return rep

    parts = blueprint.parts(p.data)
    other = [x for x in parts if x["do"] != "same"]
    says = blueprint.says(parts)
    rep.check(ALL_BUILT, not other, (f"{says['title']}. {says['text']} (step 6)" if says["bad"] else f"`{other[0]['name']}`: {other[0]['say']} Look at the plan, and then run `terraform -chdir=infra apply`.") if other else "")
    has = names(p.data)
    if not {"server", "database", "person"} <= set(has):
        return rep

    real = {r["type"]: r["change"].get("before") or {} for r in p.data["resource_changes"]}
    box = real.get("docker_container", {})
    rep.check(f"The server has its short name, `{SERVER}`, and starts again by itself", has["server"] == SERVER and box.get("restart") in ("unless-stopped", "always"),
              f"It's called `{has['server']}`. Give it the name `{SERVER}` (step 6)." if has["server"] != SERVER else "After a restart of the computer, it stays off. Sam's first wish was `restart = \"unless-stopped\"` (step 6).")
    code, count = psql(has["server"], has["database"], "SELECT count(*) FROM revenue")
    kept = f"The disk is still `{DISK}`, and November's revenue is still on it"
    rep.check(kept, has.get("disk") == DISK and code == 0 and count == "30",
              f"The disk is called `{has.get('disk')}` now. It got a new name, so Terraform made a new, empty one. Give it the old name, run `apply`, and make the table `revenue` again (step 4)." if has.get("disk") != DISK
              else "There's no table `revenue` in the database. Make it with the command in step 4." if code else f"The table `revenue` should have 30 rows, and it has {count}. Delete it with `DROP TABLE revenue`, and make it again (step 4).")
    code, said = psql(has["server"], has["database"], RIGHTS.format(has["person"].replace("'", "''")))
    rows = [x.split("\t") for x in said.splitlines()] if code == 0 else []
    closed = [t for t, read, _, _ in rows if read != "t"]
    open_ = sorted({w for _, _, more, _ in rows for w in more.split()})
    rep.check("Priya can read, and nothing else", bool(rows) and not closed and not open_,
              "`priya` is an administrator, so she may do everything. Take `superuser` out of her block." if any(x[3] == "t" for x in rows)
              else f"She can also do this: {', '.join(f'`{w}`' for w in open_)}. Your file doesn't say so? Then somebody has done it by hand, and `apply` takes it away (step 5)." if open_
              else f"She can't read `{closed[0]}`. Run `apply` again: her right only counts for tables that were there at that moment (step 4)." if closed else "There's no table that she could read. Make `revenue` in step 4.")

    if _other_disk(blueprint.main_file()) != blueprint.main_file():
        stopped = blueprint.plan(_other_disk)
        rep.check(GUARD, "Instance cannot be destroyed" in stopped.said, "The game asked for a plan with another name for the disk, and Terraform would have deleted it. Put `lifecycle` with `prevent_destroy = true` into its block (step 7).")
    else:
        rep.fail(GUARD, "The game can't find the line with the `name` in the block of your disk.")

    secret = ["infra/terraform.tfvars", "infra/terraform.tfstate"]
    seen = [f for f in secret if not git("check-ignore", "-q", f)[0] or git("ls-files", "--error-unmatch", f)[0]]
    text = "\n".join(f.read_text(encoding="utf-8", errors="replace") for f in (ROOT / "infra").glob("*.tf"))
    plain = [x for x in _passwords() if f'"{x}"' in text or f"={x}" in text]
    rep.check("Your passwords stay out of Git", not seen and not plain,
              "One of your passwords stands in a `.tf` file, and this file goes to Git. Use `var.admin_password` there." if plain
              else f"Git would save {' and '.join(f'`{f}`' for f in seen)}, and your passwords are in there. Add the lines from step 2 to your `.gitignore`.")
    return rep
