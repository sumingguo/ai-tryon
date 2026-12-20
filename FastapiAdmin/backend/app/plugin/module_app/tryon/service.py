"""试衣效果图 & 视频生成业务逻辑"""

from datetime import datetime

import httpx

from app.config.setting import settings
from app.core.exceptions import CustomException
from app.core.logger import log
from app.open.schema import OpenAuthSchema

from .crud import TryonHistoryCRUD
from .schema import TryonFullGenerateSchema, TryonGenerateSchema, TryonVideoSchema, TryonHistoryOutSchema, TryonHistoryGroupedOutSchema

# 豆包 API 配置
ARK_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"
IMAGE_GEN_MODEL = "doubao-seedream-5-0-260128"
VIDEO_GEN_MODEL = "doubao-seedance-1-5-pro-251215"


def _get_ark_headers() -> dict:
    api_key = getattr(settings, "ARK_API_KEY", "")
    if not api_key:
        raise CustomException(msg="ARK_API_KEY 未配置，请在环境变量中设置")
    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }


# ------------------------------------------------------------------ #
#  可独立调用的底层方法
# ------------------------------------------------------------------ #

async def generate_tryon_image(
    images: list[str],
    prompt: str = "将图1的服装换为图2的服装",
    size: str = "2K",
    output_format: str = "png",
    watermark: bool = False,
) -> tuple[str, dict]:
    """
    调用豆包 API 生成试衣效果图（可独立调用）

    Returns:
        (image_url, raw_response_dict)
    """
    # 直接传递图片 URL，无需转 base64
    payload = {
        "model": IMAGE_GEN_MODEL,
        "prompt": prompt,
        "image": images,
        "sequential_image_generation": "disabled",
        "size": size,
        "output_format": output_format,
        "watermark": watermark,
    }

    async with httpx.AsyncClient(timeout=120.0) as client:
        try:
            resp = await client.post(
                f"{ARK_BASE_URL}/images/generations",
                headers=_get_ark_headers(),
                json=payload,
            )
            resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            log.error(f"试衣图生成失败: {e.response.text}")
            raise CustomException(msg=f"试衣图生成失败: {e.response.status_code}")
        except httpx.RequestError as e:
            log.error(f"试衣图请求异常: {e}")
            raise CustomException(msg="试衣图生成请求失败，请稍后重试")

    data = resp.json()
    try:
        image_url: str = data["data"][0]["url"]
    except (KeyError, IndexError):
        log.error(f"试衣图响应解析失败: {data}")
        raise CustomException(msg="试衣图生成响应解析失败")

    log.info(f"试衣图生成成功: {image_url}")
    return image_url, data


async def generate_tryon_video(
    image_url: str,
    prompt: str = "模特展示服装效果，缓缓转身，自然流畅",
    ratio: str = "adaptive",
    duration: int = 5,
    watermark: bool = False,
) -> tuple[str, str, dict]:
    """
    调用豆包 API 提交视频生成任务（可独立调用）

    Returns:
        (task_id, status, raw_response_dict)
    """
    # 直接传递图片 URL，无需转 base64
    payload = {
        "model": VIDEO_GEN_MODEL,
        "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": image_url}},
        ],
        "generate_audio": True,
        "ratio": ratio,
        "duration": duration,
        "watermark": watermark,
    }

    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            resp = await client.post(
                f"{ARK_BASE_URL}/contents/generations/tasks",
                headers=_get_ark_headers(),
                json=payload,
            )
            resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            log.error(f"视频任务提交失败: {e.response.text}")
            raise CustomException(msg=f"视频任务提交失败: {e.response.status_code}")
        except httpx.RequestError as e:
            log.error(f"视频任务请求异常: {e}")
            raise CustomException(msg="视频任务提交请求失败，请稍后重试")

    data = resp.json()
    task_id: str = data.get("id") or data.get("task_id", "")
    status: str = data.get("status", "running")

    if not task_id:
        log.error(f"视频任务响应解析失败: {data}")
        raise CustomException(msg="视频任务提交响应解析失败")

    log.info(f"视频任务提交成功: task_id={task_id}, status={status}")
    return task_id, status, data


async def query_video_task(task_id: str) -> dict:
    """
    查询视频生成任务状态（可独立调用）

    Returns:
        {"task_id", "status", "video_url", "raw": ...}
    """
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            resp = await client.get(
                f"{ARK_BASE_URL}/contents/generations/tasks/{task_id}",
                headers=_get_ark_headers(),
            )
            resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            log.error(f"查询视频任务失败: {e.response.text}")
            raise CustomException(msg=f"查询视频任务失败: {e.response.status_code}")
        except httpx.RequestError as e:
            log.error(f"查询视频任务请求异常: {e}")
            raise CustomException(msg="查询视频任务请求失败，请稍后重试")

    data = resp.json()
    status: str = data.get("status", "running")
    video_url: str | None = None

    if status == "succeeded":
        content = data.get("content", {})
        # content 可能是 dict 或 list
        if isinstance(content, dict):
            video_url = content.get("video_url")
        elif isinstance(content, list) and content:
            video_url = content[0].get("video_url")

    return {"task_id": task_id, "status": status, "video_url": video_url, "raw": data}


# ------------------------------------------------------------------ #
#  Service 层（含数据库持久化）
# ------------------------------------------------------------------ #

