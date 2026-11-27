"""예측 작업 1건 처리 (Redis Stream 메시지 → DB 결과 저장 → Pub/Sub 알림)

1) 답변 확인(PROCESSING) → 2) 위험도 계산 → 3) 위험 요인 정리 → DONE
같은 설문이면 같은 결과(모델 결정적, input_hash로 확인 가능)
"""

import time
from datetime import UTC, datetime
from decimal import Decimal

from tortoise.transactions import in_transaction

from ai_worker.core import default_logger as logger
from ai_worker.inference.predictor import predict, projection
from ai_worker.registry import active_versions
from app.core.features import lifestyle_type, model_features
from app.core.streams import publish_event
from app.models.enums import Disease, PredictionStatus, RiskLevel
from app.models.predictions import Prediction, PredictionResult, Survey

STEPS = ["답변을 확인하고 있어요", "위험도를 계산하고 있어요", "위험 요인을 정리하고 있어요"]


async def _progress(prediction_id: int, step: int) -> None:
    await publish_event(prediction_id, "progress", {"step": step, "total": 3, "message": STEPS[step - 1]})


async def process_prediction(prediction_id: int) -> None:
    started = time.perf_counter()
    prediction = await Prediction.get_or_none(id=prediction_id)
    if prediction is None or prediction.status not in (PredictionStatus.PENDING, PredictionStatus.PROCESSING):
        return  # 이미 끝났거나(재전달) 지워진 요청
    try:
        prediction.status = PredictionStatus.PROCESSING
        await prediction.save(update_fields=["status", "updated_at"])
        await _progress(prediction_id, 1)

        survey = await Survey.get(id=prediction.survey_id)  # type: ignore[attr-defined]
        features = model_features(survey)
        active = await active_versions()
        versions = {d: mv.version for d, mv in active.items()}
        await _progress(prediction_id, 2)
        results = predict(features, diabetes_diagnosed=bool(survey.diabetes_diagnosed), versions=versions)

        await _progress(prediction_id, 3)
        proj = projection(features, float(survey.height_cm), versions=versions)
        async with in_transaction():
            fresh = await Prediction.select_for_update().get(id=prediction_id)
            if fresh.status != PredictionStatus.PROCESSING:  # 그 사이 타임아웃 처리된 경우 결과를 덮어쓰지 않음
                return
            await PredictionResult.filter(prediction_id=prediction_id).delete()
            for r in results:
                await PredictionResult.create(
                    prediction_id=prediction_id,
                    disease=Disease(r.disease),
                    model_version=active[r.disease],
                    risk=Decimal(str(r.risk)) if r.risk is not None else None,
                    level=RiskLevel(r.level),
                    top_factors=[{**f, "contribution_pct": float(f["contribution_pct"])} for f in r.top_factors],
                )
            fresh.status = PredictionStatus.DONE
            fresh.lifestyle_type = lifestyle_type(features)
            fresh.projection = proj
            fresh.processing_ms = int((time.perf_counter() - started) * 1000)
            fresh.completed_at = datetime.now(UTC)
            await fresh.save()
        await publish_event(prediction_id, "done", {"prediction_id": prediction_id})
        logger.info("prediction %s done in %sms", prediction_id, fresh.processing_ms)
    except Exception as exc:  # noqa: BLE001
        logger.exception("prediction %s failed", prediction_id)
        await Prediction.filter(id=prediction_id).update(
            status=PredictionStatus.FAILED, error_message=f"ERROR: {type(exc).__name__}"[:255]
        )
        await publish_event(prediction_id, "failed", {"prediction_id": prediction_id})


async def fail_timed_out(timeout_seconds: int = 60) -> list[int]:
    """60초 안에 끝나지 않은 예측을 FAILED(TIMEOUT)로 바꾼다 (REQ-PRED-008)"""
    from datetime import timedelta

    limit = datetime.now(UTC) - timedelta(seconds=timeout_seconds)
    stale = await Prediction.filter(
        status__in=[PredictionStatus.PENDING, PredictionStatus.PROCESSING], updated_at__lt=limit
    ).values_list("id", flat=True)
    ids = [int(x) for x in stale]  # type: ignore[call-overload]
    if ids:
        await Prediction.filter(id__in=ids, status__in=[PredictionStatus.PENDING, PredictionStatus.PROCESSING]).update(
            status=PredictionStatus.FAILED, error_message="TIMEOUT: 60초 안에 분석이 끝나지 않았어요."
        )
        for pid in ids:
            await publish_event(int(pid), "failed", {"prediction_id": pid})
    return ids
