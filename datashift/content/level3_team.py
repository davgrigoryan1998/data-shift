"""Task 3.G: Sam and the player change the same file. A refused push, a conflict, a clean merge that's wrong anyway, and a commit that seems to be lost.
The repository is made for this task, and it lives next to the game. So nothing can happen to the player's own work."""
from ..checks import level3_team as checks
from ._md import md

TEAM_TASK = {
    "id": "3.G",
    "added_later": True,
    "type": "field",
    "title": "Two people, one file",
    "skill": "Tools",
    "xp": 100,
    "coffee": 4,
    "story": [
        ("daniel", "Our own test players are in the night report again. Last week, we celebrated a big evening in Malta. It was Jonas, with play money. 🎲"),
        ("sam", "Cancelled bets are in there, too. I'm working on that right now!"),
        ("lena", "Then you're both in the same file today. That's normal. Everybody is afraid of merge conflicts, but they're only a question: *you both changed this line, so what do you want?* I'll show you how to answer it."),
    ],
    "body": md("""
        So far, you were alone in your Git repository. In a team, somebody else has always changed something since yesterday. In this task, you work with Sam on the **night report**, a small repository of its own.

        You'll get stuck four times, on purpose. These are the four moments that scare people most: a push is refused, a merge has a conflict, a merge works but the numbers are wrong, and a commit is gone. All of them come up in interviews, too.

        **Nothing can break here.** The night report has nothing to do with your own project. If you want to start from the beginning, there's a command for that at the end.

        ## Step 1. Get your copy

        Open the VS Code terminal in the project folder of the game (`data-shift`), with `(.venv)` at the start of the line. This little program makes the repository, and a copy of it for you:

        ```
        python -m datashift.tools.team_repo
        ```

        *You should see:*

        ```
        Done.
          night-report/          your copy, in C:\\Users\\…\\projects
          data/night-report.git  the shared repository. At work, that's GitHub
        ```

        Every repository in a team exists more than once. There's a **shared** one, mostly on GitHub or GitLab, and everybody has a full copy on their own computer. Git calls the shared one `origin`. Here, it's only a folder, so you don't need an account. But Git works with it exactly like with GitHub.

        Now open your copy in a **second** VS Code window: **File → New Window**, then **File → Open Folder**. Choose `night-report`. It's **next to** `data-shift`, not in it. In this window, open a terminal: **Terminal → New Terminal**.

        *You should see* a line that ends with `night-report>`. **From now on, all commands run here**, except for one in step 5.

        Look at what the report says today, and who has worked on it:

        ```
        python report.py
        git log --oneline
        ```

        *You should see* one table, and three commits:

        ```
        --- revenue.sql
                 country            bets         revenue
                   Malta             128        1,035.90
                 Estonia             101          303.50
                 Finland             101          251.90
                 Ireland              70          175.10
        Revenue in all: 1,766.40 euros

        2e94a17 Add revenue by country
        931a319 Print every query as a table
        5520540 Start the night report
        ```

        The numbers and letters at the start of a commit are its name. Yours are different from the ones in this guide.

        ## Step 2. Your change, and a push that's refused

        Daniel wants two things: no test players, and a new column that shows how much money the players have bet. Open `queries/revenue.sql`, and add these two lines:

        - Under `FROM bets`: `    WHERE is_test = 0`
        - Under `count(*) AS bets,`: `    sum(stake) AS staked,`

        Save the file. Run the report, and look at your change before you commit it:

        ```
        python report.py
        git diff
        ```

        *You should see* `Revenue in all: 1,023.40 euros`, and two green lines with a `+`. If the text stops with a `:` or `(END)` at the bottom, press `q`.

        ```
        git commit -am "Leave out test players"
        ```

        *You should see* `1 file changed, 2 insertions(+)`. `-am` is `-a` and `-m` together: take all files that Git already knows, and use this message.

        Your commit is only on your computer. `git push` sends it to the shared repository:

        ```
        git push
        ```

        *You should see* that Git says no:

        ```
         ! [rejected]        main -> main (fetch first)
        error: failed to push some refs to '…/data/night-report.git'
        hint: Updates were rejected because the remote contains work that you do not
        hint: have locally.
        ```

        **How to read it:** the important words are `rejected` and `fetch first`. Sam was faster. The shared repository has a commit that you don't have, and Git doesn't want to throw it away. Nothing is broken, and your commit is still there.

        On the internet, you'll find the advice to use `git push --force` now. **Don't.** It replaces everything on the other side with your copy, and Sam's work would be gone.

        ## Step 3. What did Sam do, and why?

        `git fetch` brings the news from the shared repository. It doesn't change any of your files, so you can always run it:

        ```
        git fetch
        git log --oneline HEAD..origin/main
        ```

        *You should see* one commit: `Don't count cancelled bets`.

        **How to read it:** `HEAD` is where you are, and `origin/main` is the `main` of the shared repository. `A..B` means: what does B have that A doesn't have?

        Here are both copies in one picture. It shows your real repository, and it follows you while you work:

        ```team
        own
        ```

        Read Sam's change **before** you merge it. Studies about conflicts say the same as Lena: the hard part isn't Git. It's to understand what the other person wanted.

        ```
        git show origin/main
        ```

        *You should see* who did it, the message, and two green lines: Sam leaves out cancelled bets, and adds a column `players`. You've both added a line **in the same two places**.

        Now bring both changes together:

        ```
        git merge origin/main
        ```

        *You should see:*

        ```
        Auto-merging queries/revenue.sql
        CONFLICT (content): Merge conflict in queries/revenue.sql
        Automatic merge failed; fix conflicts and then commit the result.
        ```

        That's a **merge conflict**. "Failed" sounds bad, but Git has only stopped in the middle, and waits for you.

        If you don't want to go on now, `git merge --abort` takes you back to the moment before the merge. It's good to know that there's always a way out.

        ## Step 4. Answer the question

        `git status` always tells you where you are. You need the lines under `Unmerged paths`:

        ```
        git status
        ```

        *You should see* `both modified: queries/revenue.sql`. Open this file. Git has written both versions into it, with marks around them:

        ```sql
            FROM bets
        <<<<<<< HEAD
            WHERE is_test = 0
        =======
            WHERE status <> 'cancelled'
        >>>>>>> origin/main
        )
        ```

        | mark | what it means |
        |---|---|
        | `<<<<<<< HEAD` | from here on, it's **your** version |
        | `=======` | the line between the two |
        | `>>>>>>> origin/main` | until here, it was the version of **the other side** |

        VS Code shows small links above every place, for example **Accept Current Change** (yours), **Accept Incoming Change** (Sam's) and **Accept Both Changes**. They only save you some typing. They don't think for you.

        There are two places in this file. Ask the same question both times: *what did we both want?*

        - **The place with `WHERE`:** Daniel wants no test players, and Sam wants no cancelled bets. So both rules have to be there. But if you accept both lines, there are two `WHERE`, and that isn't SQL. This place needs a new text that neither of you has written.
        - **The place with the columns:** `staked` and `players` don't disturb each other. Here, you can keep both lines.

        Remove all lines with marks, and save the file. Then test it. A file without marks isn't automatically right:

        ```
        python report.py
        ```

        *You should see* `Revenue in all: 831.40 euros`, and a table with the columns `staked` **and** `players`.

        **If it's another number:** 1,023.40 means that Sam's rule is lost, and with 1,574.40, yours is. `syntax error` mostly means that there's still a mark in the file, or a second `WHERE`.

        Now tell Git that this file is ready, finish the merge, and push:

        ```
        git add queries/revenue.sql
        git commit --no-edit
        git push
        ```

        *You should see* `Merge remote-tracking branch 'origin/main'`, and at the end a line with `main -> main`, without `rejected`.

        `--no-edit` takes the message that Git has already written. Without it, Git opens an editor for it. If you're ever in a strange screen with `~` at the start of the lines, that's Vim: press `Esc`, type `:wq`, and press Enter.

        Look at the picture in step 3 again: two lines have become one, and both commits are still there.

        ## Step 5. No conflict, but wrong anyway

        Maya wants one more table: the revenue of each game. Create the file `queries/by_game.sql`. It has two columns, `game` and `revenue`, and it follows the same two rules: no test players, and no cancelled bets. Your `revenue.sql` shows you how.

        ```
        python report.py
        git add queries/by_game.sql
        git commit -m "Add revenue by game"
        ```

        *You should see* two tables now, and **both** say `Revenue in all: 831.40 euros`. They have to: it's the same money, only in other groups.

        While you were working, Sam was busy, too. In the **first** window, the one of `data-shift`, run this. It plays Sam's part:

        ```
        python -m datashift.tools.team_repo sam
        ```

        *You should see* `Sam has pushed a change: "Save all money in cents"`.

        Back in the window of `night-report`, you want to push, but now you know that you should first look for news. `git pull` is `git fetch` and `git merge` in one command:

        ```
        git pull --no-edit
        ```

        *You should see* `Merge made by the 'ort' strategy.` and two files that Sam has changed. There's no conflict: Sam was in `bets.csv` and `revenue.sql`, and you were in `by_game.sql`.

        So is everything fine? Run the report before you push:

        ```
        python report.py
        ```

        Compare the two lines with `Revenue in all`. One of them is wrong now, and Git didn't say a word. **Git compares lines. It doesn't know what they mean.** The amounts in `bets.csv` are cents now. Sam has repaired every query that was there. But yours wasn't there yet, so Sam couldn't know about it.

        This is called a **semantic conflict**, and it's more dangerous than the one with the marks, because nobody stops you. In real teams, tests that run after every merge find it. You build them in Level 10.

        Look at how Sam has done it in `revenue.sql`, and repair your file in the same way. When both sums are the same again:

        ```
        git commit -am "Show euros in revenue by game"
        git push
        ```

        ## Step 6. A commit that's gone

        One last table, for Maya's newsletter. Create `queries/top_wins.sql` with this text:

        ```sql
        SELECT player_id, game, payout / 100.0 AS win
        FROM bets
        WHERE is_test = 0
        ORDER BY payout DESC, bet_id
        LIMIT 5;
        ```

        ```
        git add queries/top_wins.sql
        git commit -m "Add the biggest wins"
        ```

        Then somebody tells you that Maya doesn't need it anymore. So you throw your last commit away. `HEAD~1` means "one commit before this one":

        ```
        git reset --hard HEAD~1
        git log --oneline -3
        ```

        *You should see* `HEAD is now at …`, and `Add the biggest wins` isn't in the list anymore. The file is gone from the folder, too.

        And now Maya writes: "Where's my table? The newsletter goes out in ten minutes!" 😱

        Git throws almost nothing away. It keeps a diary of every place where you've been, the **reflog**:

        ```
        git reflog -5
        ```

        *You should see* lines like these:

        ```
        48642ea HEAD@{0}: reset: moving to HEAD~1
        791642a HEAD@{1}: commit: Add the biggest wins
        48642ea HEAD@{2}: commit: Show euros in revenue by game
        ```

        **How to read it:** the newest line is at the top. The second one is your lost commit, and its name is at the start of the line. Copy the name from **your** terminal, and merge it. Then push:

        ```
        git merge 791642a
        git push
        ```

        *You should see* `Fast-forward`, and the file is back.

        The reflog only knows **commits**. A change that you never committed is really gone after `git reset --hard`. So commit often, also when something is only half ready. And after a push, don't use `reset` for a commit that others already have: `git revert` makes a new commit that takes the old one back.

        ## Step 7. Words that you'll hear in a team

        There's nothing to do here. But these come up at work and in interviews:

        | word | what it's for |
        |---|---|
        | `git stash` | You have changes that aren't ready, and Git says `would be overwritten by merge`. This puts them into a drawer. `git stash pop` takes them out again. |
        | `git rebase` | The other way to bring two lines together. It takes your commits and writes them **again**, after the ones of the others. The history is one straight line, but your commits get new names. |
        | `git pull --rebase` | A pull that does this instead of a merge. Many teams like it, because there are fewer merge commits. |
        | `--force-with-lease` | After a rebase of **your own** branch, a normal push is refused. This one overwrites it, but only if nobody else has pushed in the meantime. |

        One rule is enough for the start: **only rebase commits that nobody else has.** Never do it with `main`.

        And how do you get fewer conflicts? Small changes, a pull every morning, and a word in the chat: "I'm in `revenue.sql` today."

        **Do you want to start from the beginning?** Close the window of `night-report`, and run `python -m datashift.tools.team_repo again` in `data-shift`. Your old folder only gets another name.
    """),
    "objectives": [
        "**Step 2:** your own change of `queries/revenue.sql` is in a commit.",
        "**Step 4:** the shared `revenue.sql` has both rules and both new columns, and Sam's commit is still there.",
        "**Step 5:** `queries/by_game.sql` shows euros, although Git saw no conflict.",
        "**Step 6:** `queries/top_wins.sql` is back.",
        "Everything is pushed: your copy and the shared repository are the same.",
    ],
    "check": checks.team_repo,
    "questions": [
        {"id": "both", "q": "In the place with the two `WHERE` lines, you click **Accept Current Change**. The marks are gone, the report runs, and you push. What happens?",
         "options": ["Git refuses the push, because Sam's line is missing and the merge isn't complete",
                     "Cancelled bets count again, and nobody gets an error. Sam's commit is still in the history",
                     "Nothing bad: Git adds Sam's line again with the next pull",
                     "Sam's commit disappears from the history, so everybody can see that something is wrong"],
         "answer": 1,
         "explain": "That's why it's so dangerous. For Git, the merge is done, and Sam's commit is in it. In the history, everything looks fine, but the rule isn't in the file anymore.",
         "nudge": "Does Git know what a `WHERE` is? Think of the number 1,023.40."},
        {"id": "clean", "q": "Why didn't Git see a conflict in step 5?",
         "options": ["Because `git pull` doesn't look for conflicts, and `git merge` does",
                     "Because Sam's commit was older than yours",
                     "You had changed different files, and Git doesn't know that one of them needs the other",
                     "Because numbers in a CSV file are never a conflict"],
         "answer": 2,
         "explain": "Git only asks: did both of you touch the same lines? That `by_game.sql` needs euros from `bets.csv` is a meaning, and only people and tests know it.",
         "nudge": "What does Git compare?"},
        {"id": "gone", "q": "An interview question: \"You ran `git reset --hard`, and now this morning's work is missing. What do you do?\"",
         "options": ["I look for the commit in `git reflog`, and merge it again. What I hadn't committed is lost",
                     "`git pull` brings all of it back, because the shared repository has a copy of everything",
                     "Nothing helps anymore: `--hard` deletes the commits immediately",
                     "`git revert HEAD` takes the reset back"],
         "answer": 0,
         "explain": "Good answers name both parts: commits stay for weeks, also when no branch has them anymore. But changes without a commit were never in Git.",
         "nudge": "You've just done it in step 6."},
        {"id": "force", "q": "Sam has rebased the branch `main` and wants to push it with `--force`. \"It's only so that the history looks nicer.\" What do you say?",
         "options": ["Good idea: a straight history is much easier to read for everybody",
                     "Please don't: our copies wouldn't fit together with it anymore",
                     "Only with `--force-with-lease`, then it's safe for everybody",
                     "First, all of us have to delete our branches"],
         "answer": 1,
         "explain": "A rebase writes new commits. In your own branch, that's fine. But others build on `main`, and their next pull would bring every old commit back a second time. `--force-with-lease` only protects commits that Sam hasn't seen yet.",
         "nudge": "Who else has these commits on their computer?"},
    ],
    "hints": [
        {"cost": 1, "text": "The first part of `queries/revenue.sql`, when both rules are in it:\n\n```sql\nWITH counted AS (\n    SELECT *\n    FROM bets\n    WHERE is_test = 0\n      AND status <> 'cancelled'\n)\n```"},
        {"cost": 1, "text": "`queries/by_game.sql`, as it should be at the end of step 5:\n\n```sql\nSELECT\n    game,\n    sum(stake - payout) / 100.0 AS revenue\nFROM bets\nWHERE is_test = 0\n  AND status <> 'cancelled'\nGROUP BY game\nORDER BY revenue DESC;\n```"},
    ],
    "codex": {"title": "Git in a team", "text": md("""
        **Every morning, and before every push:** `git fetch` brings the news and changes nothing. `git pull` also merges it.

        **A conflict** means that two people have changed the same lines. Git stops, and asks you:

        1. `git status` shows the files, and `git show origin/main` shows what the other side did, and why.
        2. Write what **both** wanted. Remove `<<<<<<<`, `=======` and `>>>>>>>`.
        3. **Test it.** Then `git add`, `git commit --no-edit`, `git push`.

        The way out is `git merge --abort`.

        **No conflict doesn't mean that it's right.** Git compares lines, not meanings. Somebody renames a column, and somebody else uses the old name in a new file: Git is happy with it, but your pipeline isn't. So let tests run after every merge.

        **Lost commits** are in `git reflog`. By default, Git keeps them for at least 30 days. Changes that were never committed are lost.

        **Merge or rebase?** A merge keeps both lines and connects them. A rebase writes your commits again, after the others. Rebase only what nobody else has. Nobody uses `--force` on `main`.
    """)},
    "debrief": [
        ("maya", "The newsletter is out. Five big wins, all in euros! What was the problem? You were so quiet. 😄"),
        ("sam", "I've repaired all queries, I promise! All that were there…"),
        ("lena", "And that's nobody's fault. You didn't choose one side, you read what Sam wanted. And you ran the report again after a merge that looked perfect. That's what I look for when I work with somebody new."),
    ],
}
