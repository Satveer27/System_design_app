from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db_session
from app.schemas.insights import OpportunityInsights, PerformanceInsights
from app.services import insights
from app.services.fixtures import LAST_GAMEWEEK

router = APIRouter(prefix="/insights", tags=["insights"])

Session = Annotated[AsyncSession, Depends(get_db_session)]


@router.get("/performance", summary="Performance and value insights")
async def performance(
    session: Session,
    window: Annotated[
        int,
        Query(
            ge=1,
            le=LAST_GAMEWEEK,
            description="How many of the latest finished gameweeks to measure, "
            "1 to 38. Default: 5.",
        ),
    ] = 5,
) -> PerformanceInsights:
    """Lists players scoring above and below their expected goal involvements, widely
    owned players out of form, and players over- or under-priced for their points, over
    the last `window` finished gameweeks. Anyone may call it."""
    return await insights.performance_insights(session, window)


@router.get("/opportunities", summary="Opportunity insights")
async def opportunities(session: Session) -> OpportunityInsights:
    """Lists players stepping up in minutes or points, cheap bench options and injured
    players. Anyone may call it."""
    return await insights.opportunity_insights(session)
