import pandas as pd
import pytest
from app.config import S3Settings
from botocore.client import BaseClient
from conftest import BUCKET, SETTING_VALUES
from ml_data import DATASETS, not_published
from pydantic import ValidationError

from ml.history import load_history
from ml.history_store import HistoryStore
from ml.sources import Datasets
from scripts import upload_history

KEYS = [
    "ml/history/2023-24/all.parquet",
    "ml/history/2024-25/all.parquet",
    "ml/history/2025-26/all.parquet",
    "ml/history/2026-27/gw1.parquet",
    "ml/history/2026-27/gw2.parquet",
]


def saved_datasets(*_: object) -> Datasets:
    return Datasets(DATASETS, fetch=not_published)


@pytest.fixture(autouse=True)
def stored_datasets(monkeypatch: pytest.MonkeyPatch) -> None:
    """The command reads the stored datasets, which have no 2025-26 injury news."""
    monkeypatch.setattr(upload_history, "Datasets", saved_datasets)
    monkeypatch.setattr(upload_history, "SEASONS_WITH_INJURY_NEWS", {})


def saved_files(s3: BaseClient) -> dict[str, bytes]:
    return {
        item["Key"]: s3.get_object(Bucket=BUCKET, Key=item["Key"])["Body"].read()
        for item in s3.list_objects_v2(Bucket=BUCKET).get("Contents", [])
    }


def test_each_past_season_and_finished_gameweek_is_uploaded(
    s3: BaseClient, capsys: pytest.CaptureFixture[str]
) -> None:
    upload_history.main([])

    assert list(saved_files(s3)) == KEYS
    assert capsys.readouterr().out.splitlines() == KEYS


def test_reading_back_gives_the_rows_of_the_loader(s3: BaseClient) -> None:
    loaded = load_history(
        saved_datasets(),
        past_seasons=["2023-24", "2024-25", "2025-26"],
        current_season="2026-27",
        current_gameweeks=2,
        gameweeks_played={"2026-27": 2},
    )

    upload_history.main([])

    order = ["season", "gameweek"]
    pd.testing.assert_frame_equal(
        HistoryStore(S3Settings()).read_all(),
        loaded.sort_values(order).reset_index(drop=True),
    )


def test_running_it_twice_gives_the_same_files(s3: BaseClient) -> None:
    upload_history.main([])
    first = saved_files(s3)

    upload_history.main([])

    assert saved_files(s3) == first


def test_no_key_outside_ml_history_changes(s3: BaseClient) -> None:
    others = {
        "bootstrap-static/20261130T090507000042Z.json": b"raw",
        "fixtures/20261130T090507000042Z.json": b"raw",
        "ml/models/v1.joblib": b"model",
    }
    for key, body in others.items():
        s3.put_object(Bucket=BUCKET, Key=key, Body=body)

    upload_history.main([])

    files = saved_files(s3)
    assert {key: files.pop(key) for key in others} == others
    assert list(files) == KEYS


def test_dry_run_lists_the_files_and_needs_no_bucket(
    s3: BaseClient,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    for name in SETTING_VALUES:
        monkeypatch.delenv(name)
    monkeypatch.setattr(upload_history, "S3Settings", lambda: pytest.fail("S3 used"))

    upload_history.main(["--dry-run"])

    assert capsys.readouterr().out.splitlines() == KEYS
    assert saved_files(s3) == {}


def test_missing_settings_stop_the_upload_before_any_download(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("S3_BUCKET", "")
    monkeypatch.setattr(
        upload_history, "Datasets", lambda folder: pytest.fail("Datasets read")
    )

    with pytest.raises(ValidationError, match="s3_bucket"):
        upload_history.main([])


def test_an_unknown_option_is_rejected(s3: BaseClient) -> None:
    with pytest.raises(SystemExit):
        upload_history.main(["--dryrun"])

    assert saved_files(s3) == {}
