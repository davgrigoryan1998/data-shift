"""What Terraform says when it stops, in plain words. pasted.py, blueprint.py and the check of 11.T ask here.

Terraform writes every error in the same form: a title, the place in the file, and a sentence. Often one mistake makes two errors, and the one with
"Did you mean" is the better one. The messages in tests/terraform.txt are real: they come from Terraform 1.17 and the providers of the task.
"""
from __future__ import annotations

import re
from typing import Callable, NamedTuple

from .sqlerrors import Advice

INIT = "terraform -chdir=infra init"
PLAN = "terraform -chdir=infra plan"
HOW = "Terraform always says three things: what's wrong, where it is (`on main.tf line …`), and why. It has changed nothing."
HALF = "The error came while Terraform was working. What was ready before stays, and Terraform remembers it. So after the repair, just run `apply` again."


class Problem(NamedTuple):
    said: str           # the title
    file: str
    line: int
    code: str           # the line in the file, as Terraform shows it
    body: str           # everything after the title, in one line


class Found(NamedTuple):
    said: str
    file: str
    line: int
    advice: Advice
    how: str


def problems(lines: list[str]) -> list[Problem]:
    """All errors in the text. In a terminal, Terraform draws a line on their left side."""
    rows = [re.sub(r"^\s*[│╷╵|]\s?", "", x).rstrip() for x in lines]
    starts = [i for i, x in enumerate(rows) if re.match(r"Error: \S", x)]
    out = []
    for i, end in zip(starts, [*starts[1:], len(rows)]):
        part = rows[i + 1:end]
        at = next((m for x in part if (m := re.match(r"\s*on (\S+\.tf(?:vars)?) line (\d+)", x))), None)
        code = next((m[1].strip() for x in part if at and (m := re.match(rf"\s*{at[2]}: ?(.*)$", x))), "")
        body = " ".join(x.strip() for x in part if x.strip() and not re.match(r"\s*(?:on \S+ line \d+|\d+:|with \S+,$)", x))
        # A small window breaks the title into two lines
        title = rows[i][7:]
        for x in part:
            if at or not x.strip() or re.match(r"\s*(?:on|with) ", x):
                break
            title += " " + x.strip()
        out.append(Problem(title, at[1] if at else "", int(at[2]) if at else 0, code, body))
    return out


# ---------------------------------------------------------------- one function for each kind of mistake

def _quoted(text: str) -> list[str]:
    return re.findall(r'"([^"]*)"', text)


def _mean(p: Problem) -> str:
    m = re.search(r'Did you mean "([^"]+)"', p.body)
    return m[1] if m else ""


def _argument(p: Problem) -> Advice:
    name, near = (_quoted(p.body) or [""])[0], _mean(p)
    if re.search(r"Did you mean to define a block of type", p.body):
        return Advice(f"`{name}` is a block here, not an argument.", f"Write it without the `=`: `{name} {{ … }}`.")
    return Advice(f"This block has no argument `{name}`.", f"Do you mean `{near}`?" if near else "Look for a typing mistake, and count the braces above: maybe this line stands in the wrong block.")


def _block(p: Problem) -> Advice:
    name = (_quoted(p.body) or [""])[0]
    near = {"port": "ports", "volume": "volumes", "healthchecks": "healthcheck"}.get(name) or _mean(p)         # for `port`, Terraform itself guesses `host`
    return Advice(f"There's no block `{name}` at this place.", f"Do you mean `{near}`?" if near else "Look for a typing mistake. At the top level, a file has blocks like `resource`, `variable` and `provider`.")


def _missing(p: Problem) -> Advice:
    name = (_quoted(p.body) or [""])[0]
    return Advice(f"`{name}` is missing in this block, and Terraform can't do it without.", f"Add a line `{name} = …` between the braces. Is there one already? Then compare its name letter by letter.")


def _undeclared(p: Problem) -> Advice:
    names = _quoted(p.body)
    if "input variable" in p.said:
        return Advice(f"The file uses `var.{names[0]}`, but there's no variable with this name.", f"Compare it with your `variable` blocks. Is it really new? Then it needs a block: `variable \"{names[0]}\" {{ … }}`")
    if len(names) > 1:
        return Advice(f"The file uses `{names[0]}.{names[1]}`, but there's no block `resource \"{names[0]}\" \"{names[1]}\"`.", "Compare both names letter by letter. The second one is the name that you gave the block, not the one that Docker or Postgres sees.")
    return Advice("The file uses something that nobody has defined.", "Compare the name with your blocks, letter by letter.")


def _attribute(p: Problem) -> Advice:
    name, near = (_quoted(p.body) or [""])[0], _mean(p)
    return Advice(f"This resource exists, but it has nothing with the name `{name}`.", f"Do you mean `{near}`?" if near else "Look for a typing mistake after the last point.")


