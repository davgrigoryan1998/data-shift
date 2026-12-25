"""Spark's errors in plain words.

The messages in spark_messages.txt are real: each statement ran on Spark 4.3.0, in the container of Level 11. Only the lines of Java are missing.
Here, they come back as a whole log, like the player pastes it. Spark itself doesn't run in these tests."""
import ast
import json
import random
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import helpers
from tests.test_sqlerrors import marked
from datashift import pasted, sparkerrors
from datashift.paths import ROOT

# What stands above the statement in the player's script.
HEAD = '''from pyspark.sql import SparkSession, Window, functions as F

spark = SparkSession.builder.appName("job").getOrCreate()
bets = spark.createDataFrame([(1, 7, 20.0, "won", "2026-12-01"), (2, 7, 5.0, "lost", "x")], "bet_id INT, player_id INT, stake DOUBLE, status STRING, day STRING")
players = spark.createDataFrame([(7, "anna", "MT")], "player_id INT, username STRING, country STRING")
bets.createOrReplaceTempView("bets")
players.createOrReplaceTempView("players")
joined = bets.join(players, bets.player_id == players.player_id)
'''
LINE = HEAD.count("\n") + 1
ALL = "(the whole line)"

# The statement, what's marked in it, and a part of both sentences.
ERRORS = [
    # a name that isn't there
    ('bets.where("stak > 5")', "stak", "no column `stak`", "`stake`?"),
    ('bets.select("bet_id", "usernme")', "usernme", "no column `usernme`", "`stake`, `bet_id`, `day`, `status` and `player_id`"),
    ('bets["stak"]', "stak", "no column `stak`", "`stake`?"),
    ('bets.select(F.expr("stake * ods")).show()', "ods", "no column `ods`", "After a `select` or an `agg`"),
    ('bets.groupBy("player_id").agg(F.sum("stake").alias("staked")).where("stake > 5").show()', "stake", "At this point, there's no column `stake`", "`staked`?"),
    ("bets.stak", "stak", "A DataFrame has no `.stak`", "`.stake`?"),
    ('bets.filtr("stake > 5")', "filtr", "it isn't a method", "`.filter`?"),
    ('bets.groupby("player_id").summ("stake")', "summ", "you have groups, and they have no `.summ`", "`.sum`?"),
    ('bets.groupBy("player_id").show()', "show", "you have groups, and not a table", '`.agg(F.sum("stake"))` or `.count()`'),
    ("bets.show().count()", "show", "`.show()` does its job and gives nothing back", "a line of its own"),
    ('F.summ("stake")', "summ", "no function `summ`", "`sum`?"),
    ('spark.table("bet")', "bet", "no table with the name `bet`", "`bets`?"),
    ('bets.write.partitionBy("dayy").mode("overwrite").parquet("/tmp/p")', "dayy", "a column that the table has", "`day`?"),
    ('bets.write.mode("overwritee").parquet("/tmp/d")', "overwritee", "no mode `overwritee`", "`overwrite`?"),
    ('spark.read.format("parqet").load("/tmp/there")', "parqet", "doesn't know the format `parqet`", "`parquet`?"),
    # and, or, not: they need another sign for columns
    ('bets.where(F.col("stake") > 5 & F.col("status") == "won")', 'F.col("stake") > 5 & F.col("status") == "won"', "`&` is stronger than `>` and `==`", '`(F.col("stake") > 5) & (F.col("status") == "won")`'),
    ('bets.where(F.col("status") == "won" & F.col("stake") > 5)', 'F.col("status") == "won" & F.col("stake") > 5', 'So it reads `"won" & F.col("stake")` first', '`(F.col("status") == "won") & (F.col("stake") > 5)`'),
    ('bets.where(F.col("stake") > 5 and F.col("status") == "won")', 'F.col("stake") > 5 and F.col("status") == "won"', "`and` wants a single yes or no", '`(F.col("stake") > 5) & (F.col("status") == "won")`'),
    ('bets.where(not F.col("stake") > 5).count()', 'not F.col("stake") > 5', "`not` wants a single yes or no", '`~(F.col("stake") > 5)`'),
    ('bets.where(F.col("status") in ["won", "void"]).count()', 'F.col("status") in ["won", "void"]', "`in` wants a single yes or no", '`F.col("status").isin(["won", "void"])`'),
    ('bets.where(1 < F.col("stake") < 6).count()', '1 < F.col("stake") < 6', "Two signs in one comparison", '`F.col("stake").between(…, …)`'),
    ("1 if bets.stake > 5 else 0", "bets.stake > 5", "`if` wants a single yes or no", "`F.when(condition, a).otherwise(b)`"),
    # Python's own functions, and values that aren't columns
    ("sum(bets.stake)", "sum(bets.stake)", "Python's own `sum`", "`F.sum(…)`"),
    ('bets.withColumn("m", max(F.col("stake"), F.col("bet_id"))).count()', 'max(F.col("stake"), F.col("bet_id"))', "Python's own `max`", "`F.greatest(…)`"),
    ('[x for x in F.col("stake")]', ALL, "A column isn't a list", "`.collect()`"),
    ('bets.withColumn("x", 5)', "5", "`5` is only one value", "`F.lit(5)`"),
    ("bets.select(5)", "5", "`5` is only one value", "the name of a column? It needs quotes"),
    ("bets.where(5)", "5", "`5` is only one value", "`F.lit(5)`"),
    ('bets.agg("stake")', 'agg("stake")', "a name alone doesn't say it", '`F.sum("stake")` or `F.max("stake")`'),
    ('bets.where(F.sum("stake") > 5)', "sum", "`.where()` looks at single rows", '`.where("total > 5")`'),
    ('bets.withColumn("n", F.row_number().over(Window.partitionBy("player_id")))', "row_number", "your window has none", '`Window.partitionBy(…).orderBy("placed_at")`'),
    ('bets.withColumn("n", F.explode("day")).show()', "explode", "`explode()` needs a list or a map, and `day` is a text", '`F.split("day", ",")`'),
    # two tables
    ('joined.select("player_id")', "player_id", "two columns with the name `player_id`", '`.join(other, "player_id")`'),
    ('joined.groupBy("player_id").count()', "player_id", "two columns with the name `player_id`", '`.join(other, "player_id")`'),
    ('joined.write.mode("overwrite").parquet("/tmp/d")', 'parquet("/tmp/d")', "a file can't have that", '`.join(other, "player_id")`'),
    ("bets.union(players)", "union(players)", "The first one has 5 columns, and the second one has 3 columns", "`.select(…)`"),
    ("bets.unionByName(players)", "unionByName(players)", "the second one has no `bet_id`", "`allowMissingColumns=True`"),
    # a new table
    ('spark.createDataFrame([(1, "a")], "id INT, stake DOUBLE")', ALL, "The column `stake` has the type `Double`, and one of your rows has `'a'` there", "the type in the schema"),
    ('spark.createDataFrame([(1, 5)], "id INT, stake DOUBLE")', ALL, "one of your rows has `5` there", "`5.0`, or `float(…)`"),
    ('spark.createDataFrame([], ["a"])', 'createDataFrame([], ["a"])', "The list is empty", '`spark.createDataFrame([], "bet_id INT, stake DOUBLE")`'),
    # files, S3, Kafka, and a Spark that's switched off
    ('bets.write.parquet("/tmp/there")', 'parquet("/tmp/there")', "already something at `/tmp/there`", '`.write.mode("overwrite")`'),
    ('spark.read.parquet("/cloud/lake/bets")', '"/cloud/lake/bets"', "nothing at `/cloud/lake/bets`", "inside of its container"),
    ('spark.read.json("s3a://lake/raw/bets")', ALL, "can't read `s3a://` addresses", "`cloud/spark.conf`"),
    ('spark.readStream.format("kafka").option("subscribe", "bets").load()', "kafka", "can't read from Kafka", "`spark-sql-kafka`"),
    ("spark.stop(); bets.count()", "spark.stop()", "already switched off here", "the very end of the script"),
    # values that Spark can't read
    ('spark.sql("SELECT cast(day AS date) FROM bets").show()', "cast(day AS date)", "There's a `'x'` in your data, and Spark can't turn it into a date", "`try_cast(… AS date)`"),
    ('bets.select(F.to_date("day")).show()', "to_date", "There's a `'x'` in your data", '`.try_cast("date")`'),
    ('spark.sql("SELECT cast(status AS int) FROM bets").show()', "cast(status AS int)", "can't turn it into a whole number", "`try_cast(… AS int)`"),
    ('spark.sql("SELECT stake + status FROM bets").show()', "stake + status", "There's a `'won'` in your data, and Spark can't turn it into a number", "are they mistakes?"),
    ('spark.sql("SELECT * FROM bets WHERE day > 5").show()', "day > 5", "There's a `'x'` in your data", "`try_cast(… AS bigint)`"),
    ('spark.sql("SELECT stake / 0 FROM bets").show()', "stake / 0", "divided by 0", "`F.try_divide(a, b)`"),
    # SQL: the same explanations as for PostgreSQL
    ('bets.where("stake > ")', '"stake > "', "`stake >` as a piece of SQL", "a missing value"),
    ("bets.where(\"status = 'won\")", "\"status = 'won\"", "as a piece of SQL", "a missing quote"),
    ('spark.sql("SELECT * FROM bet")', "bet", "no table `bet`", "`bets`?"),
    ('spark.sql("SELCT * FROM bets")', "SELCT", "no word `SELCT`", "Write `SELECT`"),
    ('spark.sql("SELECT player_id sum(stake) FROM bets GROUP BY player_id")', "sum(stake)", "a comma is missing", "there's always a comma"),
    ('spark.sql("SELECT player_id, stake FROM bets GROUP BY player_id")', "stake", "`GROUP BY player_id` makes one row", "`max(stake)`"),
    ('spark.sql("SELECT player_id, sum(stake) FROM bets")', ALL, "the query has no `GROUP BY`", "every normal column of the `SELECT`"),
    ('spark.sql("SELECT summ(stake) FROM bets")', "summ(stake)", "no function `summ()`", "`sum()`?"),
    ('spark.sql("SELECT round(stake, 2, 3) FROM bets")', "round", "`round()` takes 1 or 2 values in its brackets, and here, it gets 3", "Count the commas"),
    ('spark.sql("SELECT sum(array(1,2)) FROM bets")', "sum", "`sum()` needs a number or a length of time, and `array(1, 2)` is a list", "the right column?"),
    ('spark.sql("SELECT player_id FROM bets WHERE sum(stake) > 5 GROUP BY player_id")', "sum(stake)", "`WHERE` looks at single rows", "`HAVING`"),
    ('spark.sql("SELECT player_id FROM bets WHERE row_number() OVER (ORDER BY stake) = 1")', "WHERE", "Functions with `OVER` run after `WHERE`", "`WITH` block"),
    ('spark.sql("SELECT * FROM bets WHERE stake")', "stake", "a question with the answer yes or no", "`stake > 0`"),
    ('spark.sql("SELECT stake * 2 AS d FROM bets WHERE d > 5").show()', "d", "`WHERE` runs before `SELECT`", "`stake * 2`"),
    ('spark.sql("SELECT `stake` FROM bets WHERE status = won").show()', "won", "no column `won`", "`'won'`"),
    ('spark.sql("SELECT player_id FROM bets UNION SELECT player_id, username FROM players").show()', "UNION", "the same number of columns", "write `NULL`"),
    ('spark.sql("SELECT * FROM bets WHERE stake && 5").show()', "&&", "no sign `&&`", "Write `AND`"),
    # SQL in many lines
    ('spark.sql("""\n    SELECT player_id,\n           cast(day AS date) AS day\n    FROM bets\n""").show()', "cast(day AS date)", "There's a `'x'` in your data", "`try_cast(… AS date)`"),
    ('spark.sql("""\n    SELECT player_id,\n           sum(stake) / (count(*) - 2) AS average\n    FROM bets\n    GROUP BY player_id\n""").show()', "sum(stake) / (count(*) - 2)", "divided by 0", "`try_divide(a, b)`"),
    ('spark.sql("""\n    SELECT b.player_id,\n           sum(b.stak) AS staked\n    FROM bets b\n    JOIN players p ON p.player_id = b.player_id\n    GROUP BY b.player_id\n""").show()', "b.stak", "no column `stak`", "`stake`?"),
    ('spark.sql("""\n    SELECT p.country, p.username, count(*) AS bets\n    FROM bets b\n    JOIN players p ON p.player_id = b.player_id\n    GROUP BY p.country\n""").show()', "username", "`GROUP BY p.country` makes one row", "`max(username)`"),
    ('spark.sql("""\n    SELECT player_id\n    FROM bets b\n    JOIN players p ON p.player_id = b.player_id\n""").show()', "player_id", "More than one of your tables", "like `b.player_id`"),
    ('spark.sql("""\n    SELECT player_id\n           sum(stake) AS staked\n    FROM bets\n    GROUP BY player_id\n""").show()', "sum(stake)", "a comma is missing", "always a comma"),
    ('spark.sql("""\n    SELECT player_id\n    FORM bets\n""").show()', "FORM", "no word `FORM`", "Write `FROM`"),
    ('spark.sql("""\n    SELECT player_id, sum(stake) AS staked\n    FROM bets\n    WHERE sum(stake) > 5\n    GROUP BY player_id\n""").show()', "sum(stake)", "`WHERE` looks at single rows", "`HAVING`"),
]


