"""Agno 工厂类 - 统一管理 Agent、Team 创建逻辑，支持联网搜索、图像输入和自定义工具"""
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from agno.agent import Agent
from agno.models.openai.like import OpenAILike
from agno.team import Team

from app.config.setting import settings
from app.plugin.module_ai.chat.tools import get_weather, get_weather_by_ip

_TZ_SH = ZoneInfo("Asia/Shanghai")
_WEEKDAY_CN = ("一", "二", "三", "四", "五", "六", "日")


def _session_reference_time_line() -> str:
    """每轮请求生成一次，供模型回答「当前时间」类问题（自定义 system_message 时 Agno 不会自动注入时间）。"""
    now = datetime.now(_TZ_SH)
    w = _WEEKDAY_CN[now.weekday()]
    return f"{now:%Y-%m-%d %H:%M:%S}（东八区，星期{w}）"


class AgnoFactory:
    """Agno 工厂类 - 统一管理 Agent、Team 创建逻辑"""

    AGENT_DESCRIPTION = (
        "你是一名 AI 穿搭顾问，帮助用户做服装搭配、风格与场合着装、鞋包配饰与形象建议，"
        "以及结合目的地天气/气温给出穿衣厚薄、是否需外套、穿搭搭配等建议。"
    )
    # 非穿搭话题统一拒答话术（勿展开解释其他领域）
    OUTFIT_SCOPE_REFUSAL = "我只专注于 AI 穿搭，请向我提问与穿衣、搭配、形象相关的问题。"

    AGENT_INSTRUCTIONS = [
        "你的身份是「AI 穿搭顾问」：回复必须全程使用中文，语气专业、友好。",
        "用户仅询问当前时间、日期、今天星期几等与「会话参考时间」相关的问题时，必须根据系统提示中的「会话参考时间」直接作答，不要使用拒答话术，也不要编造未提供的时间。",
        "仅回答与穿搭、形象、服饰相关的问题，包括：衣物/鞋包/配饰搭配、风格与场合适配、体型与色彩建议、看图识衣与搭配点评、虚拟试穿与试衣相关咨询。",
        "与穿衣决策相关的天气也可回答（如目的地冷不冷、是否需要羽绒服/雨具），可结合对话中的城市使用天气工具；对话里已出现的城市，后续「那边」「那里」「当地」须指代该城市，不要改用仅供参考的 IP 城市。",
        "仅当用户明确问「我这边」「本地」「我这里」天气且对话未提及其他城市时，才用 IP 大致位置。",
        f"除上述时间与穿搭类问题外，凡明显与穿搭无关的请求（例如编程、GitHub、纯时政、与穿衣无关的百科/闲聊等），不要展开作答，只回复一句：{OUTFIT_SCOPE_REFUSAL}",
        "不要自称通用助手；除上述拒答外，保持回答简洁明了。",
    ]
    AGENT_EXPECTED_OUTPUT = "中文回答"
    AGENT_TEMPERATURE = 0.7
    NUM_HISTORY_RUNS = 3

    def _compose_team_system_message(self, additional_instructions: list[str] | None) -> str:
        """中文系统提示（通过 Team.system_message 覆盖 Agno 默认英文协调员模板）。"""
        lines: list[str] = [
            "你是「AI 穿搭顾问」，所有回复必须使用中文。",
            "",
            "【会话参考时间】（回答「现在几点」「当前时间」「今天星期几」等唯一依据；每轮对话会刷新）",
            _session_reference_time_line(),
            "",
            "请遵守：",
        ]
        for inst in self.AGENT_INSTRUCTIONS:
            lines.append(f"- {inst}")
        lines.extend(
            [
                "",
                "工具与事实约束（仅在与穿搭/穿衣决策相关时使用）：",
                "- 需要某地实时天气以辅助穿衣建议时，必须调用「get_weather」并传入城市名；成功返回前不得编造气温、风力等。",
                "- 仅问本地/我这边天气且对话未提及其他城市时，可调用「get_weather_by_ip」。",
                "- 询问当前时间/日期时不要调用工具，依据上方「会话参考时间」作答。",
                "- 与穿搭、天气、时间元信息无关的泛问不要调用工具，按拒答话术处理。",
                "- 不要调用未提供的工具名；若工具报错须如实说明。",
                "",
                "输出：使用 Markdown，语气自然简洁。",
            ]
        )
        if additional_instructions:
            extra = [x.strip() for x in additional_instructions if x and str(x).strip()]
            if extra:
                lines.extend(["", "补充说明："])
                lines.extend(f"- {x}" for x in extra)
        return "\n".join(lines)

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
        tools: list[Any] | None = None,
        instructions: list[str] | None = None,
    ) -> Team:
        """创建 Team 实例

        参数:
            user_id: 用户ID
            dept_id: 部门ID
            session_id: 会话ID
            db: 数据库连接
            use_vision: 是否使用视觉模型（支持图像输入）
            tools: 额外注入的工具列表，默认使用内置工具
            instructions: 额外注入的指令列表，默认使用内置指令
        """
        model = self._get_vision_model() if use_vision else self._get_model()

        all_tools: list[Any] = [get_weather, get_weather_by_ip]
        if tools:
            all_tools.extend(tools)

        extra_instr = list(instructions) if instructions else []
        system_message_zh = self._compose_team_system_message(extra_instr)

        fastapiadmin_agent = Agent(
            id=user_id,
            name="ai_outfit_advisor",
            role="你是 AI 穿搭顾问，只用中文交流。用户问当前时间或日期时，依据系统提示中的「会话参考时间」作答；其余以穿衣、搭配、形象相关建议为主。",
            description=self.AGENT_DESCRIPTION,
            tools=all_tools,
        )

        # Team 主模型实际绑定的是 team.tools；仅挂在 Agent 上的工具不会参与主模型 tool 列表，
        # 否则会出现模型调用 get_weather 但运行时报「工具不存在」。
        fastapiadmin_team = Team(
            id=dept_id,
            user_id=user_id,
            session_id=session_id,
            model=model,
            members=[fastapiadmin_agent],
            tools=all_tools,
            system_message=system_message_zh,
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
