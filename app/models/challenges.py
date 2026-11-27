from tortoise import fields

from app.models.base import TimestampModel
from app.models.enums import ChallengeCategory, ChallengeSource, DietLight, GoalType, UserChallengeStatus


class Challenge(TimestampModel):
    """REQ-CHAL-001·002 챌린지 마스터(삭제하지 않고 is_active로 숨김)"""

    id = fields.BigIntField(primary_key=True)
    title = fields.CharField(max_length=50)
    category = fields.CharEnumField(ChallengeCategory, max_length=8)
    description = fields.CharField(max_length=255, null=True)
    goal_type = fields.CharEnumField(GoalType, max_length=6)
    target_value = fields.IntField(null=True)
    unit = fields.CharField(max_length=10, null=True)
    frequency_per_week = fields.SmallIntField(default=7)
    related_factor = fields.CharField(max_length=30, null=True)
    log_field = fields.CharField(max_length=12, null=True)
    is_active = fields.BooleanField(default=True)

    class Meta:
        table = "challenges"


class UserChallenge(TimestampModel):
    """REQ-CHAL-002·004·005·006. 66일을 채우면 COMPLETED, QUIT한 챌린지는 새 행으로 다시 참여"""

    id = fields.BigIntField(primary_key=True)
    user: fields.ForeignKeyRelation = fields.ForeignKeyField(
        "models.User", related_name="user_challenges", on_delete=fields.CASCADE
    )
    challenge: fields.ForeignKeyRelation[Challenge] = fields.ForeignKeyField(
        "models.Challenge", related_name="participants", on_delete=fields.RESTRICT
    )
    source = fields.CharEnumField(ChallengeSource, max_length=11)
    status = fields.CharEnumField(UserChallengeStatus, max_length=9)
    active_flag = fields.SmallIntField(null=True)
    current_streak = fields.IntField(default=0)
    best_streak = fields.IntField(default=0)
    last_achieved_date = fields.DateField(null=True)
    started_at = fields.DatetimeField()
    ended_at = fields.DatetimeField(null=True)

    class Meta:
        table = "user_challenges"
        indexes = (("user_id", "status"),)
        unique_together = (("user", "challenge", "active_flag"),)


class DailyLog(TimestampModel):
    """REQ-LOG-001·002, REQ-DASH-002. 최근 7일까지 수정"""

    id = fields.BigIntField(primary_key=True)
    user: fields.ForeignKeyRelation = fields.ForeignKeyField(
        "models.User", related_name="daily_logs", on_delete=fields.CASCADE
    )
    log_date = fields.DateField()
    steps = fields.IntField(null=True)
    water_cups = fields.SmallIntField(null=True)
    exercise_min = fields.SmallIntField(null=True)
    diet_light = fields.CharEnumField(DietLight, max_length=6, null=True)

    class Meta:
        table = "daily_logs"
        unique_together = (("user", "log_date"),)


class ChallengeCheckin(TimestampModel):
    """REQ-CHAL-003. 직접 인증은 오늘(KST)만, 하루 1회"""

    id = fields.BigIntField(primary_key=True)
    user_challenge: fields.ForeignKeyRelation[UserChallenge] = fields.ForeignKeyField(
        "models.UserChallenge", related_name="checkins", on_delete=fields.CASCADE
    )
    checkin_date = fields.DateField()
    value = fields.IntField(null=True)
    is_achieved = fields.BooleanField()
    daily_log: fields.ForeignKeyNullableRelation[DailyLog] = fields.ForeignKeyField(
        "models.DailyLog", related_name="checkins", null=True, on_delete=fields.SET_NULL
    )

    class Meta:
        table = "challenge_checkins"
        unique_together = (("user_challenge", "checkin_date"),)


class Badge(TimestampModel):
    """REQ-CHAL-005 배지 마스터"""

    id = fields.BigIntField(primary_key=True)
    code = fields.CharField(max_length=20, unique=True)
    name = fields.CharField(max_length=30)
    streak_days = fields.IntField()

    class Meta:
        table = "badges"


class UserBadge(TimestampModel):
    """REQ-CHAL-005, REQ-DASH-003"""

    id = fields.BigIntField(primary_key=True)
    user: fields.ForeignKeyRelation = fields.ForeignKeyField(
        "models.User", related_name="badges", on_delete=fields.CASCADE
    )
    badge: fields.ForeignKeyRelation[Badge] = fields.ForeignKeyField(
        "models.Badge", related_name="owners", on_delete=fields.RESTRICT
    )
    user_challenge: fields.ForeignKeyRelation[UserChallenge] = fields.ForeignKeyField(
        "models.UserChallenge", related_name="badges", on_delete=fields.CASCADE
    )
    earned_at = fields.DatetimeField()

    class Meta:
        table = "user_badges"
        unique_together = (("user_challenge", "badge"),)
