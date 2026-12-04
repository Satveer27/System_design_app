import httpx

from app.fpl.errors import FplNotFoundError, FplRequestError

BOOTSTRAP_URL = "https://fantasy.premierleague.com/api/bootstrap-static/"
FIXTURES_URL = "https://fantasy.premierleague.com/api/fixtures/"
API_URL = "https://fantasy.premierleague.com/api"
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


def fetch_live(gameweek: int, transport: httpx.BaseTransport | None = None) -> bytes:
    """The raw live stats response for every player in a gameweek."""
    return fetch(f"{API_URL}/event/{gameweek}/live/", transport)


def fetch_element_summary(
    player_id: int, transport: httpx.BaseTransport | None = None
) -> bytes:
    """The raw per-fixture history response for one player."""
    return fetch(f"{API_URL}/element-summary/{player_id}/", transport)


def fetch_entry(team_id: int, transport: httpx.BaseTransport | None = None) -> bytes:
    """The raw response describing one manager's team."""
    return fetch(f"{API_URL}/entry/{team_id}/", transport)


def fetch_picks(
    team_id: int, gameweek: int, transport: httpx.BaseTransport | None = None
) -> bytes:
    """The raw response with one team's 15 picks and bank for a gameweek."""
    return fetch(f"{API_URL}/entry/{team_id}/event/{gameweek}/picks/", transport)


def fetch_history(team_id: int, transport: httpx.BaseTransport | None = None) -> bytes:
    """The raw response with one team's gameweeks and the chips it has played."""
    return fetch(f"{API_URL}/entry/{team_id}/history/", transport)


def fetch_transfers(
    team_id: int, transport: httpx.BaseTransport | None = None
) -> bytes:
    """The raw response with every transfer one team made up to the last deadline."""
    return fetch(f"{API_URL}/entry/{team_id}/transfers/", transport)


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
    if response.status_code == httpx.codes.NOT_FOUND:
        raise FplNotFoundError(f"{url} returned {response.status_code}")
    if response.status_code != httpx.codes.OK:
        raise FplRequestError(f"{url} returned {response.status_code}")
    return response.content
