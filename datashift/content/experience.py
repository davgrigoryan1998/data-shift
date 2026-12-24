"""The experience round: the player's own stories, and a conversation where they tell them out loud.

An item is something that the player writes down once and can use in many interviews:
  kind      "opener" (almost every interview starts with it) or "story"
  asked     how interviewers ask for it
  parts     (id, label, what belongs in there)
  words     how long it should be. People say about WORDS_A_MINUTE words in a minute
  think     questions that help to remember something, for each kind of job
  example   how Jonas, Playline's QA engineer, tells it. The checks of the game have to like it (tests/test_rounds.py)
  weak      a version that many people tell, and what's wrong with it

A computer can count words and find numbers, but it can't tell if a story is good. So the checks only say what they really know.
"""
from __future__ import annotations

WORDS_A_MINUTE = 130

# (id, name, how an interviewer says it)
BACKGROUNDS = [
    ("qa", "Testing or QA", "You've worked in testing so far."),
    ("analyst", "Analysis or reporting", "You've worked with reports so far."),
    ("dev", "Development or support", "You've worked in software so far."),
    ("other", "Something else", "You haven't worked in data so far."),
]

STORY = [
    ("situation", "Where were you?", "One or two sentences. Which company or team, and what was going on? Only what a stranger needs to understand the rest."),
    ("task", "What was your job in it?", "One sentence. What did *you* have to do or decide?"),
    ("action", "What did you do?", "The longest part. Three or four steps, one after the other. Say *I*, and say why you did it like that."),
    ("result", "How did it end?", "What was different after that? A number is best: hours, errors, people, money. \"About 20\" is fine."),
    ("lesson", "What did you learn?", "One sentence. What do you do differently since then?"),
]

