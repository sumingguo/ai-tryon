"""通用接口 - App 端"""
from typing import Annotated

from fastapi import APIRouter, Depends, Query, UploadFile
from fastapi.responses import JSONResponse

from app.common.response import ResponseSchema, SuccessResponse
from app.core.open_dependencies import OpenAuthRequired
from app.open.schema import OpenAuthSchema

from .schema import QiniuUploadTokenSchema
from .service import CommonService

CommonRouter = APIRouter(prefix="/common", tags=["外部API - 通用"])


@CommonRouter.get(
    "/upload/token",
    summary="获取七牛云上传凭证",
    response_model=ResponseSchema[QiniuUploadTokenSchema],
)
async def get_upload_token(
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
    expires: int = Query(default=3600, ge=600, le=86400, description="凭证有效期（秒），600~86400"),
) -> JSONResponse:
    result = CommonService.get_qiniu_upload_token(expires=expires)
    return SuccessResponse(data=result, msg="获取成功")


@CommonRouter.post(
    "/file/upload",
    summary="上传文件",
    response_model=ResponseSchema[dict],
)
async def upload_file(
    file: UploadFile,
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    result = await CommonService.upload_to_qiniu(file=file)
    return SuccessResponse(data=result, msg="上传文件成功")
