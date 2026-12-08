"""配置单例。"""

from gsuid_core.utils.plugins_config.gs_config import StringConfig

from ..aimr_paths import CONFIG_PATH
from .config_default import CONFIG_DEFAULT

CONFIG = StringConfig("AiTokenRouter", CONFIG_PATH, CONFIG_DEFAULT)

# 旧版本按用户绑定/会话归属用的配置项已废弃；从已加载的配置里摘掉，避免网页控制台继续显示。
_LEGACY_KEYS = ("binding_divider", "budget_exempt", "session_switch_enabled", "allow_group_bind")
_removed = False
for _key in _LEGACY_KEYS:
    if _key in CONFIG.config:
        CONFIG.config.pop(_key)
        _removed = True
if _removed:
    CONFIG.sort_config()

__all__ = ["CONFIG", "CONFIG_DEFAULT"]
