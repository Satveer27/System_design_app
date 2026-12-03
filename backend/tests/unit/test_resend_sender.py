import json

import httpx
import pytest

from app.auth.email import RESEND_URL, EmailSender
from app.config import EmailSettings

SETTINGS = EmailSettings(
    resend_api_key="re_test", email_from="Site <noreply@site.test>"
)


async def test_the_link_is_posted_to_resend() -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"id": "abc"})

    sender = EmailSender(SETTINGS, transport=httpx.MockTransport(handle))

    await sender.send_verification_link(
        "a@example.com", "https://api.site.test/x?token=t"
    )

    [request] = requests
    assert str(request.url) == RESEND_URL
    assert request.headers["authorization"] == "Bearer re_test"
    body = json.loads(request.content)
    assert body["from"] == "Site <noreply@site.test>"
    assert body["to"] == ["a@example.com"]
    assert "https://api.site.test/x?token=t" in body["text"]


async def test_a_resend_error_is_logged_without_the_address_or_link(
    caplog: pytest.LogCaptureFixture,
) -> None:
    sender = EmailSender(
        SETTINGS, transport=httpx.MockTransport(lambda _: httpx.Response(403))
    )

    await sender.send_verification_link("a@example.com", "https://x.test/?token=secret")

    assert "HTTPStatusError" in caplog.text
    assert "a@example.com" not in caplog.text
    assert "secret" not in caplog.text
