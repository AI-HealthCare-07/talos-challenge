from fastapi import FastAPI
from fastapi.responses import ORJSONResponse

from app.apis.v1 import v1_routers
from app.core.db.databases import initialize_tortoise
from app.core.errors import register_error_handlers
from app.core.request_log import RequestLogMiddleware

app = FastAPI(
    title="RUKA 루카 API",
    description="만성질환(당뇨·고혈압) 생활습관 챌린지 AI 웹 서비스",
    default_response_class=ORJSONResponse,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)
initialize_tortoise(app)
register_error_handlers(app)

app.include_router(v1_routers)
app.add_middleware(RequestLogMiddleware)  # type: ignore[arg-type]
