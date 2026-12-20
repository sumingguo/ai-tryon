"""文字内容 Schema"""
from pydantic import BaseModel, ConfigDict, Field

from app.core.validator import DateTimeStr


class NoticeOutSchema(BaseModel):
    """文字内容响应"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="ID")
    notice_title: str = Field(description="标题")
    notice_type: str = Field(description="类型")
    notice_content: str | None = Field(None, description="内容")
    description: str | None = Field(None, description="描述")
    status: str = Field(description="状态")
    created_time: DateTimeStr | None = Field(None, description="创建时间")
    updated_time: DateTimeStr | None = Field(None, description="更新时间")
