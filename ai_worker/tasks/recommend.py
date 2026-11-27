"""오늘의 AI 예방 행동 생성 (선택 기능, REQ-RECO-001~004)

최근 7일 기록·위험 요인·참여 챌린지를 넣어 Claude API로 1~3개를 만든다.
8초 초과·실패·형식 오류·금지 표현이면 기본 추천을 저장(is_fallback=True)한다. 하루 1회 만든 뒤 다시 쓴다.
"""

import json
import time
from datetime import date, timedelta
from typing import Any

import httpx
from tortoise.exceptions import IntegrityError

from ai_worker.core import default_logger as logger
from app.core import config
from app.core.recommendations import ACTION_TYPES, PROMPT_VERSION, disliked_types, fallback_items, has_banned
from app.models.challenges import DailyLog, UserChallenge
from app.models.enums import PredictionStatus, Rating, UserChallengeStatus
from app.models.predictions import Prediction, PredictionResult
from app.models.recommendations import Recommendation, RecommendationFeedback

SYSTEM_PROMPT = """너는 만성질환(당뇨·고혈압) 예방 생활습관 코치다.
규칙:
- 오늘 바로 할 수 있는 생활습관 행동만 1~3개 제안한다(걷기·운동·식단·물·수면).
- 진단, 약 복용·중단·용량 변경, 치료, 병원 진료 여부 판단 같은 의료 행위는 절대 말하지 않는다.
- 숫자는 회원 기록에 있는 것만 쓴다. 지어내지 않는다.
- 각 행동은 title(20자 이내)과 reason(70자 이내, 회원 기록을 근거로 한 이유)으로 쓴다.
- action_type은 WALK, EXERCISE, DIET, WATER, SLEEP, ETC 중 하나.
- 반드시 JSON만 출력: {"items":[{"title":"...","reason":"...","action_type":"WALK"}]}"""


async def build_context(user_id: int, today: date, excluded: set[str]) -> dict[str, Any]:
    logs = await DailyLog.filter(user_id=user_id, log_date__gte=today - timedelta(days=7)).order_by("log_date")
    pred = await Prediction.filter(user_id=user_id, status=PredictionStatus.DONE).order_by("-created_at").first()
    factors = []
    if pred:
        for r in await PredictionResult.filter(prediction_id=pred.id):
            factors.append(
                {
                    "disease": str(r.disease),
                    "level": str(r.level),
                    "top_factors": [f["label"] for f in (r.top_factors or [])],
                }
            )
    challenges = await UserChallenge.filter(user_id=user_id, status=UserChallengeStatus.ACTIVE).prefetch_related(
        "challenge"
    )
    liked = await RecommendationFeedback.filter(
        user_id=user_id, rating=Rating.LIKE, recommendation__rec_date__gte=today - timedelta(days=14)
    ).prefetch_related("recommendation")
    return {
        "today": today.isoformat(),
        "recent_logs": [
            {"date": x.log_date.isoformat(), "steps": x.steps, "water_cups": x.water_cups, "exercise_min": x.exercise_min, "diet": x.diet_light}
            for x in logs
        ],
        "risk": factors,
        "active_challenges": [uc.challenge.title for uc in challenges],
        "liked_examples": [
            fb.recommendation.items[fb.item_index]["title"]
            for fb in liked
            if fb.item_index < len(fb.recommendation.items or [])
        ][:3],
        "excluded_action_types": sorted(excluded),
    }  # fmt: skip


def parse_items(text: str, excluded: set[str]) -> list[dict] | None:
    try:
        start, end = text.index("{"), text.rindex("}") + 1
        items = json.loads(text[start:end])["items"]
    except (ValueError, KeyError, TypeError):
        return None
    clean = []
    for it in items[:3]:
        title, reason, kind = str(it.get("title", "")).strip(), str(it.get("reason", "")).strip(), it.get("action_type")
        if not title or not reason or kind not in ACTION_TYPES or kind in excluded:
            continue
        if has_banned(title + " " + reason):
            return None  # 금지 표현이 하나라도 있으면 통째로 기본 추천
        clean.append({"title": title[:30], "reason": reason[:120], "action_type": kind})
    return clean or None


async def call_claude(context: dict[str, Any]) -> tuple[str, dict[str, int]]:
    async with httpx.AsyncClient(timeout=config.LLM_TIMEOUT_SECONDS) as client:
        resp = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": config.ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": config.LLM_MODEL,
                "max_tokens": 600,
                "temperature": 0,  # 같은 기록이면 같은 추천(재현성)
                "system": SYSTEM_PROMPT,
                "messages": [
                    {"role": "user", "content": "회원 기록(JSON):\n" + json.dumps(context, ensure_ascii=False)}
                ],
            },
        )
        resp.raise_for_status()
        data = resp.json()
    text = "".join(block.get("text", "") for block in data.get("content", []))
    usage = data.get("usage", {})
    return text, {"input": usage.get("input_tokens", 0), "output": usage.get("output_tokens", 0)}


async def process_recommendation(user_id: int, rec_date: str) -> None:
    today = date.fromisoformat(rec_date)
    if await Recommendation.filter(user_id=user_id, rec_date=today).exists():
        return
    excluded = await disliked_types(user_id, today)
    items, is_fallback, model, tokens, started = None, True, None, {"input": None, "output": None}, time.perf_counter()
    if config.ANTHROPIC_API_KEY:
        try:
            text, tokens = await call_claude(await build_context(user_id, today, excluded))  # type: ignore[assignment]
            items = parse_items(text, excluded)
            model = config.LLM_MODEL
            is_fallback = items is None
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("recommendation fallback for user %s: %s", user_id, type(exc).__name__)
    latency = int((time.perf_counter() - started) * 1000)
    try:
        await Recommendation.create(
            user_id=user_id,
            rec_date=today,
            items=items or fallback_items(excluded),
            llm_model=model,
            prompt_version=PROMPT_VERSION,
            is_fallback=is_fallback,
            input_tokens=tokens["input"],
            output_tokens=tokens["output"],
            latency_ms=latency,
        )
    except IntegrityError:
        pass  # 같은 날 이미 다른 작업이 저장함
