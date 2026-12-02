from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import error_responses
from app.auth.dependencies import SignedInUser
from app.db import get_db_session
from app.schemas.plans import Plan, PlanCreate, PlanList, PlanUpdate
from app.services import plans

router = APIRouter(prefix="/plans", responses=error_responses(401))

Session = Annotated[AsyncSession, Depends(get_db_session)]
MAX_INTEGER = 2**31 - 1
PlanId = Annotated[int, Path(ge=1, le=MAX_INTEGER)]


@router.get("")
async def list_plans(
    session: Session,
    user: SignedInUser,
    gameweek: Annotated[int, Query(ge=1, le=38)],
) -> PlanList:
    return await plans.list_plans(session, user, gameweek)


@router.post(
    "", status_code=status.HTTP_201_CREATED, responses=error_responses(404, 409)
)
async def create_plan(
    session: Session, user: SignedInUser, request: PlanCreate
) -> Plan:
    return await plans.create_plan(session, user, request)


@router.get("/{plan_id}", responses=error_responses(404))
async def get_plan(
    session: Session,
    user: SignedInUser,
    plan_id: PlanId,
) -> Plan:
    return await plans.get_plan(session, user, plan_id)


@router.put("/{plan_id}", responses=error_responses(404))
async def update_plan(
    session: Session,
    user: SignedInUser,
    plan_id: PlanId,
    request: PlanUpdate,
) -> Plan:
    return await plans.update_plan(session, user, plan_id, request)


@router.delete(
    "/{plan_id}", status_code=status.HTTP_204_NO_CONTENT, responses=error_responses(404)
)
async def delete_plan(session: Session, user: SignedInUser, plan_id: PlanId) -> None:
    await plans.delete_plan(session, user, plan_id)