def messages() -> dict[str, str]:
    """The statement -> what Spark said."""
    parts = re.split(r"(?m)^### ", (Path(__file__).parent / "spark_messages.txt").read_text(encoding="utf-8"))[1:]
    return {code: said.rstrip("\n") for code, said in (part.split("\n---\n", 1) for part in parts)}


def job(code: str) -> str:
    return HEAD + ("" if code.startswith("spark.stop") else "x = ") + code + "\n"


def log(source: str, line: int, said: str, file: str = "/cloud/jobs/job.py") -> str:
    """What spark-submit prints: the traceback stands between many lines about Spark itself."""
    java = "".join(f"\n\tat org.apache.spark.sql.classic.Dataset$.$anonfun$ofRows${n}(Dataset.scala:{n})" for n in range(30)) if said.startswith("py4j.") else ""
    return f'''26/12/25 06:17:11 INFO SparkContext: Running Spark version 4.3.0
26/12/25 06:17:12 WARN NativeCodeLoader: Unable to load native-hadoop library for your platform... using builtin-java classes where applicable
Traceback (most recent call last):
  File "{file}", line {line}, in <module>
    {source.split(chr(10))[line - 1].strip()}
  File "/opt/spark/python/lib/pyspark.zip/pyspark/sql/session.py", line 1810, in sql
  File "/opt/spark/python/lib/py4j-0.10.9.9-src.zip/py4j/java_gateway.py", line 1362, in __call__
{said}{java}
26/12/25 06:17:18 INFO SparkContext: Invoking stop() from shutdown hook
26/12/25 06:17:18 INFO ShutdownHookManager: Shutdown hook called'''


class SparkErrorsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.said = messages()

    def setUp(self):
        helpers.fresh_root("cloud/jobs")
        folder = tempfile.TemporaryDirectory(prefix="datashift-test-")
        self.addCleanup(folder.cleanup)
        self.enterContext(mock.patch.object(pasted, "SHOP", Path(folder.name)))

    def read(self, code: str, line: int, said: str | None = None, saved: bool = True) -> dict:
        source = job(code)
        (ROOT / "cloud" / "jobs" / "job.py").write_text(source if saved else "", encoding="utf-8")
        return pasted._read(log(source, line, said or self.said[code]), "" if saved else source, None)

    def test_every_message(self):
        """Python names the first line of a long statement, or the last one with its .show(). Both mean the same."""
        for code, mark, what, fix in ERRORS:
            last = LINE + code.count("\n")
            for line in dict.fromkeys((LINE, last)):
                with self.subTest(code, line=line):
                    out = self.read(code, line)
                    self.assertEqual((out["kind"], out["needs"], out["note"]), ("spark", "", ""))
                    why = out["why"]
                    self.assertIn(what, why["what"])
                    self.assertIn(fix, why["fix"])
                    self.assertEqual(marked(why), f"x = {code}" if mark == ALL else mark)
                    n = why["lines"][-1]["n"]
                    self.assertEqual(out["where"], f"`cloud/jobs/job.py`, line {n}" + (f", in the query of line {line}" if n != line else ""))
                    self.assertTrue(out["open"].endswith(f"/cloud/jobs/job.py:{n}"))
        self.assertEqual({code for code, *_ in ERRORS}, set(self.said))

    def test_the_script_in_the_second_box(self):
        for code, mark, what, fix in ERRORS[::5]:
            with self.subTest(code):
                self.assertEqual(self.read(code, LINE, saved=False)["why"], self.read(code, LINE)["why"])

    def test_every_sentence_is_whole(self):
        for code, *_ in ERRORS:
            why = self.read(code, LINE)["why"]
            for text in (why["what"], why["fix"]):
                with self.subTest(text):
                    self.assertRegex(text, r"^[A-Z`].*[.?]$")
                    self.assertEqual(text.count("`") % 2, 0)
                    self.assertNotIn("  ", text)
                    self.assertNotRegex(text, r"\bNone\b|\{\w*\}")

    def test_python_can_read_what_it_recommends(self):
        """`(F.col("stake") > 5) & (F.col("status") == "won")` is only a help if it works. Here: at least, Python can read it."""
        n = 0
        for code, *_ in ERRORS:
            for piece in re.findall(r"`([^`]+)`", self.read(code, LINE)["why"]["fix"]):
                if re.match(r"\.?\w*\(|F\.|~\(|spark\.|Window\.|\.\w", piece) and " AS " not in piece and not piece.startswith("try_"):
                    ast.parse("x" * piece.startswith(".") + piece.replace("…, …", "a, b").replace("…", "a"))
                    n += 1
        self.assertGreater(n, 25)

    def test_the_message_without_the_noise(self):
        out = self.read(ERRORS[0][0], LINE)
        self.assertEqual(out["said"], "[UNRESOLVED_COLUMN.WITH_SUGGESTION] A column, variable, or function parameter with name `stak` cannot be resolved. "
                                      "Did you mean one of the following? [`stake`, `day`, `status`, `bet_id`, `player_id`].")
        self.assertIn("Nearly all lines of such a log are about Spark itself", out["how"])
        self.assertLessEqual(len(out["rows"]), 14)
        self.assertEqual(self.read('spark.read.json("s3a://lake/raw/bets")', LINE)["said"], "java.lang.RuntimeException: java.lang.ClassNotFoundException: Class org.apache.hadoop.fs.s3a.S3AFileSystem not found")

    def test_a_mistake_in_a_function_of_the_player(self):
        """A UDF runs in another Python, inside of Spark. Its traceback stands in the message, and that one is about the player's code."""
        code = 'bets.withColumn("u", F.udf(lambda s: s + "a", "string")("stake")).show()'
        said = ("pyspark.errors.exceptions.captured.PythonException: \n  An exception was thrown from the Python worker:\nTraceback (most recent call last):\n"
                f'  File "/cloud/jobs/job.py", line {LINE}, in <lambda>\n    x = {code}\n                                             ~~^~~~~\nTypeError: unsupported operand type(s) for +: \'float\' and \'str\'')
        out = self.read(code, LINE, said)
        self.assertEqual(out["where"], f"`cloud/jobs/job.py`, line {LINE}")
        self.assertIn('`s` is a number, and `"a"` is a text', out["why"]["what"])

    def test_a_message_that_nobody_knows(self):
        """Then the page still shows which lines matter."""
        out = self.read("bets.count()", LINE, "pyspark.errors.exceptions.captured.AnalysisException: [THE_MOON_IS_TOO_BRIGHT] Come back tomorrow. SQLSTATE: 12345")
        self.assertEqual((out["kind"], out["said"], out["where"]), ("spark", "[THE_MOON_IS_TOO_BRIGHT] Come back tomorrow.", f"`cloud/jobs/job.py`, line {LINE}"))
        self.assertEqual((out["why"]["what"], out["why"]["fix"]), ("", ""))

    def test_any_message_with_any_statement(self):
        """The script can be another one by now. No crash, and the place is always inside of the script."""
        rnd = random.Random(7)
        codes = [code for code, *_ in ERRORS]
        for _ in range(700):
            code, other = rnd.choice(codes), rnd.choice(codes)
            source = job(code)
            if rnd.random() < 0.3:
                a = rnd.randrange(len(HEAD), len(source))
                source = source[:a] + rnd.choice(["", "x", '"', "(", ".", "\n"]) + source[a + rnd.randint(0, 3):]
            said, *more = self.said[other].split("\n")
            try:
                ast.parse(source)
            except SyntaxError:
                continue
            words, advice, at = sparkerrors.explain(said, more, source, LINE + rnd.choice((0, 0, 1, 5)), pasted._queries)
            json.dumps([words, advice, at])
            self.assertTrue(words)
            if at:
                self.assertTrue(0 <= at[0] < at[1] <= len(source), (source, said))

    def test_the_file_that_it_names(self):
        """The repair for S3 and Kafka is a line in cloud/spark.conf. The course must really have it there."""
        content = helpers.REPO / "datashift" / "content"
        for name, words in (("level11.py", ("spark.jars.packages", "hadoop-aws")), ("level12.py", ("spark.jars.packages", "spark-sql-kafka"))):
            text = (content / name).read_text(encoding="utf-8")
            for word in (*words, "cloud/spark.conf"):
                self.assertIn(word, text, name)


if __name__ == "__main__":
    unittest.main()
