"""설문 → 모델 입력 21개 특성 변환과 서버 계산 값(BMI, input_hash, 생활습관 유형)

API 서버와 AI 워커가 함께 쓴다(같은 입력 = 같은 해시 = 같은 결과).
"""

import hashlib
import json
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.core.survey_questions import MODEL_FEATURES

# 선택 문항을 비우면 학습 데이터 중앙값으로 채운다 (ai_worker/training/features.py OPTIONAL_DEFAULTS와 같음)
OPTIONAL_DEFAULTS: dict[str, int] = {"any_healthcare": 1, "no_doc_cost": 0, "education": 5, "income": 7}

RISK_LEVEL_MAX = {"LOW": 30.0, "MEDIUM": 60.0}  # 목표 단계 상한 (REQ-PRED-007)


def calc_bmi(height_cm: float | Decimal, weight_kg: float | Decimal) -> Decimal:
    h = Decimal(str(height_cm)) / 100
    return (Decimal(str(weight_kg)) / (h * h)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def model_features(survey: Any) -> dict[str, float]:
    """surveys 행(또는 같은 속성을 가진 객체) → 모델 입력 dict. 불리언은 0/1, sex는 MALE=1."""
    out: dict[str, float] = {}
    for key in MODEL_FEATURES:
        value = getattr(survey, key)
        if key == "sex":
            value = 1 if str(value) in ("MALE", "Gender.MALE") else 0
        elif value is None:
            value = OPTIONAL_DEFAULTS[key]
        elif isinstance(value, bool):
            value = int(value)
        out[key] = float(value)
    return out


def input_hash(features: dict[str, float]) -> str:
    """21개 특성을 키 정렬 JSON(BMI 소수 1자리)으로 직렬화한 SHA-256 (ERD surveys.input_hash)"""
    normalized = {k: (round(float(features[k]), 1) if k == "bmi" else int(features[k])) for k in MODEL_FEATURES}
    raw = json.dumps(normalized, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def lifestyle_type(features: dict[str, float]) -> str:
    """REQ-PRED-005 판정 순서"""
    if features["phys_activity"] == 0:
        return "움직임 부족형"
    if features["bmi"] >= 25:
        return "체중 관리형"
    if features["fruits"] == 0 or features["veggies"] == 0:
        return "식습관 개선형"
    return "균형 유지형"
