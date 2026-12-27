"""Reads the player's own tables of task 5.N (the schema `promo`), for the picture in the guide and for the check.

It only reads. An accident isn't tried with an INSERT: the game reads the rules of the tables (keys, NOT NULL, CHECK) from the catalog of Postgres,
and works out if one of them would refuse the row. Only the condition of a CHECK is calculated by Postgres, in a SELECT with the values of the accident.
"""
from __future__ import annotations

from .checks.base import DatabaseError, connect, rows

# The tables of the task, in the order of the picture. `players` and `games` belong to the app: they're in the schema `public`.
TABLES = {
    "managers": ("manager_id", "name", "email"),
    "campaigns": ("campaign_id", "name", "manager_id"),
    "campaign_games": ("campaign_id", "game_id"),
    "bonuses": ("bonus_id", "player_id", "campaign_id", "amount", "given_on"),
}
# Where each column of the sheet lives in the end
HOMES = [("bonus_id", "bonuses", "bonus_id"), ("given_on", "bonuses", "given_on"), ("player_id", "bonuses", "player_id"), ("username", "players", "username"),
         ("campaign", "campaigns", "name"), ("manager", "managers", "name"), ("manager_email", "managers", "email"), ("games", "campaign_games", "game_id"), ("amount", "bonuses", "amount")]
# A column that says something about another thing. In one of the four tables, it would be a second copy.
COPIES = {"username", "country", "campaign", "campaign_name", "manager", "manager_name", "manager_email", "email", "games", "game", "game_name", "player", "player_name"}
POINTS_TO = {"managers": ("promo", "managers"), "campaigns": ("promo", "campaigns"), "games": ("public", "games"), "players": ("public", "players")}


def read(conn) -> dict:
    """{table: its columns and rules} for everything in the schema `promo`, and the names of the views under "views"."""
    kinds = dict(rows(conn, "SELECT c.relname, c.relkind::text FROM pg_class c WHERE c.relnamespace = to_regnamespace('promo') AND c.relkind IN ('r', 'p', 'v', 'm')"))
    out = {t: {"columns": [], "unique": [], "pk": [], "keys": [], "checks": []} for t, kind in kinds.items() if kind in "rp"}
    for table, name, kind, needed, own in rows(conn, """
            SELECT c.relname, a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull, a.attidentity::text
            FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid
            WHERE c.relnamespace = to_regnamespace('promo') AND c.relkind IN ('r', 'p') AND a.attnum > 0 AND NOT a.attisdropped
            ORDER BY c.relname, a.attnum"""):
        out[table]["columns"].append({"name": name, "type": kind, "needed": needed, "own": bool(own)})
    for table, kind, cols, schema, target, says in rows(conn, """
            SELECT c.relname, k.contype::text, ARRAY(SELECT a.attname::text FROM unnest(k.conkey) WITH ORDINALITY u(n, i) JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum = u.n ORDER BY u.i),
                   tn.nspname, t.relname, CASE WHEN k.contype = 'c' THEN pg_get_expr(k.conbin, k.conrelid) END
            FROM pg_constraint k JOIN pg_class c ON c.oid = k.conrelid LEFT JOIN pg_class t ON t.oid = k.confrelid LEFT JOIN pg_namespace tn ON tn.oid = t.relnamespace
            WHERE c.relnamespace = to_regnamespace('promo') AND k.contype IN ('p', 'u', 'f', 'c') ORDER BY c.relname, k.oid"""):
        if table not in out:
            continue
        if kind == "c":
            out[table]["checks"].append(says)
        elif kind == "f":
            out[table]["keys"].append({"columns": cols, "to": (schema, target)})
        else:
            out[table]["unique"].append(cols)
            if kind == "p":
                out[table]["pk"] = cols
    # A unique index without a constraint does the same, also one on lower(email). One with a WHERE only looks at some of the rows, so it doesn't count.
    for table, cols in rows(conn, """
            SELECT c.relname, ARRAY(SELECT DISTINCT a.attname::text FROM pg_depend d JOIN pg_attribute a ON a.attrelid = d.refobjid AND a.attnum = d.refobjsubid
                                    WHERE d.classid = 'pg_class'::regclass AND d.objid = i.indexrelid AND d.refobjid = c.oid AND d.refobjsubid > 0)
            FROM pg_index i JOIN pg_class c ON c.oid = i.indrelid
            WHERE c.relnamespace = to_regnamespace('promo') AND i.indisunique AND i.indisvalid AND i.indpred IS NULL
              AND NOT EXISTS (SELECT 1 FROM pg_constraint k WHERE k.conindid = i.indexrelid AND k.contype IN ('p', 'u'))"""):
        if table in out and cols:
            out[table]["unique"].append(cols)
    return {"tables": out, "views": [t for t, kind in kinds.items() if kind in "vm"]}


