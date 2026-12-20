"""问题反馈 Schema"""
from enum import Enum

from pydantic import BaseModel, Field


class FeedbackCategory(str, Enum):
    """问题分类枚举"""
    FEATURE_SUGGESTION = "功能建议"
    BUG_FEEDBACK = "Bug反馈"
    USER_EXPERIENCE = "操作体验"
    OTHER = "其他问题"


class FeedbackCreateSchema(BaseModel):
    """问题反馈创建请求"""

    category: FeedbackCategory = Field(..., description="问题分类")
    content: str = Field(..., min_length=1, max_length=2000, description="反馈内容")
    image_urls: list[str] | None = Field(default=None, max_length=9, description="图片URL列表（最多9张）")
