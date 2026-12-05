from dataclasses import dataclass

from pydantic import BaseModel, Field, ValidationError
from redis.asyncio import Redis

from app.auth.tokens import new_token

SESSION_LIFETIME_SECONDS = 30 * 24 * 60 * 60


class SessionData(BaseModel):
    user_id: int
    csrf_token: str = Field(default_factory=new_token)


@dataclass
class Session:
    id: str
    data: SessionData


def session_key(session_id: str) -> str:
    return f"session:{session_id}"


def user_sessions_key(user_id: int) -> str:
    return f"user-sessions:{user_id}"


class SessionStore:
    """Signed-in sessions held in Redis under an opaque random ID."""

    def __init__(self, redis: Redis) -> None:
        self.redis = redis

    async def create(self, data: SessionData) -> Session:
        session = Session(id=new_token(), data=data)
        await self.redis.set(
            session_key(session.id),
            data.model_dump_json(),
            ex=SESSION_LIFETIME_SECONDS,
        )
        sessions_key = user_sessions_key(data.user_id)
        await self.redis.sadd(sessions_key, session.id)
        await self.redis.expire(sessions_key, SESSION_LIFETIME_SECONDS)
        return session

    async def load(self, session_id: str) -> Session | None:
        stored = await self.redis.get(session_key(session_id))
        if stored is None:
            return None
        try:
            data = SessionData.model_validate_json(stored)
        except ValidationError:
            return None
        return Session(id=session_id, data=data)

    async def delete(self, session: Session) -> None:
        await self.redis.delete(session_key(session.id))
        await self.redis.srem(user_sessions_key(session.data.user_id), session.id)

    async def delete_all_for_user(self, user_id: int) -> None:
        """Deletes every session created for this user that has not been deleted."""
        sessions_key = user_sessions_key(user_id)
        session_ids = await self.redis.smembers(sessions_key)
        keys = [session_key(str(session_id)) for session_id in session_ids]
        await self.redis.delete(sessions_key, *keys)
