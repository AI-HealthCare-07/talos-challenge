"""CDC Diabetes Health Indicators 특성 정의.

설문(surveys 테이블) 컬럼 이름(snake_case)과 원본 CSV 컬럼 이름을 1:1로 맞춘다.
ERD v2 surveys 테이블 주석과 같은 순서를 유지한다.
"""

# 원본 CSV 컬럼 -> 서비스(설문·DB) 컬럼
CSV_TO_FEATURE: dict[str, str] = {
    "HighBP": "high_bp",
    "HighChol": "high_chol",
    "CholCheck": "chol_check",
    "BMI": "bmi",
    "Smoker": "smoker",
    "Stroke": "stroke",
    "HeartDiseaseorAttack": "heart_disease",
    "PhysActivity": "phys_activity",
    "Fruits": "fruits",
    "Veggies": "veggies",
    "HvyAlcoholConsump": "hvy_alcohol",
    "AnyHealthcare": "any_healthcare",
    "NoDocbcCost": "no_doc_cost",
    "GenHlth": "gen_hlth",
    "MentHlth": "ment_hlth",
    "PhysHlth": "phys_hlth",
    "DiffWalk": "diff_walk",
    "Sex": "sex",
    "Age": "age_group",
    "Education": "education",
    "Income": "income",
}

ALL_FEATURES: list[str] = list(CSV_TO_FEATURE.values())

# 질환별 정답(target)과 입력 특성
# - 당뇨 모델: 정답 Diabetes_binary, 입력 21개 특성 전부(high_bp 포함)
# - 고혈압 모델: 정답 HighBP, 입력은 high_bp를 뺀 20개 특성
TARGETS: dict[str, str] = {
    "DIABETES": "Diabetes_binary",
    "HYPERTENSION": "high_bp",  # 원본 HighBP (이름 변환 후)
}

FEATURES_BY_DISEASE: dict[str, list[str]] = {
    "DIABETES": ALL_FEATURES,
    "HYPERTENSION": [f for f in ALL_FEATURES if f != "high_bp"],
}

# 사용자가 생활습관으로 바꿀 수 있는 요인 (TOP3 위험 요인은 이 안에서만 고른다)
MODIFIABLE_FEATURES: dict[str, str] = {
    "bmi": "BMI",  # 화면에는 "BMI 32.8"처럼 값과 함께 표시
    "phys_activity": "신체활동 부족",
    "fruits": "과일 섭취 부족",
    "veggies": "채소 섭취 부족",
    "smoker": "흡연",
    "hvy_alcohol": "과음",
}


# 요인이 '위험 쪽'에 있을 때만 TOP3 후보가 된다 (데이터의 역인과로 '술을 안 마셔서 위험' 같은 해로운 안내가 나오지 않게)
UNHEALTHY_STATE = {
    "bmi": lambda v: v >= 25,
    "phys_activity": lambda v: v == 0,
    "fruits": lambda v: v == 0,
    "veggies": lambda v: v == 0,
    "smoker": lambda v: v == 1,
    "hvy_alcohol": lambda v: v == 1,
}

# 선택 문항(답하지 않아도 됨)을 비워 두면 학습 데이터 중앙값으로 채운다
OPTIONAL_DEFAULTS: dict[str, float] = {
    "any_healthcare": 1,
    "no_doc_cost": 0,
    "education": 5,
    "income": 7,
}
