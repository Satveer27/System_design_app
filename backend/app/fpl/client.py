import httpx

from app.fpl.errors import FplRequestError

BOOTSTRAP_URL = "https://fantasy.premierleague.com/api/bootstrap-static/"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
TIMEOUT_SECONDS = 30.0


def fetch_bootstrap(transport: httpx.BaseTransport | None = None) -> bytes:
    """The raw player list response. `transport` replaces the network in tests."""
    try:
        with httpx.Client(
            headers={"User-Agent": USER_AGENT},
            timeout=TIMEOUT_SECONDS,
            transport=transport,
        ) as client:
            response = client.get(BOOTSTRAP_URL)
    except httpx.HTTPError as error:
        raise FplRequestError(f"Request to {BOOTSTRAP_URL} failed: {error}") from error
    if response.status_code != httpx.codes.OK:
        raise FplRequestError(f"{BOOTSTRAP_URL} returned {response.status_code}")
    return response.content
