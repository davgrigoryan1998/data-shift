"""Task 4.N: what's left at the end? From GGR to NGR (tables of different grain, tax rates with dates), and the RTP of every game: a mistake, or only luck?
It comes after the A/B test (4.A), because the player then knows what chance can do."""
from ..checks import level4_revenue as checks
from ._md import md

REVENUE_TASK = {
    "id": "4.N",
    "added_later": True,
    "type": "field",
    "title": "What's left at the end?",
    "skill": "SQL",
    "xp": 120,
    "coffee": 4,
    "sample": "revenue",
    "story": [
        ("maya", "Our slot games made a GGR of **€7,551** in three months. But GGR isn't what we can spend. I need the number at the end, when everybody else has got their money: the **NGR**."),
        ("priya", "I've tried it! I've joined the rounds with the bonuses and the payments. My report says that we've given away bonuses for **4.5 million euros**. We have 359 players …"),
        ("maya", "And there's something else. In November, Malta is below zero. The players there have won more than they've lost, for a whole month. Isn't that impossible for a casino?"),
        ("lena", "Not impossible, but rare. Please build Maya's report first. Then find out if Malta was lucky, or if something is broken."),
    ],
    "body": md("""
        **GGR** (gross gaming revenue) is stakes minus payouts, and you know it well by now. **NGR** (net gaming revenue) is what's left of it after the costs that come with every bet. In this company, that's:

        ```
        NGR = GGR − used bonuses − payment fees − gaming tax
        ```

        Every company has its own list, and some also take away what the game studios get. So when somebody says "NGR", the first question is always: **what have you taken away?**

        ## Step 1. Get the three months

        A small program of the game writes three months of slot games into a file of its own. So nothing can happen to your warehouse. Run it in the VS Code terminal, in the project folder, with `(.venv)` at the start of the line:

        ```
        python -m datashift.tools.net_revenue
        ```

        *You should see:*

        ```
        Writing three months of the casino to data/net_revenue.duckdb …
        Done. These tables are in it:
          rounds      81,156 rounds of slot games, from September to November
          players        359 players with their country
          bonuses        587 bonuses, used or not
          payments     2,135 payments, and the fee that the bank took for each
          tax_rates        5 tax rates, and from when to when they're valid
          games            8 games, and how much each one promises to pay back
        ```

        Open this file with DuckDB, in the same terminal. Let it stay open for the whole task:

        ```
        duckdb data/net_revenue.duckdb
        ```

        The line now begins with `D`. That's the DuckDB prompt, and every query of this task goes there. Look at the bonuses first:

        ```sql
        SELECT status, count(*) AS bonuses, sum(amount) AS amount
        FROM bonuses GROUP BY status ORDER BY status;
        ```

        *You should see:*

        ```
        ┌─────────┬─────────┬───────────────┐
        │ status  │ bonuses │    amount     │
        │ varchar │  int64  │ decimal(38,2) │
        ├─────────┼─────────┼───────────────┤
        │ expired │     217 │       1164.00 │
        │ open    │      91 │        479.00 │
        │ used    │     279 │       1641.00 │
        └─────────┴─────────┴───────────────┘
        ```

        **How to read it:** a bonus that nobody has used in time costs nothing. So only the €1,641 count, and Priya's 4.5 million are far away from that.

        ## Step 2. Three tables, one row for each month

        What went wrong for Priya? Watch it with one player who has played three rounds and got two bonuses, for 5 and for 10 euros:

        ```sql watch
        SELECT r.player_id, r.stake, r.payout, b.amount
        FROM rounds AS r
        JOIN bonuses AS b ON b.player_id = r.player_id;
        ```

        **How to read it:** every round finds every bonus. That's six rows, so the bonuses are 45 euros now, and not 15. The stakes are doubled, too. You know this **fan-out** from Level 1. There, one table was too fine. Here, no table is finer than the other one: they only have the player in common. A round doesn't belong to a bonus at all.

        So don't join them. Write them **under each other**, and give every row the same three columns. What a table doesn't have is a 0:

        ```sql watch
        SELECT player_id, stake - payout AS ggr, 0 AS bonus
        FROM rounds
        UNION ALL
        SELECT player_id, 0, amount
        FROM bonuses;
        ```

        Five rows: three rounds and two bonuses, and everything is there once. Now you can add up both columns, and nothing gets multiplied.

        **Your turn.** In VS Code, create `sql/4.N_money.sql`, and write what belongs in the three places with `…`:

        ```sql
        CREATE OR REPLACE VIEW money AS
        WITH parts AS (
            SELECT player_id, day, stake - payout AS ggr, 0 AS bonus, 0 AS fee
            FROM rounds
            UNION ALL
            SELECT player_id, day, 0, amount, 0
            FROM bonuses
            WHERE …
            UNION ALL
            SELECT player_id, day, …
            FROM payments
        )
        SELECT p.country,
               CAST(date_trunc('month', x.day) AS DATE) AS month,
               sum(x.ggr) AS ggr,
               sum(x.bonus) AS bonuses,
               sum(x.fee) AS fees
        FROM parts AS x
        JOIN players AS p ON p.player_id = x.player_id
        GROUP BY …;
        ```

        - In a `UNION ALL`, only the **place** of a column counts. The names come from the first `SELECT`.
        - `payments` has an `amount` and a `fee`. The amount is still the player's own money. Only the fee is a cost.
        - Joining `players` is safe, because every player is there exactly once.

        Save the file, run it at the DuckDB prompt, and look at the totals:

        ```
        .read sql/4.N_money.sql
        ```

        ```sql
        SELECT count(*) AS rows, sum(ggr) AS ggr, sum(bonuses) AS bonuses, sum(fees) AS fees
        FROM money;
        ```

        *You should see:*

        ```
        ┌───────┬───────────────┬───────────────┬───────────────┐
        │ rows  │      ggr      │    bonuses    │     fees      │
        │ int64 │ decimal(38,2) │ decimal(38,2) │ decimal(38,2) │
        ├───────┼───────────────┼───────────────┼───────────────┤
        │    12 │       7551.00 │       1641.00 │       1243.94 │
        └───────┴───────────────┴───────────────┴───────────────┘
        ```

        The €7,551 are Maya's number, so nothing was lost or counted twice. If the bonuses are 3,284, the unused ones are still in there.

        **Why 12 rows?** Four countries and three months. But our casino in Ireland only opened on 1 October! Look at it:

        ```sql
        SELECT * FROM money WHERE country = 'Ireland' ORDER BY month;
        ```

        *You should see* that September has a GGR of 0 and €13.02 of fees. Some players had already paid money in, and the bank took its part. A query that starts with the rounds, and joins the rest to them, would lose this row, and nobody would miss it. In one long list, no table comes first, so no row can get lost.

        Now look at this picture. It reads your files, and shows where the money goes. Choose a country and a month in the table under it:

        ```revenue
        waterfall
        ```

        ## Step 3. The tax, and the rate of its time

        The table `tax_rates` says how much of the GGR the state gets:

        ```sql
        SELECT * FROM tax_rates ORDER BY country, valid_from;
        ```

        *You should see:*

        ```
        ┌─────────┬──────────────┬────────────┬────────────┐
        │ country │     rate     │ valid_from │  valid_to  │
        │ varchar │ decimal(4,2) │    date    │    date    │
        ├─────────┼──────────────┼────────────┼────────────┤
        │ Finland │         0.22 │ 2026-01-01 │ NULL       │
        │ Germany │         0.20 │ 2026-01-01 │ 2026-10-01 │
        │ Germany │         0.25 │ 2026-10-01 │ NULL       │
        │ Ireland │         0.20 │ 2026-01-01 │ NULL       │
        │ Malta   │         0.05 │ 2026-01-01 │ NULL       │
        └─────────┴──────────────┴────────────┴────────────┘
        ```

        **How to read it:** Germany has two rates. On 1 October, the second one begins. `valid_to` is the first day on which a rate is **no longer** valid, and `NULL` means that it's still valid today. (All rates are made up. The real rules are different in every country: Germany, for example, taxes the stakes of slot games, and not the GGR.)

        If you join only by country, Germany gets both rates, and every month is there twice. So the date has to be in the `ON`, too:

        ```sql watch
        SELECT m.country, m.month, t.rate
        FROM money AS m
        JOIN tax_rates AS t
          ON t.country = m.country
         AND m.month >= t.valid_from
         AND (m.month < t.valid_to OR t.valid_to IS NULL);
        ```

        **How to read it:** each month finds exactly one rate. Look at October in Germany: with `<=` or `BETWEEN`, it would find both, because one rate ends on the same day on which the next one begins. And without `OR t.valid_to IS NULL`, all rates of today would be gone, because nothing is smaller than `NULL`.

        One thing is still missing. In Malta, the GGR of November is below zero. A negative GGR, multiplied by the rate, would be a negative tax, as if the state paid us something. It doesn't. `greatest(a, b)` takes the bigger one of two numbers, so `greatest(-50, 0)` is 0.

        **Your turn.** Create `sql/4.N_ngr.sql`, and fill in the three places:

        ```sql
        CREATE OR REPLACE VIEW net_revenue AS
        WITH taxed AS (
            SELECT m.*,
                   round(… * t.rate, 2) AS tax
            FROM money AS m
            JOIN tax_rates AS t
              ON t.country = m.country
             AND m.month >= t.valid_from
             AND …
        )
        SELECT *,
               … AS ngr
        FROM taxed;
        ```

        Run it, and look at Malta:

        ```
        .read sql/4.N_ngr.sql
        ```

        ```sql
        SELECT month, ggr, bonuses, fees, tax, ngr
        FROM net_revenue WHERE country = 'Malta' ORDER BY month;
        ```

        *You should see:*

        ```
        ┌────────────┬───────────────┬───────────────┬───────────────┬───────────────┬───────────────┐
        │   month    │      ggr      │    bonuses    │     fees      │      tax      │      ngr      │
        │    date    │ decimal(38,2) │ decimal(38,2) │ decimal(38,2) │ decimal(38,2) │ decimal(38,2) │
        ├────────────┼───────────────┼───────────────┼───────────────┼───────────────┼───────────────┤
        │ 2026-09-01 │       1199.00 │        100.00 │         84.60 │         59.95 │        954.45 │
        │ 2026-10-01 │        658.00 │         71.00 │         92.16 │         32.90 │        461.94 │
        │ 2026-11-01 │      -1658.00 │        139.00 │         88.90 │          0.00 │      -1885.90 │
        └────────────┴───────────────┴───────────────┴───────────────┴───────────────┴───────────────┘
        ```

        And now Maya's number:

        ```sql
        SELECT sum(ggr) AS ggr, sum(ngr) AS ngr,
               round(100 * sum(ngr) / sum(ggr), 1) AS percent
        FROM net_revenue;
        ```

        *You should see* 7551.00, 2913.00 and 38.6. So from every euro of GGR, only 39 cents are left. If your NGR is a little too high, the tax of Malta is negative. The picture in step 2 shows all twelve months now.

        ## Step 4. How much does a game pay back?

        Back to Malta. Every slot game makes a promise: over a long time, it pays a fixed part of all stakes back to the players. This part is called **RTP** (return to player). With an RTP of 95%, the casino keeps 5 of 100 euros. That's the **house edge**, and all of the GGR comes from it. The promises are in the table `games`.

        So let's calculate what each game has really paid back. There are two ways to do it, and only one is right. Here are two rounds of the same game: somebody won 2 euros with a stake of 1, and somebody else lost 10 euros:

        ```sql watch
        SELECT game,
               100 * avg(payout / stake) AS average_of_rounds,
               100 * sum(payout) / sum(stake) AS of_all_the_money
        FROM two_rounds
        GROUP BY game;
        ```

        **How to read it:** the first number says that everything was paid back: 200% in one round and 0% in the other one, so 100% on average. But the players have paid in 11 euros, and got 2 back! The second number adds up the money first, and divides only once. It's the same with every ratio: **first the sums, then the division**.

        **Your turn.** Create `sql/4.N_rtp.sql`, and write the calculation. `payout` and `stake` are in `r`:

        ```sql
        CREATE OR REPLACE VIEW game_rtp AS
        SELECT r.game,
               count(*) AS rounds,
               round(…, 1) AS rtp,
               g.promised
        FROM rounds AS r
        JOIN games AS g ON g.game = r.game
        GROUP BY r.game, g.promised;
        ```

        ```
        .read sql/4.N_rtp.sql
        ```

        ```sql
        SELECT * FROM game_rtp ORDER BY rtp DESC;
        ```

        *You should see* eight games. Two of them have paid back **more than 100%**: Gold Kettle with 114.6%, and Viking Reels with 104.0%. If Viking Reels has 97.8%, you've taken the average of the rounds.

        ## Step 5. Broken, or only lucky?

        So which game is broken? The first idea is Gold Kettle, because it's the furthest away from its promise. But look at the column `rounds`: it has only 485. After ten rounds, a game can be at 0% or at 300%, and that means nothing. After a million rounds, it has to be very near to its promise. In this picture, a healthy game nearly always stays inside of the band:

        ```revenue
        games
        ```

        **How to read it:** every dot is one of your games. Further to the right, a game has more rounds. In the middle, it has kept its promise exactly. The band gets narrow, because luck evens out with every round: four times as many rounds make it half as wide. Only 3 of 1,000 healthy games are outside of it by chance.

        There's only one dot outside, and it isn't Gold Kettle. **So where does Viking Reels lose the money?** A total never says that. Cut it into pieces, first by stake:

        ```sql
        SELECT stake, count(*) AS rounds,
               round(100 * sum(payout) / sum(stake), 1) AS rtp
        FROM rounds
        WHERE game = 'Viking Reels'
        GROUP BY stake ORDER BY stake;
        ```

        *You should see:*

        ```
        ┌───────────────┬────────┬────────┐
        │     stake     │ rounds │  rtp   │
        │ decimal(10,2) │ int64  │ double │
        ├───────────────┼────────┼────────┤
        │          1.00 │   6178 │   95.1 │
        │          2.00 │   4012 │   97.5 │
        │          5.00 │   2804 │   92.9 │
        │         10.00 │    944 │  131.9 │
        └───────────────┴────────┴────────┘
        ```

        The small stakes are fine. **Your turn.** Now take only the rounds for 10 euros, and cut them by month: add a condition to the `WHERE`, and put `month(day)` where `stake` is, in all three places.

        *You should see* three rows. The first two are near to 100, and with only 200 rounds each, that's normal. The third one isn't. Remember it for the question below.

        Leave DuckDB with `.quit`, answer the question, and run the checks. They run your three files on other months, too.
    """),
    "objectives": [
        "**Step 1:** the three months of the casino are there.",
        "**Step 2:** the view `money` in `sql/4.N_money.sql` has the GGR, the bonuses and the fees of every country and month.",
        "**Step 3:** the view `net_revenue` in `sql/4.N_ngr.sql` takes away the costs and the tax.",
        "**Step 4:** the view `game_rtp` in `sql/4.N_rtp.sql` says what each game has paid back.",
        "**Step 5:** you know which game is broken, and since when.",
    ],
    "check": checks.revenue_check,
    "questions": [
        {"id": "broken", "q": "Which message do you send to Sam?",
         "options": ["Gold Kettle pays back 114.6%. Please switch it off until the studio has looked at it",
                     "Viking Reels pays too much for stakes of 10 euros, and it began in November",
                     "Viking Reels pays too much for all stakes, and it has done so since September",
                     "No game is broken. Some players in Malta were lucky, and that evens out next month"],
         "answer": 1,
         "explain": "163.0% in November, after 94.4% and 102.5% in the months before. Sam can work with that: he knows which rounds, and since when. \"Malta is below zero\" was only the place where it hurt.",
         "nudge": "What did your last query show for the three months? And did the small stakes look normal?"},
        {"id": "join", "q": "Priya has repaired her report. She adds up each table by country and month first. Then she starts with the rounds, and joins the bonuses and the payments with a `LEFT JOIN`. What do you say?",
         "options": ["It's right now: every table is added up before the join, so nothing is counted twice",
                     "The bonuses are still counted several times, once for each round of the month",
                     "Nothing is counted twice, but the fees of Ireland in September are lost",
                     "The numbers are right, but a country without any bonuses gets lost"],
         "answer": 2,
         "explain": "Adding up first is the other good way out of a fan-out. But a `LEFT JOIN` only keeps the rows of its first table, and there were no rounds in Ireland in September. She needs a `FULL JOIN`, or your long list.",
         "nudge": "Which rows does a `LEFT JOIN` keep? And which table comes first in her query?"},
        {"id": "average", "q": "With the average of all rounds, Viking Reels was at 97.8%, and nobody would have looked at it. Why did that number hide the problem?",
         "options": ["`avg` leaves out all rounds in which the player got nothing back",
                     "The mistake began in November, and `avg` counts old rounds more than new ones",
                     "There are too few rounds of this game, so its average is only luck",
                     "Few rounds are for 10 euros, but a big part of the money is in them"],
         "answer": 3,
         "explain": "Only 944 of 13,938 rounds are for 10 euros, that's 7%. But they're 25% of all stakes. In an average of rounds, each of them counts as little as a round for 1 euro.",
         "nudge": "Look at the column `rounds` in the table with the stakes. How many of them are broken, and how much money is in one of these rounds?"},
    ],
    "hints": [
        {"cost": 1, "text": "In `sql/4.N_money.sql`, the three places are `status = 'used'`, `0, 0, fee` and `p.country, month`. In `sql/4.N_ngr.sql`, they are `greatest(m.ggr, 0)`, `(m.month < t.valid_to OR t.valid_to IS NULL)` and `ggr - bonuses - fees - tax`. In `sql/4.N_rtp.sql`, it's `100 * sum(r.payout) / sum(r.stake)`."},
    ],
    "codex": {"title": "The numbers of a casino: NGR, RTP and friends", "text": md("""
        | word | what it means |
        |---|---|
        | **Turnover** (handle) | all stakes together |
        | **GGR** | stakes − payouts, for settled bets |
        | **NGR** | GGR − bonuses − fees − taxes. Every company has its own list, so ask for it |
        | **RTP** | payouts ÷ stakes, over a long time |
        | **House edge** | 100% − RTP. In sports betting, people say **margin** or **hold** |
        | **Wagering requirement** | how often a player has to bet a bonus before they can take it out |
        | **FTD** | a player's first deposit. Marketing counts them |
        | **ARPU** | GGR or NGR ÷ active players in this time |
        | **Churn** | the share of players who don't come back. It's the other side of retention |
        | **LTV** | what a player brings in over their whole time (lifetime value), often compared with what it cost to win them |
        | **KYC** | "know your customer": checking who somebody is and how old they are, before they can take money out |

        **Facts that have nothing to do with each other** (rounds, bonuses, payments) are never joined directly. Either write them under each other with `UNION ALL` and zeros, and group once. Or add up each of them to the same grain, and use a `FULL JOIN`.

        **A value with a time** (a tax rate, a price, an exchange rate) is joined with its dates: `day >= valid_from AND (day < valid_to OR valid_to IS NULL)`. Let `valid_to` be the first day that doesn't count, so that there's never a hole and never a day with two rates.

        **Ratios:** first the sums, then the division. An average of percentages gives a tiny row as much weight as a huge one.

        **Small numbers jump.** Before you say that something is broken, look at how many rows are behind it. With four times as many, chance makes only half of the noise.
    """)},
    "debrief": [
        ("sam", "Found it! Since the update on 1 November, the new code pays the wins for stakes of 10 euros. And the old code … pays them, too. Both of them did their job very well. It has cost us €3,970."),
        ("daniel", "And three players in Malta have noticed it. They've made about 90 rounds each, only for 10 euros, only in this game. They haven't broken any rule. We have."),
        ("maya", "So the NGR is **€2,913**, and now I know where the rest is. And next month, it should be a lot more!"),
        ("lena", "Now there's a daily test: every game, its rounds, and how far it is from its promise. You'll meet these numbers in every iGaming interview. If you ask \"what do you take away for NGR?\", they know that you've really worked with it."),
    ],
}
