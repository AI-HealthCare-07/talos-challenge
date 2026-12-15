"""API 서버 ↔ AI 워커 메시지 통로 (권장 아키텍처: Redis Stream + Pub/Sub)

- 예측 요청: XADD ruka:predictions {prediction_id} → 워커가 소비자 그룹으로 가져감
- 진행·결과 알림: PUBLISH ruka:prediction:{id} {event, data} → SSE로 전달
"""

import json
from typing import Any

from app.core import config
from app.core.redis import get_redis

CONSUMER_GROUP = "ai-workers"


def channel(prediction_id: int) -> str:
    return f"ruka:prediction:{prediction_id}"


async def enqueue_prediction(prediction_id: int) -> str:
    return await get_redis().xadd(config.PREDICTION_STREAM, {"prediction_id": str(prediction_id)})


async def publish_event(prediction_id: int, event: str, data: dict[str, Any]) -> None:
    await get_redis().publish(
        channel(prediction_id), json.dumps({"event": event, "data": data}, ensure_ascii=False, default=str)
    )


async def enqueue(stream: str, **fields: int | str) -> str:
    return await get_redis().xadd(stream, {k: str(v) for k, v in fields.items()})
