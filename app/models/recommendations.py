from typing import Any

from tortoise import fields

from app.models.base import TimestampModel
from app.models.enums import Rating


class Recommendation(TimestampModel):
    """REQ-RECO-001~003 (선택 기능: LLM 예방행동 추천). 하루 1회 생성 후 캐시"""

    id = fields.BigIntField(primary_key=True)
    user: fields.ForeignKeyRelation = fields.ForeignKeyField(
        "models.User", related_name="recommendations", on_delete=fields.CASCADE
    )
    rec_date = fields.DateField()
    items: Any = fields.JSONField()
    llm_model = fields.CharField(max_length=40, null=True)
    prompt_version = fields.CharField(max_length=20, null=True)
    is_fallback = fields.BooleanField(default=False)
    input_tokens = fields.IntField(null=True)
    output_tokens = fields.IntField(null=True)
    latency_ms = fields.IntField(null=True)

    class Meta:
        table = "recommendations"
        unique_together = (("user", "rec_date"),)


class RecommendationFeedback(TimestampModel):
    """REQ-FDBK-001"""

    id = fields.BigIntField(primary_key=True)
    recommendation: fields.ForeignKeyRelation[Recommendation] = fields.ForeignKeyField(
        "models.Recommendation", related_name="feedbacks", on_delete=fields.CASCADE
    )
    user: fields.ForeignKeyRelation = fields.ForeignKeyField(
        "models.User", related_name="recommendation_feedbacks", on_delete=fields.CASCADE
    )
    item_index = fields.SmallIntField()
    rating = fields.CharEnumField(Rating, max_length=7)

    class Meta:
        table = "recommendation_feedbacks"
        unique_together = (("recommendation", "item_index", "user"),)
