"""SQL errors in plain words: the right place, the right reason, and never a wrong promise.

The messages of DuckDB are real. The messages of PostgreSQL stand in MESSAGES, and RealPostgresTest compares them with a real one
(set DATASHIFT_DOCKER=1)."""
import json
import os
import random
import unittest
from types import SimpleNamespace
from unittest import mock

from tests import helpers
from datashift import game, live, sqlerrors, watchsql
from datashift.checks import base, level8, livecode, sqlgrade
from datashift.checks.livecode import NoAnswer
from datashift.content.sample import SAMPLE
from datashift.paths import ROOT

TABLES = {t: [c.split()[0] for c in columns if c.split()[0].islower()] for t, columns in SAMPLE["tables"].items()}

# A wrong query, the place that the page marks, and a part of both sentences.
QUERIES = [
    # typing mistakes
    ("SELCT * FROM players", "SELCT", "no word `SELCT`", "Write `SELECT`"),
    ("SELECT * FORM players", "FORM", "no word `FORM`", "Write `FROM`"),
    ("SELECT username, FORM players", "FORM", "no word `FORM`", "Write `FROM`"),
    ("SELECT * FROM players WEHRE country = 'Malta'", "WEHRE", "no word `WEHRE`", "Write `WHERE`"),
    ("SELECT * FROM bets GROUPBY status", "GROUPBY", "no word `GROUPBY`", "Write `GROUP BY`"),
    ("SELECT count(*) FILTRE (WHERE stake > 5) FROM bets", "FILTRE", "no word `FILTRE`", "Write `FILTER`"),
    # quotes
    ("SELECT * FROM players WHERE country = \"Malta\"", '"Malta"', "Double quotes are for the names of columns", "`'Malta'`"),
    ("SELECT * FROM players WHERE country = 'Malta", "'Malta", "no quote at its end", "second `'`"),
    ("SELECT * FROM players WHERE country = ‘Malta’", "‘Malta’", "doesn't know the quotes", "`'Malta'`"),
    ("SELECT * FROM players WHERE username = 'O'Neil'", "'O'Neil", "ends the text too early", "`'O''Neil…`"),
    ("SELECT * FROM bets WHERE status = won", "won", "no column `won`", "`'won'`"),
    ("SELECT * FROM bets WHERE status LIKE won%", "won%", "is a text", "`LIKE 'won%'`"),
    ("SELECT date_trunc(month, placed_at) FROM bets", "month", "needs a text", "`'month'`"),
    ("SELECT * FROM bets WHERE placed_at::date = 2026-12-01", "2026-12-01", "2026 minus 12 minus 1", "`'2026-12-01'`"),
    # names
    ("SELECT usernme FROM players", "usernme", "no column `usernme`", "`username`?"),
    ("SELECT p.usernme FROM players p", "p.usernme", "`usernme` in `players`", "`p.username`?"),
    ("SELECT p.stake FROM players p JOIN bets b ON b.player_id = p.player_id", "p.stake", "`p` is the table `players`", "write `b.stake`"),
    ("SELECT stake FROM players", "stake", "column of `bets`", "`JOIN`"),
    ("SELECT xyz FROM games", "xyz", "no column `xyz`", "`games` has `game_id`"),
    ("SELECT player_id FROM players p JOIN bets b ON b.player_id = p.player_id", "player_id", "More than one", "`p.player_id` or `b.player_id`"),
    ("SELECT g.name FROM players p", "g.name", "no `g` in the `FROM`", "`JOIN`"),
    ("SELECT players.username FROM players p", "players.username", "a short name: `p`", "Write `p.username`"),
    ("SELECT * FROM player", "player", "no table `player`", "`players`?"),
    ("SELECT username", "username", "has no `FROM`", "`FROM players`"),
    ("SELECT *", None, "has no `FROM`", "Write `FROM`"),
    ("WITH a AS (SELECT player_id FROM bets) SELECT a.stake FROM a", "a.stake", "doesn't have a column `stake`", "to the `SELECT` of `a`"),
    ("WITH a AS (SELECT * FROM a) SELECT * FROM a", "a", "reads from itself", "`WITH RECURSIVE a AS (…)`"),
    ("WITH a AS (SELECT * FROM b), b AS (SELECT 1 AS x) SELECT * FROM a", "b", "not ready here yet", "stand before it"),
    # GROUP BY, HAVING, and windows
    ("SELECT country, username, count(*) FROM players GROUP BY country", "username", "`GROUP BY country` makes one row", "`max(username)`"),
    ("SELECT country, count(*) FROM players", "country", "`count(*)` makes one row out of all the rows", "add `GROUP BY country`"),
    ("SELECT country FROM players WHERE count(*) > 2 GROUP BY country", "count(*)", "`WHERE` looks at single rows", "`HAVING`"),
    ("SELECT status, sum(stake) AS total\nFROM bets\nWHERE total > 9\nGROUP BY status", "total", "`total` is made from many rows", "`sum(stake)`"),
    ("SELECT status, count(*) AS n FROM bets GROUP BY status, n", "n", "`n` is made from a whole pile", "Delete it"),
    ("SELECT bet_id FROM bets HAVING stake > 5", "stake", "no `GROUP BY` here", "instead of `HAVING`"),
    ("SELECT status FROM bets GROUP BY status HAVING stake > 5", "stake", "belongs to a single row", "before `GROUP BY`"),
    ("SELECT bet_id FROM bets b JOIN players p ON count(*) = 1", "count(*)", "don't work in `ON`", "`WITH`"),
    ("SELECT player_id FROM bets WHERE rank() OVER (ORDER BY stake) = 1", "rank() OVER (ORDER BY stake)", "run after `WHERE`", "`WITH` block"),
    ("SELECT bet_id, rank() OVER (ORDER BY stake) AS r FROM bets WHERE r = 1", "r", "`r` comes from a function with `OVER`", "filter `r`"),
    ("SELECT sum(count(*)) FROM bets", "count(*)", "inside of another one", "`WITH` block"),
    ("SELECT country, count(*) FROM players GROUP BY 5", "5", "counted from 1", "Count the columns"),
    # clauses, words and signs
    ("SELECT country FROM players GROUP BY country WHERE country = 'Malta'", "WHERE", "before `GROUP BY`", "The order is always the same"),
    ("SELECT * FROM bets LIMIT 5 ORDER BY stake", "ORDER", "before `LIMIT`", "The order is always the same"),
    ("SELECT status, count(*) FROM bets GROUP status", "GROUP status", "`BY` is missing", "`GROUP BY status`"),
    ("SELECT * FROM bets BY status", "BY", "a word is missing", "`GROUP BY`"),
    ("SELECT * players", "players", "no `FROM`", "`FROM players`"),
    ("SELECT * FROM bets status = 'won'", "status", "`WHERE` is missing", "conditions"),
    ("SELECT * FROM bets b JOIN players p p.player_id = b.player_id", "p.player_id", "`ON` is missing", "belong together"),
    ("SELECT * FROM bets b players p ON p.player_id = b.player_id", "players", "`JOIN` is missing", "`ON`"),
    ("SELECT * FROM players p JOIN bets b WHERE b.stake > 5", "JOIN bets b", "no `ON`", "`JOIN bets b ON … = …`"),
    ("SELECT *\nFROM players p\nJOIN bets b\nJOIN games g ON g.game_id = b.game_id\nWHERE p.country = 'Malta'", "JOIN bets b", "no `ON`", "`JOIN bets b ON … = …`"),
    ("SELECT * FROM bets JOIN JOIN players p ON true", "JOIN JOIN", "twice", "Delete one"),
    ("SELECT * FROM bets WHERE stake > 5 WHERE status = 'won'", "WHERE", "second `WHERE`", "`AND`"),
    ("SELECT * FROM bets WHERE stake > 5 AND", "AND", "stops after `AND`", "delete `AND`"),
    ("SELECT * FROM bets WHERE stake > 5 AND GROUP BY status", "AND GROUP", "After `AND`", "Delete `AND`"),
    ("SELECT * FROM bets WHERE status = 'won' stake > 5", "stake", "`AND` or `OR`", "`AND` before `stake`"),
    ("SELECT * FROM bets b JOIN players p ON p.player_id = b.player_id WHERE b.stake > p.player_id p.country = 'Malta'", "p", "Here, `p.country` comes directly after", "or `OR` if one is enough"),
    ("SELECT * FROM bets b JOIN players p ON true WHERE b.stake <> p.player_id b.status IS DISTINCT FROM 'won'", "b", "Here, `b.status` comes directly after", "`AND` before `b.status`"),
    ("SELECT CASE WHEN stake > 5 THEN 'big' AS size FROM bets", "CASE", "has no `END`", "`END` before `AS`"),
    ("SELECT * FROM bets b JOIN players p ON true WHERE b.stake IS DISTINCT p.player_id", "IS DISTINCT p", "the word `FROM` is missing", "`IS DISTINCT FROM p.player_id`"),
    ("SELECT player_id, status, count(*) FROM bets GROUP BY player_id, status AND stake > 5", "AND", "stands behind `GROUP BY`", "belongs in `WHERE`"),
    ("SELECT player_id FROM players EXEPT SELECT player_id FROM bets", "EXEPT", "SQL has no word `EXEPT`", "Write `EXCEPT`"),
    ("SELECT player_id FROM players EXCEPT * FROM bets", "EXCEPT *", "a whole query, and it has its own `SELECT`", "`SELECT *`"),
    ("SELECT player_id FROM players UNION ALL player_id FROM bets", "ALL player_id", "a whole query", "`SELECT player_id`"),
    ("SELECT * FROM players EXCEPT players", "EXCEPT players", "a whole query", "`SELECT * FROM players`"),
    ("SELECT player_id FROM players ORDER BY player_id UNION SELECT player_id FROM bets", "ORDER BY player_id UNION", "`ORDER BY` can't stand before `UNION`", "at the very end"),
    ("SELECT player_id FROM players LIMIT 3 UNION ALL SELECT player_id FROM bets", "LIMIT 3 UNION", "`LIMIT` can't stand before `UNION`", "at the very end"),
    ("SELECT * FROM bets WHERE stake > 5, status = 'won'", ",", "aren't a list with commas", "`AND`"),
    ("SELECT * FROM bets WHERE status 'won'", "status 'won'", "the sign is missing", "`status = 'won'`"),
    ("SELECT * FROM bets WHERE coalesce(status 'won') = 'won'", "status 'won'", "a comma is missing", "always a comma"),
    ("SELECT * FROM bets WHERE stake 5", "stake 5", "the sign is missing", "`stake = 5`"),
    ("SELECT * FROM bets WHERE stake => 5", "=>", "no sign `=>`", "`>=`"),
    ("SELECT * FROM bets WHERE stake =< 5", "=<", "no sign `=<`", "`<=`"),
    ("SELECT * FROM bets WHERE stake > 5 && status = 'won'", "&&", "no sign `&&`", "`AND`"),
    ("SELECT * FROM bets b WHERE 1 < b.stake < 5", "1 < b.stake < 5", "only compare two values", "`1 < b.stake AND b.stake < 5`"),
    ("SELECT * FROM bets WHERE stake BETWEEN 5", "BETWEEN 5", "two values", "`BETWEEN 5 AND …`"),
    ("SELECT * FROM bets WHERE stake IN 5, 6", "IN 5", "in brackets", "`IN (5, 10)`"),
    ("SELECT * FROM bets WHERE stake IN 5", "IN 5", "in brackets", "`IN (5, 10)`"),
    ("SELECT CASE WHEN stake > 5 THEN 'big' ELSE 'small' FROM bets", "CASE", "no `END`", "`END AS size`"),
    ("SELECT CASE stake > 5 THEN 'a' END FROM bets", "CASE", "`WHEN` is missing", "`CASE WHEN stake > 5 THEN …`"),
    ("SELECT sum(stake) OVER ORDER BY bet_id FROM bets", "OVER ORDER", "must be brackets", "`OVER (PARTITION BY … ORDER BY …)`"),
    ("SELECT rank() (ORDER BY stake) FROM bets", "(ORDER", "`OVER` is missing", "`OVER (PARTITION BY … ORDER BY …)`"),
    ("SELECT * FROM bets WHERE stake = SELECT max(stake) FROM bets", "= SELECT", "stands in brackets", "`= (SELECT …)`"),
    ("SELECT * FROM players; WHERE country = 'Malta'", ";", "ends the query", "Delete that `;`"),
    ("SELECT * FROM bets # all", "#", "doesn't start a comment", "`-- like this`"),
    # commas, dots and brackets
    ("SELECT p.username p.country FROM players p", "p.country", "a comma is missing", "always a comma"),
    ("SELECT country count(*) FROM players GROUP BY country", "count(*)", "a comma is missing", "always a comma"),
    ("SELECT status, count(*), AS n FROM bets GROUP BY status", ",", "too many", "Delete it"),
    ("SELECT count(*) AS FROM bets", "AS FROM", "the new name is missing", "before `FROM`"),
    ("SELECT .status FROM bets", ".status", "the name of the table is missing", "`p.status`"),
    ("SELECT (stake + 1 FROM bets", "(", "nothing closes it", "before `FROM`"),
    ("SELECT * FROM bets WHERE stake IN (5, 10", "(", "nothing closes it", "at the end"),
    ("SELECT * FROM bets WHERE status IN ('won', 'lost' AND stake > 5", "(", "nothing closes it", "before `AND`"),
    ("SELECT stake + 1) FROM bets", ")", "too many", "Delete it"),
    ("SELECT * FROM bets b JOIN) players p ON b.player_id = p.player_id", ")", "too many", "Delete it"),       # nothing between the words: this was a crash
    ("WITH a AS (SELECT 1 AS x) b AS (SELECT 2 AS y) SELECT * FROM a, b", "b", "a comma is missing", "always a comma"),
    ("WITH a AS SELECT 1) SELECT * FROM a", "a AS SELECT", "no `(`", "`a AS (SELECT …)`"),
    ("SELECT FROM bets", "SELECT FROM", "the columns are missing", "`*`"),
    ("SELECT * FROM bets ORDER BY DESC", "ORDER BY DESC", "the column is missing", "before `DESC`"),
    ("SELECT * FROM bets WHERE stake < (SELECT max(stake) bets)", "bets", "has no `FROM`", "Write `FROM bets`"),
    ("SELECT * FROM bets WHERE stake < (SELECT max(stake))", "SELECT max(stake)", "has no `FROM`", "the table"),
    ("WITH a AS (SELECT * FROM bets, b AS (SELECT 1 AS x) SELECT * FROM a, b", "(", "nothing closes it", "before that comma"),
    ("SELECT count(*) FILTER WHERE stake > 5 FROM bets", "FILTER WHERE", "there must be brackets", "`FILTER (WHERE …)`"),
    ("SELECT sum(stake) OVER (ORDER BY placed_at PARTITION BY player_id) FROM bets", "PARTITION", "`PARTITION BY` comes first", "`OVER (PARTITION BY … ORDER BY …)`"),
    # JSON, and time between two rows
    ("SELECT '{\"a\": 1}'::json ->> stak FROM bets", "stak", "a key of the JSON", "`->> 'stak'`"),
    ("SELECT '{\"stake\": 1}'::json ->> \"stk\" AS stk FROM games", '"stk"', "a key of the JSON", "`->> 'stk'`"),
    ("SELECT '{\"a\": 1}'::json >> 'a'", ">>", "has three signs", "`->>`"),
    ("SELECT lag(stake) FROM bets", "lag(stake)", "looks at other rows", "`OVER (ORDER BY …)`"),
    ("SELECT sum(lag(stake) OVER (ORDER BY placed_at)) OVER (ORDER BY placed_at) FROM bets", None, "inside of another one", "`WITH` block"),
    ("SELECT * FROM bets WHERE placed_at - placed_at > 30", "30", "is a length of time, and `30` is only a number", "`INTERVAL '30 minutes'`"),
    ("SELECT status - status FROM bets", None, "can't take one text away from another", "real times"),
    ("SELECT bool_or(status) FROM bets", "bool_or(status)", "`status` isn't a question", "`bool_or(status = …)`"),
    ("SELECT bet_id FROM bets WHERE …", "…", "The `…` is still in your query", "your own part"),
    # functions, types and values
    ("SELECT sum() FROM bets", "sum()", "needs something in its brackets", "a column"),
    ("SELECT * FROM raw.bets", "raw.bets", "no table `raw.bets`", "`bets`"),
    ("SELECT cast(stak AS INT) AS stak FROM bets", "stak", "no column `stak`", "`stake`?"),
    ("SELECT stke + 1 AS total, 5 AS stke FROM bets", "stke", "a new name from the same `SELECT`", "Move it before this column"),
    ("SELECT rond(stake, 2) FROM bets", "rond(stake, 2)", "no function `rond()`", "`round()`?"),
    ("SELECT getdate()", "getdate()", "from another database", "`now()`"),
    ("SELECT sum(status) FROM bets", "sum(status)", "needs numbers", "`x::numeric`"),
    ("SELECT date_trunc('month', status) FROM bets", "date_trunc('month', status)", "needs a date", "`x::timestamp`"),
    ("SELECT count(DISTINCT player_id, status) FROM bets", "count(DISTINCT player_id, status)", "only one column", "`count(DISTINCT (a, b))`"),
    ("SELECT extract(year, placed_at) FROM bets", "extract(year,", "the word `FROM`", "`extract(year FROM …)`"),
    ("SELECT placed_at + 1 FROM bets", "placed_at + 1", "a date with a time", "`placed_at + interval '1 day'`"),
    ("SELECT stake + status FROM bets", "stake + status", "`status` is a text", "`status::numeric`"),
    ("SELECT * FROM bets WHERE placed_at > now() - itnerval '1 day'", "itnerval", "no type `itnerval`", "`interval`?"),
    ("SELECT * FROM bets WHERE placed_at > '2026-13-45'", "'2026-13-45'", "no such month", "First the year"),
    ("SELECT * FROM bets WHERE placed_at > '2026-02-30'", "'2026-02-30'", "doesn't have this day", "First the year"),
    ("SELECT * FROM bets WHERE stake = 'abc'", "'abc'", "needs a number", "no letters"),
    ("SELECT * FROM players WHERE username", "username", "yes or no", "`username = 'anna'`"),
    ("SELECT 1 / 0", "1 / 0", "divided by 0", "`nullif(x, 0)`"),
    # more than one query
    ("SELECT 1 UNION SELECT 1, 2", "UNION", "the same number of columns", "`NULL`"),
    ("SELECT * FROM bets WHERE stake = (SELECT stake FROM bets)", "(SELECT stake FROM bets)", "more than one row", "`IN` instead of `=`"),
    ("SELECT * FROM bets WHERE stake = (SELECT stake, bet_id FROM bets LIMIT 1)", None, "more than one column", "one column"),
    ("SELECT * FROM bets b JOIN players b ON b.player_id = b.player_id", None, "the same name here: `b`", "short name"),
]

