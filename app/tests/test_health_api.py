import time

from tortoise.contrib.test import TestCase

from app.core import config
from app.core.redis import get_redis
from app.tests.helpers import client


class TestHealthAPI(TestCase):
    async def test_worker_down_returns_503(self) -> None:
        await get_redis().delete(config.WORKER_HEARTBEAT_KEY)
        async with client() as c:
            resp = await c.get("/api/v1/health")
        assert resp.status_code == 503
        assert resp.json() == {"db": "ok", "redis": "ok", "worker": "error"}

    async def test_all_ok(self) -> None:
        await get_redis().set(config.WORKER_HEARTBEAT_KEY, str(time.time()))
        async with client() as c:
            resp = await c.get("/api/v1/health")
        assert resp.status_code == 200 and resp.json() == {"db": "ok", "redis": "ok", "worker": "ok"}
