"""요청 1건 = JSON 로그 1줄 (NFR-OPS-002)

{"ts": "...", "level": "INFO", "request_id": "...", "method": "GET", "path": "/api/v1/...", "status": 200, "ms": 12.3}
- 쿼리스트링·본문·토큰은 남기지 않는다(이메일 등 개인정보가 섞일 수 있음)
- 응답 헤더에 X-Request-ID를 붙여 화면 오류 신고와 서버 로그를 이어 볼 수 있게 한다
- 순수 ASGI 미들웨어: SSE(StreamingResponse)를 버퍼링하지 않는다
"""

import json
import logging
import sys
import time
import uuid
from datetime import UTC, datetime
from typing import Any

logger = logging.getLogger("ruka.request")
if not logger.handlers:
    _h = logging.StreamHandler(sys.stdout)
    _h.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(_h)
    logger.setLevel(logging.INFO)
    logger.propagate = False

SKIP_PATHS = ("/api/v1/health",)  # 헬스체크는 30초마다 와서 로그를 가득 채우므로 제외


class RequestLogMiddleware:
    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = time.perf_counter()
        incoming = dict(scope.get("headers") or []).get(b"x-request-id", b"").decode()[:64]
        request_id = incoming or uuid.uuid4().hex[:16]
        status = 500

        async def _send(message: dict) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message.setdefault("headers", []).append((b"x-request-id", request_id.encode()))
            await send(message)

        try:
            await self.app(scope, receive, _send)
        finally:
            path = scope.get("path", "")
            if path not in SKIP_PATHS:
                level = "ERROR" if status >= 500 else "WARNING" if status >= 400 else "INFO"
                logger.info(
                    json.dumps(
                        {
                            "ts": datetime.now(UTC).isoformat(timespec="milliseconds"),
                            "level": level,
                            "request_id": request_id,
                            "method": scope.get("method"),
                            "path": path,
                            "status": status,
                            "ms": round((time.perf_counter() - started) * 1000, 1),
                        },
                        ensure_ascii=False,
                    )
                )
