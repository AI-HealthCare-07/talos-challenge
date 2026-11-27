from datetime import date, timedelta

from app.services.streaks import daily_streaks, streaks, weekly_streaks

TODAY = date(2026, 12, 5)  # 토요일


def days(*offsets: int) -> list[date]:
    return [TODAY - timedelta(days=o) for o in offsets]


def test_daily_counts_until_yesterday_when_today_not_done() -> None:
    assert daily_streaks(days(1, 2, 3, 4, 5), TODAY) == (5, 5)
    assert daily_streaks(days(0, 1, 2, 3, 4, 5), TODAY) == (6, 6)


def test_daily_break_resets_current_but_keeps_best() -> None:
    assert daily_streaks(days(0, 1, 5, 6, 7, 8), TODAY) == (2, 4)
    assert daily_streaks(days(2, 3), TODAY) == (0, 2)
    assert daily_streaks([], TODAY) == (0, 0)


def test_weekly_counts_full_weeks() -> None:
    # 시연: 주 3회 운동 — 지난주 3회, 이번 주 3회 → 2주 연속
    last_week = [date(2026, 11, 24), date(2026, 11, 26), date(2026, 11, 28)]
    this_week = [date(2026, 12, 1), date(2026, 12, 3), date(2026, 12, 5)]
    assert weekly_streaks(last_week + this_week, TODAY, 3) == (2, 2)
    # 이번 주 아직 2회 → 지난주까지 1주
    assert weekly_streaks(last_week + this_week[:2], TODAY, 3) == (1, 1)
    assert streaks(last_week + this_week, TODAY, 3)[2] == "WEEK"
    assert streaks(days(0), TODAY, 7) == (1, 1, "DAY")
