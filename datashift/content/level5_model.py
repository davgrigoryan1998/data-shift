"""Task 5.N: from one big sheet to four tables with keys (normal forms, surrogate keys, a bridge table). It comes before the star schema (5.4),
because a star does the opposite on purpose, and nobody understands why without having seen the reason for small tables first."""
from ..checks import level5_model as checks
from ._md import md

MODEL_TASK = {
    "id": "5.N",
    "added_later": True,
    "type": "field",
    "title": "One sheet for everything",
    "skill": "Modeling",
    "xp": 120,
    "coffee": 4,
    "story": [
        ("priya", "The bonus team keeps all its campaigns in one big sheet. 1,840 rows, and five people write in it. On Monday, two managers wrote to the same player, because the sheet says that both of them are responsible. 😬"),
        ("sam", "I can give them a page in the app. But then the data has to live in the database. Can't we just import the sheet as one table?"),
        ("lena", "Then we import the problem, too. Find out first how a sheet can say two things at the same time. And then build tables that **can't**."),
    ],
    "body": md("""
        In this task, you turn one big sheet into four tables that refuse wrong data. This is **data modeling**, and almost every interview has a question about it. It's the kind of model that an app needs, because people write into it all day. In the next task, you'll build the other kind, the one for reports.

        ## Step 1. Get the sheet

        A small program of the game writes the sheet into your database. In the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

        ```
        python -m datashift.tools.promo_sheet
        ```

        *You should see:*

        ```
        Writing the sheet of the bonus team into your database …
        Done. There's a new schema with one table:
          promo.sheet    1,840 bonuses from 1 June to 30 November 2026, in 9 columns
        ```

        A **schema** is like a folder for tables. Your own tables are in the folder `public`, and this one is called `promo`. So nothing gets mixed up, and you always write `promo.` before the name. Open an SQL editor in DBeaver, and look at the newest rows:

        ```sql
        SELECT * FROM promo.sheet ORDER BY bonus_id DESC LIMIT 5;
        ```

        *You should see* five bonuses. One row is one bonus: when, for which player, from which campaign, and how much. The campaign also brings its manager, the manager's email, and its games. (The players and the games are your own ones.)

        ## Step 2. Three questions for the sheet

        **Who's responsible for Welcome Week?**

        ```sql
        SELECT manager, count(*) AS bonuses, max(given_on) AS last_time
        FROM promo.sheet
        WHERE campaign = 'Welcome Week'
        GROUP BY manager;
        ```

        *You should see* two managers: Nina Sorel in 212 rows, and Omar Haddad in 9. Nina took this campaign over from Omar, and somebody changed the manager "in all rows". They missed nine. The manager stands there 221 times, so there are 221 chances to forget one.

        **In how many campaigns is each game?**

        ```sql
        SELECT DISTINCT campaign, games FROM promo.sheet ORDER BY campaign;
        ```

        *You should see* 11 campaigns, and next to each one a list of games in a single cell. You can read it, but the database can't count it: for `GROUP BY games`, each list is one text. And look at *Goal Rush*. The same game stands in its list twice.

        **Where do you write down a campaign that starts in January?**

        Nowhere. A row is a bonus, and nobody has got one yet. It's the same in the other direction:

        ```sql
        SELECT * FROM promo.sheet WHERE campaign = 'VIP Birthday';
        ```

        *You should see* one single row. If somebody deletes this bonus, the campaign is gone, with its manager and its games.

        All three problems have the same reason: **one row speaks about several things at once**, about a bonus, a player, a campaign and a manager.

        ## Step 3. One table for each thing

        So take the sheet apart. For each column, ask: *what do I have to know, so that I know this value?*

        | If you know … | … you also know | so it belongs into |
        |---|---|---|
        | the bonus | the day, the amount, the player and the campaign | `bonuses` |
        | the player | the username | `players`. The app has it already! |
        | the campaign | its name and its manager | `campaigns` |
        | the manager | the name and the email | `managers` |

        One column is left: the games. And now the second question: *how many?*

        - **One to many:** a campaign has **one** manager, and a manager can have **many** campaigns. Then the "many" side remembers the number of the other one. `campaigns` gets the column `manager_id`.
        - **Many to many:** a campaign has many games, and a game can be in many campaigns. A number in one of the two tables isn't enough for that. You need a table between them with one row for each pair: `campaign_games`. People call it a **bridge table**.

        This is your map. It always shows the tables that are in your database at this moment. Come back to it after every step:

        ```tables
        ```

        Below the map stand eight accidents. The sheet takes all of them without a word. At the end of this task, your tables take none. (The game only reads the rules of your tables. It doesn't write anything into them.)

        ## Step 4. The first two tables

        In VS Code, create `sql/5.N_promo_tables.sql`:

        ```sql
        -- Start from zero on every run. First the tables that point to others.
        DROP VIEW IF EXISTS promo.bonus_list;
        DROP TABLE IF EXISTS promo.bonuses, promo.campaign_games, promo.campaigns, promo.managers;

        CREATE TABLE promo.managers (
            manager_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            name       text NOT NULL,
            email      text NOT NULL UNIQUE
        );

        CREATE TABLE promo.campaigns (
            campaign_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            name        text NOT NULL UNIQUE,
            manager_id  integer NOT NULL REFERENCES promo.managers (manager_id)
        );
        ```

        **How to read it:**

        - `GENERATED ALWAYS AS IDENTITY`: Postgres gives each new row the next number. You never write it yourself.
        - `UNIQUE` on the name of a campaign is the end of the first problem. One name, one row, one manager.
        - `NOT NULL` and `REFERENCES` together: a campaign must have a manager, and this manager must exist. You need both. A foreign key only looks at values, so an empty `manager_id` would get through.

        **Why a number, and not the name?** You could take the name of the campaign as its key, because it's unique. That's a **natural key**: it comes from the real world. But the real world changes its names, and then every table that points to it has to change, too. A number that means nothing never has to change. It's called a **surrogate key**. You'll see the difference in step 8.

        Now run it. In DBeaver, open a new SQL script on your database (**F3** opens the list of scripts), paste the whole file, and press **Alt+X**, which runs all the statements. From now on, it's always the same: write in the file, copy all of it to this script, and press **Alt+X**.

        *You should see* a window with statistics and no errors, and two new tables on your map. Three accidents are impossible now.

        ## Step 5. Fill them, and the table says no

        First the managers, because the campaigns point to them. Look before you write:

        ```sql
        SELECT DISTINCT manager, manager_email FROM promo.sheet ORDER BY manager;
        ```

        *You should see* six rows for five managers. Omar Haddad has two emails, because the address changed in October. `DISTINCT` only throws away rows that are completely the same. You need something stronger. Add this at the end of your file:

        ```sql
        INSERT INTO promo.managers (name, email)
        SELECT DISTINCT ON (manager) manager, manager_email
        FROM promo.sheet
        ORDER BY manager, given_on DESC, bonus_id DESC;
        ```

        **How to read it:** `DISTINCT ON (manager)` keeps one row for each manager, the first one. Which one is the first? `ORDER BY` decides that: the newest bonus stands at the top. So you get the newest email. (Only a few databases know `DISTINCT ON`. In the others, you do the same with `row_number()`.)

        Now the campaigns. Don't write this one into your file yet. Run it alone in DBeaver, with **Ctrl+Enter**, after your file has run once more:

        ```sql
        INSERT INTO promo.campaigns (name, manager_id)
        SELECT DISTINCT s.campaign, m.manager_id
        FROM promo.sheet AS s
        JOIN promo.managers AS m ON m.name = s.manager;
        ```

        *You should see* an error:

        ```
        ERROR: duplicate key value violates unique constraint "campaigns_name_key"
          Detail: Key (name)=(Welcome Week) already exists.
        ```

        You did nothing wrong. This is what the work is for! The sheet has carried two managers for months, and nobody saw it. The table notices it in the first second, and takes nothing.

        **Now you:** change this query, so that each campaign gets the manager of its **newest** row. You've just done the same with the managers. Write it into your file, and run the file again. Then look:

        ```sql
        SELECT c.name, m.name AS manager
        FROM promo.campaigns AS c
        JOIN promo.managers AS m USING (manager_id)
        ORDER BY c.name;
        ```

        *You should see* 11 campaigns, each of them once, and Welcome Week belongs to Nina Sorel. (Do the numbers in `campaign_id` have gaps? That's fine. The number only has to be different for every row.)

        ## Step 6. Your turn: two more tables

        Add these two to your file, below the other `CREATE TABLE`s:

        | table | columns | the rules |
        |---|---|---|
        | `promo.campaign_games` | `campaign_id`, `game_id` | Both must exist. The same pair never comes twice. |
        | `promo.bonuses` | `bonus_id`, `player_id`, `campaign_id`, `amount`, `given_on` | The player and the campaign must exist. Nothing is empty, and the amount is more than 0. |

        - A primary key can have two columns. Then it stands on its own line at the end: `PRIMARY KEY (campaign_id, game_id)`. It looks at both of them together.
        - The players and the games are in your own tables: `REFERENCES players (player_id)` and `REFERENCES games (game_id)`.
        - `bonus_id` keeps its number from the sheet, because players have it in their emails. So here, it's `integer PRIMARY KEY`, without `GENERATED`.
        - For the money, use `numeric(10,2)` and a `CHECK`, like for your bets in Level 1. The day is a `date`.

        Now fill them, at the end of your file. The list of games needs one new trick. Try it alone first:

        ```sql
        SELECT DISTINCT campaign, unnest(string_to_array(games, ', ')) AS game
        FROM promo.sheet
        ORDER BY campaign, game;
        ```

        *You should see* 25 rows, with one game in each. `string_to_array` cuts the text at every comma and makes a list, and `unnest` gives every value of a list its own row. `DISTINCT` is important here: without it, each pair comes once for every bonus.

        - **`campaign_games`:** put this query (without its `ORDER BY`) in brackets after `FROM`, and give it a name, like a table: `FROM ( … ) AS x`. Then two joins turn both names into numbers: one to `promo.campaigns`, and one to `games`.
        - **`bonuses`:** one join is enough. Which name in the sheet do you have to turn into a number?

        Run the file, and count:

        ```sql
        SELECT (SELECT count(*) FROM promo.campaign_games) AS pairs, count(*) AS bonuses, sum(amount) AS amount
        FROM promo.bonuses;
        ```

        *You should see* 25 pairs, 1,840 bonuses and €21,535.00, exactly as much as in the sheet. And on your map, all eight accidents are impossible.

        ## Step 7. Give them their list back

        The bonus team liked one thing about the sheet: everything stands side by side. They can keep that, with a **view**. It's a saved query with a name, and it stores no data of its own. Add it at the end of your file:

        ```sql
        CREATE VIEW promo.bonus_list AS
        SELECT b.bonus_id, b.given_on, p.username, c.name AS campaign, m.name AS manager, m.email AS manager_email, b.amount
        FROM promo.bonuses AS b
        JOIN players AS p USING (player_id)
        JOIN promo.campaigns AS c USING (campaign_id)
        JOIN promo.managers AS m USING (manager_id);
        ```

        The games aren't in it, and that's on purpose. A join to `campaign_games` would bring each bonus once for **every game** of its campaign, and the sum would be much too big.

        Run the file. Is it the same as the sheet? `EXCEPT` shows the rows of the first query that aren't in the second one:

        ```sql
        SELECT bonus_id, username, campaign, manager, manager_email, amount FROM promo.sheet
        EXCEPT
        SELECT bonus_id, username, campaign, manager, manager_email, amount FROM promo.bonus_list
        ORDER BY bonus_id;
        ```

        *You should see* 397 rows. Don't be afraid, look at some of them. Each one has Omar's old address, a manager from before, or a username that the player has changed since then. In these 397 rows, **the sheet** was wrong, and your tables are right.

        ## Step 8. Two changes in one minute

        Priya writes: "Welcome Week is called **First Week** from today. And please add **Winter Cup** for January. Julia Costa takes care of it."

        Run the first one alone in DBeaver, with **Ctrl+Enter**:

        ```sql
        UPDATE promo.campaigns SET name = 'First Week' WHERE name = 'Welcome Week';
        ```

        *You should see* `Updated Rows 1`. In the sheet, it would have been 221 rows, and somebody would have missed nine again. The 221 bonuses don't even notice the new name: they point to a number, and the number is still the same. That's the surrogate key at work.

        **Now you:** write an `INSERT` for *Winter Cup*. You know the name of the manager, and the table needs the number. An `INSERT` can take it from a `SELECT` on `promo.managers`.

        Put both at the end of your file, and run the whole file a last time. *You should see* 12 campaigns on your map, and two of them have a story that the sheet couldn't tell.

        Now look at your model in DBeaver. In the list on the left, click on your database, press **F5**, and open **Schemas**. Double-click `promo`, and open the tab with the **diagram**. *You should see* your tables with lines between them, like on the map in step 3. Teams draw this picture first, before anybody writes a `CREATE TABLE`.

        ## Step 9. What people call it in an interview

        What you've done is called **normalization**, and the rules have names. You've already followed all three:

        | the rule | in simple words | where you did it |
        |---|---|---|
        | **1st normal form** | one value in each cell | the list of games has its own rows now |
        | **2nd normal form** | if the key has two columns, every other column needs both of them | in `campaign_games`, there's no manager. For that, the campaign alone is enough |
        | **3rd normal form** | no column depends on another column that isn't the key | the email depends on the manager, so it's in `managers` |

        There's an old sentence to remember it: every column says something about *the key, the whole key, and nothing but the key*.

        Then they ask: "And when don't you do it?" In a warehouse. Nobody types into those tables, a pipeline builds them. Reports read them all day, and every join costs time. So the star schema in the next task puts some things together again, on purpose.

        Answer the questions, and run the checks. Did DBeaver show you an error? [Paste it here](#error), together with your query.
    """),
    "objectives": [
        "**Steps 4 and 6:** four tables with keys and rules. None of the eight accidents can happen anymore.",
        "**Step 5:** every manager and every campaign is there once, with the values of the newest row.",
        "**Step 6:** every game of a campaign has its own row, and all 1,840 bonuses have arrived.",
        "**Step 7:** the view `promo.bonus_list` shows the sheet again, without a second copy of anything.",
        "**Step 8:** one campaign has a new name, and another one is planned.",
    ],
    "check": checks.promo_tables,
    "questions": [
        {"id": "phone", "q": "Sam wants to save a phone number for each manager. Where does it go?",
         "options": ["Into `campaigns`, because that's where people look for the manager of a campaign",
                     "Into `bonuses`, so that the list doesn't need another join",
                     "Into `managers`",
                     "Into a new table `phones`, because every new column gets its own table"],
         "answer": 2,
         "explain": "If you know the manager, you know the number. In `campaigns`, Omar's number would stand in two rows, and one day they would be different.",
         "nudge": "Ask the question from step 3: what do you have to know, so that you know this value?"},
        {"id": "spins", "q": "First Week gives 20 free spins in one game and 5 in another one. Goal Rush gives 50 in the first game. Where does the column `free_spins` go?",
         "options": ["Into `campaign_games`",
                     "Into `games`, because the spins are played there",
                     "Into `campaigns`, because the campaign pays for them",
                     "Into `bonuses`, next to the amount"],
         "answer": 0,
         "explain": "You need the campaign **and** the game to know the number. A bridge table can have its own columns, and they always depend on both keys.",
         "nudge": "Is it enough to know the game? Is it enough to know the campaign?"},
        {"id": "natural", "q": "Every manager has a different email. Why isn't it the primary key of `managers`?",
         "options": ["Postgres can't use a text as a primary key, only a number",
                     "It can change, and then all the tables that point to it change, too",
                     "Then the table couldn't have a second column in which every value is different",
                     "Two managers could have the same email, for example in a team"],
         "answer": 1,
         "explain": "Omar's address changed in October. With a number as the key, that's one change in one row. `UNIQUE` still makes sure that nobody has the same one.",
         "nudge": "What happened to Omar's email in October?"},
    ],
    "hints": [
        {"cost": 1, "text": "The bridge table is the hardest one. The two joins look like this:\n\n```sql\nINSERT INTO promo.campaign_games (campaign_id, game_id)\nSELECT c.campaign_id, g.game_id\nFROM (\n    SELECT DISTINCT campaign, unnest(string_to_array(games, ', ')) AS game\n    FROM promo.sheet\n) AS x\nJOIN promo.campaigns AS c ON c.name = x.campaign\nJOIN games AS g ON g.name = x.game;\n```"},
    ],
    "codex": {"title": "One table for each thing", "text": md("""
        If one row speaks about several things, facts are stored many times. Then they start to disagree (**update anomaly**), a new thing has no place (**insert anomaly**), and deleting one row deletes two facts (**delete anomaly**).

        For each column, ask what you have to know to know its value. That's the table where it lives. This is **normalization**:

        - **1st normal form:** one value in each cell.
        - **2nd:** with a key of two columns, every other column needs both.
        - **3rd:** no column depends on another column that isn't the key.

        **One to many:** the "many" side keeps the key of the "one" side. **Many to many:** a **bridge table** with one row for each pair, and both columns together are the primary key.

        A **natural key** comes from the real world (a name, an email), and it can change. A **surrogate key** is a number without a meaning. Take it as the primary key, and put `UNIQUE` on the natural one.

        Rules belong into the table: `NOT NULL`, `UNIQUE`, `REFERENCES`, `CHECK`. An app can forget a rule, and the table can't.

        Normalize where people **write** (apps, OLTP). Put things together again where people **read** (warehouses, OLAP).
    """)},
    "debrief": [
        ("priya", "Somebody tried to give a campaign a second manager this morning. The page said no. I've never been so happy about an error message. 🥳"),
        ("sam", "And I've deleted 200 lines from the app that checked all of this. The database does it now."),
        ("lena", "\"How would you model this?\" Many people start to draw at once. You start with two questions: what do I have to know, to know this value? And how many of one belong to how many of the other? Next, we build tables for reports, and we'll break some of today's rules. But now you know which ones, and why."),
    ],
}
