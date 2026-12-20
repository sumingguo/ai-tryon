"""App 端穿搭推荐接口"""
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request
from fastapi.responses import JSONResponse

from app.common.response import ResponseSchema, SuccessResponse
from app.core.open_dependencies import OpenAuthRequired
from app.core.router_class import OperationLogRoute
from app.open.schema import OpenAuthSchema

from .schema import OutfitRecommendRequest, OutfitRecommendResponse, OutfitResultSchema
from .service import OutfitService

OutfitRouter = APIRouter(prefix="/outfit", tags=["外部API - 穿搭推荐"], route_class=OperationLogRoute)


@OutfitRouter.post(
    "/recommend",
    summary="发起穿搭推荐",
    description="异步启动穿搭推荐工作流，立即返回 batch_id",
    response_model=ResponseSchema[OutfitRecommendResponse],
)
async def recommend_outfit(
    request: Request,
    data: OutfitRecommendRequest,
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    # 提取用户 IP：X-Forwarded-For > X-Real-IP > request.client.host
    user_ip = (
        request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
        or request.headers.get("X-Real-IP", "")
        or (request.client.host if request.client else "")
    )
    result = await OutfitService.recommend_service(auth=auth, data=data, user_ip=user_ip)
    return SuccessResponse(data=result, msg="推荐任务已提交")


@OutfitRouter.get(
    "/result/{batch_id}",
    summary="查询批次推荐结果",
    description="按 batch_id 查询穿搭推荐结果列表",
    response_model=ResponseSchema[list[OutfitResultSchema]],
)
async def get_outfit_result(
    batch_id: Annotated[int, Path(description="批次ID")],
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    result = await OutfitService.get_result_service(auth=auth, batch_id=batch_id)
    return SuccessResponse(data=result, msg="获取成功")


@OutfitRouter.get(
    "/latest",
    summary="查询最新推荐结果",
    description="查询当前用户最新一批穿搭推荐结果",
    response_model=ResponseSchema[list[OutfitResultSchema]],
)
async def get_latest_outfit(
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    result = await OutfitService.get_latest_service(auth=auth)
    return SuccessResponse(data=result, msg="获取成功")
