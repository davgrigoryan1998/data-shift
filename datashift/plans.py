"""A query plan of PostgreSQL in plain words: the text of EXPLAIN (ANALYZE, BUFFERS), copied from DBeaver or psql.

Postgres writes a plan as a tree, and the step that starts stands at the bottom. Here, the steps come in the order in which they happen, and
each one says how many rows went in and how many came out. Below that stands what's slow, and why.

Every sentence has to be true for every plan. So if a step isn't in the list, the page shows its name and says nothing about it.
"""
from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field

NODE = re.compile(
    r"^(?P<pad>\s*)(?P<arrow>->\s+)?(?P<name>[A-Z][A-Za-z ]*?)(?: using (?P<index>\"[^\"]+\"|\S+))?(?: on (?P<table>\"[^\"]+\"|\S+)(?: (?P<alias>(?!\()\S+))?)?"
    r"\s+\(cost=[\d.]+\.\.[\d.]+ rows=(?P<guess>\d+) width=\d+\)"
    r"(?:\s+\((?:(?P<never>never executed)|actual (?:time=[\d.]+\.\.(?P<ms>[\d.]+) )?rows=(?P<rows>[\d.]+) loops=(?P<loops>\d+))\))?\s*$")
FACT = re.compile(r"^\s*(?P<name>[A-Z][A-Za-z /-]*): (?P<text>.*?)\s*$")
END = re.compile(r"^\s*(?:Planning:|Planning Time:|Execution Time:|JIT:|Settings:|Query Identifier:|Trigger )")
ASIDE = re.compile(r"^\s*(?:CTE \S+|(?:InitPlan|SubPlan) .*)\s*$")          # what follows is prepared for the step above it, and isn't one of its inputs
SMALL = 50              # pages. Nobody needs an index for a table like that


@dataclass
class Step:
    """One line with a cost, and the lines below it that belong to it."""
    name: str
    table: str
    index: str
    column: int                                     # where the line starts: this makes the tree
    guess: int                                      # rows that Postgres expected, for one loop
    rows: float | None                              # rows that came out, all loops together. None without ANALYZE
    loops: int
    ms: float | None
    facts: dict[str, str] = field(default_factory=dict)
    parts: list[Step] = field(default_factory=list)
    above: Step | None = None
    number: int = 0
    aside: bool = False

    def count(self, fact: str) -> int:
        found = re.match(r"[\d.]+", self.facts.get(fact, ""))
        return round(float(found[0])) if found else 0

    @property
    def kind(self) -> str:
        """The name without the words that only say how: Parallel Seq Scan is a Seq Scan, too."""
        return re.sub(r"^(?:Parallel |Partial |Finalize )+", "", self.name).replace(" Backward", "")

    @property
    def lost(self) -> int:
        """Rows that it read and threw away. Postgres writes the average of all loops."""
        return (self.count("Rows Removed by Filter") + self.count("Rows Removed by Index Recheck")) * self.loops

    @property
    def pages(self) -> int | None:
        """Pages that this step and everything below it read, from memory or from the disk."""
        text = self.facts.get("Buffers")
        if text is None:
            return None
        shared = re.search(r"shared((?: \w+=\d+)+)", text)
        return sum(int(n) for word, n in re.findall(r"(\w+)=(\d+)", shared[1]) if word in ("hit", "read")) if shared else 0

    @property
    def reads(self) -> bool:
        """It takes rows from a table or an index, and not from another step."""
        return self.kind in ("Seq Scan", "Index Scan", "Index Only Scan", "Bitmap Index Scan", "Bitmap Heap Scan", "Tid Scan", "Tid Range Scan")

    @property
    def own_pages(self) -> int | None:
        return None if self.pages is None else max(0, self.pages - sum(p.pages or 0 for p in self.parts))

    def order(self) -> Iterator[Step]:
        """The steps from the first one to the last one. A hash table has to be ready before the join can use it."""
        for part in sorted(self.parts, key=lambda p: p.kind != "Hash"):
            yield from part.order()
        yield self


