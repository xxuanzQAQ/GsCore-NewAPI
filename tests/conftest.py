"""让插件测试能按 GsCore 的运行时布局导入本插件。

插件目录名含连字符，写不成 ``import`` 语句，所以这里按规范点路径把整包导入，
再把每个子模块挂到合法别名 ``gsnewapi`` 上。别名指向同一批模块对象，
测试从别名导入不会产生第二份模块副本。
"""

import sys
import pkgutil
import importlib
from types import ModuleType
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
PLUGINS_DIR = PLUGIN_ROOT.parent
REPO_ROOT = PLUGINS_DIR.parent.parent

for path in (str(PLUGINS_DIR), str(REPO_ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

PKG = "GsCore-NewAPI.GsCore-NewAPI"
ALIAS = "gsnewapi"


def _alias_modules() -> None:
    package: ModuleType = importlib.import_module(PKG)
    sys.modules[ALIAS] = package
    for info in pkgutil.walk_packages(package.__path__, prefix=f"{PKG}.", onerror=lambda _name: None):
        module = importlib.import_module(info.name)
        sys.modules[ALIAS + info.name[len(PKG) :]] = module


_alias_modules()
