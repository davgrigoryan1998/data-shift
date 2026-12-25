"""The Help page: its entries are well formed, and the errors that players really see find their entry.

The error texts below are copied from the real programs. The matching is the same as in helpHit() in app.js.
"""
import json
import re
import unittest

from tests.helpers import REPO
from datashift.content import MISSIONS

# What the program printed -> the start of the entry's title (without the backticks) that must come up.
REAL_ERRORS = {
    "SQL Error [42803]: ERROR: column \"p.username\" must appear in the GROUP BY clause or be used in an aggregate function\n  Position: 18":
        "column … must appear in the GROUP BY",
    "SQL Error [42803]: ERROR: aggregate functions are not allowed in WHERE\n  Position: 36":
        "aggregate functions are not allowed",
    "SQL Error [42P20]: ERROR: window functions are not allowed in WHERE\n  Position: 40":
        "aggregate functions are not allowed",
    "SQL Error [42702]: ERROR: column reference \"player_id\" is ambiguous\n  Position: 8":
        "column reference \"player_id\" is ambiguous",
    "SQL Error [42P01]: ERROR: missing FROM-clause entry for table \"g\"\n  Position: 8":
        "missing FROM-clause entry",
    "SQL Error [42601]: ERROR: syntax error at or near \"FROM\"\n  Position: 27":
        "syntax error at or near … in DBeaver",
    "SQL Error [42883]: ERROR: operator does not exist: text > integer\n  Hint: No operator matches the given name and argument types. You might need to add explicit type casts.\n  Position: 33":
        "operator does not exist",
    "SQL Error [22P02]: ERROR: invalid input syntax for type numeric: \"abc\"\n  Position: 34":
        "invalid input syntax",
    "SQL Error [22008]: ERROR: date/time field value out of range: \"2026-13-45\"\n  Position: 38":
        "invalid input syntax",
    "SQL Error [42883]: ERROR: function round(double precision, integer) does not exist\n  Hint: No function matches the given name and argument types. You might need to add explicit type casts.\n  Position: 8":
        "function round(double precision",
    "SQL Error [22012]: ERROR: division by zero":
        "division by zero",
    "SQL Error [42703]: ERROR: column \"double_stake\" does not exist\n  Position: 60":
        "SQL says column \"Malta\" does not exist",
    "DISM failed. No operation was performed.\nFailed to enable Windows component 'VirtualMachinePlatform' (exit code 3247440897)\nError code: Wsl/WSL_E_INSTALL_COMPONENT_FAILED":
        "wsl --install fails",
    "WSL2 is unable to start since virtualization is not enabled on this machine.\nPlease ensure the \"Virtual Machine Platform\" optional component is enabled and virtualization is turned on in your computer's firmware settings.\nEnable \"Virtual Machine Platform\" by running: wsl.exe --install --no-distribution":
        "WSL or Docker says that virtualization",
    "failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine; check if the path is correct and if the daemon is running: open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified.":
        "Docker says failed to connect",
    "no configuration file provided: not found":
        "Docker says no configuration file provided",
    'service "db" is not running':
        'Docker says service "db" is not running',
    'service "db" has no container to start':
        'Docker says service "db" is not running',
    "Error response from daemon: failed to set up container networking: driver failed programming external connectivity on endpoint data-shift-db-1 (d5292ac7805e): Bind for 0.0.0.0:5432 failed: port is already allocated":
        "port is already allocated when I start the database",
    "Error response from daemon: failed to set up container networking: driver failed programming external connectivity on endpoint data-shift-airflow-1 (d5292ac7805e): Bind for 127.0.0.1:8080 failed: port is already allocated":
        "port is already allocated when I start Airflow",
    "duckdb : The term 'duckdb' is not recognized as the name of a cmdlet, function, script file, or operable program.\nAt line:1 char:1":
        "duckdb is not recognized",
    "docker : The term 'docker' is not recognized as the name of a cmdlet, function, script file, or operable program.":
        "docker, git or python is not recognized",
    'connection failed: connection to server at "127.0.0.1", port 5432 failed: FATAL:  password authentication failed for user "playline"':
        "password authentication failed",
    "psycopg.errors.ConnectionTimeout: connection timeout expired\nMultiple connection attempts failed. All failures were:\n- host: 'localhost', port: 5432, hostaddr: '::1': connection timeout expired":
        "My script does nothing for minutes",
    "Traceback (most recent call last):\n  File \"C:\\x\\generator\\generate.py\", line 4, in <module>\n    from faker import Faker\nModuleNotFoundError: No module named 'faker'":
        "No module named 'faker'",
    "C:\\x\\data-shift\\.venv\\Scripts\\python.exe: can't open file 'C:\\\\x\\\\data-shift\\\\practice\\\\practice\\\\bet.py': [Errno 2] No such file or directory":
        "can't open file",
    ">>> python practice/bet.py\n  File \"<python-input-0>\", line 1\n    python practice/bet.py\n           ^^^^^^^^\nSyntaxError: invalid syntax":
        "The terminal shows >>>",
    "Traceback (most recent call last):\n  File \"C:\\x\\practice\\bet.py\", line 6, in <module>\n    print(f\"{player} gets {mony:.2f} euros\")\n                           ^^^^\nNameError: name 'mony' is not defined. Did you mean: 'money'?":
        "NameError",
    "  File \"C:\\x\\practice\\bet.py\", line 6\n    if status == \"won\"\n                      ^\nSyntaxError: expected ':'":
        "SyntaxError",
    "  File \"C:\\x\\practice\\bet.py\", line 7\n    money = stake * odds\n    ^^^^^\nIndentationError: expected an indented block after 'if' statement on line 6":
        "IndentationError",
    "    print(\"12.50\" + 2)\n          ~~~~~~~~^~~\nTypeError: can only concatenate str (not \"int\") to str":
        "TypeError with str",
    "    money = stake * odds\n            ~~~~~~^~~~~~\nTypeError: can't multiply sequence by non-int of type 'float'":
        "TypeError with str",
    "    print(f\"{money:.2f}\")\n              ^^^^^^^^^^^\nTypeError: unsupported format string passed to NoneType.__format__":
        "TypeError with str",
    "AttributeError: 'NoneType' object has no attribute 'date'":
        "TypeError with str",
    "    print(bets[10])\n          ~~~~^^^^\nIndexError: list index out of range":
        "IndexError: list index out of range",
    "    print(bet[\"Player\"])\n          ~~~^^^^^^^^^^\nKeyError: 'Player'":
        "IndexError: list index out of range",
    "TypeError: can't compare offset-naive and offset-aware datetimes":
        "can't compare offset-naive",
    "AttributeError: module 'random' has no attribute 'choice' (consider renaming 'C:\\x\\practice\\random.py' since it has the same name as the standard library module named 'random' and the import system gives it precedence)":
        "module 'random' has no attribute",
    "  File \"C:\\Program Files\\Python313\\Lib\\encodings\\cp1252.py\", line 23, in decode\nUnicodeDecodeError: 'charmap' codec can't decode byte 0x81 in position 12: character maps to <undefined>":
        "'charmap' codec can't decode",
    "    dbname=os.environ[\"POSTGRES_DB\"],\n  File \"<frozen os>\", line 717, in __getitem__\nKeyError: 'POSTGRES_DB'":
        "KeyError: 'POSTGRES_DB'",
    'psycopg.errors.UniqueViolation: duplicate key value violates unique constraint "players_username_key"\nDETAIL:  Key (username)=(anna) already exists.':
        "duplicate key value",
    "psycopg.errors.DependentObjectsStillExist: cannot drop table players because other objects depend on it\nDETAIL:  constraint bets_player_id_fkey on table bets depends on table players":
        "cannot drop table players",
    'SQL Error [42P01]: ERROR: relation "players" does not exist\n  Position: 15':
        'relation "players" does not exist',
    "SQL Error [42501]: ERROR: permission denied for table players":
        "permission denied for table players",
    'SQL Error [42703]: ERROR: column "Malta" does not exist\n  Position: 46':
        'SQL says column "Malta"',
    'Binder Error: Referenced column "Malta" not found in FROM clause!\nCandidate bindings: "country"\n\nLINE 1: ... where country = "Malta"':
        'SQL says column "Malta"',
    '_duckdb.IOException: IO Error: Cannot open file "C:\\x\\data\\warehouse.duckdb": The process cannot access the file because it is being used by another process.\n\nFile is already open in \nC:\\Windows\\System32\\dllhost.exe (PID 28788)':
        "The process cannot access the file",
    'IO Error: Could not set lock on file "/opt/project/data/warehouse.duckdb": Conflicting lock is held in /usr/python/bin/python3.13 (PID 231).':
        "The process cannot access the file",
    'Catalog Error: Table with name bets does not exist!\nDid you mean "pg_settings"?\n\nLINE 1: select * from bets':
        "Table with name … does not exist, but my script",
    'IO Error: Cannot open database "C:\\x\\dbt\\data\\warehouse.duckdb" in read-only mode: database does not exist':
        "Cannot open database",
    "_duckdb.IOException: IO Error: Trying to read a database file with storage version number 1004, but we can only read storage versions between 64 and 69.\nThe database file was created with a newer version of DuckDB.":
        "Trying to read a database file",
    "Trying to read a database file with version number 64, but we can only read version 51.":   # an older DuckDB's words
        "Trying to read a database file",
    'IO Error: No files found that match the pattern "data/lake/bets/*/*.parquet"':
        "DuckDB says No files found",
    "Error: Invalid value for '--profiles-dir': Path 'C:\\Users\\x\\.dbt' does not exist.":
        "dbt says Path '….dbt' does not exist",
    "Encountered an error:\nKeyError: 'dbt_duckdb://macros\\\\columns.sql'":
        "dbt stops with KeyError",
    '  Runtime Error in model stg_bets (models\\staging\\stg_bets.sql)\n  Parser Error: syntax error at or near ";"':
        'dbt says syntax error at or near ";"',
    '  Catalog Error: Table with name "rawdata.players" does not exist because schema "rawdata" does not exist.\n  \n  LINE 9: from "warehouse"."rawdata"."players"':
        "dbt says Table with name … does not exist because schema",
    "Compilation Error\n  Model 'model.playline.dim_games' (models\\marts\\dim_games.sql) depends on a node named 'stg_game' which was not found":
        "dbt says depends on a node named",
    "    while scanning a block scalar\n    found a tab character that violates indentation\n      in \"<unicode string>\", line 7, column 1":
        "dbt or Docker complains about a YAML file",
    "failed to parse C:\\x\\docker-compose.yml: yaml: line 11: did not find expected key":
        "dbt or Docker complains about a YAML file",
    "validating C:\\x\\docker-compose.yml:  additional properties 'airflow' not allowed":
        "dbt or Docker complains about a YAML file",
    "[WARNING]: Nothing to do. Try checking your model configs and model specification args":
        "dbt source freshness says Nothing to do",
    "  Could not compute freshness for source _loads: no 'loaded_at_field' provided and duckdb adapter does not support metadata-based freshness checks.":
        "dbt source freshness says Nothing to do",
    'IO Error: Cannot open file "/opt/project/data/warehouse.duckdb": Permission denied':
        "A task's log says Permission denied",
    'IO Error: Unable to connect to Postgres at "host=db port=5432 dbname=playline user=playline connect_timeout=5": could not translate host name "db" to address: Name or service not known':
        "A task's log says could not translate host name",
    "AirflowException: Bash command failed. The command returned a non-zero exit code 1.":
        "The log of a red task says only Bash command failed",
    'Unable to connect to Postgres at "host=localhost port=5432 dbname=playline": connection to server at "localhost" (127.0.0.1), port 5432 failed: Connection refused\n\tIs the server running on that host and accepting TCP/IP connections?':
        "A task's log says connection refused",
    "C:\\x\\fan-shop-pipeline\\.venv\\Scripts\\python.exe: No module named pytest":
        "No module named pytest",
    "no tests ran in 0.01s":
        "pytest says no tests ran",
    "error: src refspec main does not match any\nerror: failed to push some refs to 'https://github.com/x/fan-shop-pipeline.git'":
        "error: src refspec main",
    "error: remote origin already exists.":
        "error: remote origin already exists",
    "To https://github.com/x/fan-shop-pipeline.git\n ! [rejected]        main -> main (fetch first)\nerror: failed to push some refs to 'https://github.com/x/fan-shop-pipeline.git'\nhint: Updates were rejected because the remote contains work that you do not\nhint: have locally.":
        "git push was rejected",
    "fatal: refusing to merge unrelated histories":
        "git push was rejected",
    "remote: Repository not found.\nfatal: repository 'https://github.com/x/fan-shop-pipeline.git/' not found":
        "remote: Repository not found",
    " ! [remote rejected] add-ci -> add-ci (refusing to allow an OAuth App to create or update workflow `.github/workflows/ci.yml` without `workflow` scope)":
        "GitHub refuses my workflow file",
    "Error: Process completed with exit code 1.":
        "My tests pass here, but they're red on GitHub",
    "Error: Creating Pages deployment failed\nError: HttpError: Not Found\nError: Error: Failed to create deployment (status: 404). Ensure GitHub Pages has been enabled: https://github.com/x/fan-shop-pipeline/settings/pages":
        "The job publish fails",
    "fatal: not a git repository (or any of the parent directories): .git":
        "fatal: not a git repository",
    "warning: in the working copy of 'README.md', LF will be replaced by CRLF the next time Git touches it":
        "Git warns LF will be replaced",
    # Level 11: the lake and Spark
    'botocore.exceptions.EndpointConnectionError: Could not connect to the endpoint URL: "http://127.0.0.1:9000/"': "Could not connect to the endpoint",
    "_duckdb.IOException: IO Error: Could not connect to server error for HTTP GET to 'http://127.0.0.1:9000/playline-lake/?encoding-type=url'": "Could not connect to the endpoint",
    "botocore.exceptions.ClientError: An error occurred (SignatureDoesNotMatch) when calling the ListObjectsV2 operation: The request signature we calculated does not match": "The lake says SignatureDoesNotMatch",
    "botocore.exceptions.ClientError: An error occurred (InvalidAccessKeyId) when calling the ListObjectsV2 operation: The Access Key Id you provided does not exist": "The lake says SignatureDoesNotMatch",
    "botocore.errorfactory.AccessDenied: An error occurred (AccessDenied) when calling the GetObject operation: Access Denied": "AccessDenied or HTTP 403",
    "_duckdb.HTTPException: HTTP Error: HTTP GET error reading 's3://playline-lake/players/players.parquet' (HTTP 403 Forbidden)\n\nAccessDenied: Access Denied": "AccessDenied or HTTP 403",
    "botocore.errorfactory.NoSuchBucket: An error occurred (NoSuchBucket) when calling the ListObjectsV2 operation: The specified bucket does not exist": "NoSuchBucket",
    '_duckdb.IOException: IO Error: No files found that match the pattern "s3://playline-lake/evnts/*/*.parquet"': "DuckDB says No files found",
    'Exception in thread "main" java.lang.RuntimeException: [unresolved dependency: org.apache.hadoop#hadoop-aws;3.5.0: not found]': "Spark stops with unresolved",
    "python3: can't open file '/cloud/jobs/nofile.py': [Errno 2] No such file or directory": "Spark can't find my file",
    "pyspark.errors.exceptions.captured.AnalysisException: [PATH_NOT_FOUND] Path does not exist: s3a://playline-lake/evnts. SQLSTATE: 42K03": "Spark says PATH_NOT_FOUND",
    "AnalysisException: [UNRESOLVED_COLUMN.WITH_SUGGESTION] A column, variable, or function parameter with name `dayy` cannot be resolved. Did you mean": "Spark says UNRESOLVED_COLUMN",
    ": java.nio.file.AccessDeniedException: s3a://playline-lake/events: org.apache.hadoop.fs.s3a.auth.NoAuthWithAWSException: No AWS Credentials provided by": "Spark can't open the lake",
    # Level 12: APIs and Kafka
    "requests.exceptions.ConnectionError: HTTPConnectionPool(host='127.0.0.1', port=8770): Max retries exceeded with url: /v1/matches?limit=100 (Caused by NewConnectionError(\"HTTPConnection(host='127.0.0.1', port=8770): Failed to establish a new connection: [WinError 10061] No connection could be made because the target machine actively refused it\"))": "Failed to establish a new connection",
    "requests.exceptions.HTTPError: 401 Client Error: Unauthorized for url: http://127.0.0.1:8770/v1/matches?limit=100": "401 Client Error",
    "requests.exceptions.HTTPError: 429 Client Error: Too Many Requests for url: http://127.0.0.1:8770/v1/matches?limit=100": "429 Too Many Requests",
    "requests.exceptions.HTTPError: 503 Server Error: Service Unavailable for url: http://127.0.0.1:8770/v1/matches?limit=100": "429 Too Many Requests",
    "%3|1798097148.870|FAIL|rdkafka#consumer-1| [thrd:127.0.0.1:9092/bootstrap]: 127.0.0.1:9092/bootstrap: Connect to ipv4#127.0.0.1:9092 failed: Unknown error (after 2047ms in state CONNECT)": "Kafka: Connect to ipv4",
    "%3|1798097148.870|FAIL|rdkafka#consumer-1| [thrd:kafka:19092/bootstrap]: kafka:19092/bootstrap: Failed to resolve 'kafka:19092': No such host is known.": "Kafka: Failed to resolve",
    'KafkaError{code=UNKNOWN_TOPIC_OR_PART,val=3,str="Subscribed topic not available: bet: Broker: Unknown topic or partition"}': "Kafka: UNKNOWN_TOPIC_OR_PART",
    "Error while executing topic command : Topic 'bets' already exists.": "Kafka: Topic 'bets' already exists",
    "Error: Assignments can only be reset if the group 'busy' is inactive, but the current state is Stable.": "Kafka: Assignments can only be reset",
    "pyspark.errors.exceptions.captured.AnalysisException: [KAFKA_DATA_SOURCE_NOT_ENABLED] Failed to find data source: kafka. Please deploy the application as per": "Spark says Failed to find data source",
    "AnalysisException: [STREAMING_OUTPUT_MODE.UNSUPPORTED_OPERATION] Invalid streaming output mode: append. This output mode is not supported for streaming aggregations without watermark on streaming DataFrames/DataSets.": "Spark: streaming aggregations without watermark",
}


