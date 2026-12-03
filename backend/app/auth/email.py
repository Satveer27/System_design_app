import logging

import httpx

from app.config import EmailSettings

logger = logging.getLogger(__name__)
RESEND_URL = "https://api.resend.com/emails"
TIMEOUT_SECONDS = 10.0


class EmailSender:
    """Sends links through the Resend API with the app's shared HTTP client."""

    def __init__(self, settings: EmailSettings, client: httpx.AsyncClient) -> None:
        self.settings = settings
        self.client = client

    async def send_verification_link(self, email: str, link: str) -> None:
        await self.send(
            email,
            "Confirm your email address",
            "Use this link to confirm your email address and finish creating your "
            "account. It works once and expires in 15 minutes.",
            link,
        )

    async def send_password_reset_link(self, email: str, link: str) -> None:
        await self.send(
            email,
            "Reset your password",
            "Use this link to choose a new password. It works once and expires in "
            "15 minutes. If you did not ask for it, ignore this email.",
            link,
        )

    async def send(self, email: str, subject: str, text: str, link: str) -> None:
        """Sends the email. A failure is logged without the address or link."""
        try:
            await self.post_to_resend(email, subject, f"{text}\n\n{link}\n")
        except httpx.HTTPError as error:
            logger.warning("Email not sent: %s", type(error).__name__)

    async def post_to_resend(self, email: str, subject: str, text: str) -> None:
        api_key = self.settings.resend_api_key.get_secret_value()
        response = await self.client.post(
            RESEND_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "from": self.settings.email_from,
                "to": [email],
                "subject": subject,
                "text": text,
            },
            timeout=TIMEOUT_SECONDS,
        )
        response.raise_for_status()
