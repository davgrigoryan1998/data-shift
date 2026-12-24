"""The design round: "How would you build this?" at the four companies of the interview practice.

A case has five parts, in the order of a real design round:
  questions  the player may ask only ASKS of them. (question, answer, note, fit, why)
             fit 2: the answer changes the design. 1: nice to know. 0: a wasted minute. `note` is the short version for the player's notes
  tables     `choices`: what one line is, and one more decision. `homes` and `columns`: which column belongs into which table
  slots      the parts of the pipeline, from left to right. Every option has a fit, and sometimes two of them are good
  then       what the interviewer asks when the design is on the board. `fit` and `why` may be functions of the player's own picks,
             because "What happens if it runs twice?" has another answer in every design
  talk       what a good summary has in it. `good` is one

fit 2 is a good answer, 1 works but has a price, 0 doesn't do what the interviewer asked for.
Every question needs a good answer for every design that the player can build. tests/test_rounds.py tries all of them.
"""
from __future__ import annotations

ASKS = 4        # questions that there's time for


def ask(q, a, note, fit, why):
    return {"q": q, "a": a, "note": note, "fit": fit, "why": why}


def opt(id, text, detail, fit, why):
    return {"id": id, "text": text, "detail": detail, "fit": fit, "why": why}


def say(text, fit, why):
    return {"text": text, "fit": fit, "why": why}


def either(test, yes, no):
    """One answer for the designs where `test` is true, and another one for all the others."""
    return lambda p: yes if test(p) else no


# ------------------------------------------------------------------ Applebox: a report once a day

_twice = lambda p: p["write"] == "append"                                       # noqa: E731
_all_night = lambda p: p["source"] in ("main", "copy") or p["write"] == "rebuild"   # noqa: E731
_live = lambda p: p["source"] == "stream" or p["run"] == "minutes"              # noqa: E731

