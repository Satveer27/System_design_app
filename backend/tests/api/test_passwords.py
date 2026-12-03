from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

from httpx import AsyncClient, Response
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.passwords import hash_password, verify_password
from app.auth.tokens import hash_token
from app.models import EmailToken, TokenPurpose, User
from app.redis_client import redis_client
from tests.api.conftest import FakeEmailSender
from tests.api.test_email_link import new_email
from tests.conftest import delete_keys
from tests.fake_google import API_URL, SITE_URL, FakeGoogle, sign_in

PASSWORD = "correct horse battery"
OTHER_PASSWORD = "another long password"
LINK_INVALID = f"{SITE_URL}/sign-in?error=link_invalid"
BAD_CREDENTIALS = {"detail": "Incorrect email or password"}
RATE_LIMITED = {"detail": "Too many requests, try again later"}


async def post(
    browser: AsyncClient, path: str, body: Mapping[str, object], method: str = "POST"
) -> Response:
    csrf_token = (await browser.get("/api/session")).json()["csrf_token"]
    return await browser.request(
        method, path, json=body, headers={"X-CSRF-Token": csrf_token}
    )


async def sign_up(
    browser: AsyncClient, email: str, password: str = PASSWORD
) -> Response:
    return await post(
        browser,
        "/api/auth/sign-up",
        {"email": email, "password": password, "return_to": "/plans"},
    )


async def sign_in_with(browser: AsyncClient, email: str, password: str) -> Response:
    return await post(
        browser, "/api/auth/sign-in", {"email": email, "password": password}
    )


def token_in(link: str) -> str:
    return parse_qs(urlsplit(link).query)["token"][0]


async def add_user(db_session: AsyncSession, password: str | None = PASSWORD) -> User:
    user = User(
        email=new_email(),
        password_hash=await hash_password(password) if password else None,
    )
    db_session.add(user)
    await db_session.flush()
    return user


async def stored_users(db_session: AsyncSession) -> list[User]:
    return list(await db_session.scalars(select(User)))


async def current_user(browser: AsyncClient) -> dict[str, object] | None:
    user = (await browser.get("/api/session")).json()["user"]
    assert user is None or isinstance(user, dict)
    return user


# Sign-up


