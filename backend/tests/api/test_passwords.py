from collections.abc import Mapping
from datetime import UTC, datetime, timedelta

import pytest
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.passwords import verify_password
from app.auth.sessions import session_key
from app.auth.tokens import hash_token
from app.main import app
from app.models import EmailToken, TokenPurpose, User
from app.redis_client import redis_client
from app.services import email_accounts
from tests.accounts import EMAIL, PASSWORD, SITE_URL, add_account, sign_in
from tests.api.conftest import FakeEmailSender
from tests.api.test_email_verification import (
    LINK_INVALID,
    clear_cooldown,
    new_email,
    new_username,
    post,
    sign_up,
    stored_user,
    token_in,
    verify,
)

OTHER_PASSWORD = "another long password"
INVALID_RETURN_TO = {
    "detail": "return_to must be a path on this site",
    "code": "invalid_return_to",
}
BAD_CREDENTIALS = {
    "detail": "Incorrect email or password",
    "code": "invalid_credentials",
}
NOT_VERIFIED = {
    "detail": "Confirm your email address before signing in",
    "code": "email_not_verified",
}
RATE_LIMITED = {"detail": "Too many requests, try again later", "code": "rate_limited"}
ACCOUNT_EXISTS = {
    "detail": "An account with this email already exists",
    "code": "account_exists",
}
USERNAME_TAKEN = {"detail": "Username taken", "code": "username_taken"}
ARGON2_HASH = (
    "$argon2id$v=19$m=65536,t=3,p=4$WfXaKCZnzFaKAefRjqPD0w"
    "$Cyp/clFdbYNp02/8sb8pWu5vMJmxnbXueG8BIuAXvjk"
)
PASSWORD_OF_72_BYTES = "é" * 36
PASSWORD_OF_73_BYTES = "é" * 36 + "a"


async def sign_in_with(browser: AsyncClient, email: str, password: str) -> Response:
    return await post(
        browser, "/api/auth/sign-in", {"email": email, "password": password}
    )


async def add_user(db_session: AsyncSession, verified: bool = True) -> User:
    return await add_account(db_session, new_email(), new_username(), verified=verified)


async def stored_tokens(db_session: AsyncSession, *emails: str) -> list[EmailToken]:
    tokens = select(EmailToken).where(EmailToken.email.in_(emails))
    return list(await db_session.scalars(tokens))


async def current_user(browser: AsyncClient) -> dict[str, object] | None:
    user = (await browser.get("/api/session")).json()["user"]
    assert user is None or isinstance(user, dict)
    return user


# Sign-up


