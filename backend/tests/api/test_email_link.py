from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

from httpx import AsyncClient, Response
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.tokens import hash_token
from app.models import EmailSignInToken, User
from tests.api.conftest import FakeEmailSender
from tests.fake_google import SITE_URL, sign_in

LINK_INVALID = f"{SITE_URL}/sign-in?error=link_invalid"


async def request_link(
    browser: AsyncClient, email: str = "new@example.com", return_to: str = "/plans"
) -> Response:
    csrf_token = (await browser.get("/api/session")).json()["csrf_token"]
    return await browser.post(
        "/api/auth/email-link",
        json={"email": email, "return_to": return_to},
        headers={"X-CSRF-Token": csrf_token},
    )


def token_in(link: str) -> str:
    return parse_qs(urlsplit(link).query)["token"][0]


async def sent_token(
    browser: AsyncClient, sender: FakeEmailSender, **kwargs: str
) -> str:
    assert (await request_link(browser, **kwargs)).status_code == 202
    return token_in(sender.sent[-1][1])


async def test_requesting_a_link_returns_202_and_sends_the_email(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    response = await request_link(browser, " New@Example.com ")

    assert response.status_code == 202
    [(email, link)] = email_sender.sent
    assert email == "new@example.com"
    assert link.startswith("https://test/api/auth/email-link/verify?token=")


async def test_the_token_is_stored_hashed(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    token = await sent_token(browser, email_sender)

    [stored] = await db_session.scalars(select(EmailSignInToken))
    assert stored.token_hash == hash_token(token)
    assert token not in (stored.token_hash, stored.email, stored.return_to)
    assert stored.return_to == "/plans"
    remaining = stored.expires_at - datetime.now(UTC)
    assert timedelta(minutes=14) < remaining <= timedelta(minutes=15)


async def test_an_invalid_email_still_returns_202_without_sending(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    response = await request_link(browser, "not-an-email")

    assert response.status_code == 202
    assert email_sender.sent == []


async def test_an_invalid_return_to_is_refused(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    response = await request_link(browser, return_to="https://evil.test")

    assert response.status_code == 400
    assert email_sender.sent == []


async def test_requesting_without_a_csrf_token_is_refused(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    response = await browser.post(
        "/api/auth/email-link", json={"email": "a@example.com", "return_to": "/"}
    )

    assert response.status_code == 403


async def test_an_existing_account_gets_the_same_response(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    db_session.add(User(email="known@example.com"))
    await db_session.flush()

    response = await request_link(browser, "known@example.com")

    assert response.status_code == 202
    assert response.content == b""
    assert len(email_sender.sent) == 1


async def test_using_a_link_creates_the_user_and_signs_in(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    token = await sent_token(browser, email_sender)

    response = await browser.get("/api/auth/email-link/verify", params={"token": token})

    assert response.status_code == 302
    assert response.headers["location"] == f"{SITE_URL}/plans"
    [user] = await db_session.scalars(select(User))
    assert user.email == "new@example.com"
    signed_in = (await browser.get("/api/session")).json()["user"]
    assert signed_in["email"] == "new@example.com"


async def test_using_a_link_signs_in_an_existing_google_account(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    await sign_in(browser)
    await browser.post("/api/auth/sign-out", headers={"X-CSRF-Token": "x"})
    browser.cookies.clear()
    token = await sent_token(browser, email_sender, email="manager@example.com")

    await browser.get("/api/auth/email-link/verify", params={"token": token})

    users = list(await db_session.scalars(select(User)))
    assert len(users) == 1
    assert users[0].google_account_id == "google-123"
    signed_in = (await browser.get("/api/session")).json()["user"]
    assert signed_in["id"] == users[0].id


async def test_a_link_works_only_once(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    token = await sent_token(browser, email_sender)
    first = await browser.get("/api/auth/email-link/verify", params={"token": token})
    browser.cookies.clear()

    second = await browser.get("/api/auth/email-link/verify", params={"token": token})

    assert first.headers["location"] == f"{SITE_URL}/plans"
    assert second.status_code == 302
    assert second.headers["location"] == LINK_INVALID
    assert (await browser.get("/api/session")).json()["user"] is None


async def test_an_expired_link_is_refused(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    token = await sent_token(browser, email_sender)
    await db_session.execute(
        update(EmailSignInToken).values(
            expires_at=datetime.now(UTC) - timedelta(seconds=1)
        )
    )

    response = await browser.get("/api/auth/email-link/verify", params={"token": token})

    assert response.headers["location"] == LINK_INVALID
    assert list(await db_session.scalars(select(User))) == []


async def test_an_unknown_token_is_refused(browser: AsyncClient) -> None:
    response = await browser.get(
        "/api/auth/email-link/verify", params={"token": "unknown"}
    )

    assert response.status_code == 302
    assert response.headers["location"] == LINK_INVALID


async def test_a_missing_token_is_refused(browser: AsyncClient) -> None:
    response = await browser.get("/api/auth/email-link/verify")

    assert response.headers["location"] == LINK_INVALID


async def test_requests_for_one_email_are_rate_limited(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    statuses = [
        (await request_link(browser, "same@example.com")).status_code for _ in range(4)
    ]

    assert statuses == [202, 202, 202, 429]
    assert len(email_sender.sent) == 3


async def test_requests_from_one_ip_are_rate_limited(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    statuses = [
        (await request_link(browser, f"user{number}@example.com")).status_code
        for number in range(11)
    ]

    assert statuses == [202] * 10 + [429]
    assert (await request_link(browser, "user0@example.com")).json() == {
        "detail": "Too many requests, try again later"
    }