# What only PostgreSQL says, or says in other words: the query, the message, the text at its position ("" is the end, None: no position), the mark and both sentences.
MESSAGES = [
    ("SELECT username, country, FROM players", 'syntax error at or near "FROM"', "FROM", ",", "too many", "Delete the comma"),
    ("SELECT stake * 2 AS d FROM bets WHERE d > 20", 'column "d" does not exist', "d > 20", "d", "`WHERE` runs before `SELECT`", "`stake * 2`"),
    ("SELECT country, count(*) AS n FROM players GROUP BY country HAVING n > 2", 'column "n" does not exist', "n > 2", "n", "`HAVING` runs before `SELECT`", "`count(*)`"),
    ("SELECT stake * 2 AS d, d + 1 FROM bets", 'column "d" does not exist', "d + 1", "d", "the same `SELECT`", "`stake * 2`"),
    ("SELECT status, sum(stake) AS total FROM bets WHERE total > 9 GROUP BY status", 'column "total" does not exist', "total > 9", "total", "made from many rows", "`sum(stake)`"),
    ("SELECT bet_id, rank() OVER (ORDER BY stake) AS r FROM bets WHERE r = 1", 'column "r" does not exist', "r = 1", "r", "a function with `OVER`", "filter `r`"),
    ("SELECT * FROM players WHERE country = \"Malta\"", 'column "Malta" does not exist', '"Malta"', '"Malta"', "Double quotes", "`'Malta'`"),
    ("SELECT * FROM players WHERE \"Country\" = 'Malta'", 'column "Country" does not exist', '"Country"', '"Country"', "capital letters matter", "Write `country`"),
    ("SELECT * FROM players WHERE country = Malta", 'column "malta" does not exist', "Malta", "Malta", "no column `Malta`", "`'Malta'`"),
    ("SELECT p.usernme FROM players p", "column p.usernme does not exist", "p.usernme", "p.usernme", "`usernme` in `players`", "`p.username`?"),
    ("SELECT player_id FROM players p JOIN bets b ON b.player_id = p.player_id", 'column reference "player_id" is ambiguous', "player_id FROM", "player_id", "More than one", "`p.player_id` or `b.player_id`"),
    ("SELECT g.name FROM players p", 'missing FROM-clause entry for table "g"', "g.name", "g.name", "no `g`", "`JOIN`"),
    ("SELECT players.username FROM players p", 'invalid reference to FROM-clause entry for table "players"', "players.username", "players.username", "a short name: `p`", "`p.username`"),
    ("SELECT * FROM player", 'relation "player" does not exist', "player", "player", "no table `player`", "`players`?"),
    ("SELECT country, username, count(*) FROM players GROUP BY country", 'column "players.username" must appear in the GROUP BY clause or be used in an aggregate function', "username", "username", "one row out of every pile", "`max(username)`"),
    ("SELECT country FROM players WHERE count(*) > 2 GROUP BY country", "aggregate functions are not allowed in WHERE", "count(*)", "count(*)", "single rows", "`HAVING`"),
    ("SELECT player_id FROM bets WHERE rank() OVER (ORDER BY stake) = 1", "window functions are not allowed in WHERE", "rank()", "rank()", "run after `WHERE`", "`WITH`"),
    ("SELECT * FROM players WHERE username", "argument of WHERE must be type boolean, not type text", "username", "username", "yes or no", "`username = 'anna'`"),
    ("SELECT count(*) FROM bets GROUP BY status AND stake > 5", "argument of AND must be type boolean, not type text", "status", "AND", "stands behind `GROUP BY`", "belongs in `WHERE`"),
    ("SELECT * FROM bets WHERE stake", "argument of WHERE must be type boolean, not type numeric", "stake", "stake", "yes or no", "`stake > 0`"),
    ("SELECT * FROM bets b WHERE b.status > 5", "operator does not exist: text > integer", "> 5", "b.status > 5", "`b.status` is a text", "`b.status::numeric`"),
    ("SELECT * FROM bets b WHERE b.status = 5", "operator does not exist: text = integer", "= 5", "b.status = 5", "`b.status` is a text", "`'5'`"),
    ("SELECT * FROM bets WHERE placed_at::date = 2026-12-01", "operator does not exist: date = integer", "= 2026", "2026-12-01", "2026 minus 12 minus 1", "`'2026-12-01'`"),
    ("SELECT * FROM bets WHERE stake => 5", 'syntax error at or near "=>"', "=>", "=>", "no sign `=>`", "`>=`"),
    ("SELECT * FROM bets WHERE stake =< 5", "operator does not exist: numeric =< integer", "=<", "=<", "no sign `=<`", "`<=`"),
    ("SELECT * FROM bets WHERE status == 'won'", "operator does not exist: text == unknown", "==", "==", "a single `=`", "Delete one"),
    ("SELECT * FROM bets b WHERE 1 < b.stake < 5", 'syntax error at or near "<"', "< 5", "1 < b.stake < 5", "only compare two values", "`1 < b.stake AND b.stake < 5`"),
    ("SELECT * FROM bets WHERE (stake > 5) && (status = 'won')", "operator does not exist: boolean && boolean", "&&", "&&", "no sign `&&`", "`AND`"),
    ("SELECT * FROM bets WHERE stake > 5 && status = 'won'", 'syntax error at or near "="', "= 'won'", "&&", "no sign `&&`", "`AND`"),
    ("SELECT * FROM bets WHERE stake = 'abc'", 'invalid input syntax for type numeric: "abc"', "'abc'", "'abc'", "needs a number", "no letters"),
    ("SELECT * FROM bets WHERE placed_at > '2026-02-30'", 'date/time field value out of range: "2026-02-30"', "'2026-02-30'", "'2026-02-30'", "doesn't have this day", "First the year"),
    ("SELECT round(avg(stake)::double precision, 2) FROM bets", "function round(double precision, integer) does not exist", "round", "round(avg(stake)::double precision, 2)", "only works with exact numbers", "`round((…)::numeric, 2)`"),
    ("SELECT ifnull(stake, 0) FROM bets", "function ifnull(numeric, integer) does not exist", "ifnull", "ifnull(stake, 0)", "from another database", "`coalesce(x, 0)`"),
    ("SELECT * FROM bets WHERE status 'won'", 'type "status" does not exist', "status", "status 'won'", "the sign is missing", "`status = 'won'`"),
    ("SELECT username FROM players UNION SELECT stake FROM bets", "UNION types text and numeric cannot be matched", "stake", "stake", "there's a text, and in the other one a number", "`x::text`"),
    ("SELECT * FROM bets WHERE stake = (SELECT stake FROM bets)", "more than one row returned by a subquery used as an expression", None, "(SELECT stake FROM bets)", "more than one row", "`IN` instead of `=`"),
    ("SELECT * FROM bets b JOIN players b ON true", 'table name "b" specified more than once', None, None, "the same name here: `b`", "short name"),
    ("SELECT country, count(*) FROM players GROUP BY 5", "GROUP BY position 5 is not in select list", "5", "5", "counted from 1", "Count the columns"),
    ("SELECT DISTINCT country FROM players ORDER BY username", "for SELECT DISTINCT, ORDER BY expressions must appear in select list", "username", "username", "After `DISTINCT`", "to the `SELECT`"),
    ("SELECT * FROM bets WHERE stake > 5 AND", "syntax error at end of input", "", "AND", "stops after `AND`", "delete `AND`"),
    ("SELECT * FROM players p JOIN bets b", "syntax error at end of input", "", "JOIN bets b", "no `ON`", "`JOIN bets b ON … = …`"),
    ("SELECT * FROM players WHERE country = 'Malta", "unterminated quoted string at or near \"'Malta\"", "'Malta", "'Malta", "no quote at its end", "second `'`"),
    ("SELECT * FROM order", 'syntax error at or near "order"', "order", "order", "a word of SQL itself", "`\"order\"`"),
    # for PostgreSQL, ` is a sign like +, so it gets lost later, or finds an operator that doesn't exist
    ("SELECT `username` FROM players", 'syntax error at or near "FROM"', "FROM", "`username`", "from MySQL", "without them"),
    ("SELECT * FROM `players`", 'syntax error at or near "`"', "`", "`players`", "from MySQL", "without them"),
    ("SELECT `stake` + 1 FROM bets", "operator does not exist: ` numeric", "`stake", "`stake`", "from MySQL", "without them"),
    ("SELECT count() FROM bets", "count(*) must be used to call a parameterless aggregate function", "count", "count()", "needs something", "`count(*)`"),
    ("SELECT coalesce(b.status 'open') FROM bets b", 'schema "b" does not exist', "b.status", "b.status 'open'", "something is missing", "a comma"),
    ("SELECT rank() OVER PARTITION BY status ORDER BY stake) FROM bets", 'syntax error at or near "status"', "status", "OVER PARTITION BY status", "there must be brackets", "`OVER (PARTITION BY"),
    ("SELECT * FROM players p, JOIN bets b ON true", 'syntax error at or near "bets"', "bets", ",", "too many before `JOIN`", "Delete it"),
    ("SELECT * FROM players p, LEFT JOIN bets b ON true", 'syntax error at or near "JOIN"', "JOIN", ",", "too many before `LEFT`", "Delete it"),
    ("SELECT p.username players p WHERE p.player_id > 5", 'syntax error at or near "p"', "p WHERE", "players", "no `FROM`", "`FROM players`"),
    ("SELECT * FROM bets BY status", 'syntax error at or near "status"', "status", "BY", "a word is missing", "`GROUP BY`"),
    ("SELECT * FROM bets WHERE stake IN (5, 10", "syntax error at end of input", "", "(", "nothing closes it", "at the end"),
    ("SELECT bet_id FROM bets HAVING stake > 5", 'column "bets.bet_id" must appear in the GROUP BY clause or be used in an aggregate function', "bet_id", "HAVING", "no `GROUP BY` here", "instead of `HAVING`"),
    ("SELECT [username] FROM players", 'syntax error at or near "["', "[", "[username]", "from SQL Server", "without them"),
    ("SELECT TOP 5 username FROM players", 'syntax error at or near "5"', "5", "TOP 5", "from SQL Server", "`LIMIT 5`"),
    ("SELECT * FROM bets WHERE stake BETWEEN 5", "syntax error at end of input", "", "BETWEEN 5", "two values", "`BETWEEN 5 AND …`"),
    ("SELECT sum(stake FROM bets", 'syntax error at or near "FROM"', "FROM", "(", "nothing closes it", "before `FROM`"),
    ("WITH a AS (SELECT 1 AS x), SELECT * FROM a", 'syntax error at or near "SELECT"', "SELECT *", ",", "no other block", "Delete the comma"),
    ("WITH a AS (SELECT * FROM b), b AS (SELECT 1 AS x) SELECT * FROM a", 'relation "b" does not exist', "b)", "b", "not ready here yet", "stand before it"),
    ("WITH a AS (SELECT * FROM a) SELECT * FROM a", 'relation "a" does not exist', "a)", "a", "reads from itself", "`WITH RECURSIVE a AS (…)`"),
    ("SELECT username ->> 'a' FROM players", "operator does not exist: text ->> unknown", "->>", "->>", "takes something out of JSON, but there's a text before it", "`username::jsonb ->> …`"),
    ("SELECT '{\"a\": {\"b\": 1}}'::json ->> 'a' ->> 'b'", "operator does not exist: text ->> unknown", "->> 'b'", "->>", "there's a text before it", "Only the last arrow"),
    ("SELECT '{a: 1}'::json", "invalid input syntax for type json", "'{a", "'{a: 1}'", "This text isn't JSON", "double quotes"),
    ("SELECT * FROM bets WHERE placed_at > now() - INTERVAL 30 MINUTE", 'syntax error at or near "30"', "30", "INTERVAL 30 MINUTE", "as a text, with quotes", "`INTERVAL '30 minutes'`"),
    ("CREATE TABLE x AS SELECT 1", "cannot execute CREATE TABLE AS in a read-only transaction", None, "CREATE", "only reads", "DBeaver"),
    ("SELECT stake / (stake - stake) FROM bets", "division by zero", None, "stake / (stake - stake)", "divided by 0", "`nullif(x, 0)`"),
]

