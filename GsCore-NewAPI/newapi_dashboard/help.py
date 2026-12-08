"""NewAPI 帮助命令与全局帮助注册。"""

from PIL import Image

from gsuid_core.sv import SV
from gsuid_core.bot import Bot
from gsuid_core.models import Event
from gsuid_core.help.utils import register_help

from ..plugin_name import HELP_NAME_DASHBOARD
from ..newapi_paths import ICON_PATH
from ..trigger_prefixes import NEWAPI_PREFIXES, fold

sv_help = SV("NewAPI 帮助", pm=6, area="ALL")
if sv_help.pm != 6 or sv_help.area != "ALL":
    sv_help.set(pm=6, area="ALL")

HELP_TEXT = """NewAPI 数据看板

newapi看板              主人看全站；其他人看自己的数据
newapi看板 30           最近 30 天（个人令牌最多 30 天）
newapi我的              强制查看自己的看板
newapi绑定 <令牌> <用户ID>   绑定自己的系统访问令牌
newapi解绑              删除自己的绑定
newapi看板帮助          本说明

一张图包含：额度余额、历史消耗、请求次数、Tokens 消耗，
以及消耗分布柱状图、模型调用次数占比圆环图、消耗排行条形图。

全局看板与用户排行需要主人的管理员令牌；
普通用户绑定自己的令牌后，看自己的余额、消耗、模型分布与模型消耗排行。
用户 ID 在 NewAPI 控制台「个人设置」里可以看到。"""


@sv_help.on_fullmatch(fold(("帮助", "菜单", "help"), NEWAPI_PREFIXES), block=True)
async def help_command(bot: Bot, ev: Event) -> None:
    await bot.send(HELP_TEXT)


def register_plugin_help() -> None:
    icon = Image.open(ICON_PATH).convert("RGBA")
    register_help(HELP_NAME_DASHBOARD, "newapi帮助", icon)


__all__ = ["HELP_TEXT", "help_command", "register_plugin_help", "sv_help"]
