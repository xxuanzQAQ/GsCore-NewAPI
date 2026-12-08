"""NewAPI 的 HTTP 数据源。

计量来自 quota_data（小时桶）：``/api/data/`` 给「模型 × 小时」，
``/api/data/?username=`` 给「用户 × 模型 × 小时」。全站 API 限流是
360 次 / 180 秒，所以先取活跃用户，再逐个精确查询，不触碰 20 次的关键限流。
"""

import asyncio
from dataclasses import dataclass

import httpx

MAX_CONCURRENT = 4
RETRY_LIMIT = 3
RETRY_SLEEP = 6.0
TIMEOUT = 30.0


class StatsError(Exception):
    """NewAPI 不可达或返回了无法识别的数据。"""


@dataclass(frozen=True)
class HourlyCount:
    model_name: str
    created_at: int
    count: int


@dataclass(frozen=True)
class UserModelCount:
    username: str
    user_id: int
    count: int


def _payload_dict(payload: object) -> dict[str, object]:
    if not isinstance(payload, dict):
        raise StatsError("NewAPI 返回格式异常")
    result: dict[str, object] = {}
    for key, value in payload.items():
        if not isinstance(key, str):
            raise StatsError("NewAPI 返回了非字符串键")
        result[key] = value
    return result


def _require_rows(payload: dict[str, object]) -> list[object]:
    if "data" not in payload:
        raise StatsError("NewAPI 返回缺少 data 字段")
    rows = payload["data"]
    if not isinstance(rows, list):
        raise StatsError("NewAPI 返回的 data 不是数组")
    return rows


def _row_dict(row: object) -> dict[str, object]:
    if not isinstance(row, dict):
        raise StatsError("NewAPI 返回的数据行格式异常")
    result: dict[str, object] = {}
    for key, value in row.items():
        if not isinstance(key, str):
            raise StatsError("NewAPI 数据行含非字符串键")
        result[key] = value
    return result


def _int_field(row: dict[str, object], key: str) -> int:
    if key not in row:
        raise StatsError(f"NewAPI 数据缺少 {key}")
    value = row[key]
    if isinstance(value, bool) or not isinstance(value, int):
        raise StatsError(f"NewAPI 数据字段 {key} 不是整数")
    return value


def _str_field(row: dict[str, object], key: str) -> str:
    if key not in row:
        raise StatsError(f"NewAPI 数据缺少 {key}")
    value = row[key]
    if not isinstance(value, str):
        raise StatsError(f"NewAPI 数据字段 {key} 不是字符串")
    return value


def _opt_int_field(row: dict[str, object], key: str) -> int:
    if key not in row:
        return 0
    value = row[key]
    if isinstance(value, bool) or not isinstance(value, int):
        return 0
    return value


class NewApiClient:
    """一个查询周期的客户端；用完必须 ``await close()``。"""

    def __init__(self, base_url: str, token: str, user_id: int) -> None:
        headers = {"Authorization": f"Bearer {token}", "New-Api-User": str(user_id)}
        self._client = httpx.AsyncClient(base_url=base_url.rstrip("/"), headers=headers, timeout=TIMEOUT)
        self._semaphore = asyncio.Semaphore(MAX_CONCURRENT)

    async def close(self) -> None:
        await self._client.aclose()

    async def _get(self, path: str, params: dict[str, str | int]) -> dict[str, object]:
        async with self._semaphore:
            for _ in range(RETRY_LIMIT):
                response = await self._client.get(path, params=params)
                if response.status_code == 429:
                    await asyncio.sleep(RETRY_SLEEP)
                    continue
                if response.status_code == 401 or response.status_code == 403:
                    raise StatsError("访问令牌无效或没有管理员权限，请检查 NewAPI 配置")
                if response.status_code != 200:
                    raise StatsError(f"NewAPI 返回 HTTP {response.status_code}")
                payload: object = response.json()
                return _payload_dict(payload)
            raise StatsError("NewAPI 限流中，请稍后再试")

    async def hourly_counts(self, start: int, end: int) -> list[HourlyCount]:
        payload = await self._get("/api/data/", {"start_timestamp": start, "end_timestamp": end})
        return [_to_hourly(row) for row in _require_rows(payload)]

    async def active_usernames(self, start: int, end: int) -> list[str]:
        payload = await self._get("/api/data/users", {"start_timestamp": start, "end_timestamp": end})
        names: list[str] = []
        seen: set[str] = set()
        for row in _require_rows(payload):
            item = _row_dict(row)
            if "username" not in item:
                continue
            value = item["username"]
            if isinstance(value, str) and value and value not in seen:
                seen.add(value)
                names.append(value)
        return names

    async def user_counts(
        self,
        usernames: list[str],
        start: int,
        end: int,
        model: str,
    ) -> list[UserModelCount]:
        tasks = [self._one_user(name, start, end, model) for name in usernames]
        results = await asyncio.gather(*tasks)
        return [row for row in results if row.count > 0]

    async def _one_user(self, username: str, start: int, end: int, model: str) -> UserModelCount:
        payload = await self._get(
            "/api/data/",
            {"username": username, "start_timestamp": start, "end_timestamp": end},
        )
        total = 0
        user_id = 0
        for row in _require_rows(payload):
            item = _row_dict(row)
            if _str_field(item, "model_name") != model:
                continue
            created_at = _int_field(item, "created_at")
            if created_at < start or created_at >= end:
                continue
            total += _int_field(item, "count")
            user_id = _opt_int_field(item, "user_id") or user_id
        return UserModelCount(username=username, user_id=user_id, count=total)


def _to_hourly(row: object) -> HourlyCount:
    item = _row_dict(row)
    return HourlyCount(
        model_name=_str_field(item, "model_name"),
        created_at=_int_field(item, "created_at"),
        count=_int_field(item, "count"),
    )


__all__ = ["HourlyCount", "NewApiClient", "StatsError", "UserModelCount"]
