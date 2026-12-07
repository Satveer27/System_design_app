import logging
from collections.abc import AsyncIterator

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import inspect, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.fpl_squad import get_fpl_transport
from app.auth.sessions import session_key, user_sessions_key
from app.main import app
from app.models import (
    EmailToken,
    ImportedSquad,
    Player,
    TokenPurpose,
    User,
)
from app.redis_client import redis_client
from app.services.accounts import FPL_CHECKS_PER_WINDOW
from app.services.email_tokens import create_token
from app.services.squad_import import import_cooldown_key, refresh_cooldown_key
from tests.accounts import add_account, sign_in
from tests.api.test_fpl_squad import TEAM_ID, FakeFpl, refresh
from tests.api.test_plans import create_plan, csrf_headers
from tests.api.test_tier_lists import body
from tests.api.test_tier_lists import create as create_tier_list
from tests.conftest import delete_keys

USER_KEYS = {"id", "email", "username", "fpl_team_id"}


async def patch_me(browser: AsyncClient, body: dict[str, object]) -> httpx.Response:
    return await browser.patch(
        "/api/me", json=body, headers=await csrf_headers(browser)
    )


async def stored_user(db_session: AsyncSession) -> User:
    row = await db_session.scalar(select(User))
    assert isinstance(row, User)
    return row


@pytest.fixture
def fake_fpl() -> FakeFpl:
    fpl = FakeFpl()
    app.dependency_overrides[get_fpl_transport] = lambda: httpx.MockTransport(
        fpl.handle
    )
    return fpl


# Username


async def test_patch_changes_the_username_and_returns_the_user(
    signed_in: AsyncClient, db_session: AsyncSession
) -> None:
    response = await patch_me(signed_in, {"username": "New_Name1"})
    assert response.status_code == 200
    body = response.json()
    assert set(body) == USER_KEYS
    assert body["username"] == "New_Name1"
    assert (await stored_user(db_session)).username == "New_Name1"


async def test_username_can_change_only_its_case(
    signed_in: AsyncClient, db_session: AsyncSession
) -> None:
    username = (await stored_user(db_session)).username
    assert username is not None
    response = await patch_me(signed_in, {"username": username.upper()})
    assert response.status_code == 200
    assert response.json()["username"] == username.upper()


@pytest.mark.parametrize("taken", ["Rival", "rival", "RIVAL"])
async def test_username_taken_in_any_case_is_409(
    signed_in: AsyncClient, db_session: AsyncSession, taken: str
) -> None:
    await add_account(db_session, "rival@example.com", "Rival")
    response = await patch_me(signed_in, {"username": taken})
    assert response.status_code == 409
    assert response.json() == {"detail": "Username taken", "code": "username_taken"}


@pytest.mark.parametrize(
    "username", ["ab", "a" * 21, "has space", "dash-ed", "é" * 4, ""]
)
async def test_invalid_username_is_422(signed_in: AsyncClient, username: str) -> None:
    assert (await patch_me(signed_in, {"username": username})).status_code == 422


async def test_username_null_is_422(signed_in: AsyncClient) -> None:
    assert (await patch_me(signed_in, {"username": None})).status_code == 422


# FPL team ID


async def test_known_team_id_is_saved(
    signed_in: AsyncClient, db_session: AsyncSession, fake_fpl: FakeFpl
) -> None:
    response = await patch_me(signed_in, {"fpl_team_id": TEAM_ID})
    assert response.status_code == 200
    assert response.json()["fpl_team_id"] == TEAM_ID
    assert (await stored_user(db_session)).fpl_team_id == TEAM_ID
    assert fake_fpl.requests == [f"/api/entry/{TEAM_ID}/"]


async def test_unknown_team_id_is_422_and_not_saved(
    signed_in: AsyncClient, db_session: AsyncSession, fake_fpl: FakeFpl
) -> None:
    response = await patch_me(signed_in, {"fpl_team_id": 999})
    assert response.status_code == 422
    assert response.json() == {
        "detail": "FPL has no team with this ID",
        "code": "unknown_fpl_team_id",
    }
    assert (await stored_user(db_session)).fpl_team_id is None


