"""App 端衣橱接口"""
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from fastapi.responses import JSONResponse

from app.common.response import ResponseSchema, SuccessResponse
from app.core.open_dependencies import OpenAuthOptional, OpenAuthRequired
from app.open.schema import OpenAuthSchema

from .schema import (
    WardrobeCreateSchema,
    WardrobeListSchema,
    WardrobeOutSchema,
    WardrobeUpdateSchema,
    WardrobeUploadSchema,
)
from .service import WardrobeService

WardrobeRouter = APIRouter(prefix="/wardrobe", tags=["App - 用户衣橱"])


@WardrobeRouter.post(
    "/recognize",
    summary="AI 识别衣物图片（异步）",
    description="上传图片 URL 和指定分类，立即返回记录ID，后台异步执行 AI 识别。状态: 0待处理 1处理中 2成功 3失败",
    response_model=ResponseSchema[WardrobeOutSchema],
)
async def recognize_wardrobe(
    data: WardrobeUploadSchema,
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    result = await WardrobeService.recognize_service(auth=auth, data=data)
    return SuccessResponse(data=result, msg="已提交识别任务")


@WardrobeRouter.get(
    "/categories",
    summary="获取衣橱分类列表",
    description="查询衣橱分类列表，已登录用户返回系统分类+个人分类，未登录用户仅返回系统分类",
    response_model=ResponseSchema[list[dict]],
)
async def get_wardrobe_categories(
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthOptional())],
) -> JSONResponse:
    result = await WardrobeService.categories_service(auth=auth)
    return SuccessResponse(data=result, msg="获取成功")


@WardrobeRouter.get(
    "/list",
    summary="获取衣橱列表",
    description="已登录用户返回个人衣橱列表，未登录用户返回空列表",
    response_model=ResponseSchema[WardrobeListSchema],
)
async def get_wardrobe_list(
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthOptional())],
    page: int = Query(default=1, ge=1, description="页码"),
    page_size: int = Query(default=20, ge=1, le=100, description="每页数量"),
    category: str | None = Query(default=None, description="分类筛选，为空则不过滤"),
    status: int | None = Query(default=None, description="状态筛选(0/null:全部 2:仅识别成功)"),
) -> JSONResponse:
    result = await WardrobeService.list_service(auth=auth, page=page, page_size=page_size, category=category, status=status)
    return SuccessResponse(data=result, msg="获取成功")


@WardrobeRouter.get(
    "/detail/{id}",
    summary="获取衣物详情",
    response_model=ResponseSchema[WardrobeOutSchema],
)
async def get_wardrobe_detail(
    id: Annotated[int, Path(description="衣物ID")],
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    result = await WardrobeService.detail_service(auth=auth, item_id=id)
    return SuccessResponse(data=result, msg="获取成功")


@WardrobeRouter.post(
    "/create",
    summary="新增衣物",
    description="AI 识别确认后调用此接口保存衣物信息",
    response_model=ResponseSchema[WardrobeOutSchema],
)
async def create_wardrobe(
    data: WardrobeCreateSchema,
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    result = await WardrobeService.create_service(auth=auth, data=data)
    return SuccessResponse(data=result, msg="添加成功")


@WardrobeRouter.put(
    "/update/{id}",
    summary="更新衣物信息",
    response_model=ResponseSchema[WardrobeOutSchema],
)
async def update_wardrobe(
    id: Annotated[int, Path(description="衣物ID")],
    data: WardrobeUpdateSchema,
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    result = await WardrobeService.update_service(auth=auth, item_id=id, data=data)
    return SuccessResponse(data=result, msg="更新成功")


@WardrobeRouter.delete(
    "/delete/{id}",
    summary="删除衣物",
    response_model=ResponseSchema[None],
)
async def delete_wardrobe(
    id: Annotated[int, Path(description="衣物ID")],
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    await WardrobeService.delete_service(auth=auth, item_id=id)
    return SuccessResponse(msg="删除成功")
