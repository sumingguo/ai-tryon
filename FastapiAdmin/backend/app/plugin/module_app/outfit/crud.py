"""穿搭推荐 CRUD"""
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logger import log
from app.plugin.module_app.tryon.model import TryonHistoryModel
from app.utils.common_util import uuid4_str


class OutfitCRUD:
    """操作 ai_tryon_history 表，用于穿搭推荐批次管理"""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create_batch(
        self,
        user_id: int,
        scene_id: int,
        batch_id: int,
        plans_data: list[dict],
    ) -> list[TryonHistoryModel]:
        """批量创建穿搭推荐记录

        plans_data 每项包含：wardrobe_ids, reason, input_images_json, outfit_plan_json
        """
        now = datetime.now()
        records: list[TryonHistoryModel] = []
        for plan in plans_data:
            obj = TryonHistoryModel(
                user_id=user_id,
                scene_id=scene_id,
                batch_id=batch_id,
                uuid=uuid4_str(),
                input_images_json=plan.get("input_images_json"),
                outfit_plan_json=plan.get("outfit_plan_json"),
                description=plan.get("reason"),
                video_status="queued",
                created_id=user_id,
                updated_id=user_id,
                created_time=now,
                updated_time=now,
            )
            self.db.add(obj)
            records.append(obj)
        await self.db.flush()
        for obj in records:
            await self.db.refresh(obj)
        return records

    async def list_by_batch(self, user_id: int, batch_id: int) -> list[TryonHistoryModel]:
        """按 batch_id + user_id 查询，按 id 升序"""
        result = await self.db.execute(
            select(TryonHistoryModel)
            .where(
                TryonHistoryModel.user_id == user_id,
                TryonHistoryModel.batch_id == batch_id,
            )
            .order_by(TryonHistoryModel.id.asc())
        )
        return list(result.scalars().all())

    async def get_latest_batch_id(self, user_id: int) -> int | None:
        """按 created_time 降序取第一条的 batch_id"""
        result = await self.db.execute(
            select(TryonHistoryModel.batch_id)
            .where(TryonHistoryModel.user_id == user_id)
            .order_by(TryonHistoryModel.created_time.desc())
            .limit(1)
        )
        row = result.scalars().first()
        return row

    async def get_last_scene_preset_id(self, user_id: int, scene_id: int) -> str | None:
        """
        取该用户在该场景下最近一次已写入的 `outfit_plan_json.scene_preset_id`（生图 preset id）。
        从最新记录向前扫若干条，跳过尚无该字段的旧数据。
        """
        result = await self.db.execute(
            select(TryonHistoryModel.outfit_plan_json)
            .where(
                TryonHistoryModel.user_id == user_id,
                TryonHistoryModel.scene_id == scene_id,
            )
            .order_by(TryonHistoryModel.created_time.desc())
            .limit(50)
        )
        for plan in result.scalars().all():
            if not isinstance(plan, dict):
                continue
            pid = plan.get("scene_preset_id")
            if pid is None:
                continue
            s = str(pid).strip()
            if s:
                return s
        return None

    async def merge_outfit_plan_json(self, record_id: int, patch: dict) -> None:
        """合并写入 outfit_plan_json（保留原有 plan_index、wardrobe_ids 等）。"""
        result = await self.db.execute(
            select(TryonHistoryModel.outfit_plan_json).where(TryonHistoryModel.id == record_id)
        )
        cur = result.scalar_one_or_none()
        base: dict = dict(cur) if isinstance(cur, dict) else {}
        merged = {**base, **patch}
        await self.db.execute(
            update(TryonHistoryModel)
            .where(TryonHistoryModel.id == record_id)
            .values(outfit_plan_json=merged, updated_time=datetime.now())
        )
        await self.db.flush()

    async def count_today_distinct_batches(self, user_id: int) -> int:
        """统计用户今日不同 batch_id 的数量（同一 batch_id 算一次）"""
        from sqlalchemy import func

        today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        result = await self.db.execute(
            select(func.count(func.distinct(TryonHistoryModel.batch_id)))
            .where(
                TryonHistoryModel.user_id == user_id,
                TryonHistoryModel.created_time >= today_start,
            )
        )
        return result.scalar_one()

    async def find_pending_in_scene(
        self, user_id: int, scene_id: int, minutes: int = 10
    ) -> TryonHistoryModel | None:
        """查询该用户在指定场景下最近 N 分钟内是否存在 video_status 为 queued 或 running 的记录"""
        from datetime import timedelta

        cutoff = datetime.now() - timedelta(minutes=minutes)
        result = await self.db.execute(
            select(TryonHistoryModel)
            .where(
                TryonHistoryModel.user_id == user_id,
                TryonHistoryModel.scene_id == scene_id,
                TryonHistoryModel.video_status.in_(["queued", "running"]),
                TryonHistoryModel.created_time >= cutoff,
            )
            .order_by(TryonHistoryModel.created_time.desc())
            .limit(1)
        )
        return result.scalars().first()

    async def list_running_video(self) -> list[TryonHistoryModel]:
        """查询 video_status='running' 的全部记录（供定时任务使用）"""
        result = await self.db.execute(
            select(TryonHistoryModel).where(TryonHistoryModel.video_status == "running")
        )
        return list(result.scalars().all())

    async def update_image_result(self, record_id: int, image_url: str, result_json: dict) -> None:
        """更新 image_result_url 和 image_result_json"""
        await self.db.execute(
            update(TryonHistoryModel)
            .where(TryonHistoryModel.id == record_id)
            .values(
                image_result_url=image_url,
                image_result_json=result_json,
                updated_time=datetime.now(),
            )
        )
        await self.db.flush()

    async def update_video_task(self, record_id: int, task_id: str) -> None:
        """更新 video_task_id，video_status 设为 'running'"""
        await self.db.execute(
            update(TryonHistoryModel)
            .where(TryonHistoryModel.id == record_id)
            .values(
                video_task_id=task_id,
                video_status="running",
                updated_time=datetime.now(),
            )
        )
        await self.db.flush()

    async def update_video_result(
        self,
        task_id: str,
        video_url: str | None,
        status: str,
        result_json: dict,
    ) -> None:
        """按 video_task_id 更新 video_result_url, video_status, video_result_json"""
        values: dict = {
            "video_status": status,
            "video_result_json": result_json,
            "updated_time": datetime.now(),
        }
        if video_url is not None:
            values["video_result_url"] = video_url
        await self.db.execute(
            update(TryonHistoryModel)
            .where(TryonHistoryModel.video_task_id == task_id)
            .values(**values)
        )
        await self.db.flush()

    async def get_historical_outfit_combinations(self, user_id: int) -> list[list[int]]:
        """获取用户最近60条历史推荐组合
        
        Returns:
            历史组合列表，格式为 [[组合1], [组合2], ...]
        """
        result = await self.db.execute(
            select(TryonHistoryModel.outfit_plan_json)
            .where(
                TryonHistoryModel.user_id == user_id,
                TryonHistoryModel.outfit_plan_json.isnot(None)
            )
            .order_by(TryonHistoryModel.created_time.desc())
            .limit(60)
        )
        
        combinations = []
        seen_combinations = set()  # 用于去重
        
        for record in result.scalars().all():
            try:
                outfit_plan = record
                if outfit_plan:
                    wardrobe_ids = outfit_plan.get("wardrobe_ids", [])
                    if wardrobe_ids:
                        # 排序后转换为元组用于去重
                        sorted_tuple = tuple(sorted(wardrobe_ids))
                        if sorted_tuple not in seen_combinations:
                            seen_combinations.add(sorted_tuple)
                            combinations.append(wardrobe_ids)
                            log.info(f"历史组合: {wardrobe_ids}")
            except Exception as e:
                log.warning(f"解析历史组合失败: {e}, record: {record}")
                continue
        
        log.info(f"用户 {user_id} 历史推荐组合总数: {len(combinations)}")
        log.info(f"历史组合详情: {combinations}")
        return combinations

    async def get_wardrobe_id_recent_usage_counts(self, user_id: int, limit_records: int = 100) -> dict[int, int]:
        """统计用户最近若干条推荐记录里各 wardrobe_id 出现次数（用于提示 LLM 轮换单品）。"""
        result = await self.db.execute(
            select(TryonHistoryModel.outfit_plan_json)
            .where(
                TryonHistoryModel.user_id == user_id,
                TryonHistoryModel.outfit_plan_json.isnot(None),
            )
            .order_by(TryonHistoryModel.created_time.desc())
            .limit(limit_records)
        )
        counts: dict[int, int] = {}
        for plan in result.scalars().all():
            if not plan or not isinstance(plan, dict):
                continue
            for wid in plan.get("wardrobe_ids") or []:
                if isinstance(wid, int):
                    counts[wid] = counts.get(wid, 0) + 1
        return counts

    async def update_image_failed(
        self, record_id: int, image_error: str
    ) -> None:
        """图片生成失败时，更新 video_status='failed' 并在 image_result_json 记录错误信息"""
        await self.db.execute(
            update(TryonHistoryModel)
            .where(TryonHistoryModel.id == record_id)
            .values(
                video_status="failed",
                image_result_json={"image_error": image_error},
                updated_time=datetime.now(),
            )
        )
        await self.db.flush()

    async def update_video_result_by_id(
        self,
        record_id: int,
        video_url: str | None,
        status: str,
        result_json: dict,
    ) -> None:
        """按 record_id 更新 video_result_url, video_status, video_result_json"""
        values: dict = {
            "video_status": status,
            "video_result_json": result_json,
            "updated_time": datetime.now(),
        }
        if video_url is not None:
            values["video_result_url"] = video_url
        await self.db.execute(
            update(TryonHistoryModel)
            .where(TryonHistoryModel.id == record_id)
            .values(**values)
        )
        await self.db.flush()