def read(lines: list[str]) -> dict | None:
    """What the page shows, or None if this isn't a plan of Postgres.

    steps   in their order: name, on (table or index), text, `rows` that came out of `of` rows, pages, ms
    say     the most important thing first: tone (bad, good or tip), what, and fix
    pages, ms   of the whole query"""
    top, ms, flat = _tree(lines)
    if top is None:
        return None
    steps = list(top.order())
    if flat and any(re.search(r"Join|Nested Loop|Append|Hash$|CTE|BitmapAnd|BitmapOr", step.name) for step in steps):
        return {"steps": [], "pages": top.pages, "ms": ms, "real": top.rows is not None,
                "say": [_tone("tip", "The spaces at the start of the lines are missing, so nobody can see which steps belong together.", "Copy the plan again, straight from the result.")]}
    for i, step in enumerate(steps, 1):
        step.number = i
    return {"steps": [_show(step) for step in steps], "say": _say(top, steps), "pages": top.pages, "ms": ms, "real": top.rows is not None}


# ---------------------------------------------------------------- the tree

def _tree(lines: list[str]) -> tuple[Step | None, float | None, bool]:
    top, now, ended, ms, aside = None, None, False, None, False
    path: list[Step] = []
    lines = [line.strip()[1:-1].replace('""', '"') if re.match(r'^\s*".*"\s*$', line) else line for line in lines]      # a table copied as CSV
    arrows = {len(m["pad"]) for m in map(NODE.match, lines) if m and m["arrow"]}
    flat = arrows == {0}            # the spaces at the start are gone. Without a join, every step belongs to the one above it
    for n, line in enumerate(lines):
        m = NODE.match(line)
        if m and not ended:
            loops = int(m["loops"] or 1)
            step = Step(m["name"], (m["table"] or "").strip('"'), (m["index"] or "").strip('"'), (n if flat else len(m["pad"])) if m["arrow"] else -1,
                        int(m["guess"]), 0 if m["never"] else None if m["rows"] is None else float(m["rows"]) * loops, 0 if m["never"] else loops,
                        float(m["ms"]) * loops if m["ms"] else None)
            if step.kind.startswith("Bitmap Index Scan"):
                step.table, step.index = "", step.table        # Postgres writes "on", but what follows is the index
            if top is None:
                top = step
            elif not m["arrow"]:
                break               # a second plan. The first one is enough
            else:
                while path and path[-1].column >= step.column:
                    path.pop()
                step.above = path[-1] if path else top
                step.above.parts.append(step)
            path.append(step)
            now, step.aside, aside = step, aside, False
        elif END.match(line):
            ended = True
            if done := re.match(r"\s*Execution Time: ([\d.]+) ms", line):
                ms = float(done[1])
        elif ASIDE.match(line):
            aside = True
        elif now and not ended and (fact := FACT.match(line)):
            now.facts.setdefault(fact["name"], fact["text"])
    return top, ms, flat


# ---------------------------------------------------------------- one step

def _n(count: float, one: str = "row", many: str = "") -> str:
    count = round(count)
    return f"{count:,} {one if count == 1 else many or one + 's'}"


def _short(text: str, most: int = 90) -> str:
    """A condition the way a person would write it: without the outer brackets and the types."""
    text = re.sub(r"'(-?[\d.]+)'::(?:numeric|integer|bigint|double precision|real)", r"\1", text)
    text = re.sub(r"('(?:[^']|'')*')::[a-z][a-z ]*(?:\[\])?", r"\1", text)
    text = re.sub(r"\((\w+)\)::text", r"\1", text)
    while text.startswith("(") and _closes(text) == len(text) - 1:
        text = text[1:-1]
    text = text.replace("`", "'")
    return text if len(text) <= most else text[:most].rstrip() + " …"


def _closes(text: str) -> int:
    """Where the bracket at the start is closed again."""
    depth, quoted = 0, False
    for i, c in enumerate(text):
        if c == "'":
            quoted = not quoted
        elif not quoted:
            depth += (c == "(") - (c == ")")
            if depth == 0:
                return i
    return -1


def _keys(step: Step, fact: str) -> str:
    out = []
    for key in re.split(r",(?![^()]*\))", step.facts.get(fact, "")):
        what, way = re.fullmatch(r"(.*?)((?: DESC| NULLS \w+)*)", key.strip()).groups()
        if what:
            out.append(f"`{_short(what, 50)}{way}`")            # (count(*)) DESC is count(*) DESC
    return ", ".join(out)


