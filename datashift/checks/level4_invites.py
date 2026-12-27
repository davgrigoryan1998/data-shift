"""The check of task 4.R: trees of invitations, circles, and groups of players who share devices.

It runs copies of the player's three files in the memory, on the game's own players. data/invites.duckdb is never opened."""
from __future__ import annotations

from collections import Counter

from .. import visits
from ..invites import CIRCLES, GROUPS, TREE, database, rows
from ..reports import Wrong
from ..sqlerrors import explain
from ..tools import friend_invites as data
from .base import Report

GAME = {"seed": 9, "players": 1200, "cast": True}
OTHER = {"seed": 4, "players": 400, "cast": False}


def tree_wrong(found: list[tuple], who: dict) -> str:
    right = {p: (top, level) for p, (top, level) in data.levels(who).items()}
    if not found:
        return "The view has no rows. The first query should find the players who weren't invited by anybody: `WHERE invited_by IS NULL`."
    times = Counter(p for _, p, _ in found)
    twice = next((p for p, n in times.items() if n > 1), None)
    if twice is not None:
        return f"Player {twice} is there {times[twice]} times. Everybody was invited by one player at most, so everybody belongs into the tree once."
    mine = {p: (top, level) for top, p, level in found}
    extra, lost = [p for p in mine if p not in right], [p for p in right if p not in mine]
    if extra:
        return f"Player {extra[0]} isn't below anybody who joined without a code. Does the first query start with `WHERE invited_by IS NULL`?"
    if len(mine) == sum(level == 0 for _, level in right.values()):
        return "Only the players at the top are there. Does the second query find the players who were invited by the last ones: `ON p.invited_by = f.player_id`?"
    if lost:
        deep = min(right[p][1] for p in lost)
        return f"{len(lost)} players are missing, the first of them on level {deep}. The query should go down until nobody is left, without a limit."
    if all(level == right[p][1] + 1 for p, (_, level) in mine.items()):
        return "All levels are too high by one. A player at the top is on level 0, and the friends that they invited are on level 1."
    if wrong := next((p for p, (_, level) in mine.items() if level != right[p][1]), None):
        return f"Player {wrong} should be on level {right[wrong][1]}, and your view says {mine[wrong][1]}. In every round, the level is one more than in the row above: `f.level + 1`."
    if wrong := next((p for p, (top, _) in mine.items() if top != right[p][0]), None):
        return f"The top of player {wrong} should be {right[wrong][0]}, and your view says {mine[wrong][0]}. The second query takes `f.top` along, so it stays the same all the way down."
    return ""


def circles_wrong(found: list[tuple], who: dict) -> str:
    right = data.circles(who)
    if not found:
        return "The view has no rows. At the end, you need the walks that have come back to their start: `WHERE now = start`."
    mine = {p: c for c, p in found}
    if len(found) != len(mine):
        return "Some players are there more than once. Everybody has one walk, and it reaches its start only once."
    extra, lost = [p for p in mine if p not in right], [p for p in right if p not in mine]
    if extra:
        return (f"Player {extra[0]} isn't part of a circle. " + ("They were only invited by somebody in one, and their own walk never comes back to them. " if extra[0] not in data.levels(who) else "They're in a normal tree. ")
                + "Keep only the walks where the last player is the first one again: `WHERE now = start`.")
    if lost:
        own = [p for p in lost if who[p] == p]
        return (f"Player {own[0]} is missing. They've entered their own code, and that's a circle, too, with only one player." if own else
                f"{len(lost)} players are missing, for example {lost[0]}. The walk has to go on until it comes to somebody who's already on the way, and you shouldn't stop it earlier.")
    if len(set(mine.values())) != len(set(right.values())) or any(mine[p] != right[p] for p in right):
        return "The right players are there, but `circle` isn't the same for all players of a circle. Take the smallest number on the way: `list_min(path)`."
    return ""


