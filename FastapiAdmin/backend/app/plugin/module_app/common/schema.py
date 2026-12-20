"""通用模块 Schema"""
from pydantic import BaseModel, Field


class QiniuUploadTokenSchema(BaseModel):
    """七牛云上传凭证响应"""
    upload_token: str = Field(description="上传凭证")
    domain: str = Field(description="访问域名")
    bucket: str = Field(description="存储空间名")
    expires: int = Field(description="凭证有效期（秒）")
