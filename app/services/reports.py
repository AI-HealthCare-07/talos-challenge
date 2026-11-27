from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from app.core.dates import kst_date, today_kst, week_monday
from app.dtos.challenges import (
    ChallengeStat,
    LogSeries,
    ReportChallengesResponse,
    ReportLogsResponse,
    ReportSummaryResponse,
)
from app.models.challenges import ChallengeCheckin, DailyLog, UserBadge, UserChallenge
from app.models.enums import Concern, PredictionStatus, UserChallengeStatus
from app.models.predictions import Prediction
from app.models.users import User
from app.services.challenges import recalc_streak


def _start(period: str, today: date, first: date | None) -> date:
    if period == "WEEK":
        return week_monday(today)
    if period == "30D":
        return today - timedelta(days=29)
    return first or today


class ReportService:
    async def logs(self, user: User, period: str) -> ReportLogsResponse:
        """걸음·물·운동 막대 + 식단 비율 (REQ-DASH-002). 평균은 아직 끝나지 않은 오늘을 뺀다."""
        today = today_kst()
        first = await DailyLog.filter(user_id=user.id).order_by("log_date").first()
        start = _start(period, today, first.log_date if first else None)
        logs = {x.log_date: x for x in await DailyLog.filter(user_id=user.id, log_date__gte=start, log_date__lte=today)}
        series = []
        d = start
        while d <= today:
            x = logs.get(d)
            series.append(
                LogSeries(
                    date=d,
                    steps=(x.steps or 0) if x else 0,
                    water_cups=(x.water_cups or 0) if x else 0,
                    exercise_min=(x.exercise_min or 0) if x else 0,
                )
            )
            d += timedelta(days=1)
        past = [logs[k] for k in sorted(logs) if k < today]

        def avg(field: str) -> float:
            vals = [getattr(x, field) for x in past if getattr(x, field) is not None]
            return round(sum(vals) / len(vals), 1) if vals else 0.0

        diets = [str(x.diet_light) for x in logs.values() if x.diet_light]
        ratio = {k: round(diets.count(k) / len(diets) * 100, 1) if diets else 0.0 for k in ("GREEN", "YELLOW", "RED")}
        return ReportLogsResponse(
            period=period,  # type: ignore[arg-type]
            series=series,
            averages={"steps": avg("steps"), "water_cups": avg("water_cups"), "exercise_min": avg("exercise_min")},
            diet_ratio=ratio,
        )

    async def challenges(self, user: User, period: str) -> ReportChallengesResponse:
        """챌린지별 달성률 = 달성 횟수 ÷ 해야 할 횟수, 어제까지(끝난 날) 기준 (REQ-DASH-003)"""
        today = today_kst()
        end = today - timedelta(days=1)
        ucs = await UserChallenge.filter(
            user_id=user.id, status__in=[UserChallengeStatus.ACTIVE, UserChallengeStatus.COMPLETED]
        ).prefetch_related("challenge")
        first_start = min((kst_date(u.started_at) for u in ucs), default=today)
        start = _start(period, today, first_start)
        items = []
        for uc in ucs:
            ch = uc.challenge
            from_day = max(start, kst_date(uc.started_at))
            if from_day > end:
                required = 0
            elif ch.frequency_per_week >= 7:
                required = (end - from_day).days + 1
            else:
                weeks = ((week_monday(end) - week_monday(from_day)).days // 7) + 1
                required = weeks * ch.frequency_per_week
            achieved = await ChallengeCheckin.filter(
                user_challenge_id=uc.id, is_achieved=True, checkin_date__gte=from_day, checkin_date__lte=end
            ).count()
            achieved = min(achieved, required)
            current, best, unit = await recalc_streak(uc, today)
            items.append(
                ChallengeStat(
                    user_challenge_id=uc.id,
                    title=ch.title,
                    achieved=achieved,
                    required=required,
                    rate=round(achieved / required * 100, 1) if required else 0.0,
                    current_streak=current,
                    best_streak=best,
                    streak_unit=unit,  # type: ignore[arg-type]
                )
            )
        items.sort(key=lambda s: (-s.rate, s.user_challenge_id))
        total_req = sum(s.required for s in items)
        overall = round(sum(s.achieved for s in items) / total_req * 100, 1) if total_req else 0.0
        badges = await UserBadge.filter(user_id=user.id).count()
        return ReportChallengesResponse(overall_rate=overall, items=items, badges_count=badges)

    async def summary(self, user: User) -> ReportSummaryResponse:
        """직전 예측 대비 위험도 변화를 정수 %p 문장으로 (REQ-DASH-004)"""
        preds = (
            await Prediction.filter(user_id=user.id, status=PredictionStatus.DONE)
            .order_by("-created_at", "-id")
            .limit(2)
            .prefetch_related("results", "survey")
        )
        if len(preds) < 2:
            return ReportSummaryResponse(
                diabetes_delta=None, hypertension_delta=None, message="재설문을 하면 위험도 변화를 알려드려요."
            )
        latest, prev = preds
        now = {str(r.disease): r.risk for r in latest.results}
        before = {str(r.disease): r.risk for r in prev.results}

        def delta(d: str) -> float | None:
            if now.get(d) is None or before.get(d) is None:
                return None
            return round(float(now[d]) - float(before[d]), 2)

        deltas = {"DIABETES": delta("DIABETES"), "HYPERTENSION": delta("HYPERTENSION")}
        focus = "HYPERTENSION" if latest.survey.concern == Concern.HYPERTENSION else "DIABETES"
        if deltas[focus] is None:
            focus = "HYPERTENSION" if focus == "DIABETES" else "DIABETES"
        name = {"DIABETES": "당뇨", "HYPERTENSION": "고혈압"}[focus]
        value = deltas[focus]
        if value is None:
            message = "이미 진단받은 질환은 위험도 변화 대신 관리 챌린지를 보여드려요."
        else:
            # 화면에 보이는 정수 %끼리의 차 (예: 32% → 28% = 4%p)
            def screen(v: object) -> int:
                return int(Decimal(str(v)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))

            points = abs(screen(now[focus]) - screen(before[focus]))
            if points == 0:
                message = f"지난주와 {name} 위험도가 같아요"
            else:
                message = f"지난주보다 {name} 위험도가 {points}%p {'낮아졌어요' if value < 0 else '높아졌어요'}"
        return ReportSummaryResponse(
            diabetes_delta=deltas["DIABETES"], hypertension_delta=deltas["HYPERTENSION"], message=message
        )
