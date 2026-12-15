from datetime import date
from typing import Literal

from pydantic import BaseModel

from app.models.enums import Rating


class RecoItem(BaseModel):
    title: str
    reason: str
    action_type: Literal["WALK", "EXERCISE", "DIET", "WATER", "SLEEP", "ETC"]


class MyRating(BaseModel):
    item_index: int
    rating: Rating


class TodayRecommendationResponse(BaseModel):
    id: int | None
    rec_date: date
    status: Literal["READY", "GENERATING"]
    items: list[RecoItem]
    is_fallback: bool
    my_ratings: list[MyRating]


class RecoFeedbackRequest(BaseModel):
    item_index: int
    rating: Rating


class RecoFeedbackResponse(BaseModel):
    recommendation_id: int
    item_index: int
    rating: Rating
