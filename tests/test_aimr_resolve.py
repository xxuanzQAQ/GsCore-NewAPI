"""bot 级令牌解析与群授权单测：不连数据库，只验证「谁用哪把令牌/哪个模型」。"""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from gsuid_core.models import Event
from gsnewapi.aimr_core import access
from gsnewapi.aimr_core.settings import Settings


@dataclass
class _Binding:
    hint: str = "****1234"
    default_model: str = "bot-default"
    api_key_cipher: str = "cipher"
    fingerprint: str = "old-fp"
    bound_by: str = "10001"


@dataclass
class _Scope:
    model_name: str


@dataclass
class _Grant:
    authorized_by: str = "10001"


def _settings() -> Settings:
    return Settings(
        api_base_url="http://127.0.0.1:3000/v1",
        request_timeout=10,
        default_model="",
        max_models=40,
    )


def _event(
    group_id: str | None,
    user_id: str = "10001",
    bot_self_id: str = "1587778142",
    user_pm: int = 0,
) -> Event:
    return Event(
        bot_id="onebot",
        bot_self_id=bot_self_id,
        user_id=user_id,
        group_id=group_id,
        user_pm=user_pm,
        user_type="group" if group_id else "direct",
    )


def _install(
    monkeypatch: pytest.MonkeyPatch,
    binding: _Binding | None,
    scope: _Scope | None = None,
    *,
    granted: bool = False,
) -> None:
    async def fake_get_for_bot(bot_id: str, bot_self_id: str) -> _Binding | None:
        if bot_self_id != "1587778142":
            return None
        return binding

    async def fake_get_scope(bot_id: str, bot_self_id: str, scope_id: str) -> _Scope | None:
        return scope

    async def fake_get_grant(bot_id: str, bot_self_id: str, scope_id: str) -> _Grant | None:
        return _Grant() if granted else None

    monkeypatch.setattr(access.AiTokenBotBinding, "get_for_bot", fake_get_for_bot)
    monkeypatch.setattr(access.AiTokenSessionModel, "get_scope", fake_get_scope)
    monkeypatch.setattr(access.AiTokenGroupGrant, "get_scope", fake_get_grant)
    monkeypatch.setattr(access, "decrypt_key", lambda cipher: "sk-decrypted")


@pytest.mark.asyncio
async def test_binder_uses_token_in_group_without_grant(monkeypatch: pytest.MonkeyPatch) -> None:
    _install(monkeypatch, _Binding())
    resolved = await access.resolve_for_event(_event("20002", user_id="10001"), _settings())
    assert resolved is not None
    assert resolved.api_key == "sk-decrypted"
    assert resolved.model_name == "bot-default"
    assert resolved.source == access.SOURCE_BOT


@pytest.mark.asyncio
async def test_other_speaker_in_group_uses_global_without_grant(monkeypatch: pytest.MonkeyPatch) -> None:
    _install(monkeypatch, _Binding())
    assert await access.resolve_for_event(_event("20002", user_id="20002"), _settings()) is None


@pytest.mark.asyncio
async def test_other_speaker_in_group_uses_token_when_authorized(monkeypatch: pytest.MonkeyPatch) -> None:
    _install(monkeypatch, _Binding(), granted=True)
    resolved = await access.resolve_for_event(_event("20002", user_id="20002"), _settings())
    assert resolved is not None
    assert resolved.model_name == "bot-default"


@pytest.mark.asyncio
async def test_other_user_private_uses_global(monkeypatch: pytest.MonkeyPatch) -> None:
    _install(monkeypatch, _Binding(), granted=True)
    assert await access.resolve_for_event(_event(None, user_id="20002"), _settings()) is None


@pytest.mark.asyncio
async def test_binder_private_uses_token(monkeypatch: pytest.MonkeyPatch) -> None:
    _install(monkeypatch, _Binding())
    resolved = await access.resolve_for_event(_event(None, user_id="10001"), _settings())
    assert resolved is not None
    assert resolved.model_name == "bot-default"


