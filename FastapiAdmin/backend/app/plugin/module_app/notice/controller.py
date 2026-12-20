"""App 端文字内容接口"""
from typing import Annotated

from fastapi import APIRouter, Depends, Path
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import ResponseSchema, SuccessResponse
from app.core.dependencies import db_getter

from .schema import NoticeOutSchema
from .service import NoticeService

NoticeRouter = APIRouter(prefix="/notice", tags=["App - 文字内容"])


@NoticeRouter.get(
    "/{notice_type}",
    summary="获取指定类型的文字内容",
    description="根据 notice_type 获取已启用的内容（3: 关于我们 4: 用户协议 5: 隐私政策）",
    response_model=ResponseSchema[NoticeOutSchema],
)
async def get_notice(
    notice_type: Annotated[str, Path(description="类型: 3=关于我们 4=用户协议 5=隐私政策")],
    db: Annotated[AsyncSession, Depends(db_getter)],
) -> JSONResponse:
    result = await NoticeService.get_notice_service(db=db, notice_type=notice_type)
    return SuccessResponse(data=result, msg="获取成功")


@NoticeRouter.get(
    "",
    summary="获取所有已启用的文字内容",
    description="返回所有 status='0' 的文字内容列表",
    response_model=ResponseSchema[list[NoticeOutSchema]],
)
async def list_notice(
    db: Annotated[AsyncSession, Depends(db_getter)],
) -> JSONResponse:
    result = await NoticeService.list_notice_service(db=db)
    return SuccessResponse(data=result, msg="获取成功")
