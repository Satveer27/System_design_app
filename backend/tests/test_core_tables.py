from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import inspect, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Base
from app.fpl.bootstrap import Position, parse_bootstrap
from app.fpl.live import parse_live
from app.models import Club, Fixture, Gameweek, Player, PlayerFixtureStats

BOOTSTRAP = parse_bootstrap(
    (Path(__file__).parent / "fixtures" / "bootstrap_static.json").read_bytes()
)
FETCHED_AT = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)


def make_club(index: int) -> Club:
    return Club(**BOOTSTRAP.clubs[index].model_dump(), fetched_at=FETCHED_AT)


def make_gameweek() -> Gameweek:
    return Gameweek(**BOOTSTRAP.gameweeks[0].model_dump(), fetched_at=FETCHED_AT)


def make_player(club_id: int) -> Player:
    source = BOOTSTRAP.players[0]
    return Player(
        id=source.id,
        code=source.code,
        first_name=source.first_name,
        second_name=source.second_name,
        web_name=source.web_name,
        club_id=club_id,
        position=source.position,
        price=Decimal(source.now_cost) / 10,
        status=source.status,
        news=source.news,
        chance_of_playing_next_round=source.chance_of_playing_next_round,
        ownership_pct=Decimal(str(source.selected_by_percent)),
        form=Decimal(str(source.form)),
        total_points=source.total_points,
        minutes=source.minutes,
        goals_scored=source.goals_scored,
        assists=source.assists,
        clean_sheets=source.clean_sheets,
        goals_conceded=source.goals_conceded,
        saves=source.saves,
        bonus=source.bonus,
        bps=source.bps,
        expected_goals=Decimal(str(source.expected_goals)),
        expected_assists=Decimal(str(source.expected_assists)),
        fpl_expected_points_next=Decimal(str(source.ep_next)),
        fetched_at=FETCHED_AT,
    )


def make_fixture(home_club_id: int, away_club_id: int) -> Fixture:
    return Fixture(
        id=1,
        gameweek_id=1,
        kickoff_time=datetime(2026, 8, 21, 19, 0, tzinfo=UTC),
        home_club_id=home_club_id,
        away_club_id=away_club_id,
        home_score=2,
        away_score=1,
        started=True,
        finished=True,
        home_difficulty=2,
        away_difficulty=5,
        stats_complete=False,
        fetched_at=FETCHED_AT,
    )


def column_values(row: Base) -> dict[str, object]:
    return {
        attribute.key: getattr(row, attribute.key)
        for attribute in inspect(type(row)).column_attrs
    }


async def save(session: AsyncSession, *rows: Base) -> None:
    """Commits rows in the given order and forgets them, so reads hit the database."""
    for row in rows:
        session.add(row)
        await session.flush()
    await session.commit()
    session.expunge_all()


async def test_one_row_of_each_table_can_be_inserted_and_read(
    db_session: AsyncSession,
) -> None:
    home, away = make_club(0), make_club(1)
    rows: list[Club | Gameweek | Player | Fixture] = [
        home,
        away,
        make_gameweek(),
        make_player(home.id),
        make_fixture(home.id, away.id),
    ]
    expected = [(type(row), row.id, column_values(row)) for row in rows]

    await save(db_session, *rows)

    for model, row_id, values in expected:
        stored = await db_session.get(model, row_id)
        assert stored is not None
        assert column_values(stored) == values


async def test_position_is_read_back_as_a_position(db_session: AsyncSession) -> None:
    club = make_club(0)
    player = make_player(club.id)
    player_id = player.id
    await save(db_session, club, player)

    stored = await db_session.get(Player, player_id)

    assert stored is not None
    assert stored.position is Position.GOALKEEPER


async def test_unknown_values_can_be_left_empty(db_session: AsyncSession) -> None:
    home, away = make_club(0), make_club(1)
    player = make_player(home.id)
    player.chance_of_playing_next_round = None
    player.fpl_expected_points_next = None
    fixture = make_fixture(home.id, away.id)
    fixture.gameweek_id = None
    fixture.kickoff_time = None
    fixture.home_score = None
    fixture.away_score = None
    fixture.started = None
    fixture.finished = None
    player_id, fixture_id = player.id, fixture.id

    await save(db_session, home, away, player, fixture)

    stored_player = await db_session.get(Player, player_id)
    stored_fixture = await db_session.get(Fixture, fixture_id)
    assert stored_player is not None and stored_fixture is not None
    assert stored_player.chance_of_playing_next_round is None
    assert stored_player.fpl_expected_points_next is None
    assert stored_fixture.gameweek_id is None
    assert stored_fixture.kickoff_time is None
    assert stored_fixture.home_score is None
    assert stored_fixture.away_score is None
    assert stored_fixture.started is None
    assert stored_fixture.finished is None


async def test_merging_the_same_fpl_id_updates_the_row(
    db_session: AsyncSession,
) -> None:
    await save(db_session, make_club(0))
    renamed = make_club(0)
    renamed.name = "Renamed"

    await db_session.merge(renamed)
    await db_session.commit()

    names = await db_session.scalars(select(Club.name).where(Club.id == renamed.id))
    assert names.all() == ["Renamed"]


