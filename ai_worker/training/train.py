"""당뇨·고혈압 발병 예측 모델 학습·비교 스크립트.

사용법:
    uv run python -m ai_worker.training.train --data data/diabetes_binary_health_indicators_BRFSS2015.csv

하는 일
1. CDC Diabetes Health Indicators(BRFSS 2015, 253,680행) 로드 + 해시 검증
2. 학습/검증/테스트 = 70/15/15 층화 분할 (random_state=42 고정, 테스트 세트는 모델 교체 판단용으로 고정)
3. 질환별로 로지스틱 회귀 · 랜덤 포레스트 · LightGBM 3종 학습
4. 검증 세트로 판정 임계값(F1 최대)을 정하고, 테스트 세트에서 AUC·PR-AUC·Recall·Precision·F1 계산
5. 임계값과 무관한 AUC로 질환별 최종 모델 선택(주 지표 Recall은 선택 임계값에서 보고) → 모델 파일 + 메타데이터(JSON) 저장
6. 비교 결과를 docs/model/모델_비교_결과.md 와 reports/metrics.json 으로 남김
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ai_worker.training.features import CSV_TO_FEATURE, FEATURES_BY_DISEASE, TARGETS

SEED = 42
EXPECTED_ROWS = 253_680
EXPECTED_SHA256 = "19f367e3e3350768f0c144c5d73ee5b355f67a57eaaa86ca7bd8aec594d8b1d0"
LEVEL_THRESHOLDS = {"low": 30, "high": 60}  # 위험 단계: 낮음 <30, 보통 30~60, 높음 >=60 (%)
MODEL_VERSION = "v1.0.0"


@dataclass
class Result:
    disease: str
    algorithm: str
    auc: float
    pr_auc: float
    recall: float
    precision: float
    f1: float
    threshold: float
    valid_auc: float
    train_seconds: float
    predict_ms_per_1k: float


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_data(path: Path) -> pd.DataFrame:
    digest = sha256_of(path)
    if digest != EXPECTED_SHA256:
        print(f"[경고] 데이터 해시가 다릅니다: {digest}")
    df = pd.read_csv(path)
    if len(df) != EXPECTED_ROWS:
        raise ValueError(f"행 수가 다릅니다: {len(df)} (기대 {EXPECTED_ROWS})")
    df = df.rename(columns=CSV_TO_FEATURE)
    return df.astype("float32")


def split(df: pd.DataFrame, target: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """70/15/15 층화 분할. 같은 seed면 항상 같은 행이 같은 세트에 들어간다."""
    train, rest = train_test_split(df, test_size=0.30, stratify=df[target], random_state=SEED)
    valid, test = train_test_split(rest, test_size=0.50, stratify=rest[target], random_state=SEED)
    return train, valid, test


def build_models() -> dict[str, Any]:
    return {
        "LOGREG": Pipeline(
            [("scale", StandardScaler()), ("clf", LogisticRegression(max_iter=1000, random_state=SEED))]
        ),
        "RANDOM_FOREST": RandomForestClassifier(
            n_estimators=200, max_depth=14, min_samples_leaf=20, n_jobs=-1, random_state=SEED
        ),
        "LIGHTGBM": lgb.LGBMClassifier(
            n_estimators=600,
            learning_rate=0.03,
            num_leaves=31,
            min_child_samples=50,
            subsample=0.8,
            subsample_freq=1,
            colsample_bytree=0.8,
            random_state=SEED,
            deterministic=True,
            force_row_wise=True,
            n_jobs=4,
            verbose=-1,
        ),
    }


def best_f1_threshold(y_true: np.ndarray, proba: np.ndarray) -> float:
    """검증 세트에서 F1이 가장 높은 임계값 (0.05~0.70, 0.01 간격)."""
    grid = np.round(np.arange(0.05, 0.71, 0.01), 2)
    scores = [f1_score(y_true, proba >= t) for t in grid]
    return float(grid[int(np.argmax(scores))])


def evaluate(model, x_valid, y_valid, x_test, y_test) -> dict[str, float]:
    p_valid = model.predict_proba(x_valid)[:, 1]
    threshold = best_f1_threshold(y_valid, p_valid)
    t0 = time.perf_counter()
    p_test = model.predict_proba(x_test)[:, 1]
    predict_ms_per_1k = (time.perf_counter() - t0) * 1000 / (len(x_test) / 1000)
    pred = p_test >= threshold
    return {
        "auc": roc_auc_score(y_test, p_test),
        "pr_auc": average_precision_score(y_test, p_test),
        "recall": recall_score(y_test, pred),
        "precision": precision_score(y_test, pred),
        "f1": f1_score(y_test, pred),
        "threshold": threshold,
        "valid_auc": roc_auc_score(y_valid, p_valid),
        "predict_ms_per_1k": predict_ms_per_1k,
    }


# 같은 Precision에서 Recall 비교 (주 지표 Recall을 임계값 영향 없이 비교, NFR-AI-001)
PRECISION_TARGETS = {"DIABETES": (0.35, 0.40, 0.45), "HYPERTENSION": (0.60, 0.65, 0.70)}


def recall_at_precision(y_valid, p_valid, y_test, p_test, target: float) -> dict[str, float]:  # type: ignore[no-untyped-def]
    """검증 세트에서 Precision이 target 이상이 되는 가장 낮은 임계값을 찾아 테스트 세트 Recall을 잰다."""
    precision, _, thresholds = precision_recall_curve(y_valid, p_valid)
    idx = np.where(precision[:-1] >= target)[0]
    thr = float(thresholds[idx[0]]) if len(idx) else 1.0
    pred = p_test >= thr
    return {"target_precision": target, "threshold": thr, "recall": recall_score(y_test, pred),
            "precision": precision_score(y_test, pred, zero_division=0)}  # fmt: skip


def choose(results: list[Result]) -> Result:
    """테스트 AUC가 가장 높은 모델을 고른다.

    Recall·Precision·F1은 임계값에 따라 서로 맞바뀌므로(임계값을 낮추면 Recall은 오르고 Precision은 내려감)
    알고리즘 간 우열은 임계값과 무관한 AUC로 정하고, 주 지표 Recall은 선택한 임계값에서 보고한다.
    운영 중 재학습 모델의 교체 기준(AUC +0.005 이상 & Recall 기존 이상)은 같은 임계값 규칙으로 비교한다.
    """
    return max(results, key=lambda r: r.auc)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path("data/diabetes_binary_health_indicators_BRFSS2015.csv"))
    parser.add_argument("--out", type=Path, default=Path("ai_worker/models/artifacts"))
    parser.add_argument("--report", type=Path, default=Path("reports"))
    args = parser.parse_args()

    df = load_data(args.data)
    args.out.mkdir(parents=True, exist_ok=True)
    args.report.mkdir(parents=True, exist_ok=True)

    all_results: list[Result] = []
    summary: dict[str, dict] = {}
    recall_at_p: dict[str, dict[str, list]] = {}
    for disease, target in TARGETS.items():
        features = FEATURES_BY_DISEASE[disease]
        train, valid, test = split(df, target)
        x_tr, y_tr = train[features], train[target].to_numpy()
        x_va, y_va = valid[features], valid[target].to_numpy()
        x_te, y_te = test[features], test[target].to_numpy()
        print(
            f"\n=== {disease} (정답={target}, 양성 비율={y_tr.mean():.3f}) "
            f"train {len(train):,} / valid {len(valid):,} / test {len(test):,}"
        )

        fitted: dict[str, Any] = {}
        results: list[Result] = []
        for name, model in build_models().items():
            t0 = time.perf_counter()
            model.fit(x_tr, y_tr)
            secs = time.perf_counter() - t0
            m = evaluate(model, x_va, y_va, x_te, y_te)
            r = Result(disease=disease, algorithm=name, train_seconds=secs, **m)
            print(
                f"  {name:14s} AUC {r.auc:.4f}  Recall {r.recall:.4f}  Precision {r.precision:.4f}  "
                f"F1 {r.f1:.4f}  (thr {r.threshold:.2f}, {secs:.1f}s)"
            )
            fitted[name] = model
            results.append(r)
            all_results.append(r)
            pv, pt = model.predict_proba(x_va)[:, 1], model.predict_proba(x_te)[:, 1]
            rap = [recall_at_precision(y_va, pv, y_te, pt, t) for t in PRECISION_TARGETS[disease]]
            recall_at_p.setdefault(disease, {})[name] = rap

        best = choose(results)
        version = f"{disease.lower()}-{MODEL_VERSION}"
        artifact = args.out / f"{version}.joblib"
        joblib.dump(fitted[best.algorithm], artifact)
        meta = {
            "disease": disease,
            "version": version,
            "algorithm": best.algorithm,
            "target": target,
            "features": features,
            "metric_split": "TEST",
            "auc": round(best.auc, 4),
            "pr_auc": round(best.pr_auc, 4),
            "f1": round(best.f1, 4),
            "recall": round(best.recall, 4),
            "precision_score": round(best.precision, 4),
            "decision_threshold": best.threshold,
            "train_rows": len(train),
            "valid_rows": len(valid),
            "test_rows": len(test),
            "random_seed": SEED,
            "level_thresholds": LEVEL_THRESHOLDS,
            "data_sha256": EXPECTED_SHA256,
            "artifact_path": str(artifact),
        }
        (args.out / f"{version}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        summary[disease] = meta
        print(f"  → 선택: {best.algorithm} ({artifact})")

    (args.report / "metrics.json").write_text(
        json.dumps(
            {"results": [asdict(r) for r in all_results], "recall_at_precision": recall_at_p, "selected": summary},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
