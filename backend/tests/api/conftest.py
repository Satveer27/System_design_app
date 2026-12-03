from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_email_sender
from app.db import get_db_session
from app.main import app
from app.models import Club, Fixture, Gameweek, Player
from tests.api.stored_responses import BOOTSTRAP, FETCHED_AT, FIXTURES
from tests.api.test_players import player_row
from tests.fake_google import sign_in


@pytest.fixture
async def stored_players(db_session: AsyncSession) -> list[Player]:
    await db_session.execute(delete(Player))
    await db_session.execute(delete(Club))
    await db_session.execute(delete(Gameweek))
    db_session.add_all(
        Club(**club.model_dump(), fetched_at=FETCHED_AT) for club in BOOTSTRAP.clubs
    )
    db_session.add_all(
        Gameweek(**gameweek.model_dump(), fetched_at=FETCHED_AT)
        for gameweek in BOOTSTRAP.gameweeks
    )
    await db_session.flush()
    players = [player_row(source) for source in BOOTSTRAP.players]
    db_session.add_all(players)
    await db_session.flush()
    return players


@pytest.fixture
async def signed_in(browser: AsyncClient, stored_players: list[Player]) -> AsyncClient:
    await sign_in(browser)
    return browser


class FakeEmailSender:
    """Stands in for the EmailSender class."""

    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    async def send_sign_in_link(self, email: str, link: str) -> None:
        self.sent.append((email, link))

    async def send_sign_up_link(self, email: str, link: str) -> None:
        self.sent.append((email, link))

    async def send_password_reset_link(self, email: str, link: str) -> None:
        self.sent.append((email, link))


@pytest.fixture
def email_sender(browser: AsyncClient) -> FakeEmailSender:
    sender = FakeEmailSender()
    app.dependency_overrides[get_email_sender] = lambda: sender
    return sender


@pytest.fixture
async def stored_fixtures(db_session: AsyncSession) -> list[Fixture]:
    """Every club, gameweek and fixture of the stored real responses."""
    await db_session.execute(delete(Player))
    await db_session.execute(delete(Fixture))
    await db_session.execute(delete(Gameweek))
    await db_session.execute(delete(Club))
    db_session.add_all(
        Club(**club.model_dump(), fetched_at=FETCHED_AT) for club in BOOTSTRAP.clubs
    )
    db_session.add_all(
        Gameweek(**gameweek.model_dump(), fetched_at=FETCHED_AT)
        for gameweek in BOOTSTRAP.gameweeks
    )
    await db_session.flush()
    rows = [
        Fixture(**fixture.model_dump(), fetched_at=FETCHED_AT) for fixture in FIXTURES
    ]
    db_session.add_all(rows)
    await db_session.flush()
    return rows


@pytest.fixture
async def fixtures_client(db_session: AsyncSession) -> AsyncIterator[AsyncClient]:
    app.dependency_overrides[get_db_session] = lambda: db_session
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as http_client:
        yield http_client
    app.dependency_overrides.clear()
