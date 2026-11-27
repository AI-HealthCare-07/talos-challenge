import time

from fastapi import APIRouter
from fastapi.responses import ORJSONResponse

from app.core import config
from app.core.redis import get_redis
from app.models.users import User

health_router = APIRouter(tags=["health"])


@health_router.get("/health")
async def health() -> ORJSONResponse:
    """Docker healthcheck·Nginx·배포 확인용. 하나라도 error면 503 (NFR-OPS-001)"""
    result = {"db": "error", "redis": "error", "worker": "error"}
    try:
        await User._meta.db.execute_query("SELECT 1")
        result["db"] = "ok"
    except Exception:  # noqa: BLE001
        pass
    try:
        redis = get_redis()
        await redis.ping()  # type: ignore[misc]
        result["redis"] = "ok"
        beat = await redis.get(config.WORKER_HEARTBEAT_KEY)
        if beat and time.time() - float(beat) <= config.WORKER_HEARTBEAT_TTL_SECONDS:
            result["worker"] = "ok"
    except Exception:  # noqa: BLE001
        pass
    ok = all(v == "ok" for v in result.values())
    return ORJSONResponse(result, status_code=200 if ok else 503)
