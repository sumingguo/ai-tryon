# 复用 module_gencode 中已定义的 AiTryonSceneModel，避免同名表重复注册导致 SQLAlchemy 冲突
from app.plugin.module_gencode.ai_tryon_scene.model import AiTryonSceneModel as TryonSceneModel

__all__ = ["TryonSceneModel"]
