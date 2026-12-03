from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db_session
from app.schemas.insights import OpportunityInsights, PerformanceInsights
from app.services import insights
from app.services.fixtures import LAST_GAMEWEEK

router = APIRouter(prefix="/insights")

Session = Annotated[AsyncSession, Depends(get_db_session)]


@router.get("/performance")
async def performance(
    session: Session,
    window: Annotated[int, Query(ge=1, le=LAST_GAMEWEEK)] = 5,
) -> PerformanceInsights:
    return await insights.performance_insights(session, window)


@router.get("/opportunities")
async def opportunities(session: Session) -> OpportunityInsights:
    return await insights.opportunity_insights(session)
