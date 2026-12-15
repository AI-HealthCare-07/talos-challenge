"""시연용 회원 '루카'와 13일치 이력을 만든다 (docs/demo/시연_시나리오.md · 와이어프레임 08~11 수치)

실행하는 날을 '오늘(T)'로 보고 T-12일(첫 설문)부터 T까지 기록을 채운다.
와이어프레임과 요일·숫자가 똑같이 나오려면 토요일에 실행한다(T=토 → 첫 설문 월, 재설문 월).

    uv run --group ai python -m ai_worker.seed.demo_seed          # 루카 계정을 지우고 다시 만듦
    DEMO_ADMIN_PASSWORD=... uv run --group ai python -m ai_worker.seed.demo_seed --admin  # 관리자 계정도 함께

만드는 것: 첫 설문(T-12, 100kg) → 실제 모델 예측 / 추천 챌린지 3개 참여(TOP3 순서) / 매일 기록 13일 /
재설문(T-5, 98.8kg) → 실제 모델 예측 / 당뇨 목표 '낮음' / '일주일 루틴' 배지.
AI 오늘의 예방 행동은 만들지 않는다(시연 때 실제로 생성되는 모습을 보여 줌).
"""

import argparse
import asyncio
import os
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from tortoise import Tortoise

from ai_worker.registry import sync_model_versions
from ai_worker.tasks.predict import process_prediction
from app.core import config
from app.core.dates import today_kst
from app.core.db.databases import TORTOISE_ORM
from app.core.features import calc_bmi, input_hash, model_features
from app.core.seed import seed_master_data
from app.dtos.auth import SignUpRequest
from app.models.challenges import Badge, Challenge, DailyLog, UserBadge, UserChallenge
from app.models.enums import (
    ChallengeSource,
    DietLight,
    Disease,
    Gender,
    GoalLevel,
    PredictionStatus,
    SurveyType,
    UserChallengeStatus,
)
from app.models.predictions import Prediction, PredictionResult, Survey
from app.models.users import User, UserGoal
from app.services.auth import AuthService
from app.services.challenges import recalc_streak, upsert_checkin

EMAIL, NICKNAME = "ruka@example.com", "루카"
# 비밀번호는 코드에 두지 않는다: 로컬 기본값만 있고, 배포 서버에서는 .env의 DEMO_PASSWORD·DEMO_ADMIN_PASSWORD로 바꾼다
PASSWORD = os.getenv("DEMO_PASSWORD", "Ruka1234!")
ADMIN_EMAIL, ADMIN_PASSWORD = "admin@example.com", os.getenv("DEMO_ADMIN_PASSWORD", "")

FIRST = {
    "concern": "DIABETES", "height_cm": 174.5, "weight_kg": 100.0, "sex": Gender.MALE, "age_group": 7,
    "high_bp": False, "high_chol": True, "chol_check": True, "smoker": True, "stroke": False, "heart_disease": False,
    "phys_activity": False, "fruits": False, "veggies": True, "hvy_alcohol": False, "diff_walk": False,
    "diabetes_diagnosed": False, "gen_hlth": 4, "ment_hlth": 3, "phys_hlth": 2,
    "any_healthcare": None, "no_doc_cost": None, "education": None, "income": None, "bp_managed": None,
}  # fmt: skip
WEEKLY = {**FIRST, "concern": None, "weight_kg": 98.8, "phys_activity": True, "fruits": True}

# T-12 … T (13일). 걸음·물·운동(분)·식단. 첫 주는 걷기 4번 달성, 둘째 주 월~금 연속 5일(평균 7,630보), 오늘 5,200보
G, Y = DietLight.GREEN, DietLight.YELLOW
LOGS = [
    (6100, 4, 0, Y), (7400, 5, 30, G), (7800, 5, 0, Y), (6500, 6, 40, G), (7200, 5, 0, G), (7600, 6, 30, Y),
    (5900, 4, 0, Y),
    (7230, 6, 30, G), (7620, 6, 0, Y), (8100, 7, 40, G), (7300, 6, 0, G), (7900, 7, 0, Y), (5200, 6, 30, G),
]  # fmt: skip
WALK_ID, EXERCISE_ID, FRUIT_ID = 1, 4, 7  # TOP3 순서: BMI → 주 3회 30분 운동, 과일 → 과일·채소, 신체활동 → 7천 보


def kst(day: date, hh: int, mm: int) -> datetime:
    return datetime.combine(day, time(hh, mm), tzinfo=config.TIMEZONE).astimezone(UTC)


