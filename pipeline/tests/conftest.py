from collections.abc import AsyncIterator, Iterator

import boto3
import pytest
from app.config import S3Settings
from app.db import engine
from app.models import Player
from botocore.client import BaseClient
from moto import mock_aws
from post_gameweek_helpers import (
    BUCKET,
    CHANGED_CLUB_PLAYER,
    DOUBLE_PLAYERS,
    SINGLE_PLAYERS,
    Fpl,
)
from saved_player_list import FIXTURE, save_player_list
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from tasks.load_clubs_gameweeks import load_clubs_gameweeks
from tasks.load_players import load_players
from tasks.raw_store import RawStore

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
            bind=connection,
            join_transaction_mode="create_savepoint",
            expire_on_commit=False,
        ) as session:
            yield session
        await transaction.rollback()


@pytest.fixture
def fpl(monkeypatch: pytest.MonkeyPatch) -> Fpl:
    return Fpl(monkeypatch)


@pytest.fixture
async def players_loaded(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Clubs, gameweeks and the players used in the pipeline tests are stored."""
    save_player_list(store, monkeypatch, FIXTURE.read_bytes())
    await load_clubs_gameweeks(db_session, store)
    await load_players(db_session, store)
    kept = SINGLE_PLAYERS + DOUBLE_PLAYERS + [CHANGED_CLUB_PLAYER]
    await db_session.execute(delete(Player).where(Player.id.not_in(kept)))
