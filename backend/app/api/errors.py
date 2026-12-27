import logging
from typing import Any

from fastapi import Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.auth.errors import (
    AccountExistsError,
    AuthError,
    CsrfError,
    EmailNotVerifiedError,
    InvalidCredentialsError,
    InvalidResetLinkError,
    InvalidReturnToError,
    NotSignedInError,
    RateLimitError,
    UsernameTakenError,
    WrongCurrentPasswordError,
)
from app.schemas.error import ErrorResponse, ValidationErrorResponse
from app.services.errors import (
    ClubNotFoundError,
    FplTeamNotFoundError,
    FplUnreachableError,
    GameweekNotFoundError,
    ImportCooldownError,
    ImportedSquadNotFoundError,
    ImportLimitError,
    NoFplTeamLinkedError,
    NoPredictionsError,
    PlanLimitError,
    PlanNotFoundError,
    PlayerDataOutOfDateError,
    PlayerNotFoundError,
    ServiceError,
    SharedTierListNotFoundError,
    TierListLimitError,
    TierListNotFoundError,
    UnknownFplTeamError,
    UnknownPlayersError,
)

log = logging.getLogger(__name__)

STATUS_CODES: dict[type[AuthError], int] = {
    InvalidReturnToError: status.HTTP_400_BAD_REQUEST,
    InvalidResetLinkError: status.HTTP_400_BAD_REQUEST,
    WrongCurrentPasswordError: status.HTTP_400_BAD_REQUEST,
    InvalidCredentialsError: status.HTTP_401_UNAUTHORIZED,
    CsrfError: status.HTTP_403_FORBIDDEN,
    EmailNotVerifiedError: status.HTTP_403_FORBIDDEN,
    NotSignedInError: status.HTTP_401_UNAUTHORIZED,
    AccountExistsError: status.HTTP_409_CONFLICT,
    UsernameTakenError: status.HTTP_409_CONFLICT,
    RateLimitError: status.HTTP_429_TOO_MANY_REQUESTS,
}

SERVICE_STATUS_CODES: dict[type[ServiceError], int] = {
    GameweekNotFoundError: status.HTTP_404_NOT_FOUND,
    PlanNotFoundError: status.HTTP_404_NOT_FOUND,
    ImportedSquadNotFoundError: status.HTTP_404_NOT_FOUND,
    SharedTierListNotFoundError: status.HTTP_404_NOT_FOUND,
    TierListNotFoundError: status.HTTP_404_NOT_FOUND,
    PlayerNotFoundError: status.HTTP_404_NOT_FOUND,
    ClubNotFoundError: status.HTTP_404_NOT_FOUND,
    NoPredictionsError: status.HTTP_404_NOT_FOUND,
    PlanLimitError: status.HTTP_409_CONFLICT,
    NoFplTeamLinkedError: status.HTTP_409_CONFLICT,
    FplTeamNotFoundError: status.HTTP_409_CONFLICT,
    FplUnreachableError: status.HTTP_502_BAD_GATEWAY,
    UnknownFplTeamError: status.HTTP_422_UNPROCESSABLE_CONTENT,
    PlayerDataOutOfDateError: status.HTTP_502_BAD_GATEWAY,
    ImportCooldownError: status.HTTP_429_TOO_MANY_REQUESTS,
    ImportLimitError: status.HTTP_429_TOO_MANY_REQUESTS,
    TierListLimitError: status.HTTP_409_CONFLICT,
    UnknownPlayersError: status.HTTP_422_UNPROCESSABLE_CONTENT,
}


NOT_SIGNED_IN = "The request has no valid session: the user is not signed in."
CSRF_REJECTED = "The X-CSRF-Token header is missing or does not match the session."
RATE_LIMITED = "Too many requests: wait before trying again."
NO_SUCH_GAMEWEEK = "No stored gameweek has this number."
NO_NEXT_GAMEWEEK = "No gameweek was given and there is no next gameweek."
NO_SUCH_PLAN = "The user has no Plan with this ID."
NO_SUCH_TIER_LIST = "The user has no tier list with this ID."
NO_SUCH_PLAYER = "No player has this ID."
NO_SUCH_CLUB = "No club has this ID."
NO_PREDICTIONS = "No predictions are stored."
NO_TEAMS = "No predicted teams are stored for the latest predicted gameweek."
NO_IMPORTED_SQUAD = "The user has not imported a squad for this gameweek."
NO_FPL_TEAM = (
    "The user has not linked a manager's FPL team ID, or FPL has no manager with it."
)
FPL_FAILED = "FPL could not be reached, or the squad has players that are not stored."


def error_responses(descriptions: dict[int, str]) -> dict[int | str, dict[str, Any]]:
    """Documents each error status with the model and the reason it is returned."""
    return {
        code: {"model": ErrorResponse, "description": description}
        for code, description in descriptions.items()
    }


def validation_response(description: str) -> dict[int | str, dict[str, Any]]:
    """Documents a 422 that only request validation returns."""
    return {422: {"model": ValidationErrorResponse, "description": description}}


def validation_or_refusal_response(
    description: str,
) -> dict[int | str, dict[str, Any]]:
    """Documents a 422 that request validation or a service returns."""
    model = ErrorResponse | ValidationErrorResponse
    return {422: {"model": model, "description": description}}


async def handle_auth_error(request: Request, error: AuthError) -> JSONResponse:
    return JSONResponse(
        ErrorResponse(detail=str(error), code=error.code).model_dump(),
        status_code=STATUS_CODES[type(error)],
    )


async def handle_validation_error(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    """A 422 listing each error's location, message and type, without the values the
    client sent."""
    errors = [
        {"loc": item["loc"], "msg": item["msg"], "type": item["type"]}
        for item in error.errors()
    ]
    return JSONResponse(
        {"detail": jsonable_encoder(errors)},
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
    )


async def handle_service_error(request: Request, error: ServiceError) -> JSONResponse:
    status_code = SERVICE_STATUS_CODES[type(error)]
    if status_code >= status.HTTP_500_INTERNAL_SERVER_ERROR:
        log.warning("%s: %s", type(error).__name__, error, exc_info=error)
    return JSONResponse(
        ErrorResponse(detail=str(error), code=error.code).model_dump(),
        status_code=status_code,
    )
