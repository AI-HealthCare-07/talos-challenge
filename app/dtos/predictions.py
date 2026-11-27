from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

from app.dtos.base import BaseSerializerModel
from app.models.enums import Disease, GoalLevel, PredictionStatus, RiskLevel, Similarity

DISCLAIMER = "이 결과는 의학적 진단이 아니며, 정확한 판단은 의료진과 상담하세요."


class TopFactor(BaseModel):
    feature: str
    label: str
    contribution_pct: float


class DiseaseResult(BaseModel):
    disease: Disease
    risk: float | None
    level: RiskLevel
    model_version: str
    top_factors: list[TopFactor]


class PredictionResponse(BaseSerializerModel):
    id: int
    survey_id: int
    status: PredictionStatus
    results: list[DiseaseResult]
    lifestyle_type: str | None
    error_detail: str | None
    disclaimer: str = DISCLAIMER
    completed_at: datetime | None


class RetryResponse(BaseModel):
    prediction_id: int
    status: Literal["PENDING"] = "PENDING"
    stream_url: str


class TrendPoint(BaseModel):
    prediction_id: int
    date: date
    diabetes_risk: float | None
    hypertension_risk: float | None


class GoalItem(BaseModel):
    disease: Disease
    target_level: GoalLevel
    target_risk_max: float


class TrendResponse(BaseModel):
    period: Literal["7D", "30D", "ALL"]
    points: list[TrendPoint]
    goals: list[GoalItem]


class ProjectionResult(BaseModel):
    disease: Disease
    now: float
    expected: float


class ProjectionResponse(BaseModel):
    weeks: int
    assumptions: list[str]
    results: list[ProjectionResult]


class GoalsResponse(BaseModel):
    items: list[GoalItem]


class GoalUpdateRequest(BaseModel):
    target_level: GoalLevel


class FeedbackRequest(BaseModel):
    similarity: Similarity
    diagnosed_diabetes: bool | None = None
    diagnosed_hypertension: bool | None = None


class FeedbackResponse(BaseModel):
    id: int
    detail: str = "고마워요. 모델 개선에 쓰여요."
