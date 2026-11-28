from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def table_exists(session: AsyncSession) -> bool:
    result = await session.execute(text("SELECT to_regclass('rollback_probe')"))
    return result.scalar_one() is not None


# The two tests run in file order: the second checks what the first left behind.
async def test_session_can_write_and_commit(db_session: AsyncSession) -> None:
    await db_session.execute(text("CREATE TABLE rollback_probe (id int)"))
    await db_session.commit()

    assert await table_exists(db_session)


async def test_committed_changes_were_rolled_back(db_session: AsyncSession) -> None:
    assert not await table_exists(db_session)
