from urllib.parse import urlencode

import httpx
from pydantic import BaseModel, ValidationError

from app.auth.errors import GoogleError
from app.config import AuthSettings

AUTHORIZATION_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"  # nosec B105
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
TIMEOUT_SECONDS = 10.0


class TokenResponse(BaseModel):
    access_token: str


class GoogleProfile(BaseModel):
    sub: str
    email: str
    email_verified: bool


class GoogleClient:
    """Google's OAuth authorisation code flow. `transport` replaces the network."""

    def __init__(
        self,
        settings: AuthSettings,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.settings = settings
        self.transport = transport

    def authorization_url(self, state: str) -> str:
        query = urlencode(
            {
                "client_id": self.settings.google_client_id,
                "redirect_uri": self.settings.google_redirect_uri,
                "response_type": "code",
                "scope": "openid email",
                "state": state,
            }
        )
        return f"{AUTHORIZATION_URL}?{query}"

    async def fetch_profile(self, code: str) -> GoogleProfile:
        """Exchanges the code from the callback for the person's profile."""
        try:
            async with httpx.AsyncClient(
                timeout=TIMEOUT_SECONDS, transport=self.transport
            ) as client:
                access_token = await self._exchange_code(client, code)
                response = await client.get(
                    USERINFO_URL,
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                response.raise_for_status()
                return GoogleProfile.model_validate_json(response.content)
        except (httpx.HTTPError, ValidationError) as error:
            raise GoogleError from error

    async def _exchange_code(self, client: httpx.AsyncClient, code: str) -> str:
        response = await client.post(
            TOKEN_URL,
            data={
                "code": code,
                "client_id": self.settings.google_client_id,
                "client_secret": self.settings.google_client_secret.get_secret_value(),
                "redirect_uri": self.settings.google_redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        response.raise_for_status()
        return TokenResponse.model_validate_json(response.content).access_token
