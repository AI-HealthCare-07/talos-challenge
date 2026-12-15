"""AI 워커: Redis Stream 소비자 (권장 아키텍처 Producer → Stream → Consumer)

- 소비자 그룹 ai-workers 로 ruka:predictions(예측)·ruka:training(재학습)·ruka:recommendations(추천) 메시지를 처리
- 10초마다 heartbeat 기록 → /api/v1/health 의 worker 상태
- 10초마다 60초 넘은 예측을 FAILED(TIMEOUT) 처리
- 처리하다 죽은 메시지는 XAUTOCLAIM으로 다시 가져옴
"""

import asyncio
import os
import socket
import time

from redis.exceptions import ResponseError
from tortoise import Tortoise

from ai_worker.core import default_logger as logger
from ai_worker.registry import sync_model_versions
from ai_worker.tasks.predict import fail_timed_out, process_prediction
from ai_worker.tasks.recommend import process_recommendation
from ai_worker.tasks.retrain import process_training
from app.core import config
from app.core.db.databases import TORTOISE_ORM
from app.core.redis import get_redis
from app.core.seed import seed_master_data
from app.core.streams import CONSUMER_GROUP

CONSUMER = f"{socket.gethostname()}-{os.getpid()}"


STREAMS = [config.PREDICTION_STREAM, config.TRAINING_STREAM, config.RECOMMENDATION_STREAM]


async def ensure_group() -> None:
    for stream in STREAMS:
        try:
            await get_redis().xgroup_create(stream, CONSUMER_GROUP, id="0", mkstream=True)
        except ResponseError as e:
            if "BUSYGROUP" not in str(e):
                raise


async def heartbeat_loop() -> None:
    while True:
        await get_redis().set(config.WORKER_HEARTBEAT_KEY, str(time.time()), ex=config.WORKER_HEARTBEAT_TTL_SECONDS * 2)
        await asyncio.sleep(10)


async def watchdog_loop() -> None:
    while True:
        try:
            ids = await fail_timed_out(60)
            if ids:
                logger.warning("timed out predictions: %s", ids)
        except Exception:  # noqa: BLE001
            logger.exception("watchdog error")
        await asyncio.sleep(10)


async def process(stream: str, fields: dict) -> None:  # type: ignore[type-arg]
    if stream == config.TRAINING_STREAM:
        await process_training(int(fields["model_version_id"]))
    elif stream == config.RECOMMENDATION_STREAM:
        await process_recommendation(int(fields["user_id"]), fields["rec_date"])
    else:
        await process_prediction(int(fields["prediction_id"]))


async def handle(messages: list) -> None:  # type: ignore[type-arg]
    redis = get_redis()
    for stream, entries in messages:
        for msg_id, fields in entries:
            try:
                await process(stream, fields)
            except Exception:  # noqa: BLE001
                logger.exception("message %s on %s failed", msg_id, stream)
            await redis.xack(stream, CONSUMER_GROUP, msg_id)


async def consume_loop() -> None:
    """예측·재학습·추천 3개 스트림을 모두 소비한다 (예측만 읽던 버그 수정)"""
    redis = get_redis()
    while True:
        for stream in STREAMS:
            claimed = await redis.xautoclaim(stream, CONSUMER_GROUP, CONSUMER, min_idle_time=30_000, count=10)
            if claimed and claimed[1]:
                await handle([(stream, claimed[1])])
        messages = await redis.xreadgroup(CONSUMER_GROUP, CONSUMER, dict.fromkeys(STREAMS, ">"), count=10, block=5000)
        if messages:
            await handle(messages)


async def main() -> None:
    await Tortoise.init(config=TORTOISE_ORM)
    await seed_master_data()
    active = await sync_model_versions()
    logger.info("active models: %s", {d: m.version for d, m in active.items()})
    await ensure_group()
    logger.info("AI worker %s started", CONSUMER)
    try:
        await asyncio.gather(heartbeat_loop(), watchdog_loop(), consume_loop())
    finally:
        await Tortoise.close_connections()


if __name__ == "__main__":
    asyncio.run(main())
