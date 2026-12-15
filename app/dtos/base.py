from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, field_serializer

from app.core import config


class BaseSerializerModel(BaseModel):
    """DB 값(UTC)을 응답할 때 Asia/Seoul(+09:00)로 바꿔 보낸다."""

    model_config = ConfigDict(from_attributes=True)

    @field_serializer("*", when_used="always")
    def _to_kst(self, value: Any) -> Any:
        if isinstance(value, datetime) and value.tzinfo is not None:
            return value.astimezone(config.TIMEZONE)
        return value