def entries() -> list[tuple[str, dict]]:
    text = (REPO / "datashift/web/help.js").read_text(encoding="utf-8")
    groups = json.loads(text[text.index("window.HELP_FAQ = ") + len("window.HELP_FAQ = "):].strip().rstrip(";"))
    return [(g["group"], x) for g in groups for x in g["items"]]


class HelpTest(unittest.TestCase):
    def test_entries_are_well_formed(self):
        titles = [x["q"] for _, x in entries()]
        self.assertEqual(len(titles), len(set(titles)))
        for _, x in entries():
            with self.subTest(x["q"]):
                self.assertEqual(x["q"].count("`") % 2, 0)
                self.assertEqual(x["a"].count("`") % 2, 0)
                self.assertEqual(x["a"].count("**") % 2, 0)
                for e in x.get("e", []):
                    re.compile(e)
                for task in re.findall(r"\btask (\d+\.\w+)", x["a"]):
                    self.assertIn(task, MISSIONS)

    def test_real_errors_find_their_answer(self):
        for error, title in REAL_ERRORS.items():
            with self.subTest(error[:90]):
                text = re.sub(r"\s+", " ", error).strip()
                found = [x["q"].replace("`", "") for _, x in entries() if any(re.search(e, text, re.I) for e in x.get("e", []))]
                self.assertTrue(any(q.startswith(title) for q in found), f"found: {found}")
                self.assertLessEqual(len(found), 2, found)


if __name__ == "__main__":
    unittest.main()