@pytest.mark.asyncio
async def test_session_model_overrides_bot_default(monkeypatch: pytest.MonkeyPatch) -> None:
    _install(monkeypatch, _Binding(), _Scope(model_name="group-model"))
    resolved = await access.resolve_for_event(_event("20002", user_id="10001"), _settings())
    assert resolved is not None
    assert resolved.model_name == "group-model"


@pytest.mark.asyncio
async def test_other_bot_has_no_binding(monkeypatch: pytest.MonkeyPatch) -> None:
    _install(monkeypatch, _Binding())
    assert await access.resolve_for_event(_event("20002", bot_self_id="999"), _settings()) is None


@pytest.mark.asyncio
async def test_missing_default_model_falls_back_to_global(monkeypatch: pytest.MonkeyPatch) -> None:
    _install(monkeypatch, _Binding(default_model=""))
    assert await access.resolve_for_event(_event(None), _settings()) is None


def test_scope_is_per_bot_and_per_session() -> None:
    group_a = access.current_scope(_event("20002", bot_self_id="111"))
    group_b = access.current_scope(_event("20002", bot_self_id="222"))
    private_a = access.current_scope(_event(None, user_id="10001", bot_self_id="111"))
    private_b = access.current_scope(_event(None, user_id="10002", bot_self_id="111"))
    assert group_a != group_b
    assert private_a != private_b


def test_bind_requires_private_only() -> None:
    access.ensure_bind_allowed(_event(None, user_pm=6))
    with pytest.raises(access.AimrError):
        access.ensure_bind_allowed(_event("20002", user_pm=0))


