from urllib.parse import parse_qs, urlsplit

import pytest
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import app
from app.models import User
from app.redis_client import redis_client
from tests.fake_google import SITE_URL, FakeGoogle, sign_in, start_sign_in


def assert_sign_in_failed(response: Response, error: str = "google_failed") -> None:
    assert response.status_code == 302
    assert response.headers["location"] == f"{SITE_URL}/sign-in?error={error}"


async def stored_users(db_session: AsyncSession) -> list[User]:
    return list(await db_session.scalars(select(User)))


async def signed_in_user(browser: AsyncClient) -> dict[str, object] | None:
    user = (await browser.get("/api/session")).json()["user"]
    assert user is None or isinstance(user, dict)
    return user


async def test_start_redirects_to_google(browser: AsyncClient) -> None:
    response = await browser.get("/api/auth/google/start")

    assert response.status_code == 302
    location = urlsplit(response.headers["location"])
    assert f"{location.scheme}://{location.netloc}{location.path}" == (
        "https://accounts.google.com/o/oauth2/v2/auth"
    )
    query = parse_qs(location.query)
    assert len(query.pop("state")[0]) >= 32
    assert query == {
        "client_id": ["test-client-id"],
        "redirect_uri": ["https://test/api/auth/google/callback"],
        "response_type": ["code"],
        "scope": ["openid email"],
    }


async def test_a_new_user_is_created_and_redirected(
    browser: AsyncClient, db_session: AsyncSession, google: FakeGoogle
) -> None:
    response = await sign_in(browser, "/plans?gameweek=3")

    assert response.status_code == 302
    assert response.headers["location"] == f"{SITE_URL}/plans?gameweek=3"
    [user] = await stored_users(db_session)
    assert user.email == "manager@example.com"
    assert user.google_account_id == "google-123"
    assert user.username is None
    assert user.fpl_team_id is None
    assert user.created_at is not None
    assert parse_qs(google.requests[0].content.decode()) == {
        "code": ["code"],
        "client_id": ["test-client-id"],
        "client_secret": ["test-client-secret"],
        "redirect_uri": ["https://test/api/auth/google/callback"],
        "grant_type": ["authorization_code"],
    }
    assert google.requests[1].headers["authorization"] == "Bearer token"


async def test_return_to_defaults_to_the_home_page(browser: AsyncClient) -> None:
    start = await browser.get("/api/auth/google/start")
    state = parse_qs(urlsplit(start.headers["location"]).query)["state"][0]

    response = await browser.get(
        "/api/auth/google/callback", params={"code": "code", "state": state}
    )

    assert response.headers["location"] == f"{SITE_URL}/"


async def test_a_returning_user_is_not_created_again(
    browser: AsyncClient, db_session: AsyncSession, google: FakeGoogle
) -> None:
    await sign_in(browser)
    first_user = await signed_in_user(browser)
    google.profile["email"] = "renamed@example.com"

    await sign_in(browser)

    assert await signed_in_user(browser) == first_user
    assert len(await stored_users(db_session)) == 1


async def test_emails_are_stored_in_lower_case(
    browser: AsyncClient, db_session: AsyncSession, google: FakeGoogle
) -> None:
    google.profile["email"] = "Manager@Example.com"

    await sign_in(browser)

    [user] = await stored_users(db_session)
    assert user.email == "manager@example.com"


@pytest.mark.parametrize(
    "return_to",
    [
        "",
        "plans",
        "https://evil.example",
        "//evil.example",
        "/\\evil.example",
        "/\t/evil.example",
        "/\n/evil.example",
        "/" + "a" * 2000,
    ],
)
async def test_start_rejects_a_return_to_outside_the_site(
    browser: AsyncClient, return_to: str
) -> None:
    response = await browser.get(
        "/api/auth/google/start", params={"return_to": return_to}
    )

    assert response.status_code == 400
    assert response.json() == {"detail": "return_to must be a path on this site"}


@pytest.mark.parametrize("state", ["wrong", "wröng", "", None])
async def test_a_bad_state_value_is_rejected(
    browser: AsyncClient,
    db_session: AsyncSession,
    google: FakeGoogle,
    state: str | None,
) -> None:
    await start_sign_in(browser)
    params = {"code": "code"} if state is None else {"code": "code", "state": state}

    response = await browser.get("/api/auth/google/callback", params=params)

    assert_sign_in_failed(response)
    assert google.requests == []
    assert await stored_users(db_session) == []
    assert await signed_in_user(browser) is None


async def test_a_state_from_another_browser_is_rejected(
    browser: AsyncClient, google: FakeGoogle
) -> None:
    state = await start_sign_in(browser)
    browser.cookies.clear()

    response = await browser.get(
        "/api/auth/google/callback", params={"code": "code", "state": state}
    )

    assert_sign_in_failed(response)
    assert google.requests == []


