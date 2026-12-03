from collections.abc import Mapping
from datetime import UTC, datetime, timedelta

from httpx import AsyncClient, Response
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.passwords import hash_password, verify_password
from app.models import EmailToken, TokenPurpose, User
from tests.api.conftest import FakeEmailSender
from tests.api.test_email_verification import (
    LINK_INVALID,
    PASSWORD,
    clear_cooldown,
    new_email,
    post,
    sign_up,
    stored_user,
    token_in,
    verify,
)
from tests.fake_google import SITE_URL, FakeGoogle, sign_in

OTHER_PASSWORD = "another long password"
BAD_CREDENTIALS = {"detail": "Incorrect email or password"}
NOT_VERIFIED = {"detail": "Confirm your email address before signing in"}
RATE_LIMITED = {"detail": "Too many requests, try again later"}
ACCOUNT_EXISTS = {"detail": "An account with this email already exists"}


async def sign_in_with(browser: AsyncClient, email: str, password: str) -> Response:
    return await post(
        browser, "/api/auth/sign-in", {"email": email, "password": password}
    )


async def add_user(
    db_session: AsyncSession,
    password: str | None = PASSWORD,
    verified: bool = True,
) -> User:
    user = User(
        email=new_email(),
        password_hash=await hash_password(password) if password else None,
        email_verified=verified,
    )
    db_session.add(user)
    await db_session.flush()
    return user


async def stored_tokens(db_session: AsyncSession) -> list[EmailToken]:
    return list(await db_session.scalars(select(EmailToken)))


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


