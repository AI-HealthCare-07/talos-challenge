from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from tortoise.transactions import in_transaction

from app.core import config
from app.core.errors import AppError
from app.core.features import calc_bmi, input_hash, model_features
from app.core.streams import enqueue_prediction
from app.dtos.surveys import SurveyCreateRequest, SurveyListItem, SurveyListResponse
from app.models.enums import PredictionStatus, SurveyType
from app.models.predictions import Prediction, Survey
from app.models.users import User
from app.repositories.survey_repository import SurveyRepository

# WEEKLY 재설문에서 직전 설문 값을 그대로 쓰는 항목(21개 특성 중 변화가 큰 6개 제외 + 조건부·진단 문항)
CARRY_OVER = [
    "concern", "height_cm", "sex", "age_group", "high_bp", "high_chol", "chol_check", "stroke", "heart_disease",
    "hvy_alcohol", "diff_walk", "diabetes_diagnosed", "ment_hlth", "phys_hlth", "any_healthcare", "no_doc_cost",
    "education", "income", "bp_managed",
]  # fmt: skip
ANSWER_KEYS = [
    "concern", "height_cm", "weight_kg", "sex", "age_group", "high_bp", "high_chol", "chol_check", "smoker",
    "stroke", "heart_disease", "phys_activity", "fruits", "veggies", "hvy_alcohol", "diff_walk",
    "diabetes_diagnosed", "gen_hlth", "ment_hlth", "phys_hlth", "any_healthcare", "no_doc_cost", "education",
    "income", "bp_managed",
]  # fmt: skip


def week_start_kst(now: datetime) -> datetime:
    """이번 주 월요일 00:00(KST)을 UTC로"""
    local = now.astimezone(config.TIMEZONE)
    monday = (local - timedelta(days=local.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    return monday.astimezone(UTC)


def stream_url(prediction_id: int) -> str:
    return f"/api/v1/predictions/{prediction_id}/stream"


class SurveyService:
    def __init__(self) -> None:
        self.repo = SurveyRepository()

    async def submit(self, user: User, data: SurveyCreateRequest) -> tuple[Survey, Prediction]:
        """설문 저장 → predictions(PENDING) → Redis Stream 등록 후 즉시 응답 (REQ-PRED-001)"""
        now = datetime.now(UTC)
        has_initial = await self.repo.has_initial(user.id)
        if data.survey_type == SurveyType.INITIAL:
            if has_initial:
                raise AppError(409, "SURVEY_INITIAL_EXISTS", "이미 첫 설문을 완료했어요. 주간 재설문을 이용해 주세요.")
            fields = data.model_dump(exclude={"survey_type"})
        else:
            if not has_initial:
                raise AppError(409, "SURVEY_INITIAL_REQUIRED", "첫 설문을 먼저 완료해 주세요.")
            if await self.repo.exists_since(user.id, week_start_kst(now)):
                raise AppError(
                    409, "SURVEY_WEEKLY_LIMIT", "이번 주 재설문을 이미 했어요. 다음 월요일부터 다시 할 수 있어요."
                )
            prev = await self.repo.latest(user.id)
            assert prev is not None
            fields = {k: getattr(prev, k) for k in CARRY_OVER}
            if user.height_cm is not None:
                fields["height_cm"] = user.height_cm  # 마이페이지에서 고친 키를 우선
            fields.update(
                data.model_dump(include={"weight_kg", "phys_activity", "fruits", "veggies", "smoker", "gen_hlth"})
            )

        fields["bmi"] = calc_bmi(fields["height_cm"], fields["weight_kg"])
        fields["height_cm"] = Decimal(str(fields["height_cm"]))
        fields["weight_kg"] = Decimal(str(fields["weight_kg"]))
        for key, default in (("any_healthcare", None), ("no_doc_cost", None), ("education", None), ("income", None)):
            fields.setdefault(key, default)

        class _View:  # 해시 계산용 임시 객체
            pass

        view = _View()
        for k, v in fields.items():
            setattr(view, k, v)
        fields["input_hash"] = input_hash(model_features(view))

        async with in_transaction():
            survey = await self.repo.create(user_id=user.id, survey_type=data.survey_type, **fields)
            prediction = await Prediction.create(survey=survey, user_id=user.id, status=PredictionStatus.PENDING)
            if data.survey_type == SurveyType.INITIAL and user.height_cm is None:
                user.height_cm = survey.height_cm
                await user.save(update_fields=["height_cm", "updated_at"])
        prediction.stream_message_id = await enqueue_prediction(prediction.id)
        await prediction.save(update_fields=["stream_message_id", "updated_at"])
        return survey, prediction

    async def list(self, user: User, survey_type: SurveyType | None, page: int, size: int) -> SurveyListResponse:
        total, items = await self.repo.page(user.id, survey_type, page, size)
        latest = await self.repo.latest(user.id)
        next_at = None
        if latest is not None:
            this_week = week_start_kst(datetime.now(UTC))
            next_at = this_week + timedelta(days=7) if latest.created_at >= this_week else datetime.now(UTC)
        return SurveyListResponse(
            total=total,
            items=[
                SurveyListItem(
                    id=s.id,
                    survey_type=s.survey_type,
                    bmi=float(s.bmi),
                    prediction_id=s.prediction.id if s.prediction else None,
                    created_at=s.created_at,
                )
                for s in items
            ],
            next_weekly_available_at=next_at,
        )

    async def get_owned(self, user: User, survey_id: int) -> Survey:
        survey = await self.repo.get(survey_id)
        if survey is None:
            raise AppError(404, "NOT_FOUND", "설문을 찾을 수 없습니다.")
        if survey.user_id != user.id:  # type: ignore[attr-defined]
            raise AppError(403, "FORBIDDEN", "본인 설문만 볼 수 있어요.")
        return survey

    @staticmethod
    def answers(survey: Survey) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k in ANSWER_KEYS:
            v = getattr(survey, k)
            out[k] = float(v) if isinstance(v, Decimal) else (str(v) if hasattr(v, "value") else v)
        return out
