import asyncio

import httpx
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.errors import RateLimitError, UsernameTakenError
from app.auth.rate_limit import count_request
from app.auth.sessions import SessionStore
from app.fpl.client import fetch_entry
from app.fpl.errors import FplNotFoundError, FplRequestError
from app.models import ImportedSquad, User
from app.redis_client import redis_client
from app.schemas.auth import MeUpdate
from app.services.email_accounts import check_username_free
from app.services.email_tokens import delete_tokens_for_email
from app.services.errors import FplUnreachableError, UnknownFplTeamError

FPL_CHECKS_PER_WINDOW = 5


async def update_account(
    db: AsyncSession,
    user: User,
    changes: MeUpdate,
    transport: httpx.BaseTransport | None,
) -> User:
    """Applies the fields the request sent: a new username, or a new or cleared FPL
    team ID. A team ID must exist at FPL."""
    if "fpl_team_id" in changes.model_fields_set and changes.fpl_team_id is not None:
        await limit_fpl_checks(user.id)
        await require_fpl_team(changes.fpl_team_id, transport)
    if changes.username is not None:
        if changes.username.lower() != (user.username or "").lower():
            await check_username_free(db, changes.username)
        user.username = changes.username
    if (
        "fpl_team_id" in changes.model_fields_set
        and changes.fpl_team_id != user.fpl_team_id
    ):
        await forget_imported_squads(db, user.id)
        user.fpl_team_id = changes.fpl_team_id
    try:
        await db.commit()
    except IntegrityError as error:
        await db.rollback()
        raise UsernameTakenError from error
    return user


async def forget_imported_squads(db: AsyncSession, user_id: int) -> None:
    """Deletes the user's imported squads and their import and refresh cooldowns."""
    await db.execute(delete(ImportedSquad).where(ImportedSquad.user_id == user_id))
    await redis_client.delete(*squad_cooldown_keys(user_id))


def squad_cooldown_keys(user_id: int) -> list[str]:
    return [f"squad-import-cooldown:{user_id}", f"squad-refresh-cooldown:{user_id}"]


async def limit_fpl_checks(user_id: int) -> None:
    """Allows each user a few FPL team checks a minute."""
    key = f"rate:fpl-team-check:user:{user_id}"
    if await count_request(redis_client, key) > FPL_CHECKS_PER_WINDOW:
        raise RateLimitError


async def require_fpl_team(team_id: int, transport: httpx.BaseTransport | None) -> None:
    try:
        await asyncio.to_thread(fetch_entry, team_id, transport)
    except FplNotFoundError as error:
        raise UnknownFplTeamError from error
    except FplRequestError as error:
        raise FplUnreachableError from error


async def delete_account(db: AsyncSession, user: User, store: SessionStore) -> None:
    """Deletes the user, whose Plans, tier lists and imported squads go with it, the
    user's email tokens, squad cooldowns, FPL check count and every session."""
    user_id = user.id
    await delete_tokens_for_email(db, user.email)
    await db.delete(user)
    await db.commit()
    await redis_client.delete(
        *squad_cooldown_keys(user_id), f"rate:fpl-team-check:user:{user_id}"
    )
    await store.delete_all_for_user(user_id)