APPLEBOX = {
    "id": "sales", "company": "applebox", "title": "The report at 8 in the morning", "minutes": 25, "level": 1,
    "what": "Yesterday's sales, every morning, without a spreadsheet",
    "ask": "Every morning, our managers want to see what we sold the day before: by day, by country and by kind of product. "
           "At the moment, a colleague copies the numbers into a spreadsheet by hand, and they're often wrong. How would you build this?",
    "questions": [
        ask("When do people need the numbers, and how new must they be?",
            "At 8 in the morning, with everything until midnight. During the day, nobody looks at them.",
            "Needed at 8:00, with everything until midnight. Nobody looks during the day.", 2,
            "This decides between once a night and all day long. It's the first thing to ask, every time."),
        ask("What counts as a sale? What about orders that come back?",
            "Only paid orders. People can send things back for 30 days, and then the sale has to disappear from the old day.",
            "Only paid orders. A refund can come 30 days later, and it has to leave the old day.", 2,
            "Now you know that old days can change. Without this, your report would be right in the morning and wrong a week later."),
        ask("Where are the orders now?",
            "In the PostgreSQL database of the shop. The shop needs it all day and all night, so please don't make it slow. There's a read-only copy.",
            "The orders are in the shop's PostgreSQL. It mustn't get slow. There's a read-only copy.", 2,
            "You always share the source with somebody. Now you know who that is, and that there's a copy."),
        ask("How many orders do you get?",
            "About 20,000 a day. On Black Friday, it was 150,000.",
            "20,000 orders a day, 150,000 on the busiest day.", 2,
            "With this number, you can say \"that's small, so I'll take the simple way\". Without it, you're guessing."),
        ask("Do products ever move to another category?",
            "Yes, a few every month. And the managers want to see old sales in the old category.",
            "Products change their category. Old sales stay in the old one.", 2,
            "Data that describes something also changes. This question decides how you build the table with the products."),
        ask("How many people will look after it?",
            "Two: you, and a colleague who also does other things.",
            "Two people look after it.", 1,
            "A good question, because a small team needs a simple design. But it comes after the ones about the problem itself."),
        ask("Do you use Spark or Kafka?",
            "No. Do you think that we need them?",
            "No Spark and no Kafka so far.", 0,
            "This asks for tools before the problem is clear. And now you have to answer the question yourself."),
        ask("Which colours should the chart have?",
            "Hm. Can we talk about that when there is a chart?",
            "", 0,
            "It's a detail for the last day of the project. You have only a few minutes for questions."),
    ],
    "tables": {
        "choices": [
            {"id": "grain", "name": "One line", "q": "Let's start with the tables. What is one line in your main table?", "options": [
                opt("line", "One product in one order", "", 2, "The smallest thing that was sold. From here, you can add up to orders, days, countries and categories."),
                opt("order", "One order", "", 0, "An order can have a lamp and a backpack in it. Then you can't say how much of the money was for lamps, and that's what the managers ask for."),
                opt("day", "One day in one country", "", 0, "Good for the first chart, and for nothing else. Nobody can open the number and see what's in it."),
                opt("customer", "One customer, with the sum of their orders", "", 0, "Then the days are gone, and the report is about days."),
            ]},
            {"id": "history", "name": "Changes", "q": "A desk lamp moves from Home to Office. What happens in your table with the products?", "options": [
                opt("versions", "It gets a second line. Both have a first and a last day", "", 2, "Old sales find the old category, and new ones the new category. People call this a type 2 dimension."),
                opt("overwrite", "The category is changed, in the one line that every product has", "", 0, "Then all old lamps move to Office as well, and last year's report changes. The managers don't want that."),
                opt("copy", "I write the category into every sale", "", 1, "The old sales are safe, so it works. But when a category was a mistake, you have to correct thousands of sales."),
                opt("new", "It becomes a new product with a new number", "", 0, "Then nobody can see anymore how the lamp sold over the whole year."),
            ]},
        ],
        "homes": [("fact", "fct_order_lines"), ("product", "dim_product"), ("customer", "dim_customer"), ("out", "Leave it out")],
        "columns": [
            ("order_id", "fact", "It belongs to the sale. With it, you can find a line again, and compare with the shop."),
            ("ordered_on", "fact", "The day of the sale. Every question of the managers starts with it."),
            ("quantity", "fact", "You add it up, so it's a fact."),
            ("amount", "fact", "You add it up, so it's a fact."),
            ("product_name", "product", "It describes the product. Once is enough, not in every sale."),
            ("category", "product", "It describes the product, and here you can keep its history."),
            ("country", "customer", "It describes the customer. You filter by it, but you never add it up."),
            ("signed_up_on", "customer", "It describes the customer."),
            ("card_number", "out", "Nobody needs it for this report. And what you don't store can't be stolen."),
        ],
    },
    "slots": [
        {"id": "source", "name": "Read", "icon": "database", "q": "How do you get the orders out of the shop?", "options": [
            opt("changed", "The copy, only what's new", "From the read-only copy, take what changed since the last run", 2, "The shop doesn't notice it. And a refund changes the order, so it comes along by itself."),
            opt("copy", "The copy, everything", "From the read-only copy, take all orders, every night", 1, "Simple, and always right. For a small shop, that's fine. But every night it reads millions of old lines."),
            opt("main", "The shop's database, everything", "Every night, read all orders from the database that the shop uses", 0, "Nora asked you not to make the shop slow, and people also buy lamps at night."),
            opt("stream", "Every change, at once", "Each change in the database goes to Kafka", 1, "It works, and one day they may need it. But for a report once a day, two people would look after a lot of machines."),
        ]},
        {"id": "raw", "name": "Keep", "icon": "folder", "q": "Where does the data go first?", "options": [
            opt("raw", "Into a raw area, unchanged", "Exactly as it came, with the time of the load", 2, "When your calculation was wrong, you correct it and run it again. You don't have to ask the shop a second time."),
            opt("report", "Straight into the report", "Calculate at once, and store only the finished numbers", 0, "The first question will be \"Why is this number so low?\". And you'll have nothing to look at."),
            opt("clean", "Only the good lines", "Throw away what looks wrong, and keep the rest", 0, "Then you never find out what you threw away. Keep it, mark it, and count it."),
            opt("memory", "It stays in the script", "In memory, until the report is ready", 0, "If the script stops, everything is gone. And tomorrow, nobody can check today."),
        ]},
        {"id": "write", "name": "Write", "icon": "table", "q": "How do you write the new lines into your main table?", "options": [
            opt("append", "Add them", "INSERT what you've read. That's one short command, and the fastest of all ways", 0, "If the job runs twice, every sale is in there twice. And a refund never removes the old line."),
            opt("replace", "Replace the days", "Delete the days that changed, and write them again, in one transaction", 2, "Run it once or five times: the result is the same. And old days get corrected."),
            opt("merge", "Update or insert", "MERGE: a line that's there is updated, and a new one is added", 2, "Run it once or five times: the result is the same. Only watch out for a product that somebody removed from an order: MERGE has to delete that line, too."),
            opt("rebuild", "Build it all again", "Empty the table, and fill it with all years, every night", 1, "Always right, and so simple that it's the best choice for a small table. But it gets slower with every month."),
        ]},
        {"id": "run", "name": "Run", "icon": "clock", "q": "When does it run, and who starts it?", "options": [
            opt("airflow", "At night, with a scheduler", "Airflow at 2:00. It tries again, and writes to you when it fails", 2, "Six hours before anybody looks. That's enough time for a second try, and for you."),
            opt("cron", "At night, with cron", "At 2:00, on a server. Errors go into a log file", 1, "It runs. But nobody reads log files, so a manager will tell you that it failed."),
            opt("click", "Somebody starts it", "The analyst clicks a button in the morning, so a person always sees if something goes wrong", 0, "Until that person is on holiday. It's the spreadsheet again, with a button."),
            opt("minutes", "Every five minutes", "So that the numbers are always new", 0, "Nobody looks at them before 8. That's 288 runs a day where one would do, and each of them can fail."),
        ]},
        {"id": "check", "name": "Check", "icon": "shield", "q": "How do you know that the numbers are right?", "options": [
            opt("compare", "Compare with the shop", "Count the orders and add up the money on both sides. If they're different, don't publish", 2, "The only check here that would find a missing or a double sale. And it finds it before the managers do."),
            opt("rows", "Is there anything at all?", "Stop if there are no lines for yesterday", 1, "A good first check. But half of a day also has lines."),
            opt("look", "Look at the chart", "If it looks normal, it's fine", 0, "A day that's 5% too low looks completely normal."),
            opt("green", "No error, no problem", "If the job is green, the numbers are right", 0, "\"Green\" only says that the script came to its last line. The worst mistakes are green."),
        ]},
    ],
    "then": [
        {"id": "again", "q": "Last night, your job stopped in the middle, and it was started again. What's in your table now?", "options": [
            say("The same as after one good run.", either(_twice, 0, 2),
                either(_twice, "Not in your design. With INSERT, the lines of the first try are still there, and now they count twice.",
                       "Right. A second run changes nothing. People call that idempotent, and it's a good word to say here.")),
            say("Some sales are in there twice. I have to change how I write.", either(_twice, 2, 0),
                either(_twice, "True for your design, and it's much better to say it than to hope that nobody asks. Replace the days, or use MERGE.",
                       "Not in your design. You don't just add lines, so a second run can't make them double. Trust your own design!")),
            say("The first half of the day. The second run sees that there's something, and stops.", 0, "Then half a day would be missing until somebody notices. A second run should repair things."),
            say("I'd empty the table by hand and start it again.", 0, "At 2 at night, and every time? A second run has to be safe without you."),
        ]},
        {"id": "refund", "q": "On the 20th, somebody sends back a lamp that they bought on the 3rd. What happens to the 3rd?", "options": [
            say("The next run sees the refund, and corrects the 3rd.", either(_twice, 0, 2),
                either(_twice, "Your next run reads the order. But it only adds lines, so the old sale stays where it is.",
                       "Right, that's what I asked for at the beginning. And you didn't have to do anything special for it.")),
            say("Nothing, and that's a problem: my job never changes old lines.", either(_twice, 2, 0),
                either(_twice, "True for your design, and good that you see it. When old days can change, INSERT alone isn't enough.",
                       "It's not true for your design: the way you write also corrects old lines.")),
            say("Nothing. The 3rd is finished.", 0, "I told you that the sale has to disappear from the old day."),
            say("I put a minus on the 20th.", 1, "Many companies do it like that, because then old reports never change. But I asked for something else, so talk to me first."),
        ]},
        {"id": "stream", "when": lambda p: not _live(p), "q": "Everybody talks about streaming. Why don't you use it here?", "options": [
            say("The numbers are for 8 in the morning. With a stream, more can break, and nobody would see a difference.", 2, "You start with what people need, not with the tool. That's the answer that I was hoping for."),
            say("Streams lose data when a server stops, and with money, that's not good enough.", 0, "They don't have to. If you build them well, nothing gets lost. It just isn't needed here."),
            say("Streaming is only for very big companies.", 0, "Size isn't the reason. A small company needs it, too, when somebody has to act within seconds."),
            say("Good idea. I'll change my design, so that the managers see every sale at once and don't have to wait until the morning.", 0, "I only asked why. If you have a good reason for your design, keep it, and tell me the reason."),
        ]},
        {"id": "always", "when": _live, "q": "Nobody looks at this before 8. Why does yours run all day?", "options": [
            say("You're right. Once a night is enough here, so I'd take the simpler way.", 2, "Changing your mind for a good reason is a strength. And you said the reason."),
            say("New numbers are always better than old ones.", 0, "They're better for somebody who uses them. Here, nobody does."),
            say("One day, you may need it.", 1, "Maybe. But two people would pay for it from the first day, with their evenings."),
            say("Then the managers can look whenever they want, and they never have to ask us for new numbers.", 0, "I told you that they don't. Listen to the answers that you get!"),
        ]},
        {"id": "grow", "q": "In two years, we'll have 50 times more orders. What breaks first?", "options": [
            say("Not much, because a run only touches the days that changed. I'd split the table by day, too.", either(_all_night, 0, 2),
                either(_all_night, "But yours doesn't. It works through all the years every night, so it gets slower and slower.",
                       "Right. A million orders a day is still a normal size for a warehouse.")),
            say("The step that goes through everything, every night. Then I'd only take what changed.", either(_all_night, 2, 0),
                either(_all_night, "Exactly. You know where the weak place is, and what you'd do about it. And until then, simple is fine.",
                       "But you don't have a step like that. Your design already works with what changed.")),
            say("Everything. One database can't do that, so I'd start with Spark now, and then we're ready for every size.", 0, "50 times 20,000 is a million orders a day. A normal warehouse doesn't even get warm."),
            say("The server. I'd buy a bigger one every year.", 0, "That helps for a year. I'd like to hear which part of your design gets slow, and why."),
        ]},
    ],
    "walk": "The way of one order, from the shop to the report",
    "good": "The managers need yesterday's sales at 8 in the morning, so once a night is enough. At 2, Airflow starts the job. It reads the orders that changed "
            "since the last run, from the read-only copy, so the shop doesn't notice. I keep them unchanged in a raw area.\n\n"
            "From there, I build the main table: one line for each product in an order, with the quantity and the money. Next to it, there are two tables that describe things: "
            "products and customers. The products keep their history, so old sales stay in the old category.\n\n"
            "I always replace whole days. So a second run changes nothing, and a refund corrects the old day. Before I publish, I count the orders and add up the money, "
            "here and in the shop. If they're different, the managers see the last good report with a note, and I get a message.\n\n"
            "I left out streaming, because nobody would see the difference. If the numbers were needed during the day, I'd change that first.",
    "learn": {"ask": ["9.1", "3.4"], "tables": ["4.2", "5.4"], "pipeline": ["3.3", "6.3"], "then": ["2.B", "3.B"]},
}


