from urllib.parse import parse_qs, urlsplit

import httpx
from httpx import AsyncClient

from app.auth.google import TOKEN_URL, USERINFO_URL
from app.config import AuthSettings

SITE_URL = "https://site.test"
API_URL = "https://api.site.test"
AUTH_SETTINGS = AuthSettings(
    google_client_id="test-client-id",
    google_client_secret="test-client-secret",
    google_redirect_uri="https://test/api/auth/google/callback",
    site_url=SITE_URL,
    api_url=API_URL,
)


class FakeGoogle:
    """Answers Google's token and userinfo endpoints for one signed-in person."""

    def __init__(self) -> None:
        self.profile: dict[str, object] = {
            "sub": "google-123",
            "email": "manager@example.com",
            "email_verified": True,
        }
        self.token_status = 200
        self.requests: list[httpx.Request] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if str(request.url) == TOKEN_URL:
            return httpx.Response(self.token_status, json={"access_token": "token"})
        assert str(request.url) == USERINFO_URL
        return httpx.Response(200, json=self.profile)


async def start_sign_in(browser: AsyncClient, return_to: str = "/plans") -> str:
    """Begins a sign-in and returns the state sent to Google."""
    response = await browser.get(
        "/api/auth/google/start", params={"return_to": return_to}
    )
    assert response.status_code == 302
    return parse_qs(urlsplit(response.headers["location"]).query)["state"][0]


async def sign_in(browser: AsyncClient, return_to: str = "/plans") -> httpx.Response:
    state = await start_sign_in(browser, return_to)
    return await browser.get(
        "/api/auth/google/callback", params={"code": "code", "state": state}
    )
