"""聊天会话管理业务逻辑"""
from collections.abc import AsyncGenerator
from datetime import datetime
from difflib import SequenceMatcher
from typing import Any

from agno.run.team import TeamRunOutput
from agno.session.team import TeamSession
from agno.team import Team

from app.core.exceptions import CustomException
from app.core.logger import log
from app.open.schema import OpenAuthSchema

from .crud import ChatSessionCRUD
from .schema import (
    ChatQuerySchema,
    ChatSessionCreateSchema,
    ChatSessionUpdateSchema,
)
from .utils import AgnoFactory
from app.plugin.module_ai.chat.tools import get_city_by_ip


def _chunk_visible_text(chunk: Any) -> str:
    """从 Agno 流式事件中取出应对用户展示的文本增量（仅 content 字符串）。"""
    if chunk is None:
        return ""
    c = getattr(chunk, "content", None)
    if isinstance(c, str) and c:
        return c
    return ""


def _streaming_reconciliation_suffix(streamed: str, final: str | None) -> str:
    """
    流式 token 与最终落库/TeamRunOutput.content 偶发不一致（气温数字、年份、°C 等）。

    注意：SequenceMatcher 默认 autojunk=True 时，会把高频字符（如数字 0/2）当作 junk，
    导致「2026」等与年份相关的差异无法生成 insert/replace，补全为空。必须 autojunk=False。
    """
    if not final or not isinstance(final, str):
        return ""
    if streamed == final:
        return ""
    # 流式内容恰好为最终全文前缀时，只补尾部（常见：末尾未流完）
    if final.startswith(streamed):
        return final[len(streamed) :]
    sm = SequenceMatcher(None, streamed, final, autojunk=False)
    parts: list[str] = []
    for tag, _a1, _a2, b1, b2 in sm.get_opcodes():
        if tag in ("insert", "replace"):
            parts.append(final[b1:b2])
    return "".join(parts)


async def _stream_team_to_client(agent: Team, input_message: str) -> AsyncGenerator[str, None]:
    """Team.arun 流式输出，并在收到 TeamRunOutput 后与最终全文对齐补发缺失片段。"""
    accumulated = ""
    final_text: str | None = None
    async for chunk in agent.arun(input=input_message, stream=True, yield_run_output=True):
        if isinstance(chunk, TeamRunOutput):
            c = chunk.content
            final_text = c if isinstance(c, str) else (str(c) if c is not None else None)
            continue
        piece = _chunk_visible_text(chunk)
        if piece:
            accumulated += piece
            yield piece
    extra = _streaming_reconciliation_suffix(accumulated, final_text)
    if extra:
        log.debug(
            "[chat stream] reconciliation: streamed_len=%s final_len=%s extra_len=%s",
            len(accumulated),
            len(final_text or ""),
            len(extra),
        )
        yield extra


def _location_context_hint(city: str | None) -> str:
    """
    IP 定位仅作缺省参考，避免每条消息都强绑定「当前城市」从而覆盖多轮对话里已讨论的目的地。
    """
    if not city:
        return ""
    return (
        "【设备/IP 大致位置（仅当用户未在对话中提到具体城市、且询问本地/我这边天气时使用）】"
        f"{city}\n"
        "若上文或本轮已明确某地（如出差目的地），用户用「那边」「那里」「当地」指代时，必须延续该地，"
        "不要改用上述 IP 城市。\n"
    )


def _has_image_content(query: ChatQuerySchema) -> bool:
    """检查查询是否包含图像内容"""
    if query.content:
        for item in query.content:
            if isinstance(item, dict) and item.get("type") == "image_url":
                return True
    if query.files:
        for file in query.files:
            if isinstance(file, dict):
                url = file.get("url") or file.get("uri") or file.get("path")
                if url and any(ext in url.lower() for ext in [".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"]):
                    return True
    return False


def _build_multimodal_content(query: ChatQuerySchema) -> list[dict[str, Any]]:
    """构建多模态消息内容"""
    content: list[dict[str, Any]] = []
    if query.content:
        log.info(f"[chat vision] 使用 content 字段构建多模态内容: {query.content}")
        content = query.content
    else:
        if query.files:
            for file in query.files:
                if isinstance(file, dict):
                    url = file.get("url") or file.get("uri") or file.get("path")
                    log.info(f"[chat vision] 解析到文件URL: {url}")
                    if url:
                        content.append({
                            "type": "image_url",
                            "image_url": {"url": url}
                        })
        if query.message:
            content.append({
                "type": "text",
                "text": query.message
            })
    if not content and query.message:
        content = [{"type": "text", "text": query.message}]
    return content


async def _vision_analyze_images(multimodal_content: list[dict[str, Any]]) -> str:
    """用视觉模型分析图片，返回图片理解描述（基于 qwen-vl-plus 直接调 API）"""
    try:
        import uuid
        import base64
        import httpx
        from openai import AsyncOpenAI
        from app.config.setting import settings

        # 收集图片 URL
        image_entries: list[tuple[str, str]] = []  # (url, base64_data)
        for item in multimodal_content:
            if isinstance(item, dict) and item.get("type") == "image_url":
                raw_url = item.get("image_url", {}).get("url", "")
                if raw_url.startswith("data:"):
                    image_entries.append((raw_url, raw_url))
                elif raw_url.startswith("http"):
                    image_entries.append((raw_url, ""))

        if not image_entries:
            log.warning("[chat vision] 未找到有效图片URL")
            return ""

        log.info(f"[chat vision] 准备分析的图片URL: {[e[0] for e in image_entries]}")

        # 将外部 URL 图片转为 base64（绕过跨域/访问限制）
        content_parts: list[dict[str, Any]] = []
        for url, existing_b64 in image_entries:
            if existing_b64.startswith("data:"):
                content_parts.append({"type": "image_url", "image_url": {"url": existing_b64}})
            else:
                try:
                    async with httpx.AsyncClient(timeout=15) as client:
                        resp = await client.get(url)
                        resp.raise_for_status()
                    ext = url.split(".")[-1].lower().split("?")[0]
                    mime = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp", "png": "image/png", "gif": "image/gif"}.get(ext, "image/png")
                    b64_data = base64.b64encode(resp.content).decode("utf-8")
                    data_uri = f"data:{mime};base64,{b64_data}"
                    content_parts.append({"type": "image_url", "image_url": {"url": data_uri}})
                    log.info(f"[chat vision] 图片转base64成功: {url[:60]}...")
                except Exception as img_err:
                    log.warning(f"[chat vision] 图片下载失败 {url}: {img_err}，尝试直接传URL")
                    content_parts.append({"type": "image_url", "image_url": {"url": url}})

        # 专用服装分析 Prompt（与 wardrobe/recognize 同款）
        vision_prompt = (
            "请仔细分析这张图片中的内容。如果是人物照片，请描述："
            "1) 人物的外貌特征（大致的年龄、性别）"
            "2) 人物穿着的服装（颜色、款式、类别如上衣/下装/鞋子等）"
            "3) 整体穿搭风格和场景。"
            "如果是服装照片，请描述："
            "1) 服装名称和类别"
            "2) 颜色、款式、材质感"
            "3) 适合的场景和风格。"
            "如果图片中有多件物品，请逐一描述。"
            "用简洁准确的中文描述，不要超过300字。只输出分析描述，不要调用任何工具。"
        )

        content_parts.append({"type": "text", "text": vision_prompt})

        # 直接调 DashScope qwen-vl-plus API（绕过 Agno Agent 中间层）
        client = AsyncOpenAI(
            api_key=settings.DASHSCOPE_API_KEY,
            base_url=settings.DASHSCOPE_BASE_URL,
        )
        completion = await client.chat.completions.create(
            model=settings.DASHSCOPE_VISION_MODEL,
            messages=[{"role": "user", "content": content_parts}],
            max_tokens=500,
            temperature=0.3,
        )
        result_text = completion.choices[0].message.content or ""
        log.info(f"[chat vision] 视觉模型返回结果: {result_text[:200]}")
        return result_text.strip()

    except Exception as e:
        log.warning(f"视觉分析失败: {e}")
        return ""


async def _call_with_tools(
    message: str,
    tools: list[Any],
    session_id: str,
    user_id: str,
) -> dict[str, Any]:
    """
    用文本模型 + 工具执行请求，返回 (final_text, tool_result)

    Returns:
        {"content": "最终回复文本", "tool_result": "工具返回结果或空"}
    """
    factory = AgnoFactory()
    TEXT_INSTRUCTIONS = [
        "保持回答简洁明了，如果不确定请说明。",
        "当用户有特定需求时，你应该调用相应的工具来满足用户需求。",
        "工具调用后会返回结果，请将结果以合适的方式呈现给用户。",
    ]

    agent = factory.create_agent(
        user_id=user_id,
        dept_id=user_id,
        session_id=session_id,
        tools=tools,
        instructions=TEXT_INSTRUCTIONS,
    )

    collected = []
    tool_result = ""

    try:
        async for chunk in agent.arun(input=message, stream=True):
            if chunk and chunk.content:
                # 检测是否包含工具调用的 placeholder
                content = chunk.content
                if "[TOOL_CALL]" in content or "generate_tryon_image_tool" in content:
                    tool_result = content
                collected.append(content)
    except Exception as e:
        log.error(f"工具调用失败: {e}")

    final = "".join(collected)
    return {"content": final, "tool_result": tool_result}


async def _extract_urls_from_responses(*responses: str) -> list[str]:
    """从多个响应文本中提取所有 HTTP URL"""
    import re
    urls = []
    for resp in responses:
        found = re.findall(r'https?://[^\s\)）\]\}\'"<>]+', resp)
        urls.extend(found)
    # 去重
    seen = set()
    result = []
    for url in urls:
        # 清理 URL 末尾的标点
        clean = url.rstrip('.,;:!?，。；：！？')
        if clean not in seen:
            seen.add(clean)
            result.append(clean)
    return result


async def _format_session_data(session: TeamSession, auth: OpenAuthSchema | None = None) -> dict[str, Any]:
    """格式化会话数据"""
    if hasattr(session, 'to_dict'):
        session_dict = session.to_dict()
    else:
        session_dict = {
            'session_id': getattr(session, 'session_id', ''),
            'agent_id': getattr(session, 'agent_id', None),
            'team_id': getattr(session, 'team_id', None),
            'workflow_id': getattr(session, 'workflow_id', None),
            'user_id': getattr(session, 'user_id', None),
            'session_data': getattr(session, 'session_data', None),
            'agent_data': getattr(session, 'agent_data', None),
            'team_data': getattr(session, 'team_data', None),
            'workflow_data': getattr(session, 'workflow_data', None),
            'metadata': getattr(session, 'metadata', None),
            'runs': getattr(session, 'runs', []),
            'summary': getattr(session, 'summary', None),
            'created_at': getattr(session, 'created_at', None),
            'updated_at': getattr(session, 'updated_at', None),
        }

    session_data = session_dict.get("session_data") or {}
    runs = session_dict.get("runs") or []

    # 过滤掉 input.input_content 中不包含"用户问题"的 run 元素
    filtered_runs = []
    for run in runs:
        if isinstance(run, dict):
            run_input = run.get("input")
            if isinstance(run_input, dict):
                input_content = run_input.get("input_content", "")
                if "用户问题" not in str(input_content):
                    continue
        filtered_runs.append(run)
    runs = filtered_runs

    messages = _extract_messages(runs)
    session_name = session_data.get("session_name") if session_data else None

    result = {
        **session_dict,
        "id": session_dict.get("session_id"),
        "title": session_name or session_dict.get("session_id", "")[:8] or "未命名会话",
        "created_time": _unix_to_datetime(session_dict.get("created_at")),
        "updated_time": _unix_to_datetime(session_dict.get("updated_at")),
        "message_count": len(messages),
        "messages": messages,
    }

    summary = session_dict.get("summary")
    if summary:
        result["summary"] = summary.get("summary") if isinstance(summary, dict) else str(summary)

    return result


def _unix_to_datetime(timestamp: int | None) -> str | None:
    if timestamp is None:
        return None
    try:
        dt = datetime.fromtimestamp(timestamp)
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError, OSError):
        return None


def _extract_messages(runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    messages = []
    if not runs:
        return messages
    for run in runs:
        if not isinstance(run, dict):
            continue
        run_messages = run.get("messages", [])
        if run_messages and isinstance(run_messages, list):
            for msg in run_messages:
                if isinstance(msg, dict):
                    role = msg.get("role")
                    if role in ("user", "assistant"):
                        messages.append({
                            "id": msg.get("id"),
                            "role": role,
                            "content": msg.get("content", ""),
                            "created_at": msg.get("created_at"),
                        })
    return messages


# async def _build_style_reason(
#     user_message: str,
#     vision_result: str,
#     city: str | None,
# ) -> str:
#     """
#     调用 LLM 分析图1人物与图2服装的搭配理由（颜色、风格、场景等），
#     返回一段中文描述，生图提示词会拼接这段内容。
#     """
#     try:
#         from openai import AsyncOpenAI
#         from app.config.setting import settings
#
#         weather = await get_weather_by_ip(None) if city else ""
#         weather_line = f"当前天气：{weather}" if weather else ""
#
#         system_text = (
#             "你是一位专业的穿搭顾问。用户上传了一张人物照片和一张服装照片，"
#             "请分析这套搭配的合理性和亮点，用一段50字以内的中文描述说明搭配理由，"
#             "包括颜色、风格、场景适配度等方面。只输出搭配理由，不要其他内容。"
#         )
#         user_text = f"{weather_line}\n【用户问题】{user_message}\n【图片分析结果】{vision_result}"
#
#         client = AsyncOpenAI(
#             api_key=settings.DASHSCOPE_API_KEY,
#             base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
#         )
#         response = await client.chat.completions.create(
#             model=settings.DASHSCOPE_TEXT_MODEL,
#             messages=[
#                 {"role": "system", "content": system_text},
#                 {"role": "user", "content": user_text},
#             ],
#             max_tokens=100,
#             temperature=0.7,
#         )
#         reason = response.choices[0].message.content.strip()
#         log.info(f"[chat tryon] 搭配理由: {reason}")
#         return reason
#     except Exception as e:
#         log.warning(f"搭配理由生成失败: {e}")
#         return ""


def _extract_image_urls(content: list[dict[str, Any]]) -> list[str]:
    """从多模态内容中提取所有图片 URL"""
    urls = []
    for item in content:
        if isinstance(item, dict) and item.get("type") == "image_url":
            img_url = item.get("image_url", {}).get("url", "")
            if img_url:
                urls.append(img_url)
    return urls


class ChatService:
    """聊天会话管理模块服务层"""

    @classmethod
    async def chat_query(
        cls, query: ChatQuerySchema, auth: OpenAuthSchema
    ) -> AsyncGenerator[str, None]:
        """
        处理聊天查询：两阶段分工
        1. 有图片 → 视觉模型分析图片，理解用户意图
        2. 需要工具 → 文本模型调用工具生成效果
        """
        try:
            crud = ChatSessionCRUD(auth)

            session_id = query.session_id
            if not session_id:
                import uuid
                session_id = str(uuid.uuid4())
                session: TeamSession | None = await crud.create_crud(
                    data=ChatSessionCreateSchema(title="新对话")
                )
                if not session:
                    raise CustomException(msg="创建会话失败")
                session_id = session.session_id

            user_id = str(auth.user_id) if auth else "user"
            city = await get_city_by_ip(ip=query.client_ip)
            location_info = _location_context_hint(city)
            user_message = query.message or ""

            use_vision = _has_image_content(query)

            # ============================================ #
            # 阶段一：图片理解（视觉模型）
            # ============================================ #
            if use_vision:
                multimodal_content = _build_multimodal_content(query)
                log.info(f"[chat vision] 构建的多模态内容: {[item.get('image_url', {}).get('url') if isinstance(item, dict) else item for item in multimodal_content]}")
                vision_result = await _vision_analyze_images(multimodal_content)
                log.info(f"[chat vision] 视觉分析结果: {vision_result}")

                if not vision_result:
                    # 视觉分析失败，降级为普通对话
                    yield "抱歉，图片分析失败，请稍后重试。"
                    return

                # 图片识别成功后，统一由 AI 助手根据图片内容和用户问题回复
                yield f"\n已识别您的图片：\n\n{vision_result}\n\n"

                # 提取所有图片 URL 用于日志记录
                image_urls = _extract_image_urls(multimodal_content)
                image_urls_str = "\n".join([f"- {url}" for url in image_urls]) if image_urls else ""

                enriched_message = (
                    f"{location_info}\n\n【用户上传的图片】\n{image_urls_str}\n\n【用户问题】{user_message}\n\n【图片识别结果】{vision_result}"
                    if location_info
                    else f"【用户上传的图片】\n{image_urls_str}\n\n【用户问题】{user_message}\n\n【图片识别结果】{vision_result}"
                )

                factory = AgnoFactory()
                dept_id = str(auth.user_id) if auth and auth.user_id else "default"
                reply_agent = factory.create_agent(
                    user_id=user_id,
                    dept_id=dept_id,
                    session_id=session_id,
                    db=crud.db,
                    use_vision=False,
                    instructions=[
                        "带图场景下你仍是 AI 穿搭顾问：仅根据图片与问题提供穿搭、形象、服饰相关建议，全程中文。",
                        (
                            f"用户设备/IP 大致位置（仅作缺省，若对话已明确城市则以对话为准）: {city}"
                            if city
                            else ""
                        ),
                        "请结合【图片识别结果】与【用户问题】作答；多图时分别说明并给穿搭建议。",
                        f"若问题与穿搭无关且非询问当前时间/日期/星期几，只回复一句：{AgnoFactory.OUTFIT_SCOPE_REFUSAL}",
                        "不要返回类似'get_city_by_ip() completed in 0.7398s.'这类调试信息。",
                    ],
                )
                try:
                    async for piece in _stream_team_to_client(reply_agent, enriched_message):
                        yield piece
                except Exception as e:
                    log.error(f"回复生成失败: {e}")
                    yield f"根据图片识别结果：{vision_result}"
                return

            # ============================================ #
            # 无图片：普通对话流程（文本模型 + 工具）
            # ============================================ #
            enriched_message = f"{location_info}【用户问题】{user_message}" if location_info else user_message

            factory = AgnoFactory()
            dept_id = str(auth.user_id) if auth and auth.user_id else "default"
            agent = factory.create_agent(
                user_id=user_id,
                dept_id=dept_id,
                session_id=session_id,
                db=crud.db,
                instructions=[
                    (
                        f"设备/IP 大致位置（仅当用户问本地天气且对话未提及其他城市时使用）: {city}"
                        if city
                        else ""
                    ),
                ],
            )

            async for piece in _stream_team_to_client(agent, enriched_message):
                yield piece

        except Exception as e:
            log.error(f"聊天查询失败: {e}")
            yield f"抱歉，处理您的请求时出现错误：{str(e)}"

    @classmethod
    async def chat_non_stream(
        cls, message: str, session_id: str | None, auth: OpenAuthSchema
    ) -> dict[str, Any]:
        """处理聊天查询并返回非流式响应"""
        try:
            crud = ChatSessionCRUD(auth)

            if not session_id:
                import uuid
                session_id = str(uuid.uuid4())
                session: TeamSession | None = await crud.create_crud(
                    data=ChatSessionCreateSchema(title="新对话")
                )
                if not session:
                    raise CustomException(msg="创建会话失败")
                session_id = session.session_id

            agno_factory = AgnoFactory()
            dept_id = str(auth.user_id) if auth and auth.user_id else "default"
            agent: Team = agno_factory.create_agent(
                user_id=str(auth.user_id) if auth else "user",
                dept_id=dept_id,
                session_id=session_id,
                db=crud.db
            )

            response: TeamRunOutput = await agent.arun(input=message)

            response_text = ""
            action = None

            if response and response.content:
                response_text = response.content
                import json
                try:
                    if response_text.strip().startswith('{') and response_text.strip().endswith('}'):
                        action = json.loads(response_text)
                    elif '```json' in response_text:
                        json_start = response_text.find('```json') + 7
                        json_end = response_text.find('```', json_start)
                        if json_end > json_start:
                            json_str = response_text[json_start:json_end].strip()
                            action = json.loads(json_str)
                except (json.JSONDecodeError, Exception):
                    pass

                if not action:
                    action = cls._parse_action_from_response(response_text)

            return {
                "response": response_text,
                "session_id": session_id,
                "function_calls": None,
                "action": action,
            }

        except Exception as e:
            log.error(f"聊天查询失败: {e}")
            return {
                "response": f"抱歉，处理您的请求时出现错误：{str(e)}",
                "session_id": session_id if 'session_id' in locals() else None,
                "function_calls": None,
                "action": None,
            }

    @staticmethod
    def _parse_action_from_response(response_text: str) -> dict[str, Any] | None:
        """从响应文本中解析操作建议"""
        return None

    @classmethod
    async def create_service(
        cls, auth: OpenAuthSchema, data: ChatSessionCreateSchema
    ) -> dict[str, Any] | None:
        """创建会话"""
        crud = ChatSessionCRUD(auth)
        session = await crud.create_crud(data=data)
        if session:
            return await _format_session_data(session, auth)
        return None

    @classmethod
    async def get_session_service(
        cls, auth: OpenAuthSchema, session_id: str
    ) -> dict[str, Any] | None:
        """获取单个会话详情"""
        crud = ChatSessionCRUD(auth)
        session: TeamSession | None = await crud.get_by_id_crud(session_id=session_id)
        if session:
            return await _format_session_data(session, auth)
        return None

    @classmethod
    async def page_service(
        cls,
        auth: OpenAuthSchema,
        page_no: int,
        page_size: int,
        search: ChatSessionUpdateSchema | None = None,
        order_by: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        """分页获取会话列表 - 使用内存分页"""
        crud = ChatSessionCRUD(auth)
        sessions = await crud.list_crud()

        items = [await _format_session_data(s, auth) for s in sessions]
        items.sort(key=lambda x: x.get("created_at") or "", reverse=True)

        total = len(items)
        start = (page_no - 1) * page_size
        end = start + page_size
        paginated_items = items[start:end]

        return {
            "page_no": page_no,
            "page_size": page_size,
            "total": total,
            "list": paginated_items,
        }

    @classmethod
    async def update_service(
        cls, auth: OpenAuthSchema, session_id: str, data: ChatSessionUpdateSchema
    ) -> bool:
        """更新会话"""
        crud = ChatSessionCRUD(auth)
        success = await crud.update_crud(session_id=session_id, data=data)
        return success

    @classmethod
    async def delete_service(cls, auth: OpenAuthSchema, session_ids: list[str]) -> None:
        """删除会话"""
        await ChatSessionCRUD(auth).delete_crud(session_ids=session_ids)
