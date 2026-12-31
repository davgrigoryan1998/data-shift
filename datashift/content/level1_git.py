"""Task 1.G: Git, from the first commit to a merged branch. It comes when there's real work to save (after 1.S3)."""
from ..checks import git_task as checks
from ._md import md

GIT_TASK = {
    "id": "1.G",
    "added_later": True,
    "type": "field",
    "title": "Save your work with Git",
    "skill": "Tools",
    "xp": 60,
    "coffee": 3,
    "story": [
        ("sam", "I deleted the wrong file yesterday. Ten seconds later it was back 😌 Git keeps every version I save in it. How about your generator and your reports?"),
        ("maya", "A small thing: could I see our bets by country? It's only an idea. Maybe we'll keep it, maybe we won't."),
        ("lena", "Good moment to learn both. First save the work that's finished. Then try Maya's idea on a **branch**, where it can't break anything."),
    ],
    "body": md("""
        When you press **Ctrl+S**, the new version of a file replaces the old one, and the old one is gone. A **commit** is different: it's a saved version of your work, with a message, and Git keeps every one of them.

        On the way into the history, your work goes through three places:

        | Place | What it is | How your work gets there |
        |---|---|---|
        | **Your folder** | The files you see in VS Code | You save a file |
        | **The staging area** | What you've chosen for the next commit | `git add` |
        | **The history** | All commits, from the first one to today | `git commit` |

        **Where:** run all commands of this task in the VS Code terminal, in the project folder (the line starts with `PS C:\\Users\\…\\data-shift>`). It doesn't matter if `(.venv)` is there or not.

        ## Step 1. Does Git know who you are?

        Every commit says who made it. Ask Git which name and email it has for you:

        ```
        git config user.name
        git config user.email
        ```

        *You should see* your name, then your email. **If you see nothing,** tell Git once, with your own name and email between the quotes:

        ```
        git config --global user.name "Your Name"
        git config --global user.email "you@example.com"
        ```

        If your code goes to a public place like GitHub, everybody can read this email. GitHub can give you a private address for this: look at **Settings → Emails** there.

        ## Step 2. What isn't saved yet?

        ```
        git status
        ```

        You know this command from task 1.2. *You should see* something like this:

        ```
        On branch main
        Untracked files:
          (use "git add <file>..." to include in what will be committed)
                docker-compose.yml
                generator/
                practice/
                sql/
        ```

        - **On branch …** is the line of work you're on now. In many projects it's called `main`. Yours can have another name, and that's fine. In this task we call it your **main line**.
        - **Untracked files** are files that Git has never saved. All your work from Level 1 is there. If you see other files too, leave them for now.

        ## Step 3. Your first commit

        Choose what to save:

        ```
        git add docker-compose.yml generator practice sql
        ```

        Leave out what you don't have: without Docker (Plan B) there's no `docker-compose.yml`, and you may not have the folder `practice`. You may also see `warning: … LF will be replaced by CRLF`. That's harmless: Windows and Linux end a line of text in different ways, and Git converts it for you.

        Now look before you save. This is the most important habit in Git:

        ```
        git status
        ```

        *You should see* your files under `Changes to be committed`. **`.env` must not be there**, because it has your password in it. That's also why you named the files: `git add .` would add everything, and that's how passwords end up online.

        Everything right? Then save it:

        ```
        git commit -m "Add the database, the data generator and my first reports"
        ```

        The text after `-m` is the **message**. It says what this commit does, for the person who reads it in a year. That's often you. *You should see* a line like `7 files changed` (your number can be different).

        ## Step 4. Break something and get it back

        Open `sql/1.S2_bets_by_status.sql` in VS Code, delete **everything** in it, and press Ctrl+S. Without Git, your report would be gone now. Ask Git what changed:

        ```
        git diff
        ```

        *You should see* your old query with a `-` in front of every line. `-` means "this line was removed", and `+` means "this line is new". If the text doesn't fit on the screen, Git waits: press **q** to leave.

        Now bring it back:

        ```
        git restore sql/1.S2_bets_by_status.sql
        ```

        Look at the file in VS Code: your query is there again. Be careful with this command. It throws away everything you changed since your last commit, and *that* can't be undone. So always look at `git diff` first.

        ## Step 5. Try Maya's idea on a branch

        A **branch** is a second line of work. You can try something there, and your main line stays exactly as it is. Create one and go to it:

        ```
        git switch -c try/bets-by-country
        ```

        *You should see:* `Switched to a new branch 'try/bets-by-country'`. The `-c` means "create it".

        Create the file `sql/1.G_bets_by_country.sql` in VS Code and paste this:

        ```sql
        SELECT p.country, count(*) AS bets, round(sum(b.stake), 2) AS total_stake
        FROM bets b
        JOIN players p ON p.player_id = b.player_id
        GROUP BY p.country
        ORDER BY total_stake DESC;
        ```

        Save it, and run it once in DBeaver too. *You should see* one row for each of the 8 countries. Then save it in Git, the same way as before, but now on the branch:

        ```
        git add sql/1.G_bets_by_country.sql
        git commit -m "Add a report of bets by country"
        ```

        ## Step 6. Go back, and watch the file disappear

        ```
        git switch -
        ```

        The `-` means "the branch where I was before". Now look at the `sql` folder in VS Code: **the new report isn't there.** Don't worry, it's safe in the commit on your branch. Your main line looks exactly as it did before Maya's idea. If she had said no, you could delete the branch now, and nothing else would change.

        ## Step 7. Maya says yes: merge it

        She likes it. **Merging** brings the commits of a branch into the line you're on:

        ```
        git merge try/bets-by-country
        ```

        *You should see* `Fast-forward` and the name of your new file. Fast-forward means that nothing else happened on your main line in the meantime, so Git only had to move it forward. Look at the `sql` folder: the report is back.

        Now read your history, newest commit first:

        ```
        git log --oneline -3
        ```

        `--oneline` means one line for each commit, and `-3` means only the last three.

        *You should see* your two commits at the top, each with a short code and your message. The branch has done its job, so you can delete it. The commits stay:

        ```
        git branch -d try/bets-by-country
        ```

        **In a team,** the merge usually happens on GitHub, with a **pull request**: you ask to merge your branch, and a colleague reads the change first. The branch and the merge are the same as here. The difference is a second pair of eyes.

        ## Step 8. Run the checks

        Press **Run checks**. The game only reads your Git history. It never changes it.

        **Make it a habit:** each time a task passes its checks, `git add` its files and commit them. For now, your commits are only on this computer. If the project has a copy on *your* GitHub, `git push` sends them there.
    """),
    "objectives": [
        "**Step 3:** your database setup, your generator and your reports are in a commit, and `.env` isn't.",
        "**Step 4:** you broke a file on purpose and got it back.",
        "**Steps 5–7:** you made `sql/1.G_bets_by_country.sql` on its own branch and merged it into your main line.",
        "**Step 8:** you've answered the questions in the steps, and all checks are green.",
    ],
    "check": checks.saved_with_git,
    "questions": [
        {"id": "staged", "q": "You ran `git add sql`, but no `git commit` yet. Where are your changes now?",
         "options": ["In the history: `git add` makes a new commit out of them",
                     "In the staging area, but not in the history yet",
                     "On GitHub, but only you can see them there",
                     "Nowhere: `git add` only checks the files for errors"],
         "answer": 1,
         "explain": "`git add` chooses, `git commit` saves. The step between them is your chance to run `git status` and see if something is there that shouldn't be, like a file with a password.",
         "nudge": "Look at the table at the top: which place does `git add` fill?"},
        {"id": "message", "q": "In six months the revenue report shows wrong numbers, and you search the history for the change that did it. Which commit message helps you most?",
         "options": ["`update`", "`more fixes, hopefully the last ones`",
                     "`Count only settled bets in the GGR report`", "`Work from Friday`"],
         "answer": 2,
         "explain": "It says **what** changed and **where**, so you can find it without opening every commit. Git already knows the date and the files, so you don't have to write those.",
         "nudge": "Which one tells you what's different after this commit?"},
        {"id": "gone", "q": "After `git switch -`, the new report disappeared from your folder. Where was it?",
         "options": ["Deleted, and `git merge` wrote it again from the staging area",
                     "In the staging area, because it was waiting for the merge",
                     "In the commit on `try/bets-by-country`: your folder always shows the branch you're on",
                     "In a hidden copy of your folder, because every branch has its own folder"],
         "answer": 2,
         "explain": "When you switch, Git changes the files in your folder to match the branch. What's in a commit is safe, even when you can't see it right now.",
         "nudge": "What did you run on the branch, just before you left it?"},
        {"id": "review", "q": "Playline has a rule: nobody commits directly to the main line. Every change comes from a branch, through a pull request. Why?",
         "options": ["Branches keep the history short, and a short history makes Git faster",
                     "A colleague can read the change before everybody uses it",
                     "Git can't save the commits of more than one person on the main line",
                     "Pull requests check by themselves that there's no password in the code"],
         "answer": 1,
         "explain": "The main line should always work, because real reports and pipelines run from it. A branch keeps your half-finished ideas away from it, and a review finds mistakes while they're still cheap.",
         "nudge": "Think of a mistake in a report that Maya already uses. When would you like to find it?"},
    ],
    "codex": {"title": "Git in daily work", "text": md("""
        **Save:** `git add <files>` chooses, `git status` lets you check, `git commit -m "what it does"` saves.

        **Look:** `git status` (what isn't saved?), `git diff` (what did I change?), `git log --oneline` (what happened?).

        **Undo:** `git restore <file>` goes back to the last commit and throws your changes away. `git restore --staged <file>` only takes a file out of the staging area.

        **Try something:** `git switch -c my-idea` → commit → `git switch -` → `git merge my-idea`. In a team, a **pull request** with a review comes before the merge.

        Small commits, one topic each, with a message that says what changes. Never commit passwords or data files.
    """)},
    "debrief": [
        ("maya", "Bets by country, exactly what I had in mind. We'll keep it."),
        ("lena", "One branch for one idea, small commits, clear messages. That's how the whole team works. And from now on, you do too."),
    ],
}
