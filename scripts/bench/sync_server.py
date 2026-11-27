"""비교용 '동기 추론' 서버: 실제 앱 + 요청 안에서 바로 예측하는 엔드포인트 하나만 추가

POST /api/v1/bench/sync-predict  (설문 저장 → 같은 요청 안에서 모델 계산 → 결과까지 기다렸다 응답)
운영 코드에는 넣지 않는다. scripts/bench/async_vs_sync.py가 띄워서 쓴다.
"""

from typing import Annotated

from fastapi import Depends

from ai_worker.tasks.predict import process_prediction
from app.dependencies.security import get_request_user
from app.dtos.surveys import SurveyCreateRequest
from app.main import app
from app.models.users import User
from app.services.surveys import SurveyService


@app.post("/api/v1/bench/sync-predict")
async def sync_predict(body: SurveyCreateRequest, user: Annotated[User, Depends(get_request_user)]) -> dict:
    _, prediction = await SurveyService().submit(user, body)
    await process_prediction(prediction.id)  # 모델 계산이 이벤트 루프를 막는다(동기 방식)
    return {"prediction_id": prediction.id, "status": "DONE"}
