import json
import logging

import pytest

from app.tests.helpers import client


@pytest.mark.asyncio
async def test_request_log_json_and_request_id(caplog: pytest.LogCaptureFixture) -> None:
    logger = logging.getLogger("ruka.request")
    logger.propagate = True
    try:
        with caplog.at_level(logging.INFO, logger="ruka.request"):
            async with client() as c:
                resp = await c.get("/api/v1/surveys/questions", params={"survey_type": "WEEKLY", "email": "a@b.c"})
                bad = await c.get("/api/v1/users/me", headers={"X-Request-ID": "trace-123"})
    finally:
        logger.propagate = False
    assert resp.headers["x-request-id"] and bad.headers["x-request-id"] == "trace-123"
    lines = [json.loads(r.getMessage()) for r in caplog.records if r.name == "ruka.request"]
    first, second = lines[-2], lines[-1]
    assert first["path"] == "/api/v1/surveys/questions" and first["status"] == 200 and first["level"] == "INFO"
    assert "email" not in json.dumps(first)  # 쿼리스트링은 남기지 않음
    assert second["status"] == 401 and second["level"] == "WARNING" and second["request_id"] == "trace-123"
