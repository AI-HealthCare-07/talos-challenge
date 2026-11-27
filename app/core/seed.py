"""마스터 데이터(챌린지·배지) 넣기 — 이미 있으면 건너뜀(id 고정)

실행: uv run python -m app.core.seed   (AI 워커도 시작할 때 자동으로 실행)
"""

import asyncio

from tortoise import Tortoise

from app.models.challenges import Badge, Challenge
from app.models.enums import ChallengeCategory as C
from app.models.enums import GoalType as G

# (id, 제목, 카테고리, 설명, 목표 형태, 목표값, 단위, 주 N회, 관련 위험 요인, 자동 인증 기록 항목)
CHALLENGES = [
    (1, "하루 7천 보 걷기", C.WALK, "걸음 수를 기록하면 자동 인증돼요.", G.NUMBER, 7000, "보", 7, "phys_activity", "steps"),
    (2, "물 8잔 마시기", C.WATER, "마신 물을 기록하면 자동 인증돼요.", G.NUMBER, 8, "잔", 7, None, "water_cups"),
    (3, "저녁 먹고 15분 산책", C.WALK, "다녀오면 탭 한 번으로 인증해요.", G.CHECK, None, None, 7, "phys_activity", None),
    (4, "주 3회 30분 운동", C.EXERCISE, "운동 시간을 기록하면 자동 인증돼요.", G.NUMBER, 30, "분", 3, "bmi", "exercise_min"),
    (5, "엘리베이터 대신 계단", C.EXERCISE, "오늘 계단을 이용했으면 인증해요.", G.CHECK, None, None, 7, "phys_activity", None),
    (6, "저녁은 가볍게", C.DIET, "저녁을 가볍게 먹었으면 인증해요.", G.CHECK, None, None, 7, "bmi", None),
    (7, "과일·채소 한 접시 먼저", C.DIET, "식사 전에 과일·채소부터 먹어요.", G.CHECK, None, None, 7, "fruits", None),
    (8, "채소 반찬 두 가지", C.DIET, "끼니마다 채소 반찬을 곁들여요.", G.CHECK, None, None, 7, "veggies", None),
    (9, "밤 11시 전에 잠들기", C.SLEEP, "잘 자는 것도 혈압 관리예요.", G.CHECK, None, None, 7, None, None),
    (10, "오늘 하루 금연", C.QUIT, "담배 없이 하루를 보냈으면 인증해요.", G.CHECK, None, None, 7, "smoker", None),
    (11, "술 없는 날", C.QUIT, "오늘 술을 마시지 않았으면 인증해요.", G.CHECK, None, None, 7, "hvy_alcohol", None),
]  # fmt: skip

BADGES = [
    (1, "STREAK_7", "일주일 루틴", 7),
    (2, "STREAK_21", "3주 습관", 21),
    (3, "STREAK_66", "66일 완성", 66),
]


async def seed_master_data() -> None:
    for cid, title, cat, desc, gtype, target, unit, freq, factor, log_field in CHALLENGES:
        await Challenge.get_or_create(
            id=cid,
            defaults={
                "title": title,
                "category": cat,
                "description": desc,
                "goal_type": gtype,
                "target_value": target,
                "unit": unit,
                "frequency_per_week": freq,
                "related_factor": factor,
                "log_field": log_field,
            },
        )
    for bid, code, name, days in BADGES:
        await Badge.get_or_create(id=bid, defaults={"code": code, "name": name, "streak_days": days})


async def _main() -> None:
    from app.core.db.databases import TORTOISE_ORM

    await Tortoise.init(config=TORTOISE_ORM)
    await seed_master_data()
    await Tortoise.close_connections()


if __name__ == "__main__":
    asyncio.run(_main())
