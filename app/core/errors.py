"""공통 에러 형식 {"error_detail", "code", "field"} (API 명세서 공통 규칙)

- 서비스 코드는 AppError(status, code, detail, field)를 던진다.
- 요청 검증 실패(RequestValidationError)는 모두 400으로 바꾸고, 첫 번째 오류 항목을 field로 알려준다.
- 그 밖의 HTTPException도 같은 형식으로 맞춘다.
"""

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import HTTPException, RequestValidationError
from fastapi.responses import ORJSONResponse


class AppError(Exception):
    def __init__(self, status_code: int, code: str, detail: str, field: str | None = None) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.code = code
        self.detail = detail
        self.field = field


def error_body(detail: str, code: str, field: str | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {"error_detail": detail, "code": code}
    if field:
        body["field"] = field
    return body


# 검증 오류 → 에러 코드 (항목별로 더 구체적인 코드가 필요하면 여기 추가)
FIELD_CODES = {
    "password": "INVALID_PASSWORD",
    "email": "INVALID_EMAIL",
    "agree_terms": "REQUIRED_AGREEMENT",
    "agree_health_data": "REQUIRED_AGREEMENT",
    "height_cm": "OUT_OF_RANGE",
    "weight_kg": "OUT_OF_RANGE",
    "steps": "OUT_OF_RANGE",
    "water_cups": "OUT_OF_RANGE",
    "exercise_min": "OUT_OF_RANGE",
}
TYPE_CODES = {
    "missing": "REQUIRED_FIELD",
    "greater_than_equal": "OUT_OF_RANGE",
    "less_than_equal": "OUT_OF_RANGE",
    "greater_than": "OUT_OF_RANGE",
    "less_than": "OUT_OF_RANGE",
}


# 범위 오류를 사람이 읽는 문장으로 (API 명세서 예시 문구)
FIELD_MESSAGES = {
    "steps": "걸음 수는 0~100,000 사이로 입력해 주세요.",
    "water_cups": "물은 0~30잔 사이로 입력해 주세요.",
    "exercise_min": "운동 시간은 0~600분, 10분 단위로 입력해 주세요.",
}


def _validation_message(err: dict[str, Any]) -> str:
    loc = [str(x) for x in err.get("loc", [])]
    if loc and loc[-1] in FIELD_MESSAGES and err.get("type") != "missing":
        return FIELD_MESSAGES[loc[-1]]
    msg = str(err.get("msg", "입력값을 확인해 주세요."))
    return msg.removeprefix("Value error, ")


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> ORJSONResponse:
        return ORJSONResponse(error_body(exc.detail, exc.code, exc.field), status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> ORJSONResponse:
        errors = exc.errors()
        first = errors[0] if errors else {}
        original = (first.get("ctx") or {}).get("error")
        if original is not None and hasattr(original, "field") and hasattr(original, "code"):
            # 검증기에서 항목·코드를 직접 지정한 경우 (예: 설문 필수값·범위)
            return ORJSONResponse(error_body(str(original), original.code, original.field), status_code=400)
        loc = [str(x) for x in first.get("loc", []) if x not in ("body", "query", "path", "header", "cookie")]
        field = ".".join(loc) or None
        if first.get("type") in ("enum", "literal_error"):
            return ORJSONResponse(error_body(_validation_message(first), "INVALID_ENUM", field), status_code=400)
        code = FIELD_CODES.get(loc[0] if loc else "", TYPE_CODES.get(str(first.get("type")), "INVALID_INPUT"))
        return ORJSONResponse(
            jsonable_encoder(error_body(_validation_message(first), code, field)),
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    @app.exception_handler(HTTPException)
    async def _http_error(_: Request, exc: HTTPException) -> ORJSONResponse:
        code = {401: "UNAUTHORIZED", 403: "FORBIDDEN", 404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(
            exc.status_code, "HTTP_ERROR"
        )
        return ORJSONResponse(
            error_body(str(exc.detail), code), status_code=exc.status_code, headers=getattr(exc, "headers", None)
        )
