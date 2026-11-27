from ai_worker.inference.predictor import input_hash, predict

BASE = {
    "high_bp": 0, "high_chol": 1, "chol_check": 1, "bmi": 31.2, "smoker": 1, "stroke": 0, "heart_disease": 0,
    "phys_activity": 0, "fruits": 0, "veggies": 1, "hvy_alcohol": 0, "any_healthcare": 1, "no_doc_cost": 0,
    "gen_hlth": 3, "ment_hlth": 3, "phys_hlth": 2, "diff_walk": 0, "sex": 1, "age_group": 7, "education": 5,
    "income": 6,
}  # fmt: skip


def test_same_input_same_output() -> None:
    assert predict(BASE) == predict(dict(BASE))
    assert input_hash(BASE) == input_hash(dict(BASE))


def test_risk_range_and_top_factors_sum_100() -> None:
    for r in predict(BASE):
        assert r.risk is not None and 0 <= r.risk <= 100
        assert r.level in {"LOW", "MEDIUM", "HIGH"}
        assert sum(f["contribution_pct"] for f in r.top_factors) == 100


def test_diagnosed_shows_no_risk() -> None:
    hyper = {r.disease: r for r in predict({**BASE, "high_bp": 1}, diabetes_diagnosed=True)}
    assert hyper["HYPERTENSION"].level == "DIAGNOSED" and hyper["HYPERTENSION"].risk is None
    assert hyper["DIABETES"].level == "DIAGNOSED" and hyper["DIABETES"].risk is None


def test_no_harmful_factor_for_non_drinker() -> None:
    # 과음하지 않는 사람에게 '과음'이 위험 요인으로 나오면 안 된다 (역인과 방지 규칙)
    for r in predict({**BASE, "hvy_alcohol": 0, "smoker": 0}):
        names = {f["feature"] for f in r.top_factors}
        assert "hvy_alcohol" not in names and "smoker" not in names
