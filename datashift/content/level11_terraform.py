"""Task 11.T: a small server for reports, out of a file, with Terraform. Somebody changes it by hand, and one of three small wishes would delete all data.
The player sees both in the plan, before anything happens."""
from ..checks import level11_terraform as checks
from ._md import md

TERRAFORM_TASK = {
    "id": "11.T",
    "added_later": True,
    "type": "field",
    "title": "A server out of a file",
    "skill": "Tools",
    "xp": 130,
    "coffee": 4,
    "story": [
        ("maya", "The auditors come in January. They need a small database with our revenue, and nothing else on it. Can we have the same one as last year?"),
        ("sam", "Ehm. I clicked that one together in one afternoon. Then my laptop died. I've no idea anymore which settings it had. 🙃"),
        ("lena", "So this year, we don't click. We write down what we want, and a program builds it. If the server dies, we build the same one again in a minute. In the cloud, everybody works like that."),
    ],
    "body": md("""
        In 11.2, you clicked through a page to make a user. That's fine once. But a company has hundreds of servers, disks, databases and rights. Nobody remembers who clicked what, and why.

        So teams write all of it into files, and keep them in Git. It's called **infrastructure as code**, and the tool for it is mostly **Terraform**. You don't tell it what to do. You tell it **how things should be**, and it finds out what's missing.

        Today, you build a small Postgres server for the auditors. It runs in Docker on your computer, so it costs nothing. With Amazon or Google, only the names in the file would be different. And you learn the most important habit of all: **read the plan before you say yes.**

        ## Step 1. Install Terraform

        Run this in the VS Code terminal:

        ```powershell
        winget install Hashicorp.Terraform
        ```

        *You should see* `Successfully installed` at the end. The download has about 40 MB.

        A terminal only knows programs that were there when it started. So **close VS Code and open it again**. Then ask for the version:

        ```powershell
        terraform version
        ```

        *You should see* a line like `Terraform v1.17.3`. If it says that a newer version exists, that's fine.

        ## Step 2. Write down what you want

        Make a folder `infra` in your project. The first file is for the passwords. Create `infra/terraform.tfvars`, and choose two passwords of your own:

        ```hcl
        admin_password = "YOUR-PASSWORD"
        priya_password = "ANOTHER-PASSWORD"
        ```

        **Keep the first one as it is from now on.** Postgres reads it only once, when the server starts for the first time.

        Git must never see this file. Open `.gitignore` in your project folder, and add these three lines at the end:

        ```text
        infra/.terraform/
        infra/*.tfstate*
        infra/*.tfvars
        ```

        Now the plan of the building. Create `infra/main.tf`:

        ```hcl
        terraform {
          required_providers {
            docker = {
              source  = "kreuzwerker/docker"
              version = "~> 4.7"
            }
            postgresql = {
              source  = "cyrilgdn/postgresql"
              version = "~> 1.27"
            }
          }
        }

        variable "admin_password" {
          type      = string
          sensitive = true
        }

        variable "priya_password" {
          type      = string
          sensitive = true
        }

        resource "docker_volume" "data" {
          name = "playline-reports-data"
        }

        resource "docker_container" "server" {
          name  = "playline-reports-db"
          image = "postgres:16"
          env   = ["POSTGRES_PASSWORD=${var.admin_password}"]
          wait  = true

          ports {
            internal = 5432
            external = 5441
            ip       = "127.0.0.1"
          }

          volumes {
            volume_name    = docker_volume.data.name
            container_path = "/var/lib/postgresql/data"
          }

          healthcheck {
            test     = ["CMD", "pg_isready", "-h", "127.0.0.1", "-U", "postgres"]
            interval = "2s"
            retries  = 30
          }
        }
        ```

        You know nearly all of it from `docker-compose.yml`. **How to read it:**

        - Terraform itself knows no Docker and no Postgres. For each of them, it needs a helper, a **provider**. There's one for nearly everything: Amazon, Google, Snowflake, GitHub.
        - A **variable** gets its value from outside. Terraform reads `terraform.tfvars` by itself. `sensitive` means: don't show it on the screen.
        - A **resource** is one thing that should exist. First comes its kind, and then a name that only this file uses: `docker_volume` and `data`.
        - `~> 4.7` means: version 4.7 or a newer one, but not 5. A new first number often means that old files don't work anymore.
        - The volume is the **disk**. The container is the server that uses it. If the container goes, the disk stays.
        - `docker_volume.data.name` is a **reference**: "the name of that disk". So Terraform knows that it has to build the disk first. The order in the file doesn't matter.

        ## Step 3. Plan, read, build

        First, Terraform has to get its providers. You need that only once. `-chdir=infra` says in which folder your files are, so your terminal can stay in the project folder:

        ```powershell
        terraform -chdir=infra init
        ```

        *You should see* `Terraform has been successfully initialized!`. The download has about 35 MB.

        Now ask what it would do:

        ```powershell
        terraform -chdir=infra plan
        ```

        *You should see* a long list, and this line near its end:

        ```text
        Plan: 2 to add, 0 to change, 0 to destroy.
        ```

        **How to read it:** a `+` stands in front of everything new. `(known after apply)` means that Docker decides it later. Nothing has happened yet: `plan` only looks. The line with the three numbers is the most important one, and the last number matters most.

        Two things to add: the disk and the server. That's what you want, so build it:

        ```powershell
        terraform -chdir=infra apply
        ```

        It shows the plan again, and asks. Only the word `yes` counts. *You should see:*

        ```text
        Apply complete! Resources: 2 added, 0 changed, 0 destroyed.
        ```

        Run the same command once more. *You should see* `No changes.` That's the big difference to a script: a script would build a second server, or stop with an error. Terraform compares what's there with what you want.

        This is your building plan. The game asks Terraform for it whenever you come back to this window:

        ```blueprint
        server
        ```

        **How to read it:** a dashed line means that it's only in your file. A full line means that it's really there. Press a part to see what the next `apply` would do with it.

        ## Step 4. The database, and a door for Priya

        A server is a start. Add this at the end of `infra/main.tf`:

        ```hcl
        provider "postgresql" {
          host     = "127.0.0.1"
          port     = docker_container.server.ports[0].external
          username = "postgres"
          password = var.admin_password
          sslmode  = "disable"
        }

        resource "postgresql_database" "reports" {
          name = "reports"
        }
        ```

        The first block tells the other helper where the server is, and how to log in. Run `apply` again, and read the plan before you write `yes`. *You should see* `1 added`.

        A database without data isn't worth much. This command makes a table with the revenue of November, right on the server:

        ```powershell
        docker exec playline-reports-db psql -U postgres -d reports -c "CREATE TABLE revenue AS SELECT day::date, 1000 AS revenue FROM generate_series(timestamp '2026-11-01', '2026-11-30', '1 day') AS day"
        ```

        *You should see* `SELECT 30`: thirty days are in the table. Terraform doesn't know this table, and that's right. It builds the house. The furniture is the work of your pipelines.

        **Your turn.** Priya helps the auditors, so she has to read the table, and nothing more. Write two resources:

        - **The user:** a `postgresql_role` that your file calls `priya`. It has three arguments: `name` is the text `priya`, `login` is `true`, and `password` is your second variable.
        - **Her right:** a `postgresql_grant` that your file calls `priya_reads`. It has five arguments: `database` and `role` are references to the names of your database and of your role, `schema` is the text `public`, `object_type` is the text `table`, and `privileges` is a list with one text: `SELECT`.

        Use references for `database` and `role`, and not the texts `reports` and `priya`. Only then does Terraform know what it has to build first.

        Run `plan`, and then `apply`. *You should see* `2 added`. Now try Priya's door:

        ```powershell
        docker exec playline-reports-db psql -U priya -d reports -c "SELECT count(*) FROM revenue"
        ```

        *You should see* `30`. And the door that should stay closed:

        ```powershell
        docker exec playline-reports-db psql -U priya -d reports -c "DELETE FROM revenue"
        ```

        *You should see* `ERROR:  permission denied for table revenue`. That's the right answer.

        ## Step 5. Who was here last night?

        Files are nice, but people still have hands. Run this. Somebody will change something on your server, and won't tell you what:

        ```
        python -m datashift.tools.late_change
        ```

        *You should see* `Can you find it?` at the end. In your file, nothing has changed. So ask Terraform:

        ```powershell
        terraform -chdir=infra plan
        ```

        *You should see* this part in the plan:

        ```text
          ~ resource "postgresql_grant" "priya_reads" {
                id                = "priya_reports_public_table"
              ~ privileges        = [
                  - "DELETE",
                  - "INSERT",
        ```

        **How to read it:** a `~` means "would be changed", and a `-` means "would be taken away". So somebody has given Priya the rights `DELETE` and `INSERT`, and `apply` would take them away again. Come back to the picture in step 3: it shows the same.

        This difference between file and reality has a name: **drift**. There are always two ways out. If the change was wrong, run `apply`. If it was right, write it into the file, so that everybody can see it.

        Here, it was wrong. Run `apply`. *You should see* `1 changed`.

        ## Step 6. Three small wishes

        Sam has looked at your file, and writes:

        1. After a restart of the computer, the server stays off. Can you add `restart = "unless-stopped"` below `wait`?
        2. The names are so long. Can the server be `reports-db`?
        3. And the disk `reports-data`? Only names, nothing dangerous. 😊

        Three wishes, and each one is a change in a single line. **Try them one after the other.** Change the line, save, and run only `plan`, not `apply`. Look for three things: the sign in front of the resource, the words `forces replacement`, and the three numbers in the last line.

        | wish | what the plan says | what happens |
        |---|---|---|
        | 1 | `~`, `0 to destroy` | the server gets the new rule, and goes on working |
        | 2 | `-/+`, `forces replacement`, `1 to destroy` | the server goes, and a new one comes. The data is on the disk, so it stays |
        | 3 | `-/+` twice, `2 to destroy` | … |

        What happens in the third one? Look at your picture in step 3 before you decide. The plan only counts two things, but the picture also shows what's **on** the disk.

        **Your turn.** Sam gets two of his wishes. Give the disk its old name again, and run `apply` for the other two. *You should see* `1 added, 0 changed, 1 destroyed`. Then see for yourself that nothing is lost. The server has its new name now:

        ```powershell
        docker exec reports-db psql -U priya -d reports -c "SELECT count(*) FROM revenue"
        ```

        *You should see* `30`, like before.

        ## Step 7. A guard for the disk

        You've read the plan today. But will everybody do that, on a Friday at 17:55? Put a guard into the block of the disk, below its name:

        ```hcl
          lifecycle {
            prevent_destroy = true
          }
        ```

        Run `apply`. *You should see* `No changes.`: the guard is a rule for Terraform, and not for Docker. Now try wish 3 again, only with `plan`. *You should see:*

        ```text
        Error: Instance cannot be destroyed
        ```

        **This error is good.** Give the disk its old name back, and save.

        One last look, at something that many teams learn too late. Terraform remembers what it has built in the file `infra/terraform.tfstate`: its **state**. Open it, and search for your admin password with **Ctrl+F**. There it is, in plain text. `sensitive` hides it on the screen, and nowhere else. That's why this file is in your `.gitignore`. In a company, it lies in a protected place that the whole team shares, for example in an S3 bucket.

        Then answer the question, and run the checks.

        **Do you want to get rid of the server later?** After the checks, take the guard out of the file, and run `terraform -chdir=infra destroy`. It deletes everything that Terraform has built here, and nothing else.
    """),
    "objectives": [
        "**Steps 1 to 3:** Terraform has built the disk and the server.",
        "**Step 4:** Priya can read the table `revenue`, and she can't change anything.",
        "**Step 5:** nobody has changed anything by hand: `plan` says `No changes`.",
        "**Step 6:** the server is called `reports-db`, and starts again by itself. The disk and its data are still there.",
        "**Step 7:** the disk has a guard, and your passwords stay out of Git.",
    ],
    "check": checks.server,
    "questions": [
        {"id": "plan", "q": "A colleague changes one line, \"only a new name for the database\". The plan ends with `1 to add, 0 to change, 1 to destroy`. What does it mean?",
         "options": ["The database gets the new name, and the old name is deleted", "Terraform makes a copy first, and deletes the old one afterwards",
                     "The database is deleted, and there's a new, empty one", "The two numbers are equal, so nothing really changes"],
         "answer": 2,
         "explain": "Terraform moves no data. When something can't be changed in its place, it's deleted and built again. For a server without data, that's fine. For a disk or a database, it's an accident.",
         "nudge": "What would have happened to the 30 rows with Sam's third wish?"},
        {"id": "drift", "q": "At night, somebody opened a port by hand, so that the shop works again. It was the right decision. What do you do in the morning?",
         "options": ["Write the change into the file, so that the plan says `No changes`", "Run `apply`, so that everything is like in the file again",
                     "Nothing. The shop works, so nobody should touch it", "Delete the state, so that Terraform forgets the old port"],
         "answer": 0,
         "explain": "`apply` would close the port again, and the shop would stop. If you do nothing, the same happens with the next `apply` of a colleague who knows nothing about it.",
         "nudge": "What does the next `apply` do with everything that isn't in the file?"},
        {"id": "state", "q": "Your variable is `sensitive`, and the password isn't in `main.tf`. Where can somebody still find it?",
         "options": ["Nowhere: that's what `sensitive` is for", "In the output of `terraform plan`", "In `.terraform.lock.hcl`, together with the versions", "In `terraform.tfstate`, as plain text"],
         "answer": 3,
         "explain": "The state knows every detail of what's there, also the secret ones. So it never goes to Git, and only few people may read it. The lock file is harmless: it belongs into Git, so that everybody uses the same providers.",
         "nudge": "Which file have you just opened?"},
    ],
    "hints": [
        {"cost": 1, "text": "These are the two resources of step 4:\n\n```hcl\nresource \"postgresql_role\" \"priya\" {\n  name     = \"priya\"\n  login    = true\n  password = var.priya_password\n}\n\nresource \"postgresql_grant\" \"priya_reads\" {\n  database    = postgresql_database.reports.name\n  role        = postgresql_role.priya.name\n  schema      = \"public\"\n  object_type = \"table\"\n  privileges  = [\"SELECT\"]\n}\n```"},
    ],
    "codex": {"title": "Terraform: read the plan", "text": md("""
        **Infrastructure as code** means: servers, databases and rights stand in files, the files are in Git, and a program builds what they say.

        | command | what it does |
        |---|---|
        | `terraform init` | gets the providers, once for each project |
        | `terraform plan` | says what would happen, and changes nothing |
        | `terraform apply` | shows the plan, asks, and does it |
        | `terraform destroy` | deletes everything that it has built |

        **The signs in a plan:** `+` is new, `~` is changed in its place, `-` is deleted, and `-/+` is deleted and built again. Look for `forces replacement`: this line is the reason.

        - **State:** the file where Terraform remembers what it has built. It has passwords in it, so it never goes to Git. A team shares it in a protected place, and a lock makes sure that only one person works at a time.
        - **Drift:** the reality isn't like the file anymore, because somebody has changed something by hand.
        - **Reference:** `docker_volume.data.name` is better than a text, because Terraform learns the order from it.
        - **`prevent_destroy`:** a guard for everything with data in it.

        **At work:** you change the file on a branch, and a robot writes the plan under your pull request. A colleague reads it, and `apply` only runs after the merge. **OpenTofu** is a free sister of Terraform with the same files. **CloudFormation** does the same only for Amazon.
    """)},
    "debrief": [
        ("maya", "The auditors have their server, and I even got a page that says how it was built. They were almost disappointed. 😄"),
        ("sam", "So my \"only names\" would have deleted the whole month? I'll never say \"nothing dangerous\" again."),
        ("lena", "The plan told you everything. You only had to read it. That's the difference between people who use Terraform and people you can give the keys to."),
    ],
}
