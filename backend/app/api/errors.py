from fastapi import Request, status
from fastapi.responses import JSONResponse

from app.auth.errors import (
    AuthError,
    CsrfError,
    GoogleError,
    InvalidReturnToError,
    RateLimitError,
    SignInError,
)
from app.schemas.error import ErrorResponse

STATUS_CODES: dict[type[AuthError], int] = {
    InvalidReturnToError: status.HTTP_400_BAD_REQUEST,
    SignInError: status.HTTP_400_BAD_REQUEST,
    CsrfError: status.HTTP_403_FORBIDDEN,
    GoogleError: status.HTTP_502_BAD_GATEWAY,
    RateLimitError: status.HTTP_429_TOO_MANY_REQUESTS,
}


async def handle_auth_error(request: Request, error: AuthError) -> JSONResponse:
    return JSONResponse(
        ErrorResponse(detail=str(error)).model_dump(),
        status_code=STATUS_CODES[type(error)],
    )
