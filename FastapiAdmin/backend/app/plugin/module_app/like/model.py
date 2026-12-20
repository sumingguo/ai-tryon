"""ai_user_like 表 ORM 模型"""
from datetime import datetime

from sqlalchemy import DateTime, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base_model import MappedBase
from app.utils.common_util import uuid4_str


class UserLikeModel(MappedBase):
    """用户点赞表"""

    __tablename__ = "ai_user_like"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="主键ID")
    uuid: Mapped[str] = mapped_column(String(100), default=uuid4_str, nullable=False, comment="唯一ID")
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True, comment="用户ID")
    target_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True, comment="目标ID")
    like_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True, comment="点赞类型(video:视频 image:图片 article:文章 outfit:穿搭)")
    status: Mapped[int] = mapped_column(Integer, default=1, nullable=False, index=True, comment="是否点赞(1:点赞 0:取消点赞)")
    created_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False, index=True, comment="创建时间(点赞时间)")
    updated_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now, nullable=False, comment="更新时间")
    created_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="创建人ID")
    updated_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="更新人ID")

    __table_args__ = (
        UniqueConstraint("user_id", "target_id", "like_type", name="uk_user_target"),
        Index("idx_user_id", "user_id"),
        Index("idx_target_id", "target_id"),
        Index("idx_like_type", "like_type"),
        Index("idx_status", "status"),
        Index("idx_created_time", "created_time"),
    )