def groups_wrong(found: list[tuple], logins: list[tuple]) -> str:
    def big(of: dict) -> dict:                                   # somebody who's alone can be there or not
        n = Counter(of.values())
        return {p: g for p, g in of.items() if n[g] > 1}
    right = big(data.groups(logins))
    mine = {p: g for g, p in found}
    if len(found) != len(mine):
        return "Some players are in more than one group. At the end, everybody gets the smallest number that they can reach: `min(other)`, and `GROUP BY player_id`."
    mine = big(mine)
    if mine == right:
        return ""
    if mine == big(data.groups(logins, None)):
        n = max(Counter(mine.values()).values())
        return f"The biggest group has {n} players, because the tablet in the sports bar still connects them. Leave out devices with more than {data.MOST} players."
    if not mine:
        return "Nobody is in a group with somebody else. Do you join `logins` with itself, `ON b.device = a.device`?"
    if any(p not in right for p in mine):
        p = next(p for p in mine if p not in right)
        return f"Player {p} is in a group, but they don't share a device with anybody, except maybe one with more than {data.MOST} players."
    same = {tuple(sorted(p for p in right if right[p] == g)) for g in set(right.values())}
    if {tuple(sorted(p for p in mine if mine[p] == g)) for g in set(mine.values())} == same:
        return "The groups are right, but they need another name: `group_id` is the smallest player number in the group."
    if len(set(mine.values())) > len(set(right.values())):
        return "Some groups are cut into pieces. If A shares a device with B, and B with C, all three belong together. The second query has to go on from the last players: `ON p.player_id = r.other`."
    p = next((p for p in right if p not in mine), None)
    return f"Player {p} shares a device with somebody, but isn't in a group with them." if p else "The groups aren't right yet. Compare them with the picture in step 4."


FILES = {
    TREE: ("step 2", "The tree goes down to the last player, with the right levels", lambda found, who, _: tree_wrong(found, who)),
    CIRCLES: ("step 3", "Every circle is there, and only the players who are really in one", lambda found, who, _: circles_wrong(found, who)),
    GROUPS: ("step 4", "Players who share devices are in one group, also over several steps", lambda found, _, logins: groups_wrong(found, logins)),
}


def good(path: str) -> str:
    who, logins = data.make(**GAME)
    if path == TREE:
        level = data.levels(who)
        return f"{len(level):,} players, down to level {max(n for _, n in level.values())}"
    if path == CIRCLES:
        return f"{len(data.circles(who))} players in {len(set(data.circles(who).values()))} circles"
    n = Counter(data.groups(logins).values())
    return f"{sum(x > 1 for x in n.values())} groups, and the biggest one has {max(n.values())} players"


def _file(rep: Report, path: str, sql: str) -> None:
    label, wrong = FILES[path][1:]
    for players in (GAME, OTHER):
        try:
            with database(path, **players) as con:
                why = wrong(rows(con, path, sql), *data.make(**players))
        except Wrong as exc:
            rep.fail(f"`{path}` runs", str(exc), explain(sql, exc.error, lambda: exc.tables or {}) if exc.error else None)
            return
        if why:
            rep.fail(label, why if players is GAME else "With these players, it's right. But the game has other players, too, and there it isn't. Is there a number or a name in your file that only fits these? " + why)
            return
    rep.check(label, True, good(path))


def invites_check(ctx) -> Report:
    rep = Report()
    there = (visits.ROOT / data.FILE).is_file()
    rep.check("The invitations are there", there, "" if there else "Run `python -m datashift.tools.friend_invites` in the VS Code terminal, like in step 1.")
    for path, (step, *_) in FILES.items():
        try:
            text = visits.read(path)
        except Wrong as exc:
            rep.fail(f"Your file `{path}` is there", str(exc))
            continue
        is_file = (visits.ROOT / path).is_file()
        if rep.check(f"Your file `{path}` is there", bool(text), "" if text else "The file is empty. Did you save it?" if is_file else f"Create it like in {step}."):
            _file(rep, path, text)
    return rep
