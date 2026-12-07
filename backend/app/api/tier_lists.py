from typing import Annotated

from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import (
    NO_SUCH_TIER_LIST,
    NOT_SIGNED_IN,
    error_responses,
    validation_or_refusal_response,
)
from app.auth.dependencies import SignedInUser, get_auth_settings
from app.config import AuthSettings
from app.db import get_db_session
from app.schemas.tier_lists import (
    MAX_INTEGER,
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
TierListId = Annotated[
    int,
    Path(
        ge=1,
        le=MAX_INTEGER,
        description="The ID of one of the user's tier lists, 1 to 2147483647.",
    ),
]
signed_in = error_responses({401: NOT_SIGNED_IN})
INVALID_TIER_LIST = "The tier list is invalid, or names players that are not stored."


@router.get("/tier-lists", summary="The user's tier lists", responses=signed_in)
async def list_tier_lists(
    session: Session, user: SignedInUser, settings: Settings
) -> TierListItems:
    """The signed-in user's tier lists."""
    return await tier_lists.list_tier_lists(session, user, settings.site_url)


@router.post(
    "/tier-lists",
    summary="Create a tier list",
    status_code=status.HTTP_201_CREATED,
    responses={
        **error_responses(
            {
                401: NOT_SIGNED_IN,
                409: "The user already has the most tier lists allowed.",
            }
        ),
        **validation_or_refusal_response(INVALID_TIER_LIST),
    },
)
async def create_tier_list(
    session: Session, user: SignedInUser, settings: Settings, request: TierListWrite
) -> TierList:
    """Saves a new tier list of players in named tiers for the signed-in user."""
    return await tier_lists.create_tier_list(session, user, request, settings.site_url)


@router.get(
    "/tier-lists/{tier_list_id}",
    summary="Get a tier list",
    responses=error_responses({401: NOT_SIGNED_IN, 404: NO_SUCH_TIER_LIST}),
)
async def get_tier_list(
    session: Session, user: SignedInUser, settings: Settings, tier_list_id: TierListId
) -> TierList:
    """One of the signed-in user's tier lists."""
    return await tier_lists.get_tier_list(
        session, user, tier_list_id, settings.site_url
    )


@router.put(
    "/tier-lists/{tier_list_id}",
    summary="Update a tier list",
    responses={
        **error_responses({401: NOT_SIGNED_IN, 404: NO_SUCH_TIER_LIST}),
        **validation_or_refusal_response(INVALID_TIER_LIST),
    },
)
async def update_tier_list(
    session: Session,
    user: SignedInUser,
    settings: Settings,
    tier_list_id: TierListId,
    request: TierListWrite,
) -> TierList:
    """Replaces the name and tiers of one of the signed-in user's tier lists."""
    return await tier_lists.update_tier_list(
        session, user, tier_list_id, request, settings.site_url
    )


@router.delete(
    "/tier-lists/{tier_list_id}",
    summary="Delete a tier list",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses({401: NOT_SIGNED_IN, 404: NO_SUCH_TIER_LIST}),
)
async def delete_tier_list(
    session: Session, user: SignedInUser, tier_list_id: TierListId
) -> None:
    """Deletes one of the signed-in user's tier lists."""
    await tier_lists.delete_tier_list(session, user, tier_list_id)


@router.post(
    "/tier-lists/{tier_list_id}/share",
    summary="Share a tier list",
    responses=error_responses({401: NOT_SIGNED_IN, 404: NO_SUCH_TIER_LIST}),
)
async def start_sharing(
    session: Session, user: SignedInUser, settings: Settings, tier_list_id: TierListId
) -> ShareLink:
    """Makes one of the signed-in user's tier lists readable by anyone with its share
    link, and returns the link."""
    return await tier_lists.start_sharing(
        session, user, tier_list_id, settings.site_url
    )


@router.delete(
    "/tier-lists/{tier_list_id}/share",
    summary="Stop sharing a tier list",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses({401: NOT_SIGNED_IN, 404: NO_SUCH_TIER_LIST}),
)
async def stop_sharing(
    session: Session, user: SignedInUser, tier_list_id: TierListId
) -> None:
    """Turns off the share link of one of the signed-in user's tier lists."""
    await tier_lists.stop_sharing(session, user, tier_list_id)


@router.get(
    "/shared/tier-lists/{token}",
    summary="Get a shared tier list",
    responses=error_responses({404: "No tier list is shared under this token."}),
)
async def get_shared_tier_list(
    session: Session,
    token: Annotated[str, Path(description="The token in a tier list share link.")],
) -> SharedTierList:
    """A shared tier list, read-only, without anything else about its owner. Anyone may
    call it."""
    return await tier_lists.get_shared_tier_list(session, token)
