"""用户 Schema"""
from pydantic import BaseModel, ConfigDict, Field

from app.core.validator import DateTimeStr


class AiUserOutSchema(BaseModel):
    """用户信息响应"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="用户ID")
    nickname: str | None = Field(None, description="昵称")
    phone: str | None = Field(None, description="手机号")
    email: str | None = Field(None, description="邮箱")
    avatar_url: str | None = Field(None, description="头像URL")
    birthday: int | None = Field(None, description="生日")
    gender: int | None = Field(None, ge=0, le=2, description="性别(0:未知 1:男 2:女)")
    height: float | None = Field(None, description="身高(cm)")
    weight: float | None = Field(None, description="体重(kg)")
    body_image_url: str | None = Field(None, description="体型图片URL")
    status: int = Field(description="是否启用(1:启用 0:禁用)")
    created_time: DateTimeStr | None = Field(None, description="创建时间")


class AiUserUpdateSchema(BaseModel):
    """用户信息更新"""

    nickname: str | None = Field(None, max_length=100, description="昵称")
    email: str | None = Field(None, max_length=100, description="邮箱")
    avatar_url: str | None = Field(None, max_length=500, description="头像URL")
    birthday: int | None = Field(None, description="生日")
    gender: int | None = Field(None, ge=0, le=2, description="性别(0:未知 1:男 2:女)")
    height: float | None = Field(None, description="身高(cm)")
    weight: float | None = Field(None, description="体重(kg)")
    body_image_url: str | None = Field(None, max_length=500, description="体型图片URL")
    description: str | None = Field(None, description="备注")


class AiImageProcessOutSchema(BaseModel):
    """图像处理记录响应"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="记录ID")
    uuid: str = Field(description="唯一ID")
    user_id: int = Field(description="用户ID")
    target_id: int | None = Field(None, description="关联目标ID")
    target_type: str | None = Field(None, description="目标类型")
    original_image_url: str = Field(description="原始图片URL")
    processed_image_url: str | None = Field(None, description="处理后图片URL")
    process_type: int = Field(description="处理类型(0:默认 1:美化 2:抠图 3:其它)")
    process_status: int = Field(description="处理状态(0:待处理 1:处理中 2:处理成功 3:处理失败)")
    process_params: str | None = Field(None, description="处理参数JSON")
    result_json: str | None = Field(None, description="处理结果JSON")
    error_msg: str | None = Field(None, description="失败原因")
    status: int = Field(description="是否启用")
    description: str | None = Field(None, description="备注")
    created_time: DateTimeStr | None = Field(None, description="创建时间")
    updated_time: DateTimeStr | None = Field(None, description="更新时间")


class AiUserUpdateResponseSchema(BaseModel):
    """用户更新响应（包含图片处理状态）"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="用户ID")
    nickname: str | None = Field(None, description="昵称")
    phone: str | None = Field(None, description="手机号")
    email: str | None = Field(None, description="邮箱")
    avatar_url: str | None = Field(None, description="头像URL")
    birthday: int | None = Field(None, description="生日")
    gender: int | None = Field(None, ge=0, le=2, description="性别(0:未知 1:男 2:女)")
    height: float | None = Field(None, description="身高(cm)")
    weight: float | None = Field(None, description="体重(kg)")
    body_image_url: str | None = Field(None, description="体型图片URL")
    status: int = Field(description="是否启用(1:启用 0:禁用)")
    created_time: DateTimeStr | None = Field(None, description="创建时间")
    image_processing: bool = Field(False, description="图片是否正在处理中")
    process_record_id: int | None = Field(None, description="图片处理记录ID")
