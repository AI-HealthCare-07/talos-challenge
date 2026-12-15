from datetime import datetime
from typing import Any

from app.models.enums import SurveyType
from app.models.predictions import Survey


class SurveyRepository:
    async def has_initial(self, user_id: int) -> bool:
        return await Survey.filter(user_id=user_id, survey_type=SurveyType.INITIAL).exists()

    async def latest(self, user_id: int) -> Survey | None:
        return await Survey.filter(user_id=user_id).order_by("-created_at", "-id").first()

    async def exists_since(self, user_id: int, since: datetime) -> bool:
        return await Survey.filter(user_id=user_id, created_at__gte=since).exists()

    async def create(self, **fields: Any) -> Survey:
        return await Survey.create(**fields)

    async def get(self, survey_id: int) -> Survey | None:
        return await Survey.get_or_none(id=survey_id).prefetch_related("prediction")

    async def page(
        self, user_id: int, survey_type: SurveyType | None, page: int, size: int
    ) -> tuple[int, list[Survey]]:
        qs = Survey.filter(user_id=user_id)
        if survey_type:
            qs = qs.filter(survey_type=survey_type)
        total = await qs.count()
        items = (
            await qs.order_by("-created_at", "-id").offset((page - 1) * size).limit(size).prefetch_related("prediction")
        )
        return total, items
