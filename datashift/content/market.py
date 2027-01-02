"""What job ads ask for, and what a player of this game can honestly answer.

Three lists. TAUGHT: the course teaches it, and the named tasks prove it. NEAR: the course doesn't have this tool, but it teaches the same
idea with another one. NEW: neither, so the honest answer is "not yet". ABOUT: things about a person, which only their own stories can show.

"find" are regular expressions for the names of a tool, "wide" for general words ("cloud platforms"). Upper and lower case are the same,
except inside (?-i:...): "Spark" is a tool, and "spark" can be a feeling. jobs.py adds the borders of the words.

A "say" sentence has to be true for somebody who has finished the tasks, and for nobody else. It also says what's missing.

"share": out of 100 ads for data engineers, how many name it. From one study, so that the numbers can be compared.
"""
from __future__ import annotations

STUDY = {"ads": 6877, "when": "May 2026", "by": "InterviewStack.io",
         "url": "https://dev.to/gnana_6392e836fd500a957dc/data-engineer-skills-companies-want-in-2026-6877-posting-analysis-44p9"}

# ------------------------------------------------------------------ the course teaches it

TAUGHT = [
    {"id": "sql", "name": "SQL", "find": r"(?:ANSI )?SQL|SQL quer(?:y|ies)", "tasks": ["1.S3", "1.7", "1.8"], "share": 71,
     "say": "I write SQL with joins, CTEs and window functions. In one project, a revenue report was too high because a join counted bets twice. I found it, and the new number was the same as Finance's, to the cent."},
    {"id": "sql2", "name": "Advanced SQL", "find": r"advanced SQL|complex (?:SQL )?quer(?:y|ies)|window functions?|analytical functions?|CTEs?", "tasks": ["1.8", "4.3", "4.4", "4.S", "4.R"], "share": None,
     "say": "I've built a seven-day average that also works for days without data, a table that shows how many players come back after one, two and three months, a query for days in a row, each on the player's own clock, and recursive queries that follow invitations over eleven levels."},
    {"id": "python", "name": "Python", "family": "language", "find": r"Python ?3?", "tasks": ["1.3", "1.5", "2.6", "2.P"], "share": 71,
     "say": "I use Python for pipelines. One script goes through two million log lines with 10 MB of memory, because it never keeps more than one. For another one, I cleaned a partner's file with two versions of the same data, repeated lines and wrong time zones, and turned it into one table."},
    {"id": "oop", "name": "Object-oriented Python", "find": r"object[- ]oriented(?: (?:programming|design|Python|principles))?|OOP|type hints?|type annotations?|dataclass(?:es)?", "tasks": ["2.C"], "share": None,
     "say": "I use classes when they save work. We had three copied scripts for three suppliers, and a repaired bug was only repaired in one of them. I made one base class with the rules, and a small class for each file format. The next supplier took 15 lines."},
    {"id": "pandas", "name": "pandas", "find": r"pandas", "tasks": ["2.D"], "share": None,
     "say": "I use pandas for tables that fit into the memory. I once took over a report that was only ten euros wrong. Behind that were four mistakes of about €600 to €1,100 that nearly cancelled each other out. My version compares its total with the source, and stops if they're different."},
    {"id": "postgres", "name": "PostgreSQL", "family": "database", "find": r"PostgreSQL|Postgres|PSQL", "wide": r"relational databases?|RDBMS|SQL databases?|databases", "tasks": ["1.2", "1.5", "3.T", "3.P"], "share": None,
     "say": "PostgreSQL is the database in all my projects. I designed the tables with their keys and money types, and loaded more than 100,000 rows. I know what happens when two programs write at the same time: my payout job pays each bonus once, even if two copies of it run together."},
    {"id": "procedures", "name": "Stored procedures and triggers", "find": r"stored[- ]proc(?:edure)?s?|PL/?(?:pg)?SQL|T-?SQL|(?:database |SQL )triggers?|(?:SQL|database) functions?|UDFs?|materiali[sz]ed views?", "tasks": ["3.F"], "share": None,
     "say": "I've repaired an old stored procedure in PostgreSQL: it counted failed deposits, and it couldn't run twice. I've also written triggers that log every change of a limit and refuse some of them. I keep such code in Git, and I use it only where nobody may go around a rule."},
    {"id": "linux", "name": "Linux and Bash", "find": r"Linux|Unix|Bash|shell[- ]script\w*|command[- ]line", "tasks": ["6.L"], "share": None,
     "say": "I find my way on a Linux server without a desktop. A nightly export had failed for three nights. In the terminal, I found a full disk, missing rights and wrong line ends, and I changed the script so that it stops at the first mistake."},
    {"id": "git", "name": "Git", "find": r"Git|GitHub|GitLab|Bitbucket", "wide": r"version control(?: systems?)?|source control", "tasks": ["1.G", "3.G"], "share": None,
     "say": "My code is in Git. I work on a branch and merge it when it's ready, with commits that say why something changed. In a conflict, I first read what the other person wanted. And I run the tests after every merge, because Git only compares lines."},
    {"id": "docker", "name": "Docker", "find": r"Docker(?:[- ]Compose)?", "wide": r"containers|containeri[sz]ation", "tasks": ["1.2", "6.2"], "share": 14,
     "say": "I run my databases and Airflow in Docker Compose, and I've written my own image for Airflow."},
    {"id": "pipelines", "name": "Data pipelines (ETL and ELT)", "find": r"ETLs?(?: ?/ ?ELTs?)?|ELTs?(?: ?/ ?ETLs?)?|data[- ]pipelines?|pipelines?|data ingestion|data integration", "tasks": ["3.2", "3.3"], "share": 74,
     "say": "I've built a pipeline from Postgres into a warehouse: first everything, then only what has changed. Each run writes down what it loaded, so I can see what happened later."},
    {"id": "incremental", "name": "Incremental loads", "find": r"incremental(?: loads?| loading| models?| processing)?|upserts?|CDC|change data capture|late[- ]arriv\w+|late data", "tasks": ["3.3", "3.B"], "share": None,
     "say": "I load only the rows that changed, and I compare both sides afterwards. That's how I found changes that had an old date, which the load had left out without any error."},
    {"id": "safe", "name": "Runs that are safe to repeat", "find": r"idempoten\w+|backfill\w*|fault[- ]toleran\w+", "tasks": ["2.B", "3.3", "3.T"], "share": None,
     "say": "If one of my jobs runs twice, the result is the same. I learned why after an export had doubled one month of revenue."},
    {"id": "lake", "name": "Data lake and Parquet", "find": r"data[- ]?lakes?|lakehouses?|Parquet|Avro|partition\w*", "tasks": ["2.2", "2.3", "2.4"], "share": 15,
     "say": "I've built a small data lake: Parquet files in one folder for each month, and the totals checked against the database."},
    {"id": "warehouse", "name": "Data warehouse", "family": "warehouse", "find": r"DuckDB", "wide": r"data[- ]?warehous\w+|warehous(?:es|ing)|DWH|OLAP|analytical databases?|columnar \w+|cloud warehouses?", "tasks": ["4.2", "4.B"], "share": 27,
     "say": "I've built a warehouse with DuckDB, and made a dashboard 99% cheaper: it read all bets every minute, and now it reads a small table."},
    {"id": "modeling", "name": "Data modeling", "find": r"data model(?:l?ing|l?er|s)?|dimensional model(?:l?ing|s)?|star[- ]schemas?|snowflake schemas?|Kimball|SCDs?|slowly changing dimensions?|fact tables?|data[- ]?marts?|marts|normali[sz]ation|normal forms?|relational model\w*|ER[- ]diagrams?|entity[- ]relationship\w*|medallion(?: architecture)?", "tasks": ["5.N", "5.4", "5.H", "8.3"], "share": 38,
     "say": "I've built both kinds. For an app, I turned a big sheet into small tables with keys, so nobody can save two managers for one campaign. For reports, I built a star schema: one row for each bet, with players and games around it."},
    {"id": "dbt", "name": "dbt", "family": "transform", "find": r"dbt(?: ?(?:core|cloud|labs))?", "tasks": ["5.2", "5.3", "5.4"], "share": 24,
     "say": "My models are in dbt, from the raw tables to the marts, with tests for keys, allowed values and one business rule."},
    {"id": "airflow", "name": "Airflow", "family": "schedule", "find": r"(?:Apache )?Airflow|DAGs?|MWAA|Cloud Composer|Astronomer", "wide": r"(?<!container )(?<!containers & )(?<!containers and )orchestrat\w+|workflow (?:management|automation|scheduling)|job scheduling", "tasks": ["6.2", "6.3"], "share": 29,
     "say": "I run my pipeline with Airflow every hour: load, build, test, compare. It tries again when the database is away for a moment, and tells me when the last try fails, too."},
    {"id": "quality", "name": "Data quality", "family": "checks", "find": r"data[- ]quality(?: (?:checks?|tests?|testing|rules|assurance))?|data (?:validation|integrity|accuracy|reliability|correctness|consistency)|data tests?|reconciliation|quality checks", "tasks": ["5.3", "7.3", "7.4"], "share": 43,
     "say": "I check data in three places: when it arrives, between two tables, and against what's normal for that day of the week. Impossible data stops the pipeline, and strange data only sends a warning."},
    {"id": "migration", "name": "Data migration", "find": r"(?:data|database|warehouse|platform|cloud|legacy|system) migrations?|migrat(?:e|ing) (?:data|databases?|reports?|pipelines?|legacy|existing|from)\b", "tasks": ["4.D"], "share": None,
     "say": "I've moved a monthly report to a new system. The totals were the same to 99.99%, but I compared every player, and almost half of them were different. I found the four mistakes, and I could explain every difference that was left."},
    {"id": "monitoring", "name": "Monitoring and alerts", "family": "watch", "find": r"monitoring|observability|alert(?:s|ing)|SLAs?|incidents?(?: (?:response|management))?|root[- ]cause(?: analys[ei]s)?|data freshness", "tasks": ["6.B", "7.2", "7.B"], "share": 31,
     "say": "I've set up alerts, and a check that notices when a pipeline has stopped. In one incident, I kept the bad rows apart, repaired the rest, and wrote down what we'd change."},
    {"id": "tests", "name": "Automated tests", "find": r"unit[- ]test\w*|integration[- ]test\w*|end-to-end tests?|automated test\w*|test automation|pytest|TDD|test coverage|testing frameworks?|tests(?=, | and )", "tasks": ["10.3", "10.4"], "share": None,
     "say": "I test pipelines with pytest: small made-up orders go in, and I've calculated by hand what has to come out. Then I put bugs into a copy of the code, to see if the tests find them."},
    {"id": "cicd", "name": "CI/CD", "family": "ship", "find": r"GitHub Actions", "wide": r"CI ?/ ?CD|CICD|continuous (?:integration|delivery|deployment)(?:(?: and |/)(?:delivery|deployment))?|DevOps(?: practices)?", "tasks": ["10.5", "10.6"], "share": 30,
     "say": "GitHub Actions runs my tests for every pull request, on an empty computer. When I merge, it publishes the new version."},
    {"id": "s3", "name": "Cloud storage (S3)", "family": "storage", "find": r"(?:AWS |Amazon )?S3|MinIO", "wide": r"object storages?|cloud storages?|blob storages?", "tasks": ["11.2", "11.4"], "share": 13,
     "say": "I've put ten million events into storage with an S3 interface, and changed the files so that a query reads 300 times less. It ran on my own computer, not in a paid account."},
    {"id": "access", "name": "Access rights", "find": r"(?:AWS )?IAM|access controls?|RBAC|role[- ]based access|least[- ]privilege|access management|(?:data )?permissions", "tasks": ["8.2", "11.3"], "share": None,
     "say": "I've given analysts a role that can't see names and emails, and written a storage policy for reading only. Then I tested that the closed doors stay closed."},
    {"id": "privacy", "name": "Personal data", "find": r"GDPR|PII|personal data|data (?:privacy|protection|security)|right to (?:be forgotten|erasure)|sensitive data", "tasks": ["8.2", "8.F"], "share": None,
     "say": "I know which columns are personal data, and I give people access only to what they need. I've also written a script that forgets a person in every copy: in the warehouse, in Parquet files, in exports and in the text of support tickets. It runs again after a backup."},
    {"id": "terraform", "name": "Terraform", "family": "infra", "find": r"Terraform|OpenTofu", "wide": r"infrastructure[- ]as[- ]code|(?-i:IaC)", "tasks": ["11.T"], "share": 14,
     "say": "I've built a Postgres server with Terraform: the disk, the server, a user and her rights. It ran in Docker on my own computer. I read every plan first, and once that stopped a harmless-looking new name that would have deleted the data."},
    {"id": "spark", "name": "Apache Spark", "family": "bigdata", "find": r"(?:Apache )?(?-i:Spark|SPARK)(?: (?:SQL|Streaming))?|PySpark", "wide": r"big data(?: (?:technologies|tools|frameworks|processing))?|distributed (?:systems?|computing|data processing|processing)|large[- ]scale data(?: processing)?", "tasks": ["11.5", "11.6"], "share": 33,
     "say": "I've written PySpark jobs for ten million events. In the Spark UI, I saw that one worker did nearly everything, found the reason, and repaired it."},
    {"id": "kafka", "name": "Apache Kafka", "family": "stream", "find": r"(?:Apache |Confluent )?Kafka|Confluent", "wide": r"message (?:brokers?|queues?)|event[- ]driven(?: \w+)?|event streaming", "tasks": ["12.4", "12.5"], "share": 17,
     "say": "I've written a consumer that reads bets from Kafka into Postgres. I stopped it in the middle on purpose, and every bet was still there exactly once."},
    {"id": "streaming", "name": "Streaming data", "family": "stream", "find": r"Structured Streaming", "wide": r"stream(?:ing)?(?:[- ](?:data|processing|pipelines?|platforms?|analytics))?|(?:near[- ])?real[- ]time(?: (?:data|processing|pipelines?|analytics))?", "tasks": ["12.5", "12.6"], "share": None,
     "say": "I've counted live bets in windows of five minutes, by the time when they happened. Bets that arrive a bit late still go into the right window."},
    {"id": "api", "name": "APIs", "find": r"(?:REST(?:ful)? ?)?APIs?|webhooks?|REST(?:ful)?(?: services)?", "tasks": ["12.2", "12.3"], "share": None,
     "say": "I've written a client for a partner's API: page after page, only what's new, slower when they ask for it, and with a clear end when they're down."},
    {"id": "events", "name": "App events and JSON", "find": r"JSONB?|semi[- ]structured(?: data)?|event tracking|tracking (?:plans?|data)|(?:product|app|user|behaviou?ral|web) events?(?: data)?|event data|clickstreams?(?: data)?|sessioni[sz]ation|(?:conversion |product )?funnels?|product analytics", "tasks": ["4.F", "2.6"], "share": None,
     "say": "I've turned raw JSON events of an app into sessions and a funnel, with window functions. The new version had other names for the same things. After I had repaired that, the funnel showed a button that didn't work on one system."},
    {"id": "abtests", "name": "A/B tests", "find": r"A ?/ ?B[- ]test\w*|experimentation(?: platforms?)?|(?:controlled|online|product) experiments?|hypothesis test\w*|statistical significance|split test\w*", "tasks": ["4.A"], "share": None,
     "say": "I checked an A/B test that looked like a success. The new page had lost its players with old phones, because it crashed there, and nobody had counted them. With the server's own list, it was worse than the old page. I also wrote the test that shows if a difference is only chance."},
    {"id": "contracts", "name": "Data contracts", "find": r"data contracts?|contracts(?=, (?:tests|lineage|monitoring))|schema (?:evolution|registry|changes|management)", "tasks": ["5.B"], "share": None,
     "say": "After a new sign-up form had changed our country codes, I wrote a data contract: which columns, which values, and who to call before something changes."},
    {"id": "governance", "name": "Data governance and lineage", "family": "govern", "find": r"data governance|governance|(?:data )?lineage|metadata management|data owner(?:s|ship)|data stewardship", "tasks": ["8.L", "5.B", "8.2", "8.F"], "share": 24,
     "say": "For each of my tables, I know which reports read it, and whom to call. When the app's team wanted to change three columns, I tried it on a copy first. One change would have made the revenue wrong without any error, so I wrote a test for it. I haven't seen yet how a big company does this for thousands of tables."},
    {"id": "reports", "name": "Reports and dashboards", "family": "bi", "find": r"dashboards?|data[- ]visuali[sz]ations?|reporting(?! (?:to|line|directly))|semantic layers?", "wide": r"BI(?: tools?)?|business intelligence(?: tools?)?|(?:data )?visuali[sz]ation tools?", "tasks": ["8.3", "8.4"], "share": 34,
     "say": "I've built the table behind a report, with one row for each day and market, and a page for a launch: it says how old the numbers are, and leaves out days that aren't over."},
    {"id": "cost", "name": "Fast and cheap queries", "find": r"(?:query|performance|cost|SQL|pipeline|storage) (?:tuning|optimi[sz]ations?|performance|efficiency)|optimi[sz](?:e|ing) (?:\w+ ){0,3}(?:queries|performance|costs?|pipelines|warehouse|storage)|cost[- ]efficien\w+|clustering|scalab\w+|(?:query|execution|explain) plans?|index(?:es|ing)|partition(?:s|ed|ing)?", "tasks": ["3.E", "3.P", "4.B", "11.4"], "share": 21,
     "say": "I don't guess why a query is slow. I read its plan, change one thing, and measure again. In Postgres, one index took a query from 1,056 pages to 8."},
    {"id": "docs", "name": "Documentation", "find": r"documentation|document(?:ing)?(?= (?:\w+ ){0,3}(?:pipelines?|data|process\w*|solutions?|work|models?))", "tasks": ["9.5"], "share": None,
     "say": "My project has a page that explains where the data comes from, why I built it like that, which checks there are, and what's still missing."},
    {"id": "igaming", "name": "Betting and casino data", "find": r"i-?gaming(?: (?:industry|experience|domain))?|(?-i:GGR|NGR|RTP)|(?:online )?(?:gambling|betting|casinos?)|sports?books?", "tasks": ["1.5", "1.7", "2.4", "4.N"], "share": None,
     "say": "I know the words of this business: stakes, payouts, GGR and NGR, RTP, margin, and why an open bet isn't revenue yet. In one project, I compared what every slot game had paid back with its promise, and found one that paid some wins twice."},
]