def _text(step: Step) -> str:
    """What this step does. Empty if the game doesn't know it."""
    kind, table, index = step.kind, f"`{step.table}`", f"`{step.index}`"
    first = [p.number for p in step.parts]
    if kind == "Seq Scan":
        return f"Reads the table {table} from the first page to the last one." if not _stopped(step) else f"Reads the table {table} from its first page, until there are enough rows."
    if kind == "Index Scan":
        way = ", from the end to the start" if "Backward" in step.name else ""
        return f"Follows the index {index}{way}, and takes each row that it finds there from the table {table}."
    if kind == "Index Only Scan":
        extra = step.count("Heap Fetches")
        return f"Finds everything in the index {index}. It doesn't need the table" + (f", except for {_n(extra)} that changed not long ago." if extra else ".")
    if kind == "Bitmap Index Scan":
        return f"Looks up in the index {index} on which pages the rows are, and writes a list."
    if kind == "Bitmap Heap Scan":
        return f"Reads only the pages of the table {table} that are on the list."
    if kind in ("Tid Range Scan", "Tid Scan"):
        return f"Reads only some pages of the table {table}. The query names them itself."
    if kind == "Sort":
        return f"Sorts the rows by {_keys(step, 'Sort Key')}."
    if kind == "Incremental Sort":
        return f"The rows are already sorted by {_keys(step, 'Presorted Key')}. It only sorts the rest."
    if kind == "Limit":
        return "Stops as soon as there are enough rows."
    if kind == "Aggregate":
        return "Puts all rows together into one result, for example a count or a sum."
    if kind in ("HashAggregate", "GroupAggregate", "MixedAggregate"):
        return f"Makes one group for each value of {_keys(step, 'Group Key')}." if "Group Key" in step.facts else "Makes the groups."
    if kind == "Hash":
        return "Puts the rows into a table in memory, so the join finds each one at once."
    if re.fullmatch(r"Hash (?:\w+ )*Join", kind) and len(first) == 2:
        return f"Joins the rows of step {first[0]} and step {first[1]}, where {_where(step, 'Hash Cond')}."
    if re.fullmatch(r"Merge (?:\w+ )*Join", kind) and len(first) == 2:
        return f"Joins step {first[0]} and step {first[1]}. Both are sorted, so it goes through them side by side."
    if re.fullmatch(r"Nested Loop(?: \w+)*", kind) and len(first) == 2:
        return f"Joins step {first[0]} and step {first[1]}: for each row of step {first[0]}, step {first[1]} runs once."
    if kind in ("Gather", "Gather Merge"):
        return f"Collects the rows. {_n(step.count('Workers Launched') or step.count('Workers Planned'), 'helper')} worked on them at the same time."
    if kind == "WindowAgg":
        return "Calculates the window functions, the ones with `OVER`."
    return {
        "Unique": "Throws out rows that are there twice.",
        "Materialize": "Keeps the rows in memory, because somebody needs them more than once.",
        "Memoize": "Remembers the last answers, so the same question doesn't run twice.",
        "Append": "Puts the rows of its parts one below the other.",
        "CTE Scan": "Reads the result of a `WITH` step.",
        "Subquery Scan": "Reads the result of the query inside.",
        "Result": "Returns values without reading a table.",
        "Insert": "Writes the new rows into the table.",
        "Update": "Changes the rows in the table.",
        "Delete": "Deletes the rows from the table.",
    }.get(kind, "")


def _where(step: Step, fact: str) -> str:
    return f"`{_short(step.facts[fact])}`" if fact in step.facts else "the keys are the same"


def _show(step: Step) -> dict:
    rows, inputs = step.rows, [p for p in step.parts if not p.aside]
    of = None if rows is None else rows + step.lost if step.reads or not inputs else max(inputs[0].rows or 0, rows) if len(inputs) == 1 else None
    keeps = {"Index Cond": "It looks for", "Recheck Cond": "", "TID Cond": "", "Filter": "It keeps rows where"}
    conditions = [f"{word} `{_short(step.facts[fact])}`." for fact, word in keeps.items() if word and fact in step.facts]
    return {"name": step.name, "on": step.table or step.index, "text": " ".join(x for x in (_text(step), *conditions) if x), "rows": None if rows is None else round(rows),
            "of": None if of is None else round(of), "guess": step.guess, "pages": step.own_pages if step.reads else None, "loops": step.loops, "ms": step.ms}


# ---------------------------------------------------------------- what's slow, and why