ITEMS = [
    {
        "id": "pitch", "kind": "opener", "icon": "mic", "title": "Tell me about yourself", "words": (80, 190),
        "asked": ["Tell me about yourself.", "Can you walk me through your CV?", "Who are you, in two minutes?"],
        "why": "This is the first question in almost every interview. They don't want your whole life. They want to know who's sitting there, and why you're the right person.",
        "parts": [
            ("now", "What do you do now?", "Your job, the kind of company, and what you do there all day. Two sentences."),
            ("proud", "What are you good at?", "One or two things that you've really done, with a number or the name of a tool."),
            ("next", "Why are you here?", "What you want to do next, and why at a company like this one. End with this, because then they ask about it."),
        ],
        "think": {
            "qa": ["Which data do you check, and for whom?", "What have you found that nobody else had seen?", "Which part of your week is already SQL or Python?"],
            "analyst": ["Who uses your reports, and what do they decide with them?", "Which report runs by itself because of you?", "Where do you repair data before you can use it?"],
            "dev": ["Which systems do you know from the inside?", "Where do you work with a database?", "What have you built that still runs today?"],
            "other": ["What do people come to you for?", "Where do you work with numbers or lists?", "What have you built in this course?"],
        },
        "example": {
            "now": "I'm a QA engineer at an online gaming company. For two years, I've been checking the data behind our reports: bets, payments and bonuses. Most of my day is SQL, and when I check the same thing three times, I write a Python script for it.",
            "proud": "Last year, I found out that late bets were missing in our daily numbers. Nobody had seen it for five weeks. After that, I built 14 checks that run every night, so now we hear about a problem before finance does.",
            "next": "At some point, I noticed that I like the pipeline more than the report. I don't only want to find the mistakes, I want to build the thing so that they can't happen. That's why I've learned Airflow and dbt, and why I'd like to work in a team like yours.",
        },
        "weak": ("Well, I was born in a small town, then I studied, then I had a few jobs, and now I work in testing. And I'm looking for something new.",
                 "It's a list of dates, and it could be anybody. After this, the interviewer still has no idea what to ask you."),
    },
    {
        "id": "why", "kind": "opener", "icon": "rocket", "title": "Why data engineering?", "words": (70, 190),
        "asked": ["Why do you want to become a data engineer?", "Why should we take somebody from another job?", "Why do you want to leave your job?"],
        "why": "If you come from another job, somebody will ask this. A good answer turns your old job into a reason *for* you.",
        "parts": [
            ("moment", "When did you notice it?", "A real moment when you wanted to be on the other side. Not \"data is the future\"."),
            ("proof", "What have you already done for it?", "Things that you can show: a project, a course, something at work. This is the part that they believe."),
            ("bring", "What do you bring with you?", "What can you do because of your old job that other beginners can't?"),
        ],
        "think": {
            "qa": ["When did you find the same mistake for the third time?", "When did you know what was wrong before the developers did?", "Who else in the team thinks first about what can go wrong?"],
            "analyst": ["When did you wait for data that somebody else had to deliver?", "When was a number wrong, and you couldn't repair it yourself?", "Who knows better than you what people need from a table?"],
            "dev": ["When did a problem with data interest you more than the screen in front of it?", "Which part of a project do you always take?", "Who else in a data team knows how to test and release code?"],
            "other": ["What did you enjoy the most in this course?", "When did you make something at work that saved time for everybody?", "What do you know about people or a business that a young programmer doesn't?"],
        },
        "example": {
            "moment": "Last spring, I reported the same kind of mistake for the third time: a table with double payments. The developers repaired it every time, and every time it came back. I kept thinking that I'd like to build that pipeline myself, so that a second run can't do any harm.",
            "proof": "So I started to learn it properly. I've built a whole data platform on my own laptop, with PostgreSQL, Airflow and dbt, and I can show it to you. At work, I moved three of our manual checks into a nightly job.",
            "bring": "From testing, I bring one thing that takes others years: I always ask first what can go wrong. Late data, double lines, a file that doesn't come. I've seen all of that, and I know what it costs.",
        },
        "weak": ("I've heard that data engineers earn well and that you can work from home. And testing is a bit boring.",
                 "It may be true, but it says nothing about why you'd be good at it. And talking badly about your old job always sounds like you'll do the same with the next one."),
    },
    {
        "id": "found", "kind": "story", "icon": "search", "title": "You found bad data", "words": (120, 290),
        "asked": ["Tell me about a problem that you solved.", "Tell me about a time when data was wrong.", "What was the hardest mistake that you ever had to find?"],
        "why": "The most important story for a data job. It shows how you think when something doesn't fit: step by step, and until you know the reason.",
        "parts": STORY,
        "think": {
            "qa": ["Which mistake did you find that was already live?", "When did all tests pass, and the number was still wrong?", "When did you find out *why* it happened, and not only that it did?"],
            "analyst": ["When did two reports show different numbers?", "When did you stop a report because something was strange?", "What did you have to clean again and again, until you asked where it came from?"],
            "dev": ["Which bug was in the data, and not in the code?", "When did a user see a wrong number before you did?", "What did you find in a log that nobody else had looked at?"],
            "other": ["When did a list, a bill or a plan not add up, and you found out why?", "Which boss task in this course was the hardest to understand?", "When did something look right, and you didn't believe it?"],
        },
        "example": {
            "situation": "At my company, finance gets a report about yesterday's bets every morning. In March, I compared one week of it with the live system, only because I had an hour left.",
            "task": "About 2% of the money was missing, every single day. It was my job to find out if that was real, and where it went.",
            "action": "First I checked if I was comparing the same thing: same days, same time zone, same currency. Then I took one single day and looked for the bets that were in the system but not in the report. All of them had been settled after midnight. So I read the code of the load. It only took new bets, and never looked at the old ones again. I wrote down five examples, showed them to the developer, and we changed the load so that it also takes everything that has changed. After that, I wrote a check that compares both sides every night.",
            "result": "We corrected five weeks of reports, about 90,000 euros. And the check has found two more problems since then, both of them before 8 in the morning.",
            "lesson": "A report that looks normal isn't a report that's right. Now I always compare with the source, also when nobody asks.",
        },
        "weak": ("We had some problems with the data in a report. We checked everything, and then the developers fixed it.",
                 "Who found it? How? And what was wrong? Nobody can ask a good question after that, so they ask the next candidate."),
    },
    {
        "id": "better", "kind": "story", "icon": "wrench", "title": "You made something better", "words": (120, 290),
        "asked": ["What are you proud of?", "Tell me about something that you automated.", "When did you do something that wasn't your job?"],
        "why": "Data engineers take away boring work from other people. If you've already done that in your job, you've done a small piece of data engineering.",
        "parts": STORY,
        "think": {
            "qa": ["What did you check by hand until you wrote a script?", "Which checklist, test data or report does the team still use?", "What takes ten minutes now, and took half a day before?"],
            "analyst": ["Which report runs by itself now?", "What did people ask you every week, until you gave them a page?", "Which spreadsheet did you replace?"],
            "dev": ["What did you automate that nobody had asked for?", "What did you make faster, and how much?", "Which old piece of code is easier to understand because of you?"],
            "other": ["What did you organise better: a list, a plan, a way of working?", "What do your colleagues still do the way that you showed them?", "What did you stop doing, because it wasn't needed?"],
        },
        "example": {
            "situation": "Before every release, our team checked the player reports by hand. Two people opened 30 pages, and compared the numbers with the database. That was half a day for both of them.",
            "task": "Nobody had asked me to change it. But I was one of the two people, and I knew that we got tired after ten pages.",
            "action": "I didn't start with a big tool. I took the five checks that had found the most mistakes in the last year, and I wrote them as SQL queries. Then I made a small Python script that runs them, and writes the result into our chat. For two releases, I did both: the script and the check by hand, so that everybody could see that the script finds the same things. After that, I asked the others which check they'd like to have next, and I added it together with them.",
            "result": "Now it takes ten minutes, and it's 22 checks instead of five. In the first three months, it found four mistakes that we'd have missed on page 25.",
            "lesson": "People trust a new tool when they can see it next to the old way for a while. And it's easier to start with five checks than with a hundred.",
        },
        "weak": ("I like to improve things. For example, I automated our tests, and everybody was very happy.",
                 "\"Everybody was happy\" is what people say when there's no result. How long did it take before, and how long does it take now?"),
    },
    {
        "id": "conflict", "kind": "story", "icon": "chat", "title": "Somebody didn't agree with you", "words": (120, 290),
        "asked": ["Tell me about a conflict at work.", "What do you do when a developer says that it isn't a bug?", "Tell me about a time when you had to say no."],
        "why": "They don't want to know who was right. They want to know if people still like to work with you after a discussion.",
        "parts": STORY,
        "think": {
            "qa": ["When did somebody say \"that's not a bug\"?", "When did you want to stop a release, and others didn't?", "Whom did you convince with an example instead of an opinion?"],
            "analyst": ["When did somebody want a number that you couldn't stand behind?", "When did two departments have two definitions for the same word?", "When did you say \"not today\", and what did you offer instead?"],
            "dev": ["When did you discuss a solution, and the other one won?", "When did somebody want it fast, and you wanted it right?", "Which code review was difficult, and how did it end?"],
            "other": ["When did a customer or a colleague want something that wasn't possible?", "When did you change your mind because of what somebody said?", "When did you have to tell your boss something that they didn't want to hear?"],
        },
        "example": {
            "situation": "Two days before a big release, I found out that some bonuses were in the report twice. It only happened when a player changed their country, so it was rare.",
            "task": "I had to say if we could go live. The developer said that it was too rare to matter, and he had promised the date to the marketing team.",
            "action": "I noticed that we were both only talking about our feelings, \"rare\" and \"important\". So I asked for one hour, and counted. In the last month, it had happened to 340 players, and it made the bonus costs 6,000 euros too high. Then I didn't write a long message. I went to the developer, showed him three examples, and asked what he needed to repair it in time. He said that he could remove the double lines for now, and solve the real reason in the next week. I agreed, and I wrote a check for it, so that we both could sleep.",
            "result": "We went live on time, with the right numbers. The real reason was solved six days later. And since then, that developer asks me early when he plans something with money.",
            "lesson": "Most discussions are about something that nobody has counted yet. So I count first, and talk after that.",
        },
        "weak": ("A developer didn't want to fix a bug, so I told his boss. In the end, I was right.",
                 "Maybe you were right. But everybody in the room is thinking about being that developer next year."),
    },
    {
        "id": "mistake", "kind": "story", "icon": "bug", "title": "Your own mistake", "words": (120, 290),
        "asked": ["Tell me about a mistake that you made.", "When did something go wrong because of you?", "What would you do differently today?"],
        "why": "Everybody who works with data breaks something one day. They want to know if you'll tell them, or if they'll have to find out.",
        "parts": STORY,
        "think": {
            "qa": ["What did you miss that a customer found?", "When did you test the wrong version, or in the wrong place?", "When did you say \"it's fine\", and it wasn't?"],
            "analyst": ["Which number did you have to take back?", "When did you forget a filter?", "When did you answer fast, and wrong?"],
            "dev": ["What did you delete that you still needed?", "Which release did you have to roll back?", "When did you change something small, and something big broke?"],
            "other": ["When did you forget something that others were waiting for?", "When did you understand a task wrong, and only noticed it at the end?", "Which mistake do you never make anymore, and why?"],
        },
        "example": {
            "situation": "In my first year, I prepared test data for a new payment page. For that, I changed the status of a few hundred payments with one SQL command.",
            "task": "I was working alone on it, on a Friday afternoon, so everything that happened was my responsibility.",
            "action": "I thought that I was connected to the test database. It was the copy that finance uses for its reports. After a minute, I saw that the names were real ones. I stopped, and wrote to my team lead and to finance at once, before I tried anything. I told them what I'd done, at what time, and which payments it was. Then I looked for a way back. There was a backup from the morning, so together with the database team, I took the old status from there and compared all lines before we wrote them back.",
            "result": "After 50 minutes, everything was as before. 312 payments had been wrong, and no report had gone out with them. Finance even thanked me for the quick message.",
            "lesson": "Since then, my connections to real data are red and read-only, and I run a SELECT before every UPDATE. I also showed that to the two people who started after me.",
        },
        "weak": ("I'm a perfectionist, so I don't really make mistakes. Sometimes I work too much.",
                 "Every interviewer has heard this a hundred times, and nobody believes it. A real mistake, told calmly, makes you stronger."),
    },
    {
        "id": "busy", "kind": "story", "icon": "flame", "title": "Too much at the same time", "words": (120, 290),
        "asked": ["How do you decide what to do first?", "Tell me about a time when you couldn't do everything in time.", "What do you do when everybody needs something from you?"],
        "why": "In a data team, there's always more work than people. They want to hear how you choose, and that you tell people early.",
        "parts": STORY,
        "think": {
            "qa": ["When did a release and a problem come on the same day?", "When was there no time to test everything? What did you test?", "What did you *not* do, and whom did you tell?"],
            "analyst": ["When did three people need a report on the same morning?", "How did you find out which one was really urgent?", "What did you say no to?"],
            "dev": ["When did something break in the middle of a project?", "What did you leave out to be in time?", "How did you tell people that it takes longer?"],
            "other": ["What does a really full day look like in your job?", "How did you choose, and what had to wait?", "Who was waiting, and what did you tell them?"],
        },
        "example": {
            "situation": "Last November, three things came on one Monday: a release on Wednesday, a new partner whose data had to be checked, and a report for the regulator that suddenly had empty fields.",
            "task": "I was the only tester that week, because my colleague was ill. So I had to decide what gets done, and what doesn't.",
            "action": "I made a small list with two questions: What happens if this isn't ready, and who's waiting? For the regulator, it was a fine. For the release, it was one more week. For the partner, nobody was waiting before December. So I started with the regulator, and I told the other two the same morning, not on Wednesday. For the release, I asked the team which parts had changed. I only tested those and the payments, and wrote down what I hadn't tested, so that everybody knew the risk.",
            "result": "The report went out one day before the deadline. The release was on time, with two small mistakes that we corrected the next day. The partner started a week later, and that was fine.",
            "lesson": "People can live with a \"no\" on Monday. They can't live with a surprise on Wednesday.",
        },
        "weak": ("I'm good at multitasking. When there's a lot to do, I just work longer until everything is finished.",
                 "This works for one week. They want to hear how you choose, because in their team, there's always something that has to wait."),
    },
    {
        "id": "learned", "kind": "story", "icon": "book", "title": "You learned something new", "words": (120, 290),
        "asked": ["Tell me about something that you learned quickly.", "How do you learn a new tool?", "What have you done to prepare for this job?"],
        "why": "If you change your job, this is the story that makes the rest possible. And you have a good one: you're building a whole data platform right now.",
        "parts": STORY,
        "think": {
            "qa": ["Which tool did you have to understand to be able to test it?", "What did you teach yourself, because waiting took too long?", "Which part of this course can you already use at work?"],
            "analyst": ["When was a spreadsheet not enough anymore, and what did you learn instead?", "What did you teach yourself to get your data faster?", "Which part of this course can you already use at work?"],
            "dev": ["When did you get a project in a language that you didn't know?", "How do you start with something new: a book, a video, a small project?", "Which part of this course was new to you?"],
            "other": ["What did you learn in the last two years, next to your job?", "How long did it take until you could use it?", "Which task in this course are you proud of?"],
        },
        "example": {
            "situation": "At the beginning of last year, our data team moved all its jobs to Airflow. I was the tester for these jobs, and I'd never seen Airflow before.",
            "task": "In six weeks, I had to be able to test the new jobs. That means I had to understand them, not only click on them.",
            "action": "I didn't want to begin with a video of ten hours. So I installed Airflow on my own laptop, and built one small job: read a file, count the lines, write the number into a table. Then I broke it on purpose. I stopped the database, I ran it twice, I took the file away. Every time, I wrote down what I saw and how I repaired it. After two weeks, I showed my list to a data engineer, and asked what was missing. From that, we made a test plan for the 18 real jobs.",
            "result": "We were ready one week early. With the plan, we found three jobs that wrote double lines when they ran twice. And today, new people in the team start with my list.",
            "lesson": "I learn the fastest when I build something small and then break it. That's also how I learned everything that I'd need for this job.",
        },
        "weak": ("I'm a fast learner. If you give me a new tool, I'll learn it.",
                 "Everybody says that. One small example is stronger than ten times \"fast\"."),
    },
]
ITEM = {i["id"]: i for i in ITEMS}
STORIES = [i["id"] for i in ITEMS if i["kind"] == "story"]