def _kind(p: Problem) -> Advice:
    name = _quoted(p.body)[-1] if _quoted(p.body) else ""
    near = {"postgresql_user": "postgresql_role", "postgresql_db": "postgresql_database", "postgresql_grants": "postgresql_grant", "docker_containers": "docker_container", "docker_volumes": "docker_volume"}.get(name)
    return Advice(f"There's no kind of resource with the name `{name}`.", f"Do you mean `{near}`?" if near else "Look for a typing mistake in the first text after `resource`.")


def _value(p: Problem) -> Advice:
    m = re.search(r'attribute "([^"]+)": (.+?) required', p.body)
    if m and re.match(r"(?:set|list) of", m[2]):
        return Advice(f"`{m[1]}` wants a list, and it got a single value.", "Put it into square brackets: `[\"SELECT\"]`.")
    return Advice(f"`{m[1] if m else 'This argument'}` got the wrong kind of value" + (f": it wants {m[2]}." if m else "."), "A text needs double quotes, a number and `true` don't, and a list stands in square brackets.")


def _one_of(p: Problem) -> Advice:
    m = re.match(r"expected (\S+) to be one of \[(.+?)\], got (.*)", p.said)
    return Advice(f"`{m[1]}` can't be `{m[3]}`.", "These words are possible: " + ", ".join(f"`{x}`" for x in _quoted(m[2])) + ".")


def _bare(p: Problem) -> Advice:
    m = re.search(r"=\s*([a-z_]\w*)\s*$", p.code)
    return Advice(f"`{m[1]}` has no quotes, so Terraform looks for a resource with this name." if m else "Terraform takes a word here for the name of a resource, because it has no quotes.",
                  f"If it's a text, write `\"{m[1]}\"`." if m else "If it's a text, put it into double quotes.")


def _login(p: Problem) -> Advice:
    who = (_quoted(p.said) or ["postgres"])[0]
    return Advice(f"The server answers, but it doesn't take the password of `{who}`.",
                  "Have you changed `admin_password` after the first `apply`? Postgres reads it only once, when the disk is still empty. So write the old one into `terraform.tfvars` again.")


def _server_off(p: Problem) -> Advice:
    return Advice("Nobody answers on the port of your new server. Mostly, it's switched off, for example after a restart of the computer.",
                  "Start it: `docker start playline-reports-db`. If you've already given it a new name: `docker start reports-db`. Is it gone? Then build only the server first: `terraform -chdir=infra apply \"-target=docker_container.server\"`")


def _name_taken(p: Problem) -> Advice:
    m = re.search(r'name "/?([^"]+)" is already in use', p.said)
    name = m[1] if m else "this name"
    return Advice(f"There's already a container `{name}`, and Terraform didn't make it. So it doesn't touch it.",
                  f"Look at it first: `docker ps -a`. Is it from an earlier try, and you don't need it? Then `docker rm -f {name}`, and run `apply` again.")


def _port(p: Problem) -> Advice:
    m = re.search(r"(?:127\.0\.0\.1|0\.0\.0\.0|\]):(\d+)", p.said)
    port = m[1] if m else "this"
    return Advice(f"Another program already uses the port {port}.", "`docker ps` shows the ports of all containers. Stop the other one, or take another number for `external`, for example `5442`.")


def say(what: str, fix: str) -> Callable[[Problem], Advice]:
    return lambda p: Advice(what, fix)


DOCKER = say("Terraform can't reach Docker.", "Start **Docker Desktop**, and wait until the bottom-left corner says *Engine running*. Then do it again.")

