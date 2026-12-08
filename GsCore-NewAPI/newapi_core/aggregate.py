"""把 New API 的按小时消耗聚合成看板需要的日维度与模型维度。"""

from datetime import date, datetime, timedelta
from dataclasses import dataclass

from .api import TZ
from .models import UserQuota, DashboardData


@dataclass(frozen=True)
class DashboardStats:
    days: list[date]
    day_quota: dict[date, int]
    day_model_quota: dict[date, dict[str, int]]
    model_quota: dict[str, int]
    model_count: dict[str, int]
    total_quota: int
    total_count: int
    total_tokens: int
    users: list[UserQuota]


def build_stats(data: DashboardData) -> DashboardStats:
    start_day = data.window.start.date()
    end_day = datetime.fromtimestamp(data.window.end.timestamp(), TZ).date()
    day_count = (end_day - start_day).days + 1
    days = [start_day + timedelta(days=offset) for offset in range(max(day_count, 1))]
    day_set = set(days)

    day_quota: dict[date, int] = {day: 0 for day in days}
    day_model_quota: dict[date, dict[str, int]] = {day: {} for day in days}
    model_quota: dict[str, int] = {}
    model_count: dict[str, int] = {}
    total_quota = 0
    total_count = 0
    total_tokens = 0

    for row in data.rows:
        day = datetime.fromtimestamp(row.created_at, TZ).date()
        if day not in day_set:
            continue
        day_quota[day] += row.quota
        model_day = day_model_quota[day]
        model_day[row.model] = model_day[row.model] + row.quota if row.model in model_day else row.quota
        model_quota[row.model] = model_quota[row.model] + row.quota if row.model in model_quota else row.quota
        model_count[row.model] = model_count[row.model] + row.count if row.model in model_count else row.count
        total_quota += row.quota
        total_count += row.count
        total_tokens += row.tokens

    user_quota: dict[str, int] = {}
    user_count: dict[str, int] = {}
    user_tokens: dict[str, int] = {}
    for user in data.users:
        user_quota[user.username] = (
            user_quota[user.username] + user.quota if user.username in user_quota else user.quota
        )
        user_count[user.username] = (
            user_count[user.username] + user.count if user.username in user_count else user.count
        )
        user_tokens[user.username] = (
            user_tokens[user.username] + user.tokens if user.username in user_tokens else user.tokens
        )
    users = [
        UserQuota(
            username=name,
            quota=quota,
            count=user_count[name],
            tokens=user_tokens[name],
        )
        for name, quota in user_quota.items()
    ]
    users.sort(key=lambda item: item.quota, reverse=True)

    return DashboardStats(
        days=days,
        day_quota=day_quota,
        day_model_quota=day_model_quota,
        model_quota=model_quota,
        model_count=model_count,
        total_quota=total_quota,
        total_count=total_count,
        total_tokens=total_tokens,
        users=users,
    )


__all__ = ["DashboardStats", "build_stats"]
