from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.dtos.base import BaseSerializerModel
from app.models.enums import Concern, Gender, SurveyType

INITIAL_REQUIRED = [
    "concern", "height_cm", "weight_kg", "sex", "age_group", "high_bp", "high_chol", "chol_check", "smoker",
    "stroke", "heart_disease", "phys_activity", "fruits", "veggies", "hvy_alcohol", "diff_walk",
    "diabetes_diagnosed", "gen_hlth", "ment_hlth", "phys_hlth",
]  # fmt: skip
WEEKLY_FIELDS = ["weight_kg", "phys_activity", "fruits", "veggies", "smoker", "gen_hlth"]

RANGE_MESSAGES = {
    "height_cm": "키는 100~230cm 사이로 입력해 주세요.",
    "weight_kg": "몸무게는 30~250kg 사이로 입력해 주세요.",
    "age_group": "나이대는 1~13 중에서 골라 주세요.",
    "gen_hlth": "건강 상태는 1~5 중에서 골라 주세요.",
    "ment_hlth": "일수는 0~30일 사이로 입력해 주세요.",
    "phys_hlth": "일수는 0~30일 사이로 입력해 주세요.",
    "education": "학력은 1~6 중에서 골라 주세요.",
    "income": "소득 구간은 1~8 중에서 골라 주세요.",
}
RANGES = {
    "height_cm": (100, 230),
    "weight_kg": (30, 250),
    "age_group": (1, 13),
    "gen_hlth": (1, 5),
    "ment_hlth": (0, 30),
    "phys_hlth": (0, 30),
    "education": (1, 6),
    "income": (1, 8),
}


class SurveyFieldError(ValueError):
    def __init__(self, field: str, code: str, message: str) -> None:
        super().__init__(message)
        self.field = field
        self.code = code


class SurveyCreateRequest(BaseModel):
    survey_type: SurveyType
    concern: Concern | None = None
    height_cm: float | None = None
    weight_kg: float | None = None
    sex: Gender | None = None
    age_group: int | None = None
    high_bp: bool | None = None
    high_chol: bool | None = None
    chol_check: bool | None = None
    smoker: bool | None = None
    stroke: bool | None = None
    heart_disease: bool | None = None
    phys_activity: bool | None = None
    fruits: bool | None = None
    veggies: bool | None = None
    hvy_alcohol: bool | None = None
    diff_walk: bool | None = None
    diabetes_diagnosed: bool | None = None
    gen_hlth: int | None = None
    ment_hlth: int | None = None
    phys_hlth: int | None = None
    any_healthcare: bool | None = None
    no_doc_cost: bool | None = None
    education: int | None = None
    income: int | None = None
    bp_managed: bool | None = None

    @model_validator(mode="after")
    def _check(self) -> "SurveyCreateRequest":
        required = INITIAL_REQUIRED if self.survey_type == SurveyType.INITIAL else WEEKLY_FIELDS
        for key in required:
            if getattr(self, key) is None:
                raise SurveyFieldError(key, "REQUIRED_FIELD", f"{key} 필수값 누락")
        for key, (lo, hi) in RANGES.items():
            value = getattr(self, key)
            if value is not None and not lo <= value <= hi:
                raise SurveyFieldError(key, "OUT_OF_RANGE", RANGE_MESSAGES[key])
        if self.bp_managed is not None and not self.high_bp:
            self.bp_managed = None  # 조건부 문항: 고혈압 진단 '예'일 때만 의미가 있음
        return self


class SurveyCreateResponse(BaseModel):
    survey_id: int
    prediction_id: int
    status: Literal["PENDING"] = "PENDING"
    stream_url: str


class QuestionOption(BaseModel):
    value: int | str
    label: str


class Question(BaseModel):
    key: str
    label: str
    input: Literal["SINGLE", "NUMBER", "SCALE"]
    required: bool
    options: list[QuestionOption] | None
    min: int | None
    max: int | None
    why: str
    show_if: dict[str, Any] | None


class QuestionsResponse(BaseModel):
    survey_type: SurveyType
    questions: list[Question]


class SurveyListItem(BaseSerializerModel):
    id: int
    survey_type: SurveyType
    bmi: float
    prediction_id: int | None
    created_at: datetime


class SurveyListResponse(BaseSerializerModel):
    total: int
    items: list[SurveyListItem]
    next_weekly_available_at: datetime | None


class SurveyDetailResponse(BaseSerializerModel):
    id: int
    survey_type: SurveyType
    answers: dict[str, Any]
    bmi: float
    prediction_id: int | None
    created_at: datetime


class SurveyListQuery(BaseModel):
    survey_type: SurveyType | None = None
    page: Annotated[int, Field(ge=1)] = 1
    size: Annotated[int, Field(ge=1, le=50)] = 10