CV_LINE = "One line for your CV: a strong verb, what you did, and the result. For example: \"Built 22 automatic checks for player reports, and cut the work before each release from half a day to 10 minutes.\""

# Words that hide what you did. (pattern, what to do about it)
SOFT = [
    (r"\b(?:helped|assisted|supported)\b", "What exactly did you do? \"Helped\" can mean everything or nothing."),
    (r"\b(?:was|were|am|been) (?:responsible for|involved in|part of)\b", "This says where you were, not what you did. Use a verb: built, found, wrote, decided."),
    (r"\b(?:participated|took part)\b", "This says that you were there. What did you do?"),
    (r"\b(?:tried to|attempted to)\b", "Did it work? Then say that you did it. If not, say what you did after that."),
    (r"\b(?:etc|and so on|and stuff|things like that)\b", "Say the most important thing, and leave out the rest."),
    (r"\b(?:basically|actually|somehow|more or less)\b", "Leave this out, and the sentence gets stronger."),
    (r"\b(?:very|really|extremely|huge|a lot of)\b", "A number is stronger than this word."),
    (r"\b(?:their fault|his fault|her fault|stupid|lazy|idiots?)\b", "Don't blame anybody. The interviewer imagines how you'll talk about them one day."),
]

# ------------------------------------------------------------------ the conversation

