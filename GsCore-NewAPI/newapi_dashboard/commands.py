"""NewAPI 看板命令：全局看板、个人看板与令牌绑定。"""

import time

import httpx

from gsuid_core.sv import SV
from gsuid_core.bot import Bot
from gsuid_core.config import core_config
from gsuid_core.models import Event

from .render import render_dashboard
from ..newapi_core import (
    PERSONAL_MAX_DAYS,
    NewAPIError,
    DashboardData,
    NewAPIOptions,
    verify_token,
    fetch_dashboard,
)
from ..newapi_config import CONFIG
from ..newapi_database import NewAPIBind, ensure_bind_table
from ..trigger_prefixes import NEWAPI_PREFIXES, fold

sv_dashboard = SV("NewAPI 看板", pm=6, area="ALL")
# 旧版本是 pm=0（仅主人），SV 权限会从 plugin_config_store 恢复旧值；这里强制改回 6。
if sv_dashboard.pm != 6 or sv_dashboard.area != "ALL":
    sv_dashboard.set(pm=6, area="ALL")

_GLOBAL_TOKEN_HINT = (
    "还没有配置 NewAPI 系统访问令牌。\n"
    "请到网页控制台 → 插件 → NewAPI →「系统访问令牌」填写，"
    "并确认「令牌所属用户 ID」与令牌账号一致；全局看板与用户排行需要管理员令牌。"
)

_PERSONAL_HINT = (
    "你还没有绑定 NewAPI 令牌。\n"
    "发送：newapi绑定 <系统访问令牌> <用户ID>\n"
    "用户 ID 在 NewAPI 控制台「个人设置」里可以看到，绑好后发送 newapi看板 查看自己的数据。"
)

_BIND_USAGE = (
    "绑定格式：newapi绑定 <系统访问令牌> <用户ID>\n"
    "例如：newapi绑定 JlM1TE7bUyqJarXxZke0g5xSqg3l9tg4 2\n"
    "令牌在 NewAPI 控制台「个人设置 → 系统访问令牌」生成，用户 ID 在同一页。"
)

_USAGE_HINT = "天数要写 1–365，比如：newapi看板 30"

_CACHE: dict[tuple[str, str, int, int, int, int], tuple[float, DashboardData]] = {}
_CACHE_LIMIT = 32


def _config_str(key: str) -> str:
    return str(CONFIG.get_config(key).data).strip()


def _config_int(key: str) -> int:
    return int(CONFIG.get_config(key).data)


def _config_bool(key: str) -> bool:
    return bool(CONFIG.get_config(key).data)


def _base_url() -> str:
    return _config_str("api_base_url").rstrip("/") or "http://127.0.0.1:3000"


def _is_master(ev: Event) -> bool:
    if ev.user_pm == 0:
        return True
    masters = core_config.get_config("masters") or []
    return str(ev.user_id) in {str(master).split(":", 1)[0] for master in masters}


def _parse_days(text: str, default: int) -> int | None:
    raw = text.strip()
    if not raw:
        return default
    digits = "".join(char for char in raw if char.isdigit())
    if not digits:
        return None
    days = int(digits)
    if days < 1 or days > 365:
        return None
    return days


def _split_bind_args(text: str) -> tuple[int, str] | None:
    parts = text.replace("\n", " ").split()
    if len(parts) != 2:
        return None
    digits = [part for part in parts if part.isdigit()]
    tokens = [part for part in parts if not part.isdigit()]
    if len(digits) != 1 or len(tokens) != 1:
        return None
    newapi_uid = int(digits[0])
    token = tokens[0]
    if newapi_uid < 1 or newapi_uid > 9_999_999:
        return None
    if len(token) < 16 or len(token) > 128:
        return None
    return newapi_uid, token


def _build_options(
    days: int,
    *,
    token: str,
    newapi_uid: int,
    global_view: bool,
) -> NewAPIOptions:
    return NewAPIOptions(
        base_url=_base_url(),
        access_token=token,
        admin_user_id=newapi_uid,
        timeout=float(_config_int("request_timeout")),
        days=days,
        show_user_ranking=_config_bool("show_user_ranking") if global_view else False,
    )


async def _load_dashboard(
    options: NewAPIOptions,
    cache_seconds: int,
    personal_uid: int | None,
) -> DashboardData:
    key = (
        options.base_url,
        options.access_token,
        options.admin_user_id,
        options.days,
        1 if options.show_user_ranking else 0,
        personal_uid or 0,
    )
    now = time.monotonic()
    if cache_seconds > 0 and key in _CACHE:
        cached_at, cached = _CACHE[key]
        if now - cached_at < cache_seconds:
            return cached
    data = await fetch_dashboard(options, personal_uid)
    if cache_seconds > 0:
        if len(_CACHE) >= _CACHE_LIMIT:
            _CACHE.clear()
        _CACHE[key] = (now, data)
    return data


async def _send_global(bot: Bot, days: int) -> None:
    options = _build_options(
        days,
        token=_config_str("access_token"),
        newapi_uid=_config_int("admin_user_id"),
        global_view=True,
    )
    try:
        data = await _load_dashboard(options, _config_int("cache_seconds"), None)
    except NewAPIError as error:
        await bot.send(f"NewAPI 查询失败：{error}")
        return
    except httpx.HTTPError as error:
        await bot.send(f"连接 NewAPI 失败：{error.__class__.__name__}")
        return
    await bot.send(await render_dashboard(data, _config_int("top_models"), _config_int("top_users")))


