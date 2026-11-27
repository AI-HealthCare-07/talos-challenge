from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.errors import AppError
from app.models.users import User
from app.repositories.user_repository import UserRepository
from app.services.jwt import JwtService

security = HTTPBearer(auto_error=False)


async def get_request_user(
    credential: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
) -> User:
    if credential is None:
        raise AppError(401, "UNAUTHORIZED", "로그인이 필요합니다.")
    verified = JwtService().verify_jwt(token=credential.credentials, token_type="access")
    user = await UserRepository().get_user(verified.payload["user_id"])
    if user is None or not user.is_active:
        raise AppError(401, "UNAUTHORIZED", "로그인이 필요합니다.")
    return user


async def get_admin_user(user: Annotated[User, Depends(get_request_user)]) -> User:
    if not user.is_admin:
        raise AppError(403, "FORBIDDEN", "관리자만 사용할 수 있습니다.")
    return user
