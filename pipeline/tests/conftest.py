from collections.abc import AsyncIterator, Iterator

import boto3
import pytest
from app.config import S3Settings
from app.db import engine
from botocore.client import BaseClient
from moto import mock_aws
from sqlalchemy.ext.asyncio import AsyncSession

from tasks.raw_store import RawStore

BUCKET = "test-raw-bucket"
REGION = "eu-west-2"
SETTING_VALUES = {
    "S3_BUCKET": BUCKET,
    "AWS_REGION": REGION,
    "AWS_ACCESS_KEY_ID": "test-key-id",
    "AWS_SECRET_ACCESS_KEY": "test-secret",
}


@pytest.fixture
def settings_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name, value in SETTING_VALUES.items():
        monkeypatch.setenv(name, value)


@pytest.fixture
def s3(settings_environment: None) -> Iterator[BaseClient]:
    """A faked S3 holding an empty bucket."""
    with mock_aws():
        client = boto3.client("s3", region_name=REGION)
        client.create_bucket(
            Bucket=BUCKET,
            CreateBucketConfiguration={"LocationConstraint": REGION},
        )
        yield client


@pytest.fixture
def store(s3: BaseClient) -> RawStore:
    return RawStore(S3Settings())


@pytest.fixture
async def db_session() -> AsyncIterator[AsyncSession]:
    """Session whose changes, commits included, are rolled back after the test."""
    async with engine.connect() as connection:
        transaction = await connection.begin()
        async with AsyncSession(
            bind=connection, join_transaction_mode="create_savepoint"
        ) as session:
            yield session
        await transaction.rollback()
