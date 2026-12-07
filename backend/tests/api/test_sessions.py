import time

import pytest
from httpx import AsyncClient, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_session_store
from app.auth.sessions import (
    SESSION_LIFETIME_SECONDS,
    SessionData,
    SessionStore,
    session_key,
    user_sessions_key,
)
from app.auth.visitors import VISITOR_LIFETIME_SECONDS
from app.main import app
from app.models import User
from app.redis_client import redis_client
from tests.accounts import EMAIL, USERNAME, sign_in


async def csrf_token(browser: AsyncClient) -> str:
    token = (await browser.get("/api/session")).json()["csrf_token"]
    assert isinstance(token, str)
    return token


async def test_a_visitor_gets_a_session_and_csrf_token(browser: AsyncClient) -> None:
    response = await browser.get("/api/session")

    assert response.status_code == 200
    body = response.json()
    assert body.keys() == {"user", "csrf_token"}
    assert body["user"] is None
    assert len(body["csrf_token"]) >= 32
    assert await csrf_token(browser) == body["csrf_token"]


async def test_a_signed_in_session_has_exactly_the_user_fields(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    await sign_in(browser, db_session)

    body = (await browser.get("/api/session")).json()

    assert body.keys() == {"user", "csrf_token"}
    assert isinstance(body["user"].pop("id"), int)
    assert body["user"] == {
        "email": EMAIL,
        "username": USERNAME,
        "fpl_team_id": None,
    }


def assert_protected_cookie(
    response: Response, name: str, lifetime_seconds: int
) -> None:
    [cookie] = [
        header
        for header in response.headers.get_list("set-cookie")
        if header.startswith(f"{name}=") and "Max-Age=0" not in header
    ]
    attributes = {attribute.lower() for attribute in cookie.split("; ")[1:]}
    assert attributes >= {
        "httponly",
        "secure",
        "samesite=lax",
        "path=/",
        f"max-age={lifetime_seconds}",
    }


async def test_a_visitor_is_not_stored(
    browser: AsyncClient, created_session_ids: list[str]
) -> None:
    session = await browser.get("/api/session")

    assert_protected_cookie(session, "visitor", VISITOR_LIFETIME_SECONDS)
    assert "session_id" not in browser.cookies
    assert not any(
        header.startswith("session_id=")
        for header in session.headers.get_list("set-cookie")
    )
    assert created_session_ids == []


async def test_a_signed_in_session_is_stored_in_redis_with_an_expiry(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    response = await sign_in(browser, db_session)

    assert_protected_cookie(response, "session_id", SESSION_LIFETIME_SECONDS)
    assert "visitor" not in browser.cookies
    key = f"session:{browser.cookies['session_id']}"
    assert await redis_client.exists(key) == 1
    assert 0 < await redis_client.ttl(key) <= SESSION_LIFETIME_SECONDS


async def test_a_tampered_visitor_cookie_is_ignored(browser: AsyncClient) -> None:
    token = await csrf_token(browser)
    tampered = "x" + browser.cookies["visitor"]
    browser.cookies.clear()

    response = await browser.post(
        "/api/auth/sign-out",
        headers={"Cookie": f"visitor={tampered}", "X-CSRF-Token": token},
    )

    assert response.status_code == 403


async def test_an_expired_visitor_cookie_is_ignored(
    browser: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    token = await csrf_token(browser)
    later = time.time() + VISITOR_LIFETIME_SECONDS + 1
    monkeypatch.setattr(time, "time", lambda: later)

    response = await browser.post("/api/auth/sign-out", headers={"X-CSRF-Token": token})

    assert response.status_code == 403


async def test_a_visitor_can_sign_out(browser: AsyncClient) -> None:
    response = await browser.post(
        "/api/auth/sign-out", headers={"X-CSRF-Token": await csrf_token(browser)}
    )

    assert response.status_code == 204


async def test_a_read_request_does_not_load_the_session(
    browser: AsyncClient,
) -> None:
    def unavailable_store() -> None:
        return None

    app.dependency_overrides[get_session_store] = unavailable_store

    response = await browser.get(
        "/api/health", headers={"Cookie": "session_id=anything"}
    )

    assert response.status_code == 200


async def test_signing_in_rotates_the_session_id_and_csrf_token(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    visitor_token = await csrf_token(browser)
    await sign_in(browser, db_session)
    first_token = await csrf_token(browser)
    first_id = browser.cookies["session_id"]

    await sign_in(browser, db_session)

    assert browser.cookies["session_id"] != first_id
    assert await csrf_token(browser) not in {visitor_token, first_token}
    assert await redis_client.exists(f"session:{first_id}") == 0


async def test_an_unknown_session_id_gets_a_visitor_cookie(
    browser: AsyncClient,
) -> None:
    response = await browser.get(
        "/api/session", headers={"Cookie": "session_id=chosen-by-the-client"}
    )

    assert response.json()["user"] is None
    assert response.headers["set-cookie"].startswith("visitor=")
    assert "chosen-by-the-client" not in response.headers["set-cookie"]


async def test_sign_out_ends_the_session(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    await sign_in(browser, db_session)
    session_id = browser.cookies["session_id"]

    response = await browser.post(
        "/api/auth/sign-out", headers={"X-CSRF-Token": await csrf_token(browser)}
    )

    assert response.status_code == 204
    assert response.content == b""
    assert any(
        header.startswith("session_id=") and "Max-Age=0" in header
        for header in response.headers.get_list("set-cookie")
    )
    assert await redis_client.exists(f"session:{session_id}") == 0
    replayed = await browser.get(
        "/api/session", headers={"Cookie": f"session_id={session_id}"}
    )
    assert replayed.json()["user"] is None


async def test_sign_out_removes_only_its_session_from_the_users_set(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    await sign_in(browser, db_session)
    user_id = (await db_session.scalars(select(User.id))).one()
    other = await SessionStore(redis_client).create(SessionData(user_id=user_id))

    await browser.post(
        "/api/auth/sign-out", headers={"X-CSRF-Token": await csrf_token(browser)}
    )

    remaining = await redis_client.smembers(user_sessions_key(user_id))
    assert remaining == {other.id}
    await redis_client.delete(session_key(other.id))


@pytest.mark.parametrize(
    "headers",
    [[], [(b"X-CSRF-Token", b"wrong")], [(b"X-CSRF-Token", b"wr\xf6ng")]],
)
async def test_a_missing_or_wrong_csrf_token_is_rejected(
    browser: AsyncClient,
    db_session: AsyncSession,
    headers: list[tuple[bytes, bytes]],
) -> None:
    await sign_in(browser, db_session)

    response = await browser.post("/api/auth/sign-out", headers=headers)

    assert response.status_code == 403
    assert response.json() == {
        "detail": "Missing or invalid CSRF token",
        "code": "csrf_rejected",
    }
    assert (await browser.get("/api/session")).json()["user"] is not None


async def test_a_csrf_token_of_another_session_is_rejected(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    other_token = await csrf_token(browser)
    browser.cookies.clear()
    await sign_in(browser, db_session)

    response = await browser.post(
        "/api/auth/sign-out", headers={"X-CSRF-Token": other_token}
    )

    assert response.status_code == 403


async def test_a_change_without_a_session_is_rejected(browser: AsyncClient) -> None:
    response = await browser.post(
        "/api/auth/sign-out", headers={"X-CSRF-Token": "token"}
    )

    assert response.status_code == 403


async def test_openapi_describes_the_session_response(browser: AsyncClient) -> None:
    schemas = (await browser.get("/openapi.json")).json()["components"]["schemas"]

    assert schemas["SessionResponse"]["required"] == ["user", "csrf_token"]
    assert schemas["User"]["required"] == [
        "id",
        "email",
        "username",
        "fpl_team_id",
    ]


async def test_openapi_requires_the_csrf_header_only_on_changes(
    browser: AsyncClient,
) -> None:
    await browser.get("/openapi.json")
    paths = (await browser.get("/openapi.json")).json()["paths"]

    assert paths["/api/auth/sign-out"]["post"]["parameters"] == [
        {
            "name": "X-CSRF-Token",
            "in": "header",
            "required": True,
            "description": "The CSRF token from GET /api/session.",
            "schema": {"type": "string"},
        }
    ]
    assert "parameters" not in paths["/api/session"]["get"]
    assert "parameters" not in paths["/api/health"]["get"]


async def test_a_stored_session_in_an_unknown_shape_is_ignored(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    await sign_in(browser, db_session)
    key = f"session:{browser.cookies['session_id']}"
    await redis_client.set(key, '{"user": "old format"}', keepttl=True)

    response = await browser.get("/api/session")

    assert response.status_code == 200
    assert response.json()["user"] is None
