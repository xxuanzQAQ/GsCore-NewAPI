"""把 bot 令牌模型接入 AI 会话：模型构造、会话热替换与 H02 钩子。

接入点选 ``AgentHookPoint.AFTER_SESSION``：此时会话对象已由 ``ai_router`` 建好，
且早于 ``refresh_model_if_changed`` 与 ``session.run``，替换 ``session.model`` 后
本轮与后续轮都会用该 bot 绑定的令牌计费；``model_config_name`` 置空避免被全局模型覆盖。

令牌按机器人账号（``bot_id`` + ``bot_self_id``）绑定。默认只有绑定者本人的对话使用令牌；
其他成员只有在本群被绑定者授权后才使用令牌，否则本轮还原为全局模型。
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from weakref import ref
from collections import OrderedDict

from openai import AsyncOpenAI
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from gsuid_core.logger import logger
from gsuid_core.ai_core.hooks import (
    AgentHookPoint,
    AgentHookContext,
    on_agent_hook,
    drop_hooks_for_kit,
)
from gsuid_core.ai_core.configs.models import (
    MODEL_REQUEST_TIMEOUT_HTTPX2,
    get_model_for_task,
    get_config_name_for_task,
    _shared_model_httpx2_client,
    get_model_fingerprint_for_task,
)
from gsuid_core.ai_core.session_registry import get_ai_session_registry
from gsuid_core.ai_core.configs.openai_wire import (
    AutoUsageOpenAIChatModel,
    openai_profile_for_model,
)

from .access import ResolvedModel, resolve_for_event
from .common import PLUGIN_NAME, token_fingerprint
from .settings import load_settings

if TYPE_CHECKING:
    from weakref import ReferenceType

    from gsuid_core.ai_core.gs_agent import GsCoreAIAgent

_MODEL_CACHE_LIMIT = 64
_SESSION_CACHE_LIMIT = 512

# 热重载时框架按模块前缀摘钩匹配不到插件包路径，先按 kit_id 摘掉自己的旧钩子。
drop_hooks_for_kit(PLUGIN_NAME)

_MODEL_CACHE: "OrderedDict[tuple[str, str, str], OpenAIChatModel]" = OrderedDict()
_APPLIED: "OrderedDict[str, tuple[ReferenceType[GsCoreAIAgent], tuple[str, str, str]]]" = OrderedDict()


def _cache_key(resolution: ResolvedModel) -> tuple[str, str, str]:
    base = resolution.api_base.rstrip("/")
    return (base, token_fingerprint(resolution.api_key), resolution.model_name)


def build_user_model(resolution: ResolvedModel) -> OpenAIChatModel:
    key = _cache_key(resolution)
    cached = _MODEL_CACHE.get(key)
    if cached is not None:
        _MODEL_CACHE.move_to_end(key)
        return cached

    client = AsyncOpenAI(
        api_key=resolution.api_key,
        base_url=resolution.api_base,
        timeout=MODEL_REQUEST_TIMEOUT_HTTPX2,
        max_retries=1,
        http_client=_shared_model_httpx2_client(PLUGIN_NAME),
    )
    model = AutoUsageOpenAIChatModel(
        model_name=resolution.model_name,
        provider=OpenAIProvider(openai_client=client),
        profile=openai_profile_for_model(resolution.api_base, resolution.model_name),
    )
    _MODEL_CACHE[key] = model
    if len(_MODEL_CACHE) > _MODEL_CACHE_LIMIT:
        _MODEL_CACHE.popitem(last=False)
    return model


def _mark_applied(session: "GsCoreAIAgent", key: tuple[str, str, str]) -> None:
    _APPLIED[session.session_id] = (ref(session), key)
    _APPLIED.move_to_end(session.session_id)
    if len(_APPLIED) > _SESSION_CACHE_LIMIT:
        _APPLIED.popitem(last=False)


def _forget(session_id: str) -> None:
    if session_id in _APPLIED:
        del _APPLIED[session_id]


def apply_user_model(session: "GsCoreAIAgent", resolution: ResolvedModel) -> None:
    key = _cache_key(resolution)
    info = _APPLIED.get(session.session_id)
    if info is not None and info[0]() is session and info[1] == key:
        return
    session.model = build_user_model(resolution)
    # 关闭全局配置热替换，避免下一轮 refresh_model_if_changed 把用户模型换回去。
    # _active_config_name 不能伪造配置名：它会去查真实配置的 model_support。
    session.model_config_name = None
    session.model_config_fingerprint = None
    session._active_config_name = None
    _mark_applied(session, key)


def restore_global_model(session: "GsCoreAIAgent") -> None:
    """用户解绑或没有模型时，把会话还原成当前任务的全局模型。"""
    if session.model_config_name is not None:
        _forget(session.session_id)
        return
    try:
        model = get_model_for_task(session.task_level, session.task_kind)
    except ValueError:
        # 全局模型配置缺失（无配置文件）时保留当前模型，下一轮 hook 再试。
        logger.warning("[AiTokenRouter] 全局模型配置为空，暂不恢复会话模型。")
        return
    session.model = model
    session.model_config_name = get_config_name_for_task(session.task_level, session.task_kind)
    session.model_config_fingerprint = get_model_fingerprint_for_task(
        session.task_level,
        session.task_kind,
    )
    session._active_config_name = session.model_config_name
    _forget(session.session_id)


@on_agent_hook(AgentHookPoint.AFTER_SESSION, priority=450, kit_id=PLUGIN_NAME)
async def route_session_model(ctx: AgentHookContext) -> None:
    """绑定者本人或已授权群成员用 bot 令牌；否则恢复全局模型。"""
    if ctx.create_by != "Chat" or ctx.ev is None:
        return
    session = get_ai_session_registry().get_ai_session(ctx.session_id)
    if session is None:
        return
    settings = load_settings()
    resolution = await resolve_for_event(ctx.ev, settings)
    if resolution is None:
        restore_global_model(session)
        return
    apply_user_model(session, resolution)
    logger.debug(
        f"[AiTokenRouter] 会话模型已切换：bot={ctx.bot_self_id or ctx.bot_id} "
        f"model={resolution.model_name} source={resolution.source}"
    )


__all__ = [
    "apply_user_model",
    "build_user_model",
    "restore_global_model",
    "route_session_model",
]
