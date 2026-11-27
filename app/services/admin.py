from tortoise.transactions import in_transaction

from app.core import config
from app.core.errors import AppError
from app.core.streams import enqueue
from app.dtos.admin import ModelVersionItem
from app.models.enums import Disease, ModelStatus
from app.models.predictions import ModelVersion


def item(mv: ModelVersion) -> ModelVersionItem:
    return ModelVersionItem(
        id=mv.id,
        disease=mv.disease,
        version=mv.version,
        algorithm=mv.algorithm,
        status=mv.status,
        metric_split=mv.metric_split,
        auc=float(mv.auc) if mv.auc is not None else None,
        f1=float(mv.f1) if mv.f1 is not None else None,
        recall=float(mv.recall) if mv.recall is not None else None,
        precision_score=float(mv.precision_score) if mv.precision_score is not None else None,
        train_rows=mv.train_rows,
        valid_rows=mv.valid_rows,
        test_rows=mv.test_rows,
        random_seed=mv.random_seed,
        feedback_rows=mv.feedback_rows,
        baseline_model_id=mv.baseline_model_id,  # type: ignore[attr-defined]
        trained_at=mv.trained_at,
        error_message=mv.error_message,
    )


async def activate_version(mv: ModelVersion) -> None:
    """기존 ACTIVE는 RETIRED로, 이 버전은 ACTIVE로 (한 트랜잭션)"""
    async with in_transaction():
        await (
            ModelVersion.filter(disease=mv.disease, status=ModelStatus.ACTIVE)
            .exclude(id=mv.id)
            .update(status=ModelStatus.RETIRED, active_flag=None)
        )
        await ModelVersion.filter(id=mv.id).update(status=ModelStatus.ACTIVE, active_flag=1)
    mv.status, mv.active_flag = ModelStatus.ACTIVE, 1


class AdminService:
    async def list_all(self, disease: Disease | None) -> list[ModelVersionItem]:
        qs = ModelVersion.all()
        if disease:
            qs = qs.filter(disease=disease)
        return [item(m) for m in await qs.order_by("disease", "id")]

    async def request_retrain(self, disease: Disease, algorithm: str) -> ModelVersion:
        """원본 + 피드백(모델 개선 동의자만)으로 재학습 요청 → AI 워커가 비동기 학습 (REQ-FDBK-003)"""
        if await ModelVersion.filter(disease=disease, status=ModelStatus.TRAINING).exists():
            raise AppError(409, "TRAINING_IN_PROGRESS", "이미 재학습이 진행 중입니다.")
        baseline = await ModelVersion.get_or_none(disease=disease, status=ModelStatus.ACTIVE)
        count = await ModelVersion.filter(disease=disease).count()
        mv = await ModelVersion.create(
            disease=disease,
            version=f"{disease.lower()}-v1.{count}.0",
            algorithm=algorithm,
            status=ModelStatus.TRAINING,
            baseline_model=baseline,
        )
        await enqueue(config.TRAINING_STREAM, model_version_id=mv.id)
        return mv

    async def activate(self, model_version_id: int) -> ModelVersion:
        mv = await ModelVersion.get_or_none(id=model_version_id)
        if mv is None:
            raise AppError(404, "NOT_FOUND", "모델 버전을 찾을 수 없습니다.")
        if mv.status in (ModelStatus.TRAINING, ModelStatus.FAILED):
            raise AppError(
                409, "MODEL_NOT_SWITCHABLE", "학습 중(TRAINING)이거나 실패(FAILED)한 버전은 교체할 수 없습니다."
            )
        await activate_version(mv)
        return mv
