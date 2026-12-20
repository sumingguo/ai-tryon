"""外部 API 认证 Schema"""
import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.open.schema import OpenJWTOutSchema


class SmsSendSchema(BaseModel):
    """发送验证码请求"""

    phone: str = Field(..., description="手机号")

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        if not re.match(r"^1[3-9]\d{9}$", v):
            raise ValueError("手机号格式不正确")
        return v


class SmsLoginSchema(BaseModel):
    """手机号验证码登录请求"""

    phone: str = Field(..., description="手机号")
    code: str = Field(..., description="验证码")

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        if not re.match(r"^1[3-9]\d{9}$", v):
            raise ValueError("手机号格式不正确")
        return v

    @field_validator("code")
    @classmethod
    def validate_code(cls, v: str) -> str:
        if len(v) != 6:
            raise ValueError("验证码格式错误")
        return v


class RefreshTokenSchema(BaseModel):
    """刷新 token 请求"""

    refresh_token: str = Field(..., description="刷新token")


# 登录响应
class LoginOutSchema(OpenJWTOutSchema):
    """手机号验证码登录响应"""

    is_new_user: bool = Field(default=False, description="是否为新注册用户")
    user_id: int | None = Field(default=None, description="用户ID")
