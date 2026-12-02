from typing import Annotated

from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import error_responses
from app.auth.dependencies import SignedInUser, get_auth_settings
from app.config import AuthSettings
from app.db import get_db_session
from app.schemas.tier_lists import (
    SharedTierList,
    ShareLink,
    TierList,
    TierListItems,
    TierListWrite,
)
from app.services import tier_lists

router = APIRouter(tags=["tier lists"])

Session = Annotated[AsyncSession, Depends(get_db_session)]
Settings = Annotated[AuthSettings, Depends(get_auth_settings)]
MAX_INTEGER = 2**31 - 1
TierListId = Annotated[int, Path(ge=1, le=MAX_INTEGER)]
signed_in = error_responses(401)


@router.get("/tier-lists", responses=signed_in)
async def list_tier_lists(
    session: Session, user: SignedInUser, settings: Settings
) -> TierListItems:
    return await tier_lists.list_tier_lists(session, user, settings.site_url)


@router.post(
    "/tier-lists",
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 422),
)
async def create_tier_list(
    session: Session, user: SignedInUser, settings: Settings, request: TierListWrite
) -> TierList:
    return await tier_lists.create_tier_list(session, user, request, settings.site_url)


@router.get("/tier-lists/{tier_list_id}", responses=error_responses(401, 404))
async def get_tier_list(
    session: Session, user: SignedInUser, settings: Settings, tier_list_id: TierListId
) -> TierList:
    return await tier_lists.get_tier_list(
        session, user, tier_list_id, settings.site_url
    )


@router.put("/tier-lists/{tier_list_id}", responses=error_responses(401, 404, 422))
async def update_tier_list(
    session: Session,
    user: SignedInUser,
    settings: Settings,
    tier_list_id: TierListId,
    request: TierListWrite,
) -> TierList:
    return await tier_lists.update_tier_list(
        session, user, tier_list_id, request, settings.site_url
    )


@router.delete(
    "/tier-lists/{tier_list_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(401, 404),
)
async def delete_tier_list(
    session: Session, user: SignedInUser, tier_list_id: TierListId
) -> None:
    await tier_lists.delete_tier_list(session, user, tier_list_id)


@router.post("/tier-lists/{tier_list_id}/share", responses=error_responses(401, 404))
async def start_sharing(
    session: Session, user: SignedInUser, settings: Settings, tier_list_id: TierListId
) -> ShareLink:
    return await tier_lists.start_sharing(
        session, user, tier_list_id, settings.site_url
    )


@router.delete(
    "/tier-lists/{tier_list_id}/share",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(401, 404),
)
async def stop_sharing(
    session: Session, user: SignedInUser, tier_list_id: TierListId
) -> None:
    await tier_lists.stop_sharing(session, user, tier_list_id)


@router.get("/shared/tier-lists/{token}", responses=error_responses(404))
async def get_shared_tier_list(session: Session, token: str) -> SharedTierList:
    return await tier_lists.get_shared_tier_list(session, token)