@pytest.mark.parametrize("model", [Club, Gameweek, Player, Fixture])
def test_ids_are_never_generated_by_the_database(model: type[Base]) -> None:
    assert inspect(model).primary_key[0].autoincrement is False


async def test_player_of_an_unknown_club_is_rejected(db_session: AsyncSession) -> None:
    with pytest.raises(IntegrityError):
        await save(db_session, make_player(club_id=999))


@pytest.mark.parametrize("field", ["gameweek_id", "home_club_id", "away_club_id"])
async def test_fixture_with_an_unknown_reference_is_rejected(
    db_session: AsyncSession, field: str
) -> None:
    home, away = make_club(0), make_club(1)
    fixture = make_fixture(home.id, away.id)
    setattr(fixture, field, 999)

    with pytest.raises(IntegrityError):
        await save(db_session, home, away, make_gameweek(), fixture)


@pytest.mark.parametrize(
    ("age", "is_applied"),
    [
        (timedelta(microseconds=-1), False),
        (timedelta(0), True),
        (timedelta(microseconds=1), True),
    ],
    ids=["older", "same", "newer"],
)
@pytest.mark.parametrize("model", [Club, Gameweek, Player, Fixture])
async def test_a_row_is_never_updated_with_older_data(
    db_session: AsyncSession,
    model: type[Club | Gameweek | Player | Fixture],
    age: timedelta,
    is_applied: bool,
) -> None:
    home, away = make_club(0), make_club(1)
    rows = [home, away, make_gameweek(), make_player(home.id)]
    rows.append(make_fixture(home.id, away.id))
    row_id = next(row.id for row in rows if isinstance(row, model))
    await save(db_session, *rows)

    await db_session.execute(
        update(model).where(model.id == row_id).values(fetched_at=FETCHED_AT + age)
    )

    stored = await db_session.scalar(select(model.fetched_at).where(model.id == row_id))
    assert stored == (FETCHED_AT + age if is_applied else FETCHED_AT)


async def test_upsert_of_an_older_file_changes_nothing(
    db_session: AsyncSession,
) -> None:
    club = make_club(0)
    club_id, name = club.id, club.name
    await save(db_session, club)
    older = {"name": "Old name", "fetched_at": FETCHED_AT - timedelta(days=1)}
    statement = insert(Club).values(
        id=club_id, code=club.code, short_name="OLD", **older
    )

    await db_session.execute(
        statement.on_conflict_do_update(index_elements=[Club.id], set_=older)
    )

    stored = await db_session.scalar(select(Club.name).where(Club.id == club_id))
    assert stored == name


async def test_a_row_without_fetched_at_is_rejected(db_session: AsyncSession) -> None:
    club = Club(**BOOTSTRAP.clubs[0].model_dump())

    with pytest.raises(IntegrityError):
        await save(db_session, club)


LIVE = Path(__file__).parent / "fixtures" / "live_gw1.json"


async def test_a_fixture_is_not_complete_until_flagged(
    db_session: AsyncSession,
) -> None:
    home, away = make_club(0), make_club(1)
    fixture = make_fixture(home.id, away.id)
    await save(db_session, home, away, make_gameweek())
    await db_session.execute(
        insert(Fixture).values(
            id=fixture.id,
            home_club_id=home.id,
            away_club_id=away.id,
            home_difficulty=2,
            away_difficulty=5,
            fetched_at=FETCHED_AT,
        )
    )

    stored = await db_session.get(Fixture, fixture.id)

    assert stored is not None
    assert stored.stats_complete is False


async def test_player_fixture_stats_are_stored_once_per_player_and_fixture(
    db_session: AsyncSession,
) -> None:
    home, away = make_club(0), make_club(1)
    player = make_player(home.id)
    stats = parse_live(LIVE.read_bytes()).elements[0].stats
    row = {
        "player_id": player.id,
        "fixture_id": 1,
        "gameweek_id": 1,
        "club_id": home.id,
        "opponent_id": away.id,
        "was_home": True,
    } | stats.model_dump()
    await save(
        db_session,
        home,
        away,
        make_gameweek(),
        player,
        make_fixture(home.id, away.id),
    )
    await db_session.execute(insert(PlayerFixtureStats).values(row))

    with pytest.raises(IntegrityError):
        await db_session.execute(insert(PlayerFixtureStats).values(row))


async def test_a_club_and_a_player_saved_without_a_code_get_code_0(
    db_session: AsyncSession,
) -> None:
    club = Club(id=99, name="New", short_name="NEW", fetched_at=FETCHED_AT)
    player = make_player(99)
    player.id = 9999
    await save(db_session, club)
    stored_columns = {
        column.name: getattr(player, column.name)
        for column in Player.__table__.columns
        if column.name != "code" and getattr(player, column.name) is not None
    }
    await db_session.execute(insert(Player).values(stored_columns))

    assert await db_session.scalar(select(Club.code).where(Club.id == 99)) == 0
    assert await db_session.scalar(select(Player.code).where(Player.id == 9999)) == 0
