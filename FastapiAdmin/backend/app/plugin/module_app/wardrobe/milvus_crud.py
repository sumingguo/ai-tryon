"""衣橱 Milvus 向量操作"""
from typing import TYPE_CHECKING

import app.core.milvus as milvus_module
from app.core.logger import log
from app.core.milvus import _WARDROBE_COLLECTION

if TYPE_CHECKING:
    pass


def _build_text(data: dict) -> str:
    """将衣物字段拼接为用于向量化的文本"""
    parts = [
        data.get("clothing_name") or "",
        data.get("category") or "",
        data.get("color") or "",
        data.get("style") or "",
        data.get("scene") or "",
        data.get("season") or "",
        data.get("tags") or "",
        data.get("description") or "",
    ]
    return " ".join(p for p in parts if p)


async def _embed_text(text: str) -> list[float] | None:
    """使用 DashScope text-embedding-v4 对文本向量化"""
    try:
        from app.core.openai_client import get_dashscope_client

        client = get_dashscope_client()
        completion = await client.embeddings.create(
            model="text-embedding-v4",
            input=text,
        )
        return completion.data[0].embedding
    except Exception as e:
        log.error(f"文本向量化失败: {e}")
        return None


async def insert_wardrobe_vector(wardrobe_data: dict) -> None:
    """
    将衣物数据写入 Milvus 向量数据库。
    wardrobe_data 为 WardrobeOutSchema.model_dump(mode='json') 的结果。
    写入失败只记录日志，不影响主流程。
    """
    if milvus_module.milvus_client is None:
        log.warning("Milvus 客户端未初始化，跳过向量写入")
        return

    text = _build_text(wardrobe_data)
    if not text.strip():
        log.warning("衣物文本为空，跳过向量写入")
        return

    vector = await _embed_text(text)
    if vector is None:
        return

    try:
        row = {
            "user_id": wardrobe_data["user_id"],
            "wardrobe_id": wardrobe_data["id"],
            "image_url": (wardrobe_data.get("image_url") or "")[:500],
            "clothing_name": (wardrobe_data.get("clothing_name") or "")[:200],
            "category": (wardrobe_data.get("category") or "")[:50],
            "color": (wardrobe_data.get("color") or "")[:50],
            "style": (wardrobe_data.get("style") or "")[:100],
            "scene": (wardrobe_data.get("scene") or "")[:100],
            "season": (wardrobe_data.get("season") or "")[:50],
            "min_temperature": float(wardrobe_data.get("min_temperature") or 0.0),
            "max_temperature": float(wardrobe_data.get("max_temperature") or 0.0),
            "tags": (wardrobe_data.get("tags") or "")[:500],
            "description": (wardrobe_data.get("description") or "")[:1000],
            "embedding": vector,
        }
        milvus_module.milvus_client.insert(collection_name=_WARDROBE_COLLECTION, data=[row])
        log.info(f"✅ 衣物向量写入 Milvus 成功: wardrobe_id={wardrobe_data['id']}")
    except Exception as e:
        log.error(f"❌ 衣物向量写入 Milvus 失败: {e}")


