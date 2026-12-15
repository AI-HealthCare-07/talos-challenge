"""오늘의 AI 예방 행동 + 피드백 (REQ-RECO-001~004, REQ-FDBK-001). Claude API는 가짜 응답으로 대체"""

import json
from datetime import timedelta
from unittest.mock import AsyncMock, patch

import httpx
from tortoise.contrib.test import TestCase

from ai_worker.tasks import recommend
from ai_worker.tasks.recommend import parse_items, process_recommendation
from app.core import config
from app.core.dates import today_kst
from app.core.redis import get_redis
from app.models.recommendations import Recommendation, RecommendationFeedback
from app.models.users import User
from app.tests.helpers import auth, client, signup

GOOD = json.dumps({"items": [
    {"title": "저녁 먹고 15분 걷기", "reason": "최근 7일 걸음 수가 4,000보 안팎이라 조금만 더 걸어도 좋아요.", "action_type": "WALK"},
    {"title": "물 2컵 더 마시기", "reason": "어제 물을 3잔 드셨어요.", "action_type": "WATER"},
]}, ensure_ascii=False)  # fmt: skip
URL = "/api/v1/recommendations"


class TestRecommendations(TestCase):
    async def _user(self, c, email: str = "ruka@example.com") -> tuple[str, User]:  # type: ignore[no-untyped-def]
        token = (await signup(c, email=email))["access_token"]
        return token, await User.get(email=email)

    async def test_today_generating_then_ready(self) -> None:
        async with client() as c:
            token, user = await self._user(c)
            await get_redis().delete(f"ruka:reco:{user.id}:{today_kst()}")
            before = await get_redis().xlen(config.RECOMMENDATION_STREAM)
            first = (await c.get(f"{URL}/today", headers=auth(token))).json()
            await c.get(f"{URL}/today", headers=auth(token))  # 중복 등록 안 됨
            after = await get_redis().xlen(config.RECOMMENDATION_STREAM)
            with (
                patch.object(config, "ANTHROPIC_API_KEY", "test-key"),
                patch.object(recommend, "call_claude", AsyncMock(return_value=(GOOD, {"input": 812, "output": 140}))),
            ):
                await process_recommendation(user.id, today_kst().isoformat())
            ready = (await c.get(f"{URL}/today", headers=auth(token))).json()
        assert first["status"] == "GENERATING" and first["id"] is None and first["is_fallback"] is True
        assert 1 <= len(first["items"]) <= 3 and after - before == 1
        assert ready["status"] == "READY" and ready["is_fallback"] is False
        assert [i["action_type"] for i in ready["items"]] == ["WALK", "WATER"]
        rec = await Recommendation.get(id=ready["id"])
        assert (rec.input_tokens, rec.output_tokens, rec.prompt_version) == (812, 140, "reco-v1")

    async def test_fallback_when_no_key_or_timeout(self) -> None:
        async with client() as c:
            _, user = await self._user(c)
            _, user2 = await self._user(c, "ruka2@example.com")
        with patch.object(config, "ANTHROPIC_API_KEY", ""):
            await process_recommendation(user.id, today_kst().isoformat())
        with (
            patch.object(config, "ANTHROPIC_API_KEY", "k"),
            patch.object(recommend, "call_claude", AsyncMock(side_effect=httpx.ReadTimeout("slow"))),
        ):
            await process_recommendation(user2.id, today_kst().isoformat())
        for u in (user, user2):
            rec = await Recommendation.get(user_id=u.id)
            assert rec.is_fallback is True and len(rec.items) == 3

    def test_parse_rejects_medical_and_bad_types(self) -> None:
        bad = json.dumps({"items": [{"title": "혈압약 복용 시간 지키기", "reason": "꾸준히", "action_type": "ETC"}]})
        assert parse_items(bad, set()) is None
        assert parse_items("죄송해요, 지금은 어려워요", set()) is None
        assert parse_items(GOOD, {"WALK"}) == [json.loads(GOOD)["items"][1]]
        weird = json.dumps({"items": [{"title": "요가", "reason": "좋아요", "action_type": "YOGA"}]})
        assert parse_items(weird, set()) is None

    async def test_feedback_rules_and_dislike_exclusion(self) -> None:
        async with client() as c:
            token, user = await self._user(c)
            other, _ = await self._user(c, "other@example.com")
            yesterday = await Recommendation.create(
                user_id=user.id, rec_date=today_kst() - timedelta(days=1), is_fallback=True,
                items=[{"title": "점심 뒤 10분 걷기", "reason": "r", "action_type": "WALK"}],
            )  # fmt: skip
            ok = await c.put(
                f"{URL}/{yesterday.id}/feedback", headers=auth(token), json={"item_index": 0, "rating": "LIKE"}
            )
            changed = await c.put(
                f"{URL}/{yesterday.id}/feedback", headers=auth(token), json={"item_index": 0, "rating": "DISLIKE"}
            )
            out = await c.put(
                f"{URL}/{yesterday.id}/feedback", headers=auth(token), json={"item_index": 3, "rating": "LIKE"}
            )
            forbidden = await c.put(
                f"{URL}/{yesterday.id}/feedback", headers=auth(other), json={"item_index": 0, "rating": "LIKE"}
            )
            missing = await c.put(
                f"{URL}/999999/feedback", headers=auth(token), json={"item_index": 0, "rating": "LIKE"}
            )
            badenum = await c.put(
                f"{URL}/{yesterday.id}/feedback", headers=auth(token), json={"item_index": 0, "rating": "SOSO"}
            )
            today = (await c.get(f"{URL}/today", headers=auth(token))).json()
        assert ok.status_code == 200 and changed.json()["rating"] == "DISLIKE"
        assert await RecommendationFeedback.filter(recommendation_id=yesterday.id).count() == 1
        assert out.status_code == 400 and out.json()["code"] == "OUT_OF_RANGE" and out.json()["field"] == "item_index"
        assert forbidden.status_code == 403 and missing.status_code == 404
        assert badenum.status_code == 400 and badenum.json()["code"] == "INVALID_ENUM"
        # 어제 '별로예요'를 누른 걷기는 오늘 기본 추천에서 빠짐
        assert "WALK" not in [i["action_type"] for i in today["items"]]