async def test_fpl_unreachable_is_502_and_not_saved(
    signed_in: AsyncClient, db_session: AsyncSession, fake_fpl: FakeFpl
) -> None:
    fake_fpl.status = 503
    response = await patch_me(signed_in, {"fpl_team_id": TEAM_ID})
    assert response.status_code == 502
    assert (await stored_user(db_session)).fpl_team_id is None


async def test_an_fpl_502_is_logged_with_its_cause(
    signed_in: AsyncClient, fake_fpl: FakeFpl, caplog: pytest.LogCaptureFixture
) -> None:
    fake_fpl.status = 503

    with caplog.at_level(logging.WARNING, logger="app.api.errors"):
        response = await patch_me(signed_in, {"fpl_team_id": TEAM_ID})

    assert response.status_code == 502
    (record,) = [r for r in caplog.records if r.name == "app.api.errors"]
    assert record.levelno == logging.WARNING
    assert "FplUnreachableError" in record.getMessage()
    assert record.exc_info is not None
    error = record.exc_info[1]
    assert error is not None
    assert error.__cause__ is not None


async def test_an_fpl_404_is_not_logged(
    signed_in: AsyncClient, fake_fpl: FakeFpl, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="app.api.errors"):
        response = await patch_me(signed_in, {"fpl_team_id": 999})

    assert response.status_code == 422
    assert [r for r in caplog.records if r.name == "app.api.errors"] == []


async def test_null_team_id_unlinks_without_calling_fpl(
    signed_in: AsyncClient, db_session: AsyncSession, fake_fpl: FakeFpl
) -> None:
    (await stored_user(db_session)).fpl_team_id = TEAM_ID
    await db_session.flush()
    response = await patch_me(signed_in, {"fpl_team_id": None})
    assert response.status_code == 200
    assert response.json()["fpl_team_id"] is None
    assert fake_fpl.requests == []


@pytest.mark.parametrize("team_id", [0, -1, "abc"])
async def test_invalid_team_id_is_422(signed_in: AsyncClient, team_id: object) -> None:
    assert (await patch_me(signed_in, {"fpl_team_id": team_id})).status_code == 422


async def test_omitted_fields_are_left_alone(
    signed_in: AsyncClient, db_session: AsyncSession, fake_fpl: FakeFpl
) -> None:
    before = await stored_user(db_session)
    username = before.username
    before.fpl_team_id = TEAM_ID
    await db_session.flush()
    response = await patch_me(signed_in, {})
    assert response.status_code == 200
    assert response.json()["username"] == username
    assert response.json()["fpl_team_id"] == TEAM_ID
    assert fake_fpl.requests == []


# Signed out and CSRF


async def test_signed_out_requests_are_401(browser: AsyncClient) -> None:
    assert (await patch_me(browser, {"username": "someone"})).status_code == 401
    delete = await browser.delete("/api/me", headers=await csrf_headers(browser))
    assert delete.status_code == 401


async def test_changes_need_a_csrf_token(signed_in: AsyncClient) -> None:
    assert (await signed_in.patch("/api/me", json={})).status_code == 403
    assert (await signed_in.delete("/api/me")).status_code == 403


# Deletion


