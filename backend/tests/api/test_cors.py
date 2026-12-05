from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from app.config import CorsSettings
from app.main import create_app

SITE = "http://localhost:3001"
PREFLIGHT_HEADERS = {
    "Origin": SITE,
    "Access-Control-Request-Method": "POST",
    "Access-Control-Request-Headers": "content-type,x-csrf-token",
}


@pytest.fixture
async def api() -> AsyncIterator[AsyncClient]:
    app = create_app(CorsSettings(cors_origins=[SITE]))
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="https://test"
    ) as client:
        yield client


async def test_a_preflight_from_a_listed_origin_is_allowed_with_cookies(
    api: AsyncClient,
) -> None:
    response = await api.options("/api/plans", headers=PREFLIGHT_HEADERS)

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == SITE
    assert response.headers["access-control-allow-credentials"] == "true"
    allowed_headers = response.headers["access-control-allow-headers"].lower()
    assert "x-csrf-token" in allowed_headers
    assert "content-type" in allowed_headers


async def test_a_response_to_a_listed_origin_names_that_origin(
    api: AsyncClient,
) -> None:
    response = await api.get("/api/session", headers={"Origin": SITE})

    assert response.headers["access-control-allow-origin"] == SITE
    assert response.headers["access-control-allow-credentials"] == "true"


async def test_an_unlisted_origin_gets_no_cors_headers(api: AsyncClient) -> None:
    headers = {**PREFLIGHT_HEADERS, "Origin": "https://evil.test"}

    preflight = await api.options("/api/plans", headers=headers)
    response = await api.get("/api/session", headers={"Origin": "https://evil.test"})

    assert preflight.status_code == 400
    for each in (preflight, response):
        assert "access-control-allow-origin" not in each.headers


async def test_no_origin_is_allowed_by_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("CORS_ORIGINS", raising=False)

    assert CorsSettings(_env_file=tmp_path / "missing.env").cors_origins == []


async def test_origins_are_read_as_a_list(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text(f'CORS_ORIGINS=["{SITE}", "https://site.test"]\n')

    assert CorsSettings(_env_file=env_file).cors_origins == [SITE, "https://site.test"]


def test_a_wildcard_origin_is_refused() -> None:
    with pytest.raises(ValidationError, match="list each origin"):
        CorsSettings(cors_origins=[SITE, "*"])
