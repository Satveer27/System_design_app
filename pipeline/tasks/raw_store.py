"""FPL responses saved unchanged to S3.

Keys are `<endpoint>/<timestamp>.json`, or `<endpoint>/gw<n>/<timestamp>.json` for a
gameweek. Timestamps are UTC and of fixed width, so the latest key sorts last.
"""

from dataclasses import dataclass
from datetime import UTC, datetime

import boto3
from app.config import S3Settings
from botocore.client import BaseClient
from botocore.exceptions import BotoCoreError, ClientError

TIMESTAMP_FORMAT = "%Y%m%dT%H%M%S%fZ"
FIRST_GAMEWEEK = 1
LAST_GAMEWEEK = 38


class RawStoreError(Exception):
    """A raw response could not be saved or read."""


@dataclass(frozen=True)
class RawResponse:
    body: bytes
    fetched_at: datetime


def utc_now() -> datetime:
    return datetime.now(UTC)


def key_prefix(endpoint: str, gameweek: int | None) -> str:
    if not endpoint or endpoint.startswith("/") or endpoint.endswith("/"):
        raise ValueError(f"Invalid endpoint: {endpoint!r}")
    if gameweek is None:
        return f"{endpoint}/"
    if not FIRST_GAMEWEEK <= gameweek <= LAST_GAMEWEEK:
        raise ValueError(f"Invalid gameweek: {gameweek}")
    return f"{endpoint}/gw{gameweek}/"


def key_timestamp(key: str) -> datetime:
    name = key.rsplit("/", 1)[-1].removesuffix(".json")
    try:
        return datetime.strptime(name, TIMESTAMP_FORMAT).replace(tzinfo=UTC)
    except ValueError as error:
        raise RawStoreError(f"No timestamp in the key {key}") from error


def s3_client(settings: S3Settings) -> BaseClient:
    return boto3.client(
        "s3",
        region_name=settings.aws_region,
        aws_access_key_id=settings.aws_access_key_id,
        aws_secret_access_key=settings.aws_secret_access_key.get_secret_value(),
    )


class RawStore:
    def __init__(self, settings: S3Settings) -> None:
        self._bucket = settings.s3_bucket
        self._s3 = s3_client(settings)

    def save(self, endpoint: str, body: bytes, gameweek: int | None = None) -> str:
        """Saves the response and returns its key."""
        timestamp = utc_now().strftime(TIMESTAMP_FORMAT)
        key = f"{key_prefix(endpoint, gameweek)}{timestamp}.json"
        try:
            self._s3.put_object(Bucket=self._bucket, Key=key, Body=body)
        except (BotoCoreError, ClientError) as error:
            raise RawStoreError(f"Could not save {key}: {error}") from error
        return key

    def read_latest(self, endpoint: str, gameweek: int | None = None) -> RawResponse:
        prefix = key_prefix(endpoint, gameweek)
        try:
            key = self._latest_key(prefix)
            if key is None:
                raise RawStoreError(f"No raw response saved under {prefix}")
            response = self._s3.get_object(Bucket=self._bucket, Key=key)
            body: bytes = response["Body"].read()
        except (BotoCoreError, ClientError) as error:
            raise RawStoreError(f"Could not read {prefix}: {error}") from error
        return RawResponse(body=body, fetched_at=key_timestamp(key))

    def _latest_key(self, prefix: str) -> str | None:
        """The last key directly under the prefix, not in a folder below it."""
        pages = self._s3.get_paginator("list_objects_v2").paginate(
            Bucket=self._bucket, Prefix=prefix, Delimiter="/"
        )
        keys = (item["Key"] for page in pages for item in page.get("Contents", []))
        return max(keys, default=None)
