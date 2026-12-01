from fastapi import Depends, FastAPI

from app.api import auth, fixtures, health, players
from app.api.errors import handle_auth_error, handle_gameweek_not_found
from app.api.openapi import ApiWithCsrfHeader
from app.auth.dependencies import require_csrf_token
from app.auth.errors import AuthError
from app.services.errors import GameweekNotFoundError


def create_app() -> FastAPI:
    app = ApiWithCsrfHeader(
        title="FPL Analytics API", dependencies=[Depends(require_csrf_token)]
    )
    app.exception_handler(AuthError)(handle_auth_error)
    app.exception_handler(GameweekNotFoundError)(handle_gameweek_not_found)
    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(players.router, prefix="/api")
    app.include_router(fixtures.router, prefix="/api")
    return app


app = create_app()
