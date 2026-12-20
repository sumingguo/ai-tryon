"""用户接口"""
import json as json_util
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.common.response import ResponseSchema, SuccessResponse
from app.core.open_dependencies import OpenAuthRequired
from app.core.open_security import OpenOAuth2Schema, decode_open_token
from app.open.schema import OpenAuthSchema

from .crud import AiImageProcessCRUD
from .schema import (
    AiImageProcessOutSchema,
    AiUserOutSchema,
    AiUserUpdateSchema,
)
from .service import AiUserService

OpenUserRouter = APIRouter(prefix="/user", tags=["外部API - 用户"])

OPEN_ACCESS_TOKEN_PREFIX = "open:access_token:"
OPEN_REFRESH_TOKEN_PREFIX = "open:refresh_token:"


class AccountDeleteSchema(BaseModel):
    """账号注销请求"""
    confirm_delete: bool = Field(True, description="确认注销，必须为 true")


@OpenUserRouter.get(
    "/profile",
    summary="获取当前用户信息",
    response_model=ResponseSchema[AiUserOutSchema],
)
async def get_profile(
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    result = await AiUserService.get_profile_service(auth=auth)
    return SuccessResponse(data=result, msg="获取成功")


@OpenUserRouter.put(
    "/profile",
    summary="更新当前用户信息",
    response_model=ResponseSchema[AiUserOutSchema],
)
async def update_profile(
    data: AiUserUpdateSchema,
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    result = await AiUserService.update_profile_service(auth=auth, data=data)
    # 检查是否有图片处理任务
    if result.get("_image_processing"):
        msg = "更新成功，图片处理中"
        # 移除内部字段
        result.pop("_image_processing", None)
        process_record_id = result.pop("_process_record_id", None)
        result["image_processing"] = True
        result["process_record_id"] = process_record_id
    else:
        msg = "更新成功"
    return SuccessResponse(data=result, msg=msg)


@OpenUserRouter.get(
    "/image-process/{record_id}",
    summary="查询图像处理状态",
    response_model=ResponseSchema[AiImageProcessOutSchema],
)
async def get_image_process_status(
    record_id: int,
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    """查询图像处理记录状态"""
    crud = AiImageProcessCRUD(auth.db)
    result = await crud.get_by_id_and_user(record_id, auth.user_id)
    if not result:
        return SuccessResponse(data=None, msg="记录不存在")
    return SuccessResponse(
        data=AiImageProcessOutSchema.model_validate(result).model_dump(),
        msg="查询成功",
    )


@OpenUserRouter.get(
    "/image-process-list",
    summary="获取用户图像处理记录列表",
    response_model=ResponseSchema[list[AiImageProcessOutSchema]],
)
async def get_image_process_list(
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
    limit: int = Query(10, ge=1, le=50, description="返回记录数量"),
) -> JSONResponse:
    """获取用户的图像处理记录列表"""
    crud = AiImageProcessCRUD(auth.db)
    results = await crud.get_by_user_id(auth.user_id, limit=limit)
    data = [AiImageProcessOutSchema.model_validate(r).model_dump() for r in results]
    return SuccessResponse(data=data, msg="查询成功")


@OpenUserRouter.post(
    "/delete",
    summary="注销账号",
    response_model=ResponseSchema,
)
async def delete_account(
    request: Request,
    data: AccountDeleteSchema,
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    """注销当前用户账号"""
    from app.core.redis_crud import RedisCURD
    from fastapi.security.utils import get_authorization_scheme_param

    if not data.confirm_delete:
        return SuccessResponse(msg="请确认注销")

    authorization = request.headers.get("Authorization", "")
    _, token = get_authorization_scheme_param(authorization)
    payload = decode_open_token(token)
    user_info = json_util.loads(payload.sub)
    session_id = user_info.get("session_id", "")

    redis_crud = RedisCURD(request.app.state.redis)
    await redis_crud.delete(
        f"{OPEN_ACCESS_TOKEN_PREFIX}{session_id}",
        f"{OPEN_REFRESH_TOKEN_PREFIX}{session_id}",
    )

    await AiUserService.delete_account_service(auth=auth)
    return SuccessResponse(msg="账号已注销")
