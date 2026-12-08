"""共享常量、错误类型与脱敏小工具。"""

from __future__ import annotations

import hashlib
from urllib.parse import urlparse

DEFAULT_API_BASE_URL = "http://192.168.101.111:3000/v1"

PLUGIN_NAME = "AiTokenRouter"

MAX_TOKEN_LENGTH = 200
MIN_TOKEN_LENGTH = 8


class AimrError(RuntimeError):
    """可以直接展示给用户的错误。"""


class ParamError(ValueError):
    """用户填写的参数不合法。"""


def normalize_token(raw: str) -> str:
    token = str(raw or "").strip()
    if token.lower().startswith("bearer "):
        token = token[7:].strip()
    if not token:
        raise ParamError("密钥不能为空。")
    if len(token) < MIN_TOKEN_LENGTH or len(token) > MAX_TOKEN_LENGTH:
        raise ParamError("密钥长度不合法。")
    if any(char.isspace() for char in token):
        raise ParamError("密钥中不能包含空格。")
    return token


def mask_key(token: str) -> str:
    value = str(token or "").strip()
    if value.lower().startswith("sk-"):
        value = value[3:]
    if len(value) <= 4:
        return "****"
    return f"****{value[-4:]}"


def token_fingerprint(token: str) -> str:
    return hashlib.sha256(str(token).encode("utf-8")).hexdigest()[:24]


def normalize_api_base(value: str) -> str:
    """把配置里的接口地址收敛成 OpenAI 兼容根地址（以 /v1 结尾）。"""
    base = str(value or "").strip().rstrip("/")
    if not base:
        base = DEFAULT_API_BASE_URL
    parsed = urlparse(base)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ParamError("API 地址必须以 http:// 或 https:// 开头，并且包含主机名。")
    if not base.endswith("/v1"):
        base = f"{base}/v1"
    return base


def join_api_url(base_url: str, path: str) -> str:
    base = str(base_url or "").strip().rstrip("/")
    return f"{base}/{path.lstrip('/')}"


def account_label(bot_id: str, bot_self_id: str) -> str:
    """一个机器人账号的唯一标签：适配器平台 + 机器人账号。"""
    return f"{bot_id or 'Bot'}:{bot_self_id or '0'}"


def scope_id(bot_id: str, bot_self_id: str, group_id: str | None, user_id: str) -> str:
    """会话模型的作用域；私聊按人，群聊按群，且区分是哪一个 bot 账号。"""
    account = account_label(bot_id, bot_self_id)
    if group_id:
        return f"group:{account}:{group_id}"
    return f"private:{account}:{user_id}"


def is_master(user_pm: int) -> bool:
    return int(user_pm) == 0


__all__ = [
    "DEFAULT_API_BASE_URL",
    "MAX_TOKEN_LENGTH",
    "MIN_TOKEN_LENGTH",
    "PLUGIN_NAME",
    "AimrError",
    "ParamError",
    "account_label",
    "is_master",
    "join_api_url",
    "mask_key",
    "normalize_api_base",
    "normalize_token",
    "scope_id",
    "token_fingerprint",
]
