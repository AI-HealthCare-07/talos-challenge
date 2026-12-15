"""예측 결과 실시간 수신 (SSE) — REQ-PRED-002·008

① 연결 직후 DB 상태 확인 → 이미 DONE/FAILED면 바로 보내고 끝
② AI 워커가 Redis Pub/Sub으로 보내는 progress/done/failed를 그대로 전달
③ 15초마다 ': ping'. Pub/Sub 메시지를 놓쳐도 3초마다 DB 상태를 다시 확인해 끝을 놓치지 않음
"""

import asyncio
import json
import time
from collections.abc import AsyncIterator

from app.core.redis import get_redis
from app.core.streams import channel
from app.models.enums import PredictionStatus
from app.models.predictions import Prediction
from app.services.predictions import PredictionService

PING_SECONDS = 15
DB_CHECK_SECONDS = 3
MAX_SECONDS = 90  # 워커 감시 작업이 60초에 FAILED로 바꾸므로 그보다 조금 길게


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


async def _final_event(service: PredictionService, prediction: Prediction) -> str | None:
    if prediction.status == PredictionStatus.DONE:
        return sse("done", (await service.to_response(prediction)).model_dump(mode="json"))
    if prediction.status == PredictionStatus.FAILED:
        timeout = (prediction.error_message or "").startswith("TIMEOUT")
        return sse(
            "failed",
            {
                "error_detail": "분석이 평소보다 오래 걸려요. 다시 분석해 주세요."
                if timeout
                else "분석 중 문제가 생겼어요. 다시 분석해 주세요.",
                "code": "PREDICTION_TIMEOUT" if timeout else "PREDICTION_FAILED",
            },
        )
    return None


async def _check(service: PredictionService, prediction_id: int) -> str | None:
    prediction = await Prediction.get(id=prediction_id)
    return await _final_event(service, prediction)


async def _shielded_check(service: PredictionService, prediction_id: int) -> str | None:
    """브라우저가 화면을 떠나 스트림이 취소돼도 DB 조회는 끝까지 마치게 한다.
    조회 도중 취소되면 읽다 만 결과가 남은 연결이 풀로 돌아가 다른 요청이 엉뚱한 결과를 받는다."""
    return await asyncio.shield(_check(service, prediction_id))


async def prediction_events(prediction_id: int) -> AsyncIterator[str]:
    service = PredictionService()
    final = await _shielded_check(service, prediction_id)
    if final:
        yield final
        return

    pubsub = get_redis().pubsub()
    await pubsub.subscribe(channel(prediction_id))
    started = last_ping = last_check = time.monotonic()
    try:
        yield sse("progress", {"step": 0, "total": 3, "message": "분석을 준비하고 있어요"})
        while time.monotonic() - started < MAX_SECONDS:
            msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            now = time.monotonic()
            if msg and msg.get("type") == "message":
                payload = json.loads(msg["data"])
                if payload["event"] == "progress":
                    yield sse("progress", payload["data"])
                else:  # done / failed → DB에서 최종 상태를 읽어 GET 응답과 같은 모양으로 보냄
                    final = await _shielded_check(service, prediction_id)
                    if final:
                        yield final
                        return
            if now - last_check >= DB_CHECK_SECONDS:
                last_check = now
                final = await _shielded_check(service, prediction_id)
                if final:
                    yield final
                    return
            if now - last_ping >= PING_SECONDS:
                last_ping = now
                yield ": ping\n\n"
            await asyncio.sleep(0)
        yield sse(
            "failed", {"error_detail": "분석이 평소보다 오래 걸려요. 다시 분석해 주세요.", "code": "PREDICTION_TIMEOUT"}
        )
    finally:
        await pubsub.unsubscribe(channel(prediction_id))
        await pubsub.aclose()
