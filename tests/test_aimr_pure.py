"""AiTokenRouter 纯逻辑单测：脱敏、地址归一、作用域与模型选择。"""

import pytest

from gsnewapi.aimr_core.api import pick_default_model
from gsnewapi.aimr_core.common import (
    ParamError,
    mask_key,
    scope_id,
    is_master,
    join_api_url,
    account_label,
    normalize_token,
    token_fingerprint,
    normalize_api_base,
)
from gsnewapi.aimr_core.settings import Settings
from gsnewapi.aimr_core.model_card import paginate


def _settings(default_model: str = "") -> Settings:
    return Settings(
        api_base_url="http://127.0.0.1:3000/v1",
        request_timeout=10,
        default_model=default_model,
        max_models=5,
    )


def test_mask_key_keeps_only_tail() -> None:
    assert mask_key("sk-abcdefgh1234") == "****1234"
    assert mask_key("abcdefgh") == "****efgh"
    assert mask_key("abc") == "****"


def test_token_fingerprint_is_stable_and_short() -> None:
    first = token_fingerprint("sk-test-token")
    second = token_fingerprint("sk-test-token")
    assert first == second
    assert len(first) == 24
    assert first != token_fingerprint("sk-test-token-2")


def test_normalize_token_accepts_bearer_prefix() -> None:
    assert normalize_token("  Bearer sk-abcdefgh1234  ") == "sk-abcdefgh1234"


@pytest.mark.parametrize("raw", ["", "   ", "sk-abc", "sk-abc def ghi"])
def test_normalize_token_rejects_invalid(raw: str) -> None:
    with pytest.raises(ParamError):
        normalize_token(raw)


def test_normalize_api_base_adds_v1_and_trims_slash() -> None:
    assert normalize_api_base("http://192.168.1.2:3000/") == "http://192.168.1.2:3000/v1"
    assert normalize_api_base("https://api.example.com/v1/") == "https://api.example.com/v1"


def test_normalize_api_base_falls_back_when_empty() -> None:
    assert normalize_api_base("") == "http://192.168.101.111:3000/v1"


@pytest.mark.parametrize("raw", ["not-a-url", "ftp://example.com"])
def test_normalize_api_base_rejects_invalid(raw: str) -> None:
    with pytest.raises(ParamError):
        normalize_api_base(raw)


def test_join_api_url_keeps_single_slash() -> None:
    assert join_api_url("http://x/v1/", "/models") == "http://x/v1/models"
    assert join_api_url("http://x/v1", "models") == "http://x/v1/models"


def test_account_label_includes_platform_and_bot() -> None:
    assert account_label("onebot", "1587778142") == "onebot:1587778142"
    assert account_label("", "") == "Bot:0"


def test_scope_id_private_and_group_are_bot_scoped() -> None:
    assert scope_id("onebot", "1587778142", None, "10001") == "private:onebot:1587778142:10001"
    assert scope_id("onebot", "1587778142", "20002", "10001") == "group:onebot:1587778142:20002"
    # 同一个群号在不同 bot 上必须是不同的会话作用域
    assert scope_id("onebot", "111", "20002", "10001") != scope_id("onebot", "222", "20002", "10001")


def test_is_master() -> None:
    assert is_master(0) is True
    assert is_master(6) is False


def test_pick_default_model_prefers_config() -> None:
    assert pick_default_model(_settings("chosen"), ["first", "second"]) == "chosen"
    assert pick_default_model(_settings(), ["first", "second"]) == "first"
    assert pick_default_model(_settings(), []) == ""


def test_paginate_keeps_every_model() -> None:
    models = [f"model-{index}" for index in range(1, 96)]
    pages = paginate(models, 40)
    assert [len(page) for page in pages] == [40, 40, 15]
    assert [model for page in pages for model in page] == models


def test_paginate_handles_empty_and_zero_size() -> None:
    assert paginate([], 40) == [[]]
    assert paginate(["a", "b"], 0) == [["a"], ["b"]]
