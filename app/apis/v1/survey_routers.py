from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.survey_questions import questions
from app.dependencies.security import get_request_user
from app.dtos.surveys import (
    QuestionsResponse,
    SurveyCreateRequest,
    SurveyCreateResponse,
    SurveyDetailResponse,
    SurveyListQuery,
    SurveyListResponse,
)
from app.models.enums import SurveyType
from app.models.users import User
from app.services.surveys import SurveyService, stream_url

survey_router = APIRouter(prefix="/surveys", tags=["surveys"])


@survey_router.get("/questions", response_model=QuestionsResponse)
async def survey_questions(survey_type: Annotated[SurveyType, Query()]) -> QuestionsResponse:
    """로그인 불필요 — 비회원이 설문부터 시작 (Noom 흐름)"""
    return QuestionsResponse.model_validate({"survey_type": survey_type, "questions": questions(survey_type)})


@survey_router.post("", response_model=SurveyCreateResponse, status_code=status.HTTP_202_ACCEPTED)
async def submit_survey(
    body: SurveyCreateRequest,
    response: Response,
    user: Annotated[User, Depends(get_request_user)],
    service: Annotated[SurveyService, Depends(SurveyService)],
) -> SurveyCreateResponse:
    survey, prediction = await service.submit(user, body)
    response.headers["Location"] = f"/api/v1/predictions/{prediction.id}"
    return SurveyCreateResponse(survey_id=survey.id, prediction_id=prediction.id, stream_url=stream_url(prediction.id))


@survey_router.get("", response_model=SurveyListResponse)
async def list_surveys(
    query: Annotated[SurveyListQuery, Query()],
    user: Annotated[User, Depends(get_request_user)],
    service: Annotated[SurveyService, Depends(SurveyService)],
) -> SurveyListResponse:
    return await service.list(user, query.survey_type, query.page, query.size)


@survey_router.get("/{survey_id}", response_model=SurveyDetailResponse)
async def survey_detail(
    survey_id: int,
    user: Annotated[User, Depends(get_request_user)],
    service: Annotated[SurveyService, Depends(SurveyService)],
) -> SurveyDetailResponse:
    survey = await service.get_owned(user, survey_id)
    return SurveyDetailResponse(
        id=survey.id,
        survey_type=survey.survey_type,
        answers=service.answers(survey),
        bmi=float(survey.bmi),
        prediction_id=survey.prediction.id if survey.prediction else None,
        created_at=survey.created_at,
    )
