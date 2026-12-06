from fastapi import APIRouter

from app.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", summary="Check the API is running")
async def health() -> HealthResponse:
    """Returns `ok` while the API is up. Anyone may call it."""
    return HealthResponse(status="ok")
