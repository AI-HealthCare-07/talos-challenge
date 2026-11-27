"""시연 시나리오 수치가 실제 모델 출력과 같은지 확인한다 (docs/demo/시연_시나리오.md)."""

from ai_worker.inference.predictor import predict

FIRST = {
    "high_bp": 0, "high_chol": 1, "chol_check": 1, "bmi": 32.8, "smoker": 1, "stroke": 0, "heart_disease": 0,
    "phys_activity": 0, "fruits": 0, "veggies": 1, "hvy_alcohol": 0, "gen_hlth": 4, "ment_hlth": 3,
    "phys_hlth": 2, "diff_walk": 0, "sex": 1, "age_group": 7,
}  # fmt: skip
WEEKLY = {**FIRST, "bmi": 32.4, "phys_activity": 1, "fruits": 1}
# 12주 예상: 추천 챌린지를 지켰다고 가정(운동 예, 과일 예, BMI 2 감소 ≈ 12주 약 6kg)
PROJECTION = {**FIRST, "phys_activity": 1, "fruits": 1, "bmi": round(FIRST["bmi"] - 2, 1)}

EXPECTED = {
    "first": {"DIABETES": (32.2, "MEDIUM"), "HYPERTENSION": (72.85, "HIGH")},
    "weekly": {"DIABETES": (27.79, "LOW"), "HYPERTENSION": (69.3, "HIGH")},
    "projection": {"DIABETES": (24.36, "LOW"), "HYPERTENSION": (66.86, "HIGH")},
}


def main() -> None:
    for name, survey in [("first", FIRST), ("weekly", WEEKLY), ("projection", PROJECTION)]:
        for r in predict(survey):
            exp = EXPECTED[name][r.disease]
            assert (r.risk, r.level) == exp, (name, r.disease, r.risk, r.level, exp)
            print(name, r.disease, r.risk, r.level, [(f["feature"], f["contribution_pct"]) for f in r.top_factors])
    print("OK: 시연 시나리오 수치와 모델 출력이 같습니다.")


if __name__ == "__main__":
    main()
