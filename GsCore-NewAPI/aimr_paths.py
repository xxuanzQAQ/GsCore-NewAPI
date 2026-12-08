"""插件文件路径与运行时目录。"""

from pathlib import Path

from gsuid_core.data_store import get_res_path

PACKAGE_DIR = Path(__file__).resolve().parents[0]
PLUGIN_DIR = Path(__file__).resolve().parents[1]

MAIN_PATH = get_res_path("AiTokenRouter")
CONFIG_PATH = MAIN_PATH / "config.json"
TOKEN_KEY_PATH = MAIN_PATH / "token.key"

MAIN_PATH.mkdir(parents=True, exist_ok=True)

__all__ = [
    "CONFIG_PATH",
    "MAIN_PATH",
    "PACKAGE_DIR",
    "PLUGIN_DIR",
    "TOKEN_KEY_PATH",
]
