"""帮助命令与全局帮助注册。"""

from pathlib import Path

from PIL import Image

from gsuid_core.sv import SV
from gsuid_core.bot import Bot
from gsuid_core.models import Event
from gsuid_core.help.utils import register_help

from ..aimr_paths import PLUGIN_DIR
from ..plugin_name import HELP_NAME_TOKEN
from ..trigger_prefixes import CORE_PREFIXES, fold

HELP_TEXT = """🔐 AiTokenRouter · bot 令牌计费

绑定者在 bot 上绑定令牌后，默认只有绑定者本人使用该令牌计费；
绑定者可以在某个群里授权，让该群所有成员一起使用。

绑定（私聊）：
1. core绑定令牌 <密钥>
2. core令牌状态 查看本 bot 绑定、群授权与当前会话模型
3. core对话授权 让当前群所有成员使用令牌（仅绑定者）
4. core对话授权 取消 撤销当前群授权
5. core对话授权 全部取消 撤销本 bot 的所有群授权
6. core模型列表 查看本 bot 令牌可用模型（仅绑定者）
7. core切换模型 <序号|模型名> 切换当前会话模型（仅绑定者）
8. core切换模型 默认 跟随本 bot 默认模型（仅绑定者）
9. core解绑令牌 解除本 bot 的绑定
10. core全部令牌 主人查看所有 bot 的绑定

规则：
- 默认只有绑定者本人使用令牌，其他成员使用全局模型。
- 群授权后，本群所有成员都用令牌计费；取消授权后恢复。
- 只有绑定者能切换模型；已授权群成员使用绑定者设置的模型。
- 一个 bot 一把令牌；绑定/解绑必须在私聊。
  没有绑定时任何用户可绑定；已有绑定时只有绑定者本人或主人能更换/解绑。
- 换令牌会清空该 bot 的会话模型和群授权；换绑定者会清空群授权。
- 接口地址由管理员在网页控制台配置，聊天里不会显示。
- 群里发密钥会留在聊天记录，建议私聊绑定。
"""

sv_help = SV("AiTokenRouter 帮助", pm=6, area="ALL")


@sv_help.on_command(fold(("令牌帮助", "令牌菜单"), CORE_PREFIXES), block=True)
async def help_command(bot: Bot, ev: Event) -> None:
    await bot.send(HELP_TEXT)


def register_plugin_help() -> None:
    icon_path = PLUGIN_DIR / "ICON.png"
    icon = Image.open(icon_path) if Path(icon_path).exists() else None
    register_help(
        HELP_NAME_TOKEN,
        "core令牌帮助",
        icon,
    )


__all__ = ["HELP_TEXT", "help_command", "register_plugin_help", "sv_help"]