# ------------------------------------------------------------------ Hummi: money, late data and closed months

_shows = lambda p: p["grain"] == "play" and p["close"] in ("version", "forget")     # noqa: E731
_gone = lambda p: p["files"] == "delete"                                            # noqa: E731
_closed = lambda p: p["close"] == "version"                                         # noqa: E731

HUMMI = {
    "id": "artists", "company": "hummi", "title": "What do we owe the artists?", "minutes": 30, "level": 2,
    "what": "Money for every play, once a month, and nobody may doubt it",
    "ask": "We pay artists every time somebody listens to one of their songs. Once a month, finance needs to know how much we owe to each of them. "
           "Today, that's a script that only one person understands, and last month it was wrong. How would you build it?",
    "questions": [
        ask("When does a play count?", "After 30 seconds. Shorter ones cost us nothing.",
            "A play counts after 30 seconds.", 2,
            "Without this, you'd build a perfect pipeline that counts the wrong thing."),
        ask("Can plays arrive late?", "Oh yes. People listen on planes. The phone sends everything when it's online again, sometimes a week later.",
            "Plays can arrive a week late.", 2,
            "So there are two times: when somebody listened, and when you heard about it. Half of your design depends on that."),
        ask("What happens after the artists are paid?", "Finance closes the month on the 10th. After that, the number in the books can't change anymore.",
            "Finance closes a month on the 10th. After that, it can't change.", 2,
            "Late plays and closed months don't fit together. Better that you find this out now than on the 11th."),
        ask("Is the rate the same for everybody?", "No, every contract has its own. And some of them change in the middle of a month.",
            "Every contract has its own rate, and rates change in the middle of a month.", 2,
            "Now you know that you need the history of the contracts, not only the rate of today."),
        ask("How many plays are there, and how do they come in?", "About 40 million a day. The phones send them as JSON files into our cloud storage.",
            "40 million plays a day, as JSON files in cloud storage.", 2,
            "That's more than a billion a month. It's too much for a simple script, and normal for a warehouse or for Spark."),
        ask("How long do you have to be able to explain a payment?", "Seven years. Artists have lawyers.",
            "Every payment must be explained for seven years.", 2,
            "This decides what you keep. A number without the plays behind it is worth nothing in front of a lawyer."),
        ask("Which cloud do you use?", "AWS. But names don't matter to me here. Ideas do.",
            "They use AWS.", 1,
            "Fine to know, but your design would be the same in every cloud."),
        ask("Which song is number one at the moment?", "Ha! I'd have to look. Does that help you?",
            "", 0,
            "A bit of small talk is nice. But not while the clock is running."),
    ],
    "tables": {
        "choices": [
            {"id": "grain", "name": "One line", "q": "What is one line in your main table?", "options": [
                opt("play", "One play that counts", "", 2, "When an artist asks \"Which plays?\", you can show them. And you can add up to songs, artists and months."),
                opt("song", "One song in one month", "", 1, "Small and fast, and a good second table on top of the first. Alone, it can't explain why March is so low."),
                opt("artist", "One artist in one month", "", 0, "That's the bill, not the table behind it. Nobody can check it."),
                opt("listener", "One listener on one day", "", 0, "It says who listened, but not to which song. So you can't pay anybody."),
            ]},
            {"id": "rate", "name": "Rates", "q": "The rate of a contract changes on 15 March. How do you store that?", "options": [
                opt("versions", "The contract gets a second line. Both have a first and a last day", "", 2, "Every play finds the rate that was valid on its day. Today, and also in seven years."),
                opt("change", "I change the rate in the contract, and write the old one into a comment", "", 0, "Then the plays from 1 to 14 March get the new rate, too. And if you count February again, that changes as well."),
                opt("average", "March gets the average of both rates", "", 0, "That's wrong for every single play. And it depends on when people listened, too."),
                opt("copy", "Every play gets its rate when I count it", "", 1, "The old rates are safe, so it works. But if somebody typed a wrong rate, you have to correct millions of plays."),
            ]},
        ],
        "homes": [("fact", "fct_plays"), ("song", "dim_song"), ("contract", "dim_contract"), ("out", "Leave it out")],
        "columns": [
            ("play_id", "fact", "The number of the play. With it, you find the ones that came twice."),
            ("played_at", "fact", "When somebody listened. This decides the month and the rate."),
            ("received_at", "fact", "When you heard about it. Without it, you can't tell which plays were late."),
            ("seconds_played", "fact", "It belongs to the play, and it decides if the play counts."),
            ("title", "song", "It describes the song. Once is enough, not in 40 million lines a day."),
            ("artist", "song", "It describes the song."),
            ("rate", "contract", "It belongs to the contract, together with the days when it's valid."),
            ("valid_from", "contract", "The first day of this version of the contract."),
            ("listener_email", "out", "You pay for plays, not for people. Finance doesn't need to know who listened."),
        ],
    },
    "slots": [
        {"id": "files", "name": "Keep", "icon": "folder", "q": "The files with the plays arrive all day. What do you do with them?", "options": [
            opt("keep", "Keep them as they are", "Nobody changes a file. There's a folder for each day when they arrived", 2, "They're your proof for seven years. And when your code was wrong, you can count again."),
            opt("parquet", "Keep them, and add a copy in Parquet", "The files stay. The copy makes reading fast and cheap", 2, "The files are your proof, and with Parquet you only read the columns that you need."),
            opt("delete", "Load them, then delete them", "Everything is in the warehouse, and storing the same data twice only costs money", 0, "Storage is cheap, and a payment without proof is expensive. When your code was wrong, there's no way back."),
            opt("repair", "Repair them", "Correct wrong lines in the files, so that everything after it is clean", 0, "After that, nobody can say what the phone really sent. Correct things later, in a step that everybody can read."),
        ]},
        {"id": "twice", "name": "Clean", "icon": "scissors", "q": "A phone with a bad connection sometimes sends the same play twice. What do you do?", "options": [
            opt("id", "One line for each play_id", "The phone gives every play a number. The first line with that number stays", 2, "One play, one number, one payment. It also helps when you read a whole file twice."),
            opt("distinct", "SELECT DISTINCT", "Remove lines that are completely the same", 1, "It works as long as both copies are really the same. One column like received_at is enough, and both of them stay."),
            opt("song", "One play for each person, song and day", "More than that isn't normal, and it also stops people who want to cheat", 0, "Somebody who loves a song listens five times. Then the artist should be paid five times."),
            opt("leave", "Leave them in", "It's only a few, and the artists will be happy", 0, "Finance won't be. And nobody can explain the difference to them."),
        ]},
        {"id": "day", "name": "Sort", "icon": "clock", "q": "A play from 31 January arrives on 2 February. Where does it belong?", "options": [
            opt("played", "January, when it was played", "Sort by played_at, and also keep the day when it arrived", 2, "The artist gets the right month and the right rate. And you can still see that it was late."),
            opt("arrived", "February, when it arrived", "Then a day never changes after it's over", 0, "That's easy for you. But the artist gets the wrong month, and maybe the wrong rate."),
            opt("job", "The day when the job counts it", "It's always clear when that was", 0, "Then the same plays give other numbers when the job runs again."),
            opt("never", "Nowhere", "Only plays that arrive on the same day count", 0, "Everybody who listens on a plane would listen for free. The artists' lawyers would like to know about that."),
        ]},
        {"id": "count", "name": "Count", "icon": "chart", "q": "What does the counting?", "options": [
            opt("spark", "Spark, every night", "It reads the days that got new plays, and writes these days again", 2, "Many workers share the job. And even a whole month again is no problem."),
            opt("sql", "SQL in the warehouse, every night", "The table is split by day. Only the days that got new plays are built again", 2, "40 million lines a day are normal for a warehouse. And everybody in the team can read SQL."),
            opt("loop", "A Python script with a loop", "It opens every file, and adds one for each play", 0, "For one day, that's fine. But one month again means 1.2 billion plays in one loop. If it stops after five hours, you start from zero."),
            opt("counter", "A counter for each artist", "A stream adds one with every play", 0, "Nobody needs this number live. And a counter can't be explained: when it's wrong, you only have a wrong number."),
        ]},
        {"id": "close", "name": "Close", "icon": "lock", "q": "On the 10th, finance pays for January. What happens to your January?", "options": [
            opt("version", "It's closed", "The result is saved, and never changes. What comes later is paid as a correction in the next month", 2, "The number in the books stays the number in your table. And nobody loses money."),
            opt("open", "It stays open", "The table is always right, also for old months", 0, "Then the table says one thing, and the bill says another. Nobody can tell what was paid."),
            opt("forget", "It's closed, and the rest is lost", "Plays that arrive after the 10th don't count", 1, "Simple, and some contracts allow it. But it's the artists' money, so that's not your decision alone."),
            opt("excel", "Finance gets a file", "They have the numbers, so you can delete the details", 0, "And when a lawyer comes in three years, you have a file that says \"it's right because it's in here\"."),
        ]},
    ],
    "then": [
        {"id": "twelve", "q": "An artist writes: \"I got 12 euros too little for March.\" How do you find out if that's true?", "options": [
            say("I open the closed March and list their plays, each one with its rate.", either(_shows, 2, 0),
                either(_shows, "Two minutes of work, and you can send them the list. That's what the whole thing is for.",
                       "Your design can't do that. You need every single play, and a March that stays as it was on the 10th.")),
            say("I can't show that. I'd need every single play, and a March that doesn't change anymore.", either(_shows, 0, 2),
                either(_shows, "But you can! Your table has every play, and your March is closed. Know your own design.",
                       "That's honest, and you see exactly what's missing. I'd rather hear that than a nice story.")),
            say("I calculate March again and look at the new number.", 0, "If it's different, you only know that something is different. You still don't know what we paid, or why."),
            say("For 12 euros, I'd just pay them.", 0, "And next month, 500 artists write to us. I also want to know if the other numbers are right."),
        ]},
        {"id": "late", "q": "On 12 April, a phone sends 300 plays from 28 March. What happens?", "options": [
            say("They belong to March, and they're paid as a correction with April.", either(_closed, 2, 0),
                either(_closed, "Right. March stays closed, the artist gets the money, and everybody can see where it comes from.",
                       "That would be a good way, but your design doesn't have it. You'd have to add it first.")),
            say("There's no good place for them in my design. I'd close March, and pay what comes later as a correction.", either(_closed, 0, 2),
                either(_closed, "But that's exactly what you've built. Trust your design!",
                       "Good. You found the hole yourself, and you know how to close it.")),
            say("They count as plays of 12 April.", 0, "Then they're in the wrong month, and maybe they get the wrong rate."),
            say("I open March again and count them.", 0, "Finance has closed March. Your table and the books would never be the same again."),
        ]},
        {"id": "wrong", "q": "It's September. We've just found out that since June, plays counted after 20 seconds, not after 30. What do you do?", "options": [
            say("I correct the code, count June to August again from the files, and give finance the difference.", either(_gone, 0, 2),
                either(_gone, "From which files? In your design, they were deleted after loading.",
                       "That's why you keep the files. And you don't just change the old months, you show the difference.")),
            say("I'd like to count again, but I've deleted the files. I should have kept them.", either(_gone, 2, 0),
                either(_gone, "Honest, and you've learned the most important rule here: keep what you were given.",
                       "But you still have them. That's the best part of your design!")),
            say("I correct the code. From now on, it's right.", 0, "And the three months before? We've paid money for them, and it was the wrong amount."),
            say("I correct the code, and take 5% off the old months. That's close enough, and it's done before the weekend.", 0, "Every artist has other songs. For some of them, nothing changes, and for others a lot."),
        ]},
        {"id": "notice", "q": "One night, something goes wrong, and all plays of the 5th are in the table twice. Who notices it?", "options": [
            say("A check, in the same night: every play_id may be there only once.", 2, "Two short checks, and nobody has to get up at night. And if they fail, the numbers don't go out."),
            say("Finance, on the 10th.", 0, "Then it's a bad day for both of you. They should never be the first ones who notice."),
            say("Nobody has to. The scheduler starts the job once a night, so it never runs twice.", 0, "It will. A second try, a colleague who clicks again, a file that comes twice: it happens in every company."),
            say("I do. I look at the chart every morning.", 0, "Also on holiday? And would you see it in a month with 1.2 billion plays?"),
        ]},
    ],
    "walk": "The way of one play, from the phone to the payment",
    "good": "Finance pays once a month and closes the month on the 10th. After that, we have to be able to explain every cent for seven years. So it's more important that the numbers can be checked than that they're fast.\n\n"
            "The files from the phones stay as they are, sorted by the day when they arrived. Every night, a job takes the new ones. It keeps one line for each play_id, "
            "removes what's shorter than 30 seconds, and sorts the plays by the day when somebody listened. Only the days that got new plays are written again.\n\n"
            "The main table has one line for each play that counts. The contracts have a first and a last day, so every play finds the rate of its own day.\n\n"
            "On the 10th, I save the result of the month, and it never changes again. Plays that come later are paid as a correction in the next month. "
            "Every night, two checks have to be right before anybody sees the numbers: no play_id twice, and not more plays than in the files.\n\n"
            "I left out live numbers. If the artists want to see a counter, I'd build it next to this, and never pay with it.",
    "learn": {"ask": ["3.4", "9.1"], "tables": ["4.2", "5.4"], "pipeline": ["2.3", "11.5"], "then": ["2.B", "3.B"]},
}


