from fastapi import APIRouter

from app.apis.v1.admin_routers import admin_router
from app.apis.v1.auth_routers import auth_router
from app.apis.v1.challenge_routers import (
    badge_router,
    challenge_router,
    log_router,
    report_router,
    user_challenge_router,
)
from app.apis.v1.health_routers import health_router
from app.apis.v1.prediction_routers import goal_router, prediction_router
from app.apis.v1.recommendation_routers import recommendation_router
from app.apis.v1.survey_routers import survey_router
from app.apis.v1.user_routers import user_router

v1_routers = APIRouter(prefix="/api/v1")
v1_routers.include_router(health_router)
v1_routers.include_router(auth_router)
v1_routers.include_router(goal_router)  # /users/me/goals 를 /users/me 보다 먼저
v1_routers.include_router(badge_router)
v1_routers.include_router(user_router)
v1_routers.include_router(survey_router)
v1_routers.include_router(prediction_router)
v1_routers.include_router(challenge_router)
v1_routers.include_router(user_challenge_router)
v1_routers.include_router(log_router)
v1_routers.include_router(report_router)
v1_routers.include_router(recommendation_router)
v1_routers.include_router(admin_router)