@pytest.mark.asyncio
async def test_model_control_binder_only(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_get_binding(ev: Event) -> _Binding:
        return _Binding()

    async def fake_fetch_models(settings: Settings, token: str) -> list[str]:
        return ["m1", "m2"]

    saved: dict[str, object] = {}

    async def fake_set_scope(**kwargs: object) -> None:
        saved.update(kwargs)

    monkeypatch.setattr(access, "get_bot_binding", fake_get_binding)
    monkeypatch.setattr(access, "fetch_models", fake_fetch_models)
    monkeypatch.setattr(access, "encrypt_key", lambda token: "cipher")
    monkeypatch.setattr(access, "decrypt_key", lambda cipher: "sk-decrypted")
    monkeypatch.setattr(access.AiTokenSessionModel, "set_scope", fake_set_scope)

    assert await access.list_models_for_bot(_event("20002", user_id="10001"), _settings()) == ["m1", "m2"]
    assert await access.set_session_model(_event("20002", user_id="10001"), _settings(), "m2") == "m2"
    assert saved["model_name"] == "m2"

    with pytest.raises(access.AimrError):
        await access.list_models_for_bot(_event("20002", user_id="20002"), _settings())
    with pytest.raises(access.AimrError):
        await access.set_session_model(_event("20002", user_id="20002"), _settings(), "m2")
    with pytest.raises(access.AimrError):
        await access.list_models_for_bot(_event(None, user_id="20002"), _settings())


@pytest.mark.asyncio
async def test_group_authorization_binder_only(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[object] = []

    async def fake_get_binding(ev: Event) -> _Binding:
        return _Binding()

    async def fake_upsert(**kwargs: object) -> None:
        calls.append(kwargs)

    async def fake_delete_scope(bot_id: str, bot_self_id: str, scope: str) -> bool:
        calls.append(("delete", bot_id, bot_self_id, scope))
        return True

    monkeypatch.setattr(access, "get_bot_binding", fake_get_binding)
    monkeypatch.setattr(access.AiTokenGroupGrant, "upsert", fake_upsert)
    monkeypatch.setattr(access.AiTokenGroupGrant, "delete_scope", fake_delete_scope)

    with pytest.raises(access.AimrError):
        await access.set_group_authorization(_event("20002", user_id="20002"), True)
    with pytest.raises(access.AimrError):
        await access.set_group_authorization(_event(None), True)

    assert await access.set_group_authorization(_event("20002", user_id="10001"), True) is True
    assert calls and calls[0]["bot_self_id"] == "1587778142"  # type: ignore[index]

    assert await access.set_group_authorization(_event("20002", user_id="10001"), False) is False
    assert calls[-1][0] == "delete"  # type: ignore[index]


@pytest.mark.asyncio
async def test_group_authorization_requires_binding(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_get_binding(ev: Event) -> None:
        return None

    monkeypatch.setattr(access, "get_bot_binding", fake_get_binding)
    with pytest.raises(access.AimrError):
        await access.set_group_authorization(_event("20002"), True)


@pytest.mark.asyncio
async def test_clear_all_group_grants_binder_only(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_get_binding(ev: Event) -> _Binding:
        return _Binding()

    async def fake_delete_for_bot(bot_id: str, bot_self_id: str) -> int:
        return 3

    monkeypatch.setattr(access, "get_bot_binding", fake_get_binding)
    monkeypatch.setattr(access.AiTokenGroupGrant, "delete_for_bot", fake_delete_for_bot)

    assert await access.clear_group_authorizations(_event(None, user_id="10001")) == 3
    with pytest.raises(access.AimrError):
        await access.clear_group_authorizations(_event(None, user_id="20002"))


def _bind_mocks(
    monkeypatch: pytest.MonkeyPatch,
    existing: _Binding | None,
    models: tuple[str, ...] = ("m1", "m2"),
) -> dict[str, list[tuple[str, str]] | dict[str, object]]:
    state: dict[str, list[tuple[str, str]] | dict[str, object]] = {
        "upserted": {},
        "sessions_cleared": [],
        "grants_cleared": [],
    }

    async def fake_fetch_models(settings: Settings, token: str) -> list[str]:
        return list(models)

    async def fake_get_for_bot(bot_id: str, bot_self_id: str) -> _Binding | None:
        return existing

    async def fake_upsert(**kwargs: object) -> None:
        state["upserted"] = kwargs

    async def fake_delete_sessions(bot_id: str, bot_self_id: str) -> int:
        state["sessions_cleared"].append((bot_id, bot_self_id))  # type: ignore[union-attr]
        return 1

    async def fake_delete_grants(bot_id: str, bot_self_id: str) -> int:
        state["grants_cleared"].append((bot_id, bot_self_id))  # type: ignore[union-attr]
        return 1

    monkeypatch.setattr(access, "fetch_models", fake_fetch_models)
    monkeypatch.setattr(access, "encrypt_key", lambda token: "cipher")
    monkeypatch.setattr(access.AiTokenBotBinding, "get_for_bot", fake_get_for_bot)
    monkeypatch.setattr(access.AiTokenBotBinding, "upsert", fake_upsert)
    monkeypatch.setattr(access.AiTokenSessionModel, "delete_for_bot", fake_delete_sessions)
    monkeypatch.setattr(access.AiTokenGroupGrant, "delete_for_bot", fake_delete_grants)
    return state


@pytest.mark.asyncio
async def test_rebind_different_token_clears_models_and_grants(monkeypatch: pytest.MonkeyPatch) -> None:
    state = _bind_mocks(monkeypatch, _Binding(fingerprint="old-fp", bound_by="10001"))
    result = await access.bind_token(_event(None), _settings(), "sk-abcdefgh1234")
    assert result.model_name == "m1"
    assert result.bot_account == "onebot:1587778142"
    assert result.replaced is True
    assert result.authorization_cleared is True
    assert state["upserted"]["bound_by"] == "10001"  # type: ignore[index]
    assert state["upserted"]["bot_self_id"] == "1587778142"  # type: ignore[index]
    assert state["sessions_cleared"] == [("onebot", "1587778142")]
    assert state["grants_cleared"] == [("onebot", "1587778142")]


@pytest.mark.asyncio
async def test_rebind_same_token_same_binder_keeps_models_and_grants(monkeypatch: pytest.MonkeyPatch) -> None:
    existing = _Binding(fingerprint=access.token_fingerprint("sk-abcdefgh1234"), bound_by="10001")
    state = _bind_mocks(monkeypatch, existing)
    result = await access.bind_token(_event(None), _settings(), "sk-abcdefgh1234")
    assert result.authorization_cleared is False
    assert state["sessions_cleared"] == []
    assert state["grants_cleared"] == []


@pytest.mark.asyncio
async def test_rebind_same_token_new_binder_clears_grants_only(monkeypatch: pytest.MonkeyPatch) -> None:
    existing = _Binding(fingerprint=access.token_fingerprint("sk-abcdefgh1234"), bound_by="99999")
    state = _bind_mocks(monkeypatch, existing)
    result = await access.bind_token(_event(None), _settings(), "sk-abcdefgh1234")
    assert result.authorization_cleared is True
    assert state["sessions_cleared"] == []
    assert state["grants_cleared"] == [("onebot", "1587778142")]


@pytest.mark.asyncio
async def test_first_bind_allowed_for_normal_user(monkeypatch: pytest.MonkeyPatch) -> None:
    state = _bind_mocks(monkeypatch, None)
    result = await access.bind_token(_event(None, user_id="20002", user_pm=6), _settings(), "sk-abcdefgh1234")
    assert result.replaced is False
    assert state["upserted"]["bound_by"] == "20002"  # type: ignore[index]
    assert state["upserted"]["bot_self_id"] == "1587778142"  # type: ignore[index]


@pytest.mark.asyncio
async def test_existing_binding_blocks_other_normal_user(monkeypatch: pytest.MonkeyPatch) -> None:
    state = _bind_mocks(monkeypatch, _Binding(bound_by="10001"))
    with pytest.raises(access.AimrError):
        await access.bind_token(_event(None, user_id="20002", user_pm=6), _settings(), "sk-abcdefgh1234")
    assert state["upserted"] == {}


@pytest.mark.asyncio
async def test_master_can_override_existing_binding(monkeypatch: pytest.MonkeyPatch) -> None:
    state = _bind_mocks(monkeypatch, _Binding(bound_by="10001"))
    result = await access.bind_token(_event(None, user_id="20002", user_pm=0), _settings(), "sk-abcdefgh1234")
    assert result.authorization_cleared is True
    assert state["upserted"]["bound_by"] == "20002"  # type: ignore[index]
    assert state["grants_cleared"] == [("onebot", "1587778142")]


@pytest.mark.asyncio
async def test_unbind_requires_binder_or_master(monkeypatch: pytest.MonkeyPatch) -> None:
    deleted_calls: list[tuple[str, str]] = []

    async def fake_get_for_bot(bot_id: str, bot_self_id: str) -> _Binding | None:
        return _Binding(bound_by="10001")

    async def fake_delete_for_bot(bot_id: str, bot_self_id: str) -> bool:
        deleted_calls.append((bot_id, bot_self_id))
        return True

    async def fake_delete_children(bot_id: str, bot_self_id: str) -> int:
        return 0

    monkeypatch.setattr(access.AiTokenBotBinding, "get_for_bot", fake_get_for_bot)
    monkeypatch.setattr(access.AiTokenBotBinding, "delete_for_bot", fake_delete_for_bot)
    monkeypatch.setattr(access.AiTokenSessionModel, "delete_for_bot", fake_delete_children)
    monkeypatch.setattr(access.AiTokenGroupGrant, "delete_for_bot", fake_delete_children)

    with pytest.raises(access.AimrError):
        await access.unbind_token(_event(None, user_id="20002", user_pm=6))
    assert deleted_calls == []

    assert await access.unbind_token(_event(None, user_id="10001", user_pm=6)) is True
    assert deleted_calls == [("onebot", "1587778142")]

    deleted_calls.clear()
    assert await access.unbind_token(_event(None, user_id="30003", user_pm=0)) is True
    assert deleted_calls == [("onebot", "1587778142")]


@pytest.mark.asyncio
async def test_unbind_unbound_bot_returns_false(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_get_for_bot(bot_id: str, bot_self_id: str) -> None:
        return None

    monkeypatch.setattr(access.AiTokenBotBinding, "get_for_bot", fake_get_for_bot)
    assert await access.unbind_token(_event(None, user_id="20002", user_pm=6)) is False
