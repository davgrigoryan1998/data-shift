"""What a player adds to the guides of Level 12 ("YOUR PART")."""
from __future__ import annotations

from tests.helpers import blocks
from tests.solutions11 import change

FETCH_GUIDE = blocks("12.2", "python")[0]
FETCH = change(FETCH_GUIDE, ("    # YOUR PART: was this the last page? Then leave the loop. If not, ask for the next one\n    break\n",
                             '    if page["next_cursor"] is None:\n        break\n    params["cursor"] = page["next_cursor"]\n'))

SYNC_GUIDE = blocks("12.3", "python")[0]
WAIT = ("wait = 1 + random.random()  # YOUR PART 1: twice as long after each try", "wait = 2 ** attempt + random.random()")
RETRY_AFTER = ("pass  # YOUR PART 2: how long does the partner want you to wait?", 'wait = int(answer.headers["Retry-After"])')
REPLACE = ("# YOUR PART 3: the new version of a match replaces the old one", 'matches[match["match_id"]] = match')
SYNC = change(SYNC_GUIDE, WAIT, RETRY_AFTER, REPLACE)

KAFKA_PART, INCLUDE = blocks("12.4", "yaml")
FIRST_LOOK = blocks("12.4", "python")[0]

SAVE_GUIDE = blocks("12.5", "python")[0]
SKIP = ("%(odds)s, %(placed_at)s)\n", "%(odds)s, %(placed_at)s)\n    ON CONFLICT (bet_id) DO NOTHING\n")
COMMITS = ("# YOUR PART 2: two lines, in the right order\n", "db.commit()\n        consumer.commit(asynchronous=False)\n")
SAVE = change(SAVE_GUIDE, SKIP, COMMITS)

CONNECTOR = blocks("12.6", "text")[0]
WINDOWS_GUIDE = blocks("12.6", "python")[0]
WATERMARK = ("# YOUR PART 1: the watermark. Wait ten minutes for late bets\n", '.withWatermark("placed_at", "10 minutes")\n')
GROUPS = ('# YOUR PART 2: one group for every five minutes, with "bets" and "staked"\n',
          '.groupBy(F.window("placed_at", "5 minutes"))\n    .agg(F.count("*").alias("bets"), F.sum("stake").alias("staked"))\n')
WINDOWS = change(WINDOWS_GUIDE, WATERMARK, GROUPS)

IMPORTS, READ_BET, TRY = blocks("12.B", "python", phase=1)
COMMA = ('# YOUR PART 1: turn a stake like "12,50" into the number 12.5\n', 'bet["stake"] = float(str(bet["stake"]).replace(",", "."))\n')
OLD_LOOP = """        bets = []
        for message in consumer.consume(200, timeout=1.0):
            if message.error():
                raise SystemExit(message.error())
            bets.append(json.loads(message.value()))
        if not bets:
            continue
"""


def patient(*others: tuple[str, str], comma: bool = True, flush: bool = True, trap: bool = False) -> str:
    """save_bets.py after 12.B. The guide's pieces go where the guide says."""
    tries = change(OLD_LOOP, ("            bets.append(json.loads(message.value()))\n", TRY.rstrip("\n") + "\n"))
    if not trap:
        tries = change(tries, ("        bets = []\n        for message in consumer.consume(200, timeout=1.0):\n",
                               "        messages = consumer.consume(200, timeout=1.0)\n        if not messages:\n            continue\n        bets = []\n        for message in messages:\n"),
                       ("        if not bets:\n            continue\n", ""))
    code = change(SAVE, ("from confluent_kafka import Consumer\n", IMPORTS.rstrip("\n") + "\n"),
                  ('print("Waiting for bets', (change(READ_BET, COMMA) if comma else READ_BET).rstrip("\n") + '\n\n\nprint("Waiting for bets'),
                  (OLD_LOOP, tries), ("        db.commit()\n        consumer", ("        producer.flush()\n" if flush else "") + "        db.commit()\n        consumer"),
                  ("        print(f\"{total:,} messages saved.", "        if bets:\n            print(f\"{total:,} messages saved."))
    return change(code, *others)


REPAIR = '''import json
import os

from confluent_kafka import Consumer, Producer
from dotenv import load_dotenv

load_dotenv()
consumer = Consumer({
    "bootstrap.servers": os.environ["KAFKA_URL"],
    "group.id": "repair-dead",
    "auto.offset.reset": "earliest",
})
consumer.subscribe(["bets.dead"])
producer = Producer({"bootstrap.servers": os.environ["KAFKA_URL"]})
FIELDS = {"bet_id", "player_id", "match_id", "pick", "stake", "odds", "placed_at"}

repaired = 0
while messages := consumer.consume(100, timeout=5.0):
    for message in messages:
        try:
            bet = json.loads(message.value())
        except ValueError:
            continue
        missing = {field for field in FIELDS if bet.get(field) is None}
        if missing != {"player_id"}:
            continue
        bet["player_id"] = int(message.key())
        producer.produce("bets", key=message.key(), value=json.dumps(bet))
        repaired += 1

producer.flush()
consumer.close()
print(f"Repaired {repaired} bets.")
'''