async def test_sign_up_with_an_invalid_address_returns_202_and_stores_nothing(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    response = await sign_up(browser, f"{new_email()}, {new_email()}")

    assert response.status_code == 202
    assert email_sender.sent == []
    assert list(await db_session.scalars(select(User))) == []
    assert await stored_tokens(db_session) == []


async def test_sign_up_for_a_verified_account_returns_409_and_changes_nothing(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)
    old_hash = user.password_hash

    response = await sign_up(browser, user.email.upper(), OTHER_PASSWORD)

    assert response.status_code == 409
    assert response.json() == ACCOUNT_EXISTS
    assert email_sender.sent == []
    assert await stored_tokens(db_session) == []
    assert user.password_hash == old_hash


async def test_sign_up_for_an_unverified_account_returns_409_and_changes_nothing(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()
    await sign_up(browser, address)

    response = await sign_up(browser, address, OTHER_PASSWORD)

    assert response.status_code == 409
    assert response.json() == ACCOUNT_EXISTS
    assert len(email_sender.sent) == 1
    [user] = await db_session.scalars(select(User))
    assert user.email_verified is False
    assert await verify_password(user.password_hash, PASSWORD)


async def test_a_bad_return_to_is_refused_whether_or_not_the_account_exists(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)
    body = {"password": PASSWORD, "return_to": "https://evil.test"}

    known = await post(browser, "/api/auth/sign-up", {"email": user.email, **body})
    unknown = await post(browser, "/api/auth/sign-up", {"email": new_email(), **body})

    assert known.status_code == unknown.status_code == 400


async def test_a_bad_address_still_returns_202_and_creates_nothing_after_409s(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)

    taken = await sign_up(browser, user.email)
    invalid = await sign_up(browser, f"{new_email()}; {user.email}")

    assert (taken.status_code, invalid.status_code) == (409, 202)
    assert email_sender.sent == []


async def test_sign_ups_from_one_ip_are_rate_limited(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    statuses = [(await sign_up(browser, new_email())).status_code for _ in range(11)]

    assert statuses == [202] * 10 + [429]
    assert len(email_sender.sent) == 10


async def test_an_ip_refused_sign_up_creates_nothing(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    for _ in range(10):
        await sign_up(browser, new_email())
    refused = new_email()

    assert (await sign_up(browser, refused)).status_code == 429
    assert await stored_user(db_session, refused) is None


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
    response = await resend(browser, new_email())

    assert response.status_code == 202
    assert response.content == b""
    assert email_sender.sent == []
    assert await stored_tokens(db_session) == []


async def test_resend_for_a_verified_account_sends_nothing(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)

    assert (await resend(browser, user.email)).status_code == 202
    assert email_sender.sent == []
    assert await stored_tokens(db_session) == []


async def test_resend_with_a_bad_return_to_is_refused_whether_or_not_it_exists(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    unverified = await add_user(db_session, verified=False)

    known = await resend(browser, unverified.email, "https://evil.test")
    unknown = await resend(browser, new_email(), "https://evil.test")

    assert known.status_code == unknown.status_code == 400
    assert email_sender.sent == []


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
        "username": None,
        "fpl_team_id": None,
        "has_password": True,
    }
    signed_in = await current_user(browser)
    assert signed_in is not None
    assert signed_in["id"] == user.id


async def test_every_kind_of_bad_sign_in_gets_the_same_401(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    with_password = await add_user(db_session)
    without_password = await add_user(db_session, password=None)
    unverified = await add_user(db_session, verified=False)

    wrong = await sign_in_with(browser, with_password.email, OTHER_PASSWORD)
    no_password = await sign_in_with(browser, without_password.email, PASSWORD)
    unknown = await sign_in_with(browser, new_email(), PASSWORD)
    unverified_wrong = await sign_in_with(browser, unverified.email, OTHER_PASSWORD)

    for response in (wrong, no_password, unknown, unverified_wrong):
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


async def test_sign_in_is_not_rate_limited(
    browser: AsyncClient, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)
    statuses = [
        (await sign_in_with(browser, user.email, OTHER_PASSWORD)).status_code
        for _ in range(11)
    ]

    assert statuses == [401] * 11
    assert (await sign_in_with(browser, user.email, PASSWORD)).status_code == 200


# Google sign-in and email accounts


async def test_google_takes_over_an_unverified_email_account(
    browser: AsyncClient,
    email_sender: FakeEmailSender,
    db_session: AsyncSession,
    google: FakeGoogle,
) -> None:
    address = new_email()
    await sign_up(browser, address)
    google.profile["email"] = address

    response = await sign_in(browser)

    assert response.status_code == 302
    [user] = await db_session.scalars(select(User))
    assert user.google_account_id == "google-123"
    assert user.email_verified is True
    assert user.password_hash is None
    assert await stored_tokens(db_session) == []
    browser.cookies.clear()
    assert (await sign_in_with(browser, address, PASSWORD)).status_code == 401


async def test_google_is_refused_for_a_verified_email_account(
    browser: AsyncClient, db_session: AsyncSession, google: FakeGoogle
) -> None:
    user = await add_user(db_session)
    google.profile["email"] = user.email

    response = await sign_in(browser)

    assert response.headers["location"] == f"{SITE_URL}/sign-in?error=email_in_use"
    assert user.google_account_id is None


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
    [stored] = await stored_tokens(db_session)
    assert stored.purpose == TokenPurpose.PASSWORD_RESET


async def test_a_reset_for_an_unknown_address_looks_the_same_and_sends_nothing(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    response = await request_reset(browser, new_email())

    assert response.status_code == 202
    assert response.content == b""
    assert email_sender.sent == []
    assert await stored_tokens(db_session) == []


async def test_a_reset_for_an_unverified_account_sends_nothing(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session, verified=False)

    assert (await request_reset(browser, user.email)).status_code == 202
    assert email_sender.sent == []
    assert await stored_tokens(db_session) == []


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
    assert again.json() == {"detail": "This reset link is invalid or has expired"}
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


async def test_a_google_only_account_can_set_a_password_by_reset(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session, password=None)
    token = await reset_token(browser, email_sender, user)

    await confirm_reset(browser, token)

    assert (await sign_in_with(browser, user.email, OTHER_PASSWORD)).status_code == 200


# Setting a password while signed in


async def put_password(browser: AsyncClient, body: Mapping[str, object]) -> Response:
    return await post(browser, "/api/me/password", body, method="PUT")


async def signed_in_google_user(
    browser: AsyncClient, google: FakeGoogle, db_session: AsyncSession
) -> User:
    address = new_email()
    google.profile["email"] = address
    await sign_in(browser)
    return await db_session.scalar(select(User).where(User.email == address))  # type: ignore[return-value]


async def test_a_google_user_can_add_a_password_and_then_use_it(
    browser: AsyncClient, google: FakeGoogle, db_session: AsyncSession
) -> None:
    user = await signed_in_google_user(browser, google, db_session)
    assert (await current_user(browser) or {})["has_password"] is False

    response = await put_password(browser, {"password": PASSWORD})

    assert response.status_code == 204
    assert (await current_user(browser) or {})["has_password"] is True
    browser.cookies.clear()
    assert (await sign_in_with(browser, user.email, PASSWORD)).status_code == 200


async def test_signing_in_with_google_again_keeps_the_password(
    browser: AsyncClient, google: FakeGoogle, db_session: AsyncSession
) -> None:
    user = await signed_in_google_user(browser, google, db_session)
    await put_password(browser, {"password": PASSWORD})
    browser.cookies.clear()

    assert (await sign_in(browser)).status_code == 302
    browser.cookies.clear()

    assert (await sign_in_with(browser, user.email, PASSWORD)).status_code == 200


async def test_changing_a_password_needs_the_current_one(
    browser: AsyncClient, google: FakeGoogle, db_session: AsyncSession
) -> None:
    user = await signed_in_google_user(browser, google, db_session)
    await put_password(browser, {"password": PASSWORD})

    missing = await put_password(browser, {"password": OTHER_PASSWORD})
    wrong = await put_password(
        browser, {"current_password": OTHER_PASSWORD, "password": OTHER_PASSWORD}
    )
    right = await put_password(
        browser, {"current_password": PASSWORD, "password": OTHER_PASSWORD}
    )

    assert (missing.status_code, wrong.status_code, right.status_code) == (
        400,
        400,
        204,
    )
    assert missing.json() == {"detail": "Current password is incorrect"}
    assert user.password_hash is not None
    assert await verify_password(user.password_hash, OTHER_PASSWORD)


async def test_a_short_password_is_refused_in_settings(
    browser: AsyncClient, google: FakeGoogle, db_session: AsyncSession
) -> None:
    await signed_in_google_user(browser, google, db_session)

    assert (await put_password(browser, {"password": "short"})).status_code == 422


async def test_setting_a_password_signed_out_returns_401(browser: AsyncClient) -> None:
    response = await put_password(browser, {"password": PASSWORD})

    assert response.status_code == 401
