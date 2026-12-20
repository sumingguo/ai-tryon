"""ai_tryon_history 表 ORM 模型"""
from datetime import datetime

from sqlalchemy import DateTime, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base_model import MappedBase
from app.utils.common_util import uuid4_str


class TryonHistoryModel(MappedBase):
    """试穿记录表"""

    __tablename__ = "ai_tryon_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="主键ID")
    uuid: Mapped[str] = mapped_column(String(100), default=uuid4_str, nullable=False, comment="唯一ID")
    batch_id: Mapped[int] = mapped_column(Integer, default=0, nullable=False, comment="批次ID(时间戳)")
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True, comment="用户ID")
    scene_id: Mapped[int] = mapped_column(Integer, default=0, nullable=False, index=True, comment="试衣场景ID")
    input_images_json: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="输入图像JSON")
    image_result_json: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="试穿效果图结果JSON")
    image_result_url: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="试穿效果图URL")
    video_task_id: Mapped[str | None] = mapped_column(String(100), nullable=True, comment="视频效果任务ID")
    video_result_json: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="试穿视频结果JSON")
    video_result_url: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="试穿视频URL")
    video_status: Mapped[str] = mapped_column(String(10), default="queued", nullable=False, comment="视频状态")
    outfit_plan_json: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="穿搭方案JSON")
    description: Mapped[str | None] = mapped_column(Text, nullable=True, comment="备注/描述")
    created_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False, index=True, comment="创建时间")
    updated_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now, nullable=False, index=True, comment="更新时间")
    created_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="创建人ID")
    updated_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="更新人ID")
