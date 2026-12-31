"""Task 8.F: a player wants to be forgotten. The player writes a script that finds one person in every copy, keeps the payments, and does it again after a backup.
It comes after 8.2, where a question asks for the first time in how many places the players are."""
from ..checks import level8_forget as checks
from ._md import md

FORGET_TASK = {
    "id": "8.F",
    "added_later": True,
    "type": "field",
    "title": "Forget me",
    "skill": "Reliability",
    "xp": 120,
    "coffee": 4,
    "story": [
        ("system", "Tuesday, 15:40 · #data-team"),
        ("daniel", "Nina has written to the support. She's player 4217, and she wants us to delete everything that we know about her. The law gives us one month."),
        ("sam", "Easy. `DELETE FROM players WHERE player_id = 4217`. Done in a second. 😎"),
        ("lena", "And the warehouse? The files in the lake? The newsletter? Her message to the support? Sam, she's in seven places, and these are only the ones that I can remember."),
        ("daniel", "It'll happen more often from now on. So please don't do it by hand. I need something that never forgets a place, and that I can show to an inspector."),
    ],
    "body": md(r"""
        The **GDPR** is the law about personal data in the European Union. One of its rules: people can ask a company to delete what it knows about them. For a data engineer, the hard part isn't the deleting. It's the **copies**: you've been making them since Level 2.

        In this task, you write `pipelines/forget_player.py`. It gets the number of a player, and it forgets this player in every copy.

        ## Step 1. Get the copies

        So that nothing can happen to your own warehouse, this task has data of its own. Run this in the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

        ```
        python -m datashift.tools.player_copies
        ```

        *You should see:*

        ```
        Writing the players to data/forget …
        Done. 3,002 players, in all these places:
          app.duckdb               the app: players and payments
          warehouse.duckdb         raw.players and marts.best_players
          lake/players/            one Parquet file for each day, with all players
          lake/tickets/            what people have written to the support
          exports/newsletter.csv   for the program that sends the newsletter
          exports/ad_partner.csv   for a partner who shows our ads
          backup/                  the app, as it was on 1 December
        ```

        *Something went wrong later?* Run the same command again. It writes everything as it was at the start.

        ## Step 2. Where is she?

        Don't trust your memory, and ask the databases. Each of them has a list of its own columns. Start `duckdb` in the same terminal, and open both databases, only for reading:

        ```sql
        ATTACH 'data/forget/app.duckdb' AS app (READ_ONLY);
        ATTACH 'data/forget/warehouse.duckdb' AS dwh (READ_ONLY);
        ```

        Which tables have a column that says who somebody is?

        ```sql
        SELECT database_name, schema_name, table_name, column_name
        FROM duckdb_columns()
        WHERE column_name IN ('username', 'email', 'phone', 'birth_date', 'city')
        ORDER BY ALL;
        ```

        *You should see* 11 rows, from three tables: `players` in the app, and `raw.players` and `marts.best_players` in the warehouse. Somebody has put the username into the list of the best players, and nobody remembered that.

        Now the files. What does the lake know?

        ```sql
        SELECT ticket_id, player_id, text
        FROM 'data/forget/lake/tickets/2026-11.parquet'
        WHERE player_id = 4217 OR text ILIKE '%nina.berger%';
        ```

        `ILIKE` is like `LIKE`, but capital letters don't matter. A `%` stands for any text.

        *You should see* four tickets. Look at them closely, because each one is a different problem:

        - Two are from Nina herself. In one of them, she tells us her birthday and her phone number.
        - One is from **somebody else**, player 2750, who has written her address into the text.
        - The last one is about `janina.berger@example.com`. That's another player, and she has to stay as she is.

        Type `.quit` to leave DuckDB. Later, your script wants to write into these files, and on Windows, it can't while DuckDB has them open.

        This picture reads your files, and shows what each place says about Nina. It even knows a ticket that your query hasn't found: there, somebody has written her phone number in another way. When your script has run, the picture changes:

        ```forget
        4217
        ```

        ## Step 3. What has to stay?

        Daniel has asked the lawyers. Not everything may go:

        | What | What happens with it |
        |---|---|
        | The payments | They stay. Against money laundering, the law wants to see them for years: at Playline, it's five. |
        | Her row in `players` | The row stays, because the payments point to it. But only the number, the country and the day of the registration are left in it. |
        | Everything else that says who she is | It goes, in every place. |

        So Sam's `DELETE` would have been wrong twice: it leaves her in six other places, and it leaves six payments that belong to nobody.

        ## Step 4. The warehouse

        In VS Code, create `pipelines/forget_player.py`:

        ```python
        import sys

        import duckdb

        DATA = "data/forget"
        EMPTY = "username = 'deleted', email = NULL, phone = NULL, birth_date = NULL, city = NULL"


        def forget(con, player_id):
            person = con.execute("SELECT email, phone FROM app.players WHERE player_id = ?", [player_id]).fetchone()
            if person is None or person[0] is None:
                print(f"{player_id}: there's nothing to delete")
                return
            email, phone = person

            # the warehouse
            con.execute(f"UPDATE dwh.raw.players SET {EMPTY} WHERE player_id = ?", [player_id])
            # your turn: marts.best_players

            print(f"{player_id}: forgotten")


        def main():
            con = duckdb.connect()
            con.execute(f"ATTACH '{DATA}/app.duckdb' AS app")
            con.execute(f"ATTACH '{DATA}/warehouse.duckdb' AS dwh")
            forget(con, int(sys.argv[1]))


        if __name__ == "__main__":
            main()
        ```

        **How to read it:**

        - `sys.argv` is the list of the words behind `python`. `sys.argv[0]` is the name of the script, and `sys.argv[1]` is the first word after it: the number of the player.
        - `forget` first asks the app for the address and the phone number. You need them, because some copies don't have a `player_id`.
        - The `?` is a place for a value. DuckDB puts the number in there. Never build such a query by gluing texts together: a value from outside could then change the query itself.

        **Your turn.** Add one line for `dwh.marts.best_players`. This table has only one personal column, `username`. Set it to `'deleted'` as well.

        Run the script for Nina:

        ```
        python pipelines/forget_player.py 4217
        ```

        *You should see* `4217: forgotten`. That's a big word for two of seven places. Look at the picture: both parts of the warehouse only have bars now.

        *An error with "being used by another process"?* A DuckDB terminal still has the file open. Type `.quit` there.

        ## Step 5. The files

        You can't delete a row in a Parquet file, and not in a CSV file either. You have to read the file, leave the row out, and write a **new file**. Then the new one takes the place of the old one. Add this function above `forget`, and an import at the top:

        ```python
        from pathlib import Path
        ```

        ```python
        def rewrite(con, path, query, values):
            # Writes a file again. In the query, {file} is the old file.
            path = Path(path)
            new = Path(f"{path}.new")
            rows = con.sql(query.format(file=path.as_posix()), params=values)
            if path.suffix == ".csv":
                rows.write_csv(str(new))
            else:
                rows.write_parquet(str(new))
            new.replace(path)
        ```

        **How to read it:** the result first goes into a file with `.new` at the end of its name. Only when it's complete, `replace` puts it in the place of the old one. So if the script stops in the middle, nobody finds half a file.

        - `query.format(file=…)` puts the path in the place of `{file}`. `as_posix()` writes it with `/`, also on Windows.
        - `path.suffix` is the ending of the file, like `.csv`. It decides which kind of file is written.

        In `forget`, use it for the daily copies, below the warehouse:

        ```python
            # the lake: one file for each day
            for path in Path(DATA, "lake/players").glob("*.parquet"):
                rewrite(con, path, "SELECT * FROM '{file}' WHERE player_id <> $1", [player_id])
        ```

        `glob("*.parquet")` finds all files with this ending in the folder. `$1` is the first value of the list, `$2` would be the second one. It's the same idea as `?`, but you can use a value more than once.

        **Your turn: the two exports.** They have no `player_id`, so you look for her address, `email`:

        - `exports/newsletter.csv` has the column `email`. But the program for the newsletter writes addresses in its own way: `Nina.Berger@Example.Com`. So compare both sides in small letters, with `lower(…)`.
        - `exports/ad_partner.csv` has the column `email_md5`. The marketing team says: "These are only codes. It's **anonymous**."

        Is it? `md5` turns every text into a code of 32 signs, and nobody can calculate it back. But the same text always gives the same code. So whoever has a list of addresses can calculate all the codes, and compare them. You can do it, too: `md5(lower($1))`.

        Each export needs one call of `rewrite`, like the one for the lake: `rewrite(con, f"{DATA}/exports/newsletter.csv", …)`.

        Run the script again. *You should see* that only the app and the tickets still know Nina. And yes, the ad partner has a copy, too. Your script can't reach it, so Daniel has to write to them.

        ## Step 6. What people have written

        The tickets are free text, and people write as they like. Nina's phone number is `+49 17604069012` in the app. In the tickets, it's `+49 176 04069012`, or `0176-040 690 12`. For such things, there are **regular expressions**: a small language that describes how a text looks.

        | You write | It means | For example |
        |---|---|---|
        | `a\.b` | a real dot. Without the `\`, a dot is **any** sign | `a.b` would also find `a-b` |
        | `[ -]?` | a space or a minus, or nothing | `0[ -]?1` finds `01`, `0 1` and `0-1` |
        | `(ab)?` | everything in the brackets is there once, or not at all | `(49)?17` finds `17` and `4917` |
        | `\b` | here, a word or a number begins or ends | `\bnina` isn't in `janina` |

        And a `|` between two parts means "or".

        You don't write the expression by hand. A function builds it from the address and the number. Add it above `forget`, and `import re` at the top:

        ```python
        def traces(email, phone):
            # Finds the address and the number, however people write them.
            code, number = phone.split()              # "+49 17604069012"
            digits = "[ -]?".join(number)             # "1[ -]?7[ -]?6[ -]?0 …"
            found = [re.escape(email), f"(({code[1:]}|0)[ -]?)?{digits}"]
            return r"\b(" + "|".join(found) + r")\b"
        ```

        **How to read it:** `re.escape` writes the `\` in front of all special signs, like the dots in an address. Between two digits, there may be a space or a minus. Before the number, there may be `49` or a `0`. And the `r` before a text means: leave every `\` as it is.

        Now use it in `forget`, below the exports:

        ```python
            # the tickets: her own ones go, and the others lose only her traces
            rewrite(con, f"{DATA}/lake/tickets/2026-11.parquet", '''
                SELECT * REPLACE (
                    CASE WHEN player_id = $1 THEN '[removed]'
                         ELSE regexp_replace(text, $2, '[removed]', 'gi') END AS text)
                FROM '{file}'
            ''', [player_id, traces(email, phone)])
        ```

        **How to read it:**

        - `SELECT * REPLACE (… AS text)` takes all columns, but calculates `text` anew.
        - `regexp_replace` puts `[removed]` in the place of everything that fits. `g` means every time and not only the first one, and `i` means that capital letters don't matter.
        - Why don't you simply leave out her tickets, with `WHERE player_id <> $1`? Some people write without having an account, so their `player_id` is `NULL`. `NULL <> 4217` isn't true, and all of **their** tickets would be gone, too.

        Run the script again, and look at the picture. *You should see* that only the app still knows Nina.

        **No program finds everything.** "My friend Nina from Leipzig" is about her, too, and no expression finds it. In a real company, a person reads the tickets that are left over.

        ## Step 7. The app, at the very end

        You may have asked yourself why the script hasn't touched the app yet. It's the only place that knows the address and the number that belong to 4217. If you empty it first, and the script then stops in the middle, nobody knows any more what to look for.

        **Your turn.** At the end of `forget`, above the `print`, do the same for `app.players` that you did for `dwh.raw.players`. Then run the script for Nina, one last time.

        *You should see* seven places without her in the picture. Run it once more, and it says `4217: there's nothing to delete`. So it's safe to repeat.

        The next message is already here. Tuomas is player 2086:

        ```
        python pipelines/forget_player.py 2086
        ```

        *You should see* a traceback, and this at its end:

        ```
        AttributeError: 'NoneType' object has no attribute 'split'
        ```

        **How to read it:** something is `None` that should be a text, and the line above says where: `phone.split()`. Tuomas has never told us his phone number.

        ```forget
        2086
        ```

        The script has stopped in the middle, and the picture shows where. Is that bad? No: the app still knows him, so you can repair the script and run it again.

        **Your turn.** Change `traces`: `found` starts with only the address. The part with the number comes in **only if there is one**, with `if phone:` and `found.append(…)`. Then run it for Tuomas again, until all of his seven places are clean.

        ## Step 8. The backup

        There's one place that you haven't touched, and you shouldn't: the backup. It has to stay exactly as it is, or you can't trust it on the day when you need it. That day is today:

        ```
        python -m datashift.tools.player_copies restore
        ```

        *You should see* that Sam puts the backup back, and that the night's load runs after it. Now look at both pictures. They're back. 😱

        So your script needs a memory: a list of the numbers that it has to forget. Only the numbers, because a list with names would be one more place that knows them. Add these two functions, and `import csv` and `from datetime import date` at the top:

        ```python
        LIST = Path(DATA, "forgotten.csv")


        def forgotten():
            # The numbers on the list.
            if not LIST.exists():
                return []
            with LIST.open(newline="", encoding="utf-8") as file:
                return [int(row["player_id"]) for row in csv.DictReader(file)]


        def remember(player_id):
            # Write a number on the list, if it isn't there yet.
            if player_id in forgotten():
                return
            new = not LIST.exists()
            with LIST.open("a", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                if new:
                    writer.writerow(["player_id", "forgotten_on"])
                writer.writerow([player_id, date.today()])
        ```

        **Your turn.** Change the last line of `main`. There, the script should do two things:

        1. If there are numbers behind its name, write each of them on the list. `sys.argv[1:]` is the list of all words after the name. It's empty if there aren't any.
        2. Then go through the **whole** list, and call `forget` for every number.

        Run it with both numbers:

        ```
        python pipelines/forget_player.py 4217 2086
        ```

        *You should see* `4217: forgotten` and `2086: forgotten`. Now try the thing that matters: put the backup back again, with the command from above, and then run your script **without** a number:

        ```
        python pipelines/forget_player.py
        ```

        *You should see* the same two lines. From now on, it can run every night, right after the load.

        Answer the questions, and run the checks. They run a copy of your script on other players, with a file that can't be read, and after a backup.
    """),
    "objectives": [
        "**Step 2:** you've found every place that knows Nina.",
        "**Steps 4 and 5:** she's gone from the warehouse, the daily copies and both exports.",
        "**Step 6:** she's gone from the tickets, and the words of other people are still there.",
        "**Step 7:** the app is changed at the very end, and it also works for a player without a phone number.",
        "**Step 8:** after a backup, the script forgets everybody on its list again.",
        "All payments are still there, and so is everybody else.",
    ],
    "check": checks.forget_player,
    "questions": [
        {"id": "hash", "q": "Marketing wants to send the ad partner a new file: \"We only use SHA-256 of the phone number now, and that's much safer than MD5. So it's anonymous.\" What do you say?",
         "options": ["Right: nobody has ever calculated a SHA-256 back, so the numbers are safe",
                     "No: a computer can try all phone numbers and compare the codes",
                     "Right, but only if there are no names and no addresses in the file",
                     "No: SHA-256 is older than MD5, and somebody has broken it in the meantime"],
         "answer": 1,
         "explain": "A better code doesn't help if you can guess what went in. It's still personal data. With a secret key (an HMAC), only the owner of the key can compare, but even then it isn't anonymous.",
         "nudge": "How did you find Nina in the file of the ad partner?"},
        {"id": "pseudo", "q": "Nina's six payments still have the number 4217. No table says who that is any more. What's true about these payments?",
         "options": ["They're anonymous now",
                     "They should have been deleted, too: the wish of the player is more important than any other law",
                     "They're still personal data, because the backup knows who 4217 is",
                     "They should get a new, random number, and then the backup isn't a problem any more"],
         "answer": 2,
         "explain": "That's called **pseudonymous**: a number in the place of a name, and somewhere there's still a way back. Anonymous means that there's no way back for anybody.",
         "nudge": "Is there still a place where 4217 and a name are next to each other?"},
        {"id": "back", "q": "A colleague wants to add Nina's address to `forgotten.csv`: \"Then we also find her in places without a number.\" What's the problem?",
         "options": ["The file gets too big if every player who has left has an address in it",
                     "An address can change, so the list would soon be wrong",
                     "DuckDB can't compare addresses if some of them have capital letters",
                     "The list would be a new place that knows her, and nobody cleans it"],
         "answer": 3,
         "explain": "After a backup, the app has the address again, so the script can look it up there. The number is enough. The best personal data is the kind that you don't store.",
         "nudge": "What did Nina ask for?"},
    ],
    "hints": [
        {"cost": 1, "text": "The two exports in step 5:\n\n```python\n    rewrite(con, f\"{DATA}/exports/newsletter.csv\", \"SELECT * FROM '{file}' WHERE lower(email) <> lower($1)\", [email])\n    rewrite(con, f\"{DATA}/exports/ad_partner.csv\", \"SELECT * FROM '{file}' WHERE email_md5 <> md5(lower($1))\", [email])\n```"},
        {"cost": 1, "text": "The end of `main` in step 8:\n\n```python\n    for number in sys.argv[1:]:\n        remember(int(number))\n    for player_id in forgotten():\n        forget(con, player_id)\n```"},
    ],
    "codex": {"title": "Forgetting somebody", "text": md(r"""
        **Find the copies.** Ask the catalog for columns like `email` or `phone`: `duckdb_columns()`, or `information_schema.columns` in most other databases. Then think of files, exports, free text, and partners.

        **Files:** you can't delete a row in Parquet or CSV. Write a new file without it, and then let it take the place of the old one. Tables like Delta or Iceberg have a `DELETE`, but their older versions still have the row, until you clean them up as well.

        **The order:** change the place that knows who it is at the very end. Then you can repeat the script after every error.

        **What stays:** what another law wants, like payments, and only with a number. That's **pseudonymous**, and still personal data. A hash isn't anonymous either: whoever has the addresses can calculate it, too.

        **Backups** stay as they are. Keep a list of the numbers, and go through it after every restore.
    """)},
    "debrief": [
        ("daniel", "I've told Nina that it's done, and I've shown the inspector your script. She had only one question: \"And after a backup?\" I've never enjoyed an answer so much. 😌"),
        ("sam", "OK, it was a little more than one `DELETE`. By the way, the file for the ad partner is history. We don't send it any more."),
        ("lena", "Remember this day when somebody asks you to copy \"just all the columns, to be safe\". Every copy is one more place in your script."),
    ],
}
