"""The pages of the game: every file, icon, medal, room and portrait that they name exists.

The browser shows no error for most of these: a room without a wall colour is simply grey. So this test reads the files.
"""
import re
import unittest

from tests.helpers import REPO
from datashift import game
from datashift.content import LEVELS, MISSIONS, NPCS
from datashift.content.design import CASES
from datashift.content.experience import ITEMS
from datashift.content.interview import COMPANIES
from datashift.content.portfolio import PORTFOLIO

WEB = REPO / "datashift" / "web"
SCRIPTS = ("app.js", "lesson.js", "guide.js", "film.js", "sqlfilm.js", "art.js", "chart.js", "icons.js", "live.js", "rounds.js", "jobs.js", "plan.js", "show.js", "errors.js", "back.js")


def read(name: str) -> str:
    return (WEB / name).read_text(encoding="utf-8")


ICONS = set(re.findall(r"""^    "?([\w-]+)"?: '<""", read("icons.js"), re.M))


class WebTest(unittest.TestCase):
    def test_the_page_loads_every_file(self):
        named = {f for f in re.findall(r'(?:src|href)="([^"#]+)"', read("index.html")) if not f.startswith("http")}
        self.assertEqual(named, {p.name for p in WEB.iterdir() if p.suffix in (".js", ".css", ".png")} - {"index.html"})

    def test_every_icon_exists(self):
        self.assertGreater(len(ICONS), 40)
        used = set(re.findall(r'data-icon="([\w-]+)"', read("index.html")))
        used |= {x["icon"] for x in ITEMS} | {x["icon"] for c in CASES for x in c["slots"]}
        for name in ("app.js", "lesson.js", "guide.js", "film.js", "live.js", "rounds.js", "jobs.js", "plan.js", "show.js", "errors.js", "back.js"):
            for found in re.findall(r'(?:ICON|tile|medal|nudgeEl)\("([\w-]+)"|icon: "([\w-]+)"|button\("[^"]*", "[^"]*", "([\w-]+)"', read(name)):
                used.add("".join(found))
        self.assertGreater(len(used), 25)
        self.assertEqual(used - ICONS, set())

    def test_every_badge_has_a_medal(self):
        medals = dict(re.findall(r'"?([\w-]+)"?: "([\w-]+)"', re.search(r"const MEDALS = \{(.*?)\};", read("app.js"), re.S).group(1)))
        self.assertEqual(set(medals), {a["id"] for a in game.ACHIEVEMENTS})
        self.assertEqual(set(medals.values()) - ICONS, set())

    def test_every_level_and_page_has_a_room(self):
        art, css = read("art.js"), read("style.css")
        rooms = re.findall(r"^    // (\d+) · .*\n    \(\) =>", art, re.M)
        self.assertEqual([int(n) for n in rooms], [lvl["id"] for lvl in LEVELS])
        places = re.findall(r"^    (\w+): \(\) => base\(", art, re.M)
        self.assertEqual(set(places), set(re.findall(r'pageHead\("(\w+)"', read("app.js") + read("live.js") + read("rounds.js") + read("jobs.js") + read("plan.js") + read("show.js"))))
        for wall in [f".lv{n}" for n in rooms] + [f".at-{p}" for p in places]:
            self.assertRegex(css, rf"(?m)^{re.escape(wall)} \{{[^}}]*--wall: #", wall)

    def test_the_scripts_only_call_what_exists(self):
        """One wrong name in a drawing stops the whole game, and no other test starts a browser."""
        known = {"if", "for", "while", "switch", "return", "catch", "function", "typeof", "of", "in", "async", "await"}
        browser = {"fetch", "setTimeout", "clearTimeout", "setInterval", "clearInterval", "requestAnimationFrame", "cancelAnimationFrame", "matchMedia",
                   "parseInt", "parseFloat", "isNaN", "isFinite", "encodeURIComponent", "decodeURIComponent", "addEventListener", "removeEventListener", "getComputedStyle", "getSelection", "scrollTo", "alert", "confirm"}
        everywhere = {n for name in SCRIPTS + ("md.js",) for n in re.findall(r"window\.(\w+) = ", read(name))}
        total = 0
        for name in SCRIPTS + ("md.js",):
            code = re.sub(r"""//[^\n"'`]*$|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'""", "", read(name), flags=re.M | re.S)
            made = set(re.findall(r"(?:const|let|var|function\*?)\s+(\w+)", code)) | set(re.findall(r"[,(\[{]\s*(\w+)(?=\s*[,)\]}=])", code)) | set(re.findall(r",\s*(\w+) = ", code)) | set(re.findall(r"(\w+) =>", code)) | set(re.findall(r"^\s+(\w+)\([^()]*\) \{", code, re.M))
            called = {n for n in re.findall(r"(?<![.\w\\])([a-zA-Z_]\w*)\(", code) if not n[0].isupper()}
            total += len(called)
            self.assertEqual(called - made - known - browser - everywhere, set(), name)
        self.assertGreater(total, 100)

    def test_everyone_who_writes_has_a_portrait(self):
        faces = set(re.findall(r"^    (\w+): \{ bg: ", read("art.js"), re.M))
        self.assertEqual(faces, set(NPCS) - {"system"} | {"you"} | {c["who"] for c in COMPANIES})   # "system" lines are only a channel and a time
        for mid, m in MISSIONS.items():
            self.assertLessEqual({npc for npc, _ in m["story"] + m.get("debrief", [])}, set(NPCS), mid)

    def test_every_company_has_a_logo(self):
        logos = re.search(r"const BRANDS = \{(.*?)\n  \};", read("art.js"), re.S).group(1)
        self.assertEqual(re.findall(r"^    (\w+): ", logos, re.M), [c["id"] for c in COMPANIES])

    def test_the_kit_of_the_interview_pages_is_complete(self):
        """live.js gets its tools from app.js. A tool that's missing there would only show up on the one page that uses it."""
        wanted = re.search(r"const \{([^}]*)\} = kit;", read("live.js")).group(1)
        given = re.search(r"const kit = \{(.*?)\n  \};", read("app.js"), re.S).group(1)
        for name in re.findall(r"[\w$]+", wanted):
            self.assertRegex(given, rf"(?<![\w$]){re.escape(name)}\s*[,:]", name)

        wanted = re.search(r"const \{([^}]*)\} = kit;", read("rounds.js")).group(1)
        own = re.search(r"ROUNDS\(\{\n\s*\.\.\.kit, (.*?)\n    \}\);", read("live.js"), re.S).group(1)
        for name in re.findall(r"[\w$]+", wanted) + re.findall(r"kit\.(\w+)", read("rounds.js")):
            self.assertRegex(given + ", " + own + ",", rf"(?<![\w$]){re.escape(name)}\s*[,:]", name)

        for page in ("jobs.js", "plan.js"):
            wanted = re.search(r"const \{([^}]*)\} = kit;", read(page)).group(1)
            for name in re.findall(r"[\w$]+", wanted) + re.findall(r"kit\.(\w+)", read(page)):
                self.assertRegex(given + ",", rf"(?<![\w$]){re.escape(name)}\s*[,:]", f"{page}: {name}")

        wanted = re.search(r"const \{([^}]*)\} = kit;", read("show.js")).group(1)
        own = re.search(r"SHOW\(\{ \.\.\.kit, (.*?) \}\);", read("app.js")).group(1)
        for name in re.findall(r"[\w$]+", wanted):
            self.assertRegex(given + ", " + own + ",", rf"(?<![\w$]){re.escape(name)}\s*[,:]", f"show.js: {name}")

        wanted = re.search(r"const \{([^}]*)\} = kit;", read("errors.js")).group(1)
        own = re.search(r"ERRORS\(\{ \.\.\.kit, (.*?) \}\);", read("app.js")).group(1)
        for name in re.findall(r"[\w$]+", wanted):
            self.assertRegex(given + ", " + own + ",", rf"(?<![\w$]){re.escape(name)}\s*[,:]", f"errors.js: {name}")

        wanted = re.search(r"const \{([^}]*)\} = kit;", read("back.js")).group(1)
        own = re.search(r"BACK\(\{ \.\.\.kit, (.*?) \}\);\n", read("app.js")).group(1)
        for name in re.findall(r"[\w$]+", wanted):
            self.assertRegex(given + ", " + own + ",", rf"(?<![\w$]){re.escape(name)}\s*[,:]", f"back.js: {name}")

    def test_the_pictures_of_versions(self):
        """```timeline in a guide: the drawing counts the bets itself, so its words must fit."""
        found = 0
        for mid, m in MISSIONS.items():
            for src in re.findall(r"```timeline\n(.*?)```", str(m.get("body", "")), re.S):
                found += 1
                lines = [line.split(" ", 1) for line in src.strip().splitlines()]
                (axis, days), (bets, dots), *rest = lines
                self.assertEqual((axis, bets), ("axis", "bets"), mid)
                start, end = days.split()
                dots = dots.split()
                self.assertTrue(start < min(dots) and max(dots) < end and dots == sorted(dots), mid)
                views = src.split("view ")[1:]
                self.assertEqual(len(views), 2, mid)
                for view in views:
                    bars = [(name, "" if a == "start" else a, "9" if b == "now" else b) for name, a, b in re.findall(r"^(\w+) (start|[\d-]{10}) (now|[\d-]{10})$", view, re.M)]
                    counts = [sum(a <= d < b for d in dots) for _, a, b in bars]
                    lost = len(dots) - sum(counts)
                    words = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
                    kind, note = re.search(r"^(note|wrong) (.+)$", view.lower(), re.M).groups()
                    self.assertEqual(kind == "wrong", view is views[0], mid)       # first the problem, then how it should be
                    if lost:
                        self.assertIn(f"{words[lost]} bets belong to no version", note)
                    for (name, *_), n in zip(bars, counts):
                        if f"count for {name.lower()}" in note:
                            self.assertRegex(note, rf"{words[n]} (?:bets )?(?:count )?for {name.lower()}|{words[n]} bets count for", mid)
        self.assertEqual(found, 2)

    def test_the_picture_of_pages(self):
        """```pages in a guide: the page counts the squares, so the words and the lit entries of the index must fit."""
        words = {"three": 3, "five": 5}
        found = [(mid, src) for mid, m in MISSIONS.items() for src in re.findall(r"```pages\n(.*?)```", str(m.get("body", "")), re.S)]
        self.assertEqual([mid for mid, _ in found], ["3.E"])
        lines = [line.strip().partition(" ")[::2] for line in found[0][1].strip().splitlines()]
        self.assertEqual(lines[0], ("table", "bets 1056"))
        tree = [text.split(" | ") for word, text in lines if word == "tree"]
        lit = [sum(cell[0] == "*" for cell in level) for level in tree]
        views = found[0][1].split("view ")[1:]
        takes = [int(n[0]) if (n := re.findall(r"^\s*take (\d+)$", v, re.M)) else 0 for v in views]
        self.assertEqual(takes, [0, 5, 0])
        self.assertEqual(lit, [1, 1, 5])                              # the way down, and then the five newest bets
        self.assertEqual(len(tree[-1]), 7)                            # on a phone, the first of seven is hidden (style.css)
        self.assertIn("span:nth-last-child(7) { display: none; }", read("style.css"))
        note = re.search(r"note (.+)", views[1])[1].lower()
        self.assertEqual([words[w] for w in re.findall(r"(three|five) (?:newest|pages)", note)], [len(tree), 5, 5])
        self.assertIn("`Buffers: shared hit=1056`", MISSIONS["3.E"]["body"])
        self.assertIn(f"{len(tree) + 5} pages, not 1,056", MISSIONS["3.E"]["body"])
        for i, view in enumerate(views):
            self.assertEqual("wrong" if i != 1 else "note", re.findall(r"^\s*(wrong|note) ", view, re.M)[0])

    def test_the_pictures_in_the_lessons(self):
        """Every name in a guide is a picture in lesson.js, and the guide only talks about buttons that are there."""
        code = read("lesson.js")
        views = {i: found for i, m in MISSIONS.items() if (found := re.findall(r"^```lesson\n(\w+)\n```$", m.get("body", ""), re.M))}
        self.assertEqual(views, {"1.1": ["stages"], "1.4": ["rows", "crash", "copying"], "4.1": ["bill", "machines"], "5.1": ["models", "saved"], "6.1": ["night"],
                                 "7.1": ["signals", "downtime"], "8.1": ["definition", "people", "margins"],
                                 "10.1": ["testing", "travel"], "11.1": ["bucket", "rent"], "12.1": ["codes", "pages", "diary"]})
        made = re.search(r"window\.Lessons = \{ (.+) \};", code)[1].split(", ")
        self.assertEqual(made, [name for found in views.values() for name in found])
        for name in made:
            self.assertIn(f"function {name}()", code)
        for button in ("A player bets", "A match ends", "Copy the changes", "Sam repairs a bet", "the change log"):
            self.assertIn(f"**{button}**", MISSIONS["1.4"]["body"])
            self.assertIn(f'"{button}"', code)
        for mid, buttons in {"4.1": ("one big table", "LIMIT 10"), "5.1": ("Run the files from A to Z", "dbt build", "dbt build, with a bad row in stg_bets"),
                             "6.1": ("the database restarts", "2 retries", "a bug in a dbt model")}.items():
            for button in buttons:
                self.assertIn(button, MISSIONS[mid]["body"])
                self.assertIn(f'"{button}"', code)
        self.assertEqual({"check", "x", *re.findall(r'bo?x?\w*\("[^"]+", \w+, "(\w+)"\)', code)} - ICONS, set())

    def test_the_pictures_use_the_real_names(self):
        """The models of 5.1 and the tasks of 6.1 are the ones that the player builds later."""
        code = read("lesson.js")
        for name in re.findall(r'"((?:stg|dim|fct)_\w+)"', re.search(r"const RAW = .+", code)[0]):
            self.assertIn(name, MISSIONS["5.2"]["body"] + MISSIONS["5.4"]["body"])
        for name in ("ingest_bets", "ingest_dims", "dbt_build", "reconcile"):
            self.assertIn(f'task_id="{name}"', MISSIONS["6.3"]["body"])
            self.assertIn(f'"{name}"', code)
        self.assertIn("`[ingest_bets, ingest_dims] >> dbt_build >> reconcile`", MISSIONS["6.1"]["body"])

    def test_the_numbers_in_8_1(self):
        """The five bets give four different answers, and those are the ones in the text."""
        code = read("lesson.js")
        bets = [(placed, settled, status, int(ggr)) for placed, settled, status, ggr in
                re.findall(r'\["\d", "(\w+)", "(\w+)", "(\w+)", (-?\d+)\]', re.search(r"const MONDAY = .+", code)[0])]
        self.assertEqual(len(bets), 5)
        answers = sorted(sum(b[3] for b in bets if b[day] == "Mon" and (b[2] != "cancelled" or cancelled))
                         for day in (0, 1) for cancelled in (True, False))
        self.assertEqual(answers, [-30, 0, 55, 85])
        self.assertIn('"-€30, €0, €55 and €85, ', code)

    def test_the_stages_in_1_1(self):
        """The five stages have the same names and the same order as in the text."""
        code = read("lesson.js")
        names = re.findall(r'^    \["(\w+)", ', code[code.index("const STAGES = ["):code.index("function stages()")], re.M)
        self.assertEqual(names, re.findall(r"^\*\*(\w+)\.\*\*", MISSIONS["1.1"]["body"], re.M))
        self.assertEqual(len(names), 5)

    def test_the_prices_in_11_1(self):
        """The picture calculates with the prices that stand in the table below it."""
        line = re.search(r"const SERVER = .+", read("lesson.js"))[0]
        month, terabyte = re.search(r"\* ([\d.]+) / 30", line)[1], re.search(r"80 / 1000 \* (\d+)", line)[1]
        body = MISSIONS["11.1"]["body"]
        self.assertIn(f"| ${month} per gigabyte and month |", body)
        self.assertIn(f"| ${terabyte} per terabyte that it reads |", body)
        self.assertIn("with 500 gigabytes of files. Each question reads 80 gigabytes", body)
        self.assertIn("500 * ", line)

    def test_the_bill_in_4_1(self):
        """The guide and the texts in the picture name numbers that come from the sizes of the columns."""
        code, guide = read("lesson.js"), MISSIONS["4.1"]["body"]
        size = {name: int(n) for name, n in re.findall(r"(\w+): (\d+)", re.search(r"const SIZES = \{(.+?)\}", code)[1])}
        self.assertEqual(len(size), 9)
        self.assertEqual(sum(size.values()), 2000)
        self.assertEqual((size["stake"] + size["placed_at"]) / 12, 45)
        self.assertIn('"45 GB, and not 2,000"', code)
        self.assertIn("2 TB, at $5 for each TB", guide)
        self.assertIn("const PRICE = 5 / 1000;", code)
        self.assertIn("WORK = 16, HOUR = 3;", code)
        self.assertIn("one machine costs $3 an hour", guide)

    def test_questions_have_no_code_blocks(self):
        """The page writes a question, its answers and its tips in one line each, so ``` would stay as it is."""
        for mid, m in MISSIONS.items():
            for q in m.get("questions", []):
                for text in (q["q"], q["explain"], q.get("nudge", ""), *q.get("options", [])):
                    self.assertNotIn("```", text, mid)
                    self.assertNotIn("\n", text, mid)

    def test_the_links_to_the_window_for_errors(self):
        """[paste it here](#error) in a guide: md.js makes a button of it, and app.js opens the window. #my-film starts the film of the player's own script."""
        guides = "".join(f.read_text(encoding="utf-8") for f in (REPO / "datashift" / "content").glob("*.py"))
        self.assertEqual(set(re.findall(r"\]\((#[^)]*)\)", guides)), {"#error", "#my-film"})
        self.assertEqual([i for i, m in MISSIONS.items() if "#my-film" in m["body"]], [i for i, m in MISSIONS.items() if "script" in m])
        self.assertIn('class="to-error"', read("md.js"))
        self.assertIn('closest(".to-error")) openErrors()', read("app.js"))

    def test_the_files_in_the_portfolio(self):
        """The preview shows only the name of a file, because its link is for GitHub. In md.js, code is already a number between two zero bytes."""
        rule = re.compile(re.search(r's = s\.replace\(/(\\\[\(\\u0000.+)/g, "\$1"\);', read("md.js"))[1])
        for task, p in PORTFOLIO.items():
            for file in p.get("files", []):
                self.assertEqual(rule.sub(r"\1", f"Code: [\x001\x00]({file})."), "Code: \x001\x00.", task)

    def test_every_part_of_an_interview_has_a_picture(self):
        drawn = set(re.findall(r"^    (\w+): \(\) => rect\(0, 0, 320, 150", read("art.js"), re.M))
        self.assertEqual(drawn, set(re.findall(r'card\(\d, "(\w+)"', read("rounds.js"))))
        self.assertEqual(len(drawn), 4)

    def test_the_scripts_ask_for_nothing_from_the_internet(self):
        """The fonts are the only thing that may come from outside, and the game works without them."""
        for name in SCRIPTS + ("md.js", "help.js", "style.css"):
            self.assertEqual([u for u in re.findall(r"(?:fetch|import|url)\(\s*[\"'](https?:[^\"']+)", read(name))], [], name)
        outside = set(re.findall(r'(?:src|href)="(https?://[^/"]+)', read("index.html")))
        self.assertEqual(outside, {"https://fonts.googleapis.com", "https://fonts.gstatic.com"})


class ArticleTest(unittest.TestCase):
    def test_summaries_fit_into_their_card(self):
        """The knowledge base has two columns: a long line of code is cut off there, and nobody scrolls sideways to read a summary."""
        for mid, m in MISSIONS.items():
            for code in re.findall(r"```[^\n]*\n(.*?)```", (m.get("codex") or {}).get("text", ""), re.S):
                for line in code.splitlines():
                    self.assertLessEqual(len(line), 43, f"{mid}: {line}")


if __name__ == "__main__":
    unittest.main()
