import httpx

from app.fpl.errors import FplRequestError

BOOTSTRAP_URL = "https://fantasy.premierleague.com/api/bootstrap-static/"
FIXTURES_URL = "https://fantasy.premierleague.com/api/fixtures/"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
TIMEOUT_SECONDS = 30.0


def fetch_bootstrap(transport: httpx.BaseTransport | None = None) -> bytes:
    """The raw player list response. `transport` replaces the network in tests."""
    return fetch(BOOTSTRAP_URL, transport)


def fetch_fixtures(transport: httpx.BaseTransport | None = None) -> bytes:
    """The raw fixtures response. `transport` replaces the network in tests."""
    return fetch(FIXTURES_URL, transport)


def fetch(url: str, transport: httpx.BaseTransport | None) -> bytes:
    try:
        with httpx.Client(
            headers={"User-Agent": USER_AGENT},
            timeout=TIMEOUT_SECONDS,
            transport=transport,
        ) as client:
            response = client.get(url)
    except httpx.HTTPError as error:
        raise FplRequestError(f"Request to {url} failed: {error}") from error
    if response.status_code != httpx.codes.OK:
        raise FplRequestError(f"{url} returned {response.status_code}")
    return response.content
