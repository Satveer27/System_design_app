import ssl
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import ROOT_ENV_FILE, Settings

ENV_FILE_CONTENT = """\
API_PORT=8001
DB_HOST=file-host
DB_PORT=5433
DB_NAME=file_name
DB_USER=file_user
DB_PASSWORD=p@ss:word/
"""

SETTING_NAMES = (
    "DB_HOST",
    "DB_PORT",
    "DB_NAME",
    "DB_USER",
    "DB_PASSWORD",
    "DB_SSL_ROOT_CERT",
)
TEST_CA = Path(__file__).parent / "fixtures" / "test_ca.pem"


@pytest.fixture
def env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for name in SETTING_NAMES:
        monkeypatch.delenv(name, raising=False)
    path = tmp_path / ".env"
    path.write_text(ENV_FILE_CONTENT)
    return path


def test_env_file_is_at_the_repository_root() -> None:
    assert Path(__file__).parents[2] / ".env" == ROOT_ENV_FILE


def test_settings_are_read_from_the_env_file(env_file: Path) -> None:
    url = Settings(_env_file=env_file).database_url

    assert url.drivername == "postgresql+asyncpg"
    assert (url.host, url.port, url.database) == ("file-host", 5433, "file_name")
    assert (url.username, url.password) == ("file_user", "p@ss:word/")


def test_environment_overrides_the_env_file(
    env_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DB_NAME", "environment_name")

    assert Settings(_env_file=env_file).db_name == "environment_name"


def test_missing_settings_are_rejected(env_file: Path) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_invalid_port_is_rejected(
    env_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DB_PORT", "not-a-port")

    with pytest.raises(ValidationError):
        Settings(_env_file=env_file)


def test_password_is_hidden_when_settings_are_printed(env_file: Path) -> None:
    assert "p@ss:word/" not in repr(Settings(_env_file=env_file))


def test_connection_is_not_encrypted_without_a_ca_file(env_file: Path) -> None:
    assert Settings(_env_file=env_file).connect_args == {}


def test_empty_ca_file_setting_means_no_ca_file(
    env_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DB_SSL_ROOT_CERT", "")

    assert Settings(_env_file=env_file).connect_args == {}


def test_ca_file_requires_a_verified_server_certificate(
    env_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DB_SSL_ROOT_CERT", str(TEST_CA))

    context = Settings(_env_file=env_file).connect_args["ssl"]

    assert context.verify_mode is ssl.CERT_REQUIRED
    assert context.check_hostname


def test_missing_ca_file_is_rejected(
    env_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DB_SSL_ROOT_CERT", str(TEST_CA.with_name("missing.pem")))

    with pytest.raises(FileNotFoundError):
        _ = Settings(_env_file=env_file).connect_args
