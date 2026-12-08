"""插件文件路径与运行时目录。"""

from pathlib import Path

from gsuid_core.data_store import get_res_path

PACKAGE_DIR = Path(__file__).resolve().parent
PLUGIN_DIR = PACKAGE_DIR.parent

MAIN_PATH = get_res_path("NewAPI")
CONFIG_PATH = MAIN_PATH / "config.json"
ICON_PATH = PLUGIN_DIR / "ICON.png"

MAIN_PATH.mkdir(parents=True, exist_ok=True)

__all__ = ["CONFIG_PATH", "ICON_PATH", "MAIN_PATH", "PACKAGE_DIR", "PLUGIN_DIR"]
