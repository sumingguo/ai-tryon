"""ai_user 表 ORM 模型"""
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base_model import MappedBase


class AiUserModel(MappedBase):
    """用户形象档案表"""

    __tablename__ = "ai_user"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="主键ID")
    nickname: Mapped[str | None] = mapped_column(String(100), nullable=True, comment="昵称")
    phone: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True, comment="手机号")
    email: Mapped[str | None] = mapped_column(String(100), nullable=True, comment="邮箱")
    avatar_url: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="头像URL")
    birthday: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="生日")
    gender: Mapped[int | None] = mapped_column(Integer, nullable=True, default=0, comment="性别(0:未知 1:男 2:女)")
    height: Mapped[float | None] = mapped_column(Float, nullable=True, comment="身高(cm)")
    weight: Mapped[float | None] = mapped_column(Float, nullable=True, comment="体重(kg)")
    body_image_url: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="体型图片URL")
    status: Mapped[int] = mapped_column(Integer, default=1, nullable=False, index=True, comment="是否启用(1:启用 0:禁用)")
    device_os: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True, comment="设备系统(android/ios/web/windows/mac)")
    device_model: Mapped[str | None] = mapped_column(String(100), nullable=True, comment="设备型号(如 iPhone 14 Pro, Xiaomi 13)")
    device_id: Mapped[str | None] = mapped_column(String(100), nullable=True, comment="设备唯一标识ID")
    app_version: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="App版本号")
    register_source: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="注册来源(app_store/google_play/h5/mini_program)")
    last_active_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True, comment="最后活跃时间")
    last_login_ip: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="最后登录IP")
    description: Mapped[str | None] = mapped_column(Text, nullable=True, comment="备注/描述")
    created_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False, comment="创建时间")
    updated_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now, nullable=False, comment="更新时间")
    created_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="创建人ID")
    updated_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="更新人ID")


class AiImageProcessModel(MappedBase):
    """用户图像处理表"""

    __tablename__ = "ai_image_process"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="主键ID")
    uuid: Mapped[str] = mapped_column(String(100), default="", comment="唯一ID")
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True, comment="用户ID")
    target_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="关联目标ID")
    target_type: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="目标类型(wardrobe:衣物 user:用户)")
    original_image_url: Mapped[str] = mapped_column(String(500), nullable=False, comment="原始图片URL")
    processed_image_url: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="处理后图片URL")
    process_type: Mapped[int] = mapped_column(Integer, default=0, comment="处理类型(0:默认 1:美化 2:抠图 3:其它)")
    process_status: Mapped[int] = mapped_column(Integer, default=0, index=True, comment="处理状态(0:待处理 1:处理中 2:处理成功 3:处理失败)")
    process_params: Mapped[str | None] = mapped_column(String(1000), nullable=True, comment="处理参数JSON")
    result_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="处理结果JSON")
    error_msg: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="失败原因")
    status: Mapped[int] = mapped_column(Integer, default=0, nullable=False, comment="是否启用(0:启用 1:禁用)")
    description: Mapped[str | None] = mapped_column(Text, nullable=True, comment="备注/描述")
    created_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False, comment="创建时间")
    updated_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now, nullable=False, comment="更新时间")
    created_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="创建人ID")
    updated_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="更新人ID")
