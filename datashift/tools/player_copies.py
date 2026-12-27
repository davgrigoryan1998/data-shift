"""Writes what task 8.F needs: `python -m datashift.tools.player_copies`

data/forget: the same players in many places. The app, the warehouse, a copy of every day in the lake, the support tickets, two exports, and a backup.
The player's script has to forget somebody in all of them, and to keep the payments, because the law wants that.

`python -m datashift.tools.player_copies restore` puts the app's backup back, and then the night's load runs. So whoever was forgotten is there again.

All of them are made up. The German phone numbers belong to the ones that are kept free for films. `World` also makes other players, for the check.
"""
from __future__ import annotations

import csv
import hashlib
import io
import random
import shutil
import sys
import tempfile
from collections import Counter
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from ..paths import ROOT

FOLDER = "data/forget"
APP, WAREHOUSE, BACKUP = "app.duckdb", "warehouse.duckdb", "backup/app_2026-12-01.duckdb"
SNAPSHOTS, TICKETS = "lake/players", "lake/tickets/2026-11.parquet"
NEWSLETTER, PARTNER, LIST = "exports/newsletter.csv", "exports/ad_partner.csv", "forgotten.csv"
DAYS = [date(2026, 11, 29), date(2026, 11, 30), date(2026, 12, 1)]
AFTER = date(2026, 12, 2)               # the night after the backup came back

PLAYERS = {"player_id": "INTEGER", "username": "VARCHAR", "email": "VARCHAR", "phone": "VARCHAR", "birth_date": "DATE", "city": "VARCHAR",
           "country": "VARCHAR", "registered_on": "DATE"}
PERSONAL = ("username", "email", "phone", "birth_date", "city")
TABLES = {
    "players": PLAYERS,
    "payments": {"payment_id": "INTEGER", "player_id": "INTEGER", "kind": "VARCHAR", "euros": "INTEGER", "paid_on": "DATE"},
    "best_players": {"player_id": "INTEGER", "username": "VARCHAR", "paid_in": "INTEGER"},
    "tickets": {"ticket_id": "INTEGER", "player_id": "INTEGER", "written_on": "DATE", "text": "VARCHAR"},
    "newsletter": {"email": "VARCHAR", "country": "VARCHAR", "opened": "INTEGER"},
    "ad_partner": {"email_md5": "VARCHAR", "country": "VARCHAR", "bets": "INTEGER"},
}
CITIES = {"DE": ("+49", "Leipzig Bremen Dresden Mainz"), "FI": ("+358", "Tampere Turku Oulu Espoo"), "MT": ("+356", "Valletta Sliema Mosta Gzira"),
          "IE": ("+353", "Cork Galway Dublin Sligo")}
FIRST = "Aino Bruno Clara Dario Elena Felix Greta Hugo Iris Jakob Katri Liam Marta Niall Olga Pavel Rosa Sean Tilda Ugo Vera Wilma Yannis Zoe".split()
LAST = "Abela Brandt Camilleri Doyle Ekholm Farrugia Gruber Heikkila Ivers Jansen Kelly Laine Moroney Nieminen Oswald Pfeiffer Quinn Rautio Schulz Tabone Ullmann Virtanen Walsh Zammit".split()

