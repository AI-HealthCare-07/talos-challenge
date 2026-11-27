from datetime import UTC, datetime
from typing import Literal, overload

import jwt as pyjwt

from app.core.errors import AppError
from app.core.jwt.exceptions import ExpiredTokenError, TokenError
from app.core.jwt.state import token_backend
from app.core.jwt.tokens import AccessToken, RefreshToken
from app.models.users import User
from app.repositories.user_repository import RefreshTokenRepository


class JwtService:
    access_token_class = AccessToken
    refresh_token_class = RefreshToken

    def __init__(self) -> None:
        self.rt_repo = RefreshTokenRepository()

    @overload
    def verify_jwt(self, token: str, token_type: Literal["access"]) -> AccessToken: ...

    @overload
    def verify_jwt(self, token: str, token_type: Literal["refresh"]) -> RefreshToken: ...

    def verify_jwt(self, token: str, token_type: Literal["access", "refresh"]) -> AccessToken | RefreshToken:
        token_class: type[AccessToken | RefreshToken] = (
            self.access_token_class if token_type == "access" else self.refresh_token_class
        )
        code = "TOKEN_EXPIRED" if token_type == "access" else "REFRESH_INVALID"
        try:
            verified = token_class(token=token)
        except ExpiredTokenError as err:
            raise AppError(401, code, "토큰이 만료되었습니다.") from err
        except TokenError as err:
            raise AppError(
                401, "INVALID_TOKEN" if token_type == "access" else code, "유효하지 않은 토큰입니다."
            ) from err
        if verified.payload.get("type") != token_type:
            raise AppError(401, "INVALID_TOKEN", "유효하지 않은 토큰입니다.")
        return verified

    async def issue_jwt_pair(self, user: User) -> dict[str, AccessToken | RefreshToken]:
        """Refresh Token은 jti를 DB에 남겨 로그아웃 시 폐기할 수 있게 한다."""
        rt = self.refresh_token_class.for_user(user)
        await self.rt_repo.create(
            user_id=user.id, jti=rt.payload["jti"], expires_at=datetime.fromtimestamp(rt.payload["exp"], tz=UTC)
        )
        return {"access_token": rt.access_token, "refresh_token": rt}

    async def refresh_access_token(self, refresh_token: str | None) -> AccessToken:
        if not refresh_token:
            raise AppError(401, "REFRESH_INVALID", "리프레시 토큰이 없거나 만료·폐기되었습니다.")
        rt = self.verify_jwt(refresh_token, "refresh")
        stored = await self.rt_repo.get_active(rt.payload["jti"], datetime.now(UTC))
        if stored is None:
            raise AppError(401, "REFRESH_INVALID", "리프레시 토큰이 없거나 만료·폐기되었습니다.")
        user = await User.get_or_none(id=rt.payload["user_id"], is_active=True)
        if user is None:
            raise AppError(401, "REFRESH_INVALID", "리프레시 토큰이 없거나 만료·폐기되었습니다.")
        return rt.access_token

    async def revoke(self, refresh_token: str | None) -> None:
        """로그아웃: Access Token이 만료돼도 동작해야 하므로 Refresh Token만 본다. 서명은 확인하고 만료는 무시."""
        if not refresh_token:
            raise AppError(401, "REFRESH_INVALID", "리프레시 토큰이 없습니다.")
        try:
            payload = pyjwt.decode(
                refresh_token,
                token_backend.prepared_signing_key,
                algorithms=[token_backend.algorithm],
                options={"verify_exp": False},
            )
            if payload.get("type") != "refresh":
                raise KeyError("type")
            jti = payload["jti"]
        except (pyjwt.PyJWTError, KeyError) as err:
            raise AppError(401, "REFRESH_INVALID", "유효하지 않은 리프레시 토큰입니다.") from err
        await self.rt_repo.revoke(jti, datetime.now(UTC))
