from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import StreamingResponse

from app.dependencies.security import get_request_user
from app.dtos.predictions import (
    FeedbackRequest,
    FeedbackResponse,
    GoalItem,
    GoalsResponse,
    GoalUpdateRequest,
    PredictionResponse,
    ProjectionResponse,
    RetryResponse,
    TrendResponse,
)
from app.models.enums import Disease
from app.models.users import User
from app.services.predictions import PredictionService
from app.services.sse import prediction_events
from app.services.surveys import stream_url

prediction_router = APIRouter(prefix="/predictions", tags=["predictions"])
goal_router = APIRouter(prefix="/users/me/goals", tags=["goals"])

Service = Annotated[PredictionService, Depends(PredictionService)]
CurrentUser = Annotated[User, Depends(get_request_user)]


# 고정 경로(/latest, /trend)는 /{prediction_id}보다 먼저 선언한다
@prediction_router.get("/latest", response_model=PredictionResponse)
async def latest_prediction(user: CurrentUser, service: Service) -> PredictionResponse:
    return await service.to_response(await service.latest(user))


@prediction_router.get("/trend", response_model=TrendResponse)
async def risk_trend(
    user: CurrentUser, service: Service, period: Annotated[Literal["7D", "30D", "ALL"], Query()] = "30D"
) -> TrendResponse:
    return await service.trend(user, period)


@prediction_router.get("/{prediction_id}", response_model=PredictionResponse)
async def get_prediction(prediction_id: int, user: CurrentUser, service: Service) -> PredictionResponse:
    return await service.to_response(await service.get_owned(user, prediction_id))


@prediction_router.get("/{prediction_id}/stream")
async def stream_prediction(prediction_id: int, user: CurrentUser, service: Service) -> StreamingResponse:
    await service.get_owned(user, prediction_id)
    return StreamingResponse(
        prediction_events(prediction_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},  # Nginx 버퍼링 끄기
    )


@prediction_router.post("/{prediction_id}/retry", response_model=RetryResponse, status_code=status.HTTP_202_ACCEPTED)
async def retry_prediction(prediction_id: int, user: CurrentUser, service: Service) -> RetryResponse:
    prediction = await service.retry(user, prediction_id)
    return RetryResponse(prediction_id=prediction.id, stream_url=stream_url(prediction.id))


@prediction_router.get("/{prediction_id}/projection", response_model=ProjectionResponse)
async def prediction_projection(prediction_id: int, user: CurrentUser, service: Service) -> ProjectionResponse:
    return await service.projection(user, prediction_id)


@prediction_router.post(
    "/{prediction_id}/feedback", response_model=FeedbackResponse, status_code=status.HTTP_201_CREATED
)
async def prediction_feedback(
    prediction_id: int, body: FeedbackRequest, user: CurrentUser, service: Service
) -> FeedbackResponse:
    feedback = await service.feedback(user, prediction_id, body)
    return FeedbackResponse(id=feedback.id)


@goal_router.get("", response_model=GoalsResponse)
async def list_goals(user: CurrentUser, service: Service) -> GoalsResponse:
    return GoalsResponse(items=await service.goals(user))


@goal_router.put("/{disease}", response_model=GoalItem)
async def set_goal(disease: Disease, body: GoalUpdateRequest, user: CurrentUser, service: Service) -> GoalItem:
    return await service.set_goal(user, disease, body.target_level)
