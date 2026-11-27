from app.core import config
from app.core.dates import today_kst
from app.core.errors import AppError
from app.core.recommendations import disliked_types, fallback_items
from app.core.redis import get_redis
from app.core.streams import enqueue
from app.dtos.recommendations import MyRating, RecoItem, TodayRecommendationResponse
from app.models.recommendations import Recommendation, RecommendationFeedback
from app.models.users import User


class RecommendationService:
    async def today(self, user: User) -> TodayRecommendationResponse:
        """GET은 조회만: 있으면 반환, 없으면 워커에 생성 등록 + 기본 추천 즉시 반환 (REQ-RECO-001·003)"""
        today = today_kst()
        rec = await Recommendation.get_or_none(user_id=user.id, rec_date=today)
        if rec is not None:
            ratings = await RecommendationFeedback.filter(recommendation_id=rec.id, user_id=user.id).order_by(
                "item_index"
            )
            return TodayRecommendationResponse(
                id=rec.id,
                rec_date=today,
                status="READY",
                items=[RecoItem(**i) for i in rec.items],
                is_fallback=rec.is_fallback,
                my_ratings=[MyRating(item_index=r.item_index, rating=r.rating) for r in ratings],
            )
        # 같은 날 생성 작업은 한 번만 등록(60초 안 중복 방지)
        if await get_redis().set(f"ruka:reco:{user.id}:{today}", "1", nx=True, ex=60):
            await enqueue(config.RECOMMENDATION_STREAM, user_id=user.id, rec_date=today.isoformat())
        items = fallback_items(await disliked_types(user.id, today))
        return TodayRecommendationResponse(
            id=None,
            rec_date=today,
            status="GENERATING",
            items=[RecoItem(**i) for i in items],
            is_fallback=True,
            my_ratings=[],
        )

    async def feedback(
        self, user: User, recommendation_id: int, item_index: int, rating: str
    ) -> RecommendationFeedback:
        rec = await Recommendation.get_or_none(id=recommendation_id)
        if rec is None:
            raise AppError(404, "NOT_FOUND", "추천을 찾을 수 없습니다.")
        if rec.user_id != user.id:  # type: ignore[attr-defined]
            raise AppError(403, "FORBIDDEN", "본인 추천에만 피드백을 남길 수 있어요.")
        n = len(rec.items)
        if not 0 <= item_index < n:
            raise AppError(400, "OUT_OF_RANGE", f"item_index는 0~{n - 1} 사이여야 해요.", "item_index")
        fb, _ = await RecommendationFeedback.update_or_create(
            defaults={"rating": rating}, recommendation_id=rec.id, item_index=item_index, user_id=user.id
        )
        return fb
