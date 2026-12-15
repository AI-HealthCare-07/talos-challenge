from datetime import UTC, date, datetime, timedelta

from tortoise.transactions import in_transaction

from app.core.dates import kst_date, today_kst
from app.core.errors import AppError
from app.dtos.challenges import (
    ChallengeItem,
    CheckinResponse,
    NewBadge,
    RecommendedItem,
    RecommendedResponse,
    TodayCard,
    TodayResponse,
    UserChallengeItem,
)
from app.models.challenges import Badge, Challenge, ChallengeCheckin, DailyLog, UserBadge, UserChallenge
from app.models.enums import ChallengeSource, Concern, GoalType, PredictionStatus, UserChallengeStatus
from app.models.predictions import Prediction, PredictionResult
from app.models.users import User
from app.services.streaks import streaks

MAX_ACTIVE = 5
COMPLETE_DAYS = 66
BADGE_DAYS = (7, 21, 66)

# 위험 요인 → 추천 문구 (REQ-CHAL-001)
FACTOR_REASON = {
    "bmi": "'BMI'를 낮추는 데 도움이 돼요.",
    "phys_activity": "'신체활동 부족'을 낮춰요.",
    "fruits": "'과일 섭취 부족'을 채워요.",
    "veggies": "'채소 섭취 부족'을 채워요.",
    "smoker": "'흡연'을 줄여요.",
    "hvy_alcohol": "'과음'을 줄여요.",
}
DEFAULT_REASON = "기본 챌린지로 생활 루틴을 시작해요."
DEFAULT_ORDER = [1, 7, 2, 4, 9]  # 매칭이 모자랄 때 카테고리별 기본 챌린지(걷기·식단·수분·운동·수면)


def challenge_item(c: Challenge, joined: bool = False) -> ChallengeItem:
    item = ChallengeItem.model_validate(c)
    item.joined = joined
    return item


async def active_challenge_ids(user_id: int) -> set[int]:
    rows = await UserChallenge.filter(user_id=user_id, status=UserChallengeStatus.ACTIVE).values_list(
        "challenge_id", flat=True
    )
    return {int(x) for x in rows}  # type: ignore[call-overload]


async def recalc_streak(uc: UserChallenge, today: date | None = None) -> tuple[int, int, str]:
    """인증 기록으로 연속 달성을 다시 계산하고 저장 (지난 기록 수정 시에도 호출)"""
    challenge = uc.challenge if isinstance(uc.challenge, Challenge) else await uc.challenge
    rows = await ChallengeCheckin.filter(user_challenge_id=uc.id, is_achieved=True).values_list(
        "checkin_date", flat=True
    )
    days: list[date] = [d for d in rows if isinstance(d, date)]  # type: ignore[misc]
    current, best, unit = streaks(days, today or today_kst(), challenge.frequency_per_week)
    last: date | None = max(days) if days else None
    await UserChallenge.filter(id=uc.id).update(
        current_streak=current, best_streak=max(best, uc.best_streak), last_achieved_date=last
    )
    uc.current_streak, uc.best_streak = current, max(best, uc.best_streak)
    uc.last_achieved_date = last  # type: ignore[assignment]
    return current, uc.best_streak, unit


async def award_badge(uc: UserChallenge, current: int, unit: str) -> NewBadge | None:
    """매일 챌린지가 7·21·66일 연속이면 배지 (배지는 회수하지 않음)"""
    if unit != "DAY" or current not in BADGE_DAYS:
        return None
    badge = await Badge.get(streak_days=current)
    _, created = await UserBadge.get_or_create(
        user_challenge_id=uc.id,
        badge=badge,
        defaults={"user_id": uc.user_id, "earned_at": datetime.now(UTC)},  # type: ignore[attr-defined]
    )
    return NewBadge(code=badge.code, name=badge.name) if created else None


def is_achieved(challenge: Challenge, value: int | None) -> bool:
    if challenge.goal_type == GoalType.CHECK:
        return True
    return value is not None and challenge.target_value is not None and value >= challenge.target_value


async def upsert_checkin(
    uc: UserChallenge, day: date, value: int | None, daily_log: DailyLog | None = None
) -> tuple[ChallengeCheckin, int, str, NewBadge | None]:
    challenge = uc.challenge if isinstance(uc.challenge, Challenge) else await uc.challenge
    achieved = is_achieved(challenge, value)
    checkin, _ = await ChallengeCheckin.update_or_create(
        user_challenge_id=uc.id,
        checkin_date=day,
        defaults={"value": value, "is_achieved": achieved, "daily_log": daily_log},
    )
    current, _, unit = await recalc_streak(uc)
    badge = await award_badge(uc, current, unit) if achieved and day == today_kst() else None
    # 시작 후 66일을 채우면 완료 (REQ-CHAL-002)
    if (day - kst_date(uc.started_at)).days + 1 >= COMPLETE_DAYS and uc.status == UserChallengeStatus.ACTIVE:
        await UserChallenge.filter(id=uc.id).update(
            status=UserChallengeStatus.COMPLETED, active_flag=None, ended_at=datetime.now(UTC)
        )
    return checkin, current, unit, badge


