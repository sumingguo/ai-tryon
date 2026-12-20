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

from .service import AiUserService
from .schema import AiUserCreateSchema, AiUserUpdateSchema, AiUserQueryParam

AiUserRouter = APIRouter(prefix='/ai_user', tags=["用户列表模块"]) 

@AiUserRouter.get(
    "/detail/{id}",
    summary="获取用户列表详情",
    description="获取用户列表详情"
)
async def get_ai_user_detail_controller(
    id: int = Path(..., description="ID"),
    auth: AuthSchema = Depends(AuthPermission(["module_gencode:ai_user:query"]))
) -> JSONResponse:
    """
    获取用户列表详情接口
    
    参数:
    - id: int - 数据ID
    - auth: AuthSchema - 认证信息
    
    返回:
    - JSONResponse - 包含用户列表详情的JSON响应
    """
    result_dict = await AiUserService.detail_ai_user_service(auth=auth, id=id)
    log.info(f"获取用户列表详情成功 {id}")
    return SuccessResponse(data=result_dict, msg="获取用户列表详情成功")

@AiUserRouter.get(
    "/list",
    summary="查询用户列表列表",
    description="查询用户列表列表"
)
async def get_ai_user_list_controller(
    page: PaginationQueryParam = Depends(),
    search: AiUserQueryParam = Depends(),
    auth: AuthSchema = Depends(AuthPermission(["module_gencode:ai_user:query"]))
) -> JSONResponse:
    """
    查询用户列表列表接口（数据库分页）
    
    参数:
    - page: PaginationQueryParam - 分页参数
    - search: AiUserQueryParam - 查询参数
    - auth: AuthSchema - 认证信息
    
    返回:
    - JSONResponse - 包含用户列表列表的JSON响应
    """
    result_dict = await AiUserService.page_ai_user_service(
        auth=auth,
        page_no=page.page_no if page.page_no is not None else 1,
        page_size=page.page_size if page.page_size is not None else 10,
        search=search,
        order_by=page.order_by
    )
    log.info("查询用户列表列表成功")
    return SuccessResponse(data=result_dict, msg="查询用户列表列表成功")

@AiUserRouter.post(
    "/create",
    summary="创建用户列表",
    description="创建用户列表"
)
async def create_ai_user_controller(
    data: AiUserCreateSchema,
    auth: AuthSchema = Depends(AuthPermission(["module_gencode:ai_user:create"]))
) -> JSONResponse:
    """
    创建用户列表接口
    
    参数:
    - data: AiUserCreateSchema - 创建数据
    - auth: AuthSchema - 认证信息
    
    返回:
    - JSONResponse - 包含创建用户列表结果的JSON响应
    """
    result_dict = await AiUserService.create_ai_user_service(auth=auth, data=data)
    log.info("创建用户列表成功")
    return SuccessResponse(data=result_dict, msg="创建用户列表成功")

@AiUserRouter.put(
    "/update/{id}",
    summary="修改用户列表",
    description="修改用户列表"
)
async def update_ai_user_controller(
    data: AiUserUpdateSchema,
    id: int = Path(..., description="ID"),
    auth: AuthSchema = Depends(AuthPermission(["module_gencode:ai_user:update"]))
) -> JSONResponse:
    """
    修改用户列表接口
    
    参数:
    - id: int - 数据ID
    - data: AiUserUpdateSchema - 更新数据
    - auth: AuthSchema - 认证信息
    
    返回:
    - JSONResponse - 包含修改用户列表结果的JSON响应
    """
    result_dict = await AiUserService.update_ai_user_service(auth=auth, id=id, data=data)
    log.info("修改用户列表成功")
    return SuccessResponse(data=result_dict, msg="修改用户列表成功")

@AiUserRouter.delete(
    "/delete",
    summary="删除用户列表",
    description="删除用户列表"
)
async def delete_ai_user_controller(
    ids: list[int] = Body(..., description="ID列表"),
    auth: AuthSchema = Depends(AuthPermission(["module_gencode:ai_user:delete"]))
) -> JSONResponse:
    """
    删除用户列表接口
    
    参数:
    - ids: list[int] - 数据ID列表
    - auth: AuthSchema - 认证信息
    
    返回:
    - JSONResponse - 包含删除用户列表结果的JSON响应
    """
    await AiUserService.delete_ai_user_service(auth=auth, ids=ids)
    log.info(f"删除用户列表成功: {ids}")
    return SuccessResponse(msg="删除用户列表成功")

@AiUserRouter.patch(
    "/available/setting",
    summary="批量修改用户列表状态",
    description="批量修改用户列表状态"
)
async def batch_set_available_ai_user_controller(
    data: BatchSetAvailable,
    auth: AuthSchema = Depends(AuthPermission(["module_gencode:ai_user:patch"]))
) -> JSONResponse:
    """
    批量修改用户列表状态接口
    
    参数:
    - data: BatchSetAvailable - 批量修改状态数据
    - auth: AuthSchema - 认证信息
    
    返回:
    - JSONResponse - 包含批量修改用户列表状态结果的JSON响应
    """
    await AiUserService.set_available_ai_user_service(auth=auth, data=data)
    log.info(f"批量修改用户列表状态成功: {data.ids}")
    return SuccessResponse(msg="批量修改用户列表状态成功")

@AiUserRouter.post(
    '/export',
    summary="导出用户列表",
    description="导出用户列表"
)
async def export_ai_user_list_controller(
    search: AiUserQueryParam = Depends(),
    auth: AuthSchema = Depends(AuthPermission(["module_gencode:ai_user:export"]))
) -> StreamingResponse:
    """
    导出用户列表接口
    
    参数:
    - search: AiUserQueryParam - 查询参数
    - auth: AuthSchema - 认证信息
    
    返回:
    - StreamingResponse - 包含导出用户列表数据的流式响应
    """
    result_dict_list = await AiUserService.list_ai_user_service(search=search, auth=auth)
    export_result = await AiUserService.batch_export_ai_user_service(obj_list=result_dict_list)
    log.info('导出用户列表成功')
    return StreamResponse(
        data=bytes2file_response(export_result),
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition': 'attachment; filename=ai_user.xlsx'}
    )

@AiUserRouter.post(
    '/import',
    summary="导入用户列表",
    description="导入用户列表"
)
async def import_ai_user_list_controller(
    file: UploadFile,
    auth: AuthSchema = Depends(AuthPermission(["module_gencode:ai_user:import"]))
) -> JSONResponse:
    """
    导入用户列表接口
    
    参数:
    - file: UploadFile - 上传的Excel文件
    - auth: AuthSchema - 认证信息
    
    返回:
    - JSONResponse - 包含导入用户列表结果的JSON响应
    """
    batch_import_result = await AiUserService.batch_import_ai_user_service(file=file, auth=auth, update_support=True)
    log.info("导入用户列表成功")
    return SuccessResponse(data=batch_import_result, msg="导入用户列表成功")

@AiUserRouter.post(
    '/download/template',
    summary="获取用户列表导入模板",
    description="获取用户列表导入模板",
    dependencies=[Depends(AuthPermission(["module_gencode:ai_user:download"]))]
)
async def export_ai_user_template_controller() -> StreamingResponse:
    """
    获取用户列表导入模板接口
    
    返回:
    - StreamingResponse - 包含用户列表导入模板的流式响应
    """
    import_template_result = await AiUserService.import_template_download_ai_user_service()
    log.info('获取用户列表导入模板成功')
    return StreamResponse(
        data=bytes2file_response(import_template_result),
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition': 'attachment; filename=ai_user_template.xlsx'}
    )