# Two who write to Playline, and the people around them. player: (first name, username, email, phone, born, city, country)
NINA, TUOMAS = 4217, 2086
CAST = {
    NINA: ("ninab", "nina.berger@example.com", "+49 17604069012", date(1991, 5, 14), "Leipzig", "DE"),
    TUOMAS: ("t_lehto", "tuomas.lehto@example.com", None, date(1984, 9, 2), "Tampere", "FI"),
    3088: ("janina_b", "janina.berger@example.com", "+49 17604069045", date(1987, 1, 30), "Bremen", "DE"),          # her address ends like Nina's
    1902: ("nb1902", "nina-berger@example.com", "+49 17604069078", date(1996, 11, 8), "Mainz", "DE"),               # in a regular expression, a dot is any sign
}
STORY = [
    (NINA, "Hello, this is Nina Berger from Leipzig, born on 14 May 1991. My new phone number is +49 176 04069012."),
    (NINA, "Please delete my account and everything that you know about me. Nina Berger"),
    (2750, "My flatmate nina.berger@example.com plays on the same laptop as I do. Is that a problem?"),
    (None, "I don't have an account. Please call my friend back, on 0176-040 690 12. The app has locked her out."),
    (3088, "Please write to janina.berger@example.com, and not to my old address."),
    (1902, "I've never got the mail with the code. My address is nina-berger@example.com."),
    (2751, "My bet 5176040690127 is still open, and the match ended yesterday."),                                     # Nina's number is in the middle of this one
    (TUOMAS, "My name is Tuomas Lehto. I stop playing. Please close my account and delete my data."),
    (2752, "Tuomas.Lehto@example.com has invited me, but he hasn't got his bonus yet."),
]
# The same traps with other people, for the check
OTHER_A, OTHER_B = 701, 812
OTHER_CAST = {
    OTHER_A: ("elif_k", "elif+casino@example.com", "+49 17604069033", date(1993, 3, 21), "Dresden", "DE"),
    OTHER_B: ("ror", "Rory.Moroney@example.com", None, date(1979, 12, 5), "Galway", "IE"),
    703: ("dory", "dorory.moroney@example.com", "+353 555010203", date(1990, 6, 6), "Cork", "IE"),
}
OTHER_STORY = [
    (OTHER_A, "This is Elif Kaya. I was born on 21 March 1993, and I live in Dresden. Is that enough for the check?"),
    (704, "Is ELIF+casino@example.com really one of your people? She has called me from 4917604069033."),
    (None, "Somebody with the number 0176 04069033 says that I've won. Is that true?"),
    (703, "Please write to dorory.moroney@example.com only."),
    (705, "The number of my bet is 9176040690331."),
    (OTHER_B, "Rory here, from Galway. Goodbye, and please delete everything."),
    (706, "I know him, his address is rory.moroney@example.com."),
]
ASKS = ["How long does a withdrawal take?", "The app closes when I open the live page.", "Why is my bonus smaller than last week?", "I can't find the game with the pirates any more.",
        "My deposit was taken twice. Please look at it.", "Can I change the language of the app?", "The match was cancelled. What happens to my bet?", "Thank you for the quick help!"]


class World(NamedTuple):
    """Everything as it was before somebody was forgotten."""
    players: list[tuple]
    payments: list[tuple]
    best_players: list[tuple]
    tickets: list[tuple]
    newsletter: list[tuple]
    ad_partner: list[tuple]

    @property
    def people(self) -> dict[int, dict]:
        return {row[0]: dict(zip(PLAYERS, row)) for row in self.players}


def md5(email: str) -> str:
    return hashlib.md5(email.lower().encode()).hexdigest()


