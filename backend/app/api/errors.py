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
from app.schemas.error import ErrorResponse
from app.services.errors import (
    ClubNotFoundError,
    FplTeamNotFoundError,
    FplUnreachableError,
    GameweekNotFoundError,
    ImportCooldownError,
    ImportedSquadNotFoundError,
    ImportLimitError,
    NoFplTeamLinkedError,
    PlanLimitError,
    PlanNotFoundError,
    PlayerDataOutOfDateError,
    PlayerNotFoundError,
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

SERVICE_STATUS_CODES: dict[type[Exception], int] = {
    GameweekNotFoundError: status.HTTP_404_NOT_FOUND,
    PlanNotFoundError: status.HTTP_404_NOT_FOUND,
    ImportedSquadNotFoundError: status.HTTP_404_NOT_FOUND,
    SharedTierListNotFoundError: status.HTTP_404_NOT_FOUND,
    TierListNotFoundError: status.HTTP_404_NOT_FOUND,
    PlayerNotFoundError: status.HTTP_404_NOT_FOUND,
    ClubNotFoundError: status.HTTP_404_NOT_FOUND,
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


def error_responses(*status_codes: int) -> dict[int | str, dict[str, Any]]:
    return {code: {"model": ErrorResponse} for code in status_codes}


async def handle_auth_error(request: Request, error: AuthError) -> JSONResponse:
    return JSONResponse(
        ErrorResponse(detail=str(error)).model_dump(),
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


async def handle_service_error(request: Request, error: Exception) -> JSONResponse:
    status_code = SERVICE_STATUS_CODES[type(error)]
    if status_code >= status.HTTP_500_INTERNAL_SERVER_ERROR:
        log.warning("%s: %s", type(error).__name__, error, exc_info=error)
    return JSONResponse(
        ErrorResponse(detail=str(error)).model_dump(), status_code=status_code
    )
