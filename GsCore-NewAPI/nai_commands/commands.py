"""NAI 调用统计命令。"""

import time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from gsuid_core.sv import SV
from gsuid_core.bot import Bot
from gsuid_core.models import Event

from ..nai_core import CallStats, StatsError, load_stats, render_stats_image
from ..nai_config import CONFIG

# pm=0：调用记录和全站排行默认只给主人看，可在网页控制台「插件 → NAICallStats」放宽。
sv_stats = SV("NAI调用统计", pm=0, area="ALL")

_USAGE = "用法：nai调用 [排行天数]\n例如：nai调用 7 —— 四段调用次数 + 近 7 天用户排行"

_CACHE: dict[tuple[str, str, str, int], tuple[float, CallStats]] = {}
_CACHE_LIMIT = 16


def _config_str(key: str) -> str:
    return str(CONFIG.get_config(key).data).strip()


def _config_int(key: str) -> int:
    return int(CONFIG.get_config(key).data)


def _parse_rank_days(text: str, default: int) -> int | None:
    raw = text.strip()
    if not raw:
        return default
    if not raw.isdigit():
        return None
    days = int(raw)
    if days < 1 or days > 365:
        return None
    return days


async def _load(
    base_url: str,
    token: str,
    user_id: int,
    model: str,
    rank_days: int,
    timezone: ZoneInfo,
    cache_seconds: int,
) -> CallStats:
    key = (base_url, model, timezone.key, rank_days)
    now = time.monotonic()
    if cache_seconds > 0:
        cached = _CACHE.get(key)
        if cached is not None and now - cached[0] < cache_seconds:
            return cached[1]
    stats = await load_stats(base_url, token, user_id, model, rank_days, timezone)
    if cache_seconds > 0:
        if len(_CACHE) >= _CACHE_LIMIT:
            _CACHE.clear()
        _CACHE[key] = (now, stats)
    return stats


@sv_stats.on_command(
    ("nai调用", "nai调用统计", "nai次数", "nai排行"),
    block=True,
    to_ai="""查看本机 NewAPI 中某个模型的调用次数与用户排行

用户问 NovelAI / NAI 画图模型用了多少次、谁调用得最多、调用排行时调用。

Args:
    text: 可选排行天数，1-365，例如 "7"；留空用配置的默认天数。""",
)
async def stats_command(bot: Bot, ev: Event) -> None:
    rank_days = _parse_rank_days(ev.text, _config_int("rank_days"))
    if rank_days is None:
        await bot.send(_USAGE)
        return

    base_url = _config_str("newapi_url")
    token = _config_str("access_token")
    if not base_url or not token:
        await bot.send("还没配置 NewAPI 地址或访问令牌，请在网页控制台 → 插件 → NAICallStats 填写。")
        return

    model = _config_str("model_name") or "nai-diffusion-5-full"
    timezone_name = _config_str("timezone") or "Asia/Shanghai"
    try:
        timezone = ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError):
        await bot.send(f"时区配置无效：{timezone_name}，请改成 Asia/Shanghai 这类 IANA 名称。")
        return

    try:
        stats = await _load(
            base_url,
            token,
            _config_int("admin_user_id"),
            model,
            rank_days,
            timezone,
            _config_int("cache_seconds"),
        )
    except StatsError as error:
        await bot.send(f"查询失败：{error}")
        return
    await bot.send(await render_stats_image(stats, _config_int("rank_limit")))


__all__ = ["stats_command", "sv_stats"]
