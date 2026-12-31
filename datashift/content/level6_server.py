"""Task 6.L: Linux on the command line. An old server with a full disk (tools/old_server.py) that the player repairs by hand.
It comes before the incident 6.B, because the nightly export fails in the same way: nobody notices, and the log says "done"."""
from ..checks import level6_server as checks
from ._md import md

SERVER_TASK = {
    "id": "6.L",
    "added_later": True,
    "type": "field",
    "title": "Alone on the server",
    "skill": "Tools",
    "xp": 120,
    "coffee": 4,
    "story": [
        ("maya", "The bookkeeping has had no bets for three nights. The file always came by itself, from some old server. Who looks after it?"),
        ("lena", "Nobody, and that's the problem. `reports-01` is older than our Airflow: one Linux computer, one script, and **cron** starts it every night."),
        ("sam", "I was on it a few days ago. I only looked for something, for five minutes. I'm sure it wasn't me. 😅"),
        ("lena", "It has no windows and no mouse, only a command line. Almost every server is like that, so go in and learn your way around. Look first, then change something."),
    ],
    "body": md("""
        Airflow, Spark, Kafka and most databases run on Linux. When something breaks there, you go into the computer with a terminal, and all you have is text. In this task you do that on a real, small Linux: find out why the export stopped, repair it, and leave a script that keeps it healthy.

        ## Step 1. Go into the server

        The game has prepared the server as a container. In the VS Code terminal, in the project folder:

        ```
        python -m datashift.tools.old_server
        ```

        *You should see* `reports-01 is running.`, and below it how to go in and how to come out.

        **Go in:**

        ```
        docker exec -it -u data reports-01 bash
        ```

        *You should see* that the beginning of the line has changed:

        ```
        data@reports-01:/$
        ```

        **How to read it:** you are the user `data`, on the computer `reports-01`, in the folder `/`. The `$` means: type here. From now on, this terminal talks to the server, and no longer to your own computer. At work, you'd type `ssh data@reports-01` to get to the same place, and everything after it is the same.

        **Look around.** Type these one after the other, on the server:

        ```bash
        pwd
        cd /srv/reports
        ls -l
        ```

        `pwd` says where you are, `cd` goes into a folder, and `ls -l` shows what's in it. Linux has no `C:`. There's one tree of folders, and it begins at `/`. *You should see*:

        ```
        total 8
        drwxr-xr-x 2 data data  60 Jun  8  2026 config
        -rw-r--r-- 1 data data 381 Dec 24 17:42 export.sh
        drwxr-xr-x 2 data data  60 Dec 25 00:05 incoming
        drwxr-xr-x 3 data data  80 Dec 25 20:29 logs
        drwxr-xr-x 2 data data 220 Dec 16 00:10 out
        -rwxr-xr-x 1 data data 282 Dec 22 11:20 trace.sh
        ```

        **How to read it:** at the end stand the size, the time of the last change, and the name. The strange letters at the beginning are the **rights**. The first one is `d` for a folder and `-` for a file. Then come three groups of three:

        | `-rwxr-xr-x` | Who | What they may do |
        |---|---|---|
        | `rwx` | the owner, here `data` | **r**ead it, change it (**w**rite), start it (e**x**ecute) |
        | `r-x` | the group, here also `data` | read it and start it |
        | `r-x` | everybody else on this computer | read it and start it |

        Compare `export.sh` and `trace.sh`. There's one difference that you'll need later.

        **Three keys save you most of the typing.** `Tab` completes a name that you've begun, `↑` brings back your last command, and `Ctrl+C` stops a program that doesn't end.

        ## Step 2. What does the log say?

        A program that runs at night can't show you anything. So it writes a **log**, and on Linux most of them are below `/var/log`. Show the last eight lines of this one:

        ```bash
        tail -8 /var/log/reports/export.log
        ```

        *You should see* the last nights, and they are bad ones (your dates and numbers are different):

        ```
        2026-12-22 00:10:02 done: 3910 bets
        2026-12-23 00:10:01 export for 2026-12-22
        grep: write error: No space left on device
        2026-12-23 00:10:02 done: 1044 bets
        2026-12-24 00:10:01 export for 2026-12-23
        grep: write error: No space left on device
        2026-12-24 00:10:02 done: 0 bets
        /bin/sh: 1: /srv/reports/export.sh: Permission denied
        ```

        **Write down** the three days without a good file. The first two stand after `export for`. The third one is the day after them.

        Look closely at `done: 1044 bets`. The script had an error, wrote a quarter of the bets, and said `done`. That's worse than no file, because nobody sees that something is missing.

        `No space left on device` means that a disk is full. Ask Linux about the disk with `/srv`:

        ```bash
        df -h /srv
        ```

        *You should see* `100%` below `Use%`. (`-h` is for "human": it writes `48M`, and not a long number.) The log itself is on another disk. Otherwise, it couldn't have told you anything.

        ## Step 3. Who fills the disk?

        `du` measures files and folders. Sort them by size, and take the last six. The `|` hands the result of one command to the next one. You'll see how that works in step 4:

        ```bash
        du -ah . | sort -h | tail -6
        ```

        *You should see* the largest ones at the bottom:

        ```
        1.4M	./incoming
        1.4M	./incoming/bets.csv
        22M	./logs/app
        25M	./logs/trace.log
        46M	./logs
        48M	.
        ```

        One single file takes half of the disk: `logs/trace.log`. Who writes it? You saw a script with a similar name in step 1. Read it with `cat`, and then look if it's running. `ps aux` lists all programs on the computer:

        ```bash
        cat trace.sh
        ps aux | grep trace
        ```

        *You should see* Sam's comment `ONLY FOR FIVE MINUTES!`, and after it two lines like these:

        ```
        data          31  1.2  0.0   7480  3900 ?        Ss   11:20   0:00 /bin/bash /srv/reports/trace.sh
        data         102  0.0  0.0   6528  2216 pts/0    S+   20:41   0:00 grep trace
        ```

        **How to read it:** the second column is the number of the program, its **PID**. The first line is Sam's script. It has been running since that day, and writes into the file every second. The second line is only your own `grep`, which has the word `trace` in its command.

        **First stop the program, then remove its file.** Take the number from **your** first line:

        ```bash
        kill 31
        ```

        `kill` says nothing when it has worked. Look again, and then remove the file:

        ```bash
        ps aux | grep trace
        rm logs/trace.log
        df -h /srv
        ```

        *You should see* only your own `grep` in the list, and at the end about `50%`.

        **Why in this order?** If you remove a file that a program still writes to, it only loses its name. `du` doesn't find it anymore, but `df` still says `100%`, until the program ends. Many people have searched for hours because of that.

        `rm` has no recycle bin. So before you press Enter, read the line once more, and look at a file before you remove it.

        ## Step 4. A question for the log

        Sam wanted to know which part of the app has so many errors. For that, nobody needs a new program. The app writes a log every day, and the answer is in there. The newest one is the last in the list, so put its name into a variable, and look at its first lines. `$( … )` runs the command inside, and gives you what it says. `head -3` shows the first three lines, and `wc -l` counts all of them:

        ```bash
        log=$(ls logs/app/*.log | tail -1)
        echo $log
        head -3 $log
        wc -l $log
        ```

        *You should see* the name of yesterday's file, three lines, and that there are about 14,000 of them:

        ```
        2026-12-24 00:00:00 INFO chat player=28029 message sent, request 69f36a1cfb4a
        2026-12-24 00:00:06 INFO games player=16764 round finished, request e5c561936863
        2026-12-24 00:00:12 INFO wallet player=34218 balance read, request 81dd20566738
        ```

        Between the spaces stand the day, the time, the level, and then the **part of the app**. To count the errors of each part, you put small commands into a row. The `|` between them is a **pipe**: what comes out of the left command goes into the right one.

        Press the commands from left to right, and watch what each of them does to the lines:

        ```pipe
        run cat app.log
        out 2026-12-24 18:00:06 INFO games …
        out 2026-12-24 18:00:12 ERROR wallet …
        out 2026-12-24 18:00:18 INFO chat …
        out 2026-12-24 18:00:24 ERROR login …
        out 2026-12-24 18:00:31 ERROR wallet …
        out 2026-12-24 18:00:37 WARN login …
        out 2026-12-24 18:00:43 ERROR games …
        out 2026-12-24 18:00:49 ERROR login …
        out 2026-12-24 18:00:55 ERROR wallet …
        note All lines, in the order of their time.
        run grep " ERROR "
        out 2026-12-24 18:00:12 ERROR wallet …
        out 2026-12-24 18:00:24 ERROR login …
        out 2026-12-24 18:00:31 ERROR wallet …
        out 2026-12-24 18:00:43 ERROR games …
        out 2026-12-24 18:00:49 ERROR login …
        out 2026-12-24 18:00:55 ERROR wallet …
        note Only the lines with this text stay.
        run cut -d' ' -f4
        out wallet
        out login
        out wallet
        out games
        out login
        out wallet
        note Cut each line at the spaces (-d' '), and keep the fourth piece (-f4).
        run sort
        out games
        out login
        out login
        out wallet
        out wallet
        out wallet
        note Now equal lines stand directly one below the other.
        run uniq -c
        out 1 games
        out 2 login
        out 3 wallet
        note Equal neighbours become one line, with their number in front. In SQL, that's GROUP BY with count(*).
        run sort -rn
        out 3 wallet
        out 2 login
        out 1 games
        note Sort again: by number (-n), and the largest first (-r).
        without the first sort
        out 1 wallet
        out 1 login
        out 1 wallet
        out 1 games
        out 1 login
        out 1 wallet
        wrong uniq only compares a line with the one above it. Without sort, no equal lines are neighbours, so it counts nothing.
        ```

        Now the real log:

        ```bash
        grep " ERROR " $log | cut -d' ' -f4 | sort | uniq -c | sort -rn
        ```

        *You should see* five lines with a number and a name. The first one is the answer for Sam, and for the question below. (`grep` works without `cat`: it can read the file itself. And `$log` only lives in this terminal. If you go out and in again, set it again.)

        ## Step 5. Make the export run again

        The disk has space again, so the export should work. Try it by hand, with the first of your three days:

        ```bash
        ./export.sh 2026-12-22
        ```

        *You should see* the same message as in the log of the last night:

        ```
        bash: ./export.sh: Permission denied
        ```

        So there was a second problem behind the first one. Look at the rights in `ls -l export.sh`: `-rw-r--r--`. There's no `x`, so nobody may start it. Add it, and try again:

        ```bash
        chmod +x export.sh
        ./export.sh 2026-12-22
        ```

        *You should see* a third problem:

        ```
        bash: ./export.sh: cannot execute: required file not found
        ```

        But the file is there! Look at its first line, with `cat -A`, which also shows the invisible letters:

        ```bash
        head -1 export.sh | cat -A
        ```

        *You should see* `#!/bin/bash^M$`. The first line of a script says which program runs it. The `$` is the end of the line, and that's fine. The `^M` isn't: **Windows ends a line with two invisible letters, and Linux with one.** Sam changed the script on a Windows laptop. So now Linux looks for a program that's called `bash^M`, and there isn't one.

        **Remove this letter at the end of every line.** `sed` changes text, and `-i` does it in the file itself. `s/old/new/` replaces the old text with the new one. Here, the old text is `\\r$`, a `^M` at the end of a line, and the new one is empty:

        ```bash
        sed -i 's/\\r$//' export.sh
        ./export.sh 2026-12-22
        ```

        *You should see* `done: 3858 bets`, or a similar number. It works!

        **But it still can't be trusted.** Ask it for a day that doesn't exist, and then ask Linux how it went:

        ```bash
        ./export.sh 2030-01-01
        echo $?
        ```

        *You should see* `done: 0 bets`, and `0`. Every program ends with a number, its **exit code**: `0` means "everything went well", and each other number means "something was wrong". Airflow, cron and GitHub Actions look only at this number. A Bash script goes on after a mistake, and its own number is the one of its last command. Here, that's `echo`, and `echo` always works.

        One line changes that. `sed` can also put it into the script: `2i` means "insert this as line 2". Then ask again:

        ```bash
        sed -i '2i set -euo pipefail' export.sh
        head -3 export.sh
        ./export.sh 2030-01-01
        echo $?
        ```

        *You should see* no `done` this time, and `1`. **How to read it:** `-e` stops the script at the first command that fails. `-u` stops it at a variable that doesn't exist, for example one with a typing mistake. `-o pipefail` also notices a mistake in the middle of a pipe.

        Remove the empty file from your experiment. Then make all three days again. Put **your** days into the loop. It takes one day after the other, calls it `day`, and runs everything between `do` and `done` with it. As in `$log`, the `$` gives you the value:

        ```bash
        rm out/bets_2030-01-01.csv
        for day in 2026-12-22 2026-12-23 2026-12-24; do ./export.sh $day; done
        wc -l out/*.csv
        ```

        *You should see* between 3,600 and 4,500 bets for each of the ten days.

        **One more thing.** Did you see the folder `config`? It has a key for the bank in it:

        ```bash
        ls -l config
        ```

        *You should see* `-rw-r--r--`: everybody on this server can read the key. Give all rights to the owner only. In numbers, `r` is 4, `w` is 2 and `x` is 1. So `600` is `rw-` for the owner, and nothing for all others:

        ```bash
        chmod 600 config/bank.key
        ```

        ## Step 6. Your turn: a script that cleans up

        The logs of the app still take almost half of the disk, and every day brings a new one. Lena's rule: **"Logs older than 7 days get compressed. Nobody deletes one, because we have to keep them for a year."**

        First only look. `find` searches for files by name, age or size:

        ```bash
        find logs/app -name "*.log" -mtime +7
        ```

        *You should see* 12 files. `-mtime +7` means: changed more than 7 full days ago. When a `find` shows the right files, you can let it do something with them. With `-exec gzip {} +` at its end, it gives all of them to `gzip` (the `{}` stands for the files that it has found), which makes a file about five times smaller and calls it `.log.gz`.

        **Now you:** don't type that on the server. A script belongs in Git, so write it on your own computer. In VS Code, create a folder `server` in your project, and in it `clean_logs.sh`:

        ```bash
        #!/bin/bash
        # Compresses the logs of the app that are older than 7 days. Nobody may delete them!
        set -euo pipefail
        cd /srv/reports

        # your find command, with -exec
        ```

        Why the `cd`? Cron doesn't start a script in the folder where it lies, but in the home folder of the user. There, `logs/app` doesn't exist.

        Before you save it, look at the bottom right of VS Code. Does it say **CRLF**? Those are the two invisible letters from step 5. Click it, choose **LF**, and save.

        Copy the script to the server. For that, you need a terminal on your own computer: click the **+** at the top right of the terminal, and type there:

        ```
        docker cp server/clean_logs.sh reports-01:/tmp/
        ```

        *You should see* `Successfully copied`. (With a real server, this is `scp server/clean_logs.sh data@reports-01:/tmp/`. `/tmp` is the folder for everything that isn't there for long. It's also the only way here, because `docker cp` doesn't reach the small disk of `/srv`.) Go back to the terminal of the server, and run it:

        ```bash
        cp /tmp/clean_logs.sh .
        ./clean_logs.sh
        ls -lh logs/app
        df -h /srv
        ```

        *You should see* 12 names with `.gz` at the end and 8 without, and that less than a third of the disk is used. The script itself says nothing. On Linux, that means that everything went well.

        Run it again: nothing happens, because there's nothing left to do. So cron can start it as often as it wants. And the old logs can still be read. Many commands have a brother with a `z`:

        ```bash
        zgrep -c " ERROR " logs/app/*.gz
        ```

        ## Who starts it at night?

        Look at the line that starts the export:

        ```bash
        cat /etc/cron.d/reports
        ```

        You know the five fields at the beginning from the puzzle in 6.5. After them stand the user and the command. The end is new: `>> export.log` adds everything that the script says to a file, and `2>&1` means "and its error messages, too". Without that, you'd never have seen `No space left on device`. (Your little server has no cron that's running, so you don't add a line for your script here.)

        Answer the question, and run the checks while the server is still running. After that, type `exit` to come back to your own computer. `docker stop reports-01` throws the server away.

        **Did you restart your computer in between?** Then the server is gone, too, with everything on it. Start again with step 1. You have all the commands now, so the second time takes five minutes.

        Do you have an error message that isn't in this text? [Paste it here](#error).
    """),
    "objectives": [
        "**Step 3:** the forgotten program has stopped, and the disk has space again.",
        "**Step 5:** `export.sh` runs, and it stops when something goes wrong.",
        "**Step 5:** the bookkeeping has a complete file for every day, and only the owner can read the key.",
        "**Step 6:** your script `server/clean_logs.sh` is in your project and on the server.",
        "**Step 6:** the old logs are compressed, and none is lost.",
    ],
    "check": checks.server,
    "questions": [
        {"id": "errors", "q": "Which part of the app had the most `ERROR` lines yesterday?",
         "options": ["games", "login", "wallet", "chat"],
         "answer": 2,
         "explain": "`games` has the most lines, and `login` has the most warnings. But the errors are timeouts of the wallet, and that's what Sam was looking for.",
         "nudge": "Run the whole line again. Is `grep \" ERROR \"` at its beginning, with both spaces?"},
        {"id": "deleted", "q": "You've removed a log of 30 GB. `du` doesn't find it anymore, but `df` still says that the disk is 100% full. Why?",
         "options": ["`df` only counts again at midnight, so until then it shows the old number",
                     "The file is in the recycle bin, and that's on the same disk",
                     "A program still has the file open, so the space isn't free yet",
                     "`rm` removes only the beginning of a file, and a cron job does the rest at night"],
         "answer": 2,
         "explain": "`rm` removes the name. The space comes back when nobody uses the file anymore. So stop or restart the program that writes to it.",
         "nudge": "Read \"Why in this order?\" again."},
        {"id": "cron", "q": "Your script should run every Sunday at 04:00, and its errors should be in the log, too. What comes after the time `0 4 * * 0` and the user `data`?",
         "options": ["`logs/clean_logs.sh >> /var/log/reports/clean.log 2>&1`",
                     "`/srv/reports/clean_logs.sh >> /var/log/reports/clean.log 2>&1`",
                     "`/srv/reports/clean_logs.sh 2>&1 > /var/log/reports/clean.log`",
                     "`/srv/reports/clean_logs.sh > /srv/reports/clean_logs.sh 2>&1`"],
         "answer": 1,
         "explain": "The whole path, because cron starts in another folder. `>>` adds to the log, and `2>&1` sends the errors to the same place.",
         "nudge": "Look at the line of the export in `/etc/cron.d/reports`. Which three things does it have?"},
    ],
    "hints": [
        {"cost": 1, "text": "The last line of your script is the `find` from step 6 with two things added: `find logs/app -name \"*.log\" -mtime +7 -exec gzip {} +`"},
    ],
    "codex": {"title": "Linux on the command line", "text": md("""
        **Look:** `pwd`, `ls -l`, `cat`, `head`, `tail`, `less` (leave it with `q`). `tail -f` shows new lines while they come.

        **Disk:** `df -h` (how full), `du -ah . | sort -h | tail` (what's large). Still full after `rm`? A program has the file open.

        **Programs:** `ps aux | grep name`, `kill PID`. Use `kill -9` only when nothing else helps: the program can't clean up then.

        **Count something in a log:** `grep … | cut -d' ' -f4 | sort | uniq -c | sort -rn`.

        **Rights:** `chmod +x script.sh` to start it, `chmod 600 key` for secrets.

        **Scripts:** first line `#!/bin/bash`, then `set -euo pipefail`. Exit code `0` is good, everything else isn't (`echo $?`). Written on Windows? Save them with **LF**. For cron: whole paths, and `>> file 2>&1`.
    """)},
    "debrief": [
        ("maya", "All ten days are here, and the numbers match. The third night wasn't empty, it was *missing*. Thank you for telling me the difference."),
        ("sam", "Five minutes, three days, what's the difference. 😅 The timeouts of the wallet were in the normal log all the time. I owe you a coffee."),
        ("lena", "Did you notice? The disk, the rights, the line ends: each problem was hiding the next one. And the script said \"done\" all the time. Keep that in mind for the next task."),
    ],
}
