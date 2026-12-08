# ruff: noqa: E402, F401, I001
"""GsCore-NewAPI 插件入口：NewAPI 看板 + AiTokenRouter 令牌路由 + NAI 调用统计。

合并后只有一组触发前缀（``force_prefix=[]`` + ``allow_empty_prefix=True``），
原三套前缀折进命令字，见 ``trigger_prefixes``。``Plugins(...)`` 必须先执行，
之后按路径、配置、数据层、命令层的顺序导入，导入过程即完成注册。
"""

from gsuid_core.sv import Plugins
from gsuid_core.help.utils import clean_plugin_help
from gsuid_core.ai_core.configs.ai_config import ai_config

from .plugin_name import OLD_PLUGIN_NAMES, PLUGIN_NAME

Plugins(
    name=PLUGIN_NAME,
    force_prefix=[],
    allow_empty_prefix=True,
    alias=["NewAPI数据看板", "newapi看板", "令牌模型", "AI令牌", "NAI调用统计"],
)

from . import newapi_paths  # noqa: E402,F401
from . import newapi_config  # noqa: E402,F401
from . import newapi_core  # noqa: E402,F401
from . import newapi_database  # noqa: E402,F401
from . import newapi_dashboard  # noqa: E402,F401
from .newapi_dashboard.help import register_plugin_help as register_dashboard_help  # noqa: E402

from . import aimr_paths  # noqa: E402,F401
from . import aimr_config  # noqa: E402,F401
from . import aimr_database  # noqa: E402,F401
from . import aimr_core  # noqa: E402,F401
from .aimr_core import router  # noqa: E402,F401
from . import aimr_commands  # noqa: E402,F401
from .aimr_commands.help import register_plugin_help as register_token_help  # noqa: E402

from . import nai_paths  # noqa: E402,F401
from . import nai_config  # noqa: E402,F401
from . import nai_core  # noqa: E402,F401
from . import nai_commands  # noqa: E402,F401
from .nai_commands.help import register_plugin_help as register_nai_help  # noqa: E402

from .version import GsCore_NewAPI_version  # noqa: E402

# 三个来源各注册一条帮助；先一次性清掉旧名与新名，避免 clean 把刚注册的条目删掉
for _old_name in (*OLD_PLUGIN_NAMES, PLUGIN_NAME):
    clean_plugin_help(_old_name)
register_dashboard_help()
register_token_help()
register_nai_help()

if ai_config.get_config("enable").data:
    from . import aimr_ai  # noqa: E402,F401

__all__ = ["GsCore_NewAPI_version"]
