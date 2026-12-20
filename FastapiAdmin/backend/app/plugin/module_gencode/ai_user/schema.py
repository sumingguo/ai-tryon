# -*- coding: utf-8 -*-

from datetime import datetime
from typing import Annotated

from fastapi import Query
from pydantic import BaseModel, ConfigDict, Field

from app.common.enums import QueueEnum
from app.core.base_schema import BaseSchema, UserBySchema
from app.core.validator import DateTimeStr


class AiUserCreateSchema(BaseModel):
    """用户列表新增模型"""

    nickname: str | None = Field(default=None, description="昵称")
    phone: str | None = Field(default=None, description="手机号")
    email: str | None = Field(default=None, description="邮箱")
    avatar_url: str | None = Field(default=None, description="头像URL")
    birthday: int | None = Field(default=None, description="生日")
    gender: int | None = Field(default=None, description="性别(0:未知 1:男 2:女)")
    height: float | None = Field(default=None, description="身高(cm)")
    weight: float | None = Field(default=None, description="体重(kg)")
    body_image_url: str | None = Field(default=None, description="体型图片URL")
    status: str = Field(default="0", description="是否启用(0:启用 1:禁用)")
    description: str | None = Field(default=None, description="备注/描述")
    device_os: str | None = Field(default=None, description="设备系统(android/ios/web/windows/mac)")
    device_model: str | None = Field(default=None, description="设备型号(如 iPhone 14 Pro, Xiaomi 13)")
    device_id: str | None = Field(default=None, description="设备唯一标识ID")
    app_version: str | None = Field(default=None, description="App版本号")
    register_source: str | None = Field(default=None, description="注册来源(app_store/google_play/h5/mini_program)")
    last_active_time: datetime | None = Field(default=None, description="最后活跃时间")
    last_login_ip: str | None = Field(default=None, description="最后登录IP")


class AiUserUpdateSchema(AiUserCreateSchema):
    """用户列表更新模型"""

    ...


class AiUserOutSchema(BaseSchema, UserBySchema):
    """用户列表响应模型"""

    nickname: str | None = Field(default=None, description="昵称")
    phone: str | None = Field(default=None, description="手机号")
    email: str | None = Field(default=None, description="邮箱")
    avatar_url: str | None = Field(default=None, description="头像URL")
    birthday: int | None = Field(default=None, description="生日")
    gender: int | None = Field(default=None, description="性别(0:未知 1:男 2:女)")
    height: float | None = Field(default=None, description="身高(cm)")
    weight: float | None = Field(default=None, description="体重(kg)")
    body_image_url: str | None = Field(default=None, description="体型图片URL")
    status: int = Field(default=1, description="是否启用(1:启用 0:禁用)")
    device_os: str | None = Field(default=None, description="设备系统")
    device_model: str | None = Field(default=None, description="设备型号")
    device_id: str | None = Field(default=None, description="设备唯一标识ID")
    app_version: str | None = Field(default=None, description="App版本号")
    register_source: str | None = Field(default=None, description="注册来源")
    last_active_time: DateTimeStr | None = Field(default=None, description="最后活跃时间")
    last_login_ip: str | None = Field(default=None, description="最后登录IP")


class AiUserQueryParam(BaseModel):
    """用户列表查询参数"""

    nickname: Annotated[str | None, Query(description="昵称")] = None
    phone: Annotated[str | None, Query(description="手机号")] = None
    email: Annotated[str | None, Query(description="邮箱")] = None
    avatar_url: Annotated[str | None, Query(description="头像URL")] = None
    birthday: Annotated[int | None, Query(description="生日")] = None
    gender: Annotated[int | None, Query(description="性别(0:未知 1:男 2:女)")] = None
    height: Annotated[float | None, Query(description="身高(cm)")] = None
    weight: Annotated[float | None, Query(description="体重(kg)")] = None
    body_image_url: Annotated[str | None, Query(description="体型图片URL")] = None
    status: Annotated[str | None, Query(description="是否启用(0:启用 1:禁用)")] = None
    device_os: Annotated[str | None, Query(description="设备系统")] = None
    device_model: Annotated[str | None, Query(description="设备型号")] = None
    device_id: Annotated[str | None, Query(description="设备唯一标识ID")] = None
    app_version: Annotated[str | None, Query(description="App版本号")] = None
    register_source: Annotated[str | None, Query(description="注册来源")] = None
    last_active_time: Annotated[str | None, Query(description="最后活跃时间")] = None
    last_login_ip: Annotated[str | None, Query(description="最后登录IP")] = None
    created_id: Annotated[int | None, Query(description="创建人ID")] = None
    updated_id: Annotated[int | None, Query(description="更新人ID")] = None
    created_time: Annotated[list[DateTimeStr] | None, Query(description="创建时间范围")] = None
    updated_time: Annotated[list[DateTimeStr] | None, Query(description="更新时间范围")] = None
