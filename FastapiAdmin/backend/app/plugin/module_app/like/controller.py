"""App 端用户点赞接口"""
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse

from app.common.response import ResponseSchema, SuccessResponse
from app.core.open_dependencies import OpenAuthRequired
from app.core.router_class import OperationLogRoute
from app.open.schema import OpenAuthSchema

from .schema import LikeListSchema, LikeOutSchema, LikeRequest
from .service import UserLikeService

LikeRouter = APIRouter(prefix="/like", tags=["App - 用户点赞"], route_class=OperationLogRoute)


@LikeRouter.post(
    "/toggle",
    summary="点赞/取消点赞",
    description="对目标资源发起点赞或取消点赞（同一目标重复调用为切换操作）",
    response_model=ResponseSchema[LikeOutSchema],
)
async def toggle_like(
    data: LikeRequest,
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    result = await UserLikeService.like_service(auth=auth, data=data)
    msg = "点赞成功" if result["liked"] else "已取消点赞"
    return SuccessResponse(data=result, msg=msg)


@LikeRouter.get(
    "/check",
    summary="检查是否已点赞",
    description="查询当前用户对指定目标是否已点赞",
    response_model=ResponseSchema[LikeOutSchema],
)
async def check_like(
    target_id: Annotated[int, Query(description="目标ID")],
    like_type: Annotated[str, Query(description="点赞类型(video:视频 image:图片 article:文章 outfit:穿搭)")],
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    result = await UserLikeService.check_liked_service(
        auth=auth, target_id=target_id, like_type=like_type
    )
    return SuccessResponse(data=result, msg="获取成功")


@LikeRouter.get(
    "/list",
    summary="获取点赞列表",
    description="分页查询当前用户的点赞列表（关联试穿记录，返回图片、视频URL及描述）",
    response_model=ResponseSchema[LikeListSchema],
)
async def get_like_list(
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
    page: Annotated[int, Query(ge=1, description="页码")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="每页数量")] = 20,
    like_type: Annotated[str | None, Query(description="点赞类型筛选，为空则返回全部类型")] = None,
) -> JSONResponse:
    result = await UserLikeService.like_list_service(
        auth=auth, page=page, page_size=page_size, like_type=like_type
    )
    return SuccessResponse(data=result, msg="获取成功")
