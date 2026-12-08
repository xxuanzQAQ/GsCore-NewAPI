"""看板数据模型（纯数据，不依赖框架）。"""

from datetime import datetime
from dataclasses import dataclass


@dataclass(frozen=True)
class QuotaRow:
    """``/api/data`` 的一行：某模型在某小时的消耗汇总。"""

    username: str
    model: str
    created_at: int
    count: int
    quota: int
    tokens: int


@dataclass(frozen=True)
class UserQuota:
    """``/api/data/users`` 的一行：某个用户在某个时间桶的消耗汇总。"""

    username: str
    quota: int
    count: int
    tokens: int


@dataclass(frozen=True)
class TimeWindow:
    start: datetime
    end: datetime
    days: int


@dataclass(frozen=True)
class Currency:
    """New API 的额度显示规则。

    ``tokens=True`` 时按原始额度（token 单位）展示；否则
    ``额度 / per_unit * rate`` 为显示金额，``symbol`` 为货币符号。
    """

    per_unit: float
    symbol: str
    rate: float
    tokens: bool


@dataclass(frozen=True)
class Account:
    username: str
    display_name: str
    role: int
    quota: int
    used_quota: int
    request_count: int


@dataclass(frozen=True)
class DashboardData:
    account: Account
    currency: Currency
    window: TimeWindow
    rows: list[QuotaRow]
    users: list[UserQuota]
    users_error: str | None
    ranking_enabled: bool
    scope: str
    fetched_at: datetime
    base_url: str
