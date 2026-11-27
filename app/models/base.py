from tortoise import fields, models


class TimestampModel(models.Model):
    """모든 테이블 공통: created_at, updated_at (OZ 템플릿 규칙)"""

    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        abstract = True
