from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    auth,
    clubs,
    favourites,
    fixtures,
    fpl_squad,
    health,
    insights,
    me,
    password_auth,
    plans,
    players,
    predictions,
    tier_lists,
)
from app.api.errors import (
    SERVICE_STATUS_CODES,
    handle_auth_error,
    handle_service_error,
    handle_validation_error,
)
from app.api.openapi import ApiWithCsrfHeader
from app.auth.dependencies import require_csrf_token
from app.auth.errors import AuthError
from app.config import CorsSettings


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Opens one HTTP client for outbound calls and closes it on shutdown."""
    async with httpx.AsyncClient() as client:
        app.state.http_client = client
        yield


def create_app(cors: CorsSettings) -> FastAPI:
    app = ApiWithCsrfHeader(
        title="FPL Analytics API",
        dependencies=[Depends(require_csrf_token)],
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "X-CSRF-Token"],
    )
    app.exception_handler(AuthError)(handle_auth_error)
    app.exception_handler(RequestValidationError)(handle_validation_error)
    for error_type in SERVICE_STATUS_CODES:
        app.exception_handler(error_type)(handle_service_error)
    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(me.router, prefix="/api")
    app.include_router(password_auth.router, prefix="/api")
    app.include_router(players.router, prefix="/api")
    app.include_router(clubs.router, prefix="/api")
    app.include_router(fixtures.router, prefix="/api")
    app.include_router(fpl_squad.router, prefix="/api")
    app.include_router(plans.router, prefix="/api")
    app.include_router(tier_lists.router, prefix="/api")
    app.include_router(favourites.router, prefix="/api")
    app.include_router(insights.router, prefix="/api")
    app.include_router(predictions.router, prefix="/api")
    return app


app = create_app(CorsSettings())
