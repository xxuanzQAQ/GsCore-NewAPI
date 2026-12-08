"""bot 令牌绑定、群授权、解绑、状态与主人查看命令。"""

from gsuid_core.sv import SV
from gsuid_core.bot import Bot
from gsuid_core.models import Event

from ..aimr_database import AiTokenBotBinding
from ..aimr_core.access import (
    bind_token,
    unbind_token,
    describe_status,
    ensure_bind_allowed,
    set_group_authorization,
    clear_group_authorizations,
)
from ..aimr_core.common import AimrError, ParamError, is_master
from ..trigger_prefixes import CORE_PREFIXES, fold
from ..aimr_core.settings import load_settings

sv_bind = SV("AiTokenRouter 令牌绑定", pm=6, area="ALL")
sv_admin = SV("AiTokenRouter 令牌管理", pm=0, area="DIRECT")

BIND_USAGE = (
    "用法：core绑定令牌 <密钥>\n"
    "令牌绑定在当前 bot 上，默认只有你（绑定者）使用它计费。\n"
    "要让某个群一起用：绑定后在该群发送 core对话授权。\n"
    "请在私聊绑定；没有绑定时任何用户可绑定，已有绑定时只有绑定者本人或主人能更换。\n"
    "群里发送密钥会留在聊天记录里。"
)

AUTH_USAGE = (
    "用法：core对话授权\n"
    "让当前群所有成员使用本 bot 令牌计费（仅绑定者可操作）。\n"
    "取消授权：core对话授权 取消；取消全部群授权：core对话授权 全部取消；\n"
    "查看状态：core对话授权 状态。"
)


@sv_bind.on_command(fold(("绑定令牌", "绑定密钥", "设置令牌"), CORE_PREFIXES), block=True)
async def bind_command(bot: Bot, ev: Event) -> None:
    settings = load_settings()
    raw = ev.text.strip()
    if not raw:
        await bot.send(BIND_USAGE)
        return
    raw_key = raw.split(maxsplit=1)[0]
    try:
        ensure_bind_allowed(ev)
        result = await bind_token(ev, settings, raw_key)
    except (AimrError, ParamError) as exc:
        await bot.send(f"❌ {exc}")
        return

    lines = [
        "✅ 已为本 bot 绑定令牌" if not result.replaced else "✅ 已更换本 bot 的令牌",
        f"机器人：{result.bot_account}",
        f"尾号：{result.hint}",
        f"默认模型：{result.model_name}",
        f"接口返回 {result.models_count} 个可用模型。",
        "",
        "默认只有你本人使用这把令牌计费，其他成员仍使用全局模型。",
        "要让某个群一起用：在该群发送 core对话授权；取消：core对话授权 取消。",
        "查看状态：core令牌状态；切换本会话模型：core模型列表 / core切换模型 <序号>",
    ]
    if result.authorization_cleared:
        lines.append("⚠️ 这次更换了令牌或绑定者，之前的群授权已清空，需要重新授权。")
    await bot.send("\n".join(lines))


@sv_bind.on_command(fold(("对话授权", "授权本群", "令牌授权"), CORE_PREFIXES), block=True)
async def authorize_command(bot: Bot, ev: Event) -> None:
    text = ev.text.strip()
    if text in ("状态", "查询", "status"):
        await bot.send(await describe_status(ev))
        return
    if text in ("全部取消", "全部撤销", "alloff", "all-off"):
        try:
            cleared = await clear_group_authorizations(ev)
        except AimrError as exc:
            await bot.send(f"❌ {exc}")
            return
        await bot.send(f"✅ 已取消本 bot 的全部群授权（{cleared} 个群）。")
        return
    if text in ("取消", "关闭", "撤销", "reset", "off"):
        enabled = False
    elif text in ("", "开启", "授权", "on"):
        enabled = True
    else:
        await bot.send(AUTH_USAGE)
        return
    try:
        authorized = await set_group_authorization(ev, enabled)
    except AimrError as exc:
        await bot.send(f"❌ {exc}")
        return
    if authorized:
        await bot.send(
            "✅ 已授权本群使用 bot 令牌计费。\n"
            "本群所有成员之后的 AI 对话都会使用绑定令牌与对应模型（模型由你设置）。\n"
            "撤销：core对话授权 取消"
        )
    else:
        await bot.send("✅ 已撤销本群授权。\n除绑定者本人外，其他成员恢复使用全局模型。")


@sv_bind.on_command(fold(("解绑令牌", "解绑密钥", "删除令牌"), CORE_PREFIXES), block=True)
async def unbind_command(bot: Bot, ev: Event) -> None:
    try:
        ensure_bind_allowed(ev)
    except AimrError as exc:
        await bot.send(f"❌ {exc}")
        return
    try:
        deleted = await unbind_token(ev)
    except AimrError as exc:
        await bot.send(f"❌ {exc}")
        return
    if not deleted:
        await bot.send("本 bot 还没有绑定令牌。")
        return
    await bot.send("✅ 已解绑本 bot 的令牌，相关会话和群授权已清除，恢复使用全局模型。")


@sv_bind.on_command(fold(("令牌状态", "我的令牌"), CORE_PREFIXES), block=True)
async def status_command(bot: Bot, ev: Event) -> None:
    await bot.send(await describe_status(ev))


@sv_admin.on_command(fold(("全部令牌", "所有令牌"), CORE_PREFIXES), block=True)
async def list_all_command(bot: Bot, ev: Event) -> None:
    if ev.group_id or ev.user_type != "direct":
        await bot.send("❌ 出于安全考虑，请私聊机器人执行这个命令。")
        return
    if not is_master(ev.user_pm):
        await bot.send("❌ 只有主人可以查看全部绑定。")
        return
    rows = await AiTokenBotBinding.list_all()
    if not rows:
        await bot.send("当前没有任何 bot 绑定令牌。")
        return
    lines = [f"🔐 已绑定令牌：{len(rows)} 个 bot（只显示尾号，不显示密钥与接口地址）"]
    for row in rows:
        account = str(row.bot_self_id or row.bot_id or "?")
        lines.append(
            f"- bot {account}（平台 {row.bot_id}）：{row.hint or '****'}，"
            f"默认模型 {row.default_model or '未设置'}，绑定者 {row.bound_by or '未知'}"
        )
    text = "\n".join(lines)
    for start in range(0, len(text), 1200):
        await bot.send(text[start : start + 1200])


__all__ = [
    "AUTH_USAGE",
    "BIND_USAGE",
    "authorize_command",
    "bind_command",
    "list_all_command",
    "status_command",
    "sv_admin",
    "sv_bind",
    "unbind_command",
]
