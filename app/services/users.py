from datetime import UTC, datetime
from decimal import Decimal

from tortoise.transactions import in_transaction

from app.core.errors import AppError
from app.core.utils.security import verify_password_async
from app.dtos.users import UserUpdateRequest
from app.models.users import User
from app.repositories.user_repository import RefreshTokenRepository, UserRepository


class UserManageService:
    def __init__(self) -> None:
        self.repo = UserRepository()
        self.rt_repo = RefreshTokenRepository()

    async def update_user(self, user: User, data: UserUpdateRequest) -> User:
        fields: dict = {}
        if data.nickname is not None:
            fields["nickname"] = data.nickname
        if data.height_cm is not None:
            fields["height_cm"] = Decimal(str(data.height_cm))
        if data.agree_model_training is not None:
            # 동의를 철회하면 NULL → 이후 재학습에서 제외 (ERD users.model_training_agreed_at)
            if data.agree_model_training and user.model_training_agreed_at is None:
                fields["model_training_agreed_at"] = datetime.now(UTC)
            elif not data.agree_model_training:
                fields["model_training_agreed_at"] = None
        if fields:
            await self.repo.update_fields(user, **fields)
        return user

    async def withdraw(self, user: User, password: str) -> None:
        """비밀번호 확인 후 행 DELETE → 건강 데이터 CASCADE 즉시 삭제 (REQ-USER-006)"""
        if not await verify_password_async(password, user.hashed_password):
            raise AppError(400, "PASSWORD_MISMATCH", "비밀번호가 일치하지 않습니다.", "password")
        async with in_transaction():
            await self.repo.delete(user)
