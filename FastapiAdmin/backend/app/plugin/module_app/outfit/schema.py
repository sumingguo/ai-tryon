"""穿搭推荐 Schema"""
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.core.validator import DateTimeStr


# ------------------------------------------------------------------ #
#  任务 2.1 - 请求与响应 Schema
# ------------------------------------------------------------------ #

class OutfitRecommendRequest(BaseModel):
    """穿搭推荐请求"""

    scene_id: int = Field(..., description="试衣场景ID")
    user_prompt: str | None = Field(None, description="用户自定义提示词（可选）")
    skip_video: bool = Field(
        False,
        description="为 True 时仅生成试穿效果图，不提交视频任务（便于调试生图提示词与节省额度）",
    )


class OutfitRecommendResponse(BaseModel):
    """穿搭推荐异步任务响应"""

    task_id: str = Field(..., description="异步任务ID")
    batch_id: int = Field(..., description="批次ID（时间戳）")


class OutfitResultSchema(BaseModel):
    """试穿记录响应（映射 ai_tryon_history 表全部字段）"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="主键ID")
    uuid: str = Field(description="唯一ID")
    batch_id: int = Field(description="批次ID（时间戳）")
    user_id: int = Field(description="用户ID")
    scene_id: int = Field(description="试衣场景ID")
    input_images_json: Any | None = Field(None, description="输入图像JSON（人像|服装|鞋子|配饰）")
    image_result_json: Any | None = Field(None, description="试穿效果图结果JSON")
    image_result_url: str | None = Field(None, description="试穿效果图URL")
    outfit_plan_json: Any | None = Field(None, description="穿搭方案JSON")
    video_task_id: str | None = Field(None, description="视频效果任务ID")
    video_result_json: Any | None = Field(None, description="试穿视频结果JSON")
    video_result_url: str | None = Field(None, description="试穿视频URL")
    video_status: str | None = Field(None, description="视频状态(queued/running/cancelled/succeeded/failed/expired)")
    description: str | None = Field(None, description="备注/描述")
    created_time: DateTimeStr | None = Field(None, description="创建时间")
    updated_time: DateTimeStr | None = Field(None, description="更新时间")


# ------------------------------------------------------------------ #
#  任务 2.2 - LLM 结构化输出 Schema
# ------------------------------------------------------------------ #

class OutfitPlan(BaseModel):
    """单套穿搭方案"""

    plan_index: int = Field(..., description="方案序号（从1开始）")
    wardrobe_ids: list[int] = Field(..., description="所选衣物ID列表")
    reason: str = Field(..., description="推荐理由")
    weather_desc: str = Field(..., description="适合的天气描述")


class OutfitRecommendationOutput(BaseModel):
    """LLM 结构化输出：穿搭推荐结果"""

    plans: list[OutfitPlan] = Field(..., description="推荐穿搭方案列表")
