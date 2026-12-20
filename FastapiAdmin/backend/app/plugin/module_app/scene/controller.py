from typing import Annotated

from fastapi import APIRouter, Body, Depends, Path
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.module_system.auth.schema import AuthSchema
from app.common.response import ResponseSchema, SuccessResponse
from app.core.base_params import PaginationQueryParam
from app.core.base_schema import BatchSetAvailable
from app.core.dependencies import AuthPermission, db_getter
from app.core.logger import log
from app.core.router_class import OperationLogRoute

from .schema import TryonSceneAppSchema, TryonSceneCreateSchema, TryonSceneOutSchema, TryonSceneQueryParam, TryonSceneUpdateSchema
from .service import TryonSceneService

TryonSceneRouter = APIRouter(route_class=OperationLogRoute, prefix="/scene", tags=["试衣场景管理"])


@TryonSceneRouter.get(
    "/app/list",
    summary="[App] 获取启用场景列表",
    description="供App端调用，无需权限，返回所有启用的场景，按weight升序",
    response_model=ResponseSchema[list[TryonSceneAppSchema]],
)
async def get_scene_app_list(
    db: Annotated[AsyncSession, Depends(db_getter)],
) -> JSONResponse:
    auth = AuthSchema(db=db, check_data_scope=False)
    result = await TryonSceneService.app_list_service(auth=auth)
    log.info("App获取场景列表成功")
    return SuccessResponse(data=result, msg="获取场景列表成功")
