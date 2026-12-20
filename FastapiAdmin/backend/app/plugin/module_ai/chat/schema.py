from dataclasses import dataclass
from typing import Any

from fastapi import Query
from pydantic import BaseModel, ConfigDict, Field

from app.core.validator import DateTimeStr


class ImageUrlContent(BaseModel):
    """图片URL内容"""
    type: str = "image_url"
    image_url: dict[str, Any] = Field(default_factory=dict, description="图片URL配置")


class TextContent(BaseModel):
    """文本内容"""
    type: str = "text"
    text: str = Field(default="", description="文本内容")


class ChatQuerySchema(BaseModel):
    """WebSocket聊天查询模型

    支持两种消息格式：
    1. 纯文本：{"message": "消息内容", "session_id": "xxx"}
    2. 多模态：{"message": "这是什么", "files": [{"url": "http://xxx/image.jpg"}], "session_id": "xxx"}
       或 content 格式：[{"type": "image_url", "image_url": {"url": "..."}}, {"type": "text", "text": "..."}]
    """
    message: str = Field(..., description="消息内容（当 content 为空时使用）")
    session_id: str | None = Field(None, description="会话ID")
    files: list[dict[str, Any]] | None = Field(None, description="文件信息列表，支持图片URL")
    content: list[dict[str, Any]] | None = Field(None, description="消息内容列表，支持图片和文本混合")
    client_ip: str | None = Field(None, description="客户端IP地址，用于获取用户地理位置（如天气查询）")


class ChatSessionCreateSchema(BaseModel):
    """创建会话模型"""
    title: str = Field(..., description="会话标题")


class ChatSessionUpdateSchema(BaseModel):
    """更新会话模型"""
    title: str = Field(..., description="会话标题")


class ChatSessionMessageSchema(BaseModel):
    """会话消息模型"""
    id: str = Field(..., description="消息ID")
    role: str = Field(..., description="消息角色")
    content: str = Field(..., description="消息内容")
    created_at: int | None = Field(None, description="创建时间(Unix时间戳)")

    model_config = ConfigDict(from_attributes=True)


@dataclass
class ChatSessionQueryParam:
    """会话查询参数"""
    def __init__(
        self,
        title: str | None = Query(None, description="会话标题"),
        created_at: list[DateTimeStr] | None = Query(
            None,
            description="创建时间范围",
            examples=["2025-01-01 00:00:00", "2025-12-31 23:59:59"],
        ),
        updated_at: list[DateTimeStr] | None = Query(
            None,
            description="更新时间范围",
            examples=["2025-01-01 00:00:00", "2025-12-31 23:59:59"],
        ),
    ) -> None:
        self.title = title
        self.created_at = created_at
        self.updated_at = updated_at


class AiChatRequestSchema(BaseModel):
    """AI 对话请求模型（非流式）"""
    message: str = Field(..., description="用户消息内容")
    session_id: str | None = Field(None, description="会话ID，不传则创建新会话")


class AiChatResponseSchema(BaseModel):
    """AI 对话响应模型（非流式）"""
    response: str = Field(..., description="AI 回复内容")
    session_id: str = Field(..., description="会话ID")
    function_calls: list[dict[str, Any]] | None = Field(None, description="函数调用信息")
    action: dict[str, Any] | None = Field(None, description="建议执行的操作")
