"""App 端问题反馈接口"""
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.common.response import ResponseSchema, SuccessResponse
from app.core.open_dependencies import OpenAuthRequired
from app.open.schema import OpenAuthSchema

from .schema import FeedbackCreateSchema
from .service import FeedbackService

FeedbackRouter = APIRouter(prefix="/feedback", tags=["App - 问题反馈"])


@FeedbackRouter.post(
    "/submit",
    summary="提交问题反馈",
    description="提交问题反馈，系统会将反馈内容通过邮件发送给管理员",
    response_model=ResponseSchema[dict],
)
async def submit_feedback(
    data: FeedbackCreateSchema,
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    result = await FeedbackService.submit_feedback_service(auth=auth, data=data)
    return SuccessResponse(data=result, msg="提交成功")
