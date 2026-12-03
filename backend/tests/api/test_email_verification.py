from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from httpx import AsyncClient, Response
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.tokens import hash_token
from app.models import EmailToken, TokenPurpose, User
from app.redis_client import redis_client
from app.services.email_tokens import create_token, delete_tokens_for_email
from tests.accounts import API_URL, PASSWORD, SITE_URL
from tests.api.conftest import FakeEmailSender

LINK_INVALID = f"{SITE_URL}/sign-in?error=link_invalid"


def new_email() -> str:
    return f"{uuid4().hex}@example.com"


async def post(
    browser: AsyncClient, path: str, body: Mapping[str, object], method: str = "POST"
) -> Response:
    csrf_token = (await browser.get("/api/session")).json()["csrf_token"]
    return await browser.request(
        method, path, json=body, headers={"X-CSRF-Token": csrf_token}
    )


def new_username() -> str:
    return f"u_{uuid4().hex[:18]}"


async def sign_up(
    browser: AsyncClient,
    email: str,
    password: str = PASSWORD,
    username: str | None = None,
) -> Response:
    return await post(
        browser,
        "/api/auth/sign-up",
        {
            "email": email,
            "password": password,
            "username": new_username() if username is None else username,
            "return_to": "/plans",
        },
    )


def token_in(link: str) -> str:
    return parse_qs(urlsplit(link).query)["token"][0]


async def verify(browser: AsyncClient, token: str) -> Response:
    return await browser.get("/api/auth/verify-email", params={"token": token})


async def clear_cooldown(action: str, email: str) -> None:
    await redis_client.delete(f"rate:{action}:email:{hash_token(email)}")


async def signed_up_token(
    browser: AsyncClient, sender: FakeEmailSender, email: str
) -> str:
    assert (await sign_up(browser, email)).status_code == 202
    return token_in(sender.sent[-1][1])


async def stored_user(db_session: AsyncSession, email: str) -> User | None:
    return await db_session.scalar(select(User).where(User.email == email))


async def test_the_link_points_to_the_api_and_its_token_is_stored_hashed(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()
    token = await signed_up_token(browser, email_sender, address)

    assert email_sender.sent[0][1].startswith(f"{API_URL}/api/auth/verify-email?token=")
    [stored] = await db_session.scalars(
        select(EmailToken).where(EmailToken.email == address)
    )
    assert stored.purpose == TokenPurpose.VERIFY_EMAIL
    assert stored.token_hash == hash_token(token)
    assert token not in (stored.token_hash, stored.email, stored.return_to)
    assert stored.return_to == "/plans"
    remaining = stored.expires_at - datetime.now(UTC)
    assert timedelta(minutes=14) < remaining <= timedelta(minutes=15)


async def test_the_link_ignores_the_host_header(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    csrf_token = (await browser.get("/api/session")).json()["csrf_token"]

    await browser.post(
        "/api/auth/sign-up",
        json={"email": new_email(), "password": PASSWORD, "username": new_username()},
        headers={"X-CSRF-Token": csrf_token, "Host": "attacker.example.net"},
    )

    assert email_sender.sent[0][1].startswith(f"{API_URL}/")


async def test_the_link_verifies_the_account_and_signs_in(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()
    token = await signed_up_token(browser, email_sender, address)

    response = await verify(browser, token)

    assert response.status_code == 302
    assert response.headers["location"] == f"{SITE_URL}/plans"
    user = await stored_user(db_session, address)
    assert user is not None
    assert user.email_verified is True
    signed_in = (await browser.get("/api/session")).json()["user"]
    assert signed_in["email"] == address


async def test_a_link_works_only_once(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    token = await signed_up_token(browser, email_sender, new_email())
    first = await verify(browser, token)
    browser.cookies.clear()

    second = await verify(browser, token)

    assert first.headers["location"] == f"{SITE_URL}/plans"
    assert second.status_code == 302
    assert second.headers["location"] == LINK_INVALID
    assert (await browser.get("/api/session")).json()["user"] is None


async def test_an_expired_link_is_refused_and_the_account_stays_unverified(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()
    token = await signed_up_token(browser, email_sender, address)
    await db_session.execute(
        update(EmailToken).values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    )

    response = await verify(browser, token)

    assert response.headers["location"] == LINK_INVALID
    user = await stored_user(db_session, address)
    assert user is not None
    assert user.email_verified is False
    assert (await browser.get("/api/session")).json()["user"] is None


async def test_an_unknown_token_is_refused(browser: AsyncClient) -> None:
    response = await verify(browser, "unknown")

    assert response.status_code == 302
    assert response.headers["location"] == LINK_INVALID


async def test_a_missing_token_is_refused(browser: AsyncClient) -> None:
    response = await browser.get("/api/auth/verify-email")

    assert response.headers["location"] == LINK_INVALID


async def test_a_link_for_an_account_deleted_before_the_click_is_refused(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()
    token = await signed_up_token(browser, email_sender, address)
    await db_session.execute(delete(User).where(User.email == address))

    response = await verify(browser, token)

    assert response.headers["location"] == LINK_INVALID
    assert (await browser.get("/api/session")).json()["user"] is None


async def test_a_new_link_replaces_the_earlier_one(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    address = new_email()
    first = await signed_up_token(browser, email_sender, address)
    await clear_cooldown("sign-up", address)
    await post(
        browser, "/api/auth/sign-up/resend", {"email": address, "return_to": "/plans"}
    )
    second = token_in(email_sender.sent[-1][1])

    assert (await verify(browser, first)).headers["location"] == LINK_INVALID
    assert (await verify(browser, second)).headers["location"] == f"{SITE_URL}/plans"


async def test_the_old_sign_in_link_route_is_gone(browser: AsyncClient) -> None:
    response = await post(
        browser, "/api/auth/email-link", {"email": new_email(), "return_to": "/"}
    )

    assert response.status_code == 404


async def test_creating_a_token_deletes_expired_tokens(
    db_session: AsyncSession,
) -> None:
    db_session.add(
        EmailToken(
            token_hash="old",
            email="old@example.com",
            purpose=TokenPurpose.VERIFY_EMAIL,
            return_to="/",
            expires_at=datetime.now(UTC) - timedelta(minutes=1),
        )
    )
    await db_session.flush()

    address = new_email()
    await create_token(db_session, address, TokenPurpose.VERIFY_EMAIL)

    emails = list(await db_session.scalars(select(EmailToken.email)))
    assert "old@example.com" not in emails
    assert address in emails


async def test_deleting_an_address_removes_all_its_tokens_and_no_others(
    db_session: AsyncSession,
) -> None:
    leaving, staying = new_email(), new_email()
    await create_token(db_session, leaving, TokenPurpose.VERIFY_EMAIL)
    await create_token(db_session, leaving, TokenPurpose.PASSWORD_RESET)
    await create_token(db_session, staying, TokenPurpose.VERIFY_EMAIL)
    ours = select(EmailToken.email).where(EmailToken.email.in_([leaving, staying]))
    assert sorted(await db_session.scalars(ours)) == sorted([leaving, leaving, staying])

    await delete_tokens_for_email(db_session, leaving.upper())

    assert list(await db_session.scalars(ours)) == [staying]