# seconds that are too short, and too long
TIME = {"pitch": (35, 105), "why": (30, 105), "story": (45, 150), "remote": (25, 105)}

TICKS = {
    "pitch": ["I said what I do now, in one or two sentences", "I named one thing that I've really done", "I ended with why I'm here"],
    "why": ["I told them about a real moment", "I named something that I've already done for it", "I didn't say anything bad about my old job"],
    "story": ["I said what *I* did, step by step", "I said how it ended, with a number or a fact", "I answered the question that they asked"],
    "remote": ["I gave an example, not only an opinion", "I said how other people can see what I'm doing", "I said what I do when I'm stuck"],
}

# (id, question, the stories that fit, what they want to hear, the next question)
QUESTIONS = [
    ("wrong-data", "Tell me about a time when you found a problem in data that nobody else had seen.", ["found"],
     "How you search. First they want to hear why you didn't believe the number, and then each step until you knew the reason.",
     "How did you know that you'd found all of it?"),
    ("hardest", "What was the hardest problem that you've ever solved at work?", ["found", "better"],
     "What made it hard, in one sentence. Then how you made it smaller, piece by piece.",
     "Who else could have solved it?"),
    ("source", "Tell me about a time when data from outside was simply broken. What did you do?", ["found", "conflict"],
     "That you don't only repair it. You find out why, you talk to the people who send it, and you make sure that you notice it the next time.",
     "And if they'd said that they can't change it?"),
    ("proud", "Which piece of work are you most proud of?", ["better", "found", "learned"],
     "Something that you started and finished. And why it was important for others, not only for you.",
     "What would you do differently if you started again?"),
    ("own-idea", "Tell me about something that you did without anybody asking you.", ["better"],
     "That you see what's missing, and that you start small, so that nobody has to be afraid of it.",
     "What did your team say about it at the beginning?"),
    ("faster", "Have you ever made something faster or simpler for other people?", ["better"],
     "The time before, the time after, and who has that time now.",
     "Is it still running? Who looks after it?"),
    ("disagree", "Tell me about a time when somebody didn't agree with you.", ["conflict"],
     "That you wanted to understand the other side, and that you used facts. It's fine if you weren't right.",
     "How do you work with this person today?"),
    ("say-no", "A manager needs a number in an hour, and you know that the data isn't right. Have you been in a situation like that?", ["conflict", "found", "busy"],
     "That you don't give out a wrong number, and you also don't just say no. You say what you have, what's missing, and when it's ready.",
     "And if they'd said \"send it anyway\"?"),
    ("explain", "Tell me about a time when you had to explain something technical to somebody who isn't technical.", ["conflict", "found", "better"],
     "The words that you used for them. If you can say it simply now, they believe that you could do it then.",
     "How did you know that they'd understood it?"),
    ("own-mistake", "Tell me about a mistake that you made.", ["mistake"],
     "That you say \"I\", that you told somebody quickly, and what has been different since then.",
     "When did you tell your boss?"),
    ("broke", "When did something break because of you, and people were waiting?", ["mistake"],
     "What you did in the first ten minutes. Calm, honest, and one step after the other.",
     "Could it happen again today?"),
    ("priorities", "You have three urgent things on your table. How do you choose? Give me a real example.", ["busy"],
     "Your question for choosing, for example \"What happens if this is late?\". And that you told the others early.",
     "Who wasn't happy with it?"),
    ("deadline", "Tell me about a time when you couldn't finish something in time.", ["busy", "mistake"],
     "When you noticed it, when you said it, and what you delivered instead.",
     "How do you plan it today?"),
    ("new-tool", "How do you learn a tool that you've never seen before? Tell me about the last time.", ["learned"],
     "A way that works, with a small project in it. Not only a list of videos.",
     "What did you understand wrong at the beginning?"),
    ("prepare", "You haven't worked as a data engineer yet. How do we know that you can do it?", ["learned", "better", "found"],
     "Something that they can look at: a project, a script, a check that runs. And no excuses.",
     "Which part of the job will be the hardest for you?"),
]
QUESTION = {q[0]: q for q in QUESTIONS}

