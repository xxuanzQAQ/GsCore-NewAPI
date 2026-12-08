"""给 AI 的只读状态工具：不返回密钥与接口地址。"""

from pydantic_ai import RunContext

from gsuid_core.ai_core.models import ToolContext
from gsuid_core.ai_core.register import ai_tools

from ..aimr_core.access import describe_status


@ai_tools(
    category="common",
    capability_domain="AI模型令牌",
    covers=[
        "查询当前 bot 是否绑定 AI 令牌、当前群是否已授权、当前会话使用的模型与脱敏尾号",
    ],
    aliases=["模型令牌·绑定状态", "模型令牌·当前模型", "AI计费·bot令牌", "AI计费·群授权"],
)
async def aimr_model_status(ctx: RunContext[ToolContext]) -> str:
    """查询当前 bot 的令牌绑定、群授权与当前会话模型（只返回脱敏尾号，不返回密钥和接口地址）。

    Returns:
        本 bot 的绑定状态、默认模型、当前群授权、当前会话模型与脱敏尾号
    """
    ev = ctx.deps.ev
    if ev is None:
        return "当前没有可用的会话上下文，无法查询令牌状态。"
    return await describe_status(ev)


__all__ = ["aimr_model_status"]
