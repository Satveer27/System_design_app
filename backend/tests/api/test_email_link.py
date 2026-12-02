from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import pytest
from httpx import AsyncClient, Response
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.rate_limit import EMAIL_LINK_COOLDOWN_SECONDS
from app.auth.tokens import hash_token
from app.models import EmailSignInToken, User
from app.redis_client import redis_client
from app.services.email_sign_in import (
    create_sign_in_token,
    delete_sign_in_tokens,
)
from tests.api.conftest import FakeEmailSender
from tests.conftest import delete_keys
from tests.fake_google import API_URL, SITE_URL, FakeGoogle, sign_in

LINK_INVALID = f"{SITE_URL}/sign-in?error=link_invalid"


def new_email() -> str:
    return f"{uuid4().hex}@example.com"


async def request_link(
    browser: AsyncClient, email: str | None = None, return_to: str = "/plans"
) -> Response:
    email = email or new_email()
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
    address = new_email()

    response = await request_link(browser, f" {address.upper()} ")

    assert response.status_code == 202
    [(email, link)] = email_sender.sent
    assert email == address
    assert link.startswith(f"{API_URL}/api/auth/email-link/verify?token=")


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
    response = await request_link(browser, f"not-an-email-{uuid4().hex}")

    assert response.status_code == 202
    assert email_sender.sent == []


@pytest.mark.parametrize(
    "address",
    [
        "a@example.com, b@example.com",
        "a@example.com;b@example.com",
        "a@example.com b@example.com",
        "Name <a@example.com>",
        '"Name" a@example.com',
        "a@b@example.com",
        "a@localhost",
    ],
)
async def test_only_a_single_plain_address_is_sent_or_stored(
    browser: AsyncClient,
    email_sender: FakeEmailSender,
    db_session: AsyncSession,
    address: str,
) -> None:
    response = await request_link(browser, address.replace("a@", f"{uuid4().hex}@"))

    assert response.status_code == 202
    assert email_sender.sent == []
    assert list(await db_session.scalars(select(EmailSignInToken))) == []


async def test_the_link_ignores_the_host_header(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    csrf_token = (await browser.get("/api/session")).json()["csrf_token"]

    await browser.post(
        "/api/auth/email-link",
        json={"email": new_email(), "return_to": "/"},
        headers={"X-CSRF-Token": csrf_token, "Host": "attacker.example.net"},
    )

    assert email_sender.sent[0][1].startswith(f"{API_URL}/")


async def test_requesting_a_link_deletes_expired_tokens(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    db_session.add(
        EmailSignInToken(
            token_hash="old",
            email="old@example.com",
            return_to="/",
            expires_at=datetime.now(UTC) - timedelta(minutes=1),
        )
    )
    await db_session.flush()

    await request_link(browser)

    hashes = list(await db_session.scalars(select(EmailSignInToken.token_hash)))
    assert "old" not in hashes
    assert len(hashes) == 1


async def test_an_ip_refused_request_does_not_count_against_the_address(
    browser: AsyncClient, email_sender: FakeEmailSender, client_ip: str
) -> None:
    victim = new_email()
    for _ in range(10):
        await request_link(browser)
    for _ in range(3):
        assert (await request_link(browser, victim)).status_code == 429

    await delete_keys(f"rate:email-link:ip:{client_ip}")

    assert (await request_link(browser, victim)).status_code == 202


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
    known = new_email()
    db_session.add(User(email=known))
    await db_session.flush()

    response = await request_link(browser, known)

    assert response.status_code == 202
    assert response.content == b""
    assert len(email_sender.sent) == 1


async def test_using_a_link_creates_the_user_and_signs_in(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()
    token = await sent_token(browser, email_sender, email=address)

    response = await browser.get("/api/auth/email-link/verify", params={"token": token})

    assert response.status_code == 302
    assert response.headers["location"] == f"{SITE_URL}/plans"
    [user] = await db_session.scalars(select(User))
    assert user.email == address
    signed_in = (await browser.get("/api/session")).json()["user"]
    assert signed_in["email"] == address


async def test_using_a_link_signs_in_an_existing_google_account(
    browser: AsyncClient,
    email_sender: FakeEmailSender,
    db_session: AsyncSession,
    google: FakeGoogle,
) -> None:
    google.profile["email"] = new_email()
    await sign_in(browser)
    browser.cookies.clear()
    token = await sent_token(browser, email_sender, email=str(google.profile["email"]))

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


async def test_an_address_can_ask_again_only_after_the_cooldown(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    same = new_email()
    first = await request_link(browser, same)
    second = await request_link(browser, same)

    assert (first.status_code, second.status_code) == (202, 429)
    assert second.json() == {"detail": "Too many requests, try again later"}
    assert len(email_sender.sent) == 1
    key = f"rate:email-link:email:{hash_token(same)}"
    assert 0 < await redis_client.ttl(key) <= EMAIL_LINK_COOLDOWN_SECONDS

    await redis_client.delete(key)

    assert (await request_link(browser, same)).status_code == 202
    assert len(email_sender.sent) == 2


async def test_requests_from_one_ip_are_rate_limited(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    statuses = [
        (await request_link(browser, new_email())).status_code for _ in range(11)
    ]

    assert statuses == [202] * 10 + [429]
    assert (await request_link(browser)).json() == {
        "detail": "Too many requests, try again later"
    }


async def test_deleting_an_address_removes_all_its_tokens_and_no_others(
    db_session: AsyncSession,
) -> None:
    leaving, staying = new_email(), new_email()
    for address in (leaving, leaving, staying):
        await create_sign_in_token(db_session, address, "/")
    live = await db_session.scalars(select(EmailSignInToken.email))
    assert sorted(live) == sorted([leaving, leaving, staying])

    await delete_sign_in_tokens(db_session, leaving.upper())

    assert list(await db_session.scalars(select(EmailSignInToken.email))) == [staying]
