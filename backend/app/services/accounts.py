import asyncio

import httpx
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.errors import UsernameTakenError
from app.fpl.client import fetch_entry
from app.fpl.errors import FplNotFoundError, FplRequestError
from app.models import User
from app.schemas.auth import MeUpdate
from app.services.email_accounts import check_username_free
from app.services.email_tokens import delete_tokens_for_email
from app.services.errors import FplUnreachableError, UnknownFplTeamError


async def update_account(
    db: AsyncSession,
    user: User,
    changes: MeUpdate,
    transport: httpx.BaseTransport | None,
) -> User:
    """Applies the fields the request sent: a new username, or a new or cleared FPL
    team ID. A team ID must exist at FPL."""
    if changes.username is not None:
        if changes.username.lower() != (user.username or "").lower():
            await check_username_free(db, changes.username)
        user.username = changes.username
    if "fpl_team_id" in changes.model_fields_set:
        if changes.fpl_team_id is not None:
            await require_fpl_team(changes.fpl_team_id, transport)
        user.fpl_team_id = changes.fpl_team_id
    try:
        await db.commit()
    except IntegrityError as error:
        await db.rollback()
        raise UsernameTakenError from error
    return user


async def require_fpl_team(team_id: int, transport: httpx.BaseTransport | None) -> None:
    try:
        await asyncio.to_thread(fetch_entry, team_id, transport)
    except FplNotFoundError as error:
        raise UnknownFplTeamError from error
    except FplRequestError as error:
        raise FplUnreachableError from error


async def delete_account(db: AsyncSession, user: User) -> None:
    """Deletes the user, whose Plans, tier lists and imported squads go with it, and
    the user's email tokens."""
    await delete_tokens_for_email(db, user.email)
    await db.delete(user)
    await db.commit()
