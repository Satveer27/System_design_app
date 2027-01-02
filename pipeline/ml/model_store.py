"""Trained models saved to S3.

Keys are `ml/models/<version>/<season>/gw<n>.joblib`, where `n` is the last gameweek
the model was trained on.
"""

from pathlib import Path
from tempfile import TemporaryDirectory

from app.config import S3Settings
from botocore.exceptions import BotoCoreError, ClientError

from ml import model
from tasks.raw_store import s3_client

PREFIX = "ml/models/"


class ModelStoreError(Exception):
    """A model could not be saved or read."""


def model_key(version: str, season: str, gameweek: int) -> str:
    return f"{PREFIX}{version}/{season}/gw{gameweek}.joblib"


class ModelStore:
    def __init__(self, settings: S3Settings) -> None:
        self._bucket = settings.s3_bucket
        self._s3 = s3_client(settings)

    def save(
        self, fitted: model.Model, version: str, season: str, gameweek: int
    ) -> str:
        """Saves the model, replacing its file, and returns the key."""
        key = model_key(version, season, gameweek)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "model.joblib"
            model.save(fitted, path)
            body = path.read_bytes()
        try:
            self._s3.put_object(Bucket=self._bucket, Key=key, Body=body)
        except (BotoCoreError, ClientError) as error:
            raise ModelStoreError(f"Could not save {key}: {error}") from error
        return key

    def load(self, key: str) -> model.Model:
        """Reads the model saved under the key. Loading runs code from the file."""
        try:
            body = self._s3.get_object(Bucket=self._bucket, Key=key)["Body"].read()
        except (BotoCoreError, ClientError) as error:
            raise ModelStoreError(f"Could not read {key}: {error}") from error
        with TemporaryDirectory() as folder:
            path = Path(folder) / "model.joblib"
            path.write_bytes(body)
            return model.load(path)
