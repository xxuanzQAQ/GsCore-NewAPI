"""会话级模型切换命令。

计费令牌固定在 bot 上；这里切换的模型只对当前群/私聊会话生效。
"""

from gsuid_core.sv import SV
from gsuid_core.bot import Bot
from gsuid_core.logger import logger
from gsuid_core.models import Event

from ..aimr_database import AiTokenSessionModel
from ..aimr_core.access import (
    current_scope,
    describe_status,
    get_bot_binding,
    set_session_model,
    list_models_for_bot,
)
from ..aimr_core.common import AimrError, ParamError
from ..trigger_prefixes import CORE_PREFIXES, fold
from ..aimr_core.settings import Settings, load_settings
from ..aimr_core.model_card import render_model_pages

sv_model = SV("AiTokenRouter 模型切换", pm=6, area="ALL")


async def _model_context(ev: Event) -> tuple[str, str]:
    binding = await get_bot_binding(ev)
    if binding is None:
        return "未绑定", ""
    current = binding.default_model
    scope_row = await AiTokenSessionModel.get_scope(
        ev.bot_id,
        str(ev.bot_self_id or ""),
        current_scope(ev),
    )
    if scope_row is not None and scope_row.model_name:
        current = scope_row.model_name
    return binding.hint, current


async def _send_text_pages(bot: Bot, models: list[str]) -> None:
    header = f"可用模型（共 {len(models)} 个）："
    lines = [header] + [f"{index}. {model}" for index, model in enumerate(models, start=1)]
    lines.append("切换本会话：core切换模型 <序号|模型名>；跟随默认：core切换模型 默认")
    text = "\n".join(lines)
    for start in range(0, len(text), 1200):
        await bot.send(text[start : start + 1200])


async def send_model_list(bot: Bot, ev: Event, settings: Settings, models: list[str]) -> None:
    if not models:
        await bot.send("接口没有返回可用模型，可直接用「core切换模型 <模型名>」手动设置。")
        return
    hint, current = await _model_context(ev)
    try:
        pages = await render_model_pages(
            models,
            current=current,
            hint=hint,
            per_page=settings.max_models,
        )
    except (RuntimeError, OSError, ValueError) as exc:
        logger.exception(f"[AiTokenRouter] 模型列表图片渲染失败，回退文本：{exc}")
        await _send_text_pages(bot, models)
        return
    for page in pages:
        await bot.send(page)


@sv_model.on_command(fold(("切换模型", "设置模型", "会话模型", "本会话模型"), CORE_PREFIXES), block=True)
async def model_command(bot: Bot, ev: Event) -> None:
    settings = load_settings()
    text = ev.text.strip()
    if not text:
        await bot.send(await describe_status(ev))
        return
    if text in ("列表", "list", "可用模型"):
        try:
            models = await list_models_for_bot(ev, settings)
        except AimrError as exc:
            await bot.send(f"❌ {exc}")
            return
        await send_model_list(bot, ev, settings, models)
        return
    try:
        model_name = await set_session_model(ev, settings, text)
    except (AimrError, ParamError) as exc:
        await bot.send(f"❌ {exc}")
        return
    if not model_name:
        await bot.send("✅ 已取消本会话的模型固定，跟随本 bot 的默认模型。\n下一轮 AI 回复生效。")
        return
    await bot.send(
        f"✅ 本会话模型已切换为：{model_name}\n"
        "这个模型只影响当前群/私聊；已授权群成员会使用它，但不能自行切换。\n"
        "下一轮 AI 回复生效。"
    )


@sv_model.on_command(fold(("模型列表", "可用模型"), CORE_PREFIXES), block=True)
async def model_list_command(bot: Bot, ev: Event) -> None:
    settings = load_settings()
    try:
        models = await list_models_for_bot(ev, settings)
    except AimrError as exc:
        await bot.send(f"❌ {exc}")
        return
    await send_model_list(bot, ev, settings, models)


__all__ = [
    "model_command",
    "model_list_command",
    "send_model_list",
    "sv_model",
]
