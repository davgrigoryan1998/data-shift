"""Job ads: the reader finds what an ad really asks for, the game never claims too much, and the ads stay private."""
import datetime as dt
import json
import random
import re
import time
import unittest
from unittest import mock

from tests import helpers
from tests.test_server import HOST, request
from datashift import game, jobs, live
from datashift.content import LEVELS, MISSIONS
from datashift.content import market as M
from datashift.content.experience import ITEMS
from datashift.game import GameError

SENIOR = """Senior Data Engineer
🎯 What You'll Actually Do
Own our batch + streaming pipelines, star schemas and marts. Keep idempotency, late arrivals and partitioning under control.
Take care of PII, GDPR and access controls.
💪 What You Bring
4+ years building production data systems
SQL that others learn from, Python you're proud of
Reports for the business (Power BI / Tableau / Redash)
ETL/ELT orchestration: Airflow/Prefect or similar
CI/CD for data, tests, lineage, contracts, monitoring
✨ Nice to Have (tell us if you've got it)
Kafka (or similar streaming), ClickHouse, dbt
Containers & orchestration (Docker/K8s); IaC (Terraform)
🎁 What We Offer
Fully remote (EU-friendly time zones) or an office in Bratislava if you like offices
TOP-Salary, English classes and AWS certificates
🧰 Our Day-to-Day Stack (representative)
Python, SQL, Airflow/Prefect, Kafka, dbt, Docker/K8s, GitHub Actions"""

PROSE = """Junior Data Engineer
We're Nordwind, a team of 40 people who sell train tickets. For more than 12 years, we have helped people travel. We are looking for someone who writes SQL every day and knows some Python. You'll go to our partners and excel at explaining things. Experience with Tableau or Power BI is a plus. Java is not required. You don't need a degree. Salary: 2,500 - 3,200 EUR per month. The office is in Tallinn, and you can work from home 3 days a week."""

RUSSIAN = """Data Engineer
О компании
Мы — финтех, 10 лет на рынке. Используем Kubernetes.
Обязанности:
- Разработка ETL-процессов на Airflow
Требования:
- Опыт работы от 2 лет
- Уверенный SQL (PostgreSQL), Python
- Английский B1
Будет плюсом:
- Spark, Kafka
Условия:
- Удалённая работа, ДМС"""

ONE_LINE = "Data Engineer. Requirements: SQL, Python, Snowflake or BigQuery. Nice to have: Kafka. We offer: remote work, training for AWS certificates."
EVERYTHING = set(MISSIONS)


def wants(text: str) -> dict[str, list]:
    """must, work, nice: the names, with tools that stand for each other in one tuple."""
    out: dict[str, list] = {"must": [], "work": [], "nice": []}
    for w in jobs.read(text)["wants"]:
        out[w["part"]].append(tuple(sorted(w["ids"])) if len(w["ids"]) > 1 else w["ids"][0])
    return out


def must(line: str) -> list:
    """What one line under "Requirements" asks for."""
    return wants("Data Engineer\nRequirements:\n" + line)["must"]


def facts(text: str) -> dict:
    return jobs.facts(text, text.splitlines()[0], jobs.read(text))


