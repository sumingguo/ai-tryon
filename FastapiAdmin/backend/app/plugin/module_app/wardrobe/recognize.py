"""衣物图片 AI 识别服务（基于通义千问 qwen-vl）"""
import base64
import json

import httpx
from openai import AsyncOpenAI

from app.config.setting import settings
from app.core.logger import log

_RECOGNIZE_PROMPT = """请识别这张图片中的主体主要物品（仅包含：衣服、鞋子、包包、帽子、穿戴配饰），如果包含多个物品则按物品在整体画面的占比从大到小排序后，以 JSON 数组格式返回识别到的衣物信息，例如：
[
    {
        "clothing_name": "主要颜色+物品名称",
        "category": "类别(上装/下装/鞋子/包包/帽子/配饰)",
        "color": "主要颜色",
        "style": "风格",
        "scene": "适用场景(日常/办公/户外等)",
        "season": "适用季节(春/夏/秋/冬/四季)",
        "min_temperature": 最低适用温度数字,
        "max_temperature": 最高适用温度数字,
        "tags": "标签，逗号分隔",
        "description": "详细描述"
    }
]
请仅返回 JSON 内容，不要包含 Markdown 格式化代码块。"""


async def _image_url_to_base64(url: str) -> str | None:
    """将图片 URL 转为 base64 data URI，绕过外部 URL 访问限制"""
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(url)
            resp.raise_for_status()
        ext = url.split(".")[-1].lower().split("?")[0]
        mime = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp", "png": "image/png"}.get(ext, "image/png")
        b64 = base64.b64encode(resp.content).decode("utf-8")
        return f"data:{mime};base64,{b64}"
    except Exception as e:
        log.error(f"图片转 base64 失败: {e}")
        return None


async def recognize_clothing(image_url: str) -> dict | None:
    """
    调用通义千问 qwen-vl 识别衣物信息

    返回识别结果 dict，识别失败返回 None
    """
    content = None
    try:
        client = AsyncOpenAI(
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_BASE_URL,
        )
        completion = await client.chat.completions.create(
            model=settings.DASHSCOPE_VISION_MODEL,
            messages=[{
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": image_url}},
                    {"type": "text", "text": _RECOGNIZE_PROMPT},
                ],
            }],
        )
        content = completion.choices[0].message.content
        content = content.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        items = json.loads(content)
        print(items)
        # 支持数组格式：默认取第一个，若存在分类为包包的物品则返回该物品
        if isinstance(items, list) and items:
            result = items[0]
        elif isinstance(items, dict):
            result = items
        else:
            log.error(f"AI 识别结果格式异常: {content!r}")
            return None
        log.info(f"AI 识别衣物成功: {result.get('clothing_name')}")
        return result
    except json.JSONDecodeError as e:
        log.error(f"AI 识别结果解析失败: {e}, content={content!r}")
        return None
    except Exception as e:
        log.error(f"AI 识别衣物失败: {e}")
        return None