async def test_sign_up_sends_a_link_and_creates_no_user_yet(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()

    response = await sign_up(browser, address)

    assert response.status_code == 202
    assert response.content == b""
    [(sent_to, link)] = email_sender.sent
    assert sent_to == address
    assert link.startswith(f"{API_URL}/api/auth/email-link/verify?token=")
    assert await stored_users(db_session) == []
    [stored] = await db_session.scalars(select(EmailToken))
    assert stored.purpose == TokenPurpose.SIGN_UP
    assert stored.password_hash is not None
    assert PASSWORD not in stored.password_hash


async def test_the_sign_up_link_creates_the_user_with_the_password_and_signs_in(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()
    await sign_up(browser, address)

    response = await browser.get(
        "/api/auth/email-link/verify",
        params={"token": token_in(email_sender.sent[0][1])},
    )

    assert response.status_code == 302
    assert response.headers["location"] == f"{SITE_URL}/plans"
    [user] = await stored_users(db_session)
    assert user.email == address
    assert user.password_hash is not None
    assert await verify_password(user.password_hash, PASSWORD)
    signed_in = await current_user(browser)
    assert signed_in is not None
    assert signed_in["has_password"] is True


async def test_a_short_password_is_refused(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    response = await sign_up(browser, new_email(), "too short")

    assert response.status_code == 422
    assert email_sender.sent == []


async def test_sign_up_with_an_invalid_address_returns_202_and_sends_nothing(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    response = await sign_up(browser, f"{new_email()}, {new_email()}")

    assert response.status_code == 202
    assert email_sender.sent == []
    assert list(await db_session.scalars(select(EmailToken))) == []


async def test_sign_up_for_an_existing_account_looks_the_same_and_changes_nothing(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)
    old_hash = user.password_hash

    response = await sign_up(browser, user.email, OTHER_PASSWORD)

    assert response.status_code == 202
    assert response.content == b""
    assert email_sender.sent == []
    assert list(await db_session.scalars(select(EmailToken))) == []
    assert user.password_hash == old_hash


async def test_a_bad_return_to_is_refused_whether_or_not_the_account_exists(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)
    body = {"password": PASSWORD, "return_to": "https://evil.test"}

    known = await post(browser, "/api/auth/sign-up", {"email": user.email, **body})
    unknown = await post(browser, "/api/auth/sign-up", {"email": new_email(), **body})

    assert known.status_code == unknown.status_code == 400


async def test_a_second_sign_up_for_the_same_address_is_rate_limited(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    address = new_email()

    first = await sign_up(browser, address)
    second = await sign_up(browser, address)

    assert (first.status_code, second.status_code) == (202, 429)
    assert second.json() == RATE_LIMITED
    assert len(email_sender.sent) == 1


async def test_sign_ups_from_one_ip_are_rate_limited(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    statuses = [(await sign_up(browser, new_email())).status_code for _ in range(11)]

    assert statuses == [202] * 10 + [429]
    assert len(email_sender.sent) == 10


async def test_an_ip_refused_sign_up_does_not_start_the_address_cooldown(
    browser: AsyncClient, email_sender: FakeEmailSender, client_ip: str
) -> None:
    for _ in range(10):
        await sign_up(browser, new_email())
    victim = new_email()
    assert (await sign_up(browser, victim)).status_code == 429

    await delete_keys(f"rate:sign-up:ip:{client_ip}")

    assert (await sign_up(browser, victim)).status_code == 202


async def test_password_resets_are_not_limited_per_ip(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    statuses = [
        (
            await post(browser, "/api/auth/password-reset", {"email": new_email()})
        ).status_code
        for _ in range(11)
    ]

    assert statuses == [202] * 11


async def test_sign_up_without_a_csrf_token_is_refused(browser: AsyncClient) -> None:
    response = await browser.post(
        "/api/auth/sign-up", json={"email": new_email(), "password": PASSWORD}
    )

    assert response.status_code == 403


async def test_a_sign_up_link_does_not_change_a_user_who_exists_by_then(
    browser: AsyncClient,
    email_sender: FakeEmailSender,
    db_session: AsyncSession,
    google: FakeGoogle,
) -> None:
    address = new_email()
    await sign_up(browser, address)
    google.profile["email"] = address
    await sign_in(browser)
    browser.cookies.clear()

    await browser.get(
        "/api/auth/email-link/verify",
        params={"token": token_in(email_sender.sent[0][1])},
    )

    [user] = await stored_users(db_session)
    assert user.google_account_id == "google-123"
    assert user.password_hash is None


async def clear_cooldown(action: str, email: str) -> None:
    await redis_client.delete(f"rate:{action}:email:{hash_token(email)}")


async def verify(browser: AsyncClient, link: str) -> Response:
    return await browser.get(
        "/api/auth/email-link/verify", params={"token": token_in(link)}
    )


async def test_a_new_sign_up_replaces_the_pending_one(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()
    await sign_up(browser, address)
    await clear_cooldown("sign-up", address)
    await sign_up(browser, address, OTHER_PASSWORD)
    [(_, first), (_, second)] = email_sender.sent

    assert (await verify(browser, first)).headers["location"] == LINK_INVALID
    assert (await verify(browser, second)).headers["location"] == f"{SITE_URL}/plans"
    [user] = await stored_users(db_session)
    assert await verify_password(user.password_hash, OTHER_PASSWORD)


# Resending the verification email


async def resend(browser: AsyncClient, email: str) -> Response:
    return await post(browser, "/api/auth/sign-up/resend", {"email": email})


async def test_resend_sends_a_new_link_that_keeps_the_sign_up_password(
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
    assert (await verify(browser, first)).headers["location"] == LINK_INVALID
    assert (await verify(browser, second)).headers["location"] == f"{SITE_URL}/plans"
    [user] = await stored_users(db_session)
    assert await verify_password(user.password_hash, PASSWORD)


async def test_resend_for_an_address_without_a_pending_sign_up_sends_nothing(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    response = await resend(browser, new_email())

    assert response.status_code == 202
    assert response.content == b""
    assert email_sender.sent == []
    assert list(await db_session.scalars(select(EmailToken))) == []


async def test_resend_after_the_sign_up_expired_sends_nothing(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()
    await sign_up(browser, address)
    await clear_cooldown("sign-up", address)
    await db_session.execute(
        update(EmailToken).values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    )

    assert (await resend(browser, address)).status_code == 202
    assert len(email_sender.sent) == 1


async def test_resend_after_the_sign_up_was_used_sends_nothing(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    address = new_email()
    await sign_up(browser, address)
    await verify(browser, email_sender.sent[0][1])
    await clear_cooldown("sign-up", address)

    assert (await resend(browser, address)).status_code == 202
    assert len(email_sender.sent) == 1


async def test_resend_for_an_address_that_got_an_account_meanwhile_sends_nothing(
    browser: AsyncClient,
    email_sender: FakeEmailSender,
    db_session: AsyncSession,
    google: FakeGoogle,
) -> None:
    address = new_email()
    await sign_up(browser, address)
    google.profile["email"] = address
    await sign_in(browser)
    await clear_cooldown("sign-up", address)

    assert (await resend(browser, address)).status_code == 202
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

    wrong = await sign_in_with(browser, with_password.email, OTHER_PASSWORD)
    no_password = await sign_in_with(browser, without_password.email, PASSWORD)
    unknown = await sign_in_with(browser, new_email(), PASSWORD)

    for response in (wrong, no_password, unknown):
        assert response.status_code == 401
        assert response.json() == BAD_CREDENTIALS
    assert await current_user(browser) is None


async def test_sign_in_without_a_csrf_token_is_refused(browser: AsyncClient) -> None:
    response = await browser.post(
        "/api/auth/sign-in", json={"email": new_email(), "password": PASSWORD}
    )

    assert response.status_code == 403


# Password reset


async def test_a_reset_link_for_an_account_points_to_the_site(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)

    response = await post(browser, "/api/auth/password-reset", {"email": user.email})

    assert response.status_code == 202
    assert response.content == b""
    [(sent_to, link)] = email_sender.sent
    assert sent_to == user.email
    assert link.startswith(f"{SITE_URL}/reset-password?token=")
    [stored] = await db_session.scalars(select(EmailToken))
    assert stored.purpose == TokenPurpose.PASSWORD_RESET


async def test_a_reset_for_an_unknown_address_looks_the_same_and_sends_nothing(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    response = await post(browser, "/api/auth/password-reset", {"email": new_email()})

    assert response.status_code == 202
    assert response.content == b""
    assert email_sender.sent == []
    assert list(await db_session.scalars(select(EmailToken))) == []


async def test_a_second_reset_for_the_same_address_is_rate_limited(
    browser: AsyncClient, email_sender: FakeEmailSender
) -> None:
    body = {"email": new_email()}

    first = await post(browser, "/api/auth/password-reset", body)
    second = await post(browser, "/api/auth/password-reset", body)

    assert (first.status_code, second.status_code) == (202, 429)


async def test_a_new_reset_link_replaces_the_earlier_one(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)
    first = await reset_token(browser, email_sender, user)
    await clear_cooldown("password-reset", user.email)
    second = await reset_token(browser, email_sender, user)

    assert (await confirm_reset(browser, first)).status_code == 400
    assert (await confirm_reset(browser, second)).status_code == 204


async def reset_token(
    browser: AsyncClient, email_sender: FakeEmailSender, user: User
) -> str:
    await post(browser, "/api/auth/password-reset", {"email": user.email})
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


async def test_a_sign_in_link_cannot_reset_a_password(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)
    await post(browser, "/api/auth/email-link", {"email": user.email, "return_to": "/"})

    response = await confirm_reset(browser, token_in(email_sender.sent[0][1]))

    assert response.status_code == 400
    assert (await sign_in_with(browser, user.email, PASSWORD)).status_code == 200


async def test_a_reset_link_cannot_sign_anyone_in(
    browser: AsyncClient, email_sender: FakeEmailSender, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)
    token = await reset_token(browser, email_sender, user)

    response = await browser.get("/api/auth/email-link/verify", params={"token": token})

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
