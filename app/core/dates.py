from datetime import UTC, date, datetime, timedelta

from app.core import config


def today_kst() -> date:
    return datetime.now(UTC).astimezone(config.TIMEZONE).date()


def week_monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def kst_date(dt: datetime) -> date:
    return dt.astimezone(config.TIMEZONE).date()
