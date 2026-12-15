from datetime import date

from app.core.dates import kst_date, today_kst
from app.core.errors import AppError
from app.dtos.challenges import AutoCheckin, DailyLogItem, DailyLogRequest, DailyLogResponse
from app.models.challenges import ChallengeCheckin, DailyLog, UserChallenge
from app.models.enums import UserChallengeStatus
from app.models.users import User
from app.services.challenges import recalc_streak, upsert_checkin

EDITABLE_DAYS = 7  # 오늘 포함 최근 7일 (REQ-LOG-002)
MAX_PERIOD_DAYS = 92


def editable(day: date) -> bool:
    return 0 <= (today_kst() - day).days < EDITABLE_DAYS


def item(log: DailyLog) -> DailyLogItem:
    return DailyLogItem(
        log_date=log.log_date,
        steps=log.steps,
        water_cups=log.water_cups,
        exercise_min=log.exercise_min,
        diet_light=log.diet_light,
        editable=editable(log.log_date),
    )


class DailyLogService:
    async def upsert(self, user: User, day: date, data: DailyLogRequest) -> DailyLogResponse:
        """걸음·물·운동·식단 저장 + 관련 챌린지 자동 인증 (REQ-LOG-001·002)"""
        today = today_kst()
        if day > today:
            raise AppError(400, "LOG_DATE_FUTURE", "미래 날짜는 기록할 수 없어요.", "log_date")
        if not editable(day):
            raise AppError(400, "LOG_DATE_TOO_OLD", "최근 7일 이내의 기록만 수정할 수 있어요.", "log_date")
        sent = data.model_dump(exclude_unset=True)
        log, created = await DailyLog.get_or_create(user_id=user.id, log_date=day, defaults=sent)
        if not created and sent:
            for k, v in sent.items():
                setattr(log, k, v)
            await log.save()

        autos: list[AutoCheckin] = []
        ucs = await UserChallenge.filter(user_id=user.id, status=UserChallengeStatus.ACTIVE).prefetch_related(
            "challenge"
        )
        for uc in ucs:
            field = uc.challenge.log_field
            if not field or field not in sent:
                continue
            if kst_date(uc.started_at) > day:  # 참여하기 전 날짜는 인증하지 않음
                continue
            value = getattr(log, field)
            if value is None:
                await ChallengeCheckin.filter(user_challenge_id=uc.id, checkin_date=day).delete()
                current, _, _ = await recalc_streak(uc)
                autos.append(
                    AutoCheckin(
                        user_challenge_id=uc.id, title=uc.challenge.title, is_achieved=False, current_streak=current
                    )
                )
                continue
            checkin, current, _, _ = await upsert_checkin(uc, day, value, daily_log=log)
            autos.append(
                AutoCheckin(
                    user_challenge_id=uc.id,
                    title=uc.challenge.title,
                    is_achieved=checkin.is_achieved,
                    current_streak=current,
                )
            )
        return DailyLogResponse(
            log_date=day,
            steps=log.steps,
            water_cups=log.water_cups,
            exercise_min=log.exercise_min,
            diet_light=log.diet_light,
            auto_checkins=autos,
        )

    async def period(self, user: User, start: date, end: date) -> list[DailyLogItem]:
        if end < start:
            raise AppError(400, "INVALID_PERIOD", "end_date는 start_date보다 같거나 늦어야 해요.", "end_date")
        if (end - start).days + 1 > MAX_PERIOD_DAYS:
            raise AppError(400, "PERIOD_TOO_LONG", "조회 기간은 최대 92일입니다.", "end_date")
        logs = await DailyLog.filter(user_id=user.id, log_date__gte=start, log_date__lte=end).order_by("log_date")
        return [item(x) for x in logs]

    async def one(self, user: User, day: date) -> DailyLogItem:
        log = await DailyLog.get_or_none(user_id=user.id, log_date=day)
        if log is None:
            raise AppError(404, "NOT_FOUND", "해당 날짜의 기록이 없어요.")
        return item(log)