# ---------------------------------------------------------------- the eight accidents

def _twin(table: dict, same: set[str]) -> str | None:
    """Two rows with the same values in `same`, and other ones in all the other columns: which rule refuses the second row?"""
    cols = next((u for u in table["unique"] if set(u) <= same), None)
    return cols and f"`{'PRIMARY KEY' if cols == table['pk'] else 'UNIQUE'} ({', '.join(cols)})` says no."


def _column(table: dict, name: str) -> dict | None:
    return next((c for c in table["columns"] if c["name"] == name), None)


def _points(table: dict, column: str, to: str) -> str | None:
    """Why a row with a number that doesn't exist, or without one, gets into the table. None if both are refused."""
    refs = [k["to"] for k in table["keys"] if k["columns"] == [column]]
    if POINTS_TO[to] not in refs:
        elsewhere = refs and f" It points to `{refs[0][1]}`."
        return f"Nothing checks if `{column}` is in the table `{to}`.{elsewhere or ''}"
    if not (col := _column(table, column)) or not col["needed"]:
        return f"`{column}` can be empty. A foreign key only looks at values, and `NULL` isn't one."
    return None


def _refuses_amount(conn, table: dict, value) -> bool:
    if value is None:
        return bool((col := _column(table, "amount")) and col["needed"])
    for says in table["checks"]:
        row = ", ".join(f'{"%s" if c["name"] == "amount" else "NULL"}::{c["type"]} AS "{c["name"]}"' for c in table["columns"])
        try:
            if rows(conn, f'SELECT ({says.replace("%", "%%")}) IS FALSE FROM (SELECT {row}) AS bonuses', (value,))[0][0]:
                return True
        except Exception:  # noqa: BLE001 - a condition with something that the game can't calculate. Then it doesn't count
            continue
    return False


def accidents(conn, found: dict) -> list[dict]:
    """Eight things that must never happen. `state`: "sheet" (there's only the sheet for it, and it takes everything), "open" or "safe"."""
    t = found["tables"]

    def second_manager(c):
        return _twin(c, {"name"}), "Nothing says that a name can be there only once."

    def no_manager(c):
        why = _points(c, "manager_id", "managers")
        return not why and "`NOT NULL` and `REFERENCES` say no.", why

    def same_email(m):
        return _twin(m, {"email"}), "Nothing says that an email can be there only once."

    def same_game(g):
        return _twin(g, {"campaign_id", "game_id"}), "Nothing says that a pair can be there only once."

    def ghost_game(g):
        why = _points(g, "game_id", "games") or _points(g, "campaign_id", "campaigns")
        return not why and "Both `REFERENCES` say no.", why

    def ghost_player(b):
        why = _points(b, "player_id", "players")
        return not why and "`NOT NULL` and `REFERENCES` say no.", why

    def ghost_campaign(b):
        why = _points(b, "campaign_id", "campaigns")
        return not why and "`NOT NULL` and `REFERENCES` say no.", why

    def minus(b):
        gets_in = next((name for value, name in ((-50, "−€50"), (0, "€0"), (None, "An empty amount")) if not _refuses_amount(conn, b, value)), None)
        return not gets_in and "`CHECK` and `NOT NULL` say no.", f"{gets_in} gets in."

    out = []
    for key, table, title, tried in (
            ("manager", "campaigns", "One campaign, two managers", second_manager),
            ("nobody", "campaigns", "A campaign without a manager, or with one who doesn't exist", no_manager),
            ("email", "managers", "Two managers with the same email", same_email),
            ("pair", "campaign_games", "The same game twice in one campaign", same_game),
            ("game", "campaign_games", "A game or a campaign in the list that doesn't exist", ghost_game),
            ("player", "bonuses", "A bonus for a player who doesn't exist, or for nobody", ghost_player),
            ("campaign", "bonuses", "A bonus from a campaign that doesn't exist", ghost_campaign),
            ("minus", "bonuses", "A bonus of −€50", minus)):
        if table not in t:
            out.append({"id": key, "table": table, "title": title, "state": "sheet", "why": "The sheet takes it without a word."})
            continue
        safe, why = tried(t[table])
        out.append({"id": key, "table": table, "title": title, "state": "safe" if safe else "open", "why": safe or why})
    return out


