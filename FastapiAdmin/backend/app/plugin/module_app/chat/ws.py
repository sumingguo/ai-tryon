"""App 端聊天 WebSocket 接口"""
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.logger import log
from app.core.open_security import decode_open_token
from app.core.router_class import OperationLogRoute
from app.core.redis_crud import RedisCURD
from app.core.open_dependencies import OPEN_ACCESS_TOKEN_PREFIX

from .schema import ChatQuerySchema
from .service import ChatService


def _get_client_ip(websocket: WebSocket) -> str | None:
    """从 WebSocket 连接中提取客户端 IP"""
    if websocket.client:
        return websocket.client.host
    headers = dict(websocket.headers)
    x_forwarded_for = headers.get("x-forwarded-for")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    x_real_ip = headers.get("x-real-ip")
    if x_real_ip:
        return x_real_ip
    return None

WS_CHAT = APIRouter(
    route_class=OperationLogRoute,
    prefix="/app/chat",
    tags=["App - 聊天 WebSocket"],
)


async def verify_open_token(token: str, redis) -> dict | None:
    """验证外部 API token"""
    try:
        payload = decode_open_token(token)
        if not payload or payload.is_refresh:
            return None

        user_info = json.loads(payload.sub)
        user_id = user_info.get("user_id")
        session_id = user_info.get("session_id")

        if not user_id or not session_id:
            return None

        redis_crud = RedisCURD(redis)
        access_key = f"{OPEN_ACCESS_TOKEN_PREFIX}{session_id}"

        if not await redis_crud.exists(access_key):
            return None

        return {"user_id": user_id, "session_id": session_id}
    except Exception:
        return None


@WS_CHAT.websocket("/ws", name="App端WebSocket聊天")
async def websocket_chat_controller(
    websocket: WebSocket,
) -> None:
    """
    App端WebSocket聊天接口

    支持三种消息格式：
    1. 纯文本：{"message": "消息内容", "session_id": "xxx"}
    2. 带图片URL：{"message": "这是什么", "files": [{"url": "http://xxx/image.jpg"}], "session_id": "xxx"}
    3. 多模态内容：{"content": [{"type": "image_url", "image_url": {"url": "..."}}, {"type": "text", "text": "..."}], "session_id": "xxx"}

    ws://127.0.0.1:8001/api/v1/app/chat/ws?token=xxx
    """
    await websocket.accept()

    token = websocket.query_params.get("token")
    if not token:
        log.warning(f"WebSocket连接未提供token: {websocket.client}")
        try:
            await websocket.send_text("未提供认证token，请重新登录")
        except RuntimeError:
            log.warning("WebSocket连接已关闭")
        finally:
            try:
                await websocket.close()
            except RuntimeError:
                pass
        return

    try:
        redis = websocket.app.state.redis
        user_info = await verify_open_token(token, redis)
        if not user_info:
            log.warning(f"WebSocket认证失败: {websocket.client}")
            await websocket.close(code=4001, reason="认证失败")
            return

        log.info(f"WebSocket连接已建立: {websocket.client} - 用户: {user_info['user_id']}")
        websocket.state.user_id = user_info["user_id"]

        from app.open.schema import OpenAuthSchema
        from app.core.database import async_db_session

        async with async_db_session() as db:
            auth = OpenAuthSchema(db=db, user_id=user_info["user_id"])

            while True:
                data = await websocket.receive_text()
                try:
                    message_data = json.loads(data)
                    if isinstance(message_data, dict):
                        if not message_data.get("client_ip"):
                            message_data["client_ip"] = _get_client_ip(websocket)
                    elif isinstance(message_data, str):
                        message_data = {"message": message_data, "client_ip": _get_client_ip(websocket)}
                    query = ChatQuerySchema(**message_data)
                    log.info(f"收到聊天查询: message={query.message}, has_files={query.files is not None}, has_content={query.content is not None}, files_url={[f.get('url') or f.get('uri') or f.get('path') for f in query.files] if query.files else None} - 会话ID: {query.session_id}")

                    chat_result = ChatService.chat_query(query=query, auth=auth)
                    async for chunk in chat_result:
                        if chunk:
                            try:
                                await websocket.send_text(chunk)
                            except RuntimeError:
                                log.warning("WebSocket连接已关闭，停止发送消息")
                                break
                except json.JSONDecodeError:
                    log.warning(f"收到非JSON消息: {data}")
                    try:
                        await websocket.send_text("消息格式错误，请发送JSON格式的消息")
                    except RuntimeError:
                        log.warning("WebSocket连接已关闭")
                        break
                except Exception as e:
                    log.error(f"处理消息时出错: {e}")
                    try:
                        await websocket.send_text(f"处理消息时出错: {str(e)}")
                    except RuntimeError:
                        log.warning("WebSocket连接已关闭")
                        break
    except Exception as e:
        log.warning(f"WebSocket聊天出错: {e}")
        try:
            await websocket.close()
        except RuntimeError:
            pass
        return
