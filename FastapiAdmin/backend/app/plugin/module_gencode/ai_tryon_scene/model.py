# -*- coding: utf-8 -*-

from datetime import datetime
from sqlalchemy import Text, Integer, String, Boolean, DateTime
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base_model import ModelMixin, UserMixin


class AiTryonSceneModel(ModelMixin, UserMixin):
    """
    试衣场景表
    """
    __tablename__: str = 'ai_tryon_scene'
    __table_args__: dict[str, str] = {'comment': '试衣场景'}
    __loader_options__: list[str] = ["created_by", "updated_by"]

    name: Mapped[str | None] = mapped_column(String(100), nullable=True, comment='场景名称')
    cover_url: Mapped[str | None] = mapped_column(String(500), nullable=True, comment='封面图片URL')
    prompt: Mapped[str | None] = mapped_column(Text, nullable=True, comment='穿搭提示词')
    image_prompt: Mapped[str | None] = mapped_column(Text, nullable=True, comment='生图提示词')
    video_prompt: Mapped[str | None] = mapped_column(Text, nullable=True, comment='生视频提示词')
    status: Mapped[int | None] = mapped_column(Integer, nullable=True, comment='是否启用(0:禁用 1:启用)')
    description: Mapped[str | None] = mapped_column(Text, nullable=True, comment='备注/描述')
    weight: Mapped[int | None] = mapped_column(Integer, nullable=True, comment='排序(升序)')