# ------------------------------------------------------------------ the course teaches the same idea with another tool
# (family, like, sentence): {name} is the tool. "like" is the skill from TAUGHT that makes the sentence true.

KINDS = {
    "warehouse": ("warehouse", "I haven't worked with {name} yet. I've built a warehouse with DuckDB: loads, small tables for reports, and queries that read less. The SQL is nearly the same. I'd have to learn how {name} stores data, and what it charges for."),
    "database": ("postgres", "I've worked with PostgreSQL so far. Tables, keys, joins and indexes are the same ideas in {name}. For some functions, I'd have to look up the name."),
    "cloud": ("s3", "I haven't managed a real {name} account yet. I've built a data lake on cloud storage that ran on my own computer, with an access policy for each user, and I know what makes a cloud bill high."),
    "storage": ("s3", "I haven't used {name} yet. I've used storage with an S3 interface: buckets, keys, policies, and files that a query can skip. It works the same way, with other names."),
    "schedule": ("airflow", "I haven't used {name} yet. I've built my pipelines in Airflow, with schedules, second tries, alerts, and runs that I can repeat. The ideas are the same, with other words."),
    "etl": ("pipelines", "I haven't used {name} yet. I've written my loads by hand in Python, so I know what a tool like {name} does behind its buttons, and what can go wrong there."),
    "connect": ("api", "I haven't used {name} yet. I've written such a connection myself: pages, limits, second tries, and only what's new. So I know what I'd have to check when {name} does it for me."),
    "bi": ("reports", "I haven't built reports in {name} yet. I've built the tables behind a report, and I know the typical mistakes: averages of averages, half days, and two time zones."),
    "stream": ("kafka", "I haven't used {name} yet. I've worked with Kafka: topics, partitions, consumer groups, and a consumer that survives a crash. It solves the same problem, so I'd look for the differences first."),
    "bigdata": ("spark", "I've written Spark jobs, read their stages in the Spark UI, and repaired one where a single worker did everything. {name} would be new for me, and the way of thinking wouldn't."),
    "table": ("lake", "I haven't used {name} yet. I've built a lake with Parquet files and partitions, and I know what's hard there: changing one line. That's what {name} is for."),
    "lakesql": ("lake", "I haven't used {name} yet. I've asked questions directly to Parquet files with DuckDB. {name} does the same for a whole company, and the rules for a cheap query are the same: few columns, few folders."),
    "ship": ("cicd", "I haven't used {name} yet. I've used GitHub Actions: tests for every pull request, and a new version with every merge. In {name}, the file looks different, and the steps are the same."),
    "watch": ("monitoring", "I haven't used {name} yet. I've built the checks and alerts myself: is the data fresh, is it complete, did the last try fail? {name} would show them all in one place."),
    "checks": ("quality", "I haven't used {name} yet. I've written data tests in dbt and in SQL. In {name}, I'd write the same rules in another form: the hard part is to know which ones you need."),
    "transform": ("dbt", "I haven't used {name} yet. I've used dbt, with layers, references and tests. {name} follows the same idea."),
    "model": ("modeling", "I haven't worked with {name} yet. I've built star schemas. {name} is another way to cut the same data, and I know the questions that come first: what's one row, and what happens when something changes?"),
    "govern": ("governance", "I haven't used {name} yet. In dbt, I've written down who reads my tables and who owns the reports, and I've tried changes on a copy first. {name} does this for a whole company, with a search."),
    "box": ("docker", "I use Docker and Compose. I haven't worked with {name} myself. I know what it's for: it runs containers on many computers, and starts them again when one of them stops."),
    "frames": ("pandas", "I haven't worked with {name} yet. I know pandas: tables in the memory, joins and groups, and the places where it guesses wrong. I'd have to learn the details of {name}."),
    "infra": ("terraform", "I haven't used {name} yet. I've used Terraform: servers and rights stand in files, and I read the plan before anything changes. The habit is the same."),
    "sheet": ("sql", "I can do in SQL what people do in {name}: filter, join, group and compare. And I know why numbers in a sheet and in a database are sometimes different."),
}

