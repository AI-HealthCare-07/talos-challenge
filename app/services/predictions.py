from datetime import UTC, datetime, timedelta

from tortoise.transactions import in_transaction

from app.core.errors import AppError
from app.core.features import RISK_LEVEL_MAX
from app.core.streams import enqueue_prediction
from app.dtos.predictions import (
    DiseaseResult,
    FeedbackRequest,
    GoalItem,
    PredictionResponse,
    ProjectionResponse,
    TopFactor,
    TrendPoint,
    TrendResponse,
)
from app.models.enums import Disease, GoalLevel, PredictionStatus
from app.models.predictions import Prediction, PredictionFeedback, PredictionResult
from app.models.users import User, UserGoal

PERIOD_DAYS = {"7D": 7, "30D": 30, "ALL": None}
DISEASE_ORDER = {Disease.DIABETES: 0, Disease.HYPERTENSION: 1}


class PredictionService:
    async def get_owned(
        self, user: User, prediction_id: int, *, forbidden: str = "본인 예측만 볼 수 있어요."
    ) -> Prediction:
        prediction = await Prediction.get_or_none(id=prediction_id)
        if prediction is None:
            raise AppError(404, "NOT_FOUND", "예측 결과를 찾을 수 없습니다.")
        if prediction.user_id != user.id:  # type: ignore[attr-defined]
            raise AppError(403, "FORBIDDEN", forbidden)
        return prediction

    async def to_response(self, prediction: Prediction) -> PredictionResponse:
        results = await PredictionResult.filter(prediction_id=prediction.id).prefetch_related("model_version")
        results.sort(key=lambda r: DISEASE_ORDER[r.disease])
        return PredictionResponse(
            id=prediction.id,
            survey_id=prediction.survey_id,  # type: ignore[attr-defined]
            status=prediction.status,
            results=[
                DiseaseResult(
                    disease=r.disease,
                    risk=float(r.risk) if r.risk is not None else None,
                    level=r.level,
                    model_version=r.model_version.version,
                    top_factors=[TopFactor(**f) for f in (r.top_factors or [])],
                )
                for r in results
            ],
            lifestyle_type=prediction.lifestyle_type,
            error_detail=prediction.error_message,
            completed_at=prediction.completed_at,
        )

    async def latest(self, user: User) -> Prediction:
        prediction = await Prediction.filter(user_id=user.id).order_by("-created_at", "-id").first()
        if prediction is None:
            raise AppError(404, "NOT_FOUND", "아직 설문 결과가 없어요. 설문을 먼저 진행해 주세요.")
        return prediction

    async def retry(self, user: User, prediction_id: int) -> Prediction:
        """실패한 예측만 같은 설문으로 다시 등록 (REQ-PRED-008)"""
        prediction = await self.get_owned(user, prediction_id, forbidden="본인 예측만 다시 요청할 수 있어요.")
        if prediction.status != PredictionStatus.FAILED:
            raise AppError(409, "PREDICTION_NOT_FAILED", "실패한 예측만 다시 요청할 수 있어요.")
        async with in_transaction():
            await PredictionResult.filter(prediction_id=prediction.id).delete()
            await Prediction.filter(id=prediction.id).update(
                status=PredictionStatus.PENDING, error_message=None, completed_at=None
            )
            await prediction.refresh_from_db()
        prediction.stream_message_id = await enqueue_prediction(prediction.id)
        await prediction.save(update_fields=["stream_message_id", "updated_at"])
        return prediction

    async def goals(self, user: User) -> list[GoalItem]:
        goals = await UserGoal.filter(user_id=user.id).order_by("disease")
        return [
            GoalItem(disease=g.disease, target_level=g.target_level, target_risk_max=RISK_LEVEL_MAX[g.target_level])
            for g in goals
        ]

    async def set_goal(self, user: User, disease: Disease, level: GoalLevel) -> GoalItem:
        goal, _ = await UserGoal.update_or_create(defaults={"target_level": level}, user_id=user.id, disease=disease)
        return GoalItem(disease=goal.disease, target_level=goal.target_level, target_risk_max=RISK_LEVEL_MAX[level])

    async def trend(self, user: User, period: str) -> TrendResponse:
        qs = Prediction.filter(user_id=user.id, status=PredictionStatus.DONE)
        days = PERIOD_DAYS[period]
        if days is not None:
            qs = qs.filter(created_at__gte=datetime.now(UTC) - timedelta(days=days))
        predictions = await qs.order_by("created_at", "id").prefetch_related("results", "survey")
        points = []
        for p in predictions:
            risks = {r.disease: (float(r.risk) if r.risk is not None else None) for r in p.results}
            points.append(
                TrendPoint(
                    prediction_id=p.id,
                    date=p.survey.created_at.astimezone(_kst()).date(),
                    diabetes_risk=risks.get(Disease.DIABETES),
                    hypertension_risk=risks.get(Disease.HYPERTENSION),
                )
            )
        return TrendResponse(period=period, points=points, goals=await self.goals(user))  # type: ignore[arg-type]

    async def projection(self, user: User, prediction_id: int) -> ProjectionResponse:
        prediction = await self.get_owned(user, prediction_id)
        if prediction.status != PredictionStatus.DONE or not prediction.projection:
            raise AppError(409, "PREDICTION_NOT_DONE", "예측이 아직 끝나지 않았어요.")
        return ProjectionResponse(**prediction.projection)

    async def feedback(self, user: User, prediction_id: int, data: FeedbackRequest) -> PredictionFeedback:
        prediction = await self.get_owned(user, prediction_id, forbidden="본인 예측에만 피드백을 남길 수 있어요.")
        if prediction.status != PredictionStatus.DONE:
            raise AppError(409, "PREDICTION_NOT_DONE", "아직 결과가 나오지 않은 예측이에요.")
        if await PredictionFeedback.filter(prediction_id=prediction.id).exists():
            raise AppError(409, "FEEDBACK_EXISTS", "이미 피드백을 남긴 결과예요.")
        return await PredictionFeedback.create(prediction=prediction, user_id=user.id, **data.model_dump())


def _kst():  # type: ignore[no-untyped-def]
    from app.core import config

    return config.TIMEZONE
