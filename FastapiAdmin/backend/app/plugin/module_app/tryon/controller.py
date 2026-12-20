"""试衣效果图 & 视频生成接口"""
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from fastapi.responses import JSONResponse

from app.common.response import ResponseSchema, SuccessResponse
from app.core.base_params import PaginationQueryParam
from app.core.open_dependencies import OpenAuthRequired
from app.open.schema import OpenAuthSchema

from .schema import (
    TryonFullGenerateOutSchema,
    TryonFullGenerateSchema,
    TryonGenerateOutSchema,
    TryonGenerateSchema,
    TryonVideoQuerySchema,
    TryonVideoSchema,
    TryonVideoTaskOutSchema,
)
from .service import TryonService

TryonRouter = APIRouter(prefix="/tryon", tags=["App - 试衣效果生成"])


@TryonRouter.post(
    "/image",
    summary="生成试衣效果图",
    description="根据多张图片（图1人物 + 图2服装）调用豆包 API 生成试衣效果图，结果保存到试穿记录",
    response_model=ResponseSchema[TryonGenerateOutSchema],
)
async def generate_tryon_image(
    data: TryonGenerateSchema,
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    result = await TryonService.generate_image_service(auth=auth, data=data)
    return SuccessResponse(data=result, msg="试衣效果图生成成功")


@TryonRouter.post(
    "/video",
    summary="提交视频生成任务",
    description="根据试穿记录ID（record_id）提交视频任务，通过 /video/query/{task_id} 轮询结果",
    response_model=ResponseSchema[TryonVideoTaskOutSchema],
)
async def generate_tryon_video(
    data: TryonVideoSchema,
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    result = await TryonService.generate_video_service(auth=auth, data=data)
    return SuccessResponse(data=result, msg="视频任务提交成功")


@TryonRouter.get(
    "/video/query/{task_id}",
    summary="查询视频生成任务状态",
    description="轮询视频任务状态，终态（succeeded/failed/cancelled/expired）时自动更新数据库记录",
    response_model=ResponseSchema[TryonVideoQuerySchema],
)
async def query_video_task(
    task_id: Annotated[str, Path(description="视频任务ID")],
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    result = await TryonService.query_video_service(auth=auth, task_id=task_id)
    return SuccessResponse(data=result, msg="查询成功")


@TryonRouter.get(
    "/history",
    summary="获取推荐结果历史",
    description="支持分页，按批次分组，同一个批次放到一个组里面",
)
async def get_history(
    page: Annotated[int, Query(description="页码", ge=1)] = 1,
    page_size: Annotated[int, Query(description="每页数量", ge=1, le=100)] = 10,
    auth: OpenAuthSchema = Depends(OpenAuthRequired()),
) -> JSONResponse:
    result = await TryonService.get_history_service(auth=auth, page=page, page_size=page_size)
    return SuccessResponse(data=result, msg="获取历史记录成功")

@TryonRouter.post(
    "/full",
    summary="一键生成试衣图 + 视频任务",
    description="先生成试衣效果图，再自动提交视频任务，所有结果保存到同一条试穿记录",
    response_model=ResponseSchema[TryonFullGenerateOutSchema],
)
async def full_generate(
    data: TryonFullGenerateSchema,
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    result = await TryonService.full_generate_service(auth=auth, data=data)
    return SuccessResponse(data=result, msg="生成成功")
