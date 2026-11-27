from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.dtos.base import BaseSerializerModel
from app.models.enums import ChallengeCategory, ChallengeSource, DietLight, GoalType, UserChallengeStatus


class ChallengeItem(BaseSerializerModel):
    id: int
    title: str
    category: ChallengeCategory
    description: str | None
    goal_type: GoalType
    target_value: int | None
    unit: str | None
    frequency_per_week: int
    joined: bool = False


class ChallengeListResponse(BaseModel):
    items: list[ChallengeItem]


class RecommendedItem(BaseModel):
    challenge: ChallengeItem
    matched_factor: str | None
    reason: str


class RecommendedResponse(BaseModel):
    prediction_id: int
    items: list[RecommendedItem]


class JoinRequest(BaseModel):
    challenge_id: int
    source: ChallengeSource = ChallengeSource.MANUAL


class JoinResponse(BaseSerializerModel):
    id: int
    challenge: ChallengeItem
    status: UserChallengeStatus
    started_at: datetime


class UserChallengeItem(BaseSerializerModel):
    id: int
    challenge: ChallengeItem
    status: UserChallengeStatus
    current_streak: int
    best_streak: int
    streak_unit: Literal["DAY", "WEEK"]
    started_at: datetime


class UserChallengeListResponse(BaseModel):
    items: list[UserChallengeItem]


class QuitRequest(BaseModel):
    status: Literal["QUIT"]


class QuitResponse(BaseSerializerModel):
    id: int
    status: UserChallengeStatus
    ended_at: datetime


class TodayCard(BaseModel):
    user_challenge_id: int
    title: str
    goal_type: GoalType
    target_value: int | None
    unit: str | None
    value: int | None
    is_achieved: bool
    progress: float
    current_streak: int
    streak_unit: Literal["DAY", "WEEK"]


class TodayResponse(BaseModel):
    date: date
    achievement_rate: float
    all_done: bool
    cards: list[TodayCard]


class CheckinRequest(BaseModel):
    value: Annotated[int | None, Field(None, ge=0)] = None


class NewBadge(BaseModel):
    code: str
    name: str


class CheckinResponse(BaseModel):
    checkin_date: date
    value: int | None
    is_achieved: bool
    current_streak: int
    new_badge: NewBadge | None


class BadgeItem(BaseSerializerModel):
    code: str
    name: str
    streak_days: int
    challenge_title: str
    earned_at: datetime


class BadgeListResponse(BaseModel):
    items: list[BadgeItem]


class DailyLogRequest(BaseModel):
    steps: Annotated[int | None, Field(None, ge=0, le=100_000)] = None
    water_cups: Annotated[int | None, Field(None, ge=0, le=30)] = None
    exercise_min: Annotated[int | None, Field(None, ge=0, le=600, multiple_of=10)] = None
    diet_light: DietLight | None = None


class AutoCheckin(BaseModel):
    user_challenge_id: int
    title: str
    is_achieved: bool
    current_streak: int


class DailyLogResponse(BaseModel):
    log_date: date
    steps: int | None
    water_cups: int | None
    exercise_min: int | None
    diet_light: DietLight | None
    auto_checkins: list[AutoCheckin] = []


class DailyLogItem(BaseModel):
    log_date: date
    steps: int | None
    water_cups: int | None
    exercise_min: int | None
    diet_light: DietLight | None
    editable: bool


class DailyLogListResponse(BaseModel):
    items: list[DailyLogItem]


class LogSeries(BaseModel):
    date: date
    steps: int
    water_cups: int
    exercise_min: int


class ReportLogsResponse(BaseModel):
    period: Literal["WEEK", "30D", "ALL"]
    series: list[LogSeries]
    averages: dict[str, float]
    diet_ratio: dict[str, float]


class ChallengeStat(BaseModel):
    user_challenge_id: int
    title: str
    achieved: int
    required: int
    rate: float
    current_streak: int
    best_streak: int
    streak_unit: Literal["DAY", "WEEK"]


class ReportChallengesResponse(BaseModel):
    overall_rate: float
    items: list[ChallengeStat]
    badges_count: int


class ReportSummaryResponse(BaseModel):
    diabetes_delta: float | None
    hypertension_delta: float | None
    message: str
