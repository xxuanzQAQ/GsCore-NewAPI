"""bot 级令牌绑定、群授权、模型解析与会话级模型选择。"""

from __future__ import annotations

from dataclasses import dataclass

from gsuid_core.models import Event

from .api import fetch_models, pick_default_model
from .common import (
    AimrError,
    ParamError,
    mask_key,
    scope_id,
    is_master,
    account_label,
    normalize_token,
    token_fingerprint,
)
from .security import CipherError, decrypt_key, encrypt_key
from .settings import Settings
from ..aimr_database import AiTokenBotBinding, AiTokenGroupGrant, AiTokenSessionModel

SOURCE_BOT = "bot令牌"

_CLEAR_WORDS = ("默认", "清除", "取消", "default", "reset", "delete")


@dataclass(frozen=True)
class BindResult:
    hint: str
    model_name: str
    replaced: bool
    models_count: int
    bot_account: str
    authorization_cleared: bool


@dataclass(frozen=True)
class ResolvedModel:
    """一轮 AI 回复实际使用的令牌与模型。"""

    api_base: str
    api_key: str
    model_name: str
    source: str


def bot_account(ev: Event) -> tuple[str, str]:
    return str(ev.bot_id or ""), str(ev.bot_self_id or "")


def current_scope(ev: Event) -> str:
    bot_id, bot_self_id = bot_account(ev)
    return scope_id(bot_id, bot_self_id, ev.group_id, ev.user_id)


def ensure_bind_allowed(ev: Event) -> None:
    """绑定/解绑只允许在私聊里做，避免密钥进群；具体权限在 bind/unbind 时按现有绑定判断。"""
    if ev.group_id or ev.user_type != "direct":
        raise AimrError("出于安全考虑，请在私聊里为本 bot 绑定/解绑令牌；群里发送的密钥会留在聊天记录，请尽快更换。")


def _decrypt(binding: AiTokenBotBinding) -> str:
    try:
        return decrypt_key(binding.api_key_cipher)
    except CipherError as exc:
        raise AimrError("令牌密文无法解密，请重新绑定令牌。") from exc


def _is_binder(ev: Event, binding: AiTokenBotBinding) -> bool:
    return bool(binding.bound_by) and str(ev.user_id) == str(binding.bound_by)


def _can_manage_binding(ev: Event, binding: AiTokenBotBinding) -> bool:
    """已有绑定时，只有绑定者本人或主人能更换/解绑。"""
    return _is_binder(ev, binding) or is_master(ev.user_pm)


async def can_use_bot_token(ev: Event, binding: AiTokenBotBinding) -> bool:
    """绑定者本人随时可用；其他成员只有在本群被绑定者授权后才可用。"""
    if _is_binder(ev, binding):
        return True
    if not ev.group_id:
        return False
    bot_id, bot_self_id = bot_account(ev)
    grant = await AiTokenGroupGrant.get_scope(bot_id, bot_self_id, current_scope(ev))
    return grant is not None


async def get_bot_binding(ev: Event) -> AiTokenBotBinding | None:
    bot_id, bot_self_id = bot_account(ev)
    return await AiTokenBotBinding.get_for_bot(bot_id, bot_self_id)


async def ensure_model_control(ev: Event) -> AiTokenBotBinding:
    """切换模型/查看模型列表只允许绑定者本人，避免群成员改动付费者的模型。"""
    binding = await get_bot_binding(ev)
    if binding is None:
        raise AimrError("本 bot 还没有绑定令牌，请先在私聊发送「core绑定令牌 <密钥>」。")
    if not _is_binder(ev, binding):
        raise AimrError("只有绑定该 bot 令牌的用户可以切换或查看令牌模型；已授权群成员使用绑定者设置的模型。")
    return binding