async def test_delete_removes_everything_of_the_user(
    signed_in: AsyncClient,
    db_session: AsyncSession,
    fake_fpl: FakeFpl,
    stored_players: list[Player],
) -> None:
    user = await stored_user(db_session)
    other = await add_account(db_session, "other@example.com", "other")
    assert (await patch_me(signed_in, {"fpl_team_id": TEAM_ID})).status_code == 200
    assert (await create_plan(signed_in)).status_code == 201
    headers = await csrf_headers(signed_in)
    created = await create_tier_list(signed_in, body(stored_players))
    assert created.status_code == 201
    assert (await signed_in.get("/api/me/fpl-squad?gameweek=10")).status_code == 200
    player = stored_players[0]
    for kind, item_id in (("players", player.id), ("clubs", player.club_id)):
        url = f"/api/favourites/{kind}/{item_id}"
        assert (await signed_in.put(url, headers=headers)).status_code == 204
    await create_token(db_session, user.email, TokenPurpose.PASSWORD_RESET)
    await create_token(db_session, other.email, TokenPurpose.PASSWORD_RESET)
    user_id = user.id
    await redis_client.set(refresh_cooldown_key(user_id), 1)
    assert set(await rows_left_for(db_session, user_id, user.email)) == {
        "users",
        "email_tokens",
        "plans",
        "tier_lists",
        "imported_squads",
        "favourite_players",
        "favourite_clubs",
    }

    response = await signed_in.delete("/api/me", headers=headers)

    assert response.status_code == 204
    assert (await signed_in.get("/api/session")).json()["user"] is None
    assert (await signed_in.get("/api/me/fpl-squad?gameweek=10")).status_code == 401
    assert await rows_left_for(db_session, user_id, user.email) == {}
    assert await redis_client.exists(*cooldown_keys(user_id)) == 0
    assert await db_session.get(User, other.id) is not None
    remaining = list(await db_session.scalars(select(EmailToken.email)))
    assert remaining == [other.email]


async def rows_left_for(
    db_session: AsyncSession, user_id: int, email: str
) -> dict[str, int]:
    """Row counts, by table, of every table with a user_id column that still has rows
    of the user, plus the user and token rows."""
    tables = await db_session.run_sync(
        lambda sync: [
            name
            for name in inspect(sync.connection()).get_table_names()
            if any(
                c["name"] == "user_id"
                for c in inspect(sync.connection()).get_columns(name)
            )
        ]
    )
    assert {"plans", "tier_lists", "imported_squads"} <= set(tables)
    left: dict[str, int] = {}
    for table in tables:
        count = await db_session.scalar(
            text(f'SELECT count(*) FROM "{table}" WHERE user_id = :id'),  # noqa: S608
            {"id": user_id},
        )
        if count:
            left[table] = count
    if await db_session.get(User, user_id):
        left["users"] = 1
    tokens = await db_session.scalar(
        select(EmailToken).where(EmailToken.email == email)
    )
    if tokens:
        left["email_tokens"] = 1
    return left


async def test_delete_removes_every_session_of_the_user(
    signed_in: AsyncClient, db_session: AsyncSession, created_session_ids: list[str]
) -> None:
    user_id = (await stored_user(db_session)).id
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="https://test"
    ) as second:
        await sign_in(second, db_session)
        assert len(created_session_ids) == 2
        response = await signed_in.delete(
            "/api/me", headers=await csrf_headers(signed_in)
        )
        assert response.status_code == 204
        assert (await second.get("/api/session")).json()["user"] is None
    keys = [session_key(id) for id in created_session_ids]
    keys.append(user_sessions_key(user_id))
    assert await redis_client.exists(*keys) == 0


def cooldown_keys(user_id: int) -> list[str]:
    return [import_cooldown_key(user_id), refresh_cooldown_key(user_id)]


async def import_squad_then_link_team_2(
    signed_in: AsyncClient, db_session: AsyncSession
) -> User:
    """Imports team 1's squad, then makes the stored team ID 2."""
    user = await stored_user(db_session)
    user.fpl_team_id = TEAM_ID
    await db_session.flush()
    assert (await signed_in.get("/api/me/fpl-squad?gameweek=10")).status_code == 200
    user.fpl_team_id = 2
    await db_session.flush()
    return user


