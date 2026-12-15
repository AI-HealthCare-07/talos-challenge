from redis.asyncio import Redis

from app.core import config

_client: Redis | None = None


def get_redis() -> Redis:
    global _client
    if _client is None:
        _client = Redis.from_url(config.REDIS_URL, decode_responses=True)
    return _client
