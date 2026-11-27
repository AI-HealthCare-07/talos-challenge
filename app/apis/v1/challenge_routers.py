from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Body, Depends, Query, Response, status

from app.dependencies.security import get_request_user
from app.dtos.challenges import (
    BadgeItem,
    BadgeListResponse,
    ChallengeListResponse,
    CheckinRequest,
    CheckinResponse,
    DailyLogItem,
    DailyLogListResponse,
    DailyLogRequest,
    DailyLogResponse,
    JoinRequest,
    JoinResponse,
    QuitRequest,
    QuitResponse,
    RecommendedResponse,
    ReportChallengesResponse,
    ReportLogsResponse,
    ReportSummaryResponse,
    TodayResponse,
    UserChallengeListResponse,
)
from app.models.challenges import UserBadge
from app.models.enums import ChallengeCategory, UserChallengeStatus
from app.models.users import User
from app.services.challenges import ChallengeService, challenge_item
from app.services.daily_logs import DailyLogService
from app.services.reports import ReportService

CurrentUser = Annotated[User, Depends(get_request_user)]
Challenges = Annotated[ChallengeService, Depends(ChallengeService)]

challenge_router = APIRouter(prefix="/challenges", tags=["challenges"])
user_challenge_router = APIRouter(prefix="/user-challenges", tags=["challenges"])
badge_router = APIRouter(prefix="/users/me/badges", tags=["challenges"])
log_router = APIRouter(prefix="/daily-logs", tags=["daily-logs"])
report_router = APIRouter(prefix="/reports", tags=["reports"])


@challenge_router.get("", response_model=ChallengeListResponse)
async def list_challenges(
    user: CurrentUser, service: Challenges, category: Annotated[ChallengeCategory | None, Query()] = None
) -> ChallengeListResponse:
    return ChallengeListResponse(items=await service.list_all(user, category))


@challenge_router.get("/recommended", response_model=RecommendedResponse)
async def recommended_challenges(
    user: CurrentUser, service: Challenges, prediction_id: Annotated[int | None, Query()] = None
) -> RecommendedResponse:
    return await service.recommended(user, prediction_id)


@user_challenge_router.post("", response_model=JoinResponse, status_code=status.HTTP_201_CREATED)
async def join_challenge(body: JoinRequest, user: CurrentUser, service: Challenges) -> JoinResponse:
    uc = await service.join(user, body.challenge_id, body.source)
    return JoinResponse(
        id=uc.id, challenge=challenge_item(uc.challenge, True), status=uc.status, started_at=uc.started_at
    )


@user_challenge_router.get("", response_model=UserChallengeListResponse)
async def my_challenges(
    user: CurrentUser, service: Challenges, status: Annotated[UserChallengeStatus | None, Query()] = None
) -> UserChallengeListResponse:
    return UserChallengeListResponse(items=await service.mine(user, status))


@user_challenge_router.get("/today", response_model=TodayResponse)
async def today_cards(user: CurrentUser, service: Challenges) -> TodayResponse:
    return await service.today(user)


@user_challenge_router.patch("/{user_challenge_id}", response_model=QuitResponse)
async def quit_challenge(
    user_challenge_id: int, body: QuitRequest, user: CurrentUser, service: Challenges
) -> QuitResponse:
    uc = await service.quit(user, user_challenge_id)
    assert uc.ended_at is not None
    return QuitResponse(id=uc.id, status=uc.status, ended_at=uc.ended_at)


@user_challenge_router.put("/{user_challenge_id}/checkins/{checkin_date}", response_model=CheckinResponse)
async def checkin(
    user_challenge_id: int,
    checkin_date: date,
    user: CurrentUser,
    service: Challenges,
    body: Annotated[CheckinRequest | None, Body()] = None,
) -> CheckinResponse:
    return await service.checkin(user, user_challenge_id, checkin_date, body.value if body else None)


@user_challenge_router.delete("/{user_challenge_id}/checkins/{checkin_date}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_checkin(
    user_challenge_id: int, checkin_date: date, user: CurrentUser, service: Challenges
) -> Response:
    await service.cancel_checkin(user, user_challenge_id, checkin_date)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@badge_router.get("", response_model=BadgeListResponse)
async def my_badges(user: CurrentUser) -> BadgeListResponse:
    rows = (
        await UserBadge.filter(user_id=user.id)
        .order_by("earned_at")
        .prefetch_related("badge", "user_challenge__challenge")
    )
    return BadgeListResponse(
        items=[
            BadgeItem(
                code=b.badge.code,
                name=b.badge.name,
                streak_days=b.badge.streak_days,
                challenge_title=b.user_challenge.challenge.title,
                earned_at=b.earned_at,
            )
            for b in rows
        ]
    )


@log_router.put("/{log_date}", response_model=DailyLogResponse)
async def upsert_log(
    log_date: date,
    body: DailyLogRequest,
    user: CurrentUser,
    service: Annotated[DailyLogService, Depends(DailyLogService)],
) -> DailyLogResponse:
    return await service.upsert(user, log_date, body)


@log_router.get("", response_model=DailyLogListResponse)
async def list_logs(
    user: CurrentUser,
    service: Annotated[DailyLogService, Depends(DailyLogService)],
    start_date: Annotated[date, Query()],
    end_date: Annotated[date, Query()],
) -> DailyLogListResponse:
    return DailyLogListResponse(items=await service.period(user, start_date, end_date))


@log_router.get("/{log_date}", response_model=DailyLogItem)
async def get_log(
    log_date: date, user: CurrentUser, service: Annotated[DailyLogService, Depends(DailyLogService)]
) -> DailyLogItem:
    return await service.one(user, log_date)


@report_router.get("/logs", response_model=ReportLogsResponse)
async def report_logs(
    user: CurrentUser,
    service: Annotated[ReportService, Depends(ReportService)],
    period: Annotated[Literal["WEEK", "30D", "ALL"], Query()] = "WEEK",
) -> ReportLogsResponse:
    return await service.logs(user, period)


@report_router.get("/challenges", response_model=ReportChallengesResponse)
async def report_challenges(
    user: CurrentUser,
    service: Annotated[ReportService, Depends(ReportService)],
    period: Annotated[Literal["WEEK", "30D", "ALL"], Query()] = "ALL",
) -> ReportChallengesResponse:
    return await service.challenges(user, period)


@report_router.get("/summary", response_model=ReportSummaryResponse)
async def report_summary(
    user: CurrentUser, service: Annotated[ReportService, Depends(ReportService)]
) -> ReportSummaryResponse:
    return await service.summary(user)
