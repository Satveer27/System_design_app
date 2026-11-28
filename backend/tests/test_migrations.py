import asyncio

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import Settings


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
