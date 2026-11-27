from typing import Annotated

from fastapi import APIRouter, Depends

from app.dependencies.security import get_request_user
from app.dtos.recommendations import RecoFeedbackRequest, RecoFeedbackResponse, TodayRecommendationResponse
from app.models.users import User
from app.services.recommendations import RecommendationService

recommendation_router = APIRouter(prefix="/recommendations", tags=["recommendations"])
CurrentUser = Annotated[User, Depends(get_request_user)]
Service = Annotated[RecommendationService, Depends(RecommendationService)]


@recommendation_router.get("/today", response_model=TodayRecommendationResponse)
async def today_recommendation(user: CurrentUser, service: Service) -> TodayRecommendationResponse:
    return await service.today(user)


@recommendation_router.put("/{recommendation_id}/feedback", response_model=RecoFeedbackResponse)
async def recommendation_feedback(
    recommendation_id: int, body: RecoFeedbackRequest, user: CurrentUser, service: Service
) -> RecoFeedbackResponse:
    fb = await service.feedback(user, recommendation_id, body.item_index, body.rating)
    return RecoFeedbackResponse(recommendation_id=recommendation_id, item_index=fb.item_index, rating=fb.rating)
