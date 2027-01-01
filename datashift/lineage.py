"""Who reads what: the map of the player's dbt project, for the live pictures and the check of task 8.L. It only reads.

The map itself is dbt's: `dbt/target/manifest.json`. For a single column, the game doesn't read the player's SQL. It builds their models once more
in memory, with some hundred of their rows, changes the column, and looks which tables break and which ones get other values. So it works with every
SELECT that DuckDB understands. The player's own tests run there, too: some of them would notice the change, and some wouldn't."""
from __future__ import annotations

import json
import random
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path

from .checks import sqlgrade
from .paths import ROOT

DBT = ROOT / "dbt"
TARGET = DBT / "target"
KINDS = ("seed", "model", "snapshot")
PEOPLE = ("maya", "priya", "daniel", "sam", "lena")
NEWEST, MOST = 5000, 20000      # rows of the bets (that's some whole days), and of every other table. So it's done in a moment
DAYS = 3                # a change in the values is this old, as in the guide. On the very last day, many bets are still open, and no report has them yet

# What Sam wants to change (step 1 of the guide): the button, and what happens to which columns
SAM = (
    ("1. The sign-up channel goes", "gone", (("players", "signup_channel"),)),
    ("2. A new name for category", "gone", (("games", "category"),)),
    ("3. Money in cents", "other", (("bets", "stake"), ("bets", "payout"))),
)


class Off(Exception):
    """Why there's no picture, in a sentence for the player."""


@dataclass
class Node:
    id: str                 # dbt's own name for it: model.playline.stg_bets
    name: str               # ours: stg_bets, or raw.bets
    kind: str               # source, seed, model, snapshot, exposure or test
    schema: str = ""
    table: str = ""
    reads: list[str] = field(default_factory=list)      # the names of the ones in front of it
    raw: dict = field(default_factory=dict)             # everything that dbt says about it
    layer: int = 0

    @property
    def relation(self) -> str:
        return f'"{self.schema}"."{self.table}"'


# ------------------------------------------------------------------ dbt's own files

