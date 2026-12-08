"""看板聚合与渲染的离线单测（不访问真实 New API）。"""

import asyncio
from datetime import time, datetime, timedelta

from gsnewapi.newapi_core import (
    TZ,
    Account,
    Currency,
    QuotaRow,
    UserQuota,
    TimeWindow,
    DashboardData,
    build_stats,
)
from gsnewapi.newapi_dashboard.render import render_dashboard, build_dashboard_image


def _window() -> TimeWindow:
    now = datetime.now(TZ)
    start = datetime.combine((now - timedelta(days=6)).date(), time.min, tzinfo=TZ)
    return TimeWindow(start=start, end=now, days=7)


def _data(
    rows: list[QuotaRow],
    users: list[UserQuota],
    currency: Currency | None = None,
    ranking_enabled: bool = True,
    scope: str = "global",
) -> DashboardData:
    now = datetime.now(TZ)
    return DashboardData(
        scope=scope,
        account=Account(
            username="tester",
            display_name="Tester",
            role=100,
            quota=100_000_000,
            used_quota=50_000_000,
            request_count=1234,
        ),
        currency=currency or Currency(per_unit=500000.0, symbol="¥", rate=1.0, tokens=False),
        window=_window(),
        rows=rows,
        users=users,
        users_error=None,
        ranking_enabled=ranking_enabled,
        fetched_at=now,
        base_url="http://127.0.0.1:3000",
    )


def _rows() -> list[QuotaRow]:
    window = _window()
    base = int(window.start.timestamp())
    rows: list[QuotaRow] = []
    for day in range(7):
        for model, count, quota, tokens in (
            ("model-a", 10 + day, 100_000 * (day + 1), 2000 * (day + 1)),
            ("model-b", 5, 50_000, 1000),
        ):
            rows.append(
                QuotaRow(
                    username="alice",
                    model=model,
                    created_at=base + day * 86400,
                    count=count,
                    quota=quota,
                    tokens=tokens,
                )
            )
    return rows


def test_build_stats_buckets_days_and_totals() -> None:
    data = _data(_rows(), [])
    stats = build_stats(data)

    assert len(stats.days) == 7
    assert stats.total_quota == 3_150_000
    assert stats.total_count == 126
    assert stats.total_tokens == 63_000
    assert stats.model_quota == {"model-a": 2_800_000, "model-b": 350_000}
    assert stats.model_count == {"model-a": 91, "model-b": 35}
    assert sum(stats.day_quota.values()) == stats.total_quota


def test_build_stats_merges_user_rows() -> None:
    users = [
        UserQuota(username="bob", quota=200, count=2, tokens=20),
        UserQuota(username="alice", quota=500, count=5, tokens=50),
        UserQuota(username="bob", quota=100, count=1, tokens=10),
    ]
    stats = build_stats(_data([], users))

    assert [(item.username, item.quota, item.count, item.tokens) for item in stats.users] == [
        ("alice", 500, 5, 50),
        ("bob", 300, 3, 30),
    ]


def test_render_dashboard_image_size_and_modes() -> None:
    image = build_dashboard_image(_data(_rows(), [UserQuota("alice", 500_000, 50, 5000)]))
    assert image.size == (1100, 1620)
    assert image.mode == "RGB"


def test_render_personal_dashboard_uses_model_ranking() -> None:
    data = _data(_rows(), [], ranking_enabled=False, scope="personal")
    image = build_dashboard_image(data)
    assert image.size == (1100, 1620)
    assert image.mode == "RGB"


def test_parse_rows_accepts_missing_username() -> None:
    from gsnewapi.newapi_core.api import _parse_rows

    rows = _parse_rows(
        [
            {
                "model_name": "model-a",
                "created_at": 1,
                "count": 2,
                "quota": 3,
                "token_used": 4,
            }
        ]
    )
    assert rows[0].username == ""
    assert rows[0].model == "model-a"


def test_render_dashboard_supports_tokens_and_empty_data() -> None:
    tokens = Currency(per_unit=500000.0, symbol="", rate=1.0, tokens=True)
    image = build_dashboard_image(_data([], [], currency=tokens, ranking_enabled=False))
    assert image.size == (1100, 1620)

    payload = asyncio.run(render_dashboard(_data(_rows(), [])))
    assert payload.startswith(b"\xff\xd8")
    assert len(payload) > 10_000


def test_bind_args_and_days_parser() -> None:
    from gsnewapi.newapi_dashboard.commands import _parse_days, _split_bind_args

    token = "a" * 32
    assert _split_bind_args(f"{token} 2") == (2, token)
    assert _split_bind_args(f"2 {token}") == (2, token)
    assert _split_bind_args(token) is None
    assert _split_bind_args(f"{token} 0") is None
    assert _split_bind_args("short 2") is None
    assert _parse_days("", 7) == 7
    assert _parse_days("30天", 7) == 30
    assert _parse_days("0", 7) is None
    assert _parse_days("abc", 7) is None
