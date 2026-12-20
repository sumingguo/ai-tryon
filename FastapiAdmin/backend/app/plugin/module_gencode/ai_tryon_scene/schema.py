# -*- coding: utf-8 -*-

from typing import Annotated

from fastapi import Query
from pydantic import BaseModel, ConfigDict, Field

from app.common.enums import QueueEnum
from app.core.base_schema import BaseSchema, UserBySchema
from app.core.validator import DateTimeStr


class AiTryonSceneCreateSchema(BaseModel):
    """试衣场景新增模型"""

    name: str = Field(default=..., description="场景名称")
    cover_url: str = Field(default=..., description="封面图片URL")
    prompt: str = Field(default=..., description="穿搭提示词")
    image_prompt: str | None = Field(default=None, description="生图提示词")
    video_prompt: str | None = Field(default=None, description="生视频提示词")
    status: int = Field(default=1, description="是否启用(0:禁用 1:启用)")
    description: str | None = Field(default=None, description="备注/描述")
    weight: int = Field(default=0, description="排序(升序)")


class AiTryonSceneUpdateSchema(AiTryonSceneCreateSchema):
    """试衣场景更新模型"""

    ...


class AiTryonSceneOutSchema(BaseSchema, UserBySchema):
    """试衣场景响应模型"""

    name: str | None = Field(default=None, description="场景名称")
    cover_url: str | None = Field(default=None, description="封面图片URL")
    prompt: str | None = Field(default=None, description="穿搭提示词")
    image_prompt: str | None = Field(default=None, description="生图提示词")
    video_prompt: str | None = Field(default=None, description="生视频提示词")
    status: int | None = Field(default=None, description="是否启用(0:禁用 1:启用)")
    weight: int | None = Field(default=None, description="排序(升序)")


class AiTryonSceneQueryParam(BaseModel):
    """试衣场景查询参数"""

    name: Annotated[str | None, Query(description="场景名称")] = None
    cover_url: Annotated[str | None, Query(description="封面图片URL")] = None
    prompt: Annotated[str | None, Query(description="穿搭提示词")] = None
    image_prompt: Annotated[str | None, Query(description="生图提示词")] = None
    video_prompt: Annotated[str | None, Query(description="生视频提示词")] = None
    status: Annotated[str | None, Query(description="是否启用(0:禁用 1:启用)")] = None
    description: Annotated[str | None, Query(description="备注/描述")] = None
    weight: Annotated[int | None, Query(description="排序(升序)")] = None
    created_time: Annotated[list[DateTimeStr] | None, Query(description="创建时间范围")] = None
    updated_time: Annotated[list[DateTimeStr] | None, Query(description="更新时间范围")] = None
