"""재학습 작업 (REQ-FDBK-003·004)

원본 학습 세트 + 피드백(모델 개선 활용에 동의한 회원만)으로 새 모델을 학습하고,
고정 test 세트에서 AUC가 기존 ACTIVE보다 0.005 이상 높고 Recall이 기존 이상일 때만 자동 교체한다.
사용자 식별 정보가 담긴 학습 파일은 남기지 않고 모델 파일만 저장한다.
"""

import asyncio
import json
import subprocess
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import joblib
import pandas as pd

from ai_worker.core import default_logger as logger
from ai_worker.training.features import FEATURES_BY_DISEASE, TARGETS
from ai_worker.training.train import LEVEL_THRESHOLDS, SEED, build_models, evaluate, load_data, split
from app.core import config
from app.core.features import model_features
from app.models.enums import Disease, ModelStatus
from app.models.predictions import ModelVersion, PredictionFeedback
from app.services.admin import activate_version

AUC_MARGIN = 0.005


def ensure_data(path: Path) -> Path:
    if not path.exists():  # 컨테이너에 데이터가 없으면 내려받음(해시 확인 포함)
        subprocess.run(["bash", "scripts/download_data.sh"], check=True)
    return path


async def feedback_rows(disease: Disease) -> tuple[pd.DataFrame, int | None]:
    """피드백 → 학습 행. 라벨: 당뇨=검진 당뇨 진단, 고혈압=설문 high_bp 우선, 아니면 검진 진단"""
    target = TARGETS[disease]
    rows, last_id = [], None
    feedbacks = await PredictionFeedback.filter(user__model_training_agreed_at__isnull=False).prefetch_related(
        "prediction__survey"
    )
    for fb in feedbacks:
        survey = fb.prediction.survey
        if disease == Disease.DIABETES:
            label = fb.diagnosed_diabetes
        else:
            label = True if survey.high_bp else fb.diagnosed_hypertension
        if label is None:
            continue
        feats = model_features(survey)
        feats[target] = float(label)
        rows.append(feats)
        last_id = max(last_id or 0, fb.id)
    return pd.DataFrame(rows), last_id


async def process_training(model_version_id: int) -> None:
    mv = await ModelVersion.get_or_none(id=model_version_id).prefetch_related("baseline_model")
    if mv is None or mv.status != ModelStatus.TRAINING:
        return
    try:
        disease = Disease(mv.disease)
        target, features = TARGETS[disease], FEATURES_BY_DISEASE[disease]
        df = load_data(ensure_data(Path(config.DATA_PATH)))
        train, valid, test = split(df, target)  # test는 항상 같은 행(고정 seed) → 버전끼리 공정 비교
        extra, cutoff = await feedback_rows(disease)
        if len(extra):
            train = pd.concat([train, extra[features + [target]].astype("float32")], ignore_index=True)
        model = build_models()[mv.algorithm]
        await asyncio.to_thread(model.fit, train[features], train[target])
        m = evaluate(model, valid[features], valid[target].to_numpy(), test[features], test[target].to_numpy())

        artifact_dir = Path(config.ARTIFACT_DIR)
        joblib.dump(model, artifact_dir / f"{mv.version}.joblib")
        meta = {
            "disease": str(disease), "version": mv.version, "algorithm": mv.algorithm, "target": target,
            "features": features, "metric_split": "TEST", "auc": round(m["auc"], 4), "f1": round(m["f1"], 4),
            "recall": round(m["recall"], 4), "precision_score": round(m["precision"], 4),
            "decision_threshold": m["threshold"], "train_rows": len(train), "valid_rows": len(valid),
            "test_rows": len(test), "random_seed": SEED, "level_thresholds": LEVEL_THRESHOLDS,
            "feedback_rows": len(extra),
        }  # fmt: skip
        (artifact_dir / f"{mv.version}.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        mv.auc, mv.f1 = Decimal(str(meta["auc"])), Decimal(str(meta["f1"]))
        mv.recall, mv.precision_score = Decimal(str(meta["recall"])), Decimal(str(meta["precision_score"]))
        mv.train_rows, mv.valid_rows, mv.test_rows = len(train), len(valid), len(test)
        mv.feedback_rows, mv.feedback_cutoff_id = len(extra), cutoff  # type: ignore[assignment]
        mv.level_thresholds, mv.artifact_path = LEVEL_THRESHOLDS, f"{mv.version}.joblib"
        mv.trained_at, mv.status = datetime.now(UTC), ModelStatus.READY
        await mv.save()

        base = mv.baseline_model
        better = base is None or (
            float(mv.auc) >= float(base.auc or 0) + AUC_MARGIN and float(mv.recall) >= float(base.recall or 0)
        )
        if better:
            await activate_version(mv)
        logger.info("retrain %s done: auc=%s recall=%s → %s", mv.version, mv.auc, mv.recall, mv.status)
    except Exception as exc:  # noqa: BLE001
        logger.exception("retrain %s failed", model_version_id)
        await ModelVersion.filter(id=model_version_id).update(status=ModelStatus.FAILED, error_message=str(exc)[:1000])
