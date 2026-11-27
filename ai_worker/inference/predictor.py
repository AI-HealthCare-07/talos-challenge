"""설문 1건 → 질환별 위험도(0~100%) · 위험 단계 · 바꿀 수 있는 위험 요인 TOP3.

AI 워커(Redis Stream 소비자)가 이 모듈을 불러 예측한다.
- 모델 파일과 메타데이터(JSON)는 ai_worker/models/artifacts/ 에서 한 번만 읽어 메모리에 둔다.
- LightGBM의 SHAP 기여도(pred_contrib)로 요인별 영향을 계산하고, 위험을 높이는 방향(+)인
  '바꿀 수 있는 요인'만 골라 비중(합 100%)으로 바꾼다.
- 같은 입력이면 항상 같은 결과가 나온다(모델이 결정적, 반올림 규칙 고정).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from ai_worker.training.features import ALL_FEATURES, MODIFIABLE_FEATURES, OPTIONAL_DEFAULTS, UNHEALTHY_STATE

ARTIFACT_DIR = Path(__file__).resolve().parents[1] / "models" / "artifacts"  # 재학습 모델도 같은 곳에 저장
DISEASES = ("DIABETES", "HYPERTENSION")


@dataclass(frozen=True)
class DiseaseResult:
    disease: str
    model_version: str
    risk: float | None  # 0~100, DIAGNOSED면 None
    level: str  # LOW / MEDIUM / HIGH / DIAGNOSED
    top_factors: list[dict]


def fill_optional(features: dict[str, float]) -> dict[str, float]:
    """선택 문항이 비어 있으면(None·누락) 학습 데이터 중앙값으로 채운다."""
    filled = dict(features)
    for k, v in OPTIONAL_DEFAULTS.items():
        if filled.get(k) is None:
            filled[k] = v
    return filled


def input_hash(features: dict[str, float]) -> str:
    """모델 입력 21개 특성을 키 정렬 JSON(BMI 소수 1자리)으로 직렬화한 SHA-256 (ERD surveys.input_hash 규칙)."""
    features = fill_optional(features)
    normalized = {k: (round(float(features[k]), 1) if k == "bmi" else int(features[k])) for k in ALL_FEATURES}
    raw = json.dumps(normalized, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


@cache
def load(disease: str, version: str | None = None) -> tuple[Any, dict]:
    version = version or f"{disease.lower()}-v1.0.0"
    meta = json.loads((ARTIFACT_DIR / f"{version}.json").read_text(encoding="utf-8"))
    model = joblib.load(ARTIFACT_DIR / f"{version}.joblib")
    return model, meta


def risk_level(risk: float, thresholds: dict[str, int]) -> str:
    if risk < thresholds["low"]:
        return "LOW"
    if risk < thresholds["high"]:
        return "MEDIUM"
    return "HIGH"


def top_factors(model, row: pd.DataFrame, features: list[str], k: int = 3) -> list[dict]:
    shap = model.booster_.predict(row, pred_contrib=True)[0][: len(features)]  # 마지막 값은 기대값(bias)
    values = row.iloc[0]
    candidates = [
        (f, float(v))
        for f, v in zip(features, shap, strict=True)
        if f in MODIFIABLE_FEATURES and v > 0 and UNHEALTHY_STATE[f](float(values[f]))
    ]
    candidates.sort(key=lambda x: (-x[1], x[0]))
    chosen = candidates[:k]
    total = sum(v for _, v in chosen)
    if total <= 0:
        return []
    pcts = [int(round(v / total * 100)) for _, v in chosen]
    kept = [(fv, p) for fv, p in zip(chosen, pcts, strict=True) if p > 0]  # 반올림해서 0%가 된 요인은 빼기
    chosen, pcts = [fv for fv, _ in kept], [p for _, p in kept]
    pcts[0] += 100 - sum(pcts)  # 반올림 오차는 1위 요인에 더해 합을 정확히 100으로 맞춤

    def label(f: str) -> str:
        return f"BMI {float(values['bmi']):.1f}" if f == "bmi" else MODIFIABLE_FEATURES[f]

    return [{"feature": f, "label": label(f), "contribution_pct": p} for (f, _), p in zip(chosen, pcts, strict=True)]


def predict(
    features: dict[str, float], diabetes_diagnosed: bool = False, versions: dict[str, str] | None = None
) -> list[DiseaseResult]:
    """features: 설문 21개 특성(snake_case). sex는 MALE=1, FEMALE=0으로 변환해서 넘긴다.
    versions: 질환별로 쓸 모델 버전(예: {"DIABETES": "diabetes-v1.0.0"}). 없으면 v1.0.0
    """
    features = fill_optional(features)
    results: list[DiseaseResult] = []
    for disease in DISEASES:
        model, meta = load(disease, (versions or {}).get(disease))
        cols = meta["features"]
        diagnosed = (disease == "HYPERTENSION" and int(features["high_bp"]) == 1) or (
            disease == "DIABETES" and diabetes_diagnosed
        )
        if diagnosed:
            results.append(DiseaseResult(disease, meta["version"], None, "DIAGNOSED", []))
            continue
        row = pd.DataFrame([[float(features[c]) for c in cols]], columns=cols, dtype="float32")
        proba = float(model.predict_proba(row)[0, 1])
        risk = float(np.round(proba * 100, 2))
        results.append(
            DiseaseResult(
                disease=disease,
                model_version=meta["version"],
                risk=risk,
                level=risk_level(risk, meta["level_thresholds"]),
                top_factors=top_factors(model, row, cols),
            )
        )
    return results


def projection(features: dict[str, float], height_cm: float, versions: dict[str, str] | None = None) -> dict:
    """추천 챌린지를 지켰을 때의 12주 뒤 예상 위험도 (REQ-PRED-007)

    가정: 운동 안 함 → 운동 '예', 과일·채소 안 먹음 → '예', BMI 25 이상 → BMI 2 감소(12주 동안 주 0.5kg 안팎)
    """
    features = fill_optional(features)
    future = dict(features)
    assumptions: list[str] = []
    if features["phys_activity"] == 0:
        future["phys_activity"] = 1
        assumptions.append("최근 30일 운동 '예'")
    if features["fruits"] == 0:
        future["fruits"] = 1
        assumptions.append("과일 '예'")
    if features["veggies"] == 0:
        future["veggies"] = 1
        assumptions.append("채소 '예'")
    if features["bmi"] >= 25:
        future["bmi"] = round(features["bmi"] - 2, 1)
        kg = round(2 * (height_cm / 100) ** 2)
        assumptions.append(f"BMI 2 감소(12주 약 {kg}kg)")
    now = {r.disease: r for r in predict(features, versions=versions)}
    later = {r.disease: r for r in predict(future, versions=versions)}
    results = [
        {"disease": d, "now": now[d].risk, "expected": later[d].risk}
        for d in DISEASES
        if now[d].risk is not None and later[d].risk is not None
    ]
    return {"weeks": 12, "assumptions": assumptions, "results": results}