# (a rule for the title, or for "title | body", how to read it, the advice). The first one that fits counts
RULES: list[tuple[str, str, Callable[[Problem], Advice]]] = [
    (r"^No configuration files", HOW, say("There's no `.tf` file in the folder where Terraform looks.", f"Stay in the project folder, and say where your file is: `{PLAN}`. Is it really `infra/main.tf`, and have you saved it?")),
    (r"^(?:Required plugins are not installed|Missing required provider|Inconsistent dependency lock file|missing or corrupted provider plugins|Module not installed)", HOW,
     say("Terraform needs its helpers for Docker and Postgres first. They're called **providers**.", f"Run `{INIT}` once. You need it again after every change in `required_providers`.")),
    (r"^(?:Failed to query available provider packages|Failed to install provider)", HOW,
     say("Terraform couldn't get one of the providers from the internet.", "Compare the two lines with `source` letter by letter: `kreuzwerker/docker` and `cyrilgdn/postgresql`. If they're right, look at your internet connection.")),
    (r"Single quotes are not valid", HOW, say("In Terraform, texts stand in double quotes.", "Write `\"` in the place of both `'`.")),
    (r"^Unclosed configuration block", HOW, say("This block has a `{`, but no `}` at its end.", "Go down from this line, and look which `{` has no partner. If you put the cursor next to one, VS Code marks the other one.")),
    (r"^(?:Unterminated template string|Invalid multi-line string)", HOW, say("This text begins with a `\"`, and there's none at its end.", "Close it in the same line.")),
    (r"^Duplicate (?:resource|variable|provider|required)", HOW, say("There are two blocks with the same name.", "Did you paste one twice? Delete one of them.")),
    (r"^Invalid block definition", HOW, say("Terraform takes this line for the beginning of a block.", "Is it an argument? Then the `=` is missing: `schema = \"public\"`. Is it a block? Then the `{` belongs at the end of the same line.")),
    (r"^(?:Argument or block definition required|Missing newline after argument|Missing item separator|Invalid expression|Invalid character)", HOW,
     say("Terraform can't read this line.", "Every argument has a line of its own, in the form `name = value`. Texts stand in double quotes, and lists in `[ ]`, with a comma between the values.")),
    (r"^Unsupported argument", HOW, _argument),
    (r"^Unsupported block type", HOW, _block),
    (r"^Missing required argument", HOW, _missing),
    (r"^Reference to undeclared", HOW, _undeclared),
    (r"^Unsupported attribute", HOW, _attribute),
    (r"^Invalid resource type", HOW, _kind),
    (r"^Incorrect attribute value type", HOW, _value),
    (r"^expected \S+ to be one of \[", HOW, _one_of),
    (r"^Invalid reference", HOW, _bare),
    (r"^No value for required variable", HOW, say("A variable has no value, and Terraform wasn't allowed to ask you for it.", "Write it into `infra/terraform.tfvars`: `admin_password = \"…\"`. The file needs exactly this name, and it stands next to `main.tf`.")),
    (r"^Instance cannot be destroyed", "This is no mistake of yours. It's the guard that you've built, and it works.",
     say("This plan would delete something with `prevent_destroy`, so Terraform says no.", "Look for the line in the plan with `forces replacement`: that's the change that would delete it. Take this change back. Remove the guard only if the data may really go.")),
    (r"^Error acquiring the state lock", HOW, say("Another Terraform is working on the same server at this moment.", "Is there one in a second terminal, maybe with the question `Enter a value:`? Answer it, or stop it with **Ctrl+C**.")),
    (r"(?:failed to create Docker client|Error pinging Docker server|Cannot connect to the Docker daemon|docker_engine|dockerDesktopLinuxEngine)", HOW, DOCKER),
    (r"The container name \"[^\"]+\" is already in use", HALF, _name_taken),
    (r"(?:port is already allocated|ports are not available|address already in use)", HALF, _port),
    (r"unable to (?:pull|find) image", HALF, say("Docker can't get this image.", "Look at the line with `image`: it should be `postgres:16`. If it's right, look at your internet connection.")),
    (r"password authentication failed for user", HOW, _login),
    (r"error connecting to PostgreSQL server.*(?:refused|EOF|reset|starting up)", HOW, _server_off),
    (r"(?:role|database) \"[^\"]+\" already exists", HALF, say("It's already there, and Terraform didn't make it. So it doesn't touch it.", "Did you make it by hand, with `CREATE`? Delete it, if nobody needs it, and run `apply` again.")),
    (r"(?:role|user) .*does not exist|does not exist", HALF, say("Terraform needs something that isn't there yet.", "Don't write its name as a text. Write a reference, like `postgresql_role.priya.name`. Then Terraform knows what it has to build first.")),
]
SURE = re.compile(r"^(?:" + "|".join(r[2:] if r.startswith("^(") else r[1:] for r, *_ in RULES if r.startswith("^") and not r.startswith("^(?:")) + ")")


def read(lines: list[str]) -> Found | None:
    """The error that says most. None if the text isn't from Terraform."""
    text = "\n".join(lines)
    if m := re.search(r'Terraform has no command named "([^"]+)"\.(?: Did you mean "([^"]+)"\?)?', text):
        return Found(m[0], "", 0, Advice(f"Terraform has no command `{m[1]}`.", f"Do you mean `terraform {m[2]}`?" if m[2] else "You need `init`, `plan` and `apply`."), "Terraform didn't understand the command, so nothing has happened.")
    found = problems(lines)
    if not found or not (re.search(r"\bon \S+\.tf(?:vars)? line \d+|[Tt]erraform|\bwith (?:docker|postgresql)_\w+\.", text) or any(SURE.match(p.said) for p in found)):
        return None
    found.sort(key=lambda p: "Did you mean" not in p.body)
    for p in found:
        for rule, how, advice in RULES:
            if re.search(rule, f"{p.said} | {p.body}"):
                return Found(p.said, p.file, p.line, advice(p), how)
    p = found[0]
    return Found(p.said, p.file, p.line, Advice("", ""), HOW)