async def survey_with_prediction(user: User, kind: SurveyType, answers: dict, at: datetime) -> Prediction:
    fields = dict(answers)
    fields["bmi"] = calc_bmi(fields["height_cm"], fields["weight_kg"])
    fields["height_cm"], fields["weight_kg"] = Decimal(str(fields["height_cm"])), Decimal(str(fields["weight_kg"]))

    class _View:
        pass

    view = _View()
    for k, v in fields.items():
        setattr(view, k, v)
    fields["input_hash"] = input_hash(model_features(view))
    survey = await Survey.create(user=user, survey_type=kind, **fields)
    pred = await Prediction.create(survey=survey, user=user, status=PredictionStatus.PENDING)
    await process_prediction(pred.id)  # 실제 모델로 계산
    await Survey.filter(id=survey.id).update(created_at=at, updated_at=at)
    done_at = at + timedelta(seconds=1)
    await Prediction.filter(id=pred.id).update(created_at=at, updated_at=done_at, completed_at=done_at)
    await PredictionResult.filter(prediction_id=pred.id).update(created_at=done_at, updated_at=done_at)
    return await Prediction.get(id=pred.id)


async def run(with_admin: bool) -> None:
    await Tortoise.init(config=TORTOISE_ORM)
    await seed_master_data()
    await sync_model_versions()
    today = today_kst()
    start = today - timedelta(days=12)

    await User.filter(email=EMAIL).delete()  # 관련 데이터는 CASCADE로 함께 지워짐
    auth = AuthService()
    user, _ = await auth.signup(
        SignUpRequest(
            email=EMAIL, password=PASSWORD, nickname=NICKNAME,
            agree_terms=True, agree_health_data=True, agree_model_training=True,
        )
    )  # fmt: skip
    joined = kst(start, 10, 0)
    await User.filter(id=user.id).update(
        created_at=joined, terms_agreed_at=joined, health_data_agreed_at=joined, model_training_agreed_at=joined,
        height_cm=Decimal("174.5"),
    )  # fmt: skip

    first = await survey_with_prediction(user, SurveyType.INITIAL, FIRST, kst(start, 10, 5))
    await UserGoal.create(user=user, disease=Disease.DIABETES, target_level=GoalLevel.LOW)

    ucs: dict[int, UserChallenge] = {}
    for cid in (EXERCISE_ID, FRUIT_ID, WALK_ID):
        ucs[cid] = await UserChallenge.create(
            user=user, challenge=await Challenge.get(id=cid), source=ChallengeSource.RECOMMENDED,
            status=UserChallengeStatus.ACTIVE, active_flag=1, started_at=kst(start, 10, 20),
        )  # fmt: skip

    for i, (steps, water, exercise, diet) in enumerate(LOGS):
        day = start + timedelta(days=i)
        log = await DailyLog.create(
            user=user, log_date=day, steps=steps, water_cups=water, exercise_min=exercise or None, diet_light=diet
        )
        stamp = kst(day, 21, 30) if day < today else kst(day, 12, 40)
        await DailyLog.filter(id=log.id).update(created_at=stamp, updated_at=stamp)
        await upsert_checkin(ucs[WALK_ID], day, steps, log)
        if exercise:
            await upsert_checkin(ucs[EXERCISE_ID], day, exercise, log)
        await upsert_checkin(ucs[FRUIT_ID], day, None)  # 탭 한 번 인증

    week2 = start + timedelta(days=7)
    second = await survey_with_prediction(user, SurveyType.WEEKLY, WEEKLY, kst(week2, 9, 10))

    badge = await Badge.get(streak_days=7)
    await UserBadge.create(
        user=user, badge=badge, user_challenge=ucs[FRUIT_ID], earned_at=kst(start + timedelta(days=6), 21, 31)
    )
    for uc in ucs.values():
        await recalc_streak(uc, today)

    def show(p: Prediction, rs: list[PredictionResult]) -> str:
        return " / ".join(f"{r.disease} {r.risk} {r.level}" for r in rs)

    print(f"루카 계정: {EMAIL} (오늘={today}, 첫 설문={start})")
    print("첫 설문:", show(first, await PredictionResult.filter(prediction_id=first.id).order_by("disease")))
    print("재설문:", show(second, await PredictionResult.filter(prediction_id=second.id).order_by("disease")))
    for cid, uc in ucs.items():
        await uc.refresh_from_db()
        print(f"챌린지 {cid}: 현재 연속 {uc.current_streak}")

    if with_admin and not ADMIN_PASSWORD:
        print("관리자 계정을 만들려면 DEMO_ADMIN_PASSWORD 환경변수를 정하세요.")
    elif with_admin:
        if not await User.filter(email=ADMIN_EMAIL).exists():
            await auth.signup(
                SignUpRequest(
                    email=ADMIN_EMAIL, password=ADMIN_PASSWORD, nickname="관리자",
                    agree_terms=True, agree_health_data=True, agree_model_training=False,
                )
            )  # fmt: skip
        await User.filter(email=ADMIN_EMAIL).update(is_admin=True)
        print(f"관리자 계정: {ADMIN_EMAIL}")
    await Tortoise.close_connections()


def main() -> None:
    parser = argparse.ArgumentParser(description="시연용 루카 계정·이력 만들기")
    parser.add_argument("--admin", action="store_true", help="관리자 계정도 만들기")
    asyncio.run(run(parser.parse_args().admin))


if __name__ == "__main__":
    main()
