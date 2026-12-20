"""App 端聊天会话管理接口"""
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from fastapi.responses import JSONResponse

from app.common.response import ResponseSchema, SuccessResponse
from app.core.open_dependencies import OpenAuthRequired
from app.core.router_class import OperationLogRoute
from app.open.schema import OpenAuthSchema

from .schema import (
    AiChatRequestSchema,
    AiChatResponseSchema,
    ChatSessionCreateSchema,
    ChatSessionUpdateSchema,
)
from .service import ChatService

ChatRouter = APIRouter(route_class=OperationLogRoute, prefix="/chat", tags=["App - 聊天会话管理"])


@ChatRouter.get(
    "/detail/{session_id}",
    summary="获取会话详情",
    description="获取会话详情",
    response_model=ResponseSchema,
)
async def get_session_detail_controller(
    session_id: Annotated[str, Path(description="会话ID")],
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    """获取会话详情"""
    result = await ChatService.get_session_service(auth=auth, session_id=session_id)
    return SuccessResponse(data=result, msg="获取会话详情成功")


@ChatRouter.get(
    "/list",
    summary="查询会话列表",
    description="查询会话列表",
    response_model=ResponseSchema,
)
async def get_session_list_controller(
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
    page: Annotated[int, Query(description="页码", ge=1)] = 1,
    page_size: Annotated[int, Query(description="每页数量", ge=1, le=100)] = 20,
) -> JSONResponse:
    """查询会话列表"""
    result_dict = await ChatService.page_service(
        auth=auth,
        page_no=page,
        page_size=page_size,
        search=None,
    )
    return SuccessResponse(data=result_dict, msg="查询会话列表成功")


@ChatRouter.post(
    "/create",
    summary="创建会话",
    description="创建会话",
    response_model=ResponseSchema,
)
async def create_session_controller(
    data: ChatSessionCreateSchema,
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    """创建会话"""
    result = await ChatService.create_service(auth=auth, data=data)
    if result:
        return SuccessResponse(data=result, msg="创建会话成功")
    return SuccessResponse(data=None, msg="创建会话失败")


@ChatRouter.put(
    "/update/{session_id}",
    summary="更新会话",
    description="更新会话",
    response_model=ResponseSchema,
)
async def update_session_controller(
    session_id: Annotated[str, Path(description="会话ID")],
    data: ChatSessionUpdateSchema,
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    """更新会话"""
    await ChatService.update_service(auth=auth, session_id=session_id, data=data)
    return SuccessResponse(data=None, msg="更新会话成功")


@ChatRouter.delete(
    "/delete",
    summary="删除会话",
    description="删除会话",
    response_model=ResponseSchema,
)
async def delete_session_controller(
    session_ids: list[str],
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    """删除会话"""
    await ChatService.delete_service(auth=auth, session_ids=session_ids)
    return SuccessResponse(data=None, msg="删除会话成功")


@ChatRouter.post(
    "/ai-chat",
    summary="AI 对话（非流式）",
    description="AI 对话接口，返回完整响应",
    response_model=ResponseSchema,
)
async def ai_chat_controller(
    data: AiChatRequestSchema,
    auth: Annotated[OpenAuthSchema, Depends(OpenAuthRequired())],
) -> JSONResponse:
    """AI 对话（非流式）"""
    result = await ChatService.chat_non_stream(
        message=data.message,
        session_id=data.session_id,
        auth=auth,
    )
    return SuccessResponse(
        data=AiChatResponseSchema(
            response=result["response"],
            session_id=result["session_id"],
            function_calls=result.get("function_calls"),
            action=result.get("action"),
        ),
        msg="对话成功",
    )
