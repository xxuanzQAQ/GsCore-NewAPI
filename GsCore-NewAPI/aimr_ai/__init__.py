"""AI 知识库与工具注册。"""

from .tools import aimr_model_status
from .knowledge import register_knowledge

register_knowledge()

__all__ = ["aimr_model_status", "register_knowledge"]