class ChallengeService:
    async def list_all(self, user: User, category: str | None) -> list[ChallengeItem]:
        qs = Challenge.filter(is_active=True)
        if category:
            qs = qs.filter(category=category)
        joined = await active_challenge_ids(user.id)
        return [challenge_item(c, c.id in joined) for c in await qs.order_by("id")]

    async def recommended(self, user: User, prediction_id: int | None) -> RecommendedResponse:
        if prediction_id is None:
            prediction = (
                await Prediction.filter(user_id=user.id, status=PredictionStatus.DONE).order_by("-created_at").first()
            )
        else:
            prediction = await Prediction.get_or_none(id=prediction_id)
            if prediction and prediction.user_id != user.id:  # type: ignore[attr-defined]
                raise AppError(403, "FORBIDDEN", "본인 예측으로만 추천받을 수 있어요.")
        if prediction is None or prediction.status != PredictionStatus.DONE:
            raise AppError(404, "NOT_FOUND", "추천에 쓸 예측 결과가 없어요.")
        survey = await prediction.survey
        results = {str(r.disease): r for r in await PredictionResult.filter(prediction_id=prediction.id)}
        order = ["HYPERTENSION", "DIABETES"] if survey.concern == Concern.HYPERTENSION else ["DIABETES", "HYPERTENSION"]

        joined = await active_challenge_ids(user.id)
        challenges = await Challenge.filter(is_active=True).order_by("id")
        chosen: list[RecommendedItem] = []
        used: set[int] = set()
        for disease in order:
            r = results.get(disease)
            for rank, factor in enumerate((r.top_factors or []) if r else [], start=1):
                match = next(
                    (
                        c
                        for c in challenges
                        if c.related_factor == factor["feature"] and c.id not in joined and c.id not in used
                    ),
                    None,
                )
                if match and len(chosen) < 3:
                    used.add(match.id)
                    chosen.append(
                        RecommendedItem(
                            challenge=challenge_item(match),
                            matched_factor=factor["feature"],
                            reason=f"TOP3 {rank}위 {FACTOR_REASON[factor['feature']]}",
                        )
                    )
        by_id = {c.id: c for c in challenges}
        for cid in DEFAULT_ORDER:
            if len(chosen) >= 3:
                break
            if cid in by_id and cid not in joined and cid not in used:
                used.add(cid)
                chosen.append(
                    RecommendedItem(challenge=challenge_item(by_id[cid]), matched_factor=None, reason=DEFAULT_REASON)
                )
        return RecommendedResponse(prediction_id=prediction.id, items=chosen)

    async def join(self, user: User, challenge_id: int, source: ChallengeSource) -> UserChallenge:
        challenge = await Challenge.get_or_none(id=challenge_id, is_active=True)
        if challenge is None:
            raise AppError(404, "NOT_FOUND", "챌린지를 찾을 수 없습니다.", "challenge_id")
        async with in_transaction():
            # 회원 행 하나만 잠가 같은 회원의 동시 참여를 줄 세운다.
            # (빈 범위에 SELECT ... FOR UPDATE를 걸면 갭 락끼리 엇갈려 다른 회원 사이에도 교착이 생김 — 부하 테스트에서 발견)
            await User.select_for_update().get(id=user.id)
            active = await UserChallenge.filter(user_id=user.id, status=UserChallengeStatus.ACTIVE)
            if any(uc.challenge_id == challenge_id for uc in active):  # type: ignore[attr-defined]
                raise AppError(409, "CHALLENGE_ALREADY_JOINED", "이미 참여 중인 챌린지예요.")
            if len(active) >= MAX_ACTIVE:
                raise AppError(409, "CHALLENGE_LIMIT", "챌린지는 동시에 5개까지 할 수 있어요.")
            uc = await UserChallenge.create(
                user_id=user.id,
                challenge=challenge,
                source=source,
                status=UserChallengeStatus.ACTIVE,
                active_flag=1,
                started_at=datetime.now(UTC),
            )
        uc.challenge = challenge
        return uc

    async def mine(self, user: User, status: UserChallengeStatus | None) -> list[UserChallengeItem]:
        qs = UserChallenge.filter(user_id=user.id)
        if status:
            qs = qs.filter(status=status)
        items = []
        for uc in await qs.order_by("id").prefetch_related("challenge"):
            current, best, unit = await recalc_streak(uc)
            items.append(
                UserChallengeItem(
                    id=uc.id,
                    challenge=challenge_item(uc.challenge, uc.status == UserChallengeStatus.ACTIVE),
                    status=uc.status,
                    current_streak=current,
                    best_streak=best,
                    streak_unit=unit,  # type: ignore[arg-type]
                    started_at=uc.started_at,
                )
            )
        return items

    async def owned(self, user: User, user_challenge_id: int, forbidden: str) -> UserChallenge:
        uc = await UserChallenge.get_or_none(id=user_challenge_id).prefetch_related("challenge")
        if uc is None:
            raise AppError(404, "NOT_FOUND", "참여 중인 챌린지를 찾을 수 없습니다.")
        if uc.user_id != user.id:  # type: ignore[attr-defined]
            raise AppError(403, "FORBIDDEN", forbidden)
        return uc

    async def quit(self, user: User, user_challenge_id: int) -> UserChallenge:
        uc = await self.owned(user, user_challenge_id, "본인 챌린지만 바꿀 수 있어요.")
        if uc.status != UserChallengeStatus.ACTIVE:
            raise AppError(404, "NOT_FOUND", "참여 중인 챌린지를 찾을 수 없습니다.")
        now = datetime.now(UTC)
        await UserChallenge.filter(id=uc.id).update(status=UserChallengeStatus.QUIT, active_flag=None, ended_at=now)
        uc.status, uc.ended_at = UserChallengeStatus.QUIT, now
        return uc

    async def checkin(self, user: User, user_challenge_id: int, day: date, value: int | None) -> CheckinResponse:
        uc = await self.owned(user, user_challenge_id, "본인 챌린지만 인증할 수 있어요.")
        if uc.status != UserChallengeStatus.ACTIVE:
            raise AppError(404, "NOT_FOUND", "참여 중인 챌린지를 찾을 수 없습니다.")
        if day != today_kst():
            raise AppError(400, "CHECKIN_DATE_INVALID", "오늘 날짜만 인증할 수 있어요.", "checkin_date")
        if uc.challenge.goal_type == GoalType.NUMBER and value is None:
            raise AppError(400, "REQUIRED_FIELD", "숫자형 챌린지는 value가 필요해요.", "value")
        if uc.challenge.goal_type == GoalType.CHECK:
            value = None
        checkin, current, _, badge = await upsert_checkin(uc, day, value)
        return CheckinResponse(
            checkin_date=day,
            value=checkin.value,
            is_achieved=checkin.is_achieved,
            current_streak=current,
            new_badge=badge,
        )

    async def cancel_checkin(self, user: User, user_challenge_id: int, day: date) -> None:
        uc = await self.owned(user, user_challenge_id, "본인 챌린지만 취소할 수 있어요.")
        if day != today_kst():
            raise AppError(400, "CHECKIN_DATE_INVALID", "지난 인증은 취소할 수 없어요.", "checkin_date")
        deleted = await ChallengeCheckin.filter(user_challenge_id=uc.id, checkin_date=day).delete()
        if not deleted:
            raise AppError(404, "NOT_FOUND", "인증 기록을 찾을 수 없습니다.")
        await recalc_streak(uc)

    async def today(self, user: User) -> TodayResponse:
        today = today_kst()
        ucs = (
            await UserChallenge.filter(user_id=user.id, status=UserChallengeStatus.ACTIVE)
            .order_by("id")
            .prefetch_related("challenge")
        )
        checkins = {
            c.user_challenge_id: c  # type: ignore[attr-defined]
            for c in await ChallengeCheckin.filter(user_challenge_id__in=[u.id for u in ucs], checkin_date=today)
        }
        log = await DailyLog.get_or_none(user_id=user.id, log_date=today)
        cards = []
        for uc in ucs:
            ch: Challenge = uc.challenge
            current, _, unit = await recalc_streak(uc, today)
            ci = checkins.get(uc.id)
            value = ci.value if ci else (getattr(log, ch.log_field) if log and ch.log_field else None)
            achieved = bool(ci and ci.is_achieved)
            if ch.goal_type == GoalType.NUMBER and ch.target_value:
                progress = min(100.0, round((value or 0) / ch.target_value * 100, 1))
            else:
                progress = 100.0 if achieved else 0.0
            cards.append(
                TodayCard(
                    user_challenge_id=uc.id,
                    title=ch.title,
                    goal_type=ch.goal_type,
                    target_value=ch.target_value,
                    unit=ch.unit,
                    value=value,
                    is_achieved=achieved,
                    progress=progress,
                    current_streak=current,
                    streak_unit=unit,  # type: ignore[arg-type]
                )
            )
        done = sum(1 for c in cards if c.is_achieved)
        rate = round(done / len(cards) * 100, 1) if cards else 0.0
        return TodayResponse(
            date=today, achievement_rate=rate, all_done=bool(cards) and done == len(cards), cards=cards
        )


def week_dates(day: date) -> list[date]:
    monday = day - timedelta(days=day.weekday())
    return [monday + timedelta(days=i) for i in range(7)]
