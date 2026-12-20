"""用户点赞 Schema"""

from pydantic import BaseModel, ConfigDict, Field

from app.core.validator import DateTimeStr


class LikeRequest(BaseModel):
    """点赞/取消点赞请求"""

    target_id: int = Field(..., description="目标ID")
    like_type: str = Field(..., description="点赞类型(video:视频 image:图片 article:文章 outfit:穿搭)")


class LikeOutSchema(BaseModel):
    """点赞操作响应"""

    liked: bool = Field(..., description="当前是否已点赞(true:已点赞 false:未点赞)")
    like_count: int = Field(0, description="目标点赞总数")


class LikeListOutSchema(BaseModel):
    """点赞列表项（关联试穿记录）"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="点赞记录ID")
    uuid: str = Field(description="点赞记录唯一ID")
    target_id: int = Field(description="目标ID(试穿记录ID)")
    like_type: str = Field(description="点赞类型")
    status: int = Field(description="状态(1:点赞 0:取消点赞)")
    created_time: DateTimeStr | None = Field(None, description="点赞时间")
    # 关联的试穿记录字段
    image_result_url: str | None = Field(None, description="试穿效果图URL")
    video_result_url: str | None = Field(None, description="试穿视频URL")
    description: str | None = Field(None, description="备注/描述")


class LikeListSchema(BaseModel):
    """点赞列表分页响应"""

    items: list[LikeListOutSchema] = Field(default_factory=list, description="点赞列表")
    total: int = Field(description="总数")
    page: int = Field(description="当前页")
    page_size: int = Field(description="每页数量")
