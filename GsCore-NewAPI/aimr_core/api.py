"""OpenAI 兼容接口客户端：令牌校验与模型列表。

只调用 ``/models``，不打印地址与密钥；错误信息会脱敏后给用户。
"""

from __future__ import annotations

import httpx

from .common import AimrError, join_api_url
from .settings import Settings

MODEL_LIST_PATH = "models"


class AimrApiError(AimrError):
    """接口返回的错误，消息可直接展示给用户。"""


def _collect_model_ids(payload: object) -> list[str]:
    if not isinstance(payload, dict):
        raise AimrApiError("接口返回的不是 JSON 对象。")
    raw = payload["data"] if "data" in payload else payload["models"] if "models" in payload else []
    if not isinstance(raw, list):
        raise AimrApiError("接口返回的模型列表格式不正确。")
    result: list[str] = []
    seen: set[str] = set()
    for item in raw:
        model_id = ""
        if isinstance(item, dict) and "id" in item:
            value = item["id"]
            model_id = value.strip() if isinstance(value, str) else ""
        elif isinstance(item, str):
            model_id = item.strip()
        if model_id and model_id not in seen:
            seen.add(model_id)
            result.append(model_id)
    return result


async def fetch_models(settings: Settings, token: str) -> list[str]:
    """用该令牌拉取可用模型；令牌无效或接口不可达时抛 AimrApiError。"""
    url = join_api_url(settings.api_base_url, MODEL_LIST_PATH)
    headers = {"Authorization": f"Bearer {token}"}
    try:
        async with httpx.AsyncClient(timeout=settings.request_timeout) as client:
            response = await client.get(url, headers=headers)
    except httpx.HTTPError as exc:
        raise AimrApiError("连接接口失败，请确认网页控制台里的 API 地址可用。") from exc

    if response.status_code in (401, 403):
        raise AimrApiError("令牌无效或已过期，请检查后重新绑定。")
    if response.status_code == 404:
        raise AimrApiError("接口地址不对，API 地址需要填到 /v1 为止。")
    if response.status_code == 429:
        raise AimrApiError("接口限流，请稍后再试。")
    if response.status_code >= 400:
        raise AimrApiError(f"接口返回 HTTP {response.status_code}，请稍后再试。")

    try:
        payload = response.json()
    except ValueError as exc:
        raise AimrApiError("接口返回的不是合法 JSON。") from exc
    return _collect_model_ids(payload)


def pick_default_model(settings: Settings, models: list[str]) -> str:
    preferred = settings.default_model.strip()
    if preferred:
        return preferred
    return models[0] if models else ""


__all__ = ["AimrApiError", "MODEL_LIST_PATH", "fetch_models", "pick_default_model"]
