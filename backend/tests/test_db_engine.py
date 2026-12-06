from pathlib import Path

import pytest
from sqlalchemy import text

from app.config import Settings
from app.db import create_engine

TEST_CA = Path(__file__).parent / "fixtures" / "test_ca.pem"


async def test_engine_connects_without_a_ca_file() -> None:
    engine = create_engine(Settings())

    async with engine.connect() as connection:
        assert await connection.scalar(text("SELECT 1")) == 1
    await engine.dispose()


async def test_engine_with_a_ca_file_refuses_a_server_without_ssl(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DB_SSL_ROOT_CERT", str(TEST_CA))
    engine = create_engine(Settings())

    with pytest.raises(ConnectionError, match="SSL"):
        await engine.connect().start()
    await engine.dispose()
