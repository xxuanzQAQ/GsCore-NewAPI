"""离线单测：时间窗口、窗口求和、JSON 守卫、文本格式与渲染，不连网络。"""

from datetime import datetime
from zoneinfo import ZoneInfo

from gsnewapi.nai_core.api import StatsError, HourlyCount, _payload_dict
from gsnewapi.nai_core.stats import UserCall, CallStats, WindowCount, sum_window, window_ranges
from gsnewapi.nai_core.format import format_stats

TZ = ZoneInfo("Asia/Shanghai")
MODEL = "nai-diffusion-5-full"


def test_window_ranges_split_by_natural_day() -> None:
    now = datetime(2026, 11, 18, 9, 30, tzinfo=TZ)
    ranges = window_ranges(now)
    midnight = int(datetime(2026, 11, 18, tzinfo=TZ).timestamp())
    assert ranges["today"] == (midnight, int(now.timestamp()))
    assert ranges["yesterday"] == (midnight - 86400, midnight)
    assert ranges["d7"][0] == int(datetime(2026, 11, 12, tzinfo=TZ).timestamp())
    assert ranges["d30"][0] == int(datetime(2026, 10, 20, tzinfo=TZ).timestamp())
    assert ranges["d30"][1] == int(now.timestamp())


def test_sum_window_filters_model_and_bounds() -> None:
    rows = [
        HourlyCount(MODEL, 100, 3),
        HourlyCount("gpt-4", 100, 50),
        HourlyCount(MODEL, 200, 5),
        HourlyCount(MODEL, 300, 7),
    ]
    assert sum_window(rows, MODEL, 100, 300) == 8
    assert sum_window(rows, MODEL, 300, 400) == 7
    assert sum_window(rows, "missing-model", 0, 1000) == 0


def test_payload_dict_rejects_non_object() -> None:
    assert _payload_dict({"success": True}) == {"success": True}
    try:
        _payload_dict([1, 2])
    except StatsError:
        return
    raise AssertionError("非对象 payload 应该抛 StatsError")


def _stats(users: tuple[UserCall, ...]) -> CallStats:
    return CallStats(
        model=MODEL,
        windows=(
            WindowCount("今天", 12),
            WindowCount("昨天", 34),
            WindowCount("近 7 天", 56),
            WindowCount("近 30 天", 78),
        ),
        rank_days=7,
        users=users,
        generated_at=datetime(2026, 11, 18, 9, 30, tzinfo=TZ),
    )


def test_format_stats_lists_windows_and_rank() -> None:
    users = (UserCall("alice", 2, 40), UserCall("bob", 3, 10))
    text = format_stats(_stats(users), 10)
    assert "今天：12 次" in text
    assert "近 30 天：78 次" in text
    assert "1. alice　40 次" in text
    assert "2. bob　10 次" in text


def test_format_stats_hides_overflow_and_handles_empty() -> None:
    users = (UserCall("alice", 2, 40), UserCall("bob", 3, 10), UserCall("carol", 4, 5))
    text = format_stats(_stats(users), 2)
    assert "其余 1 人未列出" in text
    assert "carol" not in text
    empty = format_stats(_stats(()), 10)
    assert "还没有调用记录" in empty


def test_render_build_returns_image() -> None:
    from gsnewapi.nai_core.render import _build

    users = tuple(UserCall(f"user{i}", i, 100 - i * 5) for i in range(1, 13))
    img = _build(_stats(users), 10)
    assert img.width > 0 and img.height > 0
    empty = _build(_stats(()), 10)
    assert empty.width == img.width
