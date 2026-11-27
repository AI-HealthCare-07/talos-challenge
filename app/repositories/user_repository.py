from datetime import datetime
from typing import Any

from app.models.users import RefreshToken, User


class UserRepository:
    def __init__(self) -> None:
        self._model = User

    async def get_user(self, user_id: int) -> User | None:
        return await self._model.get_or_none(id=user_id)

    async def get_user_by_email(self, email: str) -> User | None:
        return await self._model.get_or_none(email=email)

    async def exists_by_email(self, email: str) -> bool:
        return await self._model.filter(email=email).exists()

    async def create_user(self, **fields: Any) -> User:
        return await self._model.create(**fields)

    async def update_fields(self, user: User, **fields: Any) -> User:
        for key, value in fields.items():
            setattr(user, key, value)
        await user.save(update_fields=[*fields.keys(), "updated_at"])
        return user

    async def delete(self, user: User) -> None:
        await user.delete()  # 사용자 소유 데이터는 FK CASCADE로 함께 삭제 (REQ-USER-006)


class RefreshTokenRepository:
    async def create(self, user_id: int, jti: str, expires_at: datetime) -> RefreshToken:
        return await RefreshToken.create(user_id=user_id, jti=jti, expires_at=expires_at)

    async def get_active(self, jti: str, now: datetime) -> RefreshToken | None:
        return await RefreshToken.get_or_none(jti=jti, revoked_at=None, expires_at__gt=now)

    async def revoke(self, jti: str, now: datetime) -> int:
        return await RefreshToken.filter(jti=jti, revoked_at=None).update(revoked_at=now)

    async def revoke_all_for_user(self, user_id: int, now: datetime) -> int:
        return await RefreshToken.filter(user_id=user_id, revoked_at=None).update(revoked_at=now)

    async def delete_expired(self, now: datetime) -> int:
        return await RefreshToken.filter(expires_at__lte=now).delete()