async def bind_token(ev: Event, settings: Settings, raw_key: str) -> BindResult:
    """把令牌绑定到当前 bot 账号；默认只有绑定者本人使用它计费。"""
    bot_id, bot_self_id = bot_account(ev)
    existing = await AiTokenBotBinding.get_for_bot(bot_id, bot_self_id)
    if existing is not None and not _can_manage_binding(ev, existing):
        raise AimrError(
            "这个 bot 已经被其他用户绑定令牌；只有绑定者本人或主人可以更换。"
            "如需使用自己的令牌，请换一个尚未绑定的 bot，或联系主人。"
        )
    token = normalize_token(raw_key)
    fingerprint = token_fingerprint(token)
    models = await fetch_models(settings, token)
    model_name = pick_default_model(settings, models)
    if not model_name:
        raise AimrError("接口没有返回可用模型；请先在网页控制台为该插件设置「默认模型」，再重新绑定。")
    await AiTokenBotBinding.upsert(
        bot_id=bot_id,
        bot_self_id=bot_self_id,
        bound_by=str(ev.user_id),
        fingerprint=fingerprint,
        api_key_cipher=encrypt_key(token),
        hint=mask_key(token),
        default_model=model_name,
    )
    token_changed = existing is not None and existing.fingerprint != fingerprint
    binder_changed = existing is not None and str(existing.bound_by) != str(ev.user_id)
    if token_changed:
        # 换了令牌，旧令牌下选的会话模型可能不存在，统一回到新默认模型。
        await AiTokenSessionModel.delete_for_bot(bot_id, bot_self_id)
    if token_changed or binder_changed:
        # 换令牌或换绑定者后，旧授权不再由当前绑定者确认，统一收回。
        await AiTokenGroupGrant.delete_for_bot(bot_id, bot_self_id)
    return BindResult(
        hint=mask_key(token),
        model_name=model_name,
        replaced=existing is not None,
        models_count=len(models),
        bot_account=account_label(bot_id, bot_self_id),
        authorization_cleared=token_changed or binder_changed,
    )


async def unbind_token(ev: Event) -> bool:
    bot_id, bot_self_id = bot_account(ev)
    existing = await AiTokenBotBinding.get_for_bot(bot_id, bot_self_id)
    if existing is None:
        return False
    if not _can_manage_binding(ev, existing):
        raise AimrError("只有绑定者本人或主人可以解绑这个 bot 的令牌。")
    deleted = await AiTokenBotBinding.delete_for_bot(bot_id, bot_self_id)
    if deleted:
        await AiTokenSessionModel.delete_for_bot(bot_id, bot_self_id)
        await AiTokenGroupGrant.delete_for_bot(bot_id, bot_self_id)
    return deleted


async def set_group_authorization(ev: Event, enabled: bool) -> bool:
    """绑定者授权/取消当前群使用 bot 令牌；返回操作后的授权状态。"""
    if not ev.group_id:
        raise AimrError("私聊里只有绑定者本人使用令牌，无需授权；请在目标群里发送「core对话授权」。")
    binding = await get_bot_binding(ev)
    if binding is None:
        raise AimrError("本 bot 还没有绑定令牌，请先在私聊发送「core绑定令牌 <密钥>」。")
    if not _is_binder(ev, binding):
        raise AimrError("只有绑定该 bot 令牌的用户可以授权或取消本群的令牌使用。")

    bot_id, bot_self_id = bot_account(ev)
    scope = current_scope(ev)
    if not enabled:
        await AiTokenGroupGrant.delete_scope(bot_id, bot_self_id, scope)
        return False
    await AiTokenGroupGrant.upsert(
        bot_id=bot_id,
        bot_self_id=bot_self_id,
        scope=scope,
        authorized_by=str(ev.user_id),
    )
    return True


async def clear_group_authorizations(ev: Event) -> int:
    """绑定者一次性收回该 bot 的全部群授权。"""
    binding = await get_bot_binding(ev)
    if binding is None:
        raise AimrError("本 bot 还没有绑定令牌，请先在私聊发送「core绑定令牌 <密钥>」。")
    if not _is_binder(ev, binding):
        raise AimrError("只有绑定该 bot 令牌的用户可以取消授权。")
    bot_id, bot_self_id = bot_account(ev)
    return await AiTokenGroupGrant.delete_for_bot(bot_id, bot_self_id)


async def resolve_for_event(ev: Event, settings: Settings) -> ResolvedModel | None:
    """绑定者本人或已授权群的成员用 bot 令牌；其他人返回 None，走全局模型。"""
    binding = await get_bot_binding(ev)
    if binding is None:
        return None
    if not await can_use_bot_token(ev, binding):
        return None

    bot_id, bot_self_id = bot_account(ev)
    scope_row = await AiTokenSessionModel.get_scope(bot_id, bot_self_id, current_scope(ev))
    model_name = ""
    if scope_row is not None and scope_row.model_name:
        model_name = scope_row.model_name
    if not model_name:
        model_name = binding.default_model
    model_name = model_name.strip()
    if not model_name:
        return None
    return ResolvedModel(
        api_base=settings.api_base_url,
        api_key=_decrypt(binding),
        model_name=model_name,
        source=SOURCE_BOT,
    )