async def upsert_wardrobe_vector(wardrobe_data: dict, changed_fields: set[str] | None = None) -> None:
    """
    更新 Milvus 中的衣物向量数据。

    由于 Milvus 不支持直接更新向量，需要先删除旧记录再插入新记录。
    只有当影响向量生成的关键字段（clothing_name, category, color, style, scene, season, tags, description）发生变化时，
    才会重新生成向量；仅修改 image_url / status / weight / min_temperature / max_temperature 等字段时，
    只需更新元数据。

    Args:
        wardrobe_data: 最新的完整衣物数据（WardrobeOutSchema.model_dump 的结果）
        changed_fields: 本次修改的字段名集合，若为 None 则表示全量更新（重新生成向量）
    """
    if milvus_module.milvus_client is None:
        log.warning("Milvus 客户端未初始化，跳过向量更新")
        return

    client = milvus_module.milvus_client

    # 向量生成依赖的文本字段
    _VECTOR_FIELDS = {
        "clothing_name",
        "category",
        "color",
        "style",
        "scene",
        "season",
        "tags",
        "description",
    }

    wardrobe_id = wardrobe_data.get("id")
    user_id = wardrobe_data.get("user_id")
    if not wardrobe_id or not user_id:
        log.warning("衣物数据缺少 id 或 user_id，跳过向量更新")
        return

    # 先查询现有记录（用于获取旧记录的 auto_id）
    try:
        existing = client.query(
            collection_name=_WARDROBE_COLLECTION,
            filter=f"wardrobe_id == {wardrobe_id} and user_id == {user_id}",
            output_fields=["id"],
        )
    except Exception as e:
        log.error(f"查询 Milvus 旧记录失败: {e}")
        existing = []

    if not existing:
        log.warning(f"Milvus 中未找到 wardrobe_id={wardrobe_id} 的记录，跳过更新")
        return

    existing_id = existing[0]["id"]

    # 判断是否需要重新生成向量
    if changed_fields is None:
        need_revector = True
    else:
        need_revector = bool(changed_fields & _VECTOR_FIELDS)

    if need_revector:
        text = _build_text(wardrobe_data)
        if not text.strip():
            log.warning("衣物文本为空，跳过向量更新")
            return

        vector = await _embed_text(text)
        if vector is None:
            log.warning("向量生成失败，跳过向量更新")
            return

        row = {
            "user_id": user_id,
            "wardrobe_id": wardrobe_id,
            "image_url": (wardrobe_data.get("image_url") or "")[:500],
            "clothing_name": (wardrobe_data.get("clothing_name") or "")[:200],
            "category": (wardrobe_data.get("category") or "")[:50],
            "color": (wardrobe_data.get("color") or "")[:50],
            "style": (wardrobe_data.get("style") or "")[:100],
            "scene": (wardrobe_data.get("scene") or "")[:100],
            "season": (wardrobe_data.get("season") or "")[:50],
            "min_temperature": float(wardrobe_data.get("min_temperature") or 0.0),
            "max_temperature": float(wardrobe_data.get("max_temperature") or 0.0),
            "tags": (wardrobe_data.get("tags") or "")[:500],
            "description": (wardrobe_data.get("description") or "")[:1000],
            "embedding": vector,
        }
    else:
        # 仅更新元数据，不重新生成向量
        row = {
            "user_id": user_id,
            "wardrobe_id": wardrobe_id,
            "image_url": (wardrobe_data.get("image_url") or "")[:500],
            "min_temperature": float(wardrobe_data.get("min_temperature") or 0.0),
            "max_temperature": float(wardrobe_data.get("max_temperature") or 0.0),
        }

    try:
        # 删除旧记录
        client.delete(
            collection_name=_WARDROBE_COLLECTION,
            pks=[existing_id],
        )
        # 插入新记录
        client.insert(collection_name=_WARDROBE_COLLECTION, data=[row])
        log.info(f"✅ 衣物向量更新 Milvus 成功: wardrobe_id={wardrobe_id}, need_revector={need_revector}")
    except Exception as e:
        log.error(f"❌ 衣物向量更新 Milvus 失败: {e}")


async def delete_wardrobe_vector(wardrobe_id: int, user_id: int) -> None:
    """
    从 Milvus 向量数据库中删除衣物数据。
    """
    if milvus_module.milvus_client is None:
        log.warning("Milvus 客户端未初始化，跳过向量删除")
        return

    client = milvus_module.milvus_client

    try:
        # 查询需要删除的记录
        existing = client.query(
            collection_name=_WARDROBE_COLLECTION,
            filter=f"wardrobe_id == {wardrobe_id} and user_id == {user_id}",
            output_fields=["id"],
        )

        if not existing:
            log.info(f"Milvus 中未找到 wardrobe_id={wardrobe_id} 的记录，无需删除")
            return

        # 提取主键 id 并删除
        pks = [item["id"] for item in existing]
        client.delete(
            collection_name=_WARDROBE_COLLECTION,
            pks=pks,
        )
        log.info(f"✅ 衣物向量从 Milvus 删除成功: wardrobe_id={wardrobe_id}")
    except Exception as e:
        log.error(f"❌ 衣物向量从 Milvus 删除失败: {e}")

