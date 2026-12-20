"""外部 API 认证接口"""
import json
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from redis.asyncio.client import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import ResponseSchema, SuccessResponse
from app.core.open_dependencies import OpenAuthRequired, db_getter, redis_getter
from app.open.schema import OpenAuthSchema, OpenJWTOutSchema

from .schema import LoginOutSchema, RefreshTokenSchema, SmsLoginSchema, SmsSendSchema
from .service import OPEN_ACCESS_TOKEN_PREFIX, OpenAuthService

OpenAuthRouter = APIRouter(prefix="/auth", tags=["外部API - 认证"])


@OpenAuthRouter.post(
    "/sms/send",
    summary="发送短信验证码",
    response_model=ResponseSchema,
)
async def send_sms(
    data: SmsSendSchema,
    redis: Annotated[Redis, Depends(redis_getter)],
) -> JSONResponse:
    result = await OpenAuthService.send_sms_service(data=data, redis=redis)
    return SuccessResponse(data=result, msg="验证码已发送")


@OpenAuthRouter.post(
    "/login",
    summary="手机号验证码登录",
    response_model=ResponseSchema[LoginOutSchema],
)
async def login(
    request: Request,
    data: SmsLoginSchema,
    db: Annotated[AsyncSession, Depends(db_getter)],
    redis: Annotated[Redis, Depends(redis_getter)],
) -> JSONResponse:
    client_ip = request.headers.get("X-Forwarded-For") or request.client.host if request.client else ""
    if client_ip and "," in client_ip:
        client_ip = client_ip.split(",")[0].strip()

    device_info = {
        "app_version": request.headers.get("App-Version", ""),
        "device_id": request.headers.get("Device-Id", ""),
        "device_os": request.headers.get("Device-Os", ""),
        "device_model": request.headers.get("Device-Model", ""),
        "source": request.headers.get("Source", ""),
        "last_login_ip": client_ip,
    }

    result = await OpenAuthService.login_service(data=data, device_info=device_info, db=db, redis=redis)
    return SuccessResponse(data=result, msg="登录成功")


@OpenAuthRouter.post(
    "/refresh",
    summary="刷新 access_token",
    response_model=ResponseSchema[OpenJWTOutSchema],
)
async def refresh_token(
    data: RefreshTokenSchema,
    redis: Annotated[Redis, Depends(redis_getter)],
) -> JSONResponse:
    result = await OpenAuthService.refresh_token_service(data=data, redis=redis)
    return SuccessResponse(data=result, msg="刷新成功")


@OpenAuthRouter.post(
    "/logout",
    summary="退出登录",
    response_model=ResponseSchema,
)
async def logout(
    request: Request,
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
    redis: Annotated[Redis, Depends(redis_getter)],
) -> JSONResponse:
    # 从 token 中取出 session_id
    from app.core.open_security import decode_open_token
    from app.core.security import get_authorization_scheme_param  # noqa: F401
    from fastapi.security.utils import get_authorization_scheme_param

    authorization = request.headers.get("Authorization", "")
    _, token = get_authorization_scheme_param(authorization)
    import json as _json
    payload = decode_open_token(token)
    user_info = _json.loads(payload.sub)
    session_id = user_info.get("session_id", "")

    await OpenAuthService.logout_service(
        user_id=auth.user_id, session_id=session_id, redis=redis
    )
    return SuccessResponse(msg="退出成功")