def _say(top: Step, steps: list[Step]) -> list[dict]:
    out = []
    for step in steps:
        if step.kind == "Seq Scan":
            out += _seq_scan(step)
        elif step.kind in ("Index Scan", "Index Only Scan", "Bitmap Heap Scan"):
            out += _index_scan(step)
        elif step.kind in ("Sort", "Incremental Sort") and "Disk:" in step.facts.get("Sort Method", ""):
            size = int(re.search(r"Disk: (\d+)", step.facts["Sort Method"])[1])
            out.append(_tone("bad", f"Step {step.number} had too little memory for the sort, so it wrote {size / 1024:,.0f} MB to the disk.",
                             "Sort fewer rows or fewer columns. Or give this query more memory: `SET work_mem = '64MB';`"))
    whole = [s for s in steps if s.kind == "Seq Scan" and s.rows and "Filter" not in s.facts and not _stopped(s)]
    if not out and whole:
        out.append(_whole(max(whole, key=lambda s: s.rows)))
    out += _guesses(steps)
    if top.rows is None:
        danger = any(s.kind in ("Insert", "Update", "Delete", "Merge", "ModifyTable") for s in steps)
        out.insert(0, _tone("tip", "This is only what Postgres expects. It hasn't run the query.",
                            "`ANALYZE` would really run it and change your data, so leave it out here." if danger else
                            "Write `EXPLAIN (ANALYZE, BUFFERS)` in front of the query. Then you see real rows, pages and times."))
    out.sort(key=lambda s: ("bad", "tip", "good").index(s["tone"]))
    return out[:3]


def _tone(tone: str, what: str, fix: str = "") -> dict:
    return {"tone": tone, "what": what, "fix": fix}


def _stopped(step: Step) -> bool:
    """Nobody needs all of its rows, because a LIMIT further up stops it. A sort or a group has to see every row first."""
    up = step.above
    while up and up.kind not in ("Sort", "Incremental Sort", "Hash", "Aggregate", "HashAggregate", "GroupAggregate", "Bitmap Heap Scan"):
        if up.kind == "Limit":
            return True
        up = up.above
    return False


def _size(step: Step) -> str:
    return (f"{_n(step.own_pages, 'page')}, " if step.own_pages is not None else "") + _n(step.rows + step.lost)


def _whole(step: Step) -> dict:
    """A table without a filter. That's often right, and sometimes there's a shorter way."""
    return _tone("tip", f"Postgres reads the whole table `{step.table}` ({_size(step)}), because there's no filter on it.",
                 "If you only need its newest or biggest value (`max`), an index on that column has it at its end." if step.above and step.above.kind == "Aggregate" else "")


def _seq_scan(step: Step) -> list[dict]:
    if step.rows is None or not step.loops:
        return []
    table, kept, seen = f"`{step.table}`", step.rows, step.rows + step.lost
    filtered, pages = step.facts.get("Filter"), step.own_pages
    small = pages / step.loops <= SMALL if pages is not None else seen / step.loops < 2000
    if step.loops > 20 and "Parallel" not in step.name and not small:
        return [_tone("bad", f"Step {step.number} reads the table {table} {step.loops:,} times, once for each row of the other side.", "An index on the column of the join would take it straight to the rows.")]
    if small:
        return [_tone("good", f"The table {table} is small, so reading all of it is the fastest way.")] if filtered else []
    size = _size(step)
    if not filtered:
        return [_tone("bad", f"Postgres needs only the first rows, but it has to sort the whole table {table} to find them ({size}).",
                      "An index is already sorted. If it starts with the column of the `ORDER BY`, Postgres can stop after a few rows.")] if _first_ones(step) else []
    share = kept / seen if seen else 0
    if share > 0.3:
        return [_tone("good", f"The query needs {share:.0%} of the table {table}. For so many rows, reading everything is usually the fastest way, and an index would hardly help.")]
    keeps = f"keeps {_n(kept)}" if kept else "keeps none of them"
    what = f"Postgres reads the table {table} ({size}) and {keeps}."
    if share > 0.05:
        return [_tone("tip", what, "That's in the middle: an index may help, or not. Try it, and measure.")]
    return [_tone("bad", what, _advice(filtered))]


