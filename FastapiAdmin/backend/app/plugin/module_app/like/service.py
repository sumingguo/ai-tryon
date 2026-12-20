"""用户点赞业务逻辑"""
from app.config.setting import settings
from app.core.logger import log
from app.core.redis_crud import RedisCURD
from app.open.schema import OpenAuthSchema
from redis.asyncio import Redis

from .crud import UserLikeCRUD
from .schema import LikeListOutSchema, LikeOutSchema, LikeRequest

# Redis 缓存 key 前缀，格式: ai:like:count:{user_id}
LIKE_COUNT_CACHE_PREFIX = "ai:like:count:"
# 缓存过期时间（秒），24小时
LIKE_COUNT_CACHE_TTL = 60 * 60 * 24


def _like_count_cache_key(user_id: int) -> str:
    return f"{LIKE_COUNT_CACHE_PREFIX}{user_id}"


async def _get_like_count_from_cache(redis: Redis, user_id: int) -> int | None:
    """从 Redis 获取点赞总数，不存在返回 None"""
    try:
        redis_crud = RedisCURD(redis)
        val = await redis_crud.get(_like_count_cache_key(user_id))
        if val is not None:
            return int(val)
    except Exception as e:
        log.warning(f"读取点赞缓存失败: {e}")
    return None


async def _set_like_count_to_cache(redis: Redis, user_id: int, count: int) -> None:
    """写入点赞总数到 Redis"""
    try:
        redis_crud = RedisCURD(redis)
        await redis_crud.set(_like_count_cache_key(user_id), str(count), expire=LIKE_COUNT_CACHE_TTL)
    except Exception as e:
        log.warning(f"写入点赞缓存失败: {e}")


async def _incr_like_count(redis: Redis, user_id: int) -> int:
    """Redis 中点赞总数 +1，返回增加后的值"""
    key = _like_count_cache_key(user_id)
    try:
        new_val = await redis.incr(key)
        # 首次创建 key 时设置过期时间
        if new_val == 1:
            await redis.expire(key, LIKE_COUNT_CACHE_TTL)
        return new_val
    except Exception as e:
        log.warning(f"Redis incr 点赞失败: {e}")
        return 0


async def _decr_like_count(redis: Redis, user_id: int) -> int:
    """Redis 中点赞总数 -1，返回减少后的值（不低于0）"""
    key = _like_count_cache_key(user_id)
    try:
        new_val = await redis.decr(key)
        if new_val < 0:
            # 防止出现负数，修正为 0
            await redis.set(key, 0)
            return 0
        return new_val
    except Exception as e:
        log.warning(f"Redis decr 点赞失败: {e}")
        return 0


class UserLikeService:

    @classmethod
    async def like_service(cls, auth: OpenAuthSchema, data: LikeRequest) -> dict:
        """点赞/取消点赞，返回操作后是否处于点赞状态及点赞总数"""
        crud = UserLikeCRUD(auth.db)
        _, liked = await crud.like(
            user_id=auth.user_id,
            target_id=data.target_id,
            like_type=data.like_type,
        )

        # 获取用户点赞总数（优先从 Redis 缓存读取/更新）
        like_count = await cls._update_like_count_cache(auth, liked)

        return LikeOutSchema(liked=liked, like_count=like_count).model_dump()

    @classmethod
    async def _update_like_count_cache(
        cls, auth: OpenAuthSchema, liked: bool
    ) -> int:
        """更新 Redis 用户点赞总数缓存并返回当前总数"""
        if not settings.REDIS_ENABLE:
            # Redis 未启用，直接查数据库
            return await UserLikeCRUD(auth.db).count_likes_by_user(auth.user_id)

        redis: Redis | None = None
        try:
            redis = Redis.from_url(settings.REDIS_URI, encoding="utf-8", decode_responses=True)

            # 检查缓存是否存在
            cached = await _get_like_count_from_cache(redis, auth.user_id)
            if cached is not None:
                # 缓存存在，自增或自减
                if liked:
                    return await _incr_like_count(redis, auth.user_id)
                else:
                    return await _decr_like_count(redis, auth.user_id)

            # 缓存不存在，查库回填
            like_count = await UserLikeCRUD(auth.db).count_likes_by_user(auth.user_id)
            await _set_like_count_to_cache(redis, auth.user_id, like_count)
            return like_count
        except Exception as e:
            log.warning(f"Redis 点赞缓存操作失败，降级查库: {e}")
            return await UserLikeCRUD(auth.db).count_likes_by_user(auth.user_id)
        finally:
            if redis:
                try:
                    await redis.close()
                except Exception:
                    pass

    @classmethod
    async def like_list_service(
        cls, auth: OpenAuthSchema, page: int, page_size: int, like_type: str | None
    ) -> dict:
        """获取用户点赞列表（关联试穿记录）"""
        items, total = await UserLikeCRUD(auth.db).list_by_user_page(
            user_id=auth.user_id,
            like_type=like_type,
            page=page,
            page_size=page_size,
        )
        # 带水印的 URL 拼接（与 tryon history 接口保持一致）
        result_items = []
        for item in items:
            img_url = item.get("image_result_url")
            if img_url and img_url.endswith(".png"):
                item["image_result_url"] = f"{img_url}-ai_tryon"
            vid_url = item.get("video_result_url")
            if vid_url and vid_url.endswith(".mp4"):
                item["video_result_url"] = f"{vid_url[:-4]}-watermark.mp4"
            result_items.append(LikeListOutSchema(**item).model_dump(mode="json"))

        return {
            "items": result_items,
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    @classmethod
    async def check_liked_service(
        cls, auth: OpenAuthSchema, target_id: int, like_type: str
    ) -> dict:
        """检查当前用户是否已点赞某目标"""
        liked = await UserLikeCRUD(auth.db).check_liked(
            user_id=auth.user_id,
            target_id=target_id,
            like_type=like_type,
        )
        return LikeOutSchema(liked=liked).model_dump()
