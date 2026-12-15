"""설문 문항 정의 (REQ-SRVY-001~004)

- INITIAL: 걱정 질환 1 + 23문항(필수 19 + 선택 4, 키·몸무게는 따로 물음) + 조건부 1(고혈압 '예'면 관리 여부)
  → 답은 CDC 21개 특성(BMI는 키·몸무게로 계산) + 당뇨 진단 여부가 된다
- WEEKLY: 변화가 큰 6문항(나머지 15개 특성은 직전 설문 값으로 채움)
- 'why'는 '왜 묻나요?' 버튼 문구(40자 안쪽)
- key는 surveys 테이블 컬럼(= CDC 특성 snake_case)과 같다
"""

from typing import Any

YES_NO = [{"value": 1, "label": "네"}, {"value": 0, "label": "아니요"}]

AGE_GROUPS = [
    "18~24세", "25~29세", "30~34세", "35~39세", "40~44세", "45~49세", "50~54세",
    "55~59세", "60~64세", "65~69세", "70~74세", "75~79세", "80세 이상",
]  # fmt: skip


def _q(
    key: str,
    label: str,
    why: str,
    *,
    input: str = "SINGLE",
    required: bool = True,
    options: list[dict[str, Any]] | None = None,
    min: int | None = None,
    max: int | None = None,
    show_if: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if input == "SINGLE" and options is None:
        options = YES_NO
    return {
        "key": key,
        "label": label,
        "input": input,
        "required": required,
        "options": options,
        "min": min,
        "max": max,
        "why": why,
        "show_if": show_if,
    }


Q = {
    "concern": _q(
        "concern",
        "가장 걱정되는 질환을 골라 주세요.",
        "고른 질환의 결과를 먼저 보여드려요.",
        options=[
            {"value": "DIABETES", "label": "당뇨"},
            {"value": "HYPERTENSION", "label": "고혈압"},
            {"value": "BOTH", "label": "둘 다"},
            {"value": "UNKNOWN", "label": "잘 모르겠어요"},
        ],
    ),
    "height_cm": _q(
        "height_cm", "키를 알려 주세요(cm).", "키와 몸무게로 BMI를 계산해요.", input="NUMBER", min=100, max=230
    ),
    "weight_kg": _q(
        "weight_kg",
        "몸무게를 알려 주세요(kg).",
        "BMI는 두 질환 모두의 핵심 요인이에요.",
        input="NUMBER",
        min=30,
        max=250,
    ),
    "sex": _q(
        "sex",
        "성별을 알려 주세요.",
        "성별에 따라 발병 위험이 달라요.",
        options=[{"value": "MALE", "label": "남성"}, {"value": "FEMALE", "label": "여성"}],
    ),
    "age_group": _q(
        "age_group",
        "나이대를 골라 주세요.",
        "나이가 많을수록 위험이 높아져요.",
        options=[{"value": i + 1, "label": label} for i, label in enumerate(AGE_GROUPS)],
    ),
    "smoker": _q("smoker", "지금까지 담배를 100개비(5갑) 이상 피웠나요?", "흡연은 혈관 건강에 영향을 줘요."),
    "hvy_alcohol": _q(
        "hvy_alcohol", "술을 일주일에 남성 14잔, 여성 7잔보다 많이 마시나요?", "과음은 혈압을 올리는 요인이에요."
    ),
    "phys_activity": _q(
        "phys_activity",
        "최근 30일 동안 일 말고 따로 운동한 적이 있나요?",
        "신체활동은 당뇨 위험을 낮추는 대표 요인이에요.",
        options=[{"value": 1, "label": "네, 있어요"}, {"value": 0, "label": "아니요, 없어요"}],
    ),
    "fruits": _q("fruits", "과일을 하루 1번 이상 먹나요?", "과일 섭취는 바꿀 수 있는 생활습관이에요."),
    "veggies": _q("veggies", "채소를 하루 1번 이상 먹나요?", "채소 섭취는 바꿀 수 있는 생활습관이에요."),
    "high_bp": _q(
        "high_bp", "의사에게 고혈압 진단을 받은 적이 있나요?", "진단받았다면 위험도 대신 관리법을 보여드려요."
    ),
    "bp_managed": _q(
        "bp_managed",
        "지금 혈압을 관리(약·생활습관)하고 있나요?",
        "관리 상태에 맞는 챌린지를 추천해요.",
        required=False,
        show_if={"key": "high_bp", "value": 1},
    ),
    "high_chol": _q(
        "high_chol", "의사에게 고콜레스테롤 진단을 받은 적이 있나요?", "콜레스테롤은 두 질환과 함께 움직여요."
    ),
    "chol_check": _q("chol_check", "최근 5년 안에 콜레스테롤 검사를 받았나요?", "검진 습관도 위험 추정에 쓰여요."),
    "stroke": _q("stroke", "뇌졸중 진단을 받은 적이 있나요?", "혈관 질환 이력은 위험을 크게 바꿔요."),
    "heart_disease": _q(
        "heart_disease", "심장질환(협심증·심근경색) 진단을 받은 적이 있나요?", "혈관 질환 이력은 위험을 크게 바꿔요."
    ),
    "diff_walk": _q("diff_walk", "걷거나 계단을 오를 때 많이 힘든가요?", "활동하기 어려운지 알기 위해서예요."),
    "gen_hlth": _q(
        "gen_hlth",
        "전반적인 건강 상태는 어떤가요?",
        "스스로 느끼는 건강도 위험과 관련 있어요.",
        options=[
            {"value": 1, "label": "아주 좋음"},
            {"value": 2, "label": "좋음"},
            {"value": 3, "label": "보통"},
            {"value": 4, "label": "나쁨"},
            {"value": 5, "label": "아주 나쁨"},
        ],
    ),
    "ment_hlth": _q(
        "ment_hlth",
        "최근 30일 중 마음이 힘들었던 날은 며칠인가요?",
        "스트레스도 생활습관에 영향을 줘요.",
        input="SCALE",
        min=0,
        max=30,
    ),
    "phys_hlth": _q(
        "phys_hlth",
        "최근 30일 중 몸이 아팠던 날은 며칠인가요?",
        "몸 상태가 활동량과 연결돼요.",
        input="SCALE",
        min=0,
        max=30,
    ),
    "diabetes_diagnosed": _q(
        "diabetes_diagnosed", "의사에게 당뇨 진단을 받은 적이 있나요?", "진단받았다면 위험도 대신 관리법을 보여드려요."
    ),
    "any_healthcare": _q(
        "any_healthcare", "건강보험(의료보장)에 가입되어 있나요?", "선택 문항이에요. 비워도 괜찮아요.", required=False
    ),
    "no_doc_cost": _q(
        "no_doc_cost",
        "최근 1년 안에 비용 때문에 병원에 못 간 적이 있나요?",
        "선택 문항이에요. 비워도 괜찮아요.",
        required=False,
    ),
    "education": _q(
        "education",
        "최종 학력을 골라 주세요.",
        "선택 문항이에요. 비워도 괜찮아요.",
        required=False,
        options=[
            {"value": 1, "label": "학교 안 다님"},
            {"value": 2, "label": "초등학교"},
            {"value": 3, "label": "중학교"},
            {"value": 4, "label": "고등학교"},
            {"value": 5, "label": "대학 재학·전문대"},
            {"value": 6, "label": "대학 졸업 이상"},
        ],
    ),
    "income": _q(
        "income",
        "가구 연 소득 구간을 골라 주세요.",
        "선택 문항이에요. 비워도 괜찮아요.",
        required=False,
        options=[
            {"value": 1, "label": "1천만 원 미만"},
            {"value": 2, "label": "1천~1.5천만 원"},
            {"value": 3, "label": "1.5천~2천만 원"},
            {"value": 4, "label": "2천~2.5천만 원"},
            {"value": 5, "label": "2.5천~3.5천만 원"},
            {"value": 6, "label": "3.5천~5천만 원"},
            {"value": 7, "label": "5천~7.5천만 원"},
            {"value": 8, "label": "7.5천만 원 이상"},
        ],
    ),
}

INITIAL_ORDER = [
    "concern", "height_cm", "weight_kg", "sex", "age_group", "smoker", "hvy_alcohol", "phys_activity", "fruits",
    "veggies", "high_bp", "bp_managed", "high_chol", "chol_check", "stroke", "heart_disease", "diff_walk", "gen_hlth",
    "ment_hlth", "phys_hlth", "diabetes_diagnosed", "any_healthcare", "no_doc_cost", "education", "income",
]  # fmt: skip
WEEKLY_ORDER = ["weight_kg", "phys_activity", "fruits", "veggies", "smoker", "gen_hlth"]

# 모델 입력 21개 특성 (ERD surveys, ai_worker/training/features.py 와 같은 순서)
MODEL_FEATURES = [
    "high_bp", "high_chol", "chol_check", "bmi", "smoker", "stroke", "heart_disease", "phys_activity", "fruits",
    "veggies", "hvy_alcohol", "any_healthcare", "no_doc_cost", "gen_hlth", "ment_hlth", "phys_hlth", "diff_walk",
    "sex", "age_group", "education", "income",
]  # fmt: skip


def questions(survey_type: str) -> list[dict[str, Any]]:
    order = INITIAL_ORDER if survey_type == "INITIAL" else WEEKLY_ORDER
    return [Q[k] for k in order]
