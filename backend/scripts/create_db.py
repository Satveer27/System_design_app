"""Creates the database named by DB_NAME if it is missing."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine

from app.config import Settings


@asynccontextmanager
async def server_connection() -> AsyncIterator[AsyncConnection]:
    """Autocommit connection to the server's maintenance database."""
    url = Settings().database_url.set(database="postgres")
    engine = create_async_engine(url, isolation_level="AUTOCOMMIT")
    try:
        async with engine.connect() as connection:
            yield connection
    finally:
        await engine.dispose()


def quote_name(connection: AsyncConnection, name: str) -> str:
    return connection.dialect.identifier_preparer.quote_identifier(name)


async def create_database_if_missing(name: str) -> bool:
    """Returns True if the database was created, False if it already existed."""
    async with server_connection() as connection:
        exists = await connection.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": name}
        )
        if exists:
            return False
        await connection.exec_driver_sql(
            f"CREATE DATABASE {quote_name(connection, name)}"
        )
        return True


async def main() -> None:
    name = Settings().db_name
    if await create_database_if_missing(name):
        print(f"Created database {name}")
    else:
        print(f"Database {name} already exists")


if __name__ == "__main__":
    asyncio.run(main())
