from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import pytest
from httpx import AsyncClient, Response
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.rate_limit import EMAIL_LINK_COOLDOWN_SECONDS
from app.auth.tokens import hash_token
from app.models import EmailToken, TokenPurpose, User
from app.redis_client import redis_client
from app.services.email_tokens import (
    create_token,
    delete_tokens_for_email,
)
from tests.api.conftest import FakeEmailSender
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


async def add_account(db_session: AsyncSession) -> str:
    email = new_email()
    db_session.add(User(email=email))
    await db_session.flush()
    return email


async def sent_token(browser: AsyncClient, sender: FakeEmailSender, email: str) -> str:
    assert (await request_link(browser, email)).status_code == 202
    return token_in(sender.sent[-1][1])


async def verify(browser: AsyncClient, token: str) -> Response:
    return await browser.get("/api/auth/email-link/verify", params={"token": token})


async def test_requesting_a_link_returns_202_and_sends_the_email(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = await add_account(db_session)

    response = await request_link(browser, f" {address.upper()} ")

    assert response.status_code == 202
    [(email, link)] = email_sender.sent
    assert email == address
    assert link.startswith(f"{API_URL}/api/auth/email-link/verify?token=")


async def test_the_token_is_stored_hashed(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    token = await sent_token(browser, email_sender, await add_account(db_session))

    [stored] = await db_session.scalars(select(EmailToken))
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
    assert list(await db_session.scalars(select(EmailToken))) == []


async def test_the_link_ignores_the_host_header(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    csrf_token = (await browser.get("/api/session")).json()["csrf_token"]

    await browser.post(
        "/api/auth/email-link",
        json={"email": await add_account(db_session), "return_to": "/"},
        headers={"X-CSRF-Token": csrf_token, "Host": "attacker.example.net"},
    )

    assert email_sender.sent[0][1].startswith(f"{API_URL}/")


async def test_requesting_a_link_deletes_expired_tokens(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    db_session.add(
        EmailToken(
            token_hash="old",
            email="old@example.com",
            purpose=TokenPurpose.SIGN_IN,
            return_to="/",
            expires_at=datetime.now(UTC) - timedelta(minutes=1),
        )
    )
    await db_session.flush()

    await request_link(browser, await add_account(db_session))

    hashes = list(await db_session.scalars(select(EmailToken.token_hash)))
    assert "old" not in hashes
    assert len(hashes) == 1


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


async def test_an_unknown_address_gets_the_same_response_and_no_email(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    known = await request_link(browser, await add_account(db_session))
    unknown = await request_link(browser, new_email())

    assert known.status_code == unknown.status_code == 202
    assert known.content == unknown.content == b""
    assert len(email_sender.sent) == 1
    assert len(list(await db_session.scalars(select(EmailToken)))) == 1


async def test_an_unknown_address_with_a_bad_return_to_is_refused_the_same_way(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    known = await request_link(browser, await add_account(db_session), "https://x.test")
    unknown = await request_link(browser, new_email(), "https://x.test")

    assert known.status_code == unknown.status_code == 400


async def test_using_a_link_signs_in_the_account_and_creates_no_user(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = await add_account(db_session)
    token = await sent_token(browser, email_sender, address)

    response = await verify(browser, token)

    assert response.status_code == 302
    assert response.headers["location"] == f"{SITE_URL}/plans"
    [user] = await db_session.scalars(select(User))
    assert user.email == address
    signed_in = (await browser.get("/api/session")).json()["user"]
    assert signed_in["email"] == address


async def test_a_link_for_an_account_deleted_before_the_click_is_refused(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = await add_account(db_session)
    token = await sent_token(browser, email_sender, address)
    await db_session.execute(delete(User).where(User.email == address))

    response = await verify(browser, token)

    assert response.headers["location"] == LINK_INVALID
    assert list(await db_session.scalars(select(User))) == []
    assert (await browser.get("/api/session")).json()["user"] is None


async def test_a_new_link_replaces_the_earlier_one(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = await add_account(db_session)
    first = await sent_token(browser, email_sender, address)
    await redis_client.delete(f"rate:email-link:email:{hash_token(address)}")
    second = await sent_token(browser, email_sender, address)

    assert (await verify(browser, first)).headers["location"] == LINK_INVALID
    assert (await verify(browser, second)).headers["location"] == f"{SITE_URL}/plans"


async def test_using_a_link_signs_in_an_existing_google_account(
    browser: AsyncClient,
    email_sender: FakeEmailSender,
    db_session: AsyncSession,
    google: FakeGoogle,
) -> None:
    google.profile["email"] = new_email()
    await sign_in(browser)
    browser.cookies.clear()
    token = await sent_token(browser, email_sender, str(google.profile["email"]))

    await browser.get("/api/auth/email-link/verify", params={"token": token})

    users = list(await db_session.scalars(select(User)))
    assert len(users) == 1
    assert users[0].google_account_id == "google-123"
    signed_in = (await browser.get("/api/session")).json()["user"]
    assert signed_in["id"] == users[0].id


async def test_a_link_works_only_once(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    token = await sent_token(browser, email_sender, await add_account(db_session))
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
    token = await sent_token(browser, email_sender, await add_account(db_session))
    await db_session.execute(
        update(EmailToken).values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    )

    response = await verify(browser, token)

    assert response.headers["location"] == LINK_INVALID
    assert (await browser.get("/api/session")).json()["user"] is None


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
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    same = await add_account(db_session)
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


async def test_an_unknown_address_has_the_same_cooldown(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    same = new_email()

    first = await request_link(browser, same)
    second = await request_link(browser, same)

    assert (first.status_code, second.status_code) == (202, 429)


async def test_sign_in_links_are_not_limited_per_ip(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    statuses = [
        (await request_link(browser, await add_account(db_session))).status_code
        for _ in range(11)
    ]

    assert statuses == [202] * 11
    assert len(email_sender.sent) == 11


async def test_deleting_an_address_removes_all_its_tokens_and_no_others(
    db_session: AsyncSession,
) -> None:
    leaving, staying = new_email(), new_email()
    await create_token(db_session, leaving, TokenPurpose.SIGN_IN)
    await create_token(db_session, leaving, TokenPurpose.PASSWORD_RESET)
    await create_token(db_session, staying, TokenPurpose.SIGN_IN)
    live = await db_session.scalars(select(EmailToken.email))
    assert sorted(live) == sorted([leaving, leaving, staying])

    await delete_tokens_for_email(db_session, leaving.upper())

    assert list(await db_session.scalars(select(EmailToken.email))) == [staying]
