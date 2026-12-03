from fastapi import Depends, FastAPI

from app.api import (
    auth,
    clubs,
    fixtures,
    health,
    insights,
    password_auth,
    plans,
    players,
    tier_lists,
)
from app.api.errors import SERVICE_STATUS_CODES, handle_auth_error, handle_service_error
from app.api.openapi import ApiWithCsrfHeader
from app.auth.dependencies import require_csrf_token
from app.auth.errors import AuthError


def create_app() -> FastAPI:
    app = ApiWithCsrfHeader(
        title="FPL Analytics API", dependencies=[Depends(require_csrf_token)]
    )
    app.exception_handler(AuthError)(handle_auth_error)
    for error_type in SERVICE_STATUS_CODES:
        app.exception_handler(error_type)(handle_service_error)
    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(password_auth.router, prefix="/api")
    app.include_router(players.router, prefix="/api")
    app.include_router(clubs.router, prefix="/api")
    app.include_router(fixtures.router, prefix="/api")
    app.include_router(plans.router, prefix="/api")
    app.include_router(tier_lists.router, prefix="/api")
    app.include_router(insights.router, prefix="/api")
    return app


app = create_app()
