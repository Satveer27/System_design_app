import asyncio
import smtplib
from email.message import EmailMessage
from typing import Protocol

from app.config import EmailSettings

SMTP_TIMEOUT_SECONDS = 10


class EmailSender(Protocol):
    async def send_sign_in_link(self, email: str, link: str) -> None: ...


class SmtpEmailSender:
    def __init__(self, settings: EmailSettings) -> None:
        self.settings = settings

    async def send_sign_in_link(self, email: str, link: str) -> None:
        await asyncio.to_thread(self.send, email, link)

    def send(self, email: str, link: str) -> None:
        message = EmailMessage()
        message["From"] = self.settings.email_from
        message["To"] = email
        message["Subject"] = "Your sign-in link"
        message.set_content(
            "Use this link to sign in. It works once and expires in 15 minutes.\n\n"
            f"{link}\n"
        )
        with smtplib.SMTP(
            self.settings.smtp_host,
            self.settings.smtp_port,
            timeout=SMTP_TIMEOUT_SECONDS,
        ) as server:
            server.starttls()
            server.login(
                self.settings.smtp_username,
                self.settings.smtp_password.get_secret_value(),
            )
            server.send_message(message)
