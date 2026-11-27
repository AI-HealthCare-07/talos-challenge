from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field

from app.core.validators import optional_after_validator, validate_height, validate_nickname
from app.dtos.base import BaseSerializerModel


class UserUpdateRequest(BaseModel):
    """보낸 항목만 수정 (REQ-USER-005·008)"""

    nickname: Annotated[str | None, Field(None), optional_after_validator(validate_nickname)]
    height_cm: Annotated[float | None, Field(None), optional_after_validator(validate_height)]
    agree_model_training: bool | None = None


class UserDeleteRequest(BaseModel):
    password: str


class UserInfoResponse(BaseSerializerModel):
    id: int
    email: str
    nickname: str
    height_cm: float | None
    is_admin: bool
    agree_model_training: bool
    created_at: datetime
