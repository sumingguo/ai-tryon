"""Agno 工厂类 - 统一管理 Agent、Team 创建逻辑，支持联网搜索和图像输入"""
from typing import Any

from agno.agent import Agent
from agno.models.openai.like import OpenAILike
from agno.team import Team

from app.config.setting import settings
from app.plugin.module_ai.chat.tools import get_city_by_ip


class AgnoFactory:
    """Agno 工厂类 - 统一管理 Agent、Team 创建逻辑"""

    AGENT_DESCRIPTION = "你是一个有用的AI助手，可以帮助用户回答问题和提供帮助。"
    AGENT_INSTRUCTIONS = [
        "保持回答简洁明了",
        "如果不确定，请说明",
        "当用户询问天气、当地资讯、地理位置相关信息时，"
        "可以结合提供的城市信息进行联网搜索天气或其他本地化查询。",
    ]
    AGENT_EXPECTED_OUTPUT = "中文回答"
    AGENT_TEMPERATURE = 0.7
    NUM_HISTORY_RUNS = 3

    def _get_model(self) -> OpenAILike:
        """获取模型配置，支持 DashScope 和 OpenAI 兼容接口"""
        if settings.DASHSCOPE_API_KEY:
            return OpenAILike(
                id=settings.DASHSCOPE_TEXT_MODEL,
                api_key=settings.DASHSCOPE_API_KEY,
                base_url=settings.DASHSCOPE_BASE_URL,
                temperature=self.AGENT_TEMPERATURE,
                extra_body={
                    "enable_search": settings.ENABLE_SEARCH,
                } if settings.ENABLE_SEARCH else {},
            )
        return OpenAILike(
            id=settings.OPENAI_MODEL,
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_BASE_URL,
            temperature=self.AGENT_TEMPERATURE,
        )

    def _get_vision_model(self) -> OpenAILike | None:
        """获取视觉模型配置（支持图像输入）"""
        if settings.DASHSCOPE_API_KEY and settings.DASHSCOPE_VISION_MODEL:
            return OpenAILike(
                id=settings.DASHSCOPE_VISION_MODEL,
                api_key=settings.DASHSCOPE_API_KEY,
                base_url=settings.DASHSCOPE_BASE_URL,
                temperature=self.AGENT_TEMPERATURE,
            )
        return None

    def create_agent(
        self,
        user_id: str,
        dept_id: str,
        session_id: str,
        db: Any | None = None,
        use_vision: bool = False,
    ) -> Team:
        """创建 Team 实例"""
        model = self._get_vision_model() if use_vision else self._get_model()

        fastapiadmin_agent = Agent(
            id=user_id,
            name="fastapiadmin_agent",
            role="You are a helpful AI assistant",
            description=self.AGENT_DESCRIPTION,
            tools=[get_city_by_ip],
        )

        fastapiadmin_team = Team(
            id=dept_id,
            user_id=user_id,
            session_id=session_id,
            model=model,
            members=[fastapiadmin_agent],
            instructions=self.AGENT_INSTRUCTIONS,
            expected_output=self.AGENT_EXPECTED_OUTPUT,
            add_datetime_to_context=True,
            add_history_to_context=True,
            markdown=True,
            num_history_runs=self.NUM_HISTORY_RUNS,
            input_schema=None,
            output_schema=None,
            parse_response=True,
            read_chat_history=True,
            db=db,
        )

        return fastapiadmin_team

    def supports_vision(self) -> bool:
        """检查是否支持图像输入"""
        return bool(settings.DASHSCOPE_API_KEY and settings.DASHSCOPE_VISION_MODEL)

    def supports_search(self) -> bool:
        """检查是否支持联网搜索"""
        return bool(settings.DASHSCOPE_API_KEY and settings.ENABLE_SEARCH)
