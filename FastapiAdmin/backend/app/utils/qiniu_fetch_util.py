"""七牛云异步拉取上传工具（用于同步临时URL到七牛云）"""
import asyncio
from typing import Tuple
from urllib.parse import urlparse

from qiniu import Auth, BucketManager

from app.config.setting import settings
from app.core.logger import log


def _build_qiniu_client() -> BucketManager | None:
    access_key = settings.QINIU_ACCESS_KEY
    secret_key = settings.QINIU_SECRET_KEY
    if not access_key or not secret_key:
        log.warning("七牛云 AccessKey/SecretKey 未配置，跳过同步上传")
        return None
    q = Auth(access_key, secret_key)
    return BucketManager(q)


def _extract_filename_from_url(url: str) -> str:
    """从URL中提取原始文件名（不包含query参数）"""
    parsed = urlparse(url)
    path = parsed.path
    filename = path.split("/")[-1]
    if not filename:
        return "unnamed_file"
    return filename


async def async_fetch_to_qiniu(
    source_url: str,
    key: str,
    bucket_name: str | None = None,
) -> Tuple[bool, str]:
    """
    异步将远程 URL 的资源拉取到七牛云存储（使用 BucketManager.fetch）。

    Args:
        source_url: 远程资源的 URL（临时URL）
        key: 上传到七牛云后的文件路径/键名
        bucket_name: 存储空间名称，默认使用 settings.QINIU_BUCKET_NAME

    Returns:
        (success, result_url_or_error_message)
    """
    if not source_url:
        return False, "source_url 为空"

    bucket = _build_qiniu_client()
    if bucket is None:
        return False, "七牛云未配置"

    bucket_to_use = bucket_name or settings.QINIU_BUCKET_NAME
    if not bucket_to_use:
        return False, "七牛云存储空间未配置"

    domain = settings.QINIU_DOMAIN
    if not domain:
        return False, "七牛云域名未配置"

    def _sync_fetch() -> Tuple[bool, str]:
        try:
            ret, info = bucket.fetch(source_url, bucket_to_use, key)
            if info.status_code == 200 or info.status_code == 201:
                persisted_url = f"{domain.rstrip('/')}/{key}"
                log.info(f"七牛云拉取成功: {source_url} -> {persisted_url}")
                return True, persisted_url
            else:
                error_msg = f"七牛云拉取失败: status_code={info.status_code}, text={info.text}"
                log.warning(error_msg)
                return False, error_msg
        except Exception as e:
            error_msg = f"七牛云拉取异常: {e}"
            log.error(error_msg)
            return False, error_msg

    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _sync_fetch)


async def sync_image_url_to_qiniu(
    temp_image_url: str,
    record_id: int,
) -> Tuple[bool, str]:
    """
    同步试衣效果图临时URL到七牛云。

    Args:
        temp_image_url: 豆包API返回的临时图片URL
        record_id: 记录ID，用于生成分类目录

    Returns:
        (success, persisted_url_or_error_message)
    """
    if not temp_image_url:
        return False, "临时图片URL为空"

    original_filename = _extract_filename_from_url(temp_image_url)
    key = f"uploads/img/tryon/{record_id}/{original_filename}"
    return await async_fetch_to_qiniu(temp_image_url, key)


async def sync_video_url_to_qiniu(
    temp_video_url: str,
    record_id: int,
) -> Tuple[bool, str]:
    """
    同步试穿视频临时URL到七牛云。

    Args:
        temp_video_url: 豆包API返回的临时视频URL
        record_id: 记录ID，用于生成分类目录

    Returns:
        (success, persisted_url_or_error_message)
    """
    if not temp_video_url:
        return False, "临时视频URL为空"

    original_filename = _extract_filename_from_url(temp_video_url)
    key = f"uploads/video/tryon/{record_id}/{original_filename}"
    return await async_fetch_to_qiniu(temp_video_url, key)