# ------------------------------------------------------------------ Kickaway: a map that's one minute old

_kafka = lambda p: p["arrive"] in ("keyed", "plain")        # noqa: E731
_reads = lambda p: p["update"] in ("job", "consumer")       # noqa: E731

KICKAWAY = {
    "id": "scooters", "company": "kickaway", "title": "Where are the empty scooters?", "minutes": 30, "level": 2,
    "what": "A map for the street team that's never older than a minute",
    "ask": "When a battery is almost empty, our street team has to find the scooter and put in a new one. For that, they need a map with all scooters and their batteries. "
           "At the moment, they drive around and look. How would you build it?",
    "questions": [
        ask("How old may the map be?", "A minute is fine. After ten minutes, somebody has taken the scooter, and my team drives there for nothing.",
            "The map may be one minute old. Ten minutes are too much.", 2,
            "Now you have a real reason for a stream. In most projects, the answer is \"tomorrow morning is fine\"."),
        ask("How many scooters are there, and how often do they send something?", "5,000 scooters, and each one sends a message every ten seconds.",
            "5,000 scooters, one message every ten seconds: 500 a second.", 2,
            "Say the result out loud: 500 messages a second. That's a stream, but not a big one."),
        ask("What happens when a scooter has no network?", "It keeps its messages and sends them later, all at once. We have some very nice tunnels here.",
            "Without network, messages come late, and all at once.", 2,
            "So the newest message isn't always the last one that arrives. Many candidates only think of this when the map is wrong."),
        ask("What's in a message? And can it come twice?", "A message number, the scooter, the time, the place and the battery. And yes, sometimes the same one comes twice.",
            "Every message has a number, and it can come twice.", 2,
            "The number is the important part. With it, a double message is no problem."),
        ask("Does anybody need the old messages?", "Yes, our planners. Once a week, they look at the last twelve months, to find places where scooters are missing.",
            "Planners look at the last twelve months, once a week.", 2,
            "So it's two things that you have to build: a map of now, and a history. Good that you know it before you draw."),
        ask("Are we allowed to keep where people went?", "Good that you ask. After 30 days, we may only keep the part of the city, not the exact place.",
            "After 30 days, only the part of the city may stay, not the exact place.", 2,
            "A place and a time can tell you where somebody lives. Ask this early, because later it's very hard to change."),
        ask("How many people will look at the map?", "About thirty.",
            "Thirty people use the map.", 1,
            "Nice to know: the map itself is small. But it's the messages that decide the design."),
        ask("Which company builds your scooters?", "Three different ones. Why?",
            "", 0,
            "If you ask something, know what you'd do with the answer."),
    ],
    "tables": {
        "choices": [
            {"id": "grain", "name": "One line", "q": "First, the table for the planners. What is one line?", "options": [
                opt("message", "One message from a scooter", "", 2, "From this, you can build everything else: rides, empty batteries, busy places."),
                opt("state", "One scooter, with its newest message", "", 0, "That's a good table, but for the map. It only knows about now, and the planners look at twelve months."),
                opt("ride", "One ride", "", 1, "Good for some questions. But a scooter that stands around with an empty battery has no rides, and that's what this is about."),
                opt("hour", "One city in one hour", "", 0, "Then the places are gone, and the planners are looking for places."),
            ]},
            {"id": "map", "name": "Map", "q": "And the table behind the map?", "options": [
                opt("newest", "One scooter, with its newest message", "", 2, "5,000 lines, today and in three years. So the map is always fast."),
                opt("same", "The same table. The map looks for the newest message of each scooter", "", 0, "After one week, that's 300 million lines. And thirty people ask for the newest ones all day long."),
                opt("low", "One scooter with a low battery", "", 1, "Small and useful. But when the battery is new, something has to remove the line again. And the team can't see the other scooters."),
                opt("street", "One street, with the number of scooters", "", 0, "Then the team knows that there's an empty scooter in the street, but not which one."),
            ]},
        ],
        "homes": [("fact", "fct_messages"), ("scooter", "dim_scooter"), ("area", "dim_area"), ("out", "Leave it out")],
        "columns": [
            ("message_id", "fact", "The number of the message. With it, you find the ones that came twice."),
            ("sent_at", "fact", "When it happened. This decides which message is the newest."),
            ("received_at", "fact", "When it arrived. The difference tells you how late the messages are."),
            ("battery", "fact", "Every message has a new value."),
            ("area_id", "fact", "Every message says where the scooter is. The table with the areas only has their names."),
            ("model", "scooter", "It describes the scooter, and it's the same in every message."),
            ("bought_on", "scooter", "It describes the scooter."),
            ("city", "area", "It describes the area. Once is enough, not in 43 million messages a day."),
            ("rider_name", "out", "The team looks for batteries, not for people."),
        ],
    },
    "slots": [
        {"id": "arrive", "name": "Receive", "icon": "waves", "q": "5,000 scooters are talking at the same time. Where do the messages arrive?", "options": [
            opt("keyed", "In Kafka, with the scooter as the key", "All messages of one scooter stay in one line, one after the other", 2, "Kafka takes the messages and keeps them, also when your program has a break. And with the key, they stay in their order."),
            opt("plain", "In Kafka, without a key", "Every message goes to any partition", 1, "It works. But two messages of the same scooter can overtake each other, so everything after it has to be more careful."),
            opt("app", "In the database of the app", "The scooters write straight into a new table", 0, "Riders need this database to unlock a scooter. With 500 more writes a second, a problem on one side is a problem on both."),
            opt("file", "In a file every hour", "A server collects them, and you load the file", 0, "Then the map is up to an hour old. Ines said one minute."),
        ]},
        {"id": "update", "name": "Update", "icon": "refresh", "q": "What brings a message to the map?", "options": [
            opt("job", "A streaming job", "Spark or Flink reads all the time, and updates the line of the scooter", 2, "Made for this, and it can grow. It needs somebody who knows it, so say that, too."),
            opt("consumer", "A small program", "A consumer in Python reads all the time, and updates the line of the scooter", 2, "Enough for 500 messages a second, and everybody understands it. Start two of them, so that one can fail."),
            opt("minutes", "A job every five minutes", "Airflow starts it. It reads everything that's new, and updates the lines of these scooters", 1, "Simpler, and for many maps that would be the best answer. But Ines asked for one minute."),
            opt("night", "A job every night", "It's quiet then, so nobody waits", 0, "In the morning, the team would see where the scooters were yesterday."),
        ]},
        {"id": "late", "name": "Order", "icon": "clock", "q": "A message comes out of a tunnel, eight minutes late. There are already newer ones. What happens?", "options": [
            opt("newer", "The map takes it only if it's newer", "It compares sent_at with what's there. The history keeps it anyway", 2, "The map stays right, and the planners don't lose anything."),
            opt("last", "The last one wins", "What arrives last is on the map", 0, "Then the scooter jumps back into the tunnel, and your team drives there."),
            opt("drop", "It's too late, so it's thrown away", "For the map, and for the history", 1, "The map is right. But the planners never see what happens in and around the tunnels."),
            opt("wait", "It waits for the others", "All messages wait for ten minutes, and then they're sorted, so that the order is always right", 0, "Then everything is in perfect order, and ten minutes old."),
        ]},
        {"id": "history", "name": "Store", "icon": "folder", "q": "And the twelve months for the planners?", "options": [
            opt("lake", "Parquet files, one folder for each day", "A second reader writes them. After 30 days, a job leaves only the part of the city", 2, "Cheap, and fast for big questions. The map doesn't notice it, and you keep the rule about the 30 days."),
            opt("topic", "They stay in Kafka", "The planners read the topic from the beginning", 0, "For every question, they'd read a year of messages, one after the other. Kafka is a diary, not a library."),
            opt("same", "In the table of the map", "It has everything already", 0, "It has one line for each scooter. The old ones are gone after ten seconds."),
            opt("postgres", "One big table in PostgreSQL", "Every message, for all time", 0, "That's almost 16 billion lines a year. And the exact places would be in there after 30 days, so it's not even allowed."),
        ]},
        {"id": "watch", "name": "Watch", "icon": "bell", "q": "How do you find out that it's broken?", "options": [
            opt("age", "How old is the newest message?", "There's an alarm after two minutes, and when the readers fall behind", 2, "This is what your team feels: an old map. It finds every problem on the way, also ones that you haven't thought of."),
            opt("call", "The street team calls", "They look at the map all day", 0, "They will, and they won't be friendly. An old map looks exactly like a new one."),
            opt("cpu", "Is the server very busy?", "There's an alarm when it has too much to do, or when the disk is nearly full", 1, "Good to know. But a program that has stopped makes a server very calm."),
            opt("daily", "A check every morning", "Are there lines in the table?", 0, "When everything has stopped, the old lines are still there. And the morning is late for a map of now."),
        ]},
    ],
    "then": [
        {"id": "crash", "when": _kafka, "q": "The program behind your map stops at 3:00. At 3:20, it's back. What happens then?", "options": [
            say("It goes on where it stopped, reads the twenty minutes quickly, and the map is right again.", 2, "Right. Kafka has kept the messages, and it knows how far you've read. 600,000 messages, that's a few minutes."),
            say("It starts with the newest message, and leaves out the twenty minutes.", 1, "For the map, that even works: every scooter sends something new after ten seconds. But if the history does the same, the planners get a hole."),
            say("It reads everything from the beginning, to be safe. One message too many is better than one that's missing.", 0, "Those are days of messages, and the map has to wait for all of them."),
            say("The scooters send their messages again.", 0, "They've sent them, and Kafka has them. It's not their job to know about your program."),
        ]},
        {"id": "repair", "when": lambda p: p["arrive"] == "app", "q": "On Sunday night, the app's database gets an update, and it's off for an hour. What does that do to your map?", "options": [
            say("It stops as well, because everything arrives in the same place. I'd put Kafka in between.", 2, "Right. Now each side can have a break without the other one. That's the main reason for Kafka here."),
            say("Nothing. The map has its own table.", 0, "Its own table, but in the same database. When that's off, all tables are off."),
            say("Nothing. The scooters have nothing to do at night, and the messages will simply come after the update.", 0, "They send a message every ten seconds, day and night. And the street team works at night."),
            say("The team can use yesterday's map for an hour.", 0, "After ten minutes, the scooter is gone. I told you that at the beginning."),
        ]},
        {"id": "hour", "when": lambda p: p["arrive"] == "file", "q": "At 10:05, a battery is empty. When does my team see it?", "options": [
            say("At 11, with the next file. That's too late, so every message has to be sent at once.", 2, "Good, you compare your own design with what I asked for. And you change it where it doesn't fit."),
            say("At 10:06.", 0, "How? The next file comes at 11."),
            say("At 11. An empty battery isn't going anywhere, so one hour more or less makes no difference to anybody.", 0, "But there's somebody who wants to ride now. And the battery that was low at 10:05 has been in three other streets since then."),
            say("As soon as they load the page again.", 0, "The page can only show what's in the table. And the table waits for the file."),
        ]},
        {"id": "twice", "q": "The same message comes twice. What happens?", "options": [
            say("On the map, nothing: it writes the same values again. In the history, every message_id stays only once.", 2, "Two places, two reasons. That's a very complete answer."),
            say("That can't happen, because Kafka makes sure that every message arrives exactly once, whatever the scooter does.", 0, "Kafka can do that for its own second tries. But here, the scooter sends it twice, and for Kafka those are two messages."),
            say("I count all messages, and divide by two.", 0, "Only some of them come twice. Now all of your numbers are wrong."),
            say("Nothing. Twice is better than never.", 1, "For the map, that's true. But the planners count messages, and then some places look too busy."),
        ]},
        {"id": "simple", "when": _reads, "q": "A job every five minutes would be much simpler. Why don't you do that?", "options": [
            say("Because your team needs one minute. For the planners, I do work with files, because there nobody is in a hurry.", 2, "You use the difficult thing only where it's needed. I like that."),
            say("Because nobody works with batches anymore.", 0, "Almost everybody does. It's the right answer for most questions, only not for this one."),
            say("Because a stream makes fewer mistakes.", 0, "Both can be right, and both can be wrong. A stream is even harder to get right."),
            say("Good idea, I'll change it.", 1, "Five minutes could be a deal. But I said one minute, so ask me first what I'd lose."),
        ]},
        {"id": "gone", "when": lambda p: not _reads(p), "q": "My team gets there, and the scooter is gone. What's wrong with the map?", "options": [
            say("It's too old, because my job doesn't run all the time. For one minute, a program has to read the messages without a break.", 2, "Exactly. You see where your design doesn't fit, and you know what to do."),
            say("Nothing. Somebody was faster.", 0, "Every time? Look at your own design: how old is the map when they start driving?"),
            say("I'd start the same job every ten seconds.", 1, "You'd get there. But a job that starts 8,640 times a day is a stream, only built the hard way."),
            say("The map needs a button to load it again.", 0, "They can press it as often as they like. The table behind it doesn't change."),
        ]},
        {"id": "grow", "q": "Next year, we'll have 50,000 scooters. What do you change?", "options": [
            say("More partitions, and more readers that share them. The map has 50,000 lines then, and that's still small.", either(_kafka, 2, 0),
                either(_kafka, "Right. 5,000 messages a second, and the design stays the same. That's the nice thing about Kafka.",
                       "Partitions of what? There's no Kafka in your design.")),
            say("The place where the messages arrive. 5,000 a second are too much for it, so I'd put Kafka there.", either(_kafka, 0, 2),
                either(_kafka, "Kafka is there already, and 5,000 a second are easy for it.",
                       "Good, you know the weakest place in your design, and what to do about it.")),
            say("A scooter sends only one message a minute.", 1, "That's cheap, and maybe it's enough. But then the map gets older, so we have to decide it together."),
            say("A bigger computer.", 0, "And the year after that? I'd like to hear which part gets too small."),
        ]},
    ],
    "walk": "The way of one message, from the scooter to the map",
    "good": "The street team needs a map that's not older than a minute, and the planners need twelve months of history. So I build two ways from the same messages.\n\n"
            "The scooters send about 500 messages a second into Kafka, with the scooter as the key, so they stay in their order. A small consumer reads them all the time and updates one table "
            "with one line for each scooter. It only writes if the message is newer than what's there. So a late message from a tunnel doesn't move the scooter back, and a double one changes nothing.\n\n"
            "A second reader writes all messages into Parquet files, with a folder for each day, and every message_id only once. After 30 days, a job removes the exact places and keeps only the part of the city.\n\n"
            "If a program stops, it goes on where it was, because Kafka keeps the messages. And there's an alarm when the newest message is older than two minutes, because an old map looks just like a new one.\n\n"
            "I'd start with the small consumer, and take Spark or Flink when there are many more scooters or more difficult questions.",
    "learn": {"ask": ["12.1", "9.1"], "tables": ["4.2", "5.4"], "pipeline": ["12.4", "12.6"], "then": ["12.5", "12.B"]},
}


