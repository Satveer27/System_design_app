from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import (
    NO_SUCH_PLAN,
    NOT_SIGNED_IN,
    error_responses,
)
from app.auth.dependencies import SignedInUser
from app.db import get_db_session
from app.schemas.plans import Plan, PlanCreate, PlanList, PlanUpdate
from app.services import plans

router = APIRouter(
    prefix="/plans", tags=["Plans"], responses=error_responses({401: NOT_SIGNED_IN})
)

Session = Annotated[AsyncSession, Depends(get_db_session)]
MAX_INTEGER = 2**31 - 1
PlanId = Annotated[
    int,
    Path(
        ge=1,
        le=MAX_INTEGER,
        description="The ID of one of the user's Plans, 1 to 2147483647.",
    ),
]


@router.get("", summary="Plans for a gameweek")
async def list_plans(
    session: Session,
    user: SignedInUser,
    gameweek: Annotated[
        int, Query(ge=1, le=38, description="Only Plans for this gameweek, 1 to 38.")
    ],
) -> PlanList:
    """The signed-in user's Plans for a gameweek."""
    return await plans.list_plans(session, user, gameweek)


@router.post(
    "",
    summary="Create a Plan",
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(
        {
            404: "No stored gameweek has this number, or the Plan starts from the "
            "imported squad and none is imported for the gameweek.",
            409: "The user already has the most Plans allowed for the gameweek.",
        }
    ),
)
async def create_plan(
    session: Session, user: SignedInUser, request: PlanCreate
) -> Plan:
    """Saves a new Plan for a gameweek for the signed-in user, empty or copied from
    the imported squad."""
    return await plans.create_plan(session, user, request)


@router.get(
    "/{plan_id}", summary="Get a Plan", responses=error_responses({404: NO_SUCH_PLAN})
)
async def get_plan(
    session: Session,
    user: SignedInUser,
    plan_id: PlanId,
) -> Plan:
    """One of the signed-in user's Plans."""
    return await plans.get_plan(session, user, plan_id)


@router.put(
    "/{plan_id}",
    summary="Update a Plan",
    responses=error_responses({404: NO_SUCH_PLAN}),
    openapi_extra={
        "responses": {
            "422": {
                "description": "The request body is invalid, or names players that "
                "are not stored."
            }
        }
    },
)
async def update_plan(
    session: Session,
    user: SignedInUser,
    plan_id: PlanId,
    request: PlanUpdate,
) -> Plan:
    """Replaces the contents of one of the signed-in user's Plans."""
    return await plans.update_plan(session, user, plan_id, request)


@router.delete(
    "/{plan_id}",
    summary="Delete a Plan",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses({404: NO_SUCH_PLAN}),
)
async def delete_plan(session: Session, user: SignedInUser, plan_id: PlanId) -> None:
    """Deletes one of the signed-in user's Plans."""
    await plans.delete_plan(session, user, plan_id)