class ReaderTest(unittest.TestCase):
    def test_the_example(self):
        w = wants(M.EXAMPLE)
        self.assertEqual(set(w["must"]), {"sql", "python", "git", "cicd", ("airflow", "dagster"), ("bigquery", "snowflake")})
        self.assertEqual(set(w["work"]), {"pipelines", "quality", "monitoring"})
        self.assertEqual(set(w["nice"]), {"dbt", "kafka", "terraform"})

    def test_an_ad_with_emoji_headings(self):
        w = wants(SENIOR)
        self.assertLessEqual({"python", "sql", "tests", "contracts", "monitoring", "cicd", ("airflow", "prefect")}, set(w["must"]))
        self.assertLessEqual({"streaming", "modeling", "safe", "incremental", "privacy"}, set(w["work"]))
        self.assertLessEqual({"clickhouse", "docker", "kubernetes", "terraform"}, set(w["nice"]))
        named = {i for x in jobs.read(SENIOR)["wants"] for i in x["ids"]}
        self.assertNotIn("aws", named, "they offer AWS certificates, and don't ask for them")

    def test_the_part_that_counts_most_wins(self):
        self.assertIn("kafka", wants(SENIOR)["nice"], "the list of the whole stack doesn't make a wish out of nothing")
        w = wants("Data Engineer\nOur stack:\nSQL, dbt\nRequirements:\nSQL")
        self.assertEqual((w["must"], w["work"]), (["sql"], ["dbt"]))

    def test_an_ad_without_headings(self):
        self.assertEqual(wants(PROSE), {"must": ["sql", "python"], "work": [], "nice": [("powerbi", "tableau")]})

    def test_an_ad_in_russian(self):
        self.assertEqual(wants(RUSSIAN), {"must": ["sql", "postgres", "python"], "work": ["pipelines", "airflow"], "nice": ["spark", "kafka"]})

    def test_an_ad_in_one_line(self):
        self.assertEqual(wants(ONE_LINE), {"must": ["sql", "python", ("bigquery", "snowflake")], "work": [], "nice": ["kafka"]})

    def test_a_word_that_only_looks_like_a_tool(self):
        for line in ("You go to our partners", "You excel at your work", "Reach out to R&D and HR", "Express yourself", "You spark joy", "A snowflake schema is no surprise for you", "You react fast"):
            with self.subTest(line):
                self.assertEqual({x for x in must("SQL\n" + line)} - {"sql", "modeling", "warehouse"}, set())
        self.assertEqual(must("SQL Server"), ["mssql"])
        self.assertEqual(must("JavaScript"), [])
        self.assertEqual(must("NoSQL databases"), ["nosql"])
        self.assertEqual(set(must("Go, Excel, R")), {"go", "excel", "r"})

    def test_not_required_is_no_wish(self):
        for line in ("Java is not required", "No Java needed", "You don't need Java", "Java isn't necessary"):
            with self.subTest(line):
                self.assertEqual(must("SQL\n" + line), ["sql"])

    def test_optional_words(self):
        for line in ("SQL. Kafka is a plus", "SQL\nIdeally, you know Kafka", "SQL\nKafka (nice to have)", "SQL\nKafka would be an advantage", "SQL, Kafka (a plus)", "SQL\nPreferably Kafka"):
            with self.subTest(line):
                w = wants("Data Engineer\nRequirements:\n" + line)
                self.assertEqual((w["must"], w["nice"]), (["sql"], ["kafka"]))
        self.assertEqual(must("5 plus years with Kafka"), ["kafka"], "this plus isn't an advantage")

    def test_one_of_many_is_enough(self):
        self.assertEqual(must("Snowflake, BigQuery or Redshift"), [("bigquery", "redshift", "snowflake")])
        self.assertEqual(must("AWS, Azure, GCP"), [("aws", "azure", "gcp")], "nobody knows three clouds")
        self.assertEqual(must("Python and SQL"), ["python", "sql"])
        self.assertEqual(must("Airflow and dbt"), ["airflow", "dbt"])

    def test_a_general_word_next_to_a_name_is_the_same_wish(self):
        self.assertEqual(must("BI tools (Tableau)"), ["tableau"])
        self.assertEqual(must("Cloud platforms, for example Azure"), ["azure"])
        self.assertEqual(must("Cloud platforms"), ["cloud"])

    def test_headings(self):
        for part, headings in {
            "must": ("Requirements", "What you bring:", "Your profile", "Must-haves", "Qualifications", "Who you are", "Skills & Experience", "**Requirements**", "Требования:"),
            "nice": ("Nice to have", "Bonus points", "Good to have:", "It would be a plus", "Preferred qualifications", "✨ Nice-to-haves", "Будет плюсом:"),
            "work": ("Responsibilities", "What you'll do", "Your tasks", "The role", "Our stack", "Day-to-day", "Обязанности:"),
            "offer": ("What we offer", "Benefits", "Why join us?", "Conditions:", "Perks", "How to apply", "Условия:"),
            "about": ("About us", "Who we are", "About Kickaway", "О компании"),
        }.items():
            for heading in headings:
                with self.subTest(heading):
                    line = jobs.read(f"Data Engineer\n{heading}\nKafka")["lines"][1]
                    self.assertEqual((line["part"], line["head"]), (part, True))

    def test_what_they_offer_or_say_about_themselves_is_no_wish(self):
        for heading in ("What we offer", "About us"):
            self.assertEqual(wants(f"Data Engineer\nRequirements\nSQL\n{heading}\nKafka, Spark")["must"], ["sql"])
            self.assertEqual(wants(f"Data Engineer\nRequirements\nSQL\n{heading}\nKafka, Spark")["nice"], [])

    def test_marks_stand_on_the_words(self):
        for text in (jobs._tidy(M.EXAMPLE), SENIOR, PROSE, RUSSIAN, ONE_LINE):
            r = jobs.read(text)
            self.assertEqual("\n".join(x["text"] for x in r["lines"]), text, "the page shows the ad, and not something else")
            shown = {i for w in r["wants"] for i in w["ids"]}
            for line in r["lines"]:
                end = 0
                for m in line["marks"]:
                    self.assertGreaterEqual(m["a"], end, "marks don't overlap")
                    self.assertTrue(line["text"][m["a"]:m["b"]].strip())
                    end = m["b"]
            self.assertLessEqual(shown, {m["id"] for x in r["lines"] for m in x["marks"]})

    def test_no_mix_of_lines_breaks_the_reader(self):
        lines = [x for t in (M.EXAMPLE, SENIOR, PROSE, RUSSIAN, ONE_LINE) for x in t.splitlines()] + [
            "ETL Developer (m/f/d)", "On-site", "Hybrid", "Remote", "No remote", "Salary: $90k-$120k", "€ 60,000 per year", "0-1 years", "10+ years", "four days in the office", "You speak German (C1)", "((", "•", ":", "- "]
        rnd, s = random.Random(7), game._new_save()
        for _ in range(250):
            text = "\n".join(rnd.sample(lines, rnd.randint(1, 9)))
            title, company = jobs._guess(text)
            s["completed"] = {m: {} for m in rnd.sample(list(MISSIONS), rnd.randint(0, len(MISSIONS)))}
            with self.subTest(text):
                page = jobs._page(s, {"id": 1, "text": text, "title": title, "company": company, "url": "", "status": "sent", "added": "2026-12-01", "changed": "2026-12-01", "example": False})
                self.assertTrue(0 <= page["pct"] <= 100)
                self.assertEqual(sum(1 for r in page["rows"] if r["state"] not in jobs.ORDER), 0)

    def test_strange_text_is_read_quickly(self):
        """The first version needed four seconds for a long word: the page would seem to hang."""
        for text in ("a" * jobs.MOST_TEXT, "SQL " * (jobs.MOST_TEXT // 4), "a " * (jobs.MOST_TEXT // 2), "SQL, " * 5000 + "nice to have", "(" * jobs.MOST_TEXT):
            start = time.perf_counter()
            jobs.facts(text, "", jobs.read(text))
            jobs._guess(text)
            self.assertLess(time.perf_counter() - start, 1.5, text[:10])


class FactsTest(unittest.TestCase):
    def test_the_place(self):
        for line, kind, days in (("Remote", "remote", None), ("Fully remote within the EU", "remote", None), ("Hybrid, Yerevan", "hybrid", None), ("3 days a week in the office", "hybrid", 3), ("Hybrid (two days in the office)", "hybrid", 2),
                                 ("You can work from home 3 days a week", "hybrid", 2), ("On-site in Prague", "office", None), ("In our office in Riga", "office", None), ("Remote work isn't possible", "office", None), ("No remote work", "office", None),
                                 ("No office, fully remote", "remote", None), ("No matter where you live: work remotely", "remote", None), ("We're nice people", None, None),
                                 ("Удалённая работа", "remote", None)):
            with self.subTest(line):
                place = facts("Data Engineer\nRequirements\nSQL\nWhat we offer\n" + line)["place"]
                self.assertEqual((place["kind"], place["days"]), (kind, days))
        both = facts(M.EXAMPLE)["place"]
        self.assertEqual((both["kind"], both["both"], both["days"]), ("remote", True, 2))

    def test_the_place_is_quoted_when_the_ad_says_more_than_one_word(self):
        place = lambda line: facts("Data Engineer\nRequirements\nSQL\nWhat we offer\n" + line)["place"]["said"]     # noqa: E731
        self.assertEqual(place("Hybrid, Yerevan"), ["Hybrid, Yerevan"])
        self.assertEqual(place("Hybrid"), [])
        self.assertEqual(place("We're nice people"), [])

    def test_the_years(self):
        for line, years in (("4+ years of experience", 4), ("at least 3 years with SQL", 3), ("2-3 years of experience", 2), ("three years of experience", 3), ("SQL", None)):
            with self.subTest(line):
                self.assertEqual(facts("Data Engineer\nRequirements\n" + line)["years"], years)
        self.assertIsNone(facts(PROSE)["years"], "the company is 12 years old, and that's not a wish")
        self.assertEqual(facts(RUSSIAN)["years"], 2)

    def test_the_level_the_pay_the_language_and_the_degree(self):
        f = facts(PROSE)
        self.assertEqual((f["rank"]["name"], f["pay"], f["degree"], f["languages"]), ("Junior", "2,500 - 3,200 EUR", None, []))
        self.assertEqual(facts(SENIOR)["rank"]["name"], "Senior")
        self.assertIsNone(facts(SENIOR)["pay"], "TOP-Salary isn't a number")
        self.assertEqual(facts(SENIOR)["languages"], [], "they offer English classes")
        self.assertEqual(facts(M.EXAMPLE)["languages"], ["English B2"])
        for line, degree in (("Bachelor's degree in Computer Science", "asked"), ("Degree or equivalent experience", "open"), ("You don't need a degree", None)):
            self.assertEqual(facts("Data Engineer\nRequirements\nSQL\n" + line)["degree"], degree, line)

    def test_the_name_of_the_job_and_the_company(self):
        for text, title, company in (("Data Engineer at Kickaway\n…", "Data Engineer", "Kickaway"), ("Analytics Engineer at Fennel & Co", "Analytics Engineer", "Fennel & Co"), ("ETL Developer (m/f/d)", "ETL Developer", ""),
                                     ("Senior Data Engineer\nCompany: Brightloom", "Senior Data Engineer", "Brightloom"), ("Data Engineer\nAbout Mila\nWe sell shoes", "Data Engineer", "Mila"), ("Hello\nSQL", "", "")):
            with self.subTest(text):
                self.assertEqual(jobs._guess(text), (title, company))

    def test_questions(self):
        asked = lambda text: [x["q"] for x in jobs._questions(facts(text), text)]    # noqa: E731
        q = asked("Data Engineer\nRequirements\nSQL\nWhat we offer\nA dynamic environment, and a competitive salary")
        self.assertIn("How often did your plans change in the last three months?", q)
        self.assertIn("Can I work from home, and how many days?", q)
        self.assertEqual(q[-len(M.ALWAYS):], list(M.ALWAYS))
        for text in (M.EXAMPLE, SENIOR, PROSE, RUSSIAN, ONE_LINE):
            q = asked(text)
            self.assertEqual(len(q), len(set(q)))
            self.assertLessEqual(len(q), 5 + len(M.ALWAYS))
        self.assertNotIn("What's the range for this role?", asked(PROSE), "the ad names the pay")


class MarketTest(unittest.TestCase):
    def test_every_skill_is_complete(self):
        ids = [x["id"] for x in M.SKILLS]
        self.assertEqual(len(ids), len(set(ids)))
        for x in M.TAUGHT:
            with self.subTest(x["id"]):
                self.assertTrue(x["tasks"])
                self.assertLessEqual(set(x["tasks"]), set(MISSIONS))
                self.assertGreater(len(x["say"]), 40)
        taught = {x["id"] for x in M.TAUGHT}
        for x in M.NEAR:
            self.assertIn(x["like"], taught, x["id"])
            self.assertRegex(x["say"], r"I haven't|would be new for me|so far|^I can do in SQL", x["id"])
            self.assertNotIn("{", x["say"], x["id"])
        for x in M.NEW:
            self.assertTrue(x["what"] and x["start"] and "say" not in x, x["id"])
        self.assertLessEqual(set(M.COMMON), set(ids))
        self.assertLessEqual({i for x in M.ABOUT for i in x["stories"]}, {i["id"] for i in ITEMS})
        self.assertTrue(all(0 <= (x["share"] or 0) <= 100 for x in M.SKILLS))

    def test_every_skill_is_found_by_its_own_name(self):
        for x in M.SKILLS:
            if x["id"] in ("safe", "access", "cost", "adls", "ai"):
                continue        # these have a name that explains them. Ads use other words
            name = re.sub(r" \(.*\)$", "", x["name"])
            found = {h["id"] for part in [name, *re.split(r" or |, | and ", name)] for h in jobs._find(jobs._TOOLS, part)}
            self.assertIn(x["id"], found, x["name"])

    def test_the_sentences_only_name_tools_of_the_course(self):
        """A sentence that the player says in a real interview has to be true."""
        for x in M.TAUGHT:
            named = {h["id"] for h in jobs._find(jobs._TOOLS, x["say"]) if not h["wide"]}
            self.assertEqual({i for i in named if "tasks" not in M.SKILL[i]} - {"cloud", "linux", "pandas"}, set(), x["say"])


class StateTest(unittest.TestCase):
    def state(self, sid: str, done: set = frozenset(), known: set = frozenset()) -> str:
        return jobs._state(sid, set(done), set(known))["state"]

    def test_a_new_player_can_show_nothing(self):
        self.assertEqual({self.state(x["id"]) for x in M.SKILLS}, {"soon", "later", "new"})
        self.assertEqual(jobs._score(jobs.read(M.EXAMPLE)["wants"], set(), set()), 0)

    def test_one_missing_task_is_enough_to_wait(self):
        for x in M.TAUGHT:
            self.assertEqual(self.state(x["id"], EVERYTHING), "show")
            for t in x["tasks"]:
                self.assertEqual(self.state(x["id"], EVERYTHING - {t}), "soon", (x["id"], t))

    def test_a_tool_that_the_course_doesnt_use_is_never_shown(self):
        for x in M.NEAR:
            self.assertEqual(self.state(x["id"], EVERYTHING), "near", x["id"])
        for x in M.NEW:
            self.assertEqual(self.state(x["id"], EVERYTHING), "new", x["id"])

    def test_what_you_use_at_work_counts(self):
        self.assertEqual(self.state("snowflake", known={"snowflake"}), "show")
        self.assertEqual(self.state("snowflake", known={"warehouse"}), "near")
        row = jobs._row({"ids": ["mysql"], "words": ["MySQL"], "part": "must"}, set(), {"postgres"})
        self.assertIn("I use PostgreSQL at work", row["say"])
        self.assertNotIn("course", row["say"])

    def test_one_of_many_counts_as_the_best_one(self):
        row = jobs._row({"ids": ["prefect", "airflow"], "words": ["Prefect", "Airflow"], "part": "must"}, EVERYTHING, set())
        self.assertEqual((row["id"], row["state"], row["name"]), ("airflow", "show", "Airflow or Prefect"))

    def test_the_score(self):
        w = [{"ids": ["sql"], "part": "must"}, {"ids": ["snowflake"], "part": "must"}, {"ids": ["kafka"], "part": "nice"}]
        self.assertEqual(jobs._score(w, set(), {"sql"}), round(100 * 3 / 7))
        self.assertEqual(jobs._score(w, set(), {"sql", "warehouse"}), round(100 * 4.5 / 7), "something close counts half")
        self.assertEqual(jobs._score([], set(), set()), 0)

    def test_the_road_only_goes_up(self):
        w = jobs.read(SENIOR)["wants"]
        score = lambda d: jobs._score(w, d, set())      # noqa: E731
        road = jobs._road(score, set())
        self.assertEqual([x["level"] for x in road], [None, *(lvl["id"] for lvl in LEVELS)])
        self.assertEqual([x["pct"] for x in road], sorted(x["pct"] for x in road))
        self.assertEqual(road[-1]["pct"], score(EVERYTHING))
        done = {m["id"] for lvl in LEVELS[:3] for m in lvl["missions"]}
        self.assertEqual([x["level"] for x in jobs._road(score, done)][1], LEVELS[3]["id"], "finished levels are behind you")

    def test_the_course_makes_you_ready_for_the_example(self):
        self.assertGreaterEqual(jobs._score(jobs.read(M.EXAMPLE)["wants"], EVERYTHING, set()), 85)
        self.assertGreaterEqual(jobs._market(EVERYTHING, set())["road"][0]["pct"], 60)

    def test_the_verdict_is_honest(self):
        says = lambda pct, text, years=None: jobs._verdict(pct, facts(text), years, jobs.read(text)["wants"])["title"]       # noqa: E731
        self.assertEqual(says(90, SENIOR), "A map, not a target")
        self.assertEqual(says(90, "Data Engineer\nRequirements\nSQL, 6 years of experience"), "A map, not a target")
        self.assertEqual(says(70, M.EXAMPLE), "Apply for this one")
        self.assertEqual(says(100, M.EXAMPLE), "Apply today")
        self.assertEqual(says(70, M.EXAMPLE, 0), "Apply, and talk about the work")
        self.assertEqual(says(40, M.EXAMPLE), "Worth a try")
        self.assertEqual(says(10, M.EXAMPLE), "Not yet, and now you know why")


class SaveTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root()
        self.day = dt.date(2027, 3, 1)
        patch = mock.patch("datashift.game._today", lambda: self.day)
        patch.start()
        self.addCleanup(patch.stop)

    def fails(self, says: str, f, *args, **more) -> None:
        with self.assertRaises(GameError) as e:
            f(*args, **more)
        self.assertIn(says, str(e.exception))

    def test_the_same_ad_twice_is_one_ad(self):
        first = jobs.add(PROSE)
        again = jobs.add("\n " + PROSE.replace("\n", " \r\n") + "  \n")
        self.assertEqual((first["id"], first["old"], again["id"], again["old"]), (1, False, 1, True))
        self.assertEqual(len(jobs.overview()["ads"]), 1)

    def test_what_isnt_an_ad(self):
        self.fails("too short", jobs.add, "Data Engineer, SQL")
        self.fails("longer than any job ad", jobs.add, "SQL " * 10000)
        self.fails("no tool in this text", jobs.add, "We're nice people and we'd like to meet you. " * 4)
        self.assertEqual(jobs.overview()["ads"], [])

    def test_an_ad_that_cant_be_shown_isnt_saved(self):
        """It would stop the whole list, every time, until somebody repairs the save file by hand."""
        with mock.patch("datashift.jobs.facts", side_effect=AttributeError("a mistake in the reader")), self.assertRaises(AttributeError):
            jobs.add(PROSE)
        self.assertEqual(jobs.overview()["ads"], [])

    def test_empty_space_of_a_web_page_goes_away(self):
        n = jobs.add("Data Engineer\r\n\r\n\r\n\r\n   Requirements \u00a0 \r\n\t- SQL,   Python and a lot of patience with web pages\r\n" + "Hybrid, and nice people everywhere")["id"]
        self.assertEqual([x["text"] for x in jobs.view(n)["lines"]][:4], ["Data Engineer", "", "Requirements", "- SQL, Python and a lot of patience with web pages"])

    def test_the_example_doesnt_count(self):
        n = jobs.add("", example=True)["id"]
        jobs.change(n, status="sent")
        o = jobs.overview()
        self.assertEqual((len(o["ads"]), o["wanted"]), (1, None))
        s = game.load()
        self.assertEqual((s["jobs"]["read"], s["jobs"]["applied"], jobs.summary(s)), (0, 0, {"ads": 0, "sent": 0, "waiting": 0}))

    def test_what_your_own_ads_ask_for(self):
        jobs.add(PROSE), jobs.add(SENIOR), jobs.add(ONE_LINE)
        wanted = jobs.overview()["wanted"]
        top = {x["name"]: x["ads"] for x in wanted["skills"]}
        self.assertEqual((wanted["ads"], top["SQL"], top["Python"], top["Apache Kafka"]), (3, 3, 3, 2))
        self.assertEqual([x["ads"] for x in wanted["skills"]], sorted((x["ads"] for x in wanted["skills"]), reverse=True))
        pcts = [jobs.view(n)["road"][-1]["pct"] for n in (1, 2, 3)]
        self.assertEqual(wanted["road"][-1]["pct"], round(sum(pcts) / 3))

    def test_the_steps_of_an_application(self):
        n = jobs.add(PROSE)["id"]
        self.assertEqual([a["id"] for a in jobs.change(n, status="sent")["achievements"]], ["out-there"])
        self.day += dt.timedelta(days=9)
        self.assertIsNone(jobs.view(n)["wait"])
        self.day += dt.timedelta(days=1)
        self.assertEqual((jobs.view(n)["wait"], jobs.summary(game.load())["waiting"]), (10, 1))
        jobs.change(n, title="  Data Engineer, trains ", company="Nordwind", url=" https://example.com/jobs/7 ")
        self.assertEqual(jobs.view(n)["wait"], 10, "a new name isn't an answer")
        a = jobs.change(n, status="talk")
        self.assertEqual((a["title"], a["company"], a["url"], a["wait"], a["changed"]), ("Data Engineer, trains", "Nordwind", "https://example.com/jobs/7", None, self.day.isoformat()))
        self.fails("no such step", jobs.change, n, status="hired")
        for bad in ("javascript:alert(1)", "example.com", "https://a b.com", 'https://example.com/"onclick="x'):
            self.fails("has to start with https://", jobs.change, n, url=bad)
        self.assertEqual(jobs.view(n)["url"], "https://example.com/jobs/7")

    def test_delete(self):
        n = jobs.add(PROSE)["id"]
        self.assertEqual(jobs.delete(n)["ads"], [])
        for f in (jobs.view, jobs.delete, jobs.change):
            self.fails("isn't here anymore", f, n)
        self.assertEqual(jobs.add(SENIOR)["id"], n + 1, "a number is never used again: the page of the old ad would show the new one")

    def test_five_ads_are_a_badge(self):
        new = [[a["id"] for a in jobs.add(f"{PROSE}\nJob number {i}")["achievements"]] for i in range(5)]
        self.assertEqual(new, [[], [], [], [], ["scout"]])

    def test_about_you(self):
        jobs.add(ONE_LINE)
        before = jobs.overview()["ads"][0]["pct"]
        o = jobs.you(years=2)
        self.assertEqual((o["years"], o["ads"][0]["pct"]), (2, before))
        o = jobs.you(skill="sql")
        self.assertGreater(o["ads"][0]["pct"], before)
        self.assertEqual([x["id"] for x in jobs.you(skill="sql")["ask"] if x["on"]], ["sql"])
        self.assertTrue(any(x["id"] == "igaming" and x["on"] for x in jobs.you(skill="igaming")["ask"]), "a skill that the page doesn't ask for can come from an ad")
        jobs.you(skill="igaming", on=False)
        self.assertEqual(jobs.you(skill="sql", on=False)["ads"][0]["pct"], before)
        self.fails("doesn't know this skill", jobs.you, skill="juggling")
        self.fails("How many years", jobs.you, years=99)

    def test_cv_lines_come_from_finished_tasks_only(self):
        n = jobs.add(PROSE)["id"]
        jobs.you(skill="sql")
        self.assertEqual(jobs.view(n)["cv"], [], "SQL from work belongs under \"Work\", and the course can't write that line")
        s = game.load()
        s["completed"] = {t: {"stars": 3, "at": "2027-02-01T10:00:00"} for t in M.SKILL["python"]["tasks"]}
        game.save(s)
        self.assertTrue(jobs.view(n)["cv"])

    def test_a_reset_keeps_the_ads(self):
        n = jobs.add(PROSE)["id"]
        jobs.change(n, status="sent")
        jobs.you(years=2, skill="sql")
        mine = game.load()["jobs"]
        s = game.load()
        s["completed"] = {"0.1": {"stars": 3, "at": "2027-02-01T10:00:00"}}
        game.save(s)
        game.reset()
        self.assertEqual((game.load()["completed"], game.load()["jobs"]), ({}, mine))
        jobs.add(SENIOR)
        game.restore()
        s = game.load()
        self.assertEqual((list(s["completed"]), len(s["jobs"]["ads"])), (["0.1"], 2), "the old game comes back, and the new ad stays")

    def test_a_save_from_before_there_were_ads(self):
        s = game.load()
        del s["jobs"]
        game.save(s)
        self.assertEqual(jobs.overview()["ads"], [])
        self.assertEqual(jobs.add(PROSE)["id"], 1)
        s = game.load()
        del s["jobs"]["known"], s["jobs"]["years"]
        game.save(s)
        self.assertEqual((jobs.overview()["years"], len(jobs.overview()["ads"])), (None, 1), "what an older version didn't know yet gets its first value")

    def test_ads_are_private(self):
        n = jobs.add(PROSE.replace("Nordwind", "Quokkabet"))["id"]
        jobs.change(n, company="Quokkabet", status="sent")
        self.assertNotIn("Quokkabet", json.dumps(game.payload()))
        for p in helpers.ROOT.rglob("*"):
            if p.is_file() and p.parent.name != ".datashift":
                self.assertNotIn("Quokkabet", p.read_text(encoding="utf-8", errors="replace"), p)


class ServerTest(unittest.TestCase):
    def setUp(self):
        helpers.fresh_root()

    def post(self, path: str, body: dict, **headers):
        return request("POST", path, json.dumps(body).encode(), **{"content_type": "application/json", "origin": f"http://{HOST}", **headers})

    def test_the_whole_way(self):
        status, o = request("GET", "/api/ads")
        self.assertEqual((status, o["ads"], o["wanted"]), (200, [], None))
        status, r = self.post("/api/ads", {"text": PROSE})
        self.assertEqual((status, r["id"]), (200, 1))
        status, ad = request("GET", "/api/ads/1")
        self.assertEqual((status, ad["title"], len(ad["rows"])), (200, "Junior Data Engineer", 3))
        self.assertEqual(self.post("/api/ads/1", {"status": "sent"})[1]["status"], "sent")
        self.assertEqual(self.post("/api/ads/you", {"years": 2, "skill": "sql", "on": True})[1]["years"], 2)
        self.assertEqual(request("GET", "/api/game")[1]["jobs"], {"ads": 1, "sent": 1, "waiting": 0})
        self.assertEqual(self.post("/api/ads/1/delete", {})[1]["ads"], [])
        status, r = request("GET", "/api/ads/1")
        self.assertEqual((status, "isn't here anymore" in r["detail"]), (400, True))

    def test_other_pages_cant_read_or_write_ads(self):
        self.post("/api/ads", {"text": PROSE})
        self.assertEqual(request("GET", "/api/ads", host="evil.example:8765")[0], 403)
        self.assertEqual(request("GET", "/api/ads/1", sec_fetch_site="cross-site")[0], 403)
        self.assertEqual(self.post("/api/ads/1/delete", {}, origin="https://evil.example")[0], 403)
        self.assertEqual(len(request("GET", "/api/ads")[1]["ads"]), 1)


if __name__ == "__main__":
    unittest.main()