# (id, name, kind, regular expression, share)
_NEAR = [
    ("snowflake", "Snowflake", "warehouse", r"(?-i:Snowflake|SNOWFLAKE|snowflake(?! schema))(?! schema)|Snowpark|Snowpipe", 31),
    ("bigquery", "BigQuery", "warehouse", r"(?:Google )?Big ?Query", 14),
    ("redshift", "Amazon Redshift", "warehouse", r"(?:AWS |Amazon )?Redshift", 12),
    ("clickhouse", "ClickHouse", "warehouse", r"Click ?House", None),
    ("synapse", "Azure Synapse", "warehouse", r"(?:Azure )?Synapse(?: Analytics)?", None),
    ("fabric", "Microsoft Fabric", "warehouse", r"(?:Microsoft|MS|Azure) Fabric|(?-i:Fabric)", None),
    ("teradata", "Teradata", "warehouse", r"Teradata|Vertica|Greenplum|Exasol", None),
    ("databricks", "Databricks", "bigdata", r"(?:Azure )?Databricks|Unity Catalog|Delta Live Tables", 29),
    ("glue", "AWS Glue or EMR", "bigdata", r"(?:AWS |Amazon )?(?-i:Glue|EMR)|Dataproc", None),
    ("hadoop", "Hadoop and Hive", "bigdata", r"Hadoop|(?-i:Hive)|HDFS|MapReduce|(?-i:Impala)", None),
    ("flink", "Apache Flink", "stream", r"(?:Apache )?Flink|ksqlDB|Kafka Streams", None),
    ("beam", "Apache Beam", "bigdata", r"(?:Apache |Google )?(?:Cloud )?Dataflow|Apache Beam", None),
    ("kinesis", "Amazon Kinesis", "stream", r"(?:AWS |Amazon )?Kinesis|(?-i:MSK)|(?:AWS |Amazon )?(?-i:SQS|SNS)", None),
    ("pubsub", "Pub/Sub or Event Hubs", "stream", r"(?:Google |Cloud )*Pub ?/ ?Sub|(?:Azure )?Event ?Hubs?", None),
    ("rabbitmq", "RabbitMQ", "stream", r"RabbitMQ|(?:Apache )?(?-i:Pulsar)|Redpanda|(?-i:NATS)", None),
    ("mysql", "MySQL", "database", r"MySQL|MariaDB", None),
    ("mssql", "SQL Server", "database", r"(?:Microsoft |MS[- ]?)?SQL[- ]Server|MS ?SQL(?: Server)?|T-SQL|Azure SQL(?: Database)?", None),
    ("oracle", "Oracle", "database", r"(?-i:Oracle)(?: (?:DB|Database))?|PL ?/ ?SQL", None),
    ("aws", "AWS", "cloud", r"AWS|Amazon Web Services", 44),
    ("azure", "Azure", "cloud", r"(?:Microsoft |MS )?Azure", 33),
    ("gcp", "Google Cloud", "cloud", r"GCP|Google Cloud(?: Platform)?", 25),
    ("adls", "Azure storage", "storage", r"ADLS(?: Gen ?2)?|Azure (?:Blob(?: Storage)?|Data Lake(?: Storage)?)|(?-i:GCS)|Google Cloud Storage", None),
    ("prefect", "Prefect", "schedule", r"(?-i:Prefect)", None),
    ("dagster", "Dagster", "schedule", r"Dagster", None),
    ("luigi", "Luigi", "schedule", r"(?-i:Luigi|Argo(?: Workflows)?|Mage)|Oozie|Control-M|(?:AWS )?Step Functions", None),
    ("adf", "Azure Data Factory", "etl", r"(?:Azure )?Data ?Factory|(?-i:ADF)", None),
    ("ssis", "SSIS", "etl", r"SSIS|SQL Server Integration Services", None),
    ("etltools", "Informatica or Talend", "etl", r"Informatica|Talend|(?:Apache )?NiFi|Matillion|Pentaho|DataStage|Alteryx", None),
    ("fivetran", "Fivetran or Airbyte", "connect", r"Fivetran|Airbyte|(?-i:Stitch)|Meltano|Hevo(?: Data)?|Debezium", None),
    ("powerbi", "Power BI", "bi", r"Power ?BI|DAX", 14),
    ("tableau", "Tableau", "bi", r"Tableau", 11),
    ("looker", "Looker", "bi", r"(?-i:Looker)(?: Studio)?|LookML|Google Data Studio", 9),
    ("bitools", "Metabase or Superset", "bi", r"Metabase|(?:Apache )?Superset|Redash|Qlik(?:View| ?Sense)?|QuickSight|(?-i:Sisense|ThoughtSpot)", None),
    ("delta", "Delta Lake or Iceberg", "table", r"Delta(?: ?Lake| tables?)|(?:Apache )?(?-i:Iceberg)|(?:Apache )?(?-i:Hudi)", 7),
    ("athena", "Athena or Trino", "lakesql", r"(?:AWS |Amazon )?(?-i:Athena)|Trino|(?-i:Presto)(?:DB)?|Starburst|Dremio", None),
    ("ci", "Jenkins or GitLab CI", "ship", r"Jenkins|GitLab[- ]CI(?: ?/ ?CD)?|Azure DevOps|CircleCI|TeamCity|(?-i:Travis)|Argo ?CD|Bitbucket Pipelines", None),
    ("grafana", "Grafana or Datadog", "watch", r"Grafana|Prometheus|Datadog|CloudWatch|Splunk|Kibana|(?-i:ELK)(?: stack)?|New Relic|PagerDuty", None),
    ("dqtools", "Great Expectations", "checks", r"Great[- ]Expectations|(?-i:Soda)(?: Core)?|Monte ?Carlo|Deequ|(?-i:Elementary)", None),
    ("sqlmesh", "SQLMesh or Dataform", "transform", r"SQLMesh|Dataform", None),
    ("vault", "Data Vault", "model", r"Data[- ]Vault(?: 2\.0)?|(?-i:Inmon)", None),
    ("catalog", "DataHub or Collibra", "govern", r"data catalogu?e?s?|master data(?: management)?|Collibra|DataHub|OpenMetadata|(?-i:Purview|Atlan|Alation)", None),
    ("kubernetes", "Kubernetes", "box", r"Kubernetes|K8s|(?-i:Helm|EKS|AKS|GKE)|OpenShift", 13),
    ("pulumi", "Pulumi or CloudFormation", "infra", r"Pulumi|CloudFormation|Ansible|(?-i:Bicep)", None),
    ("polars", "Polars, NumPy or Jupyter", "frames", r"NumPy|(?-i:Polars|Dask)|Jupyter(?: notebooks?)?", None),
    ("excel", "Excel", "sheet", r"(?-i:Excel)(?! (?:at|in)\b)|Google Sheets|spreadsheets?", None),
]
NEAR = [{"id": i, "name": n, "family": k, "find": f, "share": s, "like": KINDS[k][0], "say": KINDS[k][1].format(name=n)} for i, n, k, f, s in _NEAR]
NEAR += [{"id": "cloud", "name": "Cloud platforms", "family": "cloud", "wide": r"(?:public )?cloud(?:[- ](?:platforms?|services?|environments?|infrastructure|native|based|providers?|technologies|solutions|data platforms?|computing))?(?! (?:data[- ]?)?warehous)", "share": None, "like": "s3",
          "say": "I've built a data lake on cloud storage that ran on my own computer, with an access policy for each user, and I know what makes a cloud bill high. I haven't managed a real account yet."}]

