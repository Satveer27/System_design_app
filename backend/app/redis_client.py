from redis.asyncio import Redis

from app.config import RedisSettings

settings = RedisSettings()
redis_client = Redis(
    host=settings.redis_host,
    port=settings.redis_port,
    db=settings.redis_db,
    decode_responses=True,
)
