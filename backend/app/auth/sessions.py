from dataclasses import dataclass

from pydantic import BaseModel, Field
from redis.asyncio import Redis

from app.auth.tokens import new_token

ANONYMOUS_LIFETIME_SECONDS = 2 * 60 * 60
SIGNED_IN_LIFETIME_SECONDS = 30 * 24 * 60 * 60


class PendingSignIn(BaseModel):
    """A Google sign-in that has started and not yet returned."""

    state: str = Field(default_factory=new_token)
    return_to: str


class SessionData(BaseModel):
    user_id: int | None = None
    csrf_token: str = Field(default_factory=new_token)
    pending_sign_in: PendingSignIn | None = None

    @property
    def lifetime_seconds(self) -> int:
        if self.user_id is None:
            return ANONYMOUS_LIFETIME_SECONDS
        return SIGNED_IN_LIFETIME_SECONDS


@dataclass
class Session:
    id: str
    data: SessionData


def session_key(session_id: str) -> str:
    return f"session:{session_id}"


class SessionStore:
    """Sessions held in Redis under an opaque random ID."""

    def __init__(self, redis: Redis) -> None:
        self.redis = redis

    async def create(self, data: SessionData) -> Session:
        session = Session(id=new_token(), data=data)
        await self.redis.set(
            session_key(session.id),
            data.model_dump_json(),
            ex=data.lifetime_seconds,
        )
        return session

    async def load(self, session_id: str) -> Session | None:
        stored = await self.redis.get(session_key(session_id))
        if stored is None:
            return None
        return Session(id=session_id, data=SessionData.model_validate_json(stored))

    async def update(self, session: Session) -> None:
        """Saves new data and restarts the expiry, unless the session has ended."""
        await self.redis.set(
            session_key(session.id),
            session.data.model_dump_json(),
            ex=session.data.lifetime_seconds,
            xx=True,
        )

    async def delete(self, session_id: str) -> None:
        await self.redis.delete(session_key(session_id))