# ------------------------------------------------------------------ Fennbank: no number is better than a wrong one

_waits = lambda p: p["start"] == "all"              # noqa: E731
_versions = lambda p: p["correct"] == "version"     # noqa: E731

FENNBANK = {
    "id": "balance", "company": "fennbank", "title": "One balance that everybody believes", "minutes": 35, "level": 3,
    "what": "Three systems, three answers, and an auditor at the door",
    "ask": "Every morning, our risk team wants to know how much money each customer had with us at the end of the day before: accounts, cards and loans together. "
           "We have three systems with three answers, and every department believes its own. How would you build one number that everybody believes?",
    "questions": [
        ask("How do the three systems give me their data?", "Each one writes a file every night. Accounts and cards at 1 o'clock. Loans too, but sometimes they come at 5.",
            "Three files a night. Two come at 1:00, the loans sometimes at 5:00.", 2,
            "Three sources never come at the same time. Now you know that somebody has to wait, and for how long."),
        ask("How do I know that two files talk about the same person?", "Accounts and loans use the same customer number. Cards have their own, and there's a list that connects them. About one card in a hundred isn't on it.",
            "Cards have their own customer numbers. For 1 in 100, the connection is missing.", 2,
            "\"Together\" is the hardest word in the whole task. This question finds out why."),
        ask("What's worse: a late number, or a wrong one?", "A wrong one. If you aren't sure, show no number, and tell us why.",
            "No number is better than a wrong one.", 2,
            "In other companies, it's the other way round. This answer decides what your checks do when they find something."),
        ask("Can a day that's over still change?", "Yes, corrections come up to five days later. And an auditor can ask what we believed at the time.",
            "Corrections come up to five days later. Auditors ask what we believed at the time.", 2,
            "That's two different things: what's true about Tuesday, and what you thought about it on Wednesday."),
        ask("When does a day end?", "At midnight, our time. But the card system works in UTC.",
            "A day ends at midnight, local time. The cards use UTC.", 2,
            "It sounds like a silly question. But every night, for an hour or two, the systems don't agree about what day it is."),
        ask("Who may see the numbers?", "Twelve people in the risk team. And I want to know who looked at what.",
            "Only 12 people may see it, and it must be written down who looked.", 2,
            "In a bank, this is part of the design, not something for later."),
        ask("How many customers do you have?", "300,000. For you, that's not much, I think.",
            "300,000 customers.", 1,
            "Always worth asking. Here, the answer is \"small\", so you can choose the simple tools."),
        ask("Could an AI find out which system is right?", "I'd like to keep my job.",
            "", 0,
            "A balance isn't something that you guess. It has to be calculated, and somebody has to be able to check it."),
    ],
    "tables": {
        "choices": [
            {"id": "grain", "name": "One line", "q": "What is one line in your main table?", "options": [
                opt("account", "One account on one day, with its balance", "", 2, "You can see which system a number comes from, and you can add up the accounts of a customer. That's maybe half a million lines a day, so it's still small."),
                opt("customer", "One customer on one day, with the balance", "", 1, "It answers today's question. But when the number is wrong, you can't see which of the three systems it was."),
                opt("booking", "One booking", "", 1, "You need the bookings to check the balance. But for one balance, you'd add up everything since the account was opened."),
                opt("today", "One customer, with the balance of today", "", 0, "Tomorrow, yesterday is gone. And the auditor asks about March."),
            ]},
            {"id": "add", "name": "Sums", "q": "What may people do with the column `balance`?", "options": [
                opt("accounts", "Add it up over accounts, but never over days", "", 2, "1,000 euros that lie there for 30 days are still 1,000 euros, not 30,000. People call this semi-additive."),
                opt("all", "Add it up over whatever they like", "", 0, "Then somebody adds up a month, and every customer is 30 times richer."),
                opt("days", "Add it up over days, but never over different accounts", "", 0, "It's the other way round. The accounts of one customer belong together, but the days don't."),
                opt("nothing", "Only look at it", "", 0, "Then they can't even put the accounts of one customer together, and that's the question."),
            ]},
        ],
        "homes": [("fact", "fct_balances"), ("account", "dim_account"), ("customer", "dim_customer"), ("out", "Leave it out")],
        "columns": [
            ("day", "fact", "Every line is about one day."),
            ("account_id", "fact", "Every line is about one account. With the number, you find everything else about it."),
            ("balance", "fact", "The number that everything here is about."),
            ("loaded_at", "fact", "It says when you learned about this number. You need it for the auditor."),
            ("account_type", "account", "It describes the account: a current account, a card or a loan."),
            ("opened_on", "account", "It describes the account."),
            ("customer_name", "customer", "It describes the customer. And here it's easy to say who may see it."),
            ("risk_class", "customer", "It describes the customer. It changes, so this table should keep the history."),
            ("card_pin", "out", "Nobody may ever store this outside of the card system. If it's in the file, tell somebody today."),
        ],
    },
    "slots": [
        {"id": "start", "name": "Wait", "icon": "clock", "q": "The three files don't come at the same time. When do you start?", "options": [
            opt("all", "When all three are there", "The job looks for them. If one is missing at 6:00, it calls somebody", 2, "You never calculate with half of the data. And there are still two hours to do something."),
            opt("two", "At 2:00", "With the files that are there", 0, "On some nights, the loans are missing. Then a customer with a big loan suddenly looks rich."),
            opt("seven", "At 7:00", "Until now, all of them were always there by then", 1, "It works on most days. But \"always\" isn't a check: on the day when a file is missing, nobody hears about it."),
            opt("each", "With every file", "Each file changes the balance when it arrives, so people see something new as early as possible", 0, "Between 1:00 and 5:00, the number is only half right, and it doesn't say so."),
        ]},
        {"id": "keep", "name": "Keep", "icon": "folder", "q": "What do you do with the files first?", "options": [
            opt("raw", "Keep them, and lock them", "Unchanged, one folder for each day, and nobody can write there", 2, "This is your proof. When somebody asks where a number comes from, you can go back to the first file."),
            opt("tables", "Load them, then delete them", "Everything is in the raw tables", 1, "Raw tables are a good idea. But for an auditor, the file itself is better proof, and it costs almost nothing to keep it."),
            opt("replace", "Replace yesterday's files", "There's always one file for each system", 0, "Then you can't do any day again. And corrections come up to five days later."),
            opt("hand", "Repair them first", "A colleague corrects wrong lines, and then you load them, so that everything after it is clean", 0, "Then the bank has a balance that somebody typed. Marek would like to know who."),
        ]},
        {"id": "connect", "name": "Connect", "icon": "plug", "q": "One card in a hundred has no customer. What do you do with these cards?", "options": [
            opt("unknown", "Show them as \"unknown\"", "They stay in the total, and the card team gets a list every morning", 2, "No money disappears, everybody can see the problem, and the right people can solve it."),
            opt("inner", "Leave them out", "An INNER JOIN only takes cards that have a customer", 0, "The money disappears without a word. That's how you get a fourth answer next to the other three."),
            opt("guess", "Compare names and birthdays", "Same name and same birthday, so it's the same person, and no card is left without a customer", 0, "Until two people have the same name and birthday. Then one of them gets the debts of the other."),
            opt("stop", "Stop", "There are no numbers until every card has a customer", 0, "It sounds careful. But it's one in a hundred every day, so there would never be any numbers."),
        ]},
        {"id": "correct", "name": "Write", "icon": "table", "q": "On Friday, a correction for Tuesday arrives. What do you do?", "options": [
            opt("version", "Write a new version of Tuesday", "The old one stays, with the time until it was valid", 2, "Now you can answer both questions: what's true about Tuesday, and what you believed on Wednesday."),
            opt("again", "Write Tuesday again", "Delete the day, and write it with the new numbers", 1, "The number is right, and it's safe to run twice. In most companies, that's enough. But here, an auditor asks what you believed before."),
            opt("friday", "Put the difference on Friday", "Old days never change, and at the end of the week, the total is right", 0, "Then Tuesday stays wrong, and now Friday is wrong as well."),
            opt("wait", "Always wait five days", "Then no more corrections can come", 0, "The numbers would be right, and five days old. The risk team asks about yesterday."),
        ]},
        {"id": "check", "name": "Check", "icon": "shield", "q": "What has to be true before anybody sees the numbers?", "options": [
            opt("books", "The books agree", "For every account: yesterday's balance plus today's bookings is today's balance. And the total is the same as in the general ledger", 2, "This is how banks have done it for 500 years. It finds a single missing booking."),
            opt("shape", "The table is clean", "One line for each account, and no empty balance", 1, "You need this, too. But a wrong number also looks clean."),
            opt("near", "It's close to yesterday", "The total changed by less than 5%", 1, "A good alarm for big accidents. But one wrong account is far too small for it."),
            opt("green", "The job is green", "All steps ran without an error", 0, "That only means that nothing crashed. The three systems are green every day, and look where we are."),
        ]},
    ],
    "then": [
        {"id": "missing", "q": "It's 8 o'clock, and the file with the loans still isn't there. What does the risk team see?", "options": [
            say("The last complete day, and a note: the loans are missing, so there are no new numbers yet.", either(_waits, 2, 0),
                either(_waits, "No wrong number, a clear reason, and they can still work. That's what I asked for.",
                       "Not in your design. It has already started without the loans, because it doesn't check what's there.")),
            say("New numbers without the loans, and they don't know about it. My job has to wait for all three files.", either(_waits, 0, 2),
                either(_waits, "But your job does wait. You've already solved this!",
                       "True, and good that you say it yourself. A job has to look what's there, not only at the clock.")),
            say("The new numbers, with the loans of yesterday. They don't change much.", 0, "On most days, that's true. But I told you: if you aren't sure, no number."),
            say("An empty page.", 1, "Better than a wrong number. But with the last complete day and a reason, they can at least do something."),
        ]},
        {"id": "march", "q": "A colleague adds up the balances of all the days in March. What do you tell them?", "options": [
            say("You can't add up a balance over days. Take the last day of March, or the average.", 2, "Right. And if you write it in the description of the column, the next person won't ask."),
            say("It's fine, if no day is missing.", 0, "Then somebody with 1,000 euros has 31,000 euros in March. I'd like to have an account like that."),
            say("Use DISTINCT, because the same balance is there many times, and you only want to count it once.", 0, "Then two days with the same balance count once, and two different ones twice. Now it's just another wrong number."),
            say("I'd first look if there are double lines in the table.", 1, "A good habit. But here, the data is right, and the question is wrong."),
        ]},
        {"id": "auditor", "q": "In May, an auditor asks: \"On 5 March, how much did you think that this customer had on 3 March?\"", "options": [
            say("I look for the version of 3 March that was valid on 5 March.", either(_versions, 2, 0),
                either(_versions, "One query, and the auditor goes home. That's why you keep both times.",
                       "There are no versions in your design, so there's nothing to look for.")),
            say("My tables can't answer that. I need versions of every day.", either(_versions, 0, 2),
                either(_versions, "But you have them! That's the best part of your design.",
                       "True. And you know what you'd have to add. That's a much better answer than \"no idea\".")),
            say("I take the files from that time and calculate it again.", either(lambda p: p["keep"] == "raw", 1, 0),
                either(lambda p: p["keep"] == "raw", "Possible, because you've kept them. But it takes an afternoon, and you also need the code from March.",
                       "Which files? In your design, the original ones are gone.")),
            say("Nobody has ever asked me that.", 0, "Then you've never worked in a bank. I told you about the auditors at the beginning."),
        ]},
        {"id": "forty", "q": "Your total and the general ledger are 40 euros apart. The risk team is waiting. What do you do?", "options": [
            say("I don't publish. I compare system by system, then account by account, until I find it.", 2, "Good, and you have a plan. 40 euros can also be two big mistakes that almost cancel each other out."),
            say("I publish. 40 euros of 900 million is nothing, and the risk team can't work without numbers.", 0, "Maybe it's one mistake of 40 euros. Maybe it's 5,000,040 too much in one place, and 5,000,000 too little in another."),
            say("I publish it with a note, and look for the 40 euros after that.", 1, "In a shop, that would be the right answer. But here, I said: if you aren't sure, no number."),
            say("I add a line with 40 euros, and call it \"other\".", 0, "That's not solving it, that's hiding it. In a bank, people lose their job for that."),
        ]},
    ],
    "walk": "The way of one balance, from the system to the risk team",
    "good": "The risk team needs one number for each customer in the morning, and no number is better than a wrong one. So this design is slow where it has to be, and it stops when something isn't right.\n\n"
            "At night, the job waits until all three files are there. If one is missing at 6, it calls somebody, and the team sees the last complete day with a note. The files are kept as they are, and nobody can change them.\n\n"
            "The main table has one line for each account and day. Before that, I change the times of the cards from UTC to our time, so that all three systems mean the same day. "
            "Cards without a customer stay in the total as \"unknown\", and the card team gets a list.\n\n"
            "A correction makes a new version of the day, and the old one stays. So we can say what's true, and also what we believed at the time. "
            "Before anybody sees the numbers, the books have to agree: yesterday plus the bookings is today, for every account, and the total is the same as in the general ledger.\n\n"
            "Only the twelve people of the risk team can read it, and every look is written down. I didn't use any big tools, because half a million lines a day is small.",
    "learn": {"ask": ["8.B", "9.1"], "tables": ["4.2", "5.4"], "pipeline": ["6.3", "7.4"], "then": ["3.B", "7.B"]},
}


