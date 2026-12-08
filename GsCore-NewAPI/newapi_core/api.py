"""NewAPI HTTP 客户端与数据抓取。"""

import asyncio
from datetime import time, datetime, timedelta
from zoneinfo import ZoneInfo
from dataclasses import dataclass

import httpx

from .models import Account, Currency, QuotaRow, UserQuota, TimeWindow, DashboardData

TZ = ZoneInfo("Asia/Shanghai")
DEFAULT_QUOTA_PER_UNIT = 500000.0
PERSONAL_MAX_DAYS = 30


class NewAPIError(Exception):
    """New API 返回失败，或响应结构与预期不符。"""


@dataclass(frozen=True)
class NewAPIOptions:
    base_url: str
    access_token: str
    admin_user_id: int
    timeout: float
    days: int
    show_user_ranking: bool


def _object(value: object, label: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise NewAPIError(f"{label} 应为 JSON 对象")
    return value


def _field(obj: dict[str, object], key: str, label: str) -> object:
    if key not in obj:
        raise NewAPIError(f"{label} 缺少字段 {key}")
    return obj[key]


def _int_field(obj: dict[str, object], key: str, label: str) -> int:
    value = _field(obj, key, label)
    if isinstance(value, bool):
        raise NewAPIError(f"{label}.{key} 不是整数")
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    raise NewAPIError(f"{label}.{key} 不是整数")


def _str_field(obj: dict[str, object], key: str, label: str, default: str = "") -> str:
    if key not in obj:
        return default
    value = obj[key]
    if not isinstance(value, str):
        raise NewAPIError(f"{label}.{key} 不是字符串")
    return value


def _number_field(obj: dict[str, object], key: str, label: str, default: float) -> float:
    if key not in obj:
        return default
    value = obj[key]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise NewAPIError(f"{label}.{key} 不是数字")
    return float(value)


def _bool_field(obj: dict[str, object], key: str, label: str, default: bool) -> bool:
    if key not in obj:
        return default
    value = obj[key]
    if not isinstance(value, bool):
        raise NewAPIError(f"{label}.{key} 不是布尔值")
    return value


def _message(obj: dict[str, object], fallback: str) -> str:
    if "message" in obj:
        message = obj["message"]
        if isinstance(message, str) and message.strip():
            return message.strip()
    return fallback


def _parse_account(value: object) -> Account:
    obj = _object(value, "/api/user/self")
    username = _str_field(obj, "username", "/api/user/self")
    display_name = _str_field(obj, "display_name", "/api/user/self")
    return Account(
        username=username,
        display_name=display_name or username,
        role=_int_field(obj, "role", "/api/user/self"),
        quota=_int_field(obj, "quota", "/api/user/self"),
        used_quota=_int_field(obj, "used_quota", "/api/user/self"),
        request_count=_int_field(obj, "request_count", "/api/user/self"),
    )


def _parse_currency(value: object) -> Currency:
    obj = _object(value, "/api/status")
    per_unit = _number_field(obj, "quota_per_unit", "/api/status", DEFAULT_QUOTA_PER_UNIT)
    if per_unit <= 0:
        per_unit = DEFAULT_QUOTA_PER_UNIT
    display_in_currency = _bool_field(obj, "display_in_currency", "/api/status", True)
    display_type = _str_field(obj, "quota_display_type", "/api/status", "USD")
    if not display_in_currency or display_type == "TOKENS":
        return Currency(per_unit=per_unit, symbol="", rate=1.0, tokens=True)
    if display_type == "CNY":
        rate = _number_field(obj, "usd_exchange_rate", "/api/status", 1.0)
        return Currency(per_unit=per_unit, symbol="¥", rate=rate if rate > 0 else 1.0, tokens=False)
    if display_type == "CUSTOM":
        rate = _number_field(obj, "custom_currency_exchange_rate", "/api/status", 1.0)
        symbol = _str_field(obj, "custom_currency_symbol", "/api/status", "¤") or "¤"
        return Currency(per_unit=per_unit, symbol=symbol, rate=rate if rate > 0 else 1.0, tokens=False)
    return Currency(per_unit=per_unit, symbol="$", rate=1.0, tokens=False)


def _parse_rows(value: object) -> list[QuotaRow]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise NewAPIError("/api/data 返回的数据不是数组")
    rows: list[QuotaRow] = []
    for item in value:
        obj = _object(item, "/api/data 条目")
        model = _str_field(obj, "model_name", "/api/data 条目")
        rows.append(
            QuotaRow(
                username=_str_field(obj, "username", "/api/data 条目", ""),
                model=model or "未知模型",
                created_at=_int_field(obj, "created_at", "/api/data 条目"),
                count=_int_field(obj, "count", "/api/data 条目"),
                quota=_int_field(obj, "quota", "/api/data 条目"),
                tokens=_int_field(obj, "token_used", "/api/data 条目"),
            )
        )
    return rows


def _parse_users(value: object) -> list[UserQuota]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise NewAPIError("/api/data/users 返回的数据不是数组")
    users: list[UserQuota] = []
    for item in value:
        obj = _object(item, "/api/data/users 条目")
        username = _str_field(obj, "username", "/api/data/users 条目")
        users.append(
            UserQuota(
                username=username or "未知用户",
                quota=_int_field(obj, "quota", "/api/data/users 条目"),
                count=_int_field(obj, "count", "/api/data/users 条目"),
                tokens=_int_field(obj, "token_used", "/api/data/users 条目"),
            )
        )
    return users


def _headers(options: NewAPIOptions) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {options.access_token}",
        "New-Api-User": str(options.admin_user_id),
        "Accept": "application/json",
        "User-Agent": "GsCore-NewAPI-Dashboard/1.0",
    }