# ------------------------------------------------------------------ neither: the honest answer is "not yet"

NEW = [
    {"id": "scala", "name": "Scala", "family": "language", "find": r"Scala", "share": 12,
     "what": "A programming language, and the one that Spark is written in. Today, most Spark jobs are written in Python.",
     "start": "If the ad says \"Python or Scala\", you don't need it. If it's a must, the team probably has a lot of old Spark code."},
    {"id": "java", "name": "Java", "family": "language", "find": r"Java(?!Script)|Kotlin", "share": 12,
     "what": "A programming language for big systems. Kafka and Flink are written in it, so teams with a lot of streaming often use it.",
     "start": "Look at what else the ad asks for. With Java as a must, it's often more software development than data."},
    {"id": "go", "name": "Go, Rust or C#", "family": "language", "find": r"Golang|(?-i:Go)(?=[,/)]| or | and (?:Python|Java|Scala))|(?-i:Rust)|C#|\.NET|C\+\+", "share": None,
     "what": "Programming languages for services. In a data team, somebody uses them for the programs that send or receive the data.",
     "start": "As a nice-to-have, you can leave it out. Python is what you'd use every day."},
    {"id": "r", "name": "R", "family": "language", "find": r"(?-i:R)(?=[,/)]|\s*$| or Python| and Python| programming)", "share": None,
     "what": "A language for statistics. Data scientists use it, and data engineers mostly don't.",
     "start": "If it's a must, read the ad again: maybe they want an analyst."},
    {"id": "nosql", "name": "NoSQL databases", "find": r"No-?SQL(?: databases?)?|MongoDB|Cassandra|DynamoDB|Redis|Elastic ?search|OpenSearch|HBase|Cosmos ?DB|Neo4j", "share": None,
     "what": "Databases without fixed tables: documents (MongoDB), keys and values (Redis), or a search index (Elasticsearch). Apps use them, and you'd load data from there.",
     "start": "Start a MongoDB with Docker, and put some of the partner's JSON lines from Level 2 into it."},
    {"id": "lambda", "name": "Serverless functions", "find": r"(?:AWS )?(?-i:Lambda)(?: functions?)?|serverless|Cloud Functions|Azure Functions", "share": None,
     "what": "Small programs that nobody starts: a new file arrives, and the function runs. You pay only for the seconds when it works.",
     "start": "Read how AWS Lambda starts when a file arrives in S3. That's the example that they'll ask about."},
    {"id": "ml", "name": "Machine learning", "find": r"machine[- ]learning|(?-i:ML)|MLOps|MLflow|feature stores?|data science", "share": 19,
     "what": "In most ads for data engineers, it means that you bring clean data to the people who build the models. You don't build them yourself.",
     "start": "Ask what they mean. \"Who builds the models, and what do they get from the data team?\" is a good question."},
    {"id": "ai", "name": "AI and language models", "find": r"LLMs?|large language models?|gen(?:erative)?[- ]?AI|(?-i:RAG)|vector (?:databases?|stores?|search)|AI (?:agents?|tools?|workflows?|assistants?)|LangChain", "share": 9,
     "what": "Either you use AI while you write code, or you bring a company's texts to a language model.",
     "start": "Be ready for one question: \"How do you use AI at work, and how do you check what it writes?\""},
    {"id": "stats", "name": "Statistics", "find": r"statistics|statistical (?:analysis|methods?|models?)", "share": 7,
     "what": "Averages, spread, and if a difference is real or only chance.",
     "start": "The A/B test in task 4.A, the seven-day average in 4.3 and the warning limits in 7.3 are a beginning."},
]