def _json(name: str) -> dict | None:
    try:
        got = json.loads((TARGET / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return got if isinstance(got, dict) else None


def manifest() -> dict:
    m = _json("manifest.json")
    if not m or not m.get("nodes"):
        raise Off("dbt hasn't written its map yet. It's the file `dbt/target/manifest.json`, and every `dbt build` makes a new one.")
    return m


def nodes(m: dict) -> dict[str, Node]:
    """Everything that dbt knows, by its name, and each one after the ones that it reads. Sources that nobody reads aren't here."""
    found: dict[str, Node] = {}
    for uid, n in (m.get("sources") or {}).items():
        found[uid] = Node(uid, f"{n['source_name']}.{n['name']}", "source", n["schema"], n.get("identifier") or n["name"], raw=n)
    for uid, n in m["nodes"].items():
        if n["resource_type"] in (*KINDS, "test"):
            found[uid] = Node(uid, n["name"], n["resource_type"], n["schema"], n.get("alias") or n["name"], raw=n)
    taken = {n.name for n in found.values()}
    for uid, n in (m.get("exposures") or {}).items():
        found[uid] = Node(uid, n["name"] + (" (exposure)" if n["name"] in taken else ""), "exposure", raw=n)
    for n in found.values():
        n.reads = [found[d].name for d in dict.fromkeys((n.raw.get("depends_on") or {}).get("nodes", [])) if d in found]
    by = {n.name: n for n in found.values()}
    used = {name for n in found.values() for name in n.reads}
    out: dict[str, Node] = {}

    def add(n: Node, inside: tuple[str, ...] = ()) -> None:
        if n.name in out or n.name in inside:
            return
        for name in n.reads:
            add(by[name], (*inside, n.name))
        n.layer = 1 + max((by[name].layer for name in n.reads), default=-1)
        out[n.name] = n

    for n in sorted(by.values(), key=lambda n: (n.kind in ("test", "exposure"), n.name)):
        if n.kind != "source" or n.name in used:
            add(n)
    return out


def tables(all_: dict[str, Node]) -> list[Node]:
    return [n for n in all_.values() if n.kind not in ("test", "exposure")]


def behind(all_: dict[str, Node], *names: str) -> set[str]:
    """Everything that reads one of these, or reads something that reads them. Tests don't count."""
    out = set(names)
    for n in all_.values():             # they're in order, so one round is enough
        if n.kind != "test" and out & set(n.reads):
            out.add(n.name)
    return out - set(names)


# ------------------------------------------------------------------ the map

LANE = "→"               # →dim_players: here, the line of this table goes on to a later layer


def _rows(show: list[Node], people: dict[str, list[str]]) -> list[list[str]]:
    """The names, layer by layer, and at the end the people. A line that goes further than to the next layer has a place of its own in every layer
    between, so it never disappears behind a box. Inside a layer, each one stands near the ones that it's connected to, so that few lines cross."""
    layer = {n.name: n.layer for n in show}
    end = 1 + max(layer.values(), default=0)
    reads = [(r, n.name, n.layer) for n in show for r in n.reads if r in layer] + [(r, who, end) for who, rs in people.items() for r in rs if r in layer]
    rows: list[list[str]] = [[n.name for n in show if n.layer == i] for i in range(end)] + [list(people)]
    left: list[dict[str, list[str]]] = [{name: [] for name in row} for row in rows]         # for every place, the ones in the layer before it, and in the one behind it
    right: list[dict[str, list[str]]] = [{name: [] for name in row} for row in rows]
    for name, reader, at in reads:
        way = [(layer[name], name), *((i, LANE + name) for i in range(layer[name] + 1, at)), (at, reader)]
        for (i, a), (k, b) in zip(way, way[1:]):
            for at_, x in ((i, a), (k, b)):
                if x not in left[at_]:
                    rows[at_].append(x)
                    left[at_][x], right[at_][x] = [], []
            if b not in right[i][a]:
                right[i][a].append(b)
                left[k][b].append(a)
    place = lambda row: {name: (i + 0.5) / len(row) for i, name in enumerate(row)}          # noqa: E731

    def crossings(some: range) -> int:
        """How many lines cross behind these layers?"""
        total = 0
        for i in some:
            at = {name: k for k, name in enumerate(rows[i + 1])}
            lines = [(k, at[b]) for k, a in enumerate(rows[i]) for b in right[i][a]]
            total += sum((a - c) * (b - d) < 0 for n, (a, b) in enumerate(lines) for c, d in lines[:n])
        return total

    best = (crossings(range(end)), [row[:] for row in rows])
    for start in range(40 if len(reads) < 60 else 8):          # every try starts with another order. But they're always the same ones, so the same map always looks the same
        if start:
            for row in rows:
                random.Random(start).shuffle(row)
        for turn in range(6):
            order, near, step = (range(1, end + 1), left, -1) if turn % 2 == 0 else (range(end - 1, -1, -1), right, 1)
            for i in order:
                at, own = place(rows[i + step]), place(rows[i])
                rows[i].sort(key=lambda name: sum(at[x] for x in near[i][name]) / len(near[i][name]) if near[i][name] else own[name])
            for i in range(end + 1):            # is it better if two neighbours change their places?
                around = range(max(0, i - 1), min(end, i + 1))
                for k in range(len(rows[i]) - 1):
                    now = crossings(around)
                    rows[i][k:k + 2] = rows[i][k:k + 2][::-1]
                    if crossings(around) >= now:
                        rows[i][k:k + 2] = rows[i][k:k + 2][::-1]
            if (now := crossings(range(end))) < best[0]:
                best = (now, [row[:] for row in rows])
        if not best[0]:
            break
    return best[1]


def _people(all_: dict[str, Node]) -> list[dict]:
    out = []
    for n in all_.values():
        if n.kind == "exposure":
            owner = str((n.raw.get("owner") or {}).get("name") or "").strip()
            out.append({"id": n.name, "label": n.raw.get("label") or n.name, "owner": owner or "Nobody", "face": next((p for p in PEOPLE if p in owner.lower()), ""), "reads": n.reads})
    return out


def _feel(all_: dict[str, Node], states: dict[str, str]) -> dict[str, str]:
    """What the people at the end get: other numbers, the old ones, or nothing special."""
    out = {}
    for n in all_.values():
        if n.kind == "exposure":
            seen = {states.get(r, "") for r in n.reads}
            out[n.name] = "other" if "other" in seen else "old" if seen & {"error", "skipped"} else "fine"
    return out


def said_by(n: Node) -> str:
    """The name of a test, as the player knows it. dbt's own names are very long: accepted_values_stg_players_country__Malta__Estonia__…"""
    meta = n.raw.get("test_metadata") or {}
    column = n.raw.get("column_name") or (meta.get("kwargs") or {}).get("column_name")
    model = str(n.raw.get("attached_node") or "").rpartition(".")[2] or (n.reads[-1] if n.reads else "")
    return f"`{meta['name']}` on `{model}.{column}`" if meta.get("name") and column else f"`{n.name}`"


def last_build(all_: dict[str, Node]) -> dict | None:
    """What the last `dbt build` (or `run` or `test`) said about each table: error, skipped or good."""
    r = _json("run_results.json")
    if not r or not r.get("results"):
        return None
    by = {n.id: n for n in all_.values()}
    states, wrong, warn = {}, [], 0
    for x in r["results"]:
        n = by.get(x.get("unique_id"))
        status = x.get("status")
        if n is None:
            continue
        if n.kind == "test":
            if status in ("fail", "error"):
                wrong.append(n)
            warn += status == "warn"
        elif n.kind != "exposure":
            states[n.name] = "error" if status in ("error", "fail") else "skipped" if status == "skipped" else "good"
    return {"target": (r.get("args") or {}).get("target") or "dev", "at": (TARGET / "run_results.json").stat().st_mtime, "states": states, "people": _feel(all_, states),
            "guards": sorted({t for n in wrong for t in n.reads}), "says": _said(states, wrong, warn)}


def _and(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1] if names else ""


def _tables(n: int) -> str:
    return f"{n} table" + ("" if n == 1 else "s")


def _said(states: dict[str, str], wrong: list[Node], warn: int) -> dict:
    """The sentence below the map: what the last build means."""
    broken = [f"`{n}`" for n, s in states.items() if s == "error"]
    left_out = sum(s == "skipped" for s in states.values())
    old = f" It left out {_tables(left_out)}, and {'that one still has' if left_out == 1 else 'they still have'} the rows of the last good build." if left_out else ""
    if broken:
        return {"title": f"dbt couldn't build {_and(broken).replace('`', '')}" if len(broken) == 1 else f"dbt couldn't build {_tables(len(broken))}", "bad": True,
                "text": ("Look for `ERROR` in the terminal." if not old else "") + old.strip()}
    if wrong:
        return {"title": "A test said no" if len(wrong) == 1 else f"{len(wrong)} tests said no", "bad": True, "text": f"{_and([said_by(n) for n in wrong[:3]])} found something wrong." + old}
    return {"title": "Nothing is red", "bad": False, "text": f"dbt built {_tables(len(states))}, and no test stopped it." + (f" {'One test' if warn == 1 else f'{warn} tests'} only warned." if warn else "")}


def picture() -> dict:
    """For the map: the tables in layers, the people at the end, and what the last build did."""
    try:
        all_ = nodes(manifest())
    except Off as exc:
        return {"error": str(exc)}
    except Exception as exc:  # noqa: BLE001 - a picture must never stop the page
        return {"error": f"The game can't read dbt's map ({type(exc).__name__}). Run `dbt build` once more."}
    return {**_map(all_), "build": last_build(all_)}


def _map(all_: dict[str, Node]) -> dict:
    show, people = tables(all_), {p["id"]: p for p in _people(all_)}
    *layers, last = _rows(show, {k: p["reads"] for k, p in people.items()})
    return {"layers": layers, "tables": {n.name: {"kind": n.kind, "reads": n.reads} for n in show}, "people": [people[k] for k in last]}


# ------------------------------------------------------------------ the same models in memory, and one column that changes

REF = re.compile(r"\{\{\s*ref\(\s*['\"](\w+)['\"]\s*(?:,\s*['\"](\w+)['\"]\s*)?\)\s*\}\}")
SOURCE = re.compile(r"\{\{\s*source\(\s*['\"](\w+)['\"]\s*,\s*['\"](\w+)['\"]\s*\)\s*\}\}")
CONFIG = re.compile(r"\{\{\s*config\(.*?\)\s*\}\}", re.S)
LATER = re.compile(r"\{%-?\s*if\s+is_incremental\(\)\s*-?%\}.*?\{%-?\s*endif\s*-?%\}", re.S)       # the game's tables are always built for the first time
FULL_NAME = re.compile(r'"[^"\s]+"\.("[^"\s]+"\."[^"\s]+")')       # "warehouse"."main"."stg_bets"
WHEN = ("placed_at", "registered_at")       # a row belongs to the day when it was made


def plain_sql(n: Node, all_: dict[str, Node]) -> str | None:
    """The SQL of a model or a test without dbt's brackets. None: there's more in it than the game can read, and dbt hasn't written it down either."""
    def relation(name: str) -> str:
        return all_[name].relation if name in all_ else f'"{name}"'
    sql = LATER.sub("", CONFIG.sub("", n.raw.get("raw_code") or ""))
    sql = SOURCE.sub(lambda x: relation(f"{x[1]}.{x[2]}"), REF.sub(lambda x: relation(x[2] or x[1]), sql))
    if "{{" in sql or "{%" in sql or not sql.strip():
        # A test from a YAML file, or a model with more Jinja: dbt keeps what it really ran
        base = TARGET / "compiled" / n.raw.get("package_name", "") / Path(*re.split(r"[\\/]", n.raw.get("original_file_path", "")))
        path = base if base.suffix == ".sql" else base / n.raw.get("path", "")
        try:
            sql = FULL_NAME.sub(r"\1", path.read_text(encoding="utf-8"))
        except OSError:
            return None
    return sql.strip().rstrip(";")


def _other(name: str, kind: str) -> tuple[str, str] | None:
    """The same column with other values, as they could come after a change in the app, and what that means in words. None: there's nothing to try with this type."""
    c, kind = f'"{name}"', kind.upper()
    if re.match(r"(DECIMAL|DOUBLE|FLOAT|REAL|U?(TINY|SMALL|BIG|HUGE)?INT)", kind):
        return f"CAST({c} * 100 AS {'DECIMAL(18,2)' if kind.startswith('DECIMAL') else 'BIGINT' if 'INT' in kind else kind})", "The numbers are 100 times higher."
    if kind.startswith("VARCHAR"):
        return f"upper({c})", "The words are in capital letters."
    if kind.startswith("TIMESTAMP"):
        return f"{c} + INTERVAL 1 HOUR", "The times are one hour later."
    if kind == "DATE":
        return f"{c} + 1", "The days are one day later."
    return (f"NOT {c}", "Yes and no have changed places.") if kind == "BOOLEAN" else None


class Copy:
    """The player's warehouse in small, in memory. build() makes all tables from the app's tables, as they are now or with a change in them."""

    def __init__(self, all_: dict[str, Node], only: set[str] | None = None) -> None:
        """only: the names of the tables that somebody asks about. The ones in front of them come, too."""
        import duckdb
        try:
            sqlgrade.open_warehouse().close()       # it says in good words who has the file open
        except RuntimeError as exc:
            raise Off(str(exc)) from exc
        self.front: dict[str, set[str]] = {}                    # everything in front of a table
        for n in all_.values():
            self.front[n.name] = set(n.reads).union(*(self.front[r] for r in n.reads))
        if only is not None:
            need = set(only).union(*(self.front[name] for name in only))
            all_ = {k: n for k, n in all_.items() if k in need or n.kind in ("test", "exposure") and set(n.reads) <= need}
        self.all, self.con = all_, duckdb.connect()
        self.con.execute("SET TimeZone = 'UTC'; SET threads = 2")
        self.con.execute(f"ATTACH '{sqlgrade.WAREHOUSE.as_posix()}' AS own (READ_ONLY)")
        self.columns: dict[str, dict[str, str]] = {}            # of the app's tables: {raw.bets: {stake: DECIMAL(10,2)}}
        self.sql: dict[str, str] = {}
        for schema in {n.schema for n in tables(all_)} | {"base"}:
            self.con.execute(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')
        for n in tables(all_):
            if n.kind in ("source", "seed"):
                self._load(n)
            else:
                self.sql[n.name] = self._select(n)
        self.con.execute("DETACH own")
        self._quarantine()
        self.tests = [(n, sql) for n in all_.values() if n.kind == "test" and (sql := plain_sql(n, all_))]
        self.only_warn = {n.name for n, _ in self.tests if str((n.raw.get("config") or {}).get("severity", "error")).lower() == "warn"}
        self.found: dict[str, int] = {}     # how many rows each test has found in the last build()
        self.before: set[str] = set()       # the tests that say no to the small copy already, for example because one of them counts all rows. They stop nothing here
        self.before = self.build({}, stops=False)[2]
        self.usual, broken, _ = self.build({})
        self.usually = dict(self.found)
        if broken:
            raise Off(f"`{next(iter(broken))}` can't be built from your tables at the moment. Run `dbt build` until everything is green.")

    def _load(self, n: Node) -> None:
        """One of the app's tables. Of the bets, only the newest days, but all of their rows: a test that looks at one day needs the whole day."""
        import duckdb
        try:
            cols = {c: t for c, t, *_ in self.con.execute(f"DESCRIBE own.{n.relation}").fetchall()}
            newest = f" WHERE placed_at >= coalesce((SELECT date_trunc('day', placed_at) FROM own.{n.relation} ORDER BY placed_at DESC LIMIT 1 OFFSET {NEWEST}), '-infinity')" if "placed_at" in cols else f" LIMIT {MOST}"
            self.con.execute(f'CREATE TABLE base."{n.name}" AS SELECT * FROM own.{n.relation}{newest}')
        except duckdb.Error as exc:
            raise Off(f"`{n.name}` isn't in your warehouse. Run `dbt build`, and look at what it says.") from exc
        self.columns[n.name] = cols

    def _select(self, n: Node) -> str:
        import duckdb
        sql = plain_sql(n, self.all)
        if sql is None:
            raise Off("Some of dbt's files are missing. Run `dbt build` once, then the game can read all of your models.")
        if n.kind != "snapshot":
            return sql
        try:                    # dbt adds some columns to a snapshot. Here, every row is the first version
            own = [(c, t) for c, t, *_ in self.con.execute(f"DESCRIBE own.{n.relation}").fetchall() if c.startswith("dbt_")]
        except duckdb.Error as exc:
            raise Off(f"The snapshot `{n.name}` isn't in your warehouse yet. Run `dbt build`.") from exc
        first = [f"CAST({'NULL' if c == 'dbt_valid_to' or not t.startswith('TIMESTAMP') else chr(39) + '2020-01-01' + chr(39)} AS {t}) AS {c}" for c, t in own]
        return f"SELECT {', '.join(['*', *first])} FROM ({sql})"

    def _quarantine(self) -> None:
        """Three bets that are settled before they were placed: without them, a quarantine is empty, and nobody sees what it reads."""
        for name, cols in self.columns.items():
            if {"placed_at", "settled_at", "bet_id"} <= cols.keys():
                self.con.execute(f'UPDATE base."{name}" SET settled_at = placed_at - INTERVAL 1 DAY WHERE bet_id IN (SELECT bet_id FROM base."{name}" WHERE settled_at IS NOT NULL ORDER BY placed_at DESC LIMIT 3)')

    def other(self, table: str, column: str) -> str | None:
        """New values, but only in the rows of the last days, as if Sam had changed the app since then. The older rows are in the warehouse already."""
        cols = self.columns[table]
        new = _other(column, cols[column])
        if not new:
            return None
        when = next((c for c in WHEN if c in cols), None)
        return f'CASE WHEN "{when}" >= (SELECT max("{when}") FROM base."{table}") - INTERVAL {DAYS} DAY THEN {new[0]} ELSE "{column}" END' if when else new[0]

    def build(self, change: dict[tuple[str, str], str | None], stops: bool = True) -> tuple[dict[str, dict], dict[str, str], set[str]]:
        """change: {(raw.bets, stake): the SQL for its new values}, or None if the column is gone. Returns a sum for every column of every table that was built,
        the tables that weren't (error, or skipped: something in front of them is wrong), and the tests that said no."""
        import duckdb
        self.found = {}
        sums: dict[str, dict] = {}
        broken: dict[str, str] = {}
        wrong: set[str] = set()
        waiting = list(self.tests)
        for n in tables(self.all):
            if n.kind in ("source", "seed"):
                cols = [(c, change.get((n.name, c), f'"{c}"')) for c in self.columns[n.name]]
                sql = ", ".join(f'{new} AS "{c}"' for c, new in cols if new is not None)
                self.con.execute(f'CREATE OR REPLACE TABLE {n.relation} AS SELECT {sql} FROM base."{n.name}"')
            else:
                # dbt waits with a table until all tests on the tables in front of it have said yes
                if any(r in broken for r in n.reads) or stops and any(set(t.reads) <= self.front[n.name] for t, _ in self.tests if t.name in wrong):
                    broken[n.name] = "skipped"
                    continue
                try:
                    self.con.execute(f"CREATE OR REPLACE TABLE {n.relation} AS {self.sql[n.name]}")
                except duckdb.Error:
                    broken[n.name] = "error"
                    continue
            sums[n.name] = self._sums(n)
            ready = [(t, sql) for t, sql in waiting if set(t.reads) <= sums.keys()]
            waiting = [x for x in waiting if x not in ready]
            now = {t.name: self._rows_in(sql) for t, sql in ready}
            self.found |= now
            wrong |= {name for name, rows in now.items() if rows < 0 or rows and name not in self.only_warn} - self.before
        return sums, broken, wrong

    def _rows_in(self, sql: str) -> int:
        """What a test finds. -1: it can't run. For dbt that's an error, even if the test should only warn."""
        import duckdb
        try:
            return self.con.execute(f"SELECT count(*) FROM ({sql})").fetchone()[0]
        except duckdb.Error:
            return -1

    def _sums(self, n: Node) -> dict:
        """The number of rows (its name is empty), and for each column the sum of the hashes of its values. It doesn't depend on the order of the rows."""
        cols = [c for c, *_ in self.con.execute(f"DESCRIBE {n.relation}").fetchall() if not c.startswith("dbt_")]
        row = self.con.execute("SELECT count(*), " + ", ".join(f'sum(hash("{c}"))' for c in cols) + f" FROM {n.relation}").fetchone()
        return dict(zip(["", *cols], row))

    def ask(self, how: str, columns: list[tuple[str, str]]) -> dict | None:
        """how: 'gone' or 'other'. What happens to every table (error, skipped or other), which columns are different, and what the tests and the people say.
        None: the game has no other values for this type."""
        change = {c: None if how == "gone" else self.other(*c) for c in columns}
        if how == "other" and None in change.values():
            return None
        sums, broken, wrong = self.build(change)
        states: dict[str, str] = {**broken}
        cols: dict[str, list[str]] = {}
        for name, new in sums.items():
            old = self.usual[name]
            if self.all[name].kind != "source" and new != old:
                states[name] = "other"
                cols[name] = [c for c in old if c and new.get(c) != old[c]]
        for table, column in columns:
            cols.setdefault(table, []).append(column)
        tests = [n for n, _ in self.tests if n.name in wrong]
        warns = [n for n, _ in self.tests if n.name in self.only_warn and self.found.get(n.name, 0) > self.usually.get(n.name, 0)]         # more rows than without the change
        people = _feel(self.all, states)
        return {"states": states, "columns": cols, "tests": [n.name for n in tests], "warns": [n.name for n in warns], "guards": sorted({t for n in tests for t in n.reads}), "people": people,
                "says": self._explain(how, columns, states, tests, warns, people)}

    def _explain(self, how: str, columns: list[tuple[str, str]], states: dict[str, str], tests: list[Node], warns: list[Node], people: dict[str, str]) -> dict:
        owners = {p["id"]: p["owner"] for p in _people(self.all)}
        who = {k: list(dict.fromkeys(owners[i] for i, state in people.items() if state == k)) for k in ("old", "other")}
        name = _and([f"`{c}`" for _, c in columns])
        broken, left_out = [t for t, s in states.items() if s == "error"], sum(s == "skipped" for s in states.values())
        different = sum(s == "other" for s in states.values())
        what = "" if how == "gone" else next(x for x in (_other(c, self.columns[t][c]) for t, c in columns) if x)[1] + " "
        if broken:
            keep = f" {_and(who['old'])} {'keeps' if len(who['old']) == 1 else 'keep'} the old numbers until somebody repairs it." if who["old"] else ""
            return {"kind": "loud", "title": f"Loud: {_tables(len(broken) + left_out)} stop{'s' if len(broken) + left_out == 1 else ''}", "bad": True,
                    "text": f"dbt can't build {_and([f'`{b}`' for b in broken])}{f', and leaves out {_tables(left_out)} behind it' if left_out else ''}.{keep}"}
        if not states:
            unread = how == "gone" or not self.build({c: None for c in columns})[1]
            return {"kind": "nobody", "title": "Nobody notices", "bad": False, "text": what + (f"None of your models reads {name}. " + ("As far as dbt knows, it can go." if how == "gone" else "So nothing happens.") if unread
                                                                                              else f"Your models read {name}, and what they make of it is the same as before.")}
        late = f"{_and(who['other'])} {'has' if len(who['other']) == 1 else 'have'} other numbers"
        if tests:
            says = _and([said_by(t) for t in tests[:2]])
            stops = f", and dbt leaves out {_tables(left_out)}" if left_out else ""
            return {"kind": "caught", "title": "Your tests notice it", "bad": bool(who["other"]), "text": f"{what}{says} say{'s' if len(tests) == 1 else ''} no{stops}. "
                    + (f"But {late} already: the test comes after the table." if who["other"] else "Nobody gets a wrong number.")}
        quiet = f"dbt builds everything. {_and([said_by(t) for t in warns[:2]])} only warn{'s' if len(warns) == 1 else ''}, and that stops nothing. " if warns else "dbt is green, and no test says no. "
        return {"kind": "silent", "title": f"Silent: {_tables(different)} {'is' if different == 1 else 'are'} different", "bad": True,
                "text": what + quiet + (f"{late} and {'doesn' if len(who['other']) == 1 else 'don'}'t know it." if who["other"] else "No report reads these columns yet.")}


# ------------------------------------------------------------------ every column of the app's tables, once gone and once with other values

LOCK, KEPT = threading.Lock(), {}


def columns() -> dict:
    """For the last picture: Sam's three wishes, and the same for every single column."""
    try:
        all_ = nodes(manifest())
        with LOCK:
            key = [(f.stat().st_mtime_ns, f.stat().st_size) for f in (TARGET / "manifest.json", sqlgrade.WAREHOUSE) if f.exists()]
            if KEPT.get("key") != key:
                KEPT.update(key=key, answer=_columns(all_))
            return KEPT["answer"]
    except Off as exc:
        return {"error": str(exc).replace(", then run the checks again.", ". Then come back to this page.")}
    except Exception as exc:  # noqa: BLE001 - a picture must never stop the page
        return {"error": f"The game can't build your models: {(str(exc).strip() or type(exc).__name__).splitlines()[0]}"}


def _columns(all_: dict[str, Node]) -> dict:
    small = Copy(all_)
    out = []
    for name, cols in small.columns.items():
        if all_[name].kind == "source":
            # The columns with a _ in front come from the player's own pipeline, and Sam can't change them
            out.append({"name": name, "columns": [{"name": c, "gone": small.ask("gone", [(name, c)]), "other": small.ask("other", [(name, c)])} for c in cols if not c.startswith("_")]})
    sam = [{"label": label, **small.ask(how, [(f"raw.{t}", c) for t, c in cols])} for label, how, cols in SAM if all(c in small.columns.get(f"raw.{t}", {}) for t, c in cols)]
    return {**_map(all_), "sam": sam, "apps": out}
