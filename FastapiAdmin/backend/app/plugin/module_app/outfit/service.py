"""穿搭推荐 Service 层"""
import asyncio
import time

from sqlalchemy import select

from app.config.setting import settings
from app.core.exceptions import CustomException
from app.open.schema import OpenAuthSchema

from .crud import OutfitCRUD
from .schema import OutfitRecommendRequest, OutfitResultSchema
from .workflow import OutfitState, outfit_workflow


def _apply_default_user_info_for_ai_image(user_info: dict) -> None:
    """
    生图/LLM 链路使用：若库中无有效身高/体重（None、0、负数或无法解析），则按性别填默认值并计算 BMI。
    默认值：男 175cm/60kg，女 165cm/45kg，未知 170cm/60kg。
    """
    gender = int(user_info.get("gender") or 0)

    # 身高
    raw_height = user_info.get("height")
    try:
        height = float(raw_height) if raw_height is not None and float(raw_height) > 0 else None
    except (TypeError, ValueError):
        height = None
    if height is None:
        height = 175 if gender == 1 else 165 if gender == 2 else 170
    user_info["height"] = height

    # 体重
    raw_weight = user_info.get("weight")
    try:
        weight = float(raw_weight) if raw_weight is not None and float(raw_weight) > 0 else None
    except (TypeError, ValueError):
        weight = None
    if weight is None:
        weight = 60 if gender == 1 else 45 if gender == 2 else 60
    user_info["weight"] = weight

    # BMI
    if height > 0:
        user_info["bmi"] = round(weight / ((height / 100) ** 2), 1)


class OutfitService:

    # ------------------------------------------------------------------ #
    #  任务 8.1 - 发起穿搭推荐
    # ------------------------------------------------------------------ #

    @classmethod
    async def recommend_service(
        cls,
        auth: OpenAuthSchema,
        data: OutfitRecommendRequest,
        user_ip: str,
    ) -> dict:
        """异步启动穿搭推荐工作流，立即返回 batch_id"""
        from app.plugin.module_app.scene.model import TryonSceneModel
        from app.plugin.module_app.user.model import AiUserModel
        from app.plugin.module_app.wardrobe.crud import WardrobeCRUD

        # 0. 去重：检查该用户在该场景下最近10分钟内是否有正在生成中的记录
        pending = await OutfitCRUD(auth.db).find_pending_in_scene(auth.user_id, data.scene_id)
        if pending:
            return {"task_id": str(pending.batch_id), "batch_id": pending.batch_id}

        # 0.1 每日推荐次数限制校验
        from app.plugin.module_app.chat.tools import _get_sys_param_value

        _daily_limit_str = await _get_sys_param_value("ai_tryon_plan_daily_limit")
        daily_limit = int(_daily_limit_str) if _daily_limit_str else 1
        today_count = await OutfitCRUD(auth.db).count_today_distinct_batches(auth.user_id)
        if today_count >= daily_limit:
            raise CustomException(msg="今日推荐次数已达上限")

        # 0.2 检查用户衣橱是否有识别成功的衣物
        wardrobe_items = await WardrobeCRUD(auth.db).list_by_user(auth.user_id)
        if not wardrobe_items:
            raise CustomException(msg="衣柜空空，期待你的美好衣物")

        # 1. 查询场景是否存在且启用（status="1"）
        result = await auth.db.execute(
            select(TryonSceneModel).where(
                TryonSceneModel.id == data.scene_id,
                TryonSceneModel.status == "1",
            )
        )
        scene = result.scalars().first()
        if not scene:
            raise CustomException(msg="场景不存在或已禁用")

        # 2. 查询用户基础信息
        user_result = await auth.db.execute(
            select(AiUserModel).where(AiUserModel.id == auth.user_id)
        )
        user = user_result.scalars().first()
        
        # 构建用户基础信息
        user_info = {
            "nickname": user.nickname if user else None,
            "gender": user.gender if user else 0,
            "birthday": user.birthday if user else None,
            "height": user.height if user else None,
            "weight": user.weight if user else None,
            "body_image_url": user.body_image_url if user else None,
        }
        _apply_default_user_info_for_ai_image(user_info)

        # 3. 生成 batch_id
        batch_id = int(time.time())

        # 4. 构造 OutfitState
        # DB_URI 是同步 URI，需转为异步驱动供 workflow 使用
        sync_url = settings.DB_URI
        async_db_url = sync_url.replace("mysql+pymysql://", "mysql+asyncmy://", 1)

        state = OutfitState(
            user_id=auth.user_id,
            user_info=user_info,
            scene_id=data.scene_id,
            scene_name=scene.name or "",
            scene_prompt=scene.prompt or "",
            scene_image_prompt=scene.image_prompt or "",
            scene_video_prompt=scene.video_prompt or "",
            user_prompt=data.user_prompt,
            user_ip=user_ip,
            batch_id=batch_id,
            skip_video=data.skip_video,
            wardrobe_items=[],
            historical_combinations=[],
            plans=[],
            record_ids=[],
            error=None,
            db_url=async_db_url,
            weather=None,
            city=None,
            parsed_temp_celsius=None,
            recommend_date="",
        )

        # 5. 异步启动工作流（不阻塞响应）
        asyncio.create_task(outfit_workflow.ainvoke(state))

        # 6. 返回任务标识
        return {"task_id": str(batch_id), "batch_id": batch_id}

    # ------------------------------------------------------------------ #
    #  任务 8.2 - 查询批次结果
    # ------------------------------------------------------------------ #

    @staticmethod
    def _transform_urls(item: dict) -> dict:
        """对返回的 URL 做样式后缀处理"""
        img_url = item.get("image_result_url")
        if img_url and img_url.endswith(".png"):
            item["image_result_url"] = f"{img_url}-ai_tryon"

        vid_url = item.get("video_result_url")
        if vid_url and vid_url.endswith(".mp4"):
            item["video_result_url"] = f"{vid_url[:-4]}-watermark.mp4"

        return item

    @classmethod
    async def get_result_service(cls, auth: OpenAuthSchema, batch_id: int) -> list[dict]:
        """按 batch_id 查询推荐结果"""
        records = await OutfitCRUD(auth.db).list_by_batch(auth.user_id, batch_id)
        if not records:
            raise CustomException(msg="记录不存在或无权访问")
        results = [OutfitResultSchema.model_validate(r).model_dump(mode="json", exclude={"image_result_json", "video_result_json"}) for r in records]
        return [cls._transform_urls(r) for r in results]

    # ------------------------------------------------------------------ #
    #  任务 8.3 - 查询最新批次结果
    # ------------------------------------------------------------------ #

    @classmethod
    async def get_latest_service(cls, auth: OpenAuthSchema) -> list[dict]:
        """查询用户最新一批推荐结果"""
        batch_id = await OutfitCRUD(auth.db).get_latest_batch_id(auth.user_id)
        if batch_id is None:
            raise CustomException(msg="暂无推荐记录")
        return await cls.get_result_service(auth, batch_id)