def _advice(condition: str) -> str:
    """Can an index help with this filter?"""
    plain, changed, odd = [], [], []
    for left, sign, right in _conditions(condition):
        name = re.fullmatch(r"\(*(?:\w+\.)?(\w+|\"[^\"]+\")\)*(?:::(?:text|character varying|bpchar))?\)*", left)
        if sign in ("<>", "!~~", "!~~*", "IS NOT NULL"):
            odd.append(left)
        elif sign in ("~~", "~~*", "~", "~*") and (sign != "~~" or re.match(r"'[%_]", right)):
            odd.append(left)
        elif name:
            plain.append(name[1])
        elif re.search(r"\w", left):
            changed.append(left)
    if " OR " in condition and not (plain or changed or odd):
        return "With an `OR`, each side needs an index of its own. Without both of them, Postgres has to read everything."
    if plain:
        return "An index that starts with a column of this filter could take Postgres straight to these rows."
    if changed:
        return f"The filter calculates something from the column first: `{_short(changed[0], 60)}`. A normal index knows only the column itself. So compare the column directly, for example with a start and an end. If that isn't possible, like with `lower(name)`, create an index on exactly this calculation."
    if odd:
        return "A normal index can't help with a filter like this one. It finds values, or the start of a text, but not \"everything except\" or a word in the middle."
    return "Look at the filter: could an index take Postgres straight to these rows?"


def _conditions(text: str) -> Iterator[tuple[str, str, str]]:
    """The parts of `((a = 1) AND (b > 2))`: left side, sign and right side. With an OR, an index has to know every part, so only AND counts."""
    text = text.strip()
    while text.startswith("(") and _closes(text) == len(text) - 1:
        text = text[1:-1].strip()
    parts, depth, quoted, start, i = [], 0, False, 0, 0
    while i < len(text):
        c = text[i]
        if c == "'":
            quoted = not quoted
        elif not quoted:
            depth += (c == "(") - (c == ")")
            if depth == 0 and text.startswith(" AND ", i):
                parts.append(text[start:i])
                start = i = i + 5
                continue
            if depth == 0 and text.startswith(" OR ", i):
                return
        i += 1
    parts.append(text[start:])
    if len(parts) > 1:
        for part in parts:
            yield from _conditions(part)
        return
    depth, quoted = 0, False
    for i, c in enumerate(text):
        if c == "'":
            quoted = not quoted
        elif not quoted:
            depth += (c == "(") - (c == ")")
            if depth == 0 and (sign := re.match(r" (<>|<=|>=|=|<|>|!~~\*?|~~\*?|~\*?|IS NOT NULL|IS NULL)(?: |$)", text[i:])):
                yield text[:i], sign[1], text[i + len(sign[0]):]
                return


def _first_ones(step: Step) -> bool:
    """Only the first rows of a sorted table are needed: ORDER BY with a LIMIT."""
    way = []
    while (step := step.above) and step.kind in ("Sort", "Gather", "Gather Merge", "Limit"):
        way.append(step.kind)
    return "Sort" in way and way[-1] == "Limit"


def _index_scan(step: Step) -> list[dict]:
    if step.rows is None or not step.loops:
        return []
    seen, table = step.rows + step.lost, f"`{step.table}`"
    index = step.index or next((p.index for p in step.order() if p.index), "")
    name = f"the index `{index}`" if index else "the index"
    if step.lost > 100 and step.lost > step.rows * 10 and "Filter" in step.facts:
        return [_tone("bad", f"Through {name}, Postgres takes {_n(seen)} from {table}, and then throws {_n(step.lost)} away.",
                      f"The index doesn't know everything that the query asks for: `{_short(step.facts['Filter'])}`. An index with that column could be better.")]
    pages = sum(p.own_pages or 0 for p in step.order()) if step.pages is not None else None
    if step.loops > 100:
        return [_tone("tip", f"One look into {name} is fast, but step {step.number} runs {step.loops:,} times" + (f" and reads {_n(pages, 'page')} in all." if pages else "."),
                      "If the other side of the join had fewer rows, it would run less often.")]
    return [_tone("good", f"{name[0].upper()}{name[1:]} takes Postgres straight to the rows" + (f": it reads {_n(pages, 'page')} for {_n(step.rows)}." if pages else "."))]


def _guesses(steps: list[Step]) -> list[dict]:
    """The number of rows that Postgres expected was far away from the truth. Then it may have chosen the wrong way."""
    for step in steps:
        if step.table and step.rows is not None and step.loops and not _stopped(step):
            real, guess = step.rows / step.loops, step.guess
            if max(real, guess) >= 1000 and max(real, guess) > 10 * max(min(real, guess), 1):
                return [_tone("tip", f"In step {step.number}, Postgres expected {_n(guess)}, but there were {round(real):,}. It plans with old numbers, or with none.",
                              f"`ANALYZE {step.table};` counts again. Postgres also does it by itself, about a minute after many rows have changed.")]
    return []
