"""동일 입력 반복 테스트 (평가 3-3 증빙).

1) 같은 설문 입력으로 1,000번 예측 → 위험도·단계·TOP3가 모두 같은지
2) 같은 seed로 LightGBM을 두 번 학습 → 테스트 세트 예측 확률이 완전히 같은지
결과는 reports/repeat_test.json 에 남긴다.

사용법: uv run python -m ai_worker.training.repeat_test
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from ai_worker.inference.predictor import input_hash, predict
from ai_worker.training.features import FEATURES_BY_DISEASE, TARGETS
from ai_worker.training.train import build_models, load_data, split

SAMPLE = {
    "high_bp": 0, "high_chol": 1, "chol_check": 1, "bmi": 31.2, "smoker": 1, "stroke": 0, "heart_disease": 0,
    "phys_activity": 0, "fruits": 0, "veggies": 1, "hvy_alcohol": 0, "any_healthcare": 1, "no_doc_cost": 0,
    "gen_hlth": 3, "ment_hlth": 3, "phys_hlth": 2, "diff_walk": 0, "sex": 1, "age_group": 7, "education": 5,
    "income": 6,
}  # fmt: skip


def main() -> None:
    out: dict = {}

    # 1) 추론 반복
    outputs = set()
    for _ in range(1000):
        res = predict(SAMPLE)
        outputs.add(json.dumps([r.__dict__ for r in res], sort_keys=True, ensure_ascii=False))
    out["inference_repeat"] = {
        "runs": 1000,
        "unique_outputs": len(outputs),
        "input_hash": input_hash(SAMPLE),
        "output": json.loads(next(iter(outputs))),
    }

    # 2) 재학습 재현성
    df = load_data(Path("data/diabetes_binary_health_indicators_BRFSS2015.csv"))
    retrain = {}
    for disease, target in TARGETS.items():
        feats = FEATURES_BY_DISEASE[disease]
        train, _, test = split(df, target)
        probs = []
        for _ in range(2):
            m = build_models()["LIGHTGBM"]
            m.fit(train[feats], train[target])
            probs.append(m.predict_proba(test[feats])[:, 1])
        retrain[disease] = {
            "max_abs_diff": float(np.max(np.abs(probs[0] - probs[1]))),
            "identical": bool(np.array_equal(probs[0], probs[1])),
            "test_rows": len(test),
        }
    out["retrain_repeat"] = retrain

    Path("reports").mkdir(exist_ok=True)
    Path("reports/repeat_test.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"unique_outputs": len(outputs), "retrain": retrain}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
