"""融合认证 Schema"""
from pydantic import BaseModel, Field

from app.open.schema import OpenJWTOutSchema


class FusionAuthTokenSchema(BaseModel):
    """获取融合认证 Token 请求"""

    platform: str = Field(default="Android", description="平台类型：Android / iOS")
    duration_seconds: int = Field(default=3600, ge=1, le=86400, description="Token 有效期（秒），最大 86400")


class FusionAuthTokenOutSchema(BaseModel):
    """获取融合认证 Token 响应"""

    token: str = Field(description="认证 Token")
    message: str = Field(description="返回信息")
    request_id: str = Field(description="请求 ID")
    success: bool = Field(description="请求是否成功")
    scheme_code: str = Field(description="方案编码")


class FusionVerifySchema(BaseModel):
    """融合认证结果验证请求"""

    verify_token: str = Field(..., description="认证 Token（由获取 Token 接口返回）")


class FusionVerifyModelSchema(BaseModel):
    """融合认证 Model 数据结构"""

    phone_number: str | None = Field(None, description="脱敏手机号（如 180****1234）")
    verify_result: str | None = Field(None, description="认证结果：PASS / UNKNOWN")
    phone_score: int | None = Field(None, description="号码风险评分")


class FusionVerifyOutSchema(BaseModel):
    """融合认证结果验证响应（按期望格式返回）"""

    message: str = Field(description="返回信息")
    request_id: str = Field(description="请求 ID")
    model: FusionVerifyModelSchema | None = Field(None, description="认证结果数据")
    code: str = Field(description="状态码，OK 表示成功")
    success: bool = Field(description="请求是否成功")


class PhoneLoginSchema(BaseModel):
    """一键登录请求"""

    verify_token: str = Field(..., description="认证 Token（由获取 Token 接口返回）")


class PhoneLoginOutSchema(OpenJWTOutSchema):
    """一键登录响应"""

    is_new_user: bool = Field(default=False, description="是否为新注册用户")
    user_id: int | None = Field(default=None, description="用户ID")