@lru_cache(maxsize=4)
def world(seed: int = 8, players: int = 3000, other: bool = False) -> World:
    rnd = random.Random(seed)
    cast, story = (OTHER_CAST, OTHER_STORY) if other else (CAST, STORY)
    start = date(2025, 1, 1)
    who = dict(cast)
    for n, p in enumerate(range(1000, 1000 + players * 2, 2) if not other else range(704, 704 + players)):
        if p in who:
            continue
        first, last, country = rnd.choice(FIRST), rnd.choice(LAST), rnd.choice(list(CITIES))
        code, cities = CITIES[country]
        name = f"{first}{rnd.choice(('.', '_', ''))}{last}".lower()
        who[p] = (f"{first.lower()}{p}", f"{name}{n}@example.com", f"{code} 555{rnd.randrange(10 ** 6):06}" if rnd.random() < 0.85 else None,
                  date(1950, 1, 1) + timedelta(days=rnd.randrange(20000)), rnd.choice(cities.split()), country)
    for p in {p for p, _ in story if p and p not in who}:
        who[p] = (f"player{p}", f"player{p}@example.com", None, date(1988, 8, 8), "Cork", "IE")
    ids = sorted(who)
    # Most have joined long ago. The last three days bring a few new ones, so the three copies in the lake aren't the same
    joined = {p: DAYS[rnd.randrange(3)] if p not in cast and rnd.random() < 0.01 else start + timedelta(days=rnd.randrange(690)) for p in ids}
    rows = [(p, *who[p], joined[p]) for p in ids]

    payments, paid = [], Counter()
    for p in ids:
        for _ in range(5 if p in cast else rnd.choice((0, 1, 2, 3, 5))):
            kind, euros = rnd.choice((("deposit", rnd.choice((10, 20, 50, 100))), ("deposit", rnd.choice((10, 20, 50))), ("withdrawal", rnd.choice((15, 40, 75)))))
            payments.append((p, kind, euros, max(joined[p], date(2026, 1, 1)) + timedelta(days=rnd.randrange(300))))
            paid[p] += euros if kind == "deposit" else 0
    for p in [p for p in cast if p in (NINA, TUOMAS, OTHER_A, OTHER_B)]:
        payments.append((p, "deposit", 900 + p % 100, date(2026, 6, 20)))
        paid[p] += 900 + p % 100
    payments = [(50001 + n, p, kind, euros, min(day, date(2026, 11, 28))) for n, (p, kind, euros, day) in enumerate(sorted(payments, key=lambda x: (x[3], x[0])))]
    best = [(p, who[p][0], euros) for p, euros in sorted(paid.items(), key=lambda x: (-x[1], x[0]))[:100]]

    tickets = []
    for _ in range(players // 5):
        p = rnd.choice(ids)
        text = rnd.choice(ASKS)
        if rnd.random() < 0.2:
            text += f" Please write to {who[p][1]}."
        tickets.append((None if rnd.random() < 0.12 else p if p not in cast else None, text))
    for n, entry in enumerate(story):
        tickets.insert((n + 1) * len(tickets) // (len(story) + 1), entry)
    tickets = [(7001 + n, p, date(2026, 11, 1) + timedelta(days=n * 28 // len(tickets)), text) for n, (p, text) in enumerate(tickets)]

    has = [p for p in ids if p in cast or rnd.random() < 0.5]
    letters = [(who[p][1].title() if p in cast or rnd.random() < 0.3 else who[p][1], who[p][5], rnd.randrange(12)) for p in has]
    partner = [(md5(who[p][1]), who[p][5], rnd.randrange(1, 90)) for p in ids if p in cast or rnd.random() < 0.4]
    return World(rows, payments, best, tickets, letters, sorted(partner))


# ------------------------------------------------------------------ write

def _table(con, name: str, columns: dict[str, str], rows: list[tuple]) -> None:
    """A table from a list. By way of a CSV file, because that's a hundred times faster than one row after the other."""
    con.execute(f"CREATE OR REPLACE TABLE {name} ({', '.join(f'{c} {t}' for c, t in columns.items())})")
    text = io.StringIO(newline="")
    csv.writer(text).writerows(rows)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "rows.csv"
        path.write_text(text.getvalue(), encoding="utf-8", newline="")
        con.execute(f"COPY {name} FROM '{path.as_posix()}' (FORMAT csv, HEADER false)")


def _snapshot(con, table: str, folder: Path, day: date) -> None:
    con.execute(f"COPY (SELECT * FROM {table} WHERE registered_on <= DATE '{day}' ORDER BY player_id) TO '{(folder / SNAPSHOTS / f'{day}.parquet').as_posix()}'")


def write(folder: Path, w: World) -> None:
    """All copies, as they were on the morning of the 2nd of December. `folder` is empty."""
    import duckdb
    for name in (SNAPSHOTS, Path(TICKETS).parent, Path(NEWSLETTER).parent, Path(BACKUP).parent):
        (folder / name).mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(folder / APP)) as con:
        _table(con, "players", TABLES["players"], w.players)
        _table(con, "payments", TABLES["payments"], w.payments)
    shutil.copyfile(folder / APP, folder / BACKUP)
    with duckdb.connect(str(folder / WAREHOUSE)) as con:
        con.execute("CREATE SCHEMA raw; CREATE SCHEMA marts")
        _table(con, "raw.players", TABLES["players"], w.players)
        _table(con, "marts.best_players", TABLES["best_players"], w.best_players)
        for day in DAYS:
            _snapshot(con, "raw.players", folder, day)
    with duckdb.connect() as con:
        for name, path in (("tickets", TICKETS), ("newsletter", NEWSLETTER), ("ad_partner", PARTNER)):
            _table(con, name, TABLES[name], getattr(w, name))
            con.execute(f"COPY {name} TO '{(folder / path).as_posix()}'" + (" (HEADER)" if path.endswith(".csv") else ""))


def restore(folder: Path) -> None:
    """The backup is the app again. Then the night's load copies the players into the warehouse and into the lake, like every night."""
    import duckdb
    part = folder / (APP + ".part")
    shutil.copyfile(folder / BACKUP, part)
    try:
        part.replace(folder / APP)
        (folder / (APP + ".wal")).unlink(missing_ok=True)
    except PermissionError:
        part.unlink()
        raise
    with duckdb.connect(str(folder / WAREHOUSE)) as con:
        con.execute(f"ATTACH '{(folder / APP).as_posix()}' AS app (READ_ONLY)")
        con.execute("CREATE OR REPLACE TABLE raw.players AS FROM app.players")
        con.execute("""CREATE OR REPLACE TABLE marts.best_players AS
            SELECT p.player_id, p.username, CAST(sum(x.euros) AS INTEGER) AS paid_in FROM app.players AS p JOIN app.payments AS x USING (player_id)
            WHERE x.kind = 'deposit' GROUP BY ALL ORDER BY paid_in DESC, player_id LIMIT 100""")
        _snapshot(con, "raw.players", folder, AFTER)


# ------------------------------------------------------------------ in the terminal

OPEN = "\nOne of the files is open in another program, probably in a DuckDB terminal. Type .quit there, and run this again."


def main(argv: list[str] | None = None) -> int:
    import duckdb
    argv = sys.argv[1:] if argv is None else argv
    folder = ROOT / FOLDER
    if argv and argv != ["restore"]:
        print("There are two ways to run this:\n  python -m datashift.tools.player_copies           writes everything, as at the start\n"
              "  python -m datashift.tools.player_copies restore   puts the app's backup back")
        return 2
    if argv:
        if not (folder / BACKUP).is_file():
            print("There's no backup yet. First run: python -m datashift.tools.player_copies")
            return 1
        print("The disk of the app's server is broken. Sam puts the backup of 1 December back …", flush=True)
        try:
            restore(folder)
        except (PermissionError, duckdb.IOException):
            print(OPEN)
            return 1
        print("The app runs again. And like every night, its players were copied into the warehouse and the lake.")
        return 0

    print(f"Writing the players to {FOLDER} …", flush=True)
    w, new = world(), folder.with_name(folder.name + ".part")
    shutil.rmtree(new, ignore_errors=True)
    new.mkdir(parents=True)
    write(new, w)
    try:
        if folder.exists():
            for name in (APP, WAREHOUSE):       # is one of them open? Ask before anything is gone
                if (folder / name).exists():
                    (folder / name).rename(folder / name)
                    with duckdb.connect(str(folder / name)):
                        pass
            shutil.rmtree(folder)
        new.rename(folder)
    except (OSError, duckdb.Error):
        shutil.rmtree(new, ignore_errors=True)
        print(OPEN)
        return 1
    print(f"""Done. {len(w.players):,} players, in all these places:
  app.duckdb               the app: players and payments
  warehouse.duckdb         raw.players and marts.best_players
  lake/players/            one Parquet file for each day, with all players
  lake/tickets/            what people have written to the support
  exports/newsletter.csv   for the program that sends the newsletter
  exports/ad_partner.csv   for a partner who shows our ads
  backup/                  the app, as it was on 1 December""")
    return 0


if __name__ == "__main__":
    sys.exit(main())