class TryonService:

    @classmethod
    async def generate_image_service(cls, auth: OpenAuthSchema, data: TryonGenerateSchema) -> dict:
        """生成试衣效果图，并保存到试穿记录"""
        crud = TryonHistoryCRUD(auth.db)

        # 1. 先创建记录占位
        record = await crud.create(
            user_id=auth.user_id,
            scene_id=data.scene_id,
            images=data.images,
        )

        # 2. 调用 API 生成效果图
        image_url, raw = await generate_tryon_image(
            images=data.images,
            prompt=data.prompt,
            size=data.size,
            output_format=data.output_format,
            watermark=data.watermark,
        )

        # 3. 更新记录
        await crud.update_image_result(record.id, image_url, raw)

        return {"record_id": record.id, "image_url": image_url, "model": IMAGE_GEN_MODEL}

    @classmethod
    async def generate_video_service(cls, auth: OpenAuthSchema, data: TryonVideoSchema) -> dict:
        """根据试穿记录ID提交视频生成任务"""
        crud = TryonHistoryCRUD(auth.db)

        record = await crud.get_by_id(data.record_id, auth.user_id)
        if not record:
            raise CustomException(msg="试穿记录不存在或无权访问")
        if not record.image_result_url:
            raise CustomException(msg="该记录尚未生成效果图，无法提交视频任务")

        task_id, status, _ = await generate_tryon_video(
            image_url=record.image_result_url,
            prompt=data.prompt,
            ratio=data.ratio,
            duration=data.duration,
            watermark=data.watermark,
        )

        await crud.update_video_task(data.record_id, task_id)

        return {"record_id": data.record_id, "task_id": task_id, "status": status}

    @classmethod
    async def query_video_service(cls, auth: OpenAuthSchema, task_id: str) -> dict:
        """查询视频任务状态，成功则更新记录"""
        result = await query_video_task(task_id)
        status = result["status"]
        video_url = result["video_url"]
        raw = result["raw"]

        # 终态才写库（succeeded / failed / cancelled / expired）
        terminal_statuses = {"succeeded", "failed", "cancelled", "expired"}
        if status in terminal_statuses:
            crud = TryonHistoryCRUD(auth.db)
            await crud.update_video_result(task_id, video_url, status, raw)

        # 查出 record_id 返回给前端
        record_id: int | None = None
        if auth.db:
            crud = TryonHistoryCRUD(auth.db)
            record = await crud.get_by_video_task_id(task_id)
            if record:
                record_id = record.id

        return {
            "record_id": record_id,
            "task_id": task_id,
            "status": status,
            "video_url": video_url,
        }

    @classmethod
    async def get_history_service(cls, auth: OpenAuthSchema, page: int = 1, page_size: int = 10) -> dict:
        """获取按批次分组的历史记录"""
        crud = TryonHistoryCRUD(auth.db)
        grouped_data, total_batches = await crud.get_grouped_history_with_scene(
            user_id=auth.user_id,
            page=page,
            page_size=page_size,
        )
        
        # 将 ORM 模型转换为 Schema 字典
        result_items = []
        for group in grouped_data:
            records = []
            for item in group["records"]:
                record = item["record"]
                out = TryonHistoryOutSchema.model_validate(record)
                out.scene_name = item.get("scene_name")
                out.scene_cover_url = item.get("scene_cover_url")
                
                # 带水印的 URL 拼接（与 outfit result 接口保持一致）
                if out.image_result_url and out.image_result_url.endswith(".png"):
                    out.image_result_url = f"{out.image_result_url}-ai_tryon"
                if out.video_result_url and out.video_result_url.endswith(".mp4"):
                    out.video_result_url = f"{out.video_result_url[:-4]}-watermark.mp4"
                
                # 查询图片点赞状态
                if record.image_result_url:
                    from app.plugin.module_app.like.crud import UserLikeCRUD
                    like_crud = UserLikeCRUD(auth.db)
                    image_like = await like_crud.get_existing(
                        user_id=auth.user_id, 
                        target_id=record.id, 
                        like_type="image"
                    )
                    out.image_is_liked = image_like is not None and image_like.status == 1
                
                # 查询视频点赞状态
                if record.video_result_url:
                    from app.plugin.module_app.like.crud import UserLikeCRUD
                    like_crud = UserLikeCRUD(auth.db)
                    video_like = await like_crud.get_existing(
                        user_id=auth.user_id, 
                        target_id=record.id, 
                        like_type="video"
                    )
                    out.video_is_liked = video_like is not None and video_like.status == 1
                
                records.append(out.model_dump(mode="json"))
            # 确保 created_time 也是 JSON 可序列化的
            created_time = group["created_time"]
            if isinstance(created_time, datetime):
                created_time = created_time.isoformat()
                
            result_items.append({
                "batch_id": group["batch_id"],
                "created_time": created_time,
                "records": records
            })
            
        return {
            "items": result_items,
            "total": total_batches,
            "page": page,
            "page_size": page_size
        }

    @classmethod
    async def full_generate_service(cls, auth: OpenAuthSchema, data: TryonFullGenerateSchema) -> dict:
        """一键生成试衣图 + 提交视频任务，结果保存到同一条记录"""
        crud = TryonHistoryCRUD(auth.db)

        # 1. 创建记录
        record = await crud.create(
            user_id=auth.user_id,
            scene_id=data.scene_id,
            images=data.images,
        )

        # 2. 生成试衣效果图
        image_url, image_raw = await generate_tryon_image(
            images=data.images,
            prompt=data.image_prompt,
            size=data.size,
            watermark=data.watermark,
        )
        await crud.update_image_result(record.id, image_url, image_raw)

        # 3. 提交视频任务
        task_id, video_status, _ = await generate_tryon_video(
            image_url=image_url,
            prompt=data.video_prompt,
            duration=data.duration,
            watermark=data.watermark,
        )
        await crud.update_video_task(record.id, task_id)

        return {
            "record_id": record.id,
            "image_url": image_url,
            "video_task_id": task_id,
            "video_status": video_status,
        }
