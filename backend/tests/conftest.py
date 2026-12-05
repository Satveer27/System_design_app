import asyncio
import os
from collections.abc import AsyncIterator, Iterator
from ipaddress import IPv4Address
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_auth_settings
from app.auth.sessions import (
    Session,
    SessionData,
    SessionStore,
    session_key,
    user_sessions_key,
)
from app.config import Settings
from app.db import engine, get_db_session
from app.main import app
from app.redis_client import redis_client
from scripts.create_db import (
    create_database_if_missing,
    quote_name,
    server_connection,
)
from tests.accounts import AUTH_SETTINGS

DEFAULT_CLIENT_IP = "127.0.0.1"

if not os.environ.get("SESSION_SECRET"):
    os.environ["SESSION_SECRET"] = "test-only-" * 4


async def delete_keys(pattern: str) -> None:
    async for key in redis_client.scan_iter(pattern):
        await redis_client.delete(key)


async def drop_database(name: str) -> None:
    async with server_connection() as connection:
        await connection.exec_driver_sql(
            f"DROP DATABASE IF EXISTS {quote_name(connection, name)}"
        )


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client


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
def client_ip() -> str:
    """A private address unique to each test, so rate limits are not shared."""
    return str(IPv4Address(10 * 2**24 + uuid4().int % 2**24))


@pytest.fixture
def session_user_ids() -> set[int]:
    """Ids of the users the test creates sessions for."""
    return set()


@pytest.fixture
def created_session_ids(
    monkeypatch: pytest.MonkeyPatch, session_user_ids: set[int]
) -> list[str]:
    """Ids of the sessions the test creates, which are deleted after it."""
    ids: list[str] = []
    create = SessionStore.create

    async def record_create(self: SessionStore, data: SessionData) -> Session:
        session = await create(self, data)
        ids.append(session.id)
        session_user_ids.add(data.user_id)
        return session

    monkeypatch.setattr(SessionStore, "create", record_create)
    return ids


@pytest.fixture
async def browser(
    db_session: AsyncSession,
    client_ip: str,
    created_session_ids: list[str],
    session_user_ids: set[int],
) -> AsyncIterator[AsyncClient]:
    """HTTPS client with a cookie jar and a rolled-back database. The test's
    sessions and sign-in counters by IP are deleted after it, and no other keys, so
    test runs can share the Redis database."""
    app.dependency_overrides = {
        get_db_session: lambda: db_session,
        get_auth_settings: lambda: AUTH_SETTINGS,
    }
    transport = ASGITransport(app=app, client=(client_ip, 50000))
    async with AsyncClient(transport=transport, base_url="https://test") as client:
        yield client
    app.dependency_overrides = {}
    for session_id in created_session_ids:
        await redis_client.delete(session_key(session_id))
    for user_id in session_user_ids:
        await redis_client.delete(user_sessions_key(user_id))
    await redis_client.delete(
        f"rate:sign-in:ip:{client_ip}", f"rate:sign-in:ip:{DEFAULT_CLIENT_IP}"
    )


@pytest.fixture
def temporary_database() -> Iterator[str]:
    """Name of a database that does not exist yet and is dropped after the test."""
    name = f"{Settings().db_name}_temporary_{uuid4().hex[:8]}"
    asyncio.run(drop_database(name))
    yield name
    asyncio.run(drop_database(name))


@pytest.fixture
def existing_temporary_database(temporary_database: str) -> str:
    asyncio.run(create_database_if_missing(temporary_database))
    return temporary_database
