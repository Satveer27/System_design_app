import httpx

from app.config import EmailSettings

RESEND_URL = "https://api.resend.com/emails"
TIMEOUT_SECONDS = 10.0


class EmailSender:
    """Sends sign-in links through the Resend API. `transport` replaces the network."""

    def __init__(
        self,
        settings: EmailSettings,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.settings = settings
        self.transport = transport

    async def send_sign_in_link(self, email: str, link: str) -> None:
        api_key = self.settings.resend_api_key.get_secret_value()
        text = (
            "Use this link to sign in. It works once and expires in 15 minutes.\n\n"
            f"{link}\n"
        )
        async with httpx.AsyncClient(
            timeout=TIMEOUT_SECONDS, transport=self.transport
        ) as client:
            response = await client.post(
                RESEND_URL,
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "from": self.settings.email_from,
                    "to": [email],
                    "subject": "Your sign-in link",
                    "text": text,
                },
            )
            response.raise_for_status()
