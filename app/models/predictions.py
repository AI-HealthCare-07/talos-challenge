from typing import Any

from tortoise import fields

from app.models.base import TimestampModel
from app.models.enums import Concern, Disease, Gender, ModelStatus, PredictionStatus, RiskLevel, Similarity, SurveyType


class Survey(TimestampModel):
    """REQ-SRVY-001~006. CDC 21개 특성과 1:1 매핑(설문 시점 스냅샷)"""

    id = fields.BigIntField(primary_key=True)
    user: fields.ForeignKeyRelation = fields.ForeignKeyField(
        "models.User", related_name="surveys", on_delete=fields.CASCADE
    )
    survey_type = fields.CharEnumField(SurveyType, max_length=7)
    concern = fields.CharEnumField(Concern, max_length=12, null=True)
    height_cm = fields.DecimalField(max_digits=5, decimal_places=1)
    weight_kg = fields.DecimalField(max_digits=5, decimal_places=1)
    bmi = fields.DecimalField(max_digits=4, decimal_places=1)
    high_bp = fields.BooleanField()
    high_chol = fields.BooleanField()
    chol_check = fields.BooleanField()
    smoker = fields.BooleanField()
    stroke = fields.BooleanField()
    heart_disease = fields.BooleanField()
    phys_activity = fields.BooleanField()
    fruits = fields.BooleanField()
    veggies = fields.BooleanField()
    hvy_alcohol = fields.BooleanField()
    any_healthcare = fields.BooleanField(null=True)
    no_doc_cost = fields.BooleanField(null=True)
    gen_hlth = fields.SmallIntField()
    ment_hlth = fields.SmallIntField()
    phys_hlth = fields.SmallIntField()
    diff_walk = fields.BooleanField()
    sex = fields.CharEnumField(Gender, max_length=6)
    age_group = fields.SmallIntField()
    education = fields.SmallIntField(null=True)
    income = fields.SmallIntField(null=True)
    bp_managed = fields.BooleanField(null=True)
    diabetes_diagnosed = fields.BooleanField(default=False)
    input_hash = fields.CharField(max_length=64, db_index=True)

    prediction: fields.BackwardOneToOneRelation["Prediction"]

    class Meta:
        table = "surveys"
        indexes = (("user_id", "created_at"),)


class ModelVersion(TimestampModel):
    """REQ-FDBK-003·004, NFR-AI-001·002. 새 모델이 baseline보다 좋을 때만 ACTIVE"""

    id = fields.BigIntField(primary_key=True)
    disease = fields.CharEnumField(Disease, max_length=12)
    version = fields.CharField(max_length=20)
    algorithm = fields.CharField(max_length=20)
    status = fields.CharEnumField(ModelStatus, max_length=8)
    active_flag = fields.SmallIntField(null=True)
    metric_split = fields.CharField(max_length=5, default="TEST")
    auc = fields.DecimalField(max_digits=5, decimal_places=4, null=True)
    f1 = fields.DecimalField(max_digits=5, decimal_places=4, null=True)
    recall = fields.DecimalField(max_digits=5, decimal_places=4, null=True)
    precision_score = fields.DecimalField(max_digits=5, decimal_places=4, null=True)
    train_rows = fields.IntField(null=True)
    valid_rows = fields.IntField(null=True)
    test_rows = fields.IntField(null=True)
    random_seed = fields.IntField(default=42)
    hyperparams: Any = fields.JSONField(null=True)
    level_thresholds: Any = fields.JSONField(null=True)
    baseline_model: fields.ForeignKeyNullableRelation["ModelVersion"] = fields.ForeignKeyField(
        "models.ModelVersion", related_name=False, null=True, on_delete=fields.SET_NULL
    )
    feedback_cutoff_id = fields.BigIntField(null=True)
    feedback_rows = fields.IntField(default=0, null=True)
    artifact_path = fields.CharField(max_length=255, null=True)
    error_message = fields.TextField(null=True)
    trained_at = fields.DatetimeField(null=True)

    class Meta:
        table = "model_versions"
        unique_together = (("disease", "version"), ("disease", "active_flag"))


class Prediction(TimestampModel):
    """REQ-PRED-001·002·005. FastAPI가 PENDING 생성 → AI 워커가 질환별 결과 저장 후 DONE"""

    id = fields.BigIntField(primary_key=True)
    survey: fields.OneToOneRelation[Survey] = fields.OneToOneField(
        "models.Survey", related_name="prediction", on_delete=fields.CASCADE
    )
    user: fields.ForeignKeyRelation = fields.ForeignKeyField(
        "models.User", related_name="predictions", on_delete=fields.CASCADE
    )
    status = fields.CharEnumField(PredictionStatus, max_length=10)
    stream_message_id = fields.CharField(max_length=40, null=True)
    lifestyle_type = fields.CharField(max_length=30, null=True)
    projection: Any = fields.JSONField(null=True)
    processing_ms = fields.IntField(null=True)
    error_message = fields.CharField(max_length=255, null=True)
    completed_at = fields.DatetimeField(null=True)

    results: fields.ReverseRelation["PredictionResult"]

    class Meta:
        table = "predictions"
        indexes = (("user_id", "created_at"),)


class PredictionResult(TimestampModel):
    """REQ-PRED-003·004. 질환별 결과(질환이 늘어도 행만 추가)"""

    id = fields.BigIntField(primary_key=True)
    prediction: fields.ForeignKeyRelation[Prediction] = fields.ForeignKeyField(
        "models.Prediction", related_name="results", on_delete=fields.CASCADE
    )
    disease = fields.CharEnumField(Disease, max_length=12)
    model_version: fields.ForeignKeyRelation[ModelVersion] = fields.ForeignKeyField(
        "models.ModelVersion", related_name="results", on_delete=fields.RESTRICT
    )
    risk = fields.DecimalField(max_digits=5, decimal_places=2, null=True)
    level = fields.CharEnumField(RiskLevel, max_length=9)
    top_factors: Any = fields.JSONField(null=True)

    class Meta:
        table = "prediction_results"
        unique_together = (("prediction", "disease"),)


class PredictionFeedback(TimestampModel):
    """REQ-FDBK-002·003 피드백 → 저장 → 재학습"""

    id = fields.BigIntField(primary_key=True)
    prediction: fields.OneToOneRelation[Prediction] = fields.OneToOneField(
        "models.Prediction", related_name="feedback", on_delete=fields.CASCADE
    )
    user: fields.ForeignKeyRelation = fields.ForeignKeyField(
        "models.User", related_name="prediction_feedbacks", on_delete=fields.CASCADE
    )
    similarity = fields.CharEnumField(Similarity, max_length=9)
    diagnosed_diabetes = fields.BooleanField(null=True)
    diagnosed_hypertension = fields.BooleanField(null=True)

    class Meta:
        table = "prediction_feedbacks"
