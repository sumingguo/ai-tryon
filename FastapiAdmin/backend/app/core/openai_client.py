"""共享 OpenAI 客户端单例（复用 HTTP 连接，避免重复 TLS 握手）"""
from __future__ import annotations

import httpx
from openai import AsyncOpenAI

from app.config.setting import settings
from app.core.logger import log

_client: AsyncOpenAI | None = None


def get_dashscope_client() -> AsyncOpenAI:
    """获取或创建共享的 DashScope AsyncOpenAI 客户端实例"""
    global _client
    if _client is None:
        # 自定义 httpx 客户端：延长 keep-alive 防止空闲连接被服务端关闭
        http_client = httpx.AsyncClient(
            limits=httpx.Limits(
                max_connections=20,
                max_keepalive_connections=10,
                keepalive_expiry=120,  # 保持连接 120 秒，远超服务端空闲超时
            ),
            timeout=httpx.Timeout(60.0, connect=10.0),
        )
        _client = AsyncOpenAI(
            api_key=settings.DASHSCOPE_API_KEY,
            base_url=settings.DASHSCOPE_BASE_URL,
            http_client=http_client,
        )
    return _client


async def warmup_dashscope_client() -> None:
    """预热 DashScope 客户端：提前建立 TLS 连接，消除首次请求的冷启动延迟"""
    if not settings.DASHSCOPE_API_KEY:
        log.warning("DASHSCOPE_API_KEY 未配置，跳过客户端预热")
        return
    try:
        client = get_dashscope_client()
        # 发送一次极低成本的 embedding 请求来建立 TLS 连接和 HTTP 连接池
        await client.embeddings.create(
            model="text-embedding-v4",
            input="warmup",
            encoding_format="float",
        )
        log.info("✅ DashScope 客户端预热完成（TLS 连接已建立）")
    except Exception as e:
        # 预热失败不影响正常使用，后续请求会自动建连
        log.warning(f"DashScope 客户端预热失败（不影响使用）: {e}")