async def list_models_for_bot(ev: Event, settings: Settings) -> list[str]:
    binding = await ensure_model_control(ev)
    return await fetch_models(settings, _decrypt(binding))


async def _pick_model_value(ev: Event, settings: Settings, value: str) -> str:
    text = value.strip()
    if not text:
        raise ParamError("请填写模型名或序号。")
    if text.isdigit():
        models = await list_models_for_bot(ev, settings)
        index = int(text)
        if index < 1 or index > len(models):
            raise ParamError(f"序号超出范围，当前可用 {len(models)} 个模型。")
        return models[index - 1][:191]
    return text[:191]


async def set_session_model(ev: Event, settings: Settings, value: str) -> str:
    """切换当前会话的模型；返回空字符串表示恢复跟随 bot 默认模型。"""
    await ensure_model_control(ev)
    text = value.strip()
    if not text:
        raise ParamError("请填写模型名或序号，例如「core切换模型 3」。")

    bot_id, bot_self_id = bot_account(ev)
    scope = current_scope(ev)
    if text in _CLEAR_WORDS:
        await AiTokenSessionModel.delete_scope(bot_id, bot_self_id, scope)
        return ""

    model_name = await _pick_model_value(ev, settings, text)
    await AiTokenSessionModel.set_scope(
        bot_id=bot_id,
        bot_self_id=bot_self_id,
        scope=scope,
        model_name=model_name,
    )
    return model_name


async def describe_status(ev: Event) -> str:
    bot_id, bot_self_id = bot_account(ev)
    binding = await AiTokenBotBinding.get_for_bot(bot_id, bot_self_id)
    scope_row = await AiTokenSessionModel.get_scope(bot_id, bot_self_id, current_scope(ev))
    label = bot_self_id or bot_id or "当前 bot"
    lines: list[str] = [f"🔐 令牌状态（bot {label}）"]

    if binding is None:
        lines.append("绑定：未绑定（本 bot 使用全局模型）")
        lines.append("提示：私聊发送「core绑定令牌 <密钥>」即可绑定；没有绑定时任何用户可绑。")
        lines.append("接口地址：已配置（在网页控制台查看，聊天里不显示）")
        return "\n".join(lines)

    lines.append(f"绑定：已绑定（尾号 {binding.hint or '****'}）")
    if binding.default_model:
        lines.append(f"默认模型：{binding.default_model}")
    else:
        lines.append("默认模型：未设置（该 bot 暂时仍用全局模型，请重新绑定或设置默认模型）")

    grant = None
    if ev.group_id:
        grant = await AiTokenGroupGrant.get_scope(bot_id, bot_self_id, current_scope(ev))
        if grant is not None:
            lines.append("本群授权：已授权（本群所有成员使用令牌计费）")
        else:
            lines.append("本群授权：未授权（仅绑定者本人使用令牌，其他人用全局模型）")
    else:
        lines.append("私聊：仅绑定者本人使用令牌，其他用户用全局模型")

    if scope_row is None or not scope_row.model_name:
        lines.append("本会话模型：跟随 bot 默认模型")
    else:
        lines.append(f"本会话模型：{scope_row.model_name}")

    token_model = (scope_row.model_name if scope_row is not None else "") or binding.default_model
    if not token_model:
        lines.append("你当前：使用全局模型（令牌模型未设置）")
    elif _is_binder(ev, binding) or grant is not None:
        lines.append("你当前：使用 bot 令牌计费")
    else:
        lines.append("你当前：使用全局模型")
    lines.append("接口地址：已配置（在网页控制台查看，聊天里不显示）")
    return "\n".join(lines)


__all__ = [
    "BindResult",
    "ResolvedModel",
    "SOURCE_BOT",
    "bind_token",
    "bot_account",
    "can_use_bot_token",
    "clear_group_authorizations",
    "current_scope",
    "describe_status",
    "ensure_bind_allowed",
    "ensure_model_control",
    "get_bot_binding",
    "list_models_for_bot",
    "resolve_for_event",
    "set_group_authorization",
    "set_session_model",
    "unbind_token",
]
