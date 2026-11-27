from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.dtos.base import BaseSerializerModel
from app.models.enums import Disease, ModelStatus


class ModelVersionItem(BaseSerializerModel):
    id: int
    disease: Disease
    version: str
    algorithm: str
    status: ModelStatus
    metric_split: str
    auc: float | None
    f1: float | None
    recall: float | None
    precision_score: float | None
    train_rows: int | None
    valid_rows: int | None
    test_rows: int | None
    random_seed: int
    feedback_rows: int | None
    baseline_model_id: int | None
    trained_at: datetime | None
    error_message: str | None = None


class ModelVersionListResponse(BaseModel):
    items: list[ModelVersionItem]


class RetrainRequest(BaseModel):
    disease: Disease
    algorithm: Literal["LOGREG", "RANDOM_FOREST", "LIGHTGBM"] = "LIGHTGBM"


class RetrainResponse(BaseModel):
    model_version_id: int
    status: Literal["TRAINING"] = "TRAINING"


class ActivateRequest(BaseModel):
    status: Literal["ACTIVE"]


class ActivateResponse(BaseModel):
    id: int
    version: str
    status: ModelStatus
