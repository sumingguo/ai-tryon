"""试衣效果图 & 视频生成 Schema"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class TryonGenerateSchema(BaseModel):
    """试衣效果图生成请求"""

    images: list[str] = Field(..., min_length=2, max_length=10, description="图片URL列表，至少2张（图1为人物，图2为服装）")
    scene_id: int = Field(default=0, description="试衣场景ID")
    prompt: str = Field(default="将图1的服装换为图2的服装", max_length=500, description="生成提示词")
    size: str = Field(default="2K", description="输出尺寸，如 1K / 2K / 4K")
    output_format: str = Field(default="png", description="输出格式，png / jpg")
    watermark: bool = Field(default=False, description="是否添加水印")


class TryonVideoSchema(BaseModel):
    """试衣视频生成请求"""

    record_id: int = Field(..., description="试穿记录ID（由生成效果图接口返回）")
    prompt: str = Field(default="模特展示服装效果，缓缓转身，自然流畅", max_length=500, description="视频生成提示词")
    ratio: str = Field(default="adaptive", description="视频比例")
    duration: int = Field(default=5, ge=3, le=10, description="视频时长（秒）")
    watermark: bool = Field(default=False, description="是否添加水印")


class TryonGenerateOutSchema(BaseModel):
    """试衣效果图生成响应"""

    record_id: int = Field(description="试穿记录ID")
    image_url: str = Field(description="生成的试衣效果图URL")
    model: str = Field(description="使用的模型")


class TryonVideoTaskOutSchema(BaseModel):
    """视频生成任务响应"""

    record_id: int = Field(description="试穿记录ID")
    task_id: str = Field(description="视频生成任务ID")
    status: str = Field(description="任务状态")


class TryonVideoQuerySchema(BaseModel):
    """查询视频任务状态响应"""

    record_id: int | None = Field(None, description="试穿记录ID")
    task_id: str = Field(description="任务ID")
    status: str = Field(description="任务状态：queued / running / succeeded / failed / cancelled / expired")
    video_url: str | None = Field(None, description="视频URL（任务完成后返回）")


class TryonFullGenerateSchema(BaseModel):
    """一键生成试衣图+视频请求"""

    images: list[str] = Field(..., min_length=2, max_length=10, description="图片URL列表")
    scene_id: int = Field(default=0, description="试衣场景ID")
    image_prompt: str = Field(default="将图1的服装换为图2的服装", description="试衣图生成提示词")
    video_prompt: str = Field(default="模特展示服装效果，缓缓转身，自然流畅", description="视频生成提示词")
    size: str = Field(default="2K", description="输出尺寸")
    duration: int = Field(default=5, ge=3, le=10, description="视频时长（秒）")
    watermark: bool = Field(default=False, description="是否添加水印")


class TryonFullGenerateOutSchema(BaseModel):
    """一键生成试衣图+视频响应"""

    record_id: int = Field(description="试穿记录ID")
    image_url: str = Field(description="生成的试衣效果图URL")
    video_task_id: str = Field(description="视频生成任务ID")
    video_status: str = Field(description="视频任务初始状态")


class TryonHistoryOutSchema(BaseModel):
    """试穿记录响应"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    uuid: str
    user_id: int
    batch_id: int
    scene_id: int
    scene_name: str | None = None
    scene_cover_url: str | None = None
    input_images_json: list | dict | None = None
    image_result_url: str | None = None
    image_is_liked: bool = Field(default=False, description="图片是否已点赞")
    video_task_id: str | None = None
    video_result_url: str | None = None
    video_is_liked: bool = Field(default=False, description="视频是否已点赞")
    video_status: str
    description: str | None = None
    created_time: datetime | None = None
    updated_time: datetime | None = None


class TryonHistoryGroupedOutSchema(BaseModel):
    """按批次分组的试穿记录响应"""

    batch_id: int = Field(description="批次ID")
    records: list[TryonHistoryOutSchema] = Field(description="该批次下的记录列表")
    created_time: datetime | None = Field(None, description="批次创建时间（取第一条记录时间）")