# ------------------------------------------------------------------ about you: only your own stories can show it
# stories: one of them, ready for an interview, is enough. The names are the ids in experience.py.

ABOUT = [
    {"id": "talking", "name": "Work with other people", "find": r"communicat\w+|stakeholders?|cross[- ]functional\w*|collaborat\w+|non[- ]technical|team ?player|teamwork|business (?:teams?|users?|requirements?)", "stories": ["conflict", "found"],
     "text": "They want to hear about one real conversation: who wanted what, and what you agreed on."},
    {"id": "solving", "name": "Solve problems", "find": r"problem[- ]solv\w+|troubleshoot\w*|analytical (?:skills|mind\w*|thinking)|attention to detail|detail[- ]oriented|debugging", "stories": ["found"],
     "text": "Tell them how you found something that nobody else had seen."},
    {"id": "owning", "name": "Take care of something alone", "find": r"ownership|self[- ]?(?:starter|driven|motivated|organi[sz]ed)|proactiv\w+|independent(?:ly)?|autonom\w+|initiative|responsible person", "stories": ["better"],
     "text": "Tell them about something that you made better without anybody asking you."},
    {"id": "learning", "name": "Learn quickly", "find": r"(?:eager|willing\w*|desire|ability|passion\w*|motivat\w+) (?:to|for) (?:learn\w*|grow\w*)|fast learner|learn(?:ing)? (?:quickly|new)|curio\w+|growth mindset", "stories": ["learned"],
     "text": "You're learning a new job in your free time, with real tools. That's the story."},
    {"id": "busy", "name": "Stay calm when there's a lot to do", "find": r"under pressure|deadlines?|prioriti[sz]\w+|multi-?task\w*|multiple (?:projects|priorities)", "stories": ["busy"],
     "text": "They want to hear how you decided what comes first, and what you left out."},
    {"id": "agile", "name": "Scrum or Kanban", "find": r"agile(?: \w+)?|(?-i:Scrum|SCRUM)|Kanban|Jira|sprints?", "stories": [],
     "text": "Work in blocks of two weeks, with a short meeting every day. If your team works like that today, say so in one sentence."},
]