# Statements that change something. The game never runs them, but the player does: in DBeaver, or in a script of their own.
# The statement, PostgreSQL's message, the text at its position, and then the same as above. DuckDB says it in other words.
WRITES = [
    ("CREATE TABLE bets (a INT)", 'relation "bets" already exists', None, "bets", "already a table with the name `bets`", "`DROP TABLE bets;`"),
    ("CREATE VIEW big_bets AS SELECT 1 AS a", 'relation "big_bets" already exists', None, "big_bets", "already a view", "`CREATE OR REPLACE VIEW big_bets AS …`"),
    ("CREATE TABLE raw.x (a INT)", 'schema "raw" does not exist', "raw", "raw", "The schema `raw` isn't there yet", "`CREATE SCHEMA IF NOT EXISTS raw;`"),
    ("CREATE TABLE x (a INT, a INT)", 'column "a" specified more than once', None, "a", "`a` stands twice", "another name"),
    ("CREATE TABLE x (a txt)", 'type "txt" does not exist', "txt", "txt", "no type `txt`", "`text`?"),
    ("ALTER TABLE players ADD COLUMN country TEXT", 'column "country" of relation "players" already exists', None, "country", "already has a column `country`", "it worked the first time"),
    ("INSERT INTO players (player_id, countr) VALUES (1, 'MT')", 'column "countr" of relation "players" does not exist', "countr", "countr", "`players` has no column `countr`", "`country`?"),
    ("INSERT INTO players (player_id, player_id) VALUES (1, 2)", 'column "player_id" specified more than once', "player_id)", "player_id", "`player_id` stands twice", "Delete one of them"),
    ("INSERT INTO players (player_id) VALUES (1, 2)", "INSERT has more expressions than target columns", "2)", None, "Every column needs exactly one value", "`INSERT INTO … (a, b) VALUES (1, 2)`"),
    ("INSERT INTO players (player_id, username) VALUES (1)", "INSERT has more target columns than expressions", "username", None, "Every column needs exactly one value", "Write down which columns you fill"),
    ("UPDATE players SET countr = 'MT'", 'column "countr" of relation "players" does not exist', "countr", "countr", "has no column `countr`", "`country`?"),
    ("DELETE FROM player", 'relation "player" does not exist', "player", "player", "no table `player`", "`players`?"),
    ("DROP TABLE playrs", 'table "playrs" does not exist', None, "playrs", "no table `playrs`", "`players`?"),
    ("DROP VIEW big_bts", 'view "big_bts" does not exist', None, "big_bts", "`big_bts`", "`big_bets`?"),
]