REMOTE = [
    ("seen", "You'd work from home on most days. How do we notice that things are moving?",
     "Small pieces of work that people can see: tickets, small pull requests, a short message at the end of the day. And that you write down what you decide.",
     "And how do you notice that somebody else is stuck?"),
    ("stuck", "You're at home, you're stuck, and nobody answers. What do you do?",
     "How long you try it alone, for example half an hour. Then a question in writing, with what you've tried. And that you have something else to do until somebody answers.",
     "Show me how you'd write that question."),
    ("apart", "You'll see your team only twice a month. How do you make that work?",
     "That you don't wait until somebody calls you. You ask, you write things down, and you use the days together for what's difficult from far away.",
     "What do you miss when you work from home?"),
]
REMOTES = {r[0]: r for r in REMOTE}

# "Do you have any questions for us?" (question, fit, why)
BACK = [
    ("What would I work on in the first three months?", 2, "It shows that you already see yourself there. And you find out if they have a plan for you."),
    ("What happens here when a pipeline breaks at night?", 2, "It shows that you know the job. And the answer tells you how your nights will look."),
    ("What's the biggest problem with your data at the moment?", 2, "Now they're talking, and you're listening. Often this turns into the best part of the interview."),
    ("Who would I learn from at the beginning?", 2, "Important for your first job as a data engineer, and it's fine to say that. A team without an answer isn't a good place to start."),
    ("How do people work together when most of them are at home?", 2, "A good way to find out if \"remote\" is something that they're good at, or only something that they allow."),
    ("How many days of holiday do I get?", 1, "A fair question, but not for this person. Ask it when they've said that they want you."),
    ("What does your company do?", 0, "You should know that before you come. Read their page for ten minutes, and ask about something that you found there."),
    ("No, I think everything is clear.", 0, "Most people say this, and it sounds like you don't really care. Always have three questions with you."),
]
BACK_PICKS = 2

