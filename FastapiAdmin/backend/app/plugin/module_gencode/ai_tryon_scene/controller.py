# -*- coding: utf-8 -*-

from fastapi import APIRouter, Depends, UploadFile, Body, Path, Query
from fastapi.responses import StreamingResponse, JSONResponse

from app.common.response import SuccessResponse, StreamResponse
from app.core.dependencies import AuthPermission
from app.api.v1.module_system.auth.schema import AuthSchema
from app.core.base_params import PaginationQueryParam
from app.utils.common_util import bytes2file_response
from app.core.logger import log
from app.core.base_schema import BatchSetAvailable

from .service import AiTryonSceneService
from .schema import AiTryonSceneCreateSchema, AiTryonSceneUpdateSchema, AiTryonSceneQueryParam

AiTryonSceneRouter = APIRouter(prefix='/ai_tryon_scene', tags=["试衣场景模块"]) 

@AiTryonSceneRouter.get(
    "/detail/{id}",
    summary="获取试衣场景详情",
    description="获取试衣场景详情"
)
async def get_ai_tryon_scene_detail_controller(
    id: int = Path(..., description="ID"),
    auth: AuthSchema = Depends(AuthPermission(["module_gencode:ai_tryon_scene:query"]))
) -> JSONResponse:
    """
    获取试衣场景详情接口
    
    参数:
    - id: int - 数据ID
    - auth: AuthSchema - 认证信息
    
    返回:
    - JSONResponse - 包含试衣场景详情的JSON响应
    """
    result_dict = await AiTryonSceneService.detail_ai_tryon_scene_service(auth=auth, id=id)
    log.info(f"获取试衣场景详情成功 {id}")
    return SuccessResponse(data=result_dict, msg="获取试衣场景详情成功")

@AiTryonSceneRouter.get(
    "/list",
    summary="查询试衣场景列表",
    description="查询试衣场景列表"
)
async def get_ai_tryon_scene_list_controller(
    page: PaginationQueryParam = Depends(),
    search: AiTryonSceneQueryParam = Depends(),
    auth: AuthSchema = Depends(AuthPermission(["module_gencode:ai_tryon_scene:query"]))
) -> JSONResponse:
    """
    查询试衣场景列表接口（数据库分页）
    
    参数:
    - page: PaginationQueryParam - 分页参数
    - search: AiTryonSceneQueryParam - 查询参数
    - auth: AuthSchema - 认证信息
    
    返回:
    - JSONResponse - 包含试衣场景列表的JSON响应
    """
    result_dict = await AiTryonSceneService.page_ai_tryon_scene_service(
        auth=auth,
        page_no=page.page_no if page.page_no is not None else 1,
        page_size=page.page_size if page.page_size is not None else 10,
        search=search,
        order_by=page.order_by
    )
    log.info("查询试衣场景列表成功")
    return SuccessResponse(data=result_dict, msg="查询试衣场景列表成功")

@AiTryonSceneRouter.post(
    "/create",
    summary="创建试衣场景",
    description="创建试衣场景"
)
async def create_ai_tryon_scene_controller(
    data: AiTryonSceneCreateSchema,
    auth: AuthSchema = Depends(AuthPermission(["module_gencode:ai_tryon_scene:create"]))
) -> JSONResponse:
    """
    创建试衣场景接口
    
    参数:
    - data: AiTryonSceneCreateSchema - 创建数据
    - auth: AuthSchema - 认证信息
    
    返回:
    - JSONResponse - 包含创建试衣场景结果的JSON响应
    """
    result_dict = await AiTryonSceneService.create_ai_tryon_scene_service(auth=auth, data=data)
    log.info("创建试衣场景成功")
    return SuccessResponse(data=result_dict, msg="创建试衣场景成功")

@AiTryonSceneRouter.put(
    "/update/{id}",
    summary="修改试衣场景",
    description="修改试衣场景"
)
async def update_ai_tryon_scene_controller(
    data: AiTryonSceneUpdateSchema,
    id: int = Path(..., description="ID"),
    auth: AuthSchema = Depends(AuthPermission(["module_gencode:ai_tryon_scene:update"]))
) -> JSONResponse:
    """
    修改试衣场景接口
    
    参数:
    - id: int - 数据ID
    - data: AiTryonSceneUpdateSchema - 更新数据
    - auth: AuthSchema - 认证信息
    
    返回:
    - JSONResponse - 包含修改试衣场景结果的JSON响应
    """
    result_dict = await AiTryonSceneService.update_ai_tryon_scene_service(auth=auth, id=id, data=data)
    log.info("修改试衣场景成功")
    return SuccessResponse(data=result_dict, msg="修改试衣场景成功")

