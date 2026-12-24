"""The player's own cloud storage (Level 11): RustFS in Docker, which speaks the same language as Amazon S3.

The checks only look and download. The one thing that writes here is tools/app_events.py, and only when the player runs it.
boto3 arrives in task 11.2, so nothing outside these functions may need it.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .checks.base import read_env

REGION = "eu-central-1"
KEYS = {"admin": ("LAKE_KEY", "LAKE_SECRET"), "reader": ("LAKE_READER_KEY", "LAKE_READER_SECRET")}


class NoLake(Exception):
    """The lake can't be used right now. The text says what to do about it."""


def bucket() -> str:
    return read_env().get("LAKE_BUCKET") or "playline-lake"


def client(who: str = "admin"):
    """A boto3 client with the keys from .env. It gives up quickly, because the player is waiting."""
    try:
        import boto3
        from botocore.config import Config
    except ImportError as exc:
        raise NoLake("The library boto3 isn't installed yet. Run: `python -m pip install -r requirements.txt`") from exc
    env = read_env()
    missing = [k for k in ("LAKE_URL", *KEYS[who]) if not env.get(k)]
    if missing:
        raise NoLake(f"`.env` has no value for {' and '.join(f'`{k}`' for k in missing)} yet")
    key, secret = (env[k] for k in KEYS[who])
    return boto3.client("s3", endpoint_url=env["LAKE_URL"], aws_access_key_id=key, aws_secret_access_key=secret, region_name=REGION,
                        config=Config(connect_timeout=4, read_timeout=20, retries={"total_max_attempts": 2}, max_pool_connections=16,
                                      s3={"addressing_style": "path"}))


def why(exc: Exception, who: str = "admin") -> str:
    """What a failed request means, in words that help."""
    from botocore.exceptions import ClientError, ConnectionError as NoConnection, HTTPClientError
    key, secret = KEYS[who]
    if isinstance(exc, ClientError):
        code = exc.response.get("Error", {}).get("Code", "")
        if code == "InvalidAccessKeyId":
            return f"The lake doesn't know the user in `{key}`. Compare `.env` with the lake" + (
                ", then run `docker compose up -d` again" if who == "admin" else
                "'s page **Users**. Did you make the user a moment ago, after a first try? The lake remembers the \"no\" for some minutes. `docker compose restart lake` helps at once")
        if code == "SignatureDoesNotMatch":
            return f"The user in `{key}` exists, but `{secret}` is not the right password"
        if code == "NoSuchBucket":
            return f"There's no bucket with the name `{bucket()}` yet"
        if code == "AccessDenied":
            return f"The lake said **Access Denied** to the user in `{key}`"
        return f"The lake answered: {exc.response.get('Error', {}).get('Message') or code}"
    if isinstance(exc, (NoConnection, HTTPClientError)):
        return f"Nothing answers at `{read_env().get('LAKE_URL')}`. Is Docker Desktop running? Then start the lake: `docker compose up -d lake`"
    return f"{type(exc).__name__}: {exc}"


def listing(s3, prefix: str = "") -> dict[str, int]:
    """Every object below this prefix: key -> size in bytes."""
    found: dict[str, int] = {}
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket(), Prefix=prefix):
        found.update({thing["Key"]: thing["Size"] for thing in page.get("Contents", [])})
    return found


def download(s3, keys, folder: Path) -> None:
    """Copy these objects into a folder, with the same names. Many small files take one request each, so do several at once."""
    def one(key: str) -> None:
        target = folder / key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(s3.get_object(Bucket=bucket(), Key=key)["Body"].read())
    with ThreadPoolExecutor(12) as pool:
        list(pool.map(one, keys))
