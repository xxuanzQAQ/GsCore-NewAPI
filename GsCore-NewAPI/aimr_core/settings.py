"""配置读取与归一。"""

from __future__ import annotations

from dataclasses import dataclass

from .common import DEFAULT_API_BASE_URL, ParamError, normalize_api_base
from ..aimr_config import CONFIG


@dataclass(frozen=True)
class Settings:
    api_base_url: str
    request_timeout: int
    default_model: str
    max_models: int


def _text(key: str, fallback: str = "") -> str:
    value = CONFIG.get_config(key).data
    return value if isinstance(value, str) else fallback


def _number(key: str, fallback: int) -> int:
    value = CONFIG.get_config(key).data
    if isinstance(value, bool) or not isinstance(value, int):
        return fallback
    return value


def load_settings() -> Settings:
    raw_base = _text("api_base_url").strip()
    try:
        api_base_url = normalize_api_base(raw_base)
    except ParamError:
        # 配置写错时回落到默认地址；绑定校验会明确报连接失败，不静默用错地址。
        api_base_url = DEFAULT_API_BASE_URL
    return Settings(
        api_base_url=api_base_url,
        request_timeout=max(_number("request_timeout", 30), 1),
        default_model=_text("default_model").strip(),
        max_models=max(_number("max_models", 40), 1),
    )


__all__ = ["Settings", "load_settings"]
