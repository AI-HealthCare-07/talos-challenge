from tortoise import fields

from app.models.base import TimestampModel
from app.models.enums import Disease, Gender, GoalLevel

__all__ = ["Gender", "RefreshToken", "User", "UserGoal"]


class User(TimestampModel):
    """REQ-USER-001~008. 가입 입력은 이메일·비밀번호·닉네임·동의만. 탈퇴 = 행 DELETE(하드 삭제)"""

    id = fields.BigIntField(primary_key=True)
    email = fields.CharField(max_length=100, unique=True)
    hashed_password = fields.CharField(max_length=128)
    nickname = fields.CharField(max_length=20)
    height_cm = fields.DecimalField(max_digits=5, decimal_places=1, null=True)
    is_active = fields.BooleanField(default=True)
    is_admin = fields.BooleanField(default=False)
    failed_login_count = fields.SmallIntField(default=0)
    locked_until = fields.DatetimeField(null=True)
    last_login = fields.DatetimeField(null=True)
    terms_agreed_at = fields.DatetimeField()
    health_data_agreed_at = fields.DatetimeField()
    model_training_agreed_at = fields.DatetimeField(null=True)

    class Meta:
        table = "users"

    @property
    def agree_model_training(self) -> bool:
        return self.model_training_agreed_at is not None


class RefreshToken(TimestampModel):
    """REQ-USER-003·004. 로그아웃하면 revoked_at 기록"""

    id = fields.BigIntField(primary_key=True)
    user: fields.ForeignKeyRelation[User] = fields.ForeignKeyField(
        "models.User", related_name="refresh_tokens", on_delete=fields.CASCADE
    )
    jti = fields.CharField(max_length=64, unique=True)
    expires_at = fields.DatetimeField()
    revoked_at = fields.DatetimeField(null=True)

    class Meta:
        table = "refresh_tokens"


class UserGoal(TimestampModel):
    """REQ-PRED-007 질환별 목표 위험 단계 1개(덮어쓰기)"""

    id = fields.BigIntField(primary_key=True)
    user: fields.ForeignKeyRelation[User] = fields.ForeignKeyField(
        "models.User", related_name="goals", on_delete=fields.CASCADE
    )
    disease = fields.CharEnumField(Disease, max_length=12)
    target_level = fields.CharEnumField(GoalLevel, max_length=6)

    class Meta:
        table = "user_goals"
        unique_together = (("user", "disease"),)
