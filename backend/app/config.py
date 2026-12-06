import ssl
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

ROOT_ENV_FILE = Path(__file__).parents[2] / ".env"


class Settings(BaseSettings):
    """Values from the environment, falling back to the root .env file."""

    model_config = SettingsConfigDict(env_file=ROOT_ENV_FILE, extra="ignore")

    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: SecretStr
    db_ssl_root_cert: str = ""

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+asyncpg",
            username=self.db_user,
            password=self.db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )

    @property
    def connect_args(self) -> dict[str, ssl.SSLContext]:
        """With a CA file, the server's certificate must be signed by it."""
        if not self.db_ssl_root_cert:
            return {}
        return {"ssl": ssl.create_default_context(cafile=self.db_ssl_root_cert)}


class S3Settings(BaseSettings):
    """The raw response bucket and the keys that can access it."""

    model_config = SettingsConfigDict(env_file=ROOT_ENV_FILE, extra="ignore")

    s3_bucket: str = Field(min_length=1)
    aws_region: str = Field(min_length=1)
    aws_access_key_id: str = Field(min_length=1)
    aws_secret_access_key: SecretStr = Field(min_length=1)


class RedisSettings(BaseSettings):
    """The Redis database that holds sessions and rate limit counters."""

    model_config = SettingsConfigDict(env_file=ROOT_ENV_FILE, extra="ignore")

    redis_host: str
    redis_port: int
    redis_db: int


class AuthSettings(BaseSettings):
    """The site users return to and the API's public URL."""

    model_config = SettingsConfigDict(env_file=ROOT_ENV_FILE, extra="ignore")

    site_url: str = Field(min_length=1)
    api_url: str = Field(min_length=1)


class CorsSettings(BaseSettings):
    """The sites whose pages may call the API with the user's cookies."""

    model_config = SettingsConfigDict(env_file=ROOT_ENV_FILE, extra="ignore")

    cors_origins: list[str] = []

    @field_validator("cors_origins")
    @classmethod
    def no_wildcard(cls, origins: list[str]) -> list[str]:
        if "*" in origins:
            raise ValueError("CORS_ORIGINS cannot be *: list each origin")
        return origins


class EmailSettings(BaseSettings):
    """The Resend account that sends verification and reset links."""

    model_config = SettingsConfigDict(env_file=ROOT_ENV_FILE, extra="ignore")

    resend_api_key: SecretStr = Field(min_length=1)
    email_from: str = Field(min_length=1)


class VisitorSettings(BaseSettings):
    """The key that signs visitor cookies."""

    model_config = SettingsConfigDict(env_file=ROOT_ENV_FILE, extra="ignore")

    session_secret: SecretStr = Field(min_length=32)
