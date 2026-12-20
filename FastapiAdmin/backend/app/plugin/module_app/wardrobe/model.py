"""ai_user_wardrobe 表 ORM 模型"""
from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base_model import MappedBase


class WardrobeModel(MappedBase):
    """用户衣橱表"""

    __tablename__ = "ai_user_wardrobe"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="主键ID")
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True, comment="用户ID")
    image_url: Mapped[str] = mapped_column(String(500), nullable=False, comment="衣物图片URL")
    clothing_name: Mapped[str] = mapped_column(String(200), nullable=False, comment="衣物名称")
    category: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="分类(上衣/下装/外套等)")
    color: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="颜色")
    style: Mapped[str | None] = mapped_column(String(100), nullable=True, comment="风格")
    scene: Mapped[str | None] = mapped_column(String(100), nullable=True, comment="适用场景")
    season: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="适用季节")
    min_temperature: Mapped[float | None] = mapped_column(Float, nullable=True, comment="最低适用温度")
    max_temperature: Mapped[float | None] = mapped_column(Float, nullable=True, comment="最高适用温度")
    tags: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="标签(逗号分隔)")
    description: Mapped[str | None] = mapped_column(Text, nullable=True, comment="备注/描述")
    status: Mapped[int] = mapped_column(Integer, default=0, nullable=False, index=True, comment="状态(0:待处理 1:处理中 2:识别成功 3:识别失败)")
    weight: Mapped[int] = mapped_column(Integer, default=0, nullable=False, comment="排序(升序)")
    created_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False, comment="创建时间")
    updated_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now, nullable=False, comment="更新时间")
    created_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="创建人ID")
    updated_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="更新人ID")