async def _send_personal(bot: Bot, ev: Event, days: int, explicit_days: bool) -> None:
    await ensure_bind_table()
    bind = await NewAPIBind.get_bind(ev.user_id, ev.bot_id)
    if bind is not None:
        token = bind.token
        newapi_uid = bind.newapi_uid
    elif _is_master(ev) and _config_str("access_token"):
        token = _config_str("access_token")
        newapi_uid = _config_int("admin_user_id")
    else:
        hint = _PERSONAL_HINT if _config_bool("user_bind_enabled") else "个人令牌绑定已关闭，请联系主人。"
        if _is_master(ev) and not _config_str("access_token"):
            hint = f"{_GLOBAL_TOKEN_HINT}\n\n也可以先绑定个人令牌：\n{_BIND_USAGE}"
        await bot.send(hint)
        return

    if days > PERSONAL_MAX_DAYS:
        days = PERSONAL_MAX_DAYS
        if explicit_days:
            await bot.send(f"个人令牌最多查询 {PERSONAL_MAX_DAYS} 天，已按 {PERSONAL_MAX_DAYS} 天统计。")

    options = _build_options(days, token=token, newapi_uid=newapi_uid, global_view=False)
    try:
        data = await _load_dashboard(options, _config_int("cache_seconds"), newapi_uid)
    except NewAPIError as error:
        await bot.send(f"NewAPI 查询失败：{error}\n如果账号信息有变，可发送 newapi解绑 后重新绑定。")
        return
    except httpx.HTTPError as error:
        await bot.send(f"连接 NewAPI 失败：{error.__class__.__name__}")
        return
    await bot.send(await render_dashboard(data, _config_int("top_models"), _config_int("top_users")))


@sv_dashboard.on_command(
    fold(("看板", "面板", "数据", "dashboard"), NEWAPI_PREFIXES),
    block=True,
    to_ai="""查看 NewAPI 额度与消耗看板

当用户问 NewAPI 余额、消耗、请求次数、Tokens、看板时调用；主人默认看全站，普通用户看自己。

Args:
    text: 可选统计天数，例如 "30"；"我的" 强制看个人。留空用默认天数。""",
)
async def dashboard_command(bot: Bot, ev: Event) -> None:
    text = ev.text.strip()
    personal_requested = "我的" in text or "个人" in text
    cleaned = text.replace("我的", " ").replace("个人", " ")
    explicit_days = any(char.isdigit() for char in cleaned)
    days = _parse_days(cleaned, _config_int("default_days"))
    if days is None:
        await bot.send(_USAGE_HINT)
        return

    if _is_master(ev) and not personal_requested and _config_str("access_token"):
        await _send_global(bot, days)
        return
    await _send_personal(bot, ev, days, explicit_days)


@sv_dashboard.on_command(
    fold(("我的", "个人", "我的看板"), NEWAPI_PREFIXES),
    block=True,
    to_ai="""查看自己的 NewAPI 数据看板

当用户明确要看自己的 NewAPI 额度、消耗、模型分布时调用。

Args:
    text: 可选统计天数，例如 "30"；个人令牌最多 30 天。""",
)
async def personal_command(bot: Bot, ev: Event) -> None:
    text = ev.text.strip()
    explicit_days = any(char.isdigit() for char in text)
    days = _parse_days(text, _config_int("default_days"))
    if days is None:
        await bot.send(_USAGE_HINT)
        return
    await _send_personal(bot, ev, days, explicit_days)


@sv_dashboard.on_command(fold(("绑定", "bind"), NEWAPI_PREFIXES), block=True)
async def bind_command(bot: Bot, ev: Event) -> None:
    if not _config_bool("user_bind_enabled"):
        await bot.send("个人令牌绑定已关闭，请联系主人。")
        return

    parsed = _split_bind_args(ev.text)
    if parsed is None:
        await bot.send(_BIND_USAGE)
        return
    newapi_uid, token = parsed

    try:
        account = await verify_token(
            _base_url(),
            token,
            newapi_uid,
            float(_config_int("request_timeout")),
        )
    except NewAPIError as error:
        await bot.send(f"绑定失败：{error}\n请确认令牌有效，且用户 ID 与令牌所属账号一致。")
        return
    except httpx.HTTPError as error:
        await bot.send(f"连接 NewAPI 失败：{error.__class__.__name__}")
        return

    await ensure_bind_table()
    await NewAPIBind.upsert_bind(
        ev.user_id,
        ev.bot_id,
        newapi_uid,
        token,
        account.display_name or account.username,
    )
    await bot.send(
        f"✅ 已绑定 NewAPI 账号「{account.display_name}」（ID {newapi_uid}）。\n"
        "发送 newapi看板 查看你的数据；newapi解绑 可删除绑定。\n"
        "💡 建议撤回刚才那条带令牌的消息。"
    )


@sv_dashboard.on_command(fold(("解绑", "unbind"), NEWAPI_PREFIXES), block=True)
async def unbind_command(bot: Bot, ev: Event) -> None:
    await ensure_bind_table()
    deleted = await NewAPIBind.delete_bind(ev.user_id, ev.bot_id)
    if deleted:
        await bot.send("✅ 已删除你的 NewAPI 令牌绑定。")
    else:
        await bot.send("你还没有绑定过 NewAPI 令牌。")


__all__ = [
    "bind_command",
    "dashboard_command",
    "personal_command",
    "sv_dashboard",
    "unbind_command",
]