# What a table refuses: (query, message, DETAIL, a part of what's wrong, a part of the repair). There's no place in the query, and nobody needs it.
RULES = """CREATE SCHEMA keys; SET search_path = keys;
CREATE TABLE teams (team_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY, name text NOT NULL UNIQUE, city text);
CREATE TABLE people (person_id integer PRIMARY KEY, email text, age integer CHECK (age > 17), team_id integer NOT NULL REFERENCES teams, twice integer GENERATED ALWAYS AS (age * 2) STORED);
CREATE TABLE badges (person_id integer REFERENCES people, badge text, PRIMARY KEY (person_id, badge));
CREATE VIEW grown_ups AS SELECT * FROM people;
INSERT INTO teams (name, city) VALUES ('Data', 'Malta'), ('Web', 'Malta'), ('Ops', NULL);
INSERT INTO people VALUES (1, 'a@x.example', 30, 1), (2, 'a@x.example', 40, 2);
INSERT INTO badges VALUES (1, 'gold');"""
NEEDS_PEOPLE = "constraint badges_person_id_fkey on table badges depends on table people"
KEYS = [
    ("INSERT INTO teams (name) VALUES ('Data')", 'duplicate key value violates unique constraint "teams_name_key"', "Key (name)=(Data) already exists.",
     "`name` must be different in every row, and `Data` is already there", "`GROUP BY name HAVING count(*) > 1`"),
    ("INSERT INTO people VALUES (1, 'b@x.example', 20, 1)", 'duplicate key value violates unique constraint "people_pkey"', "Key (person_id)=(1) already exists.",
     "`person_id` is the primary key", "Did an earlier run write it?"),
    ("INSERT INTO badges VALUES (1, 'gold')", 'duplicate key value violates unique constraint "badges_pkey"', "Key (person_id, badge)=(1, gold) already exists.",
     "`person_id` and `badge` together must be different in every row, and `1, gold` is", "`GROUP BY person_id, badge HAVING"),
    ("INSERT INTO teams (name) VALUES ('Dev'), ('Dev') ON CONFLICT (name) DO UPDATE SET city = 'Riga'", "ON CONFLICT DO UPDATE command cannot affect row a second time", None,
     "Two of your new rows have the same key", "one row for each key"),
    ("CREATE UNIQUE INDEX one_email ON people (lower(email))", 'could not create unique index "one_email"', "Key (lower(email))=(a@x.example) is duplicated.",
     "`a@x.example` is in `lower(email)` more than once", "`GROUP BY lower(email) HAVING"),
    ("INSERT INTO people VALUES (3, 'c@x.example', 20, 99)", 'insert or update on table "people" violates foreign key constraint "people_team_id_fkey"',
     'Key (team_id)=(99) is not present in table "teams".', "`people.team_id` must point to a row in `teams`, and there's no `99`", "Fill `teams` first"),
    ("DELETE FROM teams WHERE team_id = 1", 'update or delete on table "teams" violates foreign key constraint "people_team_id_fkey" on table "people"',
     'Key (team_id)=(1) is still referenced from table "people".', "Rows in `people` still point to this row of `teams` (`team_id` = `1`)", "delete those rows in `people`"),
    ("INSERT INTO people (person_id, email) VALUES (3, 'c@x.example')", 'null value in column "team_id" of relation "people" violates not-null constraint',
     "Failing row contains (3, c@x.example, null, null, null).", "`people.team_id` can't be empty", "in the list of columns"),
    ("INSERT INTO people VALUES (3, 'c@x.example', 11, 1)", 'new row for relation "people" violates check constraint "people_age_check"', "Failing row contains (3, c@x.example, 11, 1, 22).",
     "`people` has a rule for `age` (a `CHECK`), and one of your rows breaks it. This is the row: `3, c@x.example, 11, 1, 22`", "behind the word `CHECK`"),
    ("ALTER TABLE people ADD CONSTRAINT adult CHECK (age > 35)", 'check constraint "adult" of relation "people" is violated by some row', None, "some rows in `people` already break it", "`WHERE NOT (…)`"),
    ("ALTER TABLE teams ALTER COLUMN city SET NOT NULL", 'column "city" of relation "teams" contains null values', None, "`teams.city` is empty in some rows", "WHERE city IS NULL"),
    ("INSERT INTO teams VALUES (7, 'Dev', 'Riga')", 'cannot insert a non-DEFAULT value into column "team_id"', 'Column "team_id" is an identity column defined as GENERATED ALWAYS.',
     "gives `team_id` its numbers itself", "Leave `team_id` out"),
    ("INSERT INTO people VALUES (3, 'c@x.example', 20, 1, 40)", 'cannot insert a non-DEFAULT value into column "twice"', 'Column "twice" is a generated column.', "calculates `twice` itself", "Leave `twice` out"),
    ("UPDATE teams SET team_id = 5 WHERE name = 'Ops'", 'column "team_id" can only be updated to DEFAULT', 'Column "team_id" is an identity column defined as GENERATED ALWAYS.',
     "gives `team_id` its numbers itself", "Don't change it"),
    ("SELECT DISTINCT ON (city) name FROM teams ORDER BY name", "SELECT DISTINCT ON expressions must match initial ORDER BY expressions", None, "the first row of each group", "`ORDER BY city, …`"),
    ("DROP TABLE people", "cannot drop table people because other objects depend on it", NEEDS_PEOPLE + "\nview grown_ups depends on table people",
     "`grown_ups` and `badges` still need `people`", "Drop the view first: `DROP VIEW grown_ups;`, and then the tables: `DROP TABLE badges, people;`"),
    ("DROP TABLE teams", "cannot drop table teams because other objects depend on it", "constraint people_team_id_fkey on table people depends on table teams",
     "`people` still needs `teams`", "`DROP TABLE people, teams;`"),
    ("DROP TABLE badges, teams", "cannot drop desired object(s) because other objects depend on them", "constraint people_team_id_fkey on table people depends on table teams",
     "`people` still needs `teams`", "`DROP TABLE people, badges, teams;`"),
    ("CREATE TABLE x (email text REFERENCES people (email))", 'there is no unique constraint matching given keys for referenced table "people"', None, "In `people`, no rule says that", "`UNIQUE`"),
    ("CREATE TABLE x (person_id integer PRIMARY KEY, badge varchar(20) PRIMARY KEY)", 'multiple primary keys for table "x" are not allowed', None, "only one primary key", "`PRIMARY KEY (person_id, badge)`"),
    ("CREATE TABLE x (person_id text REFERENCES people (person_id))", 'foreign key constraint "x_person_id_fkey" cannot be implemented',
     'Key columns "person_id" and "person_id" are of incompatible types: text and integer.', "`person_id` has the type `text`", "probably `integer`"),
    ("CREATE TABLE x (person integer, FOREIGN KEY (person_id) REFERENCES people (person_id))", 'column "person_id" referenced in foreign key constraint does not exist', None,
     "and this table has none", "a line of its own"),
    ("CREATE TABLE x (person integer REFERENCES people (person))", 'column "person" referenced in foreign key constraint does not exist', None, "The table that you point to has no column `person`", "Without the brackets"),
    ("CREATE TABLE x (a integer, PRIMARY KEY (a, b))", 'column "b" named in key does not exist', None, "The key needs a column `b`", "a line of its own"),
    ("TRUNCATE teams", "cannot truncate a table referenced in a foreign key constraint", 'Table "people" references "teams".', "`people` points to `teams`", "`TRUNCATE teams, people;`"),
    ("CREATE TABLE x (coach_id integer REFERENCES coaches (coach_id))", 'relation "coaches" does not exist', None, "There's no table `coaches` yet, and a foreign key", "Put the `CREATE TABLE` of `coaches` above"),
    ("CREATE TABLE x (team_id integer REFERENCES team (team_id))", 'relation "team" does not exist', None, "There's no table `team` yet", "Do you mean `teams`? If not, put the"),
]

