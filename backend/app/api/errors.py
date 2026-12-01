from typing import Any

from fastapi import Request, status
from fastapi.responses import JSONResponse

from app.auth.errors import (
    AuthError,
    CsrfError,
    InvalidReturnToError,
    RateLimitError,
)
from app.schemas.error import ErrorResponse
from app.services.errors import GameweekNotFoundError

STATUS_CODES: dict[type[AuthError], int] = {
    InvalidReturnToError: status.HTTP_400_BAD_REQUEST,
    CsrfError: status.HTTP_403_FORBIDDEN,
    RateLimitError: status.HTTP_429_TOO_MANY_REQUESTS,
}


def error_responses(*status_codes: int) -> dict[int | str, dict[str, Any]]:
    return {code: {"model": ErrorResponse} for code in status_codes}


async def handle_auth_error(request: Request, error: AuthError) -> JSONResponse:
    return JSONResponse(
        ErrorResponse(detail=str(error)).model_dump(),
        status_code=STATUS_CODES[type(error)],
    )


async def handle_gameweek_not_found(
    request: Request, error: GameweekNotFoundError
) -> JSONResponse:
    return JSONResponse(
        ErrorResponse(detail=str(error)).model_dump(),
        status_code=status.HTTP_404_NOT_FOUND,
    )
