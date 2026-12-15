from datetime import UTC, datetime, timedelta

from tortoise.transactions import in_transaction

from app.core import config
from app.core.errors import AppError
from app.core.jwt.tokens import AccessToken, RefreshToken
from app.core.utils.security import hash_password_async, verify_password_async
from app.dtos.auth import LoginRequest, SignUpRequest
from app.models.users import User
from app.repositories.user_repository import UserRepository
from app.services.jwt import JwtService

INVALID_CREDENTIALS = "이메일 또는 비밀번호가 올바르지 않습니다."


class AuthService:
    def __init__(self) -> None:
        self.user_repo = UserRepository()
        self.jwt_service = JwtService()

    async def is_email_available(self, email: str) -> bool:
        return not await self.user_repo.exists_by_email(email.lower())

    async def signup(self, data: SignUpRequest) -> tuple[User, dict[str, AccessToken | RefreshToken]]:
        """가입 즉시 로그인 상태(토큰 발급) → 이어서 POST /surveys (REQ-USER-001)"""
        email = str(data.email).lower()
        if await self.user_repo.exists_by_email(email):
            raise AppError(409, "EMAIL_DUPLICATED", "이미 가입된 이메일이에요.", "email")
        now = datetime.now(UTC)
        hashed = await hash_password_async(data.password)  # 트랜잭션 밖에서 계산(DB 연결을 오래 잡지 않음)
        async with in_transaction():
            user = await self.user_repo.create_user(
                email=email,
                hashed_password=hashed,
                nickname=data.nickname,
                terms_agreed_at=now,
                health_data_agreed_at=now,
                model_training_agreed_at=now if data.agree_model_training else None,
                last_login=now,
            )
            tokens = await self.jwt_service.issue_jwt_pair(user)
        return user, tokens

    async def login(self, data: LoginRequest) -> dict[str, AccessToken | RefreshToken]:
        """5회 연속 실패 시 10분 잠금 (REQ-USER-007)"""
        now = datetime.now(UTC)
        user = await self.user_repo.get_user_by_email(str(data.email).lower())
        if user is None:
            raise AppError(401, "INVALID_CREDENTIALS", INVALID_CREDENTIALS)
        if user.locked_until and user.locked_until > now:
            raise AppError(
                423,
                "LOGIN_LOCKED",
                f"로그인 {config.LOGIN_MAX_FAILURES}회 실패로 {config.LOGIN_LOCK_MINUTES}분간 로그인이 제한됩니다.",
            )
        if not await verify_password_async(data.password, user.hashed_password):
            count = user.failed_login_count + 1
            if count >= config.LOGIN_MAX_FAILURES:
                await self.user_repo.update_fields(
                    user, failed_login_count=0, locked_until=now + timedelta(minutes=config.LOGIN_LOCK_MINUTES)
                )
                raise AppError(
                    423,
                    "LOGIN_LOCKED",
                    f"로그인 {config.LOGIN_MAX_FAILURES}회 실패로 {config.LOGIN_LOCK_MINUTES}분간 로그인이 제한됩니다.",
                )
            await self.user_repo.update_fields(user, failed_login_count=count)
            raise AppError(401, "INVALID_CREDENTIALS", f"{INVALID_CREDENTIALS} ({count}/{config.LOGIN_MAX_FAILURES}회)")
        if not user.is_active:
            raise AppError(423, "ACCOUNT_DISABLED", "이용이 정지된 계정입니다.")
        await self.user_repo.update_fields(user, failed_login_count=0, locked_until=None, last_login=now)
        return await self.jwt_service.issue_jwt_pair(user)
