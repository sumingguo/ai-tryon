"""融合认证接口"""
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from redis.asyncio.client import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import ResponseSchema, SuccessResponse
from app.core.dependencies import db_getter, redis_getter
from app.core.open_dependencies import OpenAuthRequired
from app.open.schema import OpenAuthSchema

from .schema import (
    FusionAuthTokenOutSchema,
    FusionAuthTokenSchema,
    FusionVerifyOutSchema,
    FusionVerifySchema,
    PhoneLoginSchema,
    PhoneLoginOutSchema,
)
from .service import get_fusion_auth_token, phone_login, verify_fusion_auth

FusionAuthRouter = APIRouter(prefix="/fusion_auth", tags=["App - 融合认证"])


@FusionAuthRouter.post(
    "/token",
    summary="获取融合认证 Token",
    description="一键认证场景下，首先调用此接口获取认证 Token 并渲染本机号码校验组件",
)
async def get_token(
    request: Request,
    data: FusionAuthTokenSchema,
) -> JSONResponse:
    device_os = request.headers.get("Device-Os", "")
    bundle_id = request.headers.get("Bundle-Id", "") if device_os.lower() == "ios" else ""
    result = await get_fusion_auth_token(data=data, device_os=device_os, bundle_id=bundle_id)
    return SuccessResponse(data=result, msg="Token 获取成功")


@FusionAuthRouter.post(
    "/verify",
    summary="融合认证结果验证",
    description="用户在客户端完成一键认证后，调用此接口验证认证 Token 并获取认证结果",
    response_model=FusionVerifyOutSchema,
)
async def verify(
    data: FusionVerifySchema,
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    result = await verify_fusion_auth(data=data)
    return JSONResponse(content=result)


@FusionAuthRouter.post(
    "/phone_login",
    summary="一键登录",
    description="通过 verify_token 调用融合认证获取手机号，自动注册或登录并返回 JWT Token",
    response_model=ResponseSchema[PhoneLoginOutSchema],
)
async def phone_login_view(
    request: Request,
    data: PhoneLoginSchema,
    redis: Annotated[Redis, Depends(redis_getter)],
    db: Annotated[AsyncSession, Depends(db_getter)],
) -> JSONResponse:
    # 提取请求头中的设备信息，非必传，没有则为空字符串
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
    
    result = await phone_login(
        request=request,
        verify_token=data.verify_token,
        device_info=device_info,
        redis=redis,
        db=db,
    )
    return SuccessResponse(data=result, msg="登录成功")
