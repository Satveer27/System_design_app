from datetime import timedelta

import httpx
import pytest

from app.fpl.client import BOOTSTRAP_URL, DEFAULT_RETRY_AFTER, fetch_bootstrap
from app.fpl.errors import FplRateLimitError, FplRequestError


def test_fetch_returns_the_response_bytes_unchanged() -> None:
    body = b'{"events": [],  "teams": []}'
    transport = httpx.MockTransport(lambda _: httpx.Response(200, content=body))

    assert fetch_bootstrap(transport) == body


def test_fetch_requests_bootstrap_static_with_browser_agent_and_timeout() -> None:
    requests: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, content=b"{}")

    fetch_bootstrap(httpx.MockTransport(respond))

    [request] = requests
    assert str(request.url) == BOOTSTRAP_URL
    assert BOOTSTRAP_URL.endswith("/api/bootstrap-static/")
    assert request.headers["User-Agent"].startswith("Mozilla/5.0")
    assert request.extensions["timeout"] == {
        "connect": 30.0,
        "read": 30.0,
        "write": 30.0,
        "pool": 30.0,
    }


@pytest.mark.parametrize("status", [204, 302, 403, 404, 500, 503])
def test_non_200_response_raises_request_error(status: int) -> None:
    transport = httpx.MockTransport(lambda _: httpx.Response(status))

    with pytest.raises(FplRequestError, match=str(status)):
        fetch_bootstrap(transport)


@pytest.mark.parametrize("error", [httpx.ConnectError, httpx.ReadTimeout])
def test_network_failure_raises_request_error(
    error: type[httpx.TransportError],
) -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise error("network down", request=request)

    with pytest.raises(FplRequestError, match="network down") as raised:
        fetch_bootstrap(httpx.MockTransport(fail))

    assert isinstance(raised.value.__cause__, error)


def test_429_raises_a_rate_limit_error_with_the_retry_after_header() -> None:
    transport = httpx.MockTransport(
        lambda _: httpx.Response(429, headers={"Retry-After": "120"})
    )

    with pytest.raises(FplRateLimitError) as raised:
        fetch_bootstrap(transport)

    assert raised.value.retry_after == timedelta(seconds=120)


@pytest.mark.parametrize("headers", [{}, {"Retry-After": "Wed, 21 Oct 2026 07:28:00"}])
def test_429_without_a_number_of_seconds_uses_the_default(
    headers: dict[str, str],
) -> None:
    transport = httpx.MockTransport(lambda _: httpx.Response(429, headers=headers))

    with pytest.raises(FplRateLimitError) as raised:
        fetch_bootstrap(transport)

    assert raised.value.retry_after == DEFAULT_RETRY_AFTER


def test_a_rate_limit_error_is_a_request_error() -> None:
    assert issubclass(FplRateLimitError, FplRequestError)