HINT = 'Perhaps you meant to reference the column "b.stake".'


class Postgres(Exception):
    """An error like psycopg makes it."""
    def __init__(self, message: str, position: int | None, hint: str | None = None, detail: str | None = None):
        super().__init__(message)
        self.diag = SimpleNamespace(message_primary=message, message_hint=hint, message_detail=detail, statement_position=None if position is None else str(position))


def position(sql: str, at: str | None) -> int | None:
    return None if at is None else sql.index(at) + 1 if at else len(sql) + 1


def marked(why: dict) -> str | None:
    """The text that the page marks, counted like in JavaScript."""
    line = why["lines"][-1] if why["lines"] else None
    return line and line["text"].encode("utf-16-le")[2 * line["from"]:2 * line["to"]].decode("utf-16-le")


class SqlErrorsTest(unittest.TestCase):
    def says(self, why: dict | None, mark: str | None, what: str, fix: str, sql: str) -> None:
        self.assertIsNotNone(why, sql)
        if mark is not None:
            self.assertEqual(marked(why), mark, sql)
        self.assertIn(what, why["what"], sql)
        self.assertIn(fix, why["fix"], sql)

    def test_what_duckdb_says(self):
        with livecode.database("sample") as con:
            for sql, mark, what, fix in QUERIES:
                with self.subTest(sql):
                    with self.assertRaises(NoAnswer) as said:
                        livecode.query(con, sql)
                    self.says(said.exception.why, mark, what, fix, sql)

    def test_what_only_duckdb_says(self):
        """It tries to read a text as JSON, and it knows INTERVAL without quotes."""
        for sql, mark, what, fix in (("SELECT username ->> 'a' FROM players", None, "This text isn't JSON", "double quotes"),
                                     ("SELECT * FROM bets WHERE placed_at - placed_at > INTERVAL 30", "INTERVAL 30", "minutes, hours or days", "`INTERVAL '30 minutes'`")):
            with self.subTest(sql), livecode.database("sample") as con:
                with self.assertRaises(NoAnswer) as said:
                    livecode.query(con, sql)
                self.says(said.exception.why, mark, what, fix, sql)

    def test_what_postgres_says(self):
        for sql, message, at, mark, what, fix in MESSAGES:
            with self.subTest(sql):
                self.says(sqlerrors._explain(sql, Postgres(message, position(sql, at)), lambda: TABLES), mark, what, fix, sql)

    def test_what_both_say_about_a_change(self):
        import duckdb
        tables = {**TABLES, "big_bets": ["a"]}
        for sql, message, at, mark, what, fix in WRITES:
            with self.subTest(sql), duckdb.connect() as con:
                self.says(sqlerrors._explain(sql, Postgres(message, position(sql, at)), lambda: tables), mark, what, fix, sql)
                for table, columns in SAMPLE["tables"].items():
                    con.execute(f"CREATE TABLE {table} ({', '.join(columns)})")
                con.execute("CREATE VIEW big_bets AS SELECT 1 AS a")
                with self.assertRaises(duckdb.Error) as said:
                    con.execute(sql)
                self.says(sqlerrors._explain(sql, str(said.exception), sqlerrors.tables_of(con)), mark, what, fix, sql)

    def test_what_a_table_refuses(self):
        tables = {"teams": ["team_id", "name", "city"], "people": ["person_id", "email", "age", "team_id", "twice"], "badges": ["person_id", "badge"]}
        for sql, message, detail, what, fix in KEYS:
            with self.subTest(sql):
                why = sqlerrors._explain(sql, Postgres(message, None, detail=detail), lambda: tables)
                self.assertIn(what, why["what"])
                self.assertIn(fix, why["fix"])
                for text in (why["what"], why["fix"]):
                    self.assertTrue(text[-1] in ".?" and text.count("`") % 2 == 0, text)

    def test_a_refused_row_needs_no_query(self):
        """The message and its DETAIL say everything. In other languages of Postgres, or in an old version, the DETAIL can be missing."""
        for sql, message, detail, *_ in KEYS:
            if 'relation "' in message and "does not exist" in message:
                continue            # there, it's important what the query wanted to do
            for more in (detail, None, "something else"):
                with self.subTest(message=message, detail=more):
                    why = sqlerrors._explain("", Postgres(message, None, detail=more), None)
                    for text in (why["what"], why["fix"]):
                        self.assertTrue(text[-1] in ".?" and text.count("`") % 2 == 0 and "``" not in text and "None" not in text, text)
        self.assertIsNone(sqlerrors._explain("", Postgres('column "a" does not exist', None), None))

    def test_a_long_value_is_cut(self):
        why = sqlerrors._explain("", Postgres(KEYS[0][1], None, detail=f"Key (name)=({'x`' * 200}) already exists."), None)
        self.assertLess(len(why["what"]), 140)

    def test_every_sentence_is_whole(self):
        texts = [w[k] for sql, message, at, *_ in WRITES for w in [sqlerrors._explain(sql, Postgres(message, position(sql, at)), lambda: TABLES)] for k in ("what", "fix")]
        with livecode.database("sample") as con:
            for sql, *_ in QUERIES:
                try:
                    livecode.query(con, sql)
                except NoAnswer as exc:
                    texts += [exc.why["what"], exc.why["fix"]]
        texts += [w[k] for sql, message, at, *_ in MESSAGES for w in [sqlerrors._explain(sql, Postgres(message, position(sql, at)), lambda: TABLES)] for k in ("what", "fix")]
        for text in filter(None, texts):
            self.assertRegex(text, r"^[A-Z`‘].*[.?]$")
            self.assertEqual(text.count("`") % 2, 0, text)
            self.assertNotIn("  ", text)

    def test_the_same_query_without_the_mistake_can_be_read(self):
        """A repair is only a promise if it works. These are the ones that the game writes out completely."""
        case = sqlerrors.Case("", "", None, None)
        for wrong, right in (("SELECT * FORM players", "SELECT * FROM players"), ("SELECT sum(stake FROM bets", "SELECT sum(stake) FROM bets"), ("SELECT * FROM bets WHERE stake 5", "SELECT * FROM bets WHERE stake = 5")):
            self.assertIsNotNone(case.lost(wrong), wrong)
            self.assertIsNone(case.lost(right), right)

    def test_a_guess_that_does_not_help_is_not_shown(self):
        sql = "SELECT * FROM bets ( ( stake [ + ] won"
        why = sqlerrors._explain(sql, Postgres('syntax error at or near "stake"', sql.index("stake") + 1), lambda: TABLES)
        self.assertIn("directly before it", why["what"])
        self.assertEqual((why["fix"], marked(why)), ("", "stake"))

    def test_broken_solutions_never_break_the_explanation(self):
        """One small change in a good query, many times: no crash, and the place is always inside of the query."""
        rnd = random.Random(7)
        problems = [p for p in livecode.PROBLEM.values() if p["kind"] == "sql"]
        explained = failed = 0
        for p in rnd.sample(problems, 12):
            with livecode.database(p["company"]) as con:
                for _ in range(5):
                    t = rnd.choice(sqlerrors.tokens(p["solution"]))
                    sql = p["solution"][:t.a] + rnd.choice(["", f"{t.text} {t.text}", f"{t.text},", f"){t.text}", f"({t.text}"]) + p["solution"][t.b:]
                    with mock.patch.object(livecode, "explain", sqlerrors._explain):        # an error in it would come out here
                        try:
                            livecode.query(con, sql)
                            continue
                        except NoAnswer as exc:
                            why = exc.why
                    failed += 1
                    for line in why["lines"] if why else []:
                        row = sql.split("\n")[line["n"] - 1]
                        self.assertIn(line["text"].strip("…"), row, sql)
                        self.assertTrue("to" not in line or 0 <= line["from"] < line["to"], sql)
                    explained += bool(why and "gets lost" not in why["what"] and why["what"])
        self.assertGreater(failed, 30)
        self.assertGreater(explained / failed, 0.6)


