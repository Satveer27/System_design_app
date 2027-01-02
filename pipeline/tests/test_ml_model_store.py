from io import BytesIO

import joblib
import pandas as pd
import pytest
from app.config import S3Settings
from botocore.client import BaseClient
from botocore.exceptions import ClientError
from conftest import BUCKET
from ml_data import full_history

from ml.model import Model, train
from ml.model_store import ModelStore, ModelStoreError, model_key

SEASON = "2026-27"


@pytest.fixture(scope="module")
def history() -> pd.DataFrame:
    rows = full_history()
    return rows[(rows["season"] == SEASON) & (rows["gameweek"] <= 3)]


@pytest.fixture(scope="module")
def fitted(history: pd.DataFrame) -> Model:
    return train(history)


@pytest.fixture
def model_store(s3: BaseClient) -> ModelStore:
    return ModelStore(S3Settings())


def saved_keys(s3: BaseClient) -> list[str]:
    listing = s3.list_objects_v2(Bucket=BUCKET)
    return [item["Key"] for item in listing.get("Contents", [])]


def test_a_model_is_keyed_by_version_season_and_gameweek() -> None:
    assert model_key("v1", SEASON, 17) == "ml/models/v1/2026-27/gw17.joblib"


def test_a_saved_model_can_be_loaded(
    fitted: Model, model_store: ModelStore, s3: BaseClient
) -> None:
    key = model_store.save(fitted, "v1", SEASON, 3)

    assert key == "ml/models/v1/2026-27/gw3.joblib"
    assert saved_keys(s3) == [key]
    body = s3.get_object(Bucket=BUCKET, Key=key)["Body"].read()
    loaded: Model = joblib.load(BytesIO(body))
    assert loaded.stats.keys() == fitted.stats.keys()
    assert (loaded.club.typical == fitted.club.typical).all()


def test_saving_again_replaces_the_file(
    fitted: Model, model_store: ModelStore, s3: BaseClient
) -> None:
    model_store.save(fitted, "v1", SEASON, 3)

    model_store.save(fitted, "v1", SEASON, 3)

    assert saved_keys(s3) == ["ml/models/v1/2026-27/gw3.joblib"]


def test_a_failed_save_is_reported(
    fitted: Model, model_store: ModelStore, s3: BaseClient
) -> None:
    s3.delete_bucket(Bucket=BUCKET)

    with pytest.raises(ModelStoreError, match="gw3.joblib") as error:
        model_store.save(fitted, "v1", SEASON, 3)

    assert isinstance(error.value.__cause__, ClientError)


def test_a_model_that_was_saved_is_read_back(
    fitted: Model, model_store: ModelStore
) -> None:
    key = model_store.save(fitted, "v1", SEASON, 3)

    loaded = model_store.load(key)

    assert loaded.stats.keys() == fitted.stats.keys()
    assert (loaded.club.typical == fitted.club.typical).all()


def test_a_missing_model_is_reported(model_store: ModelStore) -> None:
    with pytest.raises(ModelStoreError, match="gw9.joblib") as error:
        model_store.load(model_key("v1", SEASON, 9))

    assert isinstance(error.value.__cause__, ClientError)
