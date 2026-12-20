"""外部开放 API 专用依赖注入"""
import json

from fastapi import Depends, Request
from redis.asyncio.client import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.setting import settings
from app.core.database import async_db_session
from app.core.exceptions import CustomException
from app.core.open_security import OpenOAuth2Schema, OpenOAuth2SchemaOptional, decode_open_token
from app.core.redis_crud import RedisCURD
from app.open.schema import OpenAuthSchema

# Redis key 前缀
OPEN_ACCESS_TOKEN_PREFIX = "open:access_token:"
OPEN_REFRESH_TOKEN_PREFIX = "open:refresh_token:"


async def db_getter():
    async with async_db_session() as session:
        async with session.begin():
            yield session


async def redis_getter(request: Request) -> Redis:
    return request.app.state.redis


async def get_open_user(
    request: Request,
    db: AsyncSession = Depends(db_getter),
    redis: Redis = Depends(redis_getter),
    token: str = Depends(OpenOAuth2Schema),
) -> OpenAuthSchema:
    """外部 API 鉴权依赖"""
    if not token:
        raise CustomException(msg="认证已失效", code=10401, status_code=401)

    payload = decode_open_token(token)
    if not payload or payload.is_refresh:
        raise CustomException(msg="非法凭证", code=10401, status_code=401)

    user_info = json.loads(payload.sub)
    user_id = user_info.get("user_id")
    session_id = user_info.get("session_id")

    if not user_id or not session_id:
        raise CustomException(msg="认证已失效", code=10401, status_code=401)

    redis_crud = RedisCURD(redis)
    access_key = f"{OPEN_ACCESS_TOKEN_PREFIX}{session_id}"

    if not await redis_crud.exists(access_key):
        raise CustomException(msg="认证已失效，请重新登录", code=10401, status_code=401)

    # 滑动过期续期
    if settings.OPEN_TOKEN_SLIDING_EXPIRE:
        await redis_crud.expire(access_key, settings.OPEN_ACCESS_TOKEN_EXPIRE_MINUTES * 60)
        await redis_crud.expire(
            f"{OPEN_REFRESH_TOKEN_PREFIX}{session_id}",
            settings.OPEN_REFRESH_TOKEN_EXPIRE_MINUTES * 60,
        )

    return OpenAuthSchema(db=db, user_id=int(user_id))


class OpenAuthRequired:
    """外部 API 鉴权类（可扩展权限参数）"""

    async def __call__(self, auth: OpenAuthSchema = Depends(get_open_user)) -> OpenAuthSchema:
        return auth


async def get_open_user_optional(
    request: Request,
    db: AsyncSession = Depends(db_getter),
    redis: Redis = Depends(redis_getter),
    token: str | None = Depends(OpenOAuth2SchemaOptional),
) -> OpenAuthSchema:
    """外部 API 可选鉴权依赖：未登录时返回 user_id=None 的 OpenAuthSchema"""
    if not token:
        return OpenAuthSchema(db=db, user_id=None)

    try:
        payload = decode_open_token(token)
        if not payload or payload.is_refresh:
            return OpenAuthSchema(db=db, user_id=None)

        user_info = json.loads(payload.sub)
        user_id = user_info.get("user_id")
        session_id = user_info.get("session_id")

        if not user_id or not session_id:
            return OpenAuthSchema(db=db, user_id=None)

        redis_crud = RedisCURD(redis)
        access_key = f"{OPEN_ACCESS_TOKEN_PREFIX}{session_id}"

        if not await redis_crud.exists(access_key):
            return OpenAuthSchema(db=db, user_id=None)

        # 滑动过期续期
        if settings.OPEN_TOKEN_SLIDING_EXPIRE:
            await redis_crud.expire(access_key, settings.OPEN_ACCESS_TOKEN_EXPIRE_MINUTES * 60)
            await redis_crud.expire(
                f"{OPEN_REFRESH_TOKEN_PREFIX}{session_id}",
                settings.OPEN_REFRESH_TOKEN_EXPIRE_MINUTES * 60,
            )

        return OpenAuthSchema(db=db, user_id=int(user_id))
    except Exception:
        return OpenAuthSchema(db=db, user_id=None)


class OpenAuthOptional:
    """外部 API 可选鉴权类（未登录时 user_id=None，不抛异常）"""

    async def __call__(self, auth: OpenAuthSchema = Depends(get_open_user_optional)) -> OpenAuthSchema:
        return auth
