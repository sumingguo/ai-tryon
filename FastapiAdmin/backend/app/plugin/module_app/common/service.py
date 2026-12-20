"""通用业务逻辑 - App 端"""
import hashlib
import hmac
import json
import os
import time
import base64
from datetime import datetime

from fastapi import UploadFile
from qiniu import Auth, put_data

from app.config.setting import settings
from app.core.base_schema import UploadResponseSchema
from app.core.exceptions import CustomException
from app.core.logger import log
from app.utils.upload_util import UploadUtil


def _urlsafe_base64_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("utf-8")


def _qiniu_upload_token(access_key: str, secret_key: str, bucket: str, expires: int) -> str:
    """生成七牛云上传凭证"""
    policy = {
        "scope": bucket,
        "deadline": int(time.time()) + expires,
    }
    encoded_policy = _urlsafe_base64_encode(json.dumps(policy, separators=(",", ":")).encode("utf-8"))
    sign = hmac.new(secret_key.encode("utf-8"), encoded_policy.encode("utf-8"), hashlib.sha1)
    encoded_sign = _urlsafe_base64_encode(sign.digest())
    return f"{access_key}:{encoded_sign}:{encoded_policy}"


class CommonService:

    @classmethod
    def get_qiniu_upload_token(cls, expires: int = 3600) -> dict:
        """获取七牛云上传凭证"""
        if not settings.QINIU_ACCESS_KEY or not settings.QINIU_SECRET_KEY:
            raise CustomException(msg="七牛云配置未设置，请联系管理员")
        if not settings.QINIU_BUCKET_NAME:
            raise CustomException(msg="七牛云存储空间未配置，请联系管理员")

        token = _qiniu_upload_token(
            access_key=settings.QINIU_ACCESS_KEY,
            secret_key=settings.QINIU_SECRET_KEY,
            bucket=settings.QINIU_BUCKET_NAME,
            expires=expires,
        )
        return {
            "upload_token": token,
            "domain": settings.QINIU_DOMAIN,
            "bucket": settings.QINIU_BUCKET_NAME,
            "expires": expires,
        }

    @classmethod
    async def upload_to_qiniu(cls, file: UploadFile) -> dict:
        """上传文件到七牛云（复用 UploadUtil 校验逻辑，使用七牛云 SDK 上传）"""
        if not settings.QINIU_ACCESS_KEY or not settings.QINIU_SECRET_KEY:
            raise CustomException(msg="七牛云配置未设置，请联系管理员")
        if not settings.QINIU_BUCKET_NAME:
            raise CustomException(msg="七牛云存储空间未配置，请联系管理员")
        if not settings.QINIU_DOMAIN:
            raise CustomException(msg="七牛云域名未配置，请联系管理员")

        if not file or not file.filename:
            raise CustomException(msg="请选择要上传的文件")

        if not UploadUtil.check_path_traversal(file.filename):
            raise CustomException(msg="文件名包含非法字符")

        extension = UploadUtil.get_extension_from_filename(file.filename)
        if not extension:
            raise CustomException(msg="无法识别文件类型")

        UploadUtil.validate_file_extension(extension)
        UploadUtil.check_file_size(file)

        content = await file.read()
        UploadUtil.validate_file_content_type(content, extension)

        safe_filename = UploadUtil.generate_safe_filename(file.filename, extension)
        key = f"uploads/img/wardrobe/{datetime.now().strftime('%Y/%m/%d')}/{safe_filename}"

        file_url = await cls._upload_bytes_to_qiniu(content, key, safe_filename, file.filename, file.content_type)
        return UploadResponseSchema(
            file_path=key,
            file_name=safe_filename,
            origin_name=file.filename,
            file_url=file_url,
        ).model_dump()

    @classmethod
    async def _upload_bytes_to_qiniu(
        cls,
        file_content: bytes,
        key: str,
        safe_filename: str,
        origin_filename: str,
        mime_type: str = "image/png",
    ) -> str:
        """
        将 bytes 内容上传到七牛云，供 HTTP 接口和异步任务复用。
        """
        if not settings.QINIU_ACCESS_KEY or not settings.QINIU_SECRET_KEY:
            raise CustomException(msg="七牛云配置未设置，请联系管理员")
        if not settings.QINIU_BUCKET_NAME:
            raise CustomException(msg="七牛云存储空间未配置，请联系管理员")

        os.environ["QINIU_UPLOAD_HOST"] = "https://up.qiniup.com"
        q = Auth(settings.QINIU_ACCESS_KEY, settings.QINIU_SECRET_KEY)
        token = q.upload_token(settings.QINIU_BUCKET_NAME, key, 3600)

        ret, info = put_data(token, key, file_content, mime_type=mime_type)

        if info.status_code != 200:
            log.error(f"七牛云上传失败: {info}")
            raise CustomException(msg=f"七牛云上传失败: {info.error}")

        log.info(f"七牛云上传成功: {key}")

        domain = settings.QINIU_DOMAIN.rstrip("/")
        return f"{domain}/{key}"
