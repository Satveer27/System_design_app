import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from tasks import raw_store
from tasks.raw_store import RawStore

FIXTURE = Path(__file__).parents[2] / "backend/tests/fixtures/bootstrap_static.json"
FETCHED_AT = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
LATER = FETCHED_AT + timedelta(days=1)


def player_list() -> dict[str, Any]:
    response: dict[str, Any] = json.loads(FIXTURE.read_bytes())
    return response


def save_player_list(
    store: RawStore,
    monkeypatch: pytest.MonkeyPatch,
    body: bytes,
    fetched_at: datetime = FETCHED_AT,
) -> None:
    monkeypatch.setattr(raw_store, "utc_now", lambda: fetched_at)
    store.save("bootstrap-static", body)
