"""The player's Kafka (Level 12), read by the game and its tools. Reading leaves no trace: the game joins no group and saves no position."""
from __future__ import annotations

import time
from typing import NamedTuple

DEFAULT = "127.0.0.1:9092"
QUIET = {"log_level": 0, "socket.timeout.ms": 6000}


class NoKafka(Exception):
    """Kafka doesn't answer, or something is missing. The text says what to do."""


class Message(NamedTuple):
    partition: int
    offset: int
    key: str | None
    value: bytes
    headers: dict[str, str]


def address() -> str:
    from .checks.base import read_env
    return read_env().get("KAFKA_URL") or DEFAULT


def _library():
    try:
        import confluent_kafka
        import confluent_kafka.admin  # noqa: F401
    except ImportError as exc:
        raise NoKafka("The library `confluent-kafka` isn't installed yet. Run: `python -m pip install -r requirements.txt`") from exc
    return confluent_kafka


def _open(at: str | None = None, **more):
    """A consumer that never saves a position."""
    ck = _library()
    from .checks.base import port_open
    at = at or address()
    host, _, port = at.partition(",")[0].rpartition(":")
    if not host or not port.isdigit():
        raise NoKafka(f"`KAFKA_URL` in `.env` should look like `{DEFAULT}`, and it's `{at}`")
    if not port_open(host, int(port)):
        raise NoKafka(f"Nothing answers at {at}. Start your Kafka: `docker compose up -d kafka`")
    return ck.Consumer({"bootstrap.servers": at, "group.id": "the-game", "enable.auto.commit": False, "enable.partition.eof": True, **QUIET, **more})


def _ask(what, *args, **kwargs):
    ck = _library()
    try:
        return what(*args, **kwargs)
    except ck.KafkaException as exc:
        raise NoKafka(f"Kafka is there, but it doesn't answer yet: {exc.args[0].str() if exc.args else exc}. Wait ten seconds, and try again") from exc


def partitions(topic: str, at: str | None = None) -> int:
    """How many partitions the topic has. 0: there's no such topic."""
    c = _open(at)
    try:
        found = _ask(c.list_topics, timeout=6).topics.get(topic)
        return len(found.partitions) if found and not found.error else 0
    finally:
        c.close()


def ends(topic: str, at: str | None = None) -> dict[int, tuple[int, int]]:
    """The first and the next offset of each partition."""
    ck = _library()
    c = _open(at)
    try:
        found = _ask(c.list_topics, timeout=6).topics.get(topic)
        if not found or found.error:
            return {}
        return {p: _ask(c.get_watermark_offsets, ck.TopicPartition(topic, p), timeout=6) for p in sorted(found.partitions)}
    finally:
        c.close()


def read(topic: str, at: str | None = None, seconds: float = 30) -> list[Message]:
    """Everything that's in the topic now."""
    ck = _library()
    limits = ends(topic, at)
    todo = {p: high for p, (low, high) in limits.items() if high > low}
    c = _open(at)
    out: list[Message] = []
    try:
        if todo:
            c.assign([ck.TopicPartition(topic, p, limits[p][0]) for p in todo])
        stop = time.monotonic() + seconds
        while todo:
            if time.monotonic() > stop:
                raise NoKafka(f"Reading the topic `{topic}` took too long. Is your computer very busy?")
            for m in c.consume(2000, 0.5):
                p = m.partition()
                if m.error():
                    if m.error().code() == ck.KafkaError._PARTITION_EOF:
                        todo.pop(p, None)
                        continue
                    raise NoKafka(f"Kafka says: {m.error().str()}")
                if p in todo and m.offset() < todo[p]:
                    key = m.key()
                    headers = {k: (v or b"").decode("utf-8", "replace") for k, v in m.headers() or []}
                    out.append(Message(p, m.offset(), key.decode("utf-8", "replace") if key is not None else None, m.value() or b"", headers))
                if p in todo and m.offset() + 1 >= todo[p]:
                    todo.pop(p)
    finally:
        c.close()
    return out


def waiting(group: str, topic: str, at: str | None = None) -> dict[int, int] | None:
    """The lag: how many messages of each partition this group hasn't finished yet. None: the group never saved a position."""
    ck = _library()
    limits = ends(topic, at)
    if not limits:
        return None
    c = _open(at, **{"group.id": group})        # it only asks for the positions of this group. It doesn't join it
    try:
        saved = _ask(c.committed, [ck.TopicPartition(topic, p) for p in limits], timeout=8)
    finally:
        c.close()
    if all(t.offset < 0 for t in saved):
        return None
    return {t.partition: limits[t.partition][1] - max(t.offset, limits[t.partition][0]) for t in saved}
