from io import BytesIO

import pandas as pd
import pytest
from app.config import S3Settings
from botocore.client import BaseClient
from conftest import BUCKET
from ml_data import full_history

from ml.history_store import HistoryStore, HistoryStoreError

SEASON = "2026-27"


@pytest.fixture(scope="module")
def history() -> pd.DataFrame:
    return full_history()


@pytest.fixture
def history_store(s3: BaseClient) -> HistoryStore:
    return HistoryStore(S3Settings())


def gameweek_rows(history: pd.DataFrame, gameweek: int) -> pd.DataFrame:
    this_season = history[history["season"] == SEASON]
    return this_season[this_season["gameweek"] == gameweek].reset_index(drop=True)


def saved_keys(s3: BaseClient) -> list[str]:
    return [item["Key"] for item in s3.list_objects_v2(Bucket=BUCKET)["Contents"]]


def test_a_gameweek_is_written_as_parquet_under_its_season(
    history: pd.DataFrame, history_store: HistoryStore, s3: BaseClient
) -> None:
    rows = gameweek_rows(history, 1)

    key = history_store.write_gameweek(SEASON, 1, rows)

    assert key == "ml/history/2026-27/gw1.parquet"
    assert saved_keys(s3) == [key]
    body = s3.get_object(Bucket=BUCKET, Key=key)["Body"].read()
    pd.testing.assert_frame_equal(pd.read_parquet(BytesIO(body)), rows)


def test_a_whole_season_is_written_to_one_file(
    history: pd.DataFrame, history_store: HistoryStore
) -> None:
    rows = history[history["season"] == "2023-24"]

    key = history_store.write_season("2023-24", rows)

    assert key == "ml/history/2023-24/all.parquet"


def test_writing_a_gameweek_again_replaces_its_file(
    history: pd.DataFrame, history_store: HistoryStore
) -> None:
    rows = gameweek_rows(history, 1)
    history_store.write_gameweek(SEASON, 1, rows)
    corrected = rows.assign(total_points=rows["total_points"] + 1)

    history_store.write_gameweek(SEASON, 1, corrected)

    pd.testing.assert_frame_equal(history_store.read_all(), corrected)


def test_all_files_are_read_in_season_and_gameweek_order(
    history: pd.DataFrame, history_store: HistoryStore
) -> None:
    for gameweek in (10, 2):
        history_store.write_gameweek(SEASON, gameweek, gameweek_rows(history, gameweek))
    past = history[history["season"] == "2023-24"]
    history_store.write_season("2023-24", past)

    expected = pd.concat(
        [past, gameweek_rows(history, 2), gameweek_rows(history, 10)],
        ignore_index=True,
    )
    pd.testing.assert_frame_equal(history_store.read_all(), expected)


def test_files_beyond_one_page_of_keys_are_read(
    history: pd.DataFrame, history_store: HistoryStore, s3: BaseClient
) -> None:
    for number in range(1000):
        s3.put_object(Bucket=BUCKET, Key=f"ml/history/{number:04}.txt", Body=b"")
    history_store.write_gameweek(SEASON, 1, gameweek_rows(history, 1))

    assert len(history_store.read_all()) == len(gameweek_rows(history, 1))


def test_only_history_files_are_read(
    history: pd.DataFrame, history_store: HistoryStore, s3: BaseClient
) -> None:
    for key in ("ml/models/v1.parquet", "fixtures/a.parquet", "ml/history/notes.txt"):
        s3.put_object(Bucket=BUCKET, Key=key, Body=b"not history")
    history_store.write_gameweek(SEASON, 1, gameweek_rows(history, 1))

    assert len(history_store.read_all()) == len(gameweek_rows(history, 1))


def test_reading_with_nothing_saved_is_an_error(history_store: HistoryStore) -> None:
    with pytest.raises(HistoryStoreError, match="No history saved"):
        history_store.read_all()


@pytest.mark.parametrize(("season", "gameweek"), [(SEASON, 2), ("2025-26", 1)])
def test_rows_of_another_season_or_gameweek_are_rejected(
    history: pd.DataFrame,
    history_store: HistoryStore,
    season: str,
    gameweek: int,
) -> None:
    with pytest.raises(ValueError, match="only rows of"):
        history_store.write_gameweek(season, gameweek, gameweek_rows(history, 1))


def test_a_season_file_rejects_rows_of_another_season(
    history: pd.DataFrame, history_store: HistoryStore
) -> None:
    with pytest.raises(ValueError, match="only rows of"):
        history_store.write_season("2023-24", gameweek_rows(history, 1))


def test_no_rows_are_rejected(
    history: pd.DataFrame, history_store: HistoryStore
) -> None:
    with pytest.raises(ValueError, match="No rows"):
        history_store.write_gameweek(SEASON, 1, history.head(0))


def test_rows_without_the_documented_columns_are_rejected(
    history: pd.DataFrame, history_store: HistoryStore
) -> None:
    rows = gameweek_rows(history, 1).drop(columns="ruled_out")

    with pytest.raises(ValueError, match="columns"):
        history_store.write_gameweek(SEASON, 1, rows)


@pytest.mark.parametrize("action", ["save", "read"])
def test_unreachable_s3_raises_a_clear_error(
    history: pd.DataFrame,
    history_store: HistoryStore,
    monkeypatch: pytest.MonkeyPatch,
    action: str,
) -> None:
    monkeypatch.setenv("S3_BUCKET", "missing-bucket")
    missing = HistoryStore(S3Settings())

    with pytest.raises(HistoryStoreError, match=f"Could not {action} .*NoSuchBucket"):
        if action == "save":
            missing.write_gameweek(SEASON, 1, gameweek_rows(history, 1))
        else:
            missing.read_all()