@pytest.mark.usefixtures("stored_players")
async def test_changing_the_team_deletes_the_imported_squads_and_cooldowns(
    signed_in: AsyncClient, db_session: AsyncSession, fake_fpl: FakeFpl
) -> None:
    user = await import_squad_then_link_team_2(signed_in, db_session)
    for key in cooldown_keys(user.id):
        await redis_client.set(key, 1)

    response = await patch_me(signed_in, {"fpl_team_id": TEAM_ID})

    assert response.status_code == 200
    assert await db_session.scalar(select(ImportedSquad)) is None
    assert await redis_client.exists(*cooldown_keys(user.id)) == 0


@pytest.mark.usefixtures("stored_players")
async def test_unlinking_the_team_deletes_the_imported_squads(
    signed_in: AsyncClient, db_session: AsyncSession, fake_fpl: FakeFpl
) -> None:
    await import_squad_then_link_team_2(signed_in, db_session)

    assert (await patch_me(signed_in, {"fpl_team_id": None})).status_code == 200

    assert await db_session.scalar(select(ImportedSquad)) is None


@pytest.mark.usefixtures("stored_players")
async def test_saving_the_same_team_keeps_the_imported_squads(
    signed_in: AsyncClient, db_session: AsyncSession, fake_fpl: FakeFpl
) -> None:
    user = await import_squad_then_link_team_2(signed_in, db_session)
    user.fpl_team_id = TEAM_ID
    await db_session.flush()

    assert (await patch_me(signed_in, {"fpl_team_id": TEAM_ID})).status_code == 200

    assert await db_session.scalar(select(ImportedSquad)) is not None


@pytest.mark.usefixtures("stored_players")
async def test_a_rejected_team_keeps_the_imported_squads(
    signed_in: AsyncClient, db_session: AsyncSession, fake_fpl: FakeFpl
) -> None:
    await import_squad_then_link_team_2(signed_in, db_session)

    assert (await patch_me(signed_in, {"fpl_team_id": 999})).status_code == 422

    assert await db_session.scalar(select(ImportedSquad)) is not None


@pytest.mark.usefixtures("stored_players")
async def test_the_new_team_gets_its_own_squad_after_a_change(
    signed_in: AsyncClient, db_session: AsyncSession, fake_fpl: FakeFpl
) -> None:
    await import_squad_then_link_team_2(signed_in, db_session)
    assert (await patch_me(signed_in, {"fpl_team_id": TEAM_ID})).status_code == 200
    calls = len(fake_fpl.requests)

    response = await refresh(signed_in)

    assert response.status_code == 200
    assert fake_fpl.requests[calls] == f"/api/entry/{TEAM_ID}/"


async def test_username_is_not_saved_when_the_team_is_unknown(
    signed_in: AsyncClient, db_session: AsyncSession, fake_fpl: FakeFpl
) -> None:
    username = (await stored_user(db_session)).username
    response = await patch_me(signed_in, {"username": "x_new", "fpl_team_id": 999})
    assert response.status_code == 422
    await db_session.refresh(await stored_user(db_session))
    assert (await stored_user(db_session)).username == username


@pytest.fixture
async def fresh_team_check_limit() -> AsyncIterator[None]:
    await delete_keys("rate:fpl-team-check:user:*")
    yield
    await delete_keys("rate:fpl-team-check:user:*")


@pytest.mark.usefixtures("fresh_team_check_limit")
async def test_team_checks_are_limited_per_user(
    signed_in: AsyncClient, fake_fpl: FakeFpl
) -> None:
    for _ in range(FPL_CHECKS_PER_WINDOW):
        assert (await patch_me(signed_in, {"fpl_team_id": TEAM_ID})).status_code == 200
    calls = len(fake_fpl.requests)
    response = await patch_me(signed_in, {"fpl_team_id": TEAM_ID})
    assert response.status_code == 429
    assert len(fake_fpl.requests) == calls


async def test_team_id_above_the_column_range_is_422(signed_in: AsyncClient) -> None:
    assert (await patch_me(signed_in, {"fpl_team_id": 2**31})).status_code == 422