class PlaceTest(unittest.TestCase):
    def test_the_line_and_the_one_before(self):
        sql = "SELECT username\nFROM players\nWHERE country = Malta\nLIMIT 5"
        why = sqlerrors._explain(sql, Postgres('column "malta" does not exist', sql.index("Malta") + 1), lambda: TABLES)
        self.assertEqual(why["lines"], [{"n": 2, "text": "FROM players"}, {"n": 3, "text": "WHERE country = Malta", "from": 16, "to": 21}])

    def test_letters_that_need_more_room(self):
        sql = "SELECT '🎲🎲 é', usernme FROM players"
        for error in (Postgres('column "usernme" does not exist', sql.index("usernme") + 1), None):
            with self.subTest(postgres=bool(error)), livecode.database("sample") as con:
                if not error:
                    with self.assertRaises(NoAnswer) as said:
                        livecode.query(con, sql)
                why = sqlerrors._explain(sql, error or str(said.exception), lambda: TABLES)
                self.assertEqual(marked(why), "usernme")
                self.assertEqual(why["lines"][0]["from"], sql.index("usernme") + 2)        # JavaScript counts each dice as two

    def test_a_long_line_is_cut_around_the_place(self):
        sql = "SELECT " + ", ".join(f"stake AS stake_{i}" for i in range(40)) + ", usernme, " + ", ".join(f"payout AS payout_{i}" for i in range(40)) + " FROM bets"
        with livecode.database("sample") as con, self.assertRaises(NoAnswer) as said:
            livecode.query(con, sql)
        why = said.exception.why
        self.assertEqual(marked(why), "usernme")
        self.assertLess(len(why["lines"][0]["text"]), 155)
        self.assertRegex(why["lines"][0]["text"], "^….*…$")

    def test_nothing_to_say(self):
        for error in (Postgres("the server is on fire", None), "The disk is full", ValueError("no rows"), ""):
            self.assertIsNone(sqlerrors.explain("SELECT 1", error, lambda: TABLES))
        self.assertIsNone(sqlerrors.explain("-- only a comment", "Parser Error: syntax error at end of input"))

    def test_a_statement_that_took_too_long(self):
        self.assertIn("longer than allowed", sqlerrors.explain("SELECT 1", Postgres("canceling statement due to statement timeout", None), lambda: TABLES)["what"])

    def test_an_unknown_error_has_at_least_its_place(self):
        why = sqlerrors.explain("SELECT stake FROM bets", Postgres("the moon is too bright", 8), lambda: TABLES)
        self.assertEqual((why["what"], why["fix"], marked(why)), ("", "", "stake"))

    def test_a_broken_explanation_hides_nothing(self):
        with mock.patch.object(sqlerrors.Case, "syntax", side_effect=IndexError), livecode.database("sample") as con, self.assertRaises(NoAnswer) as said:
            livecode.query(con, "SELECT * FORM players")
        self.assertIsNone(said.exception.why)
        self.assertIn("syntax error at or near", str(said.exception))

    def test_the_names_of_the_database(self):
        def broken():
            raise RuntimeError("the connection is gone")
        sql = "SELECT usernme FROM players"
        why = sqlerrors.explain(sql, Postgres('column "usernme" does not exist', 8), broken)
        self.assertEqual(why["what"], "There's no column `usernme` in the tables of this query.")
        hint = 'Perhaps you meant to reference the column "players.username".'
        why = sqlerrors.explain(sql, Postgres('column "usernme" does not exist', 8, hint), broken)
        self.assertEqual(why["fix"], "Do you mean `username`?")
        # the right name, but in another table: "Do you mean `p.stake`?" would be the mistake itself
        sql = "SELECT p.stake FROM players p JOIN bets b ON b.player_id = p.player_id"
        why = sqlerrors._explain(sql, Postgres("column p.stake does not exist", 8, HINT), lambda: TABLES)
        self.assertEqual((why["what"], why["fix"]), ("`p` is the table `players`, and it has no column `stake`.", "`bets` has one, so write `b.stake`."))
        why = sqlerrors.explain("SELECT Country FROM players", Postgres('column "country" does not exist', 8), lambda: {"players": ["Country"]})
        self.assertEqual(why["fix"], 'Write it in double quotes: `"Country"`.')
        asked = mock.Mock(return_value=TABLES)
        sqlerrors.explain("SELECT 1 / 0", Postgres("division by zero", None), asked)
        asked.assert_not_called()          # only when a sentence needs them


