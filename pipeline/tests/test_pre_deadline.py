import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from app.fpl.bootstrap import parse_bootstrap
from app.fpl.errors import FplError, FplRateLimitError, FplShapeError
from app.models import ExpectedPointsSnapshot, FplRequestPause, Gameweek, Player
from botocore.client import BaseClient
from conftest import BUCKET
from saved_player_list import FETCHED_AT, FIXTURE, LATER, save_player_list
from sqlalchemy import Row, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from tasks import pre_deadline, raw_store
from tasks.load_clubs_gameweeks import load_clubs_gameweeks
from tasks.load_players import load_players
from tasks.pre_deadline import run_pre_deadline
from tasks.raw_store import RawStore

ONE_HOUR = timedelta(hours=1)


@pytest.fixture(autouse=True)
async def players_loaded(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    save_player_list(store, monkeypatch, FIXTURE.read_bytes())
    await load_clubs_gameweeks(db_session, store)
    await load_players(db_session, store)


@pytest.fixture
def alerts(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    sent: list[str] = []
    monkeypatch.setattr(pre_deadline, "send_alert", sent.append)
    return sent


@pytest.fixture
def fetches(monkeypatch: pytest.MonkeyPatch) -> list[bytes]:
    """Records each fetch of the player list, which returns the stored real response."""
    calls: list[bytes] = []

    def fetch() -> bytes:
        calls.append(FIXTURE.read_bytes())
        return calls[-1]

    monkeypatch.setattr(pre_deadline, "fetch_bootstrap", fetch)
    return calls


async def next_gameweek(session: AsyncSession) -> Row[int, datetime]:
    result = await session.execute(
        select(Gameweek.id, Gameweek.deadline_time).where(Gameweek.is_next)
    )
    return result.one()


async def snapshots(session: AsyncSession) -> list[ExpectedPointsSnapshot]:
    return list(await session.scalars(select(ExpectedPointsSnapshot)))


def raw_keys(s3: BaseClient, prefix: str) -> list[str]:
    listing = s3.list_objects_v2(Bucket=BUCKET, Prefix=prefix)
    return [item["Key"] for item in listing.get("Contents", [])]


async def test_saves_expected_points_an_hour_before_the_deadline(
    db_session: AsyncSession,
    store: RawStore,
    s3: BaseClient,
    fetches: list[bytes],
    alerts: list[str],
) -> None:
    gameweek = await next_gameweek(db_session)
    now = gameweek.deadline_time - ONE_HOUR

    await run_pre_deadline(db_session, store, now)

    elements = json.loads(FIXTURE.read_bytes())["elements"]
    saved = {row.player_id: row for row in await snapshots(db_session)}
    assert len(saved) == len(elements)
    for element in elements:
        row = saved[element["id"]]
        assert row.gameweek_id == gameweek.id
        assert row.saved_at == now
        assert row.expected_points == Decimal(element["ep_next"])
    assert len(raw_keys(s3, f"bootstrap-static/gw{gameweek.id}/")) == 1
    assert alerts == []


async def test_stores_a_missing_expected_points_as_null(
    db_session: AsyncSession,
    store: RawStore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    response = json.loads(FIXTURE.read_bytes())
    response["elements"][0]["ep_next"] = None
    monkeypatch.setattr(
        pre_deadline, "fetch_bootstrap", lambda: json.dumps(response).encode()
    )
    gameweek = await next_gameweek(db_session)

    await run_pre_deadline(db_session, store, gameweek.deadline_time - ONE_HOUR)

    row = await db_session.get(
        ExpectedPointsSnapshot, (gameweek.id, response["elements"][0]["id"])
    )
    assert row is not None
    assert row.expected_points is None


async def test_second_run_for_the_same_gameweek_changes_nothing(
    db_session: AsyncSession,
    store: RawStore,
    s3: BaseClient,
    fetches: list[bytes],
) -> None:
    gameweek = await next_gameweek(db_session)
    first = gameweek.deadline_time - ONE_HOUR
    await run_pre_deadline(db_session, store, first)
    before = [(row.player_id, row.saved_at) for row in await snapshots(db_session)]

    await run_pre_deadline(db_session, store, first + timedelta(minutes=30))

    after = [(row.player_id, row.saved_at) for row in await snapshots(db_session)]
    assert sorted(after) == sorted(before)
    assert len(fetches) == 2
    assert len(raw_keys(s3, f"bootstrap-static/gw{gameweek.id}/")) == 1


async def test_existing_rows_are_kept_when_the_insert_repeats(
    db_session: AsyncSession, store: RawStore, fetches: list[bytes]
) -> None:
    gameweek = await next_gameweek(db_session)
    now = gameweek.deadline_time - ONE_HOUR
    body = FIXTURE.read_bytes()
    bootstrap = parse_bootstrap(body)
    await pre_deadline.save_snapshot(
        db_session, store, body, bootstrap, gameweek.id, now
    )

    await pre_deadline.save_snapshot(
        db_session, store, body, bootstrap, gameweek.id, now + timedelta(minutes=5)
    )

    saved_at = set(row.saved_at for row in await snapshots(db_session))
    assert saved_at == {now}


async def test_does_nothing_more_than_an_hour_before_the_deadline(
    db_session: AsyncSession, store: RawStore, fetches: list[bytes]
) -> None:
    gameweek = await next_gameweek(db_session)

    await run_pre_deadline(
        db_session, store, gameweek.deadline_time - ONE_HOUR - timedelta(seconds=1)
    )

    assert len(fetches) == 1
    assert await snapshots(db_session) == []


async def test_failed_shape_check_saves_no_rows(
    db_session: AsyncSession,
    store: RawStore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    response = json.loads(FIXTURE.read_bytes())
    del response["elements"][0]["ep_next"]
    monkeypatch.setattr(
        pre_deadline, "fetch_bootstrap", lambda: json.dumps(response).encode()
    )
    gameweek = await next_gameweek(db_session)

    with pytest.raises(FplShapeError):
        await run_pre_deadline(db_session, store, gameweek.deadline_time - ONE_HOUR)

    count = await db_session.scalar(
        select(func.count(ExpectedPointsSnapshot.player_id))
    )
    assert count == 0


async def test_alerts_when_the_deadline_passed_without_a_snapshot(
    db_session: AsyncSession,
    store: RawStore,
    fetches: list[bytes],
    alerts: list[str],
) -> None:
    gameweek = await next_gameweek(db_session)

    await run_pre_deadline(
        db_session, store, gameweek.deadline_time + timedelta(minutes=10)
    )

    assert alerts == [
        f"No expected points saved before the deadline of gameweek {gameweek.id}"
    ]
    assert len(fetches) == 1


async def test_no_alert_when_the_snapshot_was_saved(
    db_session: AsyncSession,
    store: RawStore,
    fetches: list[bytes],
    alerts: list[str],
) -> None:
    gameweek = await next_gameweek(db_session)
    await run_pre_deadline(db_session, store, gameweek.deadline_time - ONE_HOUR)

    await run_pre_deadline(
        db_session, store, gameweek.deadline_time + timedelta(minutes=10)
    )

    assert alerts == []


async def test_alerts_once_for_a_missed_deadline(
    db_session: AsyncSession,
    store: RawStore,
    fetches: list[bytes],
    alerts: list[str],
) -> None:
    gameweek = await next_gameweek(db_session)

    await run_pre_deadline(
        db_session, store, gameweek.deadline_time + timedelta(minutes=10)
    )
    await run_pre_deadline(
        db_session, store, gameweek.deadline_time + timedelta(minutes=70)
    )

    assert len(alerts) == 1


async def test_saves_a_player_missing_from_the_stored_players(
    db_session: AsyncSession,
    store: RawStore,
    fetches: list[bytes],
) -> None:
    gameweek = await next_gameweek(db_session)
    new_player = json.loads(FIXTURE.read_bytes())["elements"][0]["id"]
    await db_session.execute(delete(Player).where(Player.id == new_player))

    await run_pre_deadline(db_session, store, gameweek.deadline_time - ONE_HOUR)

    row = await db_session.get(ExpectedPointsSnapshot, (gameweek.id, new_player))
    assert row is not None
    assert await db_session.get(Player, new_player) is not None


async def test_fails_when_the_response_is_for_another_gameweek(
    db_session: AsyncSession,
    store: RawStore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    response = json.loads(FIXTURE.read_bytes())
    for event in response["events"]:
        event["is_next"] = False
    monkeypatch.setattr(
        pre_deadline, "fetch_bootstrap", lambda: json.dumps(response).encode()
    )
    gameweek = await next_gameweek(db_session)

    with pytest.raises(FplError):
        await run_pre_deadline(db_session, store, gameweek.deadline_time - ONE_HOUR)

    assert await snapshots(db_session) == []


async def test_every_run_saves_the_player_list(
    db_session: AsyncSession,
    store: RawStore,
    s3: BaseClient,
    fetches: list[bytes],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gameweek = await next_gameweek(db_session)
    before = len(raw_keys(s3, "bootstrap-static/"))
    monkeypatch.setattr(raw_store, "utc_now", lambda: LATER)

    await run_pre_deadline(
        db_session, store, gameweek.deadline_time - timedelta(days=3)
    )

    assert len(raw_keys(s3, "bootstrap-static/")) == before + 1


async def test_a_deadline_moved_earlier_is_used_before_the_next_daily_sync(
    db_session: AsyncSession,
    store: RawStore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gameweek = await next_gameweek(db_session)
    now = FETCHED_AT + ONE_HOUR
    assert gameweek.deadline_time - now > ONE_HOUR
    response = json.loads(FIXTURE.read_bytes())
    for event in response["events"]:
        if event["id"] == gameweek.id:
            event["deadline_time"] = (now + timedelta(minutes=30)).isoformat()
    monkeypatch.setattr(
        pre_deadline, "fetch_bootstrap", lambda: json.dumps(response).encode()
    )

    await run_pre_deadline(db_session, store, now)

    assert len(await snapshots(db_session)) == len(response["elements"])


async def test_a_rate_limited_request_starts_a_pause_and_fails_the_run(
    db_session: AsyncSession,
    store: RawStore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def limited() -> bytes:
        raise FplRateLimitError("429", timedelta(minutes=10))

    monkeypatch.setattr(pre_deadline, "fetch_bootstrap", limited)
    gameweek = await next_gameweek(db_session)

    with pytest.raises(FplRateLimitError):
        await run_pre_deadline(db_session, store, gameweek.deadline_time - ONE_HOUR)

    assert await db_session.scalar(select(func.count(FplRequestPause.id))) == 1


async def test_runs_while_requests_are_paused(
    db_session: AsyncSession, store: RawStore, fetches: list[bytes]
) -> None:
    db_session.add(
        FplRequestPause(id=1, paused_until=datetime.now(UTC) + timedelta(days=30))
    )
    gameweek = await next_gameweek(db_session)

    await run_pre_deadline(db_session, store, gameweek.deadline_time - ONE_HOUR)

    assert len(fetches) == 1
    assert len(await snapshots(db_session)) > 0