CASES = [APPLEBOX, HUMMI, KICKAWAY, FENNBANK]
CASE = {c["id"]: c for c in CASES}

# What a design round looks like. (name, minutes, text)
PHASES = [
    ("Ask", "Find out what they really need. You have time for four questions, so choose the ones that change your design."),
    ("Tables", "Say what one line is, before you draw anything. Then every column gets its place."),
    ("Pipeline", "Put the parts together, from the source to the people. Simple is good, if it does what they need."),
    ("What if?", "It runs twice, data comes late, everything grows. Now they want to see if you know your own design."),
    ("Explain it", "Two minutes, out loud, from the beginning to the end. In a real interview, this is what they remember."),
]

TALK = ["Who needs it, and when", "What one line in the main table is", "", "What happens when it fails or runs twice", "One thing that I left out, and why"]

# (at least this many percent, verdict)
VERDICTS = [
    (85, "That's close to how I'd build it. And you knew what happens when it breaks. We'd like to make you an offer."),
    (70, "That's a good design. I'd do one or two things differently, but we can talk about that when you work here. You're through to the next round."),
    (50, "I liked some of it. But a few of your choices don't fit what I told you at the beginning. Read my notes, and draw it again."),
    (0, "Thank you for your time. I think you started to draw before you knew what I need. Look at my notes, and try it again."),
]