class OnThePagesTest(unittest.TestCase):
    WRONG = "SELECT player_id\nFROM bets\nWHERE status = won"

    def setUp(self):
        helpers.fresh_root("sql", "data")

    def test_the_practice_explains_and_the_technical_screen_does_not(self):
        pid = next(p["id"] for p in livecode.PROBLEM.values() if p["kind"] == "sql" and p["id"] in live.PROBLEM)
        out = live.run(pid, "SELECT * FORM xyz")
        self.assertIn("no word `FORM`", out["why"]["what"])
        self.assertIn("syntax error", out["error"])
        with mock.patch.object(live, "_screen", return_value={"problems": [pid]}):
            self.assertEqual(set(live.run(pid, "SELECT * FORM xyz")), {"error"})
        json.dumps(out)

    def test_the_report_and_the_film(self):
        pid = next(p["id"] for p in livecode.PROBLEM.values() if p["kind"] == "sql")
        rep = livecode.grade(pid, "SELECT * FORM xyz").to_dict()
        self.assertIn("no word `FORM`", rep["checks"][0]["why"]["what"])
        self.assertIn("syntax error", rep["checks"][0]["detail"])
        self.assertNotIn("why", livecode.grade(pid, "SELECT 1 AS x").to_dict()["checks"][0])
        self.assertIn("`'won'`", watchsql.watch(self.WRONG, "sample")["why"]["fix"])
        self.assertEqual(set(watchsql.watch("", "sample")), {"error"})

    def test_the_lines_are_those_of_the_file(self):
        mission = next(m for m in game.MISSIONS.values() if m.get("sql", {}).get("watch"))
        (ROOT / mission["sql"]["file"]).write_text("\ufeff\n\n" + self.WRONG + "\n", encoding="utf-8")
        with mock.patch.object(game, "_require_open"):
            out = game.watch_file(mission["id"])
        self.assertEqual([line["n"] for line in out["why"]["lines"]], [4, 5])
        with livecode.database("sample") as con:
            with mock.patch.object(sqlgrade, "_reference", return_value=([], [])), mock.patch.object(sqlgrade, "connect", return_value=con):
                with mock.patch.object(sqlgrade, "_run", sqlgrade._run_duck):
                    rep = sqlgrade.grade(mission["sql"]["file"], "", ["x"])
        self.assertEqual([line["n"] for line in rep.items[-1]["why"]["lines"]], [4, 5])
        self.assertEqual(marked(rep.items[-1]["why"]), "won")

    def test_the_warehouse_has_schemas(self):
        import duckdb
        with duckdb.connect(str(sqlgrade.WAREHOUSE)) as con:
            con.execute("CREATE SCHEMA raw; CREATE TABLE raw.bets (bet_id INTEGER, stake NUMERIC, status TEXT); CREATE TABLE raw.players (player_id INTEGER, username TEXT)")
        for sql, what, fix in (
                ("SELECT stak FROM raw.bets", "no column `stak`", "`stake`?"),
                ("SELECT b.username FROM raw.bets b", "`b` is the table `raw.bets`", "`raw.players` has one"),
                ("SELECT * FROM bets -- raw.", "no table `bets`", "Write `raw.bets`"),
                ("SELECT * FROM raw.bet", "no table", "`raw.bets`?"),
                ("SELECT username FROM raw.bets", "a column of `raw.players`", "`FROM raw.players`")):
            with self.subTest(sql), mock.patch.object(sqlgrade, "_reference", return_value=([], [])):
                (ROOT / "sql" / "x.sql").write_text(sql, encoding="utf-8")
                item = sqlgrade.grade_warehouse("sql/x.sql", "", ["x"]).items[-1]
                self.assertEqual(item["label"], "Your query runs in the warehouse")
                self.assertIn(what, item["why"]["what"])
                self.assertIn(fix, item["why"]["fix"])

    def test_the_lake_and_the_incident(self):
        (ROOT / "data" / "x.csv").write_text("bet_id,stake\n1,5\n", encoding="utf-8")
        for sql, fix in (("SELECT stak FROM read_csv('data/x.csv') -- .parquet", "`stake`?"), ("SELECT b.stak FROM read_csv('data/x.csv') b -- .parquet", "`b.stake`?"), ("SELECT * FROM read_csv('data/x.csv') WHERE stake = 5 AND -- .parquet", "delete `AND`")):
            with self.subTest(sql), mock.patch.object(sqlgrade, "_reference", return_value=([], [])):
                (ROOT / "sql" / "x.sql").write_text(sql, encoding="utf-8")
                self.assertIn(fix, sqlgrade.grade_lake("sql/x.sql", "", ["x"]).items[-1]["why"]["fix"])
        (ROOT / "sql" / "8.B_brazil_days.sql").write_text(self.WRONG, encoding="utf-8")
        with mock.patch.object(level8, "_wh", return_value=livecode.database("sample")), mock.patch.object(level8, "_fact", return_value="x"), mock.patch.object(level8, "_brazil", return_value=(1, 1)):
            self.assertIn("`'won'`", level8.incident_prove({}).items[-1]["why"]["fix"])