def _http_error(status_code: int, body: str) -> NewAPIError:
    text = body.strip().replace("\n", " ")
    if len(text) > 160:
        text = f"{text[:160]}…"
    if not text:
        return NewAPIError(f"New API 返回 HTTP {status_code}")
    return NewAPIError(f"New API 返回 HTTP {status_code}：{text}")


async def _request(
    client: httpx.AsyncClient,
    options: NewAPIOptions,
    path: str,
    params: dict[str, int],
) -> object:
    response = await client.get(f"{options.base_url}{path}", params=params)
    if response.status_code >= 400:
        raise _http_error(response.status_code, response.text)
    try:
        payload = response.json()
    except ValueError as error:
        raise NewAPIError(f"{path} 返回的不是 JSON") from error
    obj = _object(payload, path)
    success = obj["success"] if "success" in obj else True
    if success is not True:
        raise NewAPIError(_message(obj, f"{path} 请求失败"))
    return _field(obj, "data", path)


async def verify_token(base_url: str, token: str, newapi_uid: int, timeout: float) -> Account:
    """校验用户令牌与 New-Api-User 是否匹配，通过则返回该账号。"""
    options = NewAPIOptions(
        base_url=base_url,
        access_token=token,
        admin_user_id=newapi_uid,
        timeout=timeout,
        days=1,
        show_user_ranking=False,
    )
    async with httpx.AsyncClient(
        timeout=options.timeout,
        trust_env=False,
        headers=_headers(options),
    ) as client:
        raw = await _request(client, options, "/api/user/self", {})
    return _parse_account(raw)


async def fetch_dashboard(options: NewAPIOptions, personal_uid: int | None = None) -> DashboardData:
    """并行拉取账号、站点设置与消耗数据，拼成一次看板快照。

    ``personal_uid`` 非空时走 ``/api/data/self``（个人令牌只能读取自己的数据），
    否则走管理员的 ``/api/data`` 与 ``/api/data/users``。
    """
    now = datetime.now(TZ)
    start = datetime.combine((now - timedelta(days=options.days - 1)).date(), time.min, tzinfo=TZ)
    params = {
        "start_timestamp": int(start.timestamp()),
        "end_timestamp": int(now.timestamp()),
    }
    personal = personal_uid is not None
    rows_path = "/api/data/self" if personal else "/api/data/"
    async with httpx.AsyncClient(
        timeout=options.timeout,
        trust_env=False,
        headers=_headers(options),
    ) as client:
        account_raw, status_raw, rows_raw = await asyncio.gather(
            _request(client, options, "/api/user/self", {}),
            _request(client, options, "/api/status", {}),
            _request(client, options, rows_path, params),
        )
        users_raw: object = None
        users_error: str | None = None
        if options.show_user_ranking and not personal:
            try:
                users_raw = await _request(client, options, "/api/data/users", params)
            except NewAPIError as error:
                users_error = str(error)

    users = _parse_users(users_raw)
    users.sort(key=lambda item: item.quota, reverse=True)
    return DashboardData(
        account=_parse_account(account_raw),
        currency=_parse_currency(status_raw),
        window=TimeWindow(start=start, end=now, days=options.days),
        rows=_parse_rows(rows_raw),
        users=users,
        users_error=users_error,
        ranking_enabled=options.show_user_ranking and not personal,
        scope="personal" if personal else "global",
        fetched_at=datetime.now(TZ),
        base_url=options.base_url,
    )


__all__ = [
    "PERSONAL_MAX_DAYS",
    "TZ",
    "NewAPIError",
    "NewAPIOptions",
    "fetch_dashboard",
    "verify_token",
]