# ------------------------------------------------------------------ between the lines
# (expression, what it can mean, what to ask)

BETWEEN = [
    (r"fast[- ]paced|dynamic (?:environment|team|company)", "Plans change often here.", "How often did your plans change in the last three months?"),
    (r"(?:many|multiple|different|several) hats", "One person does more than one job. You learn a lot, and nothing is ever finished.", "What would I do besides data engineering?"),
    (r"under pressure|tight deadlines|stress[- ]?resist\w+", "There are hard weeks, and they know it.", "When was the last hard week, and what was the reason?"),
    (r"(?:like a|we(?:'re| are) a|feels? like) (?:big |small |close )?family", "Nice people, and maybe long evenings.", "When do people in the team usually stop working?"),
    (r"rock ?stars?|ninjas?|gurus?|wizards?|unicorns?", "They expect a lot from one person.", "Who else is in the team, and who does what?"),
    (r"from (?:scratch|the ground up)|greenfield|first data (?:engineer|hire)", "There isn't much yet. You'd decide a lot, and nobody could show you how it's done.", "Who can I ask when I'm stuck?"),
    (r"legacy|migrat(?:e|ion|ing)|moderni[sz]\w+", "There's an old system, and for some time, both will run.", "How far is the move, and who still knows the old system?"),
    (r"competitive (?:salary|compensation|pay|package|remuneration)|top[- ]salary|salary (?:is )?(?:negotiable|depend\w+|based on)", "That's not a number.", "What's the range for this role?"),
    (r"on[- ]call|24/7|(?:night|weekend) shifts?", "Something can break at night, and then your phone rings.", "How often did it ring last month, and is it paid?"),
    (r"(?:minimal|little|without) supervision|hit the ground running", "Nobody will show you each step.", "What do the first four weeks look like?"),
    (r"unlimited (?:paid )?(?:vacation|holidays?|PTO|time off|leave)", "Nobody counts the days. In some teams, people take fewer because of that.", "How many days did the people in the team take last year?"),
    (r"B2B|(?:independent )?contractors?", "You'd send them a bill every month. Holidays and sick days are paid only if the contract says so.", "Are holidays and sick days paid?"),
]

