from pymilvus import (
    CollectionSchema,
    DataType,
    FieldSchema,
    MilvusClient,
    MilvusException,
)
from pymilvus.milvus_client.index import IndexParams

from app.config.setting import settings
from app.core.logger import log


def _patch_pymilvus_skip_empty_search_fielddata() -> None:
    """
    部分 Milvus 服务端会在 SearchResult.fields_data 中附带 type=0（proto DataType.None）的占位项，
    pymilvus 2.6 HybridHits 无法解析从而抛出 Unsupported field type: 0。丢弃这些无效项不影响主键与 distance。
    """
    try:
        from pymilvus.client.search_result import HybridHits
    except ImportError:
        return
    _orig = HybridHits.__init__

    def _wrapped(
        self,
        start: int,
        end: int,
        all_pks: list,
        all_scores: list,
        fields_data: list,
        output_fields: list,
        highlight_results: list,
        pk_name: str,
    ) -> None:
        safe = [fd for fd in fields_data if int(getattr(fd, "type", 0)) != 0]
        _orig(self, start, end, all_pks, all_scores, safe, output_fields, highlight_results, pk_name)

    HybridHits.__init__ = _wrapped  # type: ignore[method-assign]


_patch_pymilvus_skip_empty_search_fielddata()

# 全局 Milvus 客户端
milvus_client: MilvusClient | None = None

# ================================================= #
# ***************** Collection 定义 *************** #
# ================================================= #

# 用户衣橱表
_WARDROBE_COLLECTION = "User_Wardrobe"

_wardrobe_fields = [
    FieldSchema(name="id", dtype=DataType.INT64, is_primary=True, auto_id=True),
    FieldSchema(name="user_id", dtype=DataType.INT64),
    FieldSchema(name="wardrobe_id", dtype=DataType.INT64),
    FieldSchema(name="image_url", dtype=DataType.VARCHAR, max_length=500),
    FieldSchema(name="clothing_name", dtype=DataType.VARCHAR, max_length=200),
    FieldSchema(name="category", dtype=DataType.VARCHAR, max_length=50),
    FieldSchema(name="color", dtype=DataType.VARCHAR, max_length=50),
    FieldSchema(name="style", dtype=DataType.VARCHAR, max_length=100),
    FieldSchema(name="scene", dtype=DataType.VARCHAR, max_length=100),
    FieldSchema(name="season", dtype=DataType.VARCHAR, max_length=50),
    FieldSchema(name="min_temperature", dtype=DataType.FLOAT),
    FieldSchema(name="max_temperature", dtype=DataType.FLOAT),
    FieldSchema(name="tags", dtype=DataType.VARCHAR, max_length=500),
    FieldSchema(name="description", dtype=DataType.VARCHAR, max_length=1000),
    FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=1024),
]

_wardrobe_schema = CollectionSchema(_wardrobe_fields, "User wardrobe collection")

# 索引配置：对 embedding 字段建立 IVF_FLAT 索引
def _build_wardrobe_index_params() -> IndexParams:
    index_params = IndexParams()
    index_params.add_index(
        field_name="embedding",
        index_type="IVF_FLAT",
        metric_type="COSINE",
        params={"nlist": 128},
    )
    return index_params


def search_user_wardrobe_by_embedding(
    client: MilvusClient,
    user_id: int,
    query_vector: list[float],
    limit: int = 30,
) -> list[tuple[int, float]] | None:
    """
    按向量检索用户衣橱，返回 (wardrobe_id, distance) 列表，顺序与相似度一致。

    采用「先 search 不拉标量字段 + 再 query 映射主键」的两段式，避免部分 Milvus / pymilvus 组合在
    解析 search 返回的 FieldData 时出现 ``Unsupported field type: 0``（服务端返回未识别类型枚举）。
    """
    if not query_vector:
        return []

    try:
        raw = client.search(
            collection_name=_WARDROBE_COLLECTION,
            data=[query_vector],
            filter=f"user_id == {user_id}",
            limit=limit,
            output_fields=None,
            anns_field="embedding",
            search_params={"metric_type": "COSINE", "params": {"nprobe": 16}},
        )
    except MilvusException as e:
        log.warning(f"Milvus search(无标量 output) 失败: {e}")
        return None
    except Exception as e:
        log.warning(f"Milvus search 异常: {e}")
        return None

    hits = raw[0] if raw else []
    pk_dist: list[tuple[int, float]] = []
    for h in hits:
        if not isinstance(h, dict):
            continue
        pk = h.get("id")
        if pk is None:
            continue
        try:
            ipk = int(pk)
        except (TypeError, ValueError):
            continue
        pk_dist.append((ipk, float(h.get("distance") or 0.0)))

    if not pk_dist:
        return []

    uniq_pks = list(dict.fromkeys(p[0] for p in pk_dist))
    in_list = "[" + ",".join(str(x) for x in uniq_pks) + "]"
    expr = f"id in {in_list} and user_id == {user_id}"
    q_limit = min(16384, max(len(uniq_pks), 1))

    try:
        rows = client.query(
            collection_name=_WARDROBE_COLLECTION,
            filter=expr,
            output_fields=["id", "wardrobe_id"],
            limit=q_limit,
        )
    except MilvusException as e:
        log.warning(f"Milvus query(主键→wardrobe_id) 失败: {e}")
        return None
    except Exception as e:
        log.warning(f"Milvus query 异常: {e}")
        return None

    id2wid: dict[int, int] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        rid = row.get("id")
        wid = row.get("wardrobe_id")
        if rid is None or wid is None:
            continue
        try:
            id2wid[int(rid)] = int(wid)
        except (TypeError, ValueError):
            continue

    out: list[tuple[int, float]] = []
    for ipk, dist in pk_dist:
        w = id2wid.get(ipk)
        if w is not None:
            out.append((w, dist))
    return out


# ================================================= #
# ***************** 初始化逻辑 ******************** #
# ================================================= #


def _ensure_collection(client: MilvusClient, collection_name: str, schema: CollectionSchema) -> None:
    """
    确保 collection 存在，不存在则创建并建立索引。
    """
    if client.has_collection(collection_name):
        log.warning(f"⚠️  Milvus collection '{collection_name}' 已存在，跳过创建")
        return

    client.create_collection(
        collection_name=collection_name,
        schema=schema,
    )
    log.info(f"✅ Milvus collection '{collection_name}' 创建成功")

    client.create_index(
        collection_name=collection_name,
        index_params=_build_wardrobe_index_params(),
    )
    log.info(f"✅ Milvus collection '{collection_name}' 索引创建成功")


def milvus_connect() -> MilvusClient:
    """
    连接 Milvus 并初始化所有 collection，返回客户端实例。
    """
    global milvus_client

    try:
        client = MilvusClient(
            uri=f"http://{settings.MILVUS_HOST}:{settings.MILVUS_PORT}"
        )
        milvus_client = client
        log.info(f"✅ Milvus 连接成功: {settings.MILVUS_HOST}:{settings.MILVUS_PORT}")
    except MilvusException as e:
        log.error(f"❌ Milvus 连接失败: {e}")
        raise

    # 初始化各 collection
    _ensure_collection(client, _WARDROBE_COLLECTION, _wardrobe_schema)

    return client


def milvus_disconnect() -> None:
    """
    关闭 Milvus 连接。
    """
    global milvus_client
    if milvus_client is not None:
        milvus_client.close()
        milvus_client = None
        log.info("✅ Milvus 连接已关闭")
