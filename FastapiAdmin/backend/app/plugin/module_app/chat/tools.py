"""App 端聊天工具模块 - 包含试衣效果图生成等工具"""
import json

from app.core.logger import log


async def _get_sys_param_value(config_key: str) -> str | None:
    """
    从 Redis 缓存（优先）或 MySQL 查询 sys_param 表的 config_value。
    如果配置不存在或查询失败，返回 None。
    """
    redis_key = f"system_config:{config_key}"
    try:
        from app.core.redis import redis_client
        if redis_client:
            cached = await redis_client.get(redis_key)
            if cached:
                try:
                    obj = json.loads(cached)
                    return obj.get("config_value")
                except Exception:
                    pass
    except Exception:
        pass

    try:
        from sqlalchemy import select
        from app.api.v1.module_system.params.model import ParamsModel
        from app.core.database import async_db_session

        async with async_db_session() as session:
            result = await session.execute(
                select(ParamsModel.config_value).where(ParamsModel.config_key == config_key)
            )
            value = result.scalar()
            return value if value is not None else None
    except Exception as e:
        log.warning(f"查询系统配置 {config_key} 失败: {e}")
        return None


async def generate_tryon_image_tool(
    images: list[str],
    prompt: str | None = None,
    size: str = "2K",
    output_format: str = "png",
    watermark: bool = False,
) -> str:
    """
    生成 AI 试衣效果图。

    当用户发送了人物照片和服装照片，并表达想要"试穿"、"换装"、"看看效果"等意图时，
    AI 会自动调用此工具生成试衣效果图。

    参数:
        images: 图片URL列表，至少2张
                 - 第1张：人物照片（待换装的人物）
                 - 第2张及之后：服装照片（用户想要换上的服装）
        prompt: 生成提示词，默认从 sys_param 表 config_key=app_image_generation_prompt 读取
        size: 输出尺寸，支持 1K / 2K / 4K，默认 2K
        output_format: 输出格式，支持 png / jpg，默认 png
        watermark: 是否添加水印，默认 False

    返回:
        str: 生成的试衣效果图 URL
    """
    if not prompt:
        prompt = await _get_sys_param_value("app_image_generation_prompt") or "将这些图片上的衣物替换到图1的人物身上，实现换装效果"

    try:
        # 动态导入以避免循环依赖
        from app.plugin.module_app.tryon.service import generate_tryon_image

        log.info(f"[chat tryon] 生图提示词: {prompt}")
        image_url, _ = await generate_tryon_image(
            images=images,
            prompt=prompt,
            size=size,
            output_format=output_format,
            watermark=watermark,
        )
        return image_url

    except Exception as e:
        log.error(f"试衣图生成失败: {e}")
        return f"试衣图生成失败: {str(e)}"