@unittest.skipUnless(os.environ.get("DATASHIFT_DOCKER"), "needs Docker: set DATASHIFT_DOCKER=1 to run it")
class RealPostgresTest(unittest.TestCase):
    """The messages above are really those of PostgreSQL 16, at the same places."""

    @classmethod
    def setUpClass(cls):
        helpers.fresh_root("sql")
        helpers.start_postgres(cls)
        import psycopg
        with psycopg.connect(**base.conn_params(), autocommit=True) as conn:
            for table, columns in SAMPLE["tables"].items():
                conn.execute(f"CREATE TABLE {table} ({', '.join(columns)})")
            conn.execute(SAMPLE["data"])

    def test_the_messages(self):
        import psycopg
        for sql, message, at, mark, what, fix in MESSAGES:
            with self.subTest(sql), base.connect() as conn:
                with self.assertRaises(psycopg.Error) as said:
                    conn.execute(sql).fetchall()
                diag = said.exception.diag
                self.assertEqual((diag.message_primary, diag.statement_position), (message, None if at is None else str(position(sql, at))))
                why = sqlerrors._explain(sql, said.exception, sqlerrors.tables_of(conn))
                self.assertIn(what, why["what"])
                self.assertIn(fix, why["fix"])

    def test_the_messages_about_a_change(self):
        import psycopg
        for sql, message, at, mark, what, fix in WRITES:
            with self.subTest(sql), psycopg.connect(**base.conn_params()) as conn:
                conn.execute("CREATE VIEW big_bets AS SELECT 1 AS a")
                with conn.transaction(force_rollback=True), self.assertRaises(psycopg.Error) as said:
                    conn.execute(sql)
                diag = said.exception.diag
                self.assertEqual((diag.message_primary, diag.statement_position), (message, None if at is None else str(position(sql, at))))
                why = sqlerrors._explain(sql, said.exception, sqlerrors.tables_of(conn))
                self.assertIn(what, why["what"])
                self.assertIn(fix, why["fix"])
                conn.rollback()

    def test_what_a_table_refuses(self):
        import psycopg
        for sql, message, detail, what, fix in KEYS:
            with self.subTest(sql), psycopg.connect(**base.conn_params()) as conn:
                conn.execute(RULES)
                with conn.transaction(force_rollback=True), self.assertRaises(psycopg.Error) as said:
                    conn.execute(sql)
                self.assertEqual((said.exception.diag.message_primary, said.exception.diag.message_detail), (message, detail))
                conn.rollback()

    def test_a_hint_with_another_table(self):
        import psycopg
        sql = "SELECT p.stake FROM players p JOIN bets b ON b.player_id = p.player_id"
        with base.connect() as conn, self.assertRaises(psycopg.Error) as said:
            conn.execute(sql)
        self.assertEqual(said.exception.diag.message_hint, HINT)

    def test_the_queries_of_duckdb(self):
        """Postgres says it in other words, but the reason stays the same."""
        import psycopg
        for sql, mark, what, fix in QUERIES:
            if sql == "SELECT FROM bets":       # PostgreSQL allows it: a table without columns
                continue
            with self.subTest(sql), base.connect() as conn:
                with self.assertRaises(psycopg.Error) as said:
                    conn.execute(sql).fetchall()
                self.assertIn(marked(sqlerrors._explain(sql, said.exception, sqlerrors.tables_of(conn))) or "", sql)
                why = sqlerrors._explain(sql, said.exception, sqlerrors.tables_of(conn))
                self.assertIsNotNone(why, said.exception)
                self.assertIn(what, why["what"], said.exception)


if __name__ == "__main__":
    unittest.main()
