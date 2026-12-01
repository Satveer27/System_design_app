import pytest
from httpx import AsyncClient, Response

from app.auth.dependencies import get_session_store
from app.auth.sessions import (
    ANONYMOUS_LIFETIME_SECONDS,
    SIGNED_IN_LIFETIME_SECONDS,
)
from app.main import app
from app.redis_client import redis_client
from tests.fake_google import sign_in, start_sign_in


def set_cookie_attributes(response: Response) -> set[str]:
    attributes = response.headers["set-cookie"].split("; ")[1:]
    return {attribute.lower() for attribute in attributes}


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
    browser: AsyncClient,
) -> None:
    await sign_in(browser)

    body = (await browser.get("/api/session")).json()

    assert body.keys() == {"user", "csrf_token"}
    assert isinstance(body["user"].pop("id"), int)
    assert body["user"] == {
        "email": "manager@example.com",
        "username": None,
        "fpl_team_id": None,
    }


async def assert_session_lasts(
    browser: AsyncClient, response: Response, lifetime_seconds: int
) -> None:
    """The cookie is protected and expires with the session in Redis."""
    assert response.headers["set-cookie"].startswith("session_id=")
    assert set_cookie_attributes(response) >= {
        "httponly",
        "secure",
        "samesite=lax",
        "path=/",
        f"max-age={lifetime_seconds}",
    }
    stored = await redis_client.ttl(f"session:{browser.cookies['session_id']}")
    assert lifetime_seconds - 60 < stored <= lifetime_seconds


async def test_a_visitor_session_is_short_lived(browser: AsyncClient) -> None:
    response = await browser.get("/api/session")

    await assert_session_lasts(browser, response, ANONYMOUS_LIFETIME_SECONDS)


async def test_starting_a_sign_in_keeps_a_visitor_session_short_lived(
    browser: AsyncClient,
) -> None:
    for _ in range(2):
        await start_sign_in(browser)
        lifetime = await redis_client.ttl(f"session:{browser.cookies['session_id']}")

        assert 0 < lifetime <= ANONYMOUS_LIFETIME_SECONDS


async def test_a_signed_in_session_is_long_lived(browser: AsyncClient) -> None:
    response = await sign_in(browser)

    await assert_session_lasts(browser, response, SIGNED_IN_LIFETIME_SECONDS)


async def test_a_signed_in_session_stays_long_lived_when_signing_in_again(
    browser: AsyncClient,
) -> None:
    await sign_in(browser)

    await start_sign_in(browser)

    lifetime = await redis_client.ttl(f"session:{browser.cookies['session_id']}")
    assert lifetime > ANONYMOUS_LIFETIME_SECONDS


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
    browser: AsyncClient,
) -> None:
    old_token = await csrf_token(browser)
    old_id = browser.cookies["session_id"]

    await sign_in(browser)

    assert browser.cookies["session_id"] != old_id
    assert await csrf_token(browser) != old_token
    assert await redis_client.exists(f"session:{old_id}") == 0


async def test_an_unknown_session_id_is_replaced(browser: AsyncClient) -> None:
    response = await browser.get(
        "/api/session", headers={"Cookie": "session_id=chosen-by-the-client"}
    )

    assert response.json()["user"] is None
    assert response.headers["set-cookie"].startswith("session_id=")
    assert "chosen-by-the-client" not in response.headers["set-cookie"]


async def test_sign_out_ends_the_session(browser: AsyncClient) -> None:
    await sign_in(browser)
    session_id = browser.cookies["session_id"]

    response = await browser.post(
        "/api/auth/sign-out", headers={"X-CSRF-Token": await csrf_token(browser)}
    )

    assert response.status_code == 204
    assert response.content == b""
    assert "max-age=0" in set_cookie_attributes(response)
    assert await redis_client.exists(f"session:{session_id}") == 0
    replayed = await browser.get(
        "/api/session", headers={"Cookie": f"session_id={session_id}"}
    )
    assert replayed.json()["user"] is None


@pytest.mark.parametrize(
    "headers",
    [[], [(b"X-CSRF-Token", b"wrong")], [(b"X-CSRF-Token", b"wr\xf6ng")]],
)
async def test_a_missing_or_wrong_csrf_token_is_rejected(
    browser: AsyncClient, headers: list[tuple[bytes, bytes]]
) -> None:
    await sign_in(browser)

    response = await browser.post("/api/auth/sign-out", headers=headers)

    assert response.status_code == 403
    assert response.json() == {"detail": "Missing or invalid CSRF token"}
    assert (await browser.get("/api/session")).json()["user"] is not None


async def test_a_csrf_token_of_another_session_is_rejected(
    browser: AsyncClient,
) -> None:
    other_token = await csrf_token(browser)
    browser.cookies.clear()
    await sign_in(browser)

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
    assert schemas["User"]["required"] == ["id", "email", "username", "fpl_team_id"]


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
            "schema": {"type": "string"},
        }
    ]
    assert "parameters" not in paths["/api/session"]["get"]
    assert "parameters" not in paths["/api/health"]["get"]
