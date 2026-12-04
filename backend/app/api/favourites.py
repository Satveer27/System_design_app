from typing import Annotated

from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import error_responses
from app.auth.dependencies import SignedInUser
from app.db import get_db_session
from app.schemas.favourites import Favourites
from app.schemas.tier_lists import MAX_INTEGER
from app.services import favourites

router = APIRouter(prefix="/favourites", tags=["favourites"])

Session = Annotated[AsyncSession, Depends(get_db_session)]
ItemId = Annotated[int, Path(ge=1, le=MAX_INTEGER)]


@router.get("", responses=error_responses(401))
async def list_favourites(session: Session, user: SignedInUser) -> Favourites:
    return await favourites.list_favourites(session, user)


@router.put(
    "/players/{player_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(401, 404),
)
async def add_player(session: Session, user: SignedInUser, player_id: ItemId) -> None:
    await favourites.add_player(session, user, player_id)


@router.delete(
    "/players/{player_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(401, 404),
)
async def remove_player(
    session: Session, user: SignedInUser, player_id: ItemId
) -> None:
    await favourites.remove_player(session, user, player_id)


@router.put(
    "/clubs/{club_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(401, 404),
)
async def add_club(session: Session, user: SignedInUser, club_id: ItemId) -> None:
    await favourites.add_club(session, user, club_id)


@router.delete(
    "/clubs/{club_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(401, 404),
)
async def remove_club(session: Session, user: SignedInUser, club_id: ItemId) -> None:
    await favourites.remove_club(session, user, club_id)
