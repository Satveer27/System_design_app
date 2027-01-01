from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import NO_PREDICTIONS, NO_TEAMS, error_responses
from app.api.players import MAX_INTEGER
from app.db import get_db_session
from app.schemas.players import PositionCode
from app.schemas.predictions import (
    PlayerPredictionDetail,
    PredictedTeams,
    PredictionList,
    PredictionSort,
)
from app.services import predictions

router = APIRouter(prefix="/predictions", tags=["predictions"])

Session = Annotated[AsyncSession, Depends(get_db_session)]


@router.get(
    "",
    summary="Predictions of the latest predicted gameweek",
    responses=error_responses({404: NO_PREDICTIONS}),
)
async def list_predictions(
    session: Session,
    position: Annotated[
        PositionCode | None,
        Query(description="Only players in this position: GK, DEF, MID or FWD."),
    ] = None,
    club_id: Annotated[
        int | None,
        Query(
            ge=1,
            le=MAX_INTEGER,
            description="Only players of this club ID, 1 to 2147483647.",
        ),
    ] = None,
    search: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=50,
            description="Only players whose name contains this text, "
            "1 to 50 characters.",
        ),
    ] = None,
    sort: Annotated[
        PredictionSort,
        Query(
            description="Highest first by expected points, goals, assists or saves. "
            "Default: expected_points."
        ),
    ] = PredictionSort.EXPECTED_POINTS,
    limit: Annotated[
        int | None,
        Query(
            ge=1,
            le=MAX_INTEGER,
            description="At most this many players, 1 to 2147483647. "
            "Default: every player.",
        ),
    ] = None,
) -> PredictionList:
    """The predicted points of every player, split into their parts. Anyone may call
    it."""
    return await predictions.list_predictions(
        session,
        position=position,
        club_id=club_id,
        search=search,
        sort=sort,
        limit=limit,
    )


@router.get(
    "/teams",
    summary="Team of the Week and Best Squad",
    responses=error_responses({404: NO_TEAMS}),
)
async def predicted_teams(session: Session) -> PredictedTeams:
    """Both predicted teams of the latest predicted gameweek. Anyone may call it."""
    return await predictions.predicted_teams(session)


@router.get(
    "/players/{player_id}",
    summary="A player's prediction",
    responses=error_responses({404: f"{NO_PREDICTIONS} Or the player has none."}),
)
async def get_player_prediction(
    session: Session,
    player_id: Annotated[
        int, Path(ge=1, le=MAX_INTEGER, description="The player's ID, 1 to 2147483647.")
    ],
) -> PlayerPredictionDetail:
    """One player's prediction for the latest predicted gameweek. Anyone may call
    it."""
    return await predictions.get_player_prediction(session, player_id)