HELLO = "In this part, I'd like to get to know you. I'll ask you a few questions about your work, and there's nothing to calculate. Take a moment before you answer. That's not rude, that's smart."

# (at least this many good answers of six, verdict)
VERDICTS = [
    (6, "I could follow every story, and I know what you did in each of them. I'd like to have you in my team."),
    (4, "That was a good conversation. You're through to the next round, and I already know what I'll tell my colleagues about you."),
    (2, "I like how you work. But in some of your answers, I had to look for the important part. Practise those, and come back."),
    (0, "I think that you've done more than you told me today. Prepare your stories first, and then let's try it again."),
]

# How their old job sounds in the new one. (what you did, how a data team says it)
TRANSLATE = {
    "qa": [("I tested reports", "I checked that the numbers in a report are the same as in the source"), ("I wrote test cases", "I decided which rules the data has to follow, and what happens if it doesn't"),
           ("I did regression tests", "I made sure that a change in the pipeline didn't change old numbers"), ("I reported bugs", "I found the reason for wrong data, and showed it with examples"),
           ("I prepared test data", "I built data sets with the difficult cases in them: late, double and empty")],
    "analyst": [("I made reports", "I built tables and pages that people decide with"), ("I cleaned data in Excel", "I wrote down the rules for clean data, and used them every week"),
                ("I answered questions from sales", "I found out what people need, and turned it into a definition"), ("I updated the numbers every Monday", "I ran a weekly pipeline by hand, and I know every place where it can break")],
    "dev": [("I worked on the backend", "I know how an app writes the data that a pipeline reads"), ("I fixed bugs", "I read logs and code until I found the reason"),
            ("I did releases", "I've brought changes to real users, with tests and a way back"), ("I answered support tickets", "I know what happens to people when data is wrong")],
    "other": [("I looked after the lists", "I kept data complete and correct, and people counted on it"), ("I trained new colleagues", "I can explain difficult things so that people can use them"),
              ("I organised the plan", "I made sure that things happen in the right order, also when something is late"), ("I talked to customers", "I found out what people really need, before anybody built it")],
}
