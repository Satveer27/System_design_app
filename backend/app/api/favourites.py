from typing import Annotated

from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import (
    NO_SUCH_CLUB,
    NO_SUCH_PLAYER,
    NOT_SIGNED_IN,
    error_responses,
)
from app.auth.dependencies import SignedInUser
from app.db import get_db_session
from app.schemas.favourites import Favourites
from app.schemas.tier_lists import MAX_INTEGER
from app.services import favourites

router = APIRouter(prefix="/favourites", tags=["favourites"])

Session = Annotated[AsyncSession, Depends(get_db_session)]
PlayerId = Annotated[
    int, Path(ge=1, le=MAX_INTEGER, description="The player's ID, 1 to 2147483647.")
]
ClubId = Annotated[
    int, Path(ge=1, le=MAX_INTEGER, description="The club's ID, 1 to 2147483647.")
]


@router.get(
    "", summary="The user's favourites", responses=error_responses({401: NOT_SIGNED_IN})
)
async def list_favourites(session: Session, user: SignedInUser) -> Favourites:
    """The players and clubs the signed-in user has favourited."""
    return await favourites.list_favourites(session, user)


@router.put(
    "/players/{player_id}",
    summary="Favourite a player",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses({401: NOT_SIGNED_IN, 404: NO_SUCH_PLAYER}),
)
async def add_player(session: Session, user: SignedInUser, player_id: PlayerId) -> None:
    """Adds a player to the signed-in user's favourites."""
    await favourites.add_player(session, user, player_id)


@router.delete(
    "/players/{player_id}",
    summary="Unfavourite a player",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses({401: NOT_SIGNED_IN, 404: NO_SUCH_PLAYER}),
)
async def remove_player(
    session: Session, user: SignedInUser, player_id: PlayerId
) -> None:
    """Removes a player from the signed-in user's favourites."""
    await favourites.remove_player(session, user, player_id)


@router.put(
    "/clubs/{club_id}",
    summary="Favourite a club",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses({401: NOT_SIGNED_IN, 404: NO_SUCH_CLUB}),
)
async def add_club(session: Session, user: SignedInUser, club_id: ClubId) -> None:
    """Adds a club to the signed-in user's favourites."""
    await favourites.add_club(session, user, club_id)


@router.delete(
    "/clubs/{club_id}",
    summary="Unfavourite a club",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses({401: NOT_SIGNED_IN, 404: NO_SUCH_CLUB}),
)
async def remove_club(session: Session, user: SignedInUser, club_id: ClubId) -> None:
    """Removes a club from the signed-in user's favourites."""
    await favourites.remove_club(session, user, club_id)
