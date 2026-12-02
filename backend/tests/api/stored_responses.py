from datetime import UTC, datetime
from pathlib import Path

from app.fpl.bootstrap import parse_bootstrap
from app.fpl.fixtures import parse_fixtures

FIXTURES_DIR = Path(__file__).parents[1] / "fixtures"
BOOTSTRAP = parse_bootstrap((FIXTURES_DIR / "bootstrap_static.json").read_bytes())
FIXTURES = parse_fixtures((FIXTURES_DIR / "fixtures.json").read_bytes())
FETCHED_AT = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
NEXT_GAMEWEEK = next(gameweek for gameweek in BOOTSTRAP.gameweeks if gameweek.is_next)
