import asyncio

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Connection, inspect, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import Settings


def read_indexes(connection: Connection) -> dict[str, set[tuple[str | None, ...]]]:
    """Each table with the column lists of its indexes."""
    inspector = inspect(connection)
    return {
        table: {tuple(index["column_names"]) for index in inspector.get_indexes(table)}
        for table in inspector.get_table_names()
    }


async def current_indexes() -> dict[str, set[tuple[str | None, ...]]]:
    engine = create_async_engine(Settings().database_url)
    async with engine.connect() as connection:
        indexes = await connection.run_sync(read_indexes)
    await engine.dispose()
    return indexes


async def function_names() -> list[str]:
    engine = create_async_engine(Settings().database_url)
    async with engine.connect() as connection:
        result = await connection.execute(
            text(
                "SELECT proname FROM pg_proc "
                "WHERE pronamespace = 'public'::regnamespace"
            )
        )
        names = list(result.scalars())
    await engine.dispose()
    return names


async def applied_revisions() -> list[str]:
    engine = create_async_engine(Settings().database_url)
    async with engine.connect() as connection:
        result = await connection.execute(
            text("SELECT version_num FROM alembic_version")
        )
        revisions = list(result.scalars())
    await engine.dispose()
    return revisions


def test_migrations_upgrade_and_downgrade_cleanly(
    existing_temporary_database: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DB_NAME", existing_temporary_database)
    config = Config("alembic.ini")
    head = ScriptDirectory.from_config(config).get_current_head()

    command.upgrade(config, "head")
    assert asyncio.run(applied_revisions()) == [head]

    command.downgrade(config, "base")
    assert asyncio.run(applied_revisions()) == []

    command.upgrade(config, "head")
    assert asyncio.run(applied_revisions()) == [head]


def test_core_tables_are_created_with_indexes_and_removed(
    existing_temporary_database: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DB_NAME", existing_temporary_database)
    config = Config("alembic.ini")

    command.upgrade(config, "head")
    indexes = asyncio.run(current_indexes())
    assert {"clubs", "gameweeks", "players", "fixtures"} <= indexes.keys()
    assert indexes["players"] == {
        ("club_id",),
        ("position",),
        ("total_points", "id"),
        ("form", "id"),
        ("price", "id"),
    }
    assert indexes["fixtures"] == {
        ("gameweek_id",),
        ("home_club_id",),
        ("away_club_id",),
    }
    command.check(config)

    command.downgrade(config, "base")
    assert asyncio.run(current_indexes()).keys() == {"alembic_version"}
    assert asyncio.run(function_names()) == []


def test_users_table_is_created_and_removed(
    existing_temporary_database: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DB_NAME", existing_temporary_database)
    config = Config("alembic.ini")

    command.upgrade(config, "head")
    assert "users" in asyncio.run(current_indexes())
    command.check(config)

    command.downgrade(config, "79046fdd73fd")
    assert "users" not in asyncio.run(current_indexes())


async def fixture_nullable_columns() -> set[str]:
    engine = create_async_engine(Settings().database_url)
    async with engine.connect() as connection:
        result = await connection.execute(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'fixtures' AND is_nullable = 'YES'"
            )
        )
        names = set(result.scalars())
    await engine.dispose()
    return names


def test_fixture_started_and_finished_are_nullable_and_downgrade_restores_not_null(
    existing_temporary_database: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DB_NAME", existing_temporary_database)
    config = Config("alembic.ini")

    command.upgrade(config, "head")
    assert {"started", "finished"} <= asyncio.run(fixture_nullable_columns())

    command.downgrade(config, "4e8e3e418a02")
    assert not {"started", "finished"} & asyncio.run(fixture_nullable_columns())

    command.upgrade(config, "head")
    assert {"started", "finished"} <= asyncio.run(fixture_nullable_columns())


async def snapshot_price_is_nullable() -> bool | None:
    """Whether the snapshot price allows NULL, or None if there is no such column."""
    engine = create_async_engine(Settings().database_url)
    async with engine.connect() as connection:
        result = await connection.execute(
            text(
                "SELECT is_nullable = 'YES' FROM information_schema.columns "
                "WHERE table_name = 'expected_points_snapshots' "
                "AND column_name = 'price'"
            )
        )
        nullable = result.scalar()
    await engine.dispose()
    return nullable


def test_snapshot_price_is_added_not_null_and_removed(
    existing_temporary_database: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DB_NAME", existing_temporary_database)
    config = Config("alembic.ini")

    command.upgrade(config, "head")
    assert asyncio.run(snapshot_price_is_nullable()) is False

    command.downgrade(config, "94252e1753d6")
    assert asyncio.run(snapshot_price_is_nullable()) is None


def test_player_fixture_stats_table_is_created_and_removed(
    existing_temporary_database: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DB_NAME", existing_temporary_database)
    config = Config("alembic.ini")

    command.upgrade(config, "head")
    indexes = asyncio.run(current_indexes())
    assert indexes["player_fixture_stats"] == {("gameweek_id",)}
    command.check(config)

    command.downgrade(config, "94252e1753d6")
    assert "player_fixture_stats" not in asyncio.run(current_indexes())


STATS_COLUMNS = (
    "minutes, goals_scored, assists, clean_sheets, goals_conceded, saves, bonus, bps, "
    "expected_goals, expected_assists, expected_goals_conceded, "
    "defensive_contribution, total_points"
)
STATS_VALUES = "90, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0"
PLAYER_COLUMNS = (
    "first_name, second_name, web_name, position, price, status, news, ownership_pct, "
    "form, total_points, minutes, goals_scored, assists, clean_sheets, goals_conceded, "
    "saves, bonus, bps, expected_goals, expected_assists, fetched_at"
)
PLAYER_VALUES = (
    "'a', 'b', 'c', 'MID', 5.0, 'a', '', 1.0, 1.0, "
    "0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, now()"
)

# Fixture 1: club 1 home v club 2. Fixture 2: club 2 home v club 3.
# Player 1 (club 1) was home in fixture 1, player 2 (club 2) away in fixture 1,
# player 3 (club 1) is not in fixture 2.
SEED = [
    "INSERT INTO clubs (id, name, short_name, fetched_at) "
    "SELECT n, 'club', 'C', now() FROM generate_series(1, 3) AS n",
    "INSERT INTO gameweeks (id, deadline_time, is_current, is_next, finished, "
    "data_checked, fetched_at) VALUES (1, now(), false, false, true, true, now())",
    "INSERT INTO fixtures (id, gameweek_id, home_club_id, away_club_id, "
    "home_difficulty, away_difficulty, stats_complete, fetched_at) VALUES "
    "(1, 1, 1, 2, 2, 3, true, now()), (2, 1, 2, 3, 2, 3, true, now())",
    f"INSERT INTO players (id, club_id, {PLAYER_COLUMNS}) VALUES "
    f"(1, 1, {PLAYER_VALUES}), (2, 2, {PLAYER_VALUES}), (3, 1, {PLAYER_VALUES})",
    f"INSERT INTO player_fixture_stats (player_id, fixture_id, gameweek_id, "
    f"{STATS_COLUMNS}) VALUES (1, 1, 1, {STATS_VALUES}), (2, 1, 1, {STATS_VALUES}), "
    f"(3, 2, 1, {STATS_VALUES})",
]


async def run_sql(statements: list[str]) -> None:
    engine = create_async_engine(Settings().database_url)
    async with engine.begin() as connection:
        for statement in statements:
            await connection.execute(text(statement))
    await engine.dispose()


async def query_sql(statement: str) -> list[tuple[object, ...]]:
    engine = create_async_engine(Settings().database_url)
    async with engine.connect() as connection:
        rows = [tuple(row) for row in await connection.execute(text(statement))]
    await engine.dispose()
    return rows


def test_player_fixture_stats_club_opponent_and_side_are_backfilled(
    existing_temporary_database: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DB_NAME", existing_temporary_database)
    config = Config("alembic.ini")
    command.upgrade(config, "d7a3b9c41e20")
    asyncio.run(run_sql(SEED))

    command.upgrade(config, "e9b4c7a15d33")

    assert asyncio.run(
        query_sql(
            "SELECT player_id, fixture_id, club_id, opponent_id, was_home "
            "FROM player_fixture_stats ORDER BY player_id"
        )
    ) == [(1, 1, 1, 2, True), (2, 1, 2, 1, False)]
    assert asyncio.run(
        query_sql("SELECT id, stats_complete FROM fixtures ORDER BY id")
    ) == [(1, True), (2, False)]
    assert (
        asyncio.run(
            query_sql(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'player_fixture_stats' AND is_nullable = 'YES' "
                "AND column_name IN ('club_id', 'opponent_id', 'was_home')"
            )
        )
        == []
    )

    command.downgrade(config, "d7a3b9c41e20")
    assert (
        asyncio.run(
            query_sql(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'player_fixture_stats' "
                "AND column_name IN ('club_id', 'opponent_id', 'was_home')"
            )
        )
        == []
    )


SQUAD_PRICE_COLUMNS = (
    "SELECT table_name, column_name, is_nullable FROM information_schema.columns "
    "WHERE (table_name, column_name) IN (('players', 'start_price'), "
    "('imported_squads', 'source_gameweek'), "
    "('imported_squads', 'deadline_gameweek'), "
    "('imported_squad_players', 'purchase_price'), ('plans', 'chip')) "
    "ORDER BY table_name, column_name"
)
SQUAD_SEED = [
    "INSERT INTO clubs (id, name, short_name, fetched_at) "
    "VALUES (1, 'club', 'C', now())",
    "INSERT INTO gameweeks (id, deadline_time, is_current, is_next, finished, "
    "data_checked, fetched_at) VALUES (1, now(), false, false, true, true, now())",
    f"INSERT INTO players (id, club_id, {PLAYER_COLUMNS}) "
    f"VALUES (1, 1, {PLAYER_VALUES})",
    "INSERT INTO users (id, email) VALUES (1, 'a@example.com')",
    "INSERT INTO imported_squads (id, user_id, gameweek_id, captain_id, "
    "vice_captain_id, bank, free_transfers) VALUES (1, 1, 1, 1, 1, 0.5, 1)",
    "INSERT INTO imported_squad_players (squad_id, player_id, slot) "
    "VALUES (1, 1, 'PITCH')",
]


def test_squad_price_columns_are_added_and_stored_squads_removed(
    existing_temporary_database: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DB_NAME", existing_temporary_database)
    config = Config("alembic.ini")
    command.upgrade(config, "e9b4c7a15d33")
    asyncio.run(run_sql(SQUAD_SEED))

    command.upgrade(config, "f2c6a8d91b47")

    assert asyncio.run(query_sql(SQUAD_PRICE_COLUMNS)) == [
        ("imported_squad_players", "purchase_price", "YES"),
        ("imported_squads", "deadline_gameweek", "NO"),
        ("imported_squads", "source_gameweek", "NO"),
        ("plans", "chip", "YES"),
        ("players", "start_price", "YES"),
    ]
    assert asyncio.run(query_sql("SELECT count(*) FROM imported_squads")) == [(0,)]
    assert asyncio.run(query_sql("SELECT count(*) FROM imported_squad_players")) == [
        (0,)
    ]

    command.downgrade(config, "e9b4c7a15d33")
    assert asyncio.run(query_sql(SQUAD_PRICE_COLUMNS)) == []


CODE_COLUMNS = (
    "SELECT table_name, is_nullable, column_default FROM information_schema.columns "
    "WHERE column_name = 'code' AND table_name IN ('clubs', 'players') "
    "ORDER BY table_name"
)
CODE_SEED = [
    "INSERT INTO clubs (id, name, short_name, fetched_at) "
    "VALUES (1, 'club', 'C', now())",
    f"INSERT INTO players (id, club_id, {PLAYER_COLUMNS}) "
    f"VALUES (1, 1, {PLAYER_VALUES})",
]


def test_codes_are_added_not_null_to_existing_rows_and_removed(
    existing_temporary_database: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DB_NAME", existing_temporary_database)
    config = Config("alembic.ini")
    command.upgrade(config, "f2c6a8d91b47")
    asyncio.run(run_sql(CODE_SEED))

    command.upgrade(config, "a1d5e7c03b92")

    assert asyncio.run(query_sql(CODE_COLUMNS)) == [
        ("clubs", "NO", "0"),
        ("players", "NO", "0"),
    ]
    assert asyncio.run(query_sql("SELECT code FROM clubs")) == [(0,)]
    assert asyncio.run(query_sql("SELECT code FROM players")) == [(0,)]

    command.downgrade(config, "f2c6a8d91b47")
    assert asyncio.run(query_sql(CODE_COLUMNS)) == []


def test_models_match_the_migrated_schema(
    existing_temporary_database: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DB_NAME", existing_temporary_database)
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    command.check(config)