async def test_sign_up_creates_an_unverified_account_and_sends_a_link(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()

    response = await sign_up(browser, f" {address.upper()} ")

    assert response.status_code == 202
    assert response.content == b""
    [(sent_to, _)] = email_sender.sent
    assert sent_to == address
    user = await stored_user(db_session, address)
    assert user is not None
    assert user.email_verified is False
    assert user.password_hash is not None
    assert PASSWORD not in user.password_hash
    assert await verify_password(user.password_hash, PASSWORD)
    assert await current_user(browser) is None


async def test_a_short_password_is_refused(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()

    response = await sign_up(browser, address, "too short")

    assert response.status_code == 422
    assert email_sender.sent == []
    assert await stored_user(db_session, address) is None


async def test_the_password_is_stored_as_a_bcrypt_hash(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()

    await sign_up(browser, address)

    user = await stored_user(db_session, address)
    assert user is not None
    assert user.password_hash is not None
    assert user.password_hash.startswith("$2b$12$")


async def test_a_password_of_72_bytes_is_accepted(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()

    response = await sign_up(browser, address, PASSWORD_OF_72_BYTES)

    assert response.status_code == 202
    user = await stored_user(db_session, address)
    assert user is not None
    assert await verify_password(user.password_hash, PASSWORD_OF_72_BYTES)


async def test_a_password_over_72_bytes_is_refused(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()

    response = await sign_up(browser, address, PASSWORD_OF_73_BYTES)

    assert response.status_code == 422
    [error] = response.json()["detail"]
    assert error["loc"] == ["body", "password"]
    assert error["msg"] == "Value error, Password must be at most 72 bytes"
    assert email_sender.sent == []
    assert await stored_user(db_session, address) is None


async def test_sign_up_stores_the_username(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()

    await sign_up(browser, address, username="Manager_01")

    user = await stored_user(db_session, address)
    assert user is not None
    assert user.username == "Manager_01"


@pytest.mark.parametrize(
    "username", ["ab", "a" * 21, "has space", "dash-name", "dot.name", "émile", ""]
)
async def test_an_invalid_username_is_refused(
    browser: AsyncClient,
    email_sender: FakeEmailSender,
    db_session: AsyncSession,
    username: str,
) -> None:
    address = new_email()

    response = await sign_up(browser, address, username=username)

    assert response.status_code == 422
    assert await stored_user(db_session, address) is None


@pytest.mark.parametrize("username", ["a_1", "A" * 20])
async def test_usernames_at_the_limits_are_accepted(
    browser: AsyncClient, email_sender: FakeEmailSender, username: str
) -> None:
    response = await sign_up(browser, new_email(), username=username)

    assert response.status_code == 202


async def test_a_missing_username_is_refused(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    response = await post(
        browser, "/api/auth/sign-up", {"email": new_email(), "password": PASSWORD}
    )

    assert response.status_code == 422


async def test_a_taken_username_in_any_case_returns_409(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    taken = new_username()
    await add_account(db_session, new_email(), taken)
    address = new_email()

    response = await sign_up(browser, address, username=taken.upper())

    assert response.status_code == 409
    assert response.json() == USERNAME_TAKEN
    assert email_sender.sent == []
    assert await stored_user(db_session, address) is None


async def test_sign_up_with_an_invalid_address_returns_202_and_stores_nothing(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    first, second = new_email(), new_email()

    response = await sign_up(browser, f"{first}, {second}")

    assert response.status_code == 202
    assert email_sender.sent == []
    for address in (first, second, f"{first}, {second}"):
        assert await stored_user(db_session, address) is None
    assert await stored_tokens(db_session, first, second, f"{first}, {second}") == []


async def test_sign_up_for_a_verified_account_returns_409_and_changes_nothing(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)
    old_hash = user.password_hash

    response = await sign_up(browser, user.email.upper(), OTHER_PASSWORD)

    assert response.status_code == 409
    assert response.json() == ACCOUNT_EXISTS
    assert email_sender.sent == []
    assert await stored_tokens(db_session, user.email) == []
    assert user.password_hash == old_hash


async def test_sign_up_again_replaces_an_unverified_accounts_details(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()
    await sign_up(browser, address, username="first_name")
    await clear_cooldown("sign-up", address)

    response = await sign_up(browser, address, OTHER_PASSWORD, username="second_name")

    assert response.status_code == 202
    assert response.content == b""
    [(_, first_link), (sent_to, second_link)] = email_sender.sent
    assert sent_to == address
    users = list(await db_session.scalars(select(User).where(User.email == address)))
    assert [(user.username, user.email_verified) for user in users] == [
        ("second_name", False)
    ]
    assert await verify_password(users[0].password_hash, OTHER_PASSWORD)
    assert not await verify_password(users[0].password_hash, PASSWORD)
    assert (await verify(browser, token_in(first_link))).headers["location"] == (
        LINK_INVALID
    )
    assert (await verify(browser, token_in(second_link))).headers["location"] == (
        f"{SITE_URL}/plans"
    )


async def test_a_squatted_address_ends_up_with_the_owners_password(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    victim = new_email()
    await sign_up(browser, victim, "attackers password")
    await clear_cooldown("sign-up", victim)
    await sign_up(browser, victim, OTHER_PASSWORD)
    await verify(browser, token_in(email_sender.sent[-1][1]))
    browser.cookies.clear()

    attacker = await sign_in_with(browser, victim, "attackers password")
    owner = await sign_in_with(browser, victim, OTHER_PASSWORD)

    assert (attacker.status_code, owner.status_code) == (401, 200)


async def test_sign_up_again_may_keep_the_same_username_in_any_case(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()
    await sign_up(browser, address, username="same_name")
    await clear_cooldown("sign-up", address)

    response = await sign_up(browser, address, username="SAME_NAME")

    assert response.status_code == 202
    user = await stored_user(db_session, address)
    assert user is not None
    assert user.username == "SAME_NAME"


async def test_sign_up_again_with_another_accounts_username_returns_409(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    taken = await add_user(db_session)
    address = new_email()
    await sign_up(browser, address, username="first_name")
    await clear_cooldown("sign-up", address)

    response = await sign_up(browser, address, OTHER_PASSWORD, taken.username)

    assert response.status_code == 409
    assert response.json() == USERNAME_TAKEN
    assert len(email_sender.sent) == 1
    user = await stored_user(db_session, address)
    assert user is not None
    assert user.username == "first_name"
    assert await verify_password(user.password_hash, PASSWORD)


async def test_sign_up_again_within_the_cooldown_sends_no_new_link(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()
    await sign_up(browser, address, username="first_name")

    response = await sign_up(browser, address, OTHER_PASSWORD, "second_name")

    assert response.status_code == 202
    assert response.content == b""
    [(_, link)] = email_sender.sent
    user = await stored_user(db_session, address)
    assert user is not None
    assert user.username == "second_name"
    assert await verify_password(user.password_hash, OTHER_PASSWORD)
    assert (await verify(browser, token_in(link))).headers["location"] == (
        f"{SITE_URL}/plans"
    )
    browser.cookies.clear()
    assert (await sign_in_with(browser, address, OTHER_PASSWORD)).status_code == 200


async def test_a_resend_by_the_squatter_cannot_block_the_owners_sign_up(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    victim = new_email()
    await sign_up(browser, victim, "attackers password")
    await clear_cooldown("sign-up", victim)
    await post(browser, "/api/auth/sign-up/resend", {"email": victim})

    owner_sign_up = await sign_up(browser, victim, OTHER_PASSWORD)
    await verify(browser, token_in(email_sender.sent[-1][1]))
    browser.cookies.clear()

    assert owner_sign_up.status_code == 202
    assert len(email_sender.sent) == 2
    assert (await sign_in_with(browser, victim, "attackers password")).status_code == (
        401
    )
    assert (await sign_in_with(browser, victim, OTHER_PASSWORD)).status_code == 200


async def test_a_new_address_signs_up_after_a_resend_for_it(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    address = new_email()
    await post(browser, "/api/auth/sign-up/resend", {"email": address})

    assert (await sign_up(browser, address)).status_code == 202


async def test_losing_a_sign_up_race_returns_409_and_sends_nothing(
    browser: AsyncClient,
    email_sender: FakeEmailSender,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    taken = await add_user(db_session)
    find_user = email_accounts.find_user
    lookups: list[str] = []

    async def miss_the_first_lookup(db: AsyncSession, email: str) -> User | None:
        """The first lookup runs before the other sign-up has saved its user."""
        lookups.append(email)
        return None if len(lookups) == 1 else await find_user(db, email)

    monkeypatch.setattr(email_accounts, "find_user", miss_the_first_lookup)

    response = await sign_up(browser, taken.email)

    assert response.status_code == 409
    assert response.json() == ACCOUNT_EXISTS
    assert email_sender.sent == []


async def test_a_bad_return_to_is_refused_whether_or_not_the_account_exists(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)
    body = {
        "password": PASSWORD,
        "username": new_username(),
        "return_to": "https://evil.test",
    }

    known = await post(browser, "/api/auth/sign-up", {"email": user.email, **body})
    unknown = await post(browser, "/api/auth/sign-up", {"email": new_email(), **body})

    assert known.status_code == unknown.status_code == 400
    assert known.json() == unknown.json() == INVALID_RETURN_TO


async def test_a_bad_address_still_returns_202_and_creates_nothing_after_409s(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)

    taken = await sign_up(browser, user.email)
    invalid = await sign_up(browser, f"{new_email()}; {user.email}")

    assert (taken.status_code, invalid.status_code) == (409, 202)
    assert email_sender.sent == []


async def test_sign_ups_from_one_ip_are_limited_to_five_in_fifteen_minutes(
    browser: AsyncClient, email_sender: FakeEmailSender, client_ip: str
) -> None:
    statuses = [(await sign_up(browser, new_email())).status_code for _ in range(6)]

    assert statuses == [202] * 5 + [429]
    assert len(email_sender.sent) == 5
    window = await redis_client.ttl(f"rate:sign-up:ip:{client_ip}")
    assert 14 * 60 < window <= 15 * 60


async def test_an_ip_refused_sign_up_creates_nothing(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    for _ in range(5):
        await sign_up(browser, new_email())
    refused = new_email()

    assert (await sign_up(browser, refused)).status_code == 429
    assert await stored_user(db_session, refused) is None


@pytest.mark.parametrize(
    ("path", "body"),
    [
        (
            "/api/auth/sign-up",
            {"email": "a@example.com", "password": "secret-password"},
        ),
        ("/api/auth/sign-up", {"password": "secret-password", "username": "abc"}),
        ("/api/auth/password-reset/confirm", {"password": "secret-password"}),
        ("/api/auth/sign-in", {"password": "secret-password"}),
    ],
)
async def test_a_validation_error_does_not_echo_the_submitted_values(
    browser: AsyncClient,
    email_sender: FakeEmailSender,
    path: str,
    body: dict[str, str],
) -> None:
    response = await post(browser, path, body)

    assert response.status_code == 422
    assert "secret-password" not in response.text
    for error in response.json()["detail"]:
        assert error.keys() == {"loc", "msg", "type"}


async def test_sign_up_without_a_csrf_token_is_refused(browser: AsyncClient) -> None:
    response = await browser.post(
        "/api/auth/sign-up", json={"email": new_email(), "password": PASSWORD}
    )

    assert response.status_code == 403


# Resending the verification email


async def resend(
    browser: AsyncClient, email: str, return_to: str = "/plans"
) -> Response:
    return await post(
        browser, "/api/auth/sign-up/resend", {"email": email, "return_to": return_to}
    )


async def test_resend_sends_a_new_link_to_an_unverified_account(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()
    await sign_up(browser, address)
    await clear_cooldown("sign-up", address)

    response = await resend(browser, f" {address.upper()} ")

    assert response.status_code == 202
    assert response.content == b""
    [(_, first), (sent_to, second)] = email_sender.sent
    assert sent_to == address
    assert (await verify(browser, token_in(first))).headers["location"] == LINK_INVALID
    assert (await verify(browser, token_in(second))).headers["location"] == (
        f"{SITE_URL}/plans"
    )
    user = await stored_user(db_session, address)
    assert user is not None
    assert user.email_verified is True
    assert await verify_password(user.password_hash, PASSWORD)


async def test_resend_works_after_the_first_link_expired(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()
    await sign_up(browser, address)
    await clear_cooldown("sign-up", address)
    await db_session.execute(
        update(EmailToken).values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    )

    assert (await resend(browser, address)).status_code == 202
    assert len(email_sender.sent) == 2


async def test_resend_for_an_address_with_no_account_sends_nothing(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()

    response = await resend(browser, address)

    assert response.status_code == 202
    assert response.content == b""
    assert email_sender.sent == []
    assert await stored_tokens(db_session, address) == []


async def test_resend_for_a_verified_account_sends_nothing(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)

    assert (await resend(browser, user.email)).status_code == 202
    assert email_sender.sent == []
    assert await stored_tokens(db_session, user.email) == []


async def test_resend_with_a_bad_return_to_is_refused_whether_or_not_it_exists(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    unverified = await add_user(db_session, verified=False)

    known = await resend(browser, unverified.email, "https://evil.test")
    unknown = await resend(browser, new_email(), "https://evil.test")

    assert known.status_code == unknown.status_code == 400
    assert known.json() == unknown.json() == INVALID_RETURN_TO
    assert email_sender.sent == []


async def test_a_refused_return_to_does_not_start_the_resend_cooldown(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    unverified = await add_user(db_session, verified=False)

    refused = await resend(browser, unverified.email, "https://evil.test")
    accepted = await resend(browser, unverified.email)

    assert (refused.status_code, accepted.status_code) == (400, 202)
    assert len(email_sender.sent) == 1


async def test_resend_shares_the_sign_up_cooldown(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    address = new_email()
    await sign_up(browser, address)

    response = await resend(browser, address)

    assert response.status_code == 429
    assert response.json() == RATE_LIMITED
    assert len(email_sender.sent) == 1


async def test_resend_is_not_limited_per_ip(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    statuses = [(await resend(browser, new_email())).status_code for _ in range(11)]

    assert statuses == [202] * 11


async def test_resend_without_a_csrf_token_is_refused(browser: AsyncClient) -> None:
    response = await browser.post(
        "/api/auth/sign-up/resend", json={"email": new_email()}
    )

    assert response.status_code == 403


# Sign-in with a password


async def test_sign_in_with_the_right_password_starts_a_session(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)

    response = await sign_in_with(browser, f" {user.email.upper()} ", PASSWORD)

    assert response.status_code == 200
    assert response.json() == {
        "id": user.id,
        "email": user.email,
        "username": user.username,
        "fpl_team_id": None,
    }
    signed_in = await current_user(browser)
    assert signed_in is not None
    assert signed_in["id"] == user.id


async def test_every_kind_of_bad_sign_in_gets_the_same_401(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    verified = await add_user(db_session)
    unverified = await add_user(db_session, verified=False)

    wrong = await sign_in_with(browser, verified.email, OTHER_PASSWORD)
    unknown = await sign_in_with(browser, new_email(), PASSWORD)
    unverified_wrong = await sign_in_with(browser, unverified.email, OTHER_PASSWORD)

    for response in (wrong, unknown, unverified_wrong):
        assert response.status_code == 401
        assert response.json() == BAD_CREDENTIALS
    assert await current_user(browser) is None


async def test_an_unverified_account_with_the_right_password_gets_403(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    user = await add_user(db_session, verified=False)

    response = await sign_in_with(browser, user.email, PASSWORD)

    assert response.status_code == 403
    assert response.json() == NOT_VERIFIED
    assert await current_user(browser) is None


async def test_after_verifying_the_password_signs_in(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    address = new_email()
    await sign_up(browser, address)
    await verify(browser, token_in(email_sender.sent[0][1]))
    browser.cookies.clear()

    assert (await sign_in_with(browser, address, PASSWORD)).status_code == 200


async def test_sign_in_without_a_csrf_token_is_refused(browser: AsyncClient) -> None:
    response = await browser.post(
        "/api/auth/sign-in", json={"email": new_email(), "password": PASSWORD}
    )

    assert response.status_code == 403


async def test_ten_failed_sign_ins_block_the_email_for_fifteen_minutes(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)
    statuses = [
        (await sign_in_with(browser, user.email, OTHER_PASSWORD)).status_code
        for _ in range(10)
    ]

    right = await sign_in_with(browser, f" {user.email.upper()} ", PASSWORD)

    assert statuses == [401] * 10
    assert right.status_code == 429
    assert right.json() == RATE_LIMITED
    assert await current_user(browser) is None
    window = await redis_client.ttl(
        f"rate:sign-in-failed:email:{hash_token(user.email)}"
    )
    assert 14 * 60 < window <= 15 * 60


async def test_failed_sign_ins_for_one_email_do_not_block_another(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    blocked, other = await add_user(db_session), await add_user(db_session)
    for _ in range(10):
        await sign_in_with(browser, blocked.email, OTHER_PASSWORD)

    assert (await sign_in_with(browser, other.email, PASSWORD)).status_code == 200


async def test_a_failed_sign_in_limit_follows_the_email_across_ips(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)
    for _ in range(10):
        await sign_in_with(browser, user.email, OTHER_PASSWORD)

    async with AsyncClient(
        transport=ASGITransport(app=app, client=("10.255.0.1", 50000)),
        base_url="https://test",
    ) as elsewhere:
        response = await sign_in_with(elsewhere, user.email, PASSWORD)

    assert response.status_code == 429


async def test_successful_sign_ins_are_not_failures(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)

    statuses = [
        (await sign_in_with(browser, user.email, PASSWORD)).status_code
        for _ in range(11)
    ]

    assert statuses == [200] * 11


async def test_unverified_sign_ins_with_the_right_password_are_not_failures(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    user = await add_user(db_session, verified=False)

    statuses = [
        (await sign_in_with(browser, user.email, PASSWORD)).status_code
        for _ in range(11)
    ]

    assert statuses == [403] * 11


async def test_sign_ins_from_one_ip_are_limited_to_twenty_a_minute(
    browser: AsyncClient, db_session: AsyncSession, client_ip: str
) -> None:
    statuses = [
        (await sign_in_with(browser, new_email(), PASSWORD)).status_code
        for _ in range(20)
    ]
    user = await add_user(db_session)

    response = await sign_in_with(browser, user.email, PASSWORD)

    assert statuses == [401] * 20
    assert response.status_code == 429
    assert response.json() == RATE_LIMITED
    window = await redis_client.ttl(f"rate:sign-in:ip:{client_ip}")
    assert 0 < window <= 60


async def test_a_password_over_72_bytes_fails_sign_in_without_an_error(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)

    response = await sign_in_with(browser, user.email, PASSWORD_OF_73_BYTES)

    assert response.status_code == 401
    assert response.json() == BAD_CREDENTIALS


async def test_an_account_with_an_argon2_hash_cannot_sign_in(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)
    user.password_hash = ARGON2_HASH
    await db_session.flush()

    response = await sign_in_with(browser, user.email, PASSWORD)

    assert response.status_code == 401
    assert response.json() == BAD_CREDENTIALS


# Password reset


async def request_reset(browser: AsyncClient, email: str) -> Response:
    return await post(browser, "/api/auth/password-reset", {"email": email})


async def test_a_reset_link_for_an_account_points_to_the_site(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)

    response = await request_reset(browser, user.email)

    assert response.status_code == 202
    assert response.content == b""
    [(sent_to, link)] = email_sender.sent
    assert sent_to == user.email
    assert link.startswith(f"{SITE_URL}/reset-password?token=")
    [stored] = await stored_tokens(db_session, user.email)
    assert stored.purpose == TokenPurpose.PASSWORD_RESET


async def test_a_reset_for_an_unknown_address_looks_the_same_and_sends_nothing(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()

    response = await request_reset(browser, address)

    assert response.status_code == 202
    assert response.content == b""
    assert email_sender.sent == []
    assert await stored_tokens(db_session, address) == []


async def test_a_reset_for_an_unverified_account_sends_nothing(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session, verified=False)

    assert (await request_reset(browser, user.email)).status_code == 202
    assert email_sender.sent == []
    assert await stored_tokens(db_session, user.email) == []


async def test_a_second_reset_for_the_same_address_is_rate_limited(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)

    first = await request_reset(browser, user.email)
    second = await request_reset(browser, user.email)

    assert (first.status_code, second.status_code) == (202, 429)
    assert len(email_sender.sent) == 1


async def test_password_resets_are_not_limited_per_ip(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    statuses = [
        (await request_reset(browser, (await add_user(db_session)).email)).status_code
        for _ in range(11)
    ]

    assert statuses == [202] * 11
    assert len(email_sender.sent) == 11


async def reset_token(
    browser: AsyncClient, email_sender: FakeEmailSender, user: User
) -> str:
    await request_reset(browser, user.email)
    return token_in(email_sender.sent[-1][1])


async def confirm_reset(
    browser: AsyncClient, token: str, password: str = OTHER_PASSWORD
) -> Response:
    return await post(
        browser,
        "/api/auth/password-reset/confirm",
        {"token": token, "password": password},
    )


async def test_confirming_a_reset_replaces_the_password(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)
    token = await reset_token(browser, email_sender, user)

    response = await confirm_reset(browser, token)

    assert response.status_code == 204
    assert (await sign_in_with(browser, user.email, PASSWORD)).status_code == 401
    assert (await sign_in_with(browser, user.email, OTHER_PASSWORD)).status_code == 200


async def test_a_new_reset_link_replaces_the_earlier_one(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)
    first = await reset_token(browser, email_sender, user)
    await clear_cooldown("password-reset", user.email)
    second = await reset_token(browser, email_sender, user)

    assert (await confirm_reset(browser, first)).status_code == 400
    assert (await confirm_reset(browser, second)).status_code == 204


async def test_a_reset_link_works_once(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)
    token = await reset_token(browser, email_sender, user)
    await confirm_reset(browser, token)

    again = await confirm_reset(browser, token, "a third long password")

    assert again.status_code == 400
    assert again.json() == {
        "detail": "This reset link is invalid or has expired",
        "code": "invalid_reset_link",
    }
    assert (await sign_in_with(browser, user.email, OTHER_PASSWORD)).status_code == 200


async def test_an_expired_reset_link_is_refused(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)
    token = await reset_token(browser, email_sender, user)
    await db_session.execute(
        update(EmailToken).values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    )

    assert (await confirm_reset(browser, token)).status_code == 400


async def test_an_unknown_reset_token_is_refused(browser: AsyncClient) -> None:
    assert (await confirm_reset(browser, "unknown")).status_code == 400


async def test_a_short_new_password_is_refused_and_keeps_the_link_usable(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)
    token = await reset_token(browser, email_sender, user)

    short = await confirm_reset(browser, token, "too short")

    assert short.status_code == 422
    assert (await confirm_reset(browser, token)).status_code == 204


async def test_a_new_password_over_72_bytes_is_refused_by_reset(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)
    token = await reset_token(browser, email_sender, user)

    response = await confirm_reset(browser, token, PASSWORD_OF_73_BYTES)

    assert response.status_code == 422
    assert (await confirm_reset(browser, token)).status_code == 204


async def assert_every_session_ended(
    sessions: list[AsyncClient], created_session_ids: list[str]
) -> None:
    for session in sessions:
        assert await current_user(session) is None
    keys = [session_key(id) for id in created_session_ids]
    assert keys
    assert await redis_client.exists(*keys) == 0


async def test_confirming_a_reset_signs_out_every_session(
    browser: AsyncClient,
    email_sender: FakeEmailSender,
    db_session: AsyncSession,
    created_session_ids: list[str],
) -> None:
    address = new_email()
    await sign_in(browser, db_session, address)
    user = await stored_user(db_session, address)
    assert user is not None
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="https://test"
    ) as second:
        await sign_in(second, db_session, address)
        token = await reset_token(browser, email_sender, user)

        response = await confirm_reset(browser, token)

        assert response.status_code == 204
        await assert_every_session_ended([browser, second], created_session_ids)
    assert (await sign_in_with(browser, address, OTHER_PASSWORD)).status_code == 200


async def test_a_refused_reset_signs_nobody_out(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    await sign_in(browser, db_session)

    assert (await confirm_reset(browser, "unknown")).status_code == 400
    assert await current_user(browser) is not None


async def test_a_verification_link_cannot_reset_a_password(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    await sign_up(browser, new_email())

    response = await confirm_reset(browser, token_in(email_sender.sent[0][1]))

    assert response.status_code == 400


async def test_a_reset_link_cannot_verify_or_sign_anyone_in(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)
    token = await reset_token(browser, email_sender, user)

    response = await verify(browser, token)

    assert response.headers["location"] == LINK_INVALID
    assert await current_user(browser) is None


async def test_an_account_without_a_password_sets_one_by_reset(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = User(email=new_email(), username=new_username(), email_verified=True)
    db_session.add(user)
    await db_session.flush()
    assert (await sign_in_with(browser, user.email, PASSWORD)).status_code == 401
    token = await reset_token(browser, email_sender, user)

    await confirm_reset(browser, token)

    assert (await sign_in_with(browser, user.email, OTHER_PASSWORD)).status_code == 200


# Changing the password while signed in


async def put_password(browser: AsyncClient, body: Mapping[str, object]) -> Response:
    return await post(browser, "/api/me/password", body, method="PUT")


async def test_changing_the_password_needs_the_current_one(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    await sign_in(browser, db_session)
    user = await stored_user(db_session, "manager@example.com")
    assert user is not None

    missing = await put_password(browser, {"password": OTHER_PASSWORD})
    wrong = await put_password(
        browser, {"current_password": OTHER_PASSWORD, "password": OTHER_PASSWORD}
    )
    right = await put_password(
        browser, {"current_password": PASSWORD, "password": OTHER_PASSWORD}
    )

    assert (missing.status_code, wrong.status_code, right.status_code) == (
        422,
        400,
        204,
    )
    assert wrong.json() == {
        "detail": "Current password is incorrect",
        "code": "wrong_current_password",
    }
    assert await verify_password(user.password_hash, OTHER_PASSWORD)
    browser.cookies.clear()
    assert (await sign_in_with(browser, user.email, OTHER_PASSWORD)).status_code == 200


async def test_a_short_new_password_is_refused_in_settings(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    await sign_in(browser, db_session)

    response = await put_password(
        browser, {"current_password": PASSWORD, "password": "short"}
    )

    assert response.status_code == 422


async def test_a_new_password_over_72_bytes_is_refused_in_settings(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    await sign_in(browser, db_session)

    response = await put_password(
        browser, {"current_password": PASSWORD, "password": PASSWORD_OF_73_BYTES}
    )

    assert response.status_code == 422
    assert await current_user(browser) is not None


async def test_changing_the_password_signs_out_every_session_including_this_one(
    browser: AsyncClient, db_session: AsyncSession, created_session_ids: list[str]
) -> None:
    await sign_in(browser, db_session)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="https://test"
    ) as second:
        await sign_in(second, db_session)

        response = await put_password(
            browser, {"current_password": PASSWORD, "password": OTHER_PASSWORD}
        )

        assert response.status_code == 204
        assert any(
            header.startswith("session_id=") and "Max-Age=0" in header
            for header in response.headers.get_list("set-cookie")
        )
        await assert_every_session_ended([browser, second], created_session_ids)
    assert (await sign_in_with(browser, EMAIL, OTHER_PASSWORD)).status_code == 200


async def test_a_wrong_current_password_signs_nobody_out(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    await sign_in(browser, db_session)

    response = await put_password(
        browser, {"current_password": OTHER_PASSWORD, "password": OTHER_PASSWORD}
    )

    assert response.status_code == 400
    assert await current_user(browser) is not None


async def test_five_wrong_current_passwords_block_changes_for_fifteen_minutes(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    await sign_in(browser, db_session)
    user = await stored_user(db_session, EMAIL)
    assert user is not None
    wrong = {"current_password": OTHER_PASSWORD, "password": OTHER_PASSWORD}
    statuses = [(await put_password(browser, wrong)).status_code for _ in range(5)]

    right = await put_password(
        browser, {"current_password": PASSWORD, "password": OTHER_PASSWORD}
    )

    assert statuses == [400] * 5
    assert right.status_code == 429
    assert right.json() == RATE_LIMITED
    assert await verify_password(user.password_hash, PASSWORD)
    window = await redis_client.ttl(f"rate:password-change-failed:user:{user.id}")
    assert 14 * 60 < window <= 15 * 60


async def test_changing_the_password_signed_out_returns_401(
    browser: AsyncClient,
) -> None:
    response = await put_password(
        browser, {"current_password": PASSWORD, "password": OTHER_PASSWORD}
    )

    assert response.status_code == 401
