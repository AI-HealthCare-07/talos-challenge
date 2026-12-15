"""AI 오늘의 예방 행동 — API 서버와 워커가 함께 쓰는 규칙 (REQ-RECO-001~004, REQ-FDBK-001)"""

from datetime import date, timedelta

from app.models.enums import Rating
from app.models.recommendations import RecommendationFeedback

ACTION_TYPES = ("WALK", "EXERCISE", "DIET", "WATER", "SLEEP", "ETC")
DISLIKE_WINDOW_DAYS = 14
PROMPT_VERSION = "reco-v1"

# Claude 응답이 8초를 넘거나 실패·금지 표현이면 보여 줄 기본 추천
FALLBACK_ITEMS = [
    {"title": "점심 뒤 10분 걷기", "reason": "짧게라도 걸으면 식후 혈당이 덜 올라가요.", "action_type": "WALK"},
    {"title": "저녁 첫 입은 채소로", "reason": "채소를 먼저 먹으면 혈당이 천천히 올라가요.", "action_type": "DIET"},
    {"title": "물 한 컵 먼저 마시기", "reason": "식사 전 물 한 컵은 과식을 줄여 줘요.", "action_type": "WATER"},
    {"title": "밤 11시 전에 눕기", "reason": "충분히 자면 다음 날 혈압 관리에 도움이 돼요.", "action_type": "SLEEP"},
]

# 의료 행위로 읽힐 수 있는 표현 (REQ-RECO-002) — 하나라도 있으면 기본 추천으로 대체
BANNED_PHRASES = (
    "진단", "처방", "복용", "투약", "약을", "약은", "약 ", "혈압약", "당뇨약", "인슐린", "치료", "완치",
    "병원에 가지", "끊으세요", "중단하세요", "용량",
)  # fmt: skip


async def disliked_types(user_id: int, today: date) -> set[str]:
    """최근 14일 '별로예요'를 누른 행동 유형 → 다음 추천에서 뺌"""
    rows = await RecommendationFeedback.filter(
        user_id=user_id,
        rating=Rating.DISLIKE,
        recommendation__rec_date__gte=today - timedelta(days=DISLIKE_WINDOW_DAYS),
    ).prefetch_related("recommendation")
    out = set()
    for fb in rows:
        items = fb.recommendation.items or []
        if 0 <= fb.item_index < len(items):
            out.add(items[fb.item_index].get("action_type", "ETC"))
    return out


def fallback_items(excluded: set[str]) -> list[dict]:
    items = [i for i in FALLBACK_ITEMS if i["action_type"] not in excluded][:3]
    return items or FALLBACK_ITEMS[:1]


def has_banned(text: str) -> bool:
    return any(p in text for p in BANNED_PHRASES)