def too_strict(found: dict) -> list[str]:
    """Ordinary things that the tables have to accept, and don't."""
    t, out = found["tables"], []
    for table, same, what in (("campaigns", {"manager_id"}, "a manager with two campaigns"), ("campaign_games", {"campaign_id"}, "a campaign with two games"),
                              ("campaign_games", {"game_id"}, "a game in two campaigns"), ("bonuses", {"player_id", "campaign_id"}, "a second bonus for the same player")):
        if table in t and (why := _twin(t[table], same)):
            out.append(f"`{table}` doesn't take {what}: {why}")
    return out


def copies(found: dict) -> list[str]:
    """Columns that say something about another thing, like `bonuses.username`."""
    return [f"`{t}.{c['name']}`" for t, own in TABLES.items() if t in found["tables"] for c in found["tables"][t]["columns"] if c["name"].lower() in COPIES - set(own)]


# ---------------------------------------------------------------- for the page

def _drawn(conn, found: dict) -> list[dict]:
    out = []
    twice = copies(found)
    for name in TABLES:
        if name in found["tables"]:
            t = found["tables"][name]
            to = {k["columns"][0]: k["to"][1] for k in t["keys"] if len(k["columns"]) == 1}
            out.append({"name": name, "app": False, "rows": rows(conn, f"SELECT count(*) FROM promo.{name}")[0][0], "columns": [
                {"name": c["name"], "key": c["name"] in t["pk"], "to": to.get(c["name"]), "copy": f"`{name}.{c['name']}`" in twice} for c in t["columns"]]})
    for name, shown in (("players", "username"), ("games", "name")):
        out.append({"name": name, "app": True, "rows": rows(conn, f"SELECT count(*) FROM public.{name}")[0][0],
                    "columns": [{"name": name[:-1] + "_id", "key": True, "to": None, "copy": False}, {"name": shown, "key": False, "to": None, "copy": False}]})
    return out


def picture() -> dict:
    """The sheet, the player's tables with their keys, and the accidents. `error` if the database doesn't answer."""
    try:
        with connect() as conn:
            found = read(conn)
            sheet = found["tables"].get("sheet")
            have = [c["name"] for c in sheet["columns"]] if sheet else []
            if not all(c in have for c, _, _ in HOMES):
                return {"error": "The sheet isn't in your database yet. Start with step 1."}
            n, *different = rows(conn, f"SELECT count(*), {', '.join(f'count(DISTINCT {c})' for c, _, _ in HOMES)} FROM promo.sheet")[0]
            tried = accidents(conn, found)
            has = lambda table, column: table == "players" or table in found["tables"] and _column(found["tables"][table], column) is not None        # noqa: E731
            return {"rows": n, "sheet": [{"name": c, "values": v, "home": table if has(table, column) else None} for (c, table, column), v in zip(HOMES, different)],
                    "tables": _drawn(conn, found), "accidents": tried, "strict": too_strict(found)}
    except DatabaseError as exc:
        return {"error": str(exc).split(". Is your database running?")[0] + ". Is it running?"}
    except Exception as exc:  # noqa: BLE001 - a picture must never stop the page
        return {"error": f"The game can't read your tables: {str(exc).strip().splitlines()[0]}"}
