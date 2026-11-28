import os
import subprocess
import sys

from scripts.create_db import create_database_if_missing


def run_create_db(**overrides: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "scripts.create_db"],
        env=os.environ | overrides,
        capture_output=True,
        text=True,
    )


async def test_existing_database_is_left_alone(
    existing_temporary_database: str,
) -> None:
    assert not await create_database_if_missing(existing_temporary_database)


def test_command_creates_the_database_and_is_safe_to_rerun(
    temporary_database: str,
) -> None:
    first = run_create_db(DB_NAME=temporary_database)
    second = run_create_db(DB_NAME=temporary_database)

    assert first.returncode == 0, first.stderr
    assert first.stdout.strip() == f"Created database {temporary_database}"
    assert second.returncode == 0, second.stderr
    assert second.stdout.strip() == f"Database {temporary_database} already exists"


def test_command_fails_when_the_server_is_unreachable() -> None:
    assert run_create_db(DB_PORT="1").returncode != 0
