import json

import httpx
import pytest

from app.auth.email import RESEND_URL, EmailSender
from app.config import EmailSettings
from app.main import app

SETTINGS = EmailSettings(
    resend_api_key="re_test", email_from="Site <noreply@site.test>"
)


async def test_the_link_is_posted_to_resend_through_the_given_client() -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"id": "abc"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        sender = EmailSender(SETTINGS, client)
        await sender.send_verification_link(
            "a@example.com", "https://api.site.test/x?token=t"
        )
        await sender.send_password_reset_link(
            "b@example.com", "https://site.test/reset-password?token=r"
        )

    assert len(requests) == 2
    request = requests[0]
    assert str(request.url) == RESEND_URL
    assert request.headers["authorization"] == "Bearer re_test"
    body = json.loads(request.content)
    assert body["from"] == "Site <noreply@site.test>"
    assert body["to"] == ["a@example.com"]
    assert "https://api.site.test/x?token=t" in body["text"]


async def test_a_resend_error_is_logged_without_the_address_or_link(
    caplog: pytest.LogCaptureFixture,
) -> None:
    transport = httpx.MockTransport(lambda _: httpx.Response(403))
    async with httpx.AsyncClient(transport=transport) as client:
        sender = EmailSender(SETTINGS, client)

        await sender.send_verification_link(
            "a@example.com", "https://x.test/?token=secret"
        )

    assert "HTTPStatusError" in caplog.text
    assert "a@example.com" not in caplog.text
    assert "secret" not in caplog.text


async def test_the_app_opens_one_http_client_and_closes_it_on_shutdown() -> None:
    async with app.router.lifespan_context(app):
        client = app.state.http_client
        assert isinstance(client, httpx.AsyncClient)
        assert not client.is_closed

    assert client.is_closed
