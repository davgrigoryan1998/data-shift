"""Runs the player's three files of task 4.R (tree, circles, groups): for the two pictures in the guide, and for the check.

Like visits.py: the game makes its own copy of the tables in the memory, so it never opens data/invites.duckdb.
"""
from __future__ import annotations

from contextlib import contextmanager
from functools import lru_cache

from .reports import Wrong, sandbox
from .tools import friend_invites as data
from .visits import ask, in_words, make_view, read

TREE, CIRCLES, GROUPS = "sql/4.R_tree.sql", "sql/4.R_circles.sql", "sql/4.R_groups.sql"
VIEWS = {TREE: ("tree", ("top", "player_id", "level")), CIRCLES: ("circles", ("circle", "player_id")), GROUPS: ("device_groups", ("group_id", "player_id"))}
ENDLESS = {
    TREE: "The second query has to look for the players **below** the last ones: `ON p.invited_by = f.player_id`.",
    CIRCLES: "`WHERE NOT list_contains(w.path, w.now)` stops the walk at a player who's already on the way.",
    GROUPS: "Between the two queries, it needs `UNION` and not `UNION ALL`. Then a pair that's already there isn't new, and the query can end.",
}


@contextmanager
def database(path: str, **players):
    """The tables in the memory. If the player's file goes round in circles, the message says how to stop it."""
    try:
        with sandbox(lambda con: data.fill(con, **players)) as con:
            yield con
    except Wrong as exc:
        if exc.error or "wasn't finished" not in str(exc):
            raise
        raise Wrong(f"The query never ends, so the game stopped it after a few seconds. {ENDLESS[path]}") from None


def rows(con, path: str, sql: str) -> list[tuple]:
    """Runs one of the files, and gives the rows of its view: all of them numbers, or None."""
    view, columns = VIEWS[path]
    make_view(con, path, sql, view, columns)
    return ask(con, f"SELECT {', '.join(f'CAST({c} AS BIGINT)' for c in columns)} FROM {view} ORDER BY ALL LIMIT 200000")


@lru_cache(maxsize=16)
def shown(path: str, sql: str | None) -> dict:
    """What a file says about the players in the picture: {"mine": {player: [what stands in their rows]}, "error": text}"""
    if not sql:
        return {"mine": None, "error": None}
    cast = {*data.RING, *data.FAMILY, *data.GUEST} if path == GROUPS else {*data.TREE, *data.ROUND}
    try:
        with database(path) as con:
            found = rows(con, path, sql)
    except Wrong as exc:
        return {"mine": None, "error": in_words(path, sql, exc).replace("**", "")}
    mine: dict[int, list] = {p: [] for p in sorted(cast)}
    for row in found:
        player, says = (row[1], row[2]) if path == TREE else (row[1], row[0])
        if player in mine and len(mine[player]) < 3:
            mine[player].append(says)
    return {"mine": mine, "error": None}


def picture() -> dict:
    """For the page: who invited whom, who shares a device, what's right, and what the player's files say about it now."""
    who, logins = data.make(9, 1200)
    level, circle, group = data.levels(who), data.circles(who), data.groups(logins)
    out = {"by": {**data.TREE, **data.ROUND}, "devices": {d: list(p) for d, p in data.DEVICES.items()}, "tablet": data.TABLET,
           "right": {"tree": {p: level[p][1] for p in data.TREE}, "circles": {p: circle[p] for p in data.ROUND if p in circle},
                     "groups": {p: group.get(p, p) for p in (*data.RING, *data.FAMILY, *data.GUEST)}}}
    for name, path in (("tree", TREE), ("circles", CIRCLES), ("groups", GROUPS)):
        try:
            out[name] = {"file": path, **shown(path, read(path))}
        except Wrong as exc:
            out[name] = {"file": path, "mine": None, "error": str(exc)}
    return out