@AiTryonSceneRouter.delete(
    "/delete",
    summary="删除试衣场景",
    description="删除试衣场景"
)
async def delete_ai_tryon_scene_controller(
    ids: list[int] = Body(..., description="ID列表"),
    auth: AuthSchema = Depends(AuthPermission(["module_gencode:ai_tryon_scene:delete"]))
) -> JSONResponse:
    """
    删除试衣场景接口
    
    参数:
    - ids: list[int] - 数据ID列表
    - auth: AuthSchema - 认证信息
    
    返回:
    - JSONResponse - 包含删除试衣场景结果的JSON响应
    """
    await AiTryonSceneService.delete_ai_tryon_scene_service(auth=auth, ids=ids)
    log.info(f"删除试衣场景成功: {ids}")
    return SuccessResponse(msg="删除试衣场景成功")

@AiTryonSceneRouter.patch(
    "/available/setting",
    summary="批量修改试衣场景状态",
    description="批量修改试衣场景状态"
)
async def batch_set_available_ai_tryon_scene_controller(
    data: BatchSetAvailable,
    auth: AuthSchema = Depends(AuthPermission(["module_gencode:ai_tryon_scene:patch"]))
) -> JSONResponse:
    """
    批量修改试衣场景状态接口
    
    参数:
    - data: BatchSetAvailable - 批量修改状态数据
    - auth: AuthSchema - 认证信息
    
    返回:
    - JSONResponse - 包含批量修改试衣场景状态结果的JSON响应
    """
    await AiTryonSceneService.set_available_ai_tryon_scene_service(auth=auth, data=data)
    log.info(f"批量修改试衣场景状态成功: {data.ids}")
    return SuccessResponse(msg="批量修改试衣场景状态成功")

@AiTryonSceneRouter.post(
    '/export',
    summary="导出试衣场景",
    description="导出试衣场景"
)
async def export_ai_tryon_scene_list_controller(
    search: AiTryonSceneQueryParam = Depends(),
    auth: AuthSchema = Depends(AuthPermission(["module_gencode:ai_tryon_scene:export"]))
) -> StreamingResponse:
    """
    导出试衣场景接口
    
    参数:
    - search: AiTryonSceneQueryParam - 查询参数
    - auth: AuthSchema - 认证信息
    
    返回:
    - StreamingResponse - 包含导出试衣场景数据的流式响应
    """
    result_dict_list = await AiTryonSceneService.list_ai_tryon_scene_service(search=search, auth=auth)
    export_result = await AiTryonSceneService.batch_export_ai_tryon_scene_service(obj_list=result_dict_list)
    log.info('导出试衣场景成功')
    return StreamResponse(
        data=bytes2file_response(export_result),
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition': 'attachment; filename=ai_tryon_scene.xlsx'}
    )

@AiTryonSceneRouter.post(
    '/import',
    summary="导入试衣场景",
    description="导入试衣场景"
)
async def import_ai_tryon_scene_list_controller(
    file: UploadFile,
    auth: AuthSchema = Depends(AuthPermission(["module_gencode:ai_tryon_scene:import"]))
) -> JSONResponse:
    """
    导入试衣场景接口
    
    参数:
    - file: UploadFile - 上传的Excel文件
    - auth: AuthSchema - 认证信息
    
    返回:
    - JSONResponse - 包含导入试衣场景结果的JSON响应
    """
    batch_import_result = await AiTryonSceneService.batch_import_ai_tryon_scene_service(file=file, auth=auth, update_support=True)
    log.info("导入试衣场景成功")
    return SuccessResponse(data=batch_import_result, msg="导入试衣场景成功")

@AiTryonSceneRouter.post(
    '/download/template',
    summary="获取试衣场景导入模板",
    description="获取试衣场景导入模板",
    dependencies=[Depends(AuthPermission(["module_gencode:ai_tryon_scene:download"]))]
)
async def export_ai_tryon_scene_template_controller() -> StreamingResponse:
    """
    获取试衣场景导入模板接口
    
    返回:
    - StreamingResponse - 包含试衣场景导入模板的流式响应
    """
    import_template_result = await AiTryonSceneService.import_template_download_ai_tryon_scene_service()
    log.info('获取试衣场景导入模板成功')
    return StreamResponse(
        data=bytes2file_response(import_template_result),
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition': 'attachment; filename=ai_tryon_scene_template.xlsx'}
    )