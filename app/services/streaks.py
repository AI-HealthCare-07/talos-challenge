"""연속 달성 계산 (REQ-CHAL-005)

- 매일 챌린지(주 7회): 달성한 날이 이어진 일수. 오늘 아직 안 했으면 어제까지로 센다.
- 주 N회 챌린지: 한 주(월~일, KST)에 N번 이상 달성한 주가 이어진 주 수. 이번 주를 아직 못 채웠으면 지난주까지로 센다.
"""

from collections.abc import Iterable
from datetime import date, timedelta

from app.core.dates import week_monday


def daily_streaks(achieved: Iterable[date], today: date) -> tuple[int, int]:
    days = set(achieved)
    if not days:
        return 0, 0
    # 현재 연속
    cursor = today if today in days else today - timedelta(days=1)
    current = 0
    while cursor in days:
        current += 1
        cursor -= timedelta(days=1)
    # 최고 연속
    best = run = 0
    prev: date | None = None
    for d in sorted(days):
        run = run + 1 if prev is not None and d - prev == timedelta(days=1) else 1
        best = max(best, run)
        prev = d
    return current, max(best, current)


def weekly_streaks(achieved: Iterable[date], today: date, per_week: int) -> tuple[int, int]:
    counts: dict[date, int] = {}
    for d in achieved:
        counts[week_monday(d)] = counts.get(week_monday(d), 0) + 1
    full = {w for w, n in counts.items() if n >= per_week}
    if not full:
        return 0, 0
    this_week = week_monday(today)
    cursor = this_week if this_week in full else this_week - timedelta(days=7)
    current = 0
    while cursor in full:
        current += 1
        cursor -= timedelta(days=7)
    best = run = 0
    prev: date | None = None
    for w in sorted(full):
        run = run + 1 if prev is not None and w - prev == timedelta(days=7) else 1
        best = max(best, run)
        prev = w
    return current, max(best, current)


def streaks(achieved: Iterable[date], today: date, per_week: int) -> tuple[int, int, str]:
    if per_week >= 7:
        cur, best = daily_streaks(achieved, today)
        return cur, best, "DAY"
    cur, best = weekly_streaks(achieved, today, per_week)
    return cur, best, "WEEK"
