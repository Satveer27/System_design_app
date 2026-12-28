"""The training history saved to S3 as Parquet files.

Keys are `ml/history/<season>/all.parquet` for a past season and
`ml/history/<season>/gw<n>.parquet` for a gameweek of the running season.
"""

from io import BytesIO

import pandas as pd
from app.config import S3Settings
from botocore.exceptions import BotoCoreError, ClientError

from ml.history import HISTORY_COLUMNS
from tasks.raw_store import s3_client

PREFIX = "ml/history/"


class HistoryStoreError(Exception):
    """The history could not be saved or read."""


def history_key(season: str, gameweek: int | None = None) -> str:
    name = "all" if gameweek is None else f"gw{gameweek}"
    return f"{PREFIX}{season}/{name}.parquet"


def check_rows(rows: pd.DataFrame, season: str, gameweek: int | None) -> None:
    """Rejects rows that do not belong in the file of the season or gameweek."""
    if rows.empty:
        raise ValueError("No rows to save")
    if list(rows.columns) != HISTORY_COLUMNS:
        raise ValueError("The rows do not have the history columns")
    wrong_gameweek = gameweek is not None and (rows["gameweek"] != gameweek).any()
    if (rows["season"] != season).any() or wrong_gameweek:
        raise ValueError(f"{history_key(season, gameweek)} takes only rows of its own")


class HistoryStore:
    def __init__(self, settings: S3Settings) -> None:
        self._bucket = settings.s3_bucket
        self._s3 = s3_client(settings)

    def write_season(self, season: str, rows: pd.DataFrame) -> str:
        """Saves a past season, replacing its file, and returns the key."""
        return self._write(rows, season, None)

    def write_gameweek(self, season: str, gameweek: int, rows: pd.DataFrame) -> str:
        """Saves a gameweek, replacing its file, and returns the key."""
        return self._write(rows, season, gameweek)

    def read_all(self) -> pd.DataFrame:
        """Every saved row, ordered by season and gameweek."""
        try:
            files = [self._read(key) for key in self._keys()]
        except (BotoCoreError, ClientError) as error:
            raise HistoryStoreError(f"Could not read {PREFIX}: {error}") from error
        if not files:
            raise HistoryStoreError(f"No history saved under {PREFIX}")
        history = pd.concat(files, ignore_index=True)
        return history.sort_values(["season", "gameweek"], ignore_index=True)

    def _write(self, rows: pd.DataFrame, season: str, gameweek: int | None) -> str:
        check_rows(rows, season, gameweek)
        key = history_key(season, gameweek)
        body = rows.to_parquet(index=False)
        try:
            self._s3.put_object(Bucket=self._bucket, Key=key, Body=body)
        except (BotoCoreError, ClientError) as error:
            raise HistoryStoreError(f"Could not save {key}: {error}") from error
        return key

    def _keys(self) -> list[str]:
        pages = self._s3.get_paginator("list_objects_v2").paginate(
            Bucket=self._bucket, Prefix=PREFIX
        )
        return [
            item["Key"]
            for page in pages
            for item in page.get("Contents", [])
            if item["Key"].endswith(".parquet")
        ]

    def _read(self, key: str) -> pd.DataFrame:
        response = self._s3.get_object(Bucket=self._bucket, Key=key)
        return pd.read_parquet(BytesIO(response["Body"].read()))
