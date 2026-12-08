"""合并后插件的注册名、帮助条目名与已废弃的旧插件名。"""

PLUGIN_NAME = "GsCore-NewAPI"

HELP_NAME_DASHBOARD = "GsCore-NewAPI 看板"
HELP_NAME_TOKEN = "GsCore-NewAPI 令牌"
HELP_NAME_NAI = "GsCore-NewAPI NAI统计"

# 合并前的三个插件名，用于清掉它们留在帮助一览与磁盘缓存里的旧条目
OLD_PLUGIN_NAMES = ("NewAPI", "AiTokenRouter", "NAICallStats")

__all__ = [
    "HELP_NAME_DASHBOARD",
    "HELP_NAME_NAI",
    "HELP_NAME_TOKEN",
    "OLD_PLUGIN_NAMES",
    "PLUGIN_NAME",
]
