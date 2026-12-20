from fastapi import Query
from pydantic import BaseModel, ConfigDict, Field

from app.common.enums import QueueEnum
from app.core.base_schema import BaseSchema, UserBySchema
from app.core.validator import DateTimeStr


class TryonSceneCreateSchema(BaseModel):
    """试衣场景创建模型"""

    name: str = Field(..., max_length=100, description="场景名称")
    cover_url: str | None = Field(None, max_length=500, description="封面图片URL")
    prompt: str | None = Field(None, description="穿搭提示词")
    weight: int = Field(0, description="排序(升序)")
    status: str = Field("0", description="是否启用(0:启用 1:禁用)")
    desc: str | None = Field(None, description="备注/描述")


class TryonSceneUpdateSchema(TryonSceneCreateSchema):
    """试衣场景更新模型"""


class TryonSceneOutSchema(TryonSceneCreateSchema, BaseSchema, UserBySchema):
    """试衣场景响应模型"""

    model_config = ConfigDict(from_attributes=True)


class TryonSceneAppSchema(BaseModel):
    """App端场景响应模型（精简字段）"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="场景ID")
    name: str = Field(description="场景名称")
    cover_url: str | None = Field(None, description="封面图片URL")
    prompt: str | None = Field(None, description="穿搭提示词")
    weight: int = Field(0, description="排序")


class TryonSceneQueryParam:
    """试衣场景查询参数"""

    def __init__(
        self,
        name: str | None = Query(None, description="场景名称"),
        status: str | None = Query(None, description="是否启用"),
        created_time: list[DateTimeStr] | None = Query(None, description="创建时间范围"),
    ) -> None:
        self.name = (QueueEnum.like.value, name)
        if status:
            self.status = (QueueEnum.eq.value, status)
        if created_time and len(created_time) == 2:
            self.created_time = (QueueEnum.between.value, (created_time[0], created_time[1]))
