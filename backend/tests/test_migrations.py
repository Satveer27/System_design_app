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
