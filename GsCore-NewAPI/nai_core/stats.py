"""把 NewAPI 的小时桶聚合换算成四段次数与用户排行。"""

import asyncio
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from dataclasses import dataclass

from .api import StatsError, HourlyCount, NewApiClient


@dataclass(frozen=True)
class WindowCount:
    label: str
    count: int


@dataclass(frozen=True)
class UserCall:
    username: str
    user_id: int
    count: int


@dataclass(frozen=True)
class CallStats:
    model: str
    windows: tuple[WindowCount, ...]
    rank_days: int
    users: tuple[UserCall, ...]
    generated_at: datetime


def _timestamp(moment: datetime) -> int:
    return int(moment.timestamp())


def window_ranges(now: datetime) -> dict[str, tuple[int, int]]:
    """四个自然日窗口，区间左闭右开。"""
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    now_ts = _timestamp(now)
    return {
        "today": (_timestamp(midnight), now_ts),
        "yesterday": (_timestamp(midnight - timedelta(days=1)), _timestamp(midnight)),
        "d7": (_timestamp(midnight - timedelta(days=6)), now_ts),
        "d30": (_timestamp(midnight - timedelta(days=29)), now_ts),
    }


def sum_window(hourly: list[HourlyCount], model: str, start: int, end: int) -> int:
    return sum(item.count for item in hourly if item.model_name == model and start <= item.created_at < end)


async def load_stats(
    base_url: str,
    token: str,
    user_id: int,
    model: str,
    rank_days: int,
    timezone: ZoneInfo,
    now: datetime | None = None,
) -> CallStats:
    moment = now if now is not None else datetime.now(timezone)
    ranges = window_ranges(moment)
    midnight = moment.replace(hour=0, minute=0, second=0, microsecond=0)
    rank_start = _timestamp(midnight - timedelta(days=rank_days - 1))
    rank_end = _timestamp(moment)

    client = NewApiClient(base_url, token, user_id)
    try:
        hourly, active = await asyncio.gather(
            client.hourly_counts(ranges["d30"][0], ranges["d30"][1]),
            client.active_usernames(rank_start, rank_end),
        )
        users = await client.user_counts(active, rank_start, rank_end, model)
    finally:
        await client.close()

    windows = (
        WindowCount("今天", sum_window(hourly, model, *ranges["today"])),
        WindowCount("昨天", sum_window(hourly, model, *ranges["yesterday"])),
        WindowCount("近 7 天", sum_window(hourly, model, *ranges["d7"])),
        WindowCount("近 30 天", sum_window(hourly, model, *ranges["d30"])),
    )
    ranked = sorted(users, key=lambda item: (-item.count, item.username))
    return CallStats(
        model=model,
        windows=windows,
        rank_days=rank_days,
        users=tuple(UserCall(item.username, item.user_id, item.count) for item in ranked),
        generated_at=moment,
    )


__all__ = [
    "CallStats",
    "StatsError",
    "UserCall",
    "WindowCount",
    "load_stats",
    "sum_window",
    "window_ranges",
]
