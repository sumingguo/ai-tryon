"""外部开放 API 公共 Schema"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.ext.asyncio import AsyncSession


class OpenAuthSchema(BaseModel):
    """外部 API 认证上下文"""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    user_id: int | None = Field(default=None, description="用户ID")
    db: AsyncSession = Field(description="数据库会话")


class OpenJWTPayloadSchema(BaseModel):
    """外部 API JWT 载荷"""

    sub: str = Field(..., description="用户标识（user_id）")
    is_refresh: bool = Field(default=False, description="是否为刷新token")
    exp: datetime | int = Field(..., description="过期时间")

    @model_validator(mode="after")
    def validate_sub(self):
        if not self.sub or not self.sub.strip():
            raise ValueError("sub 不能为空")
        return self


class OpenJWTOutSchema(BaseModel):
    """外部 API 登录响应"""

    model_config = ConfigDict(from_attributes=True)

    access_token: str = Field(..., description="访问token")
    refresh_token: str = Field(..., description="刷新token")
    token_type: str = Field(default="Bearer", description="token类型")
    expires_in: int = Field(..., description="access_token 过期时间(秒)")
