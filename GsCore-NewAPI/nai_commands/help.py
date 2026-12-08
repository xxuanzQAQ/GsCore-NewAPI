"""NAI 调用统计的帮助命令与全局帮助注册。"""

from gsuid_core.sv import SV
from gsuid_core.bot import Bot
from gsuid_core.models import Event
from gsuid_core.help.utils import register_help

from ..plugin_name import HELP_NAME_NAI

sv_help = SV("NAI调用统计帮助", pm=0, area="ALL")

HELP_TEXT = """NAI 调用统计

nai调用              今天 / 昨天 / 近 7 天 / 近 30 天调用次数 + 用户排行（图片）
nai调用 7            排行按近 7 天统计
nai调用帮助          本说明

数据来自 NewAPI 接口，只统计配置里的模型（默认 nai-diffusion-5-full）。
默认只有主人能用；在网页控制台 → 插件 → NAICallStats 可以改权限、地址、令牌和模型。"""


@sv_help.on_fullmatch(("nai调用帮助", "nai调用菜单"), block=True)
async def help_command(bot: Bot, ev: Event) -> None:
    await bot.send(HELP_TEXT)


def register_plugin_help() -> None:
    register_help(HELP_NAME_NAI, "nai调用帮助")


__all__ = ["HELP_TEXT", "help_command", "register_plugin_help", "sv_help"]
