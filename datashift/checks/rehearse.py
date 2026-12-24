"""Runs one of the player's scripts for a check of Level 12, in a process of its own.

    python rehearse.py save_bets.py      # the script, a little faster than in real life
    python rehearse.py --broker          # a small Kafka that lives in memory. It prints its address, and ends when its input closes

Two things are different from a normal start, and both only save time:
- With DATASHIFT_DIARY, time.sleep() writes down how long the script wants to wait, and then waits only a moment.
- With DATASHIFT_GROUP, a Kafka consumer gets short time limits, and this name for its group.
"""
import os
import runpy
import sys
import time
from pathlib import Path


def broker() -> None:
    from confluent_kafka import Producer
    owner = Producer({"test.mock.num.brokers": 1, "log_level": 0})      # librdkafka has a small Kafka inside, made for tests
    found = next(iter(owner.list_topics(timeout=10).brokers.values()))
    print(f"{found.host}:{found.port}", flush=True)
    sys.stdin.read()
    os._exit(0)


def quick_sleep(diary: str) -> None:
    real = time.sleep

    def sleep(seconds: float) -> None:
        with open(diary, "a", encoding="utf-8") as f:
            f.write(f"{float(seconds)}\n")
        real(min(float(seconds), 0.02))
    time.sleep = sleep


def quick_consumer(group: str) -> None:
    import confluent_kafka

    class Consumer(confluent_kafka.Consumer):
        def __init__(self, settings, *args, **more):
            super().__init__({**settings, "group.id": group, "session.timeout.ms": 4000, "heartbeat.interval.ms": 500,
                              "auto.commit.interval.ms": 200, "log_level": 0}, *args, **more)
    confluent_kafka.Consumer = Consumer


def main() -> None:
    if sys.argv[1] == "--broker":
        return broker()
    sys.argv = sys.argv[1:]
    sys.path[0] = str(Path(sys.argv[0]).resolve().parent)
    if diary := os.environ.get("DATASHIFT_DIARY"):
        quick_sleep(diary)
    if group := os.environ.get("DATASHIFT_GROUP"):
        quick_consumer(group)
    runpy.run_path(sys.argv[0], run_name="__main__")


if __name__ == "__main__":
    main()
