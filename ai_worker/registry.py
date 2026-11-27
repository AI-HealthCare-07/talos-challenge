"""모델 버전 등록·조회 (model_versions 테이블)

워커가 시작할 때 ai_worker/models/artifacts/*.json 메타데이터를 읽어 DB에 없는 버전을 등록한다.
질환별 ACTIVE 버전이 하나도 없으면 v1.0.0을 ACTIVE로 만든다.
"""

import json
from datetime import UTC, datetime
from decimal import Decimal

from ai_worker.inference.predictor import ARTIFACT_DIR
from app.models.enums import Disease, ModelStatus
from app.models.predictions import ModelVersion


def _d(v: float | None) -> Decimal | None:
    return Decimal(str(v)) if v is not None else None


async def sync_model_versions() -> dict[str, ModelVersion]:
    for path in sorted(ARTIFACT_DIR.glob("*.json")):
        meta = json.loads(path.read_text(encoding="utf-8"))
        exists = await ModelVersion.filter(disease=meta["disease"], version=meta["version"]).exists()
        if exists:
            continue
        await ModelVersion.create(
            disease=meta["disease"],
            version=meta["version"],
            algorithm=meta["algorithm"],
            status=ModelStatus.READY,
            metric_split=meta.get("metric_split", "TEST"),
            auc=_d(meta.get("auc")),
            f1=_d(meta.get("f1")),
            recall=_d(meta.get("recall")),
            precision_score=_d(meta.get("precision_score")),
            train_rows=meta.get("train_rows"),
            valid_rows=meta.get("valid_rows"),
            test_rows=meta.get("test_rows"),
            random_seed=meta.get("random_seed", 42),
            level_thresholds=meta.get("level_thresholds"),
            artifact_path=path.with_suffix(".joblib").name,
            trained_at=datetime.now(UTC),
        )
    for disease in Disease:
        if not await ModelVersion.filter(disease=disease, status=ModelStatus.ACTIVE).exists():
            first = await ModelVersion.filter(disease=disease, status=ModelStatus.READY).order_by("id").first()
            if first:
                first.status = ModelStatus.ACTIVE
                first.active_flag = 1
                await first.save()
    return await active_versions()


async def active_versions() -> dict[str, ModelVersion]:
    rows = await ModelVersion.filter(status=ModelStatus.ACTIVE)
    return {str(r.disease): r for r in rows}