# Good questions for every talk. The first one that isn't answered by the ad comes first.
ALWAYS = ["What would I work on in the first three months?", "Who notices first when a number is wrong, and what happens then?", "How does a change get from my computer to production?"]

# ------------------------------------------------------------------ an example, to see how it works

EXAMPLE = """Data Engineer at Kickaway
Lisbon, or remote within the European Union

About us
Kickaway puts 5,000 electric scooters on the streets of four cities. Every scooter sends us its place and its battery, all day long.

What you'll do
Build and look after our data pipelines, from the scooters and the app to the reports.
Make sure that the numbers are right: data quality checks, monitoring and alerts.
Work with stakeholders in the city teams, and explain numbers to non-technical colleagues.

What you bring
2+ years of experience with data, for example as an analyst, a tester or an engineer
Very good SQL, and solid Python
Experience with an orchestration tool (Airflow, Dagster or similar)
You've worked with a cloud data warehouse such as Snowflake or BigQuery
Git, and an idea of what CI/CD is
Good English (B2 or better)

Nice to have
dbt
Kafka, or other streaming tools
Terraform
A driving licence is not required

What we offer
Hybrid work: 2 days a week in the office, or fully remote inside the EU
A competitive salary, and 25 days of holiday
A dynamic environment where you can wear many hats
"""

SKILLS = TAUGHT + NEAR + NEW
SKILL = {x["id"]: x for x in SKILLS}
PERSON = {x["id"]: x for x in ABOUT}

# What people in other data jobs often use already: testers, analysts, people in support. The page asks for these first.
COMMON = ("sql", "excel", "quality", "reports", "tests", "python", "git", "api", "postgres", "docs", "powerbi", "tableau", "mssql", "oracle", "linux", "docker")