async def test_a_state_is_cleared_by_signing_in(
    browser: AsyncClient, google: FakeGoogle
) -> None:
    state = await start_sign_in(browser)
    params = {"code": "code", "state": state}
    await browser.get("/api/auth/google/callback", params=params)

    response = await browser.get("/api/auth/google/callback", params=params)

    assert_sign_in_failed(response)
    assert len(google.requests) == 2


async def test_a_cancelled_sign_in_is_rejected(
    browser: AsyncClient, google: FakeGoogle
) -> None:
    state = await start_sign_in(browser)

    response = await browser.get(
        "/api/auth/google/callback",
        params={"error": "access_denied", "state": state},
    )

    assert_sign_in_failed(response)
    assert google.requests == []


async def test_a_failed_code_exchange_signs_nobody_in(
    browser: AsyncClient, db_session: AsyncSession, google: FakeGoogle
) -> None:
    google.token_status = 500

    response = await sign_in(browser)

    assert_sign_in_failed(response)
    assert await stored_users(db_session) == []


async def test_an_unexpected_google_profile_is_rejected(
    browser: AsyncClient, db_session: AsyncSession, google: FakeGoogle
) -> None:
    del google.profile["sub"]

    response = await sign_in(browser)

    assert_sign_in_failed(response)
    assert await stored_users(db_session) == []


async def test_an_unverified_email_is_rejected(
    browser: AsyncClient, db_session: AsyncSession, google: FakeGoogle
) -> None:
    google.profile["email_verified"] = False

    response = await sign_in(browser)

    assert_sign_in_failed(response)
    assert await stored_users(db_session) == []


async def test_an_email_of_another_account_is_rejected(
    browser: AsyncClient, db_session: AsyncSession, google: FakeGoogle
) -> None:
    await sign_in(browser)
    browser.cookies.clear()
    google.profile["sub"] = "google-456"

    response = await sign_in(browser)

    assert_sign_in_failed(response, "email_in_use")
    assert len(await stored_users(db_session)) == 1
    assert await signed_in_user(browser) is None


async def test_losing_a_race_to_create_the_user_is_rejected(
    browser: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    await sign_in(browser)
    browser.cookies.clear()

    async def find_nothing(*args: object) -> None:
        """Both lookups run before the other sign-in has saved the user."""

    with monkeypatch.context() as patch:
        patch.setattr(db_session, "scalar", find_nothing)
        response = await sign_in(browser)

    assert_sign_in_failed(response)
    assert len(await stored_users(db_session)) == 1
    assert await signed_in_user(browser) is None


@pytest.mark.parametrize(
    "path", ["/api/auth/google/start", "/api/auth/google/callback"]
)
async def test_google_routes_are_limited_per_ip(
    browser: AsyncClient, google: FakeGoogle, client_ip: str, path: str
) -> None:
    allowed = [await browser.get(path) for _ in range(10)]

    refused = await browser.get(path)

    assert 429 not in {response.status_code for response in allowed}
    assert refused.status_code == 429
    assert refused.json() == {"detail": "Too many requests, try again later"}
    assert google.requests == []
    assert 0 < await redis_client.ttl(f"rate:{path}:{client_ip}") <= 60
    transport = ASGITransport(app=app, client=("10.0.0.2", 50000))
    async with AsyncClient(transport=transport, base_url="https://test") as other:
        assert (await other.get(path)).status_code != 429


async def test_a_failed_sign_in_logs_why(
    browser: AsyncClient, google: FakeGoogle, caplog: pytest.LogCaptureFixture
) -> None:
    google.token_status = 500

    await sign_in(browser)

    [record] = [r for r in caplog.records if r.name == "app.api.auth"]
    assert record.levelname == "WARNING"
    assert record.getMessage() == (
        "Google sign-in failed: Google sign-in failed, try again (HTTPStatusError)"
    )
    assert record.exc_info is None


async def test_the_log_of_a_failed_sign_in_has_no_profile_details(
    browser: AsyncClient, google: FakeGoogle, caplog: pytest.LogCaptureFixture
) -> None:
    google.profile = {"sub": "1", "email": "me@x.co"}

    await sign_in(browser)

    assert "ValidationError" in caplog.text
    assert "me@x.co" not in caplog.text


async def test_a_refused_email_is_logged(
    browser: AsyncClient, google: FakeGoogle, caplog: pytest.LogCaptureFixture
) -> None:
    await sign_in(browser)
    browser.cookies.clear()
    google.profile["sub"] = "google-456"

    await sign_in(browser)

    [record] = [r for r in caplog.records if r.name == "app.api.auth"]
    assert record.getMessage() == (
        "Google sign-in failed: This email belongs to another account (no cause)"
    )
