"""试穿记录 CRUD"""
import time
from datetime import datetime

from typing import Sequence

from sqlalchemy import func, select, update
from sqlalchemy.orm import aliased
from sqlalchemy.ext.asyncio import AsyncSession

from .model import TryonHistoryModel
from app.plugin.module_gencode.ai_tryon_scene.model import AiTryonSceneModel


class TryonHistoryCRUD:

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, user_id: int, scene_id: int, images: list[str]) -> TryonHistoryModel:
        now = datetime.now()
        obj = TryonHistoryModel(
            user_id=user_id,
            scene_id=scene_id,
            batch_id=int(time.time()),
            input_images_json={"images": images},
            video_status="queued",
            created_id=user_id,
            updated_id=user_id,
            created_time=now,
            updated_time=now,
        )
        self.db.add(obj)
        await self.db.flush()
        await self.db.refresh(obj)
        return obj

    async def get_by_id(self, record_id: int, user_id: int) -> TryonHistoryModel | None:
        result = await self.db.execute(
            select(TryonHistoryModel).where(
                TryonHistoryModel.id == record_id,
                TryonHistoryModel.user_id == user_id,
            )
        )
        return result.scalars().first()

    async def get_by_video_task_id(self, task_id: str) -> TryonHistoryModel | None:
        result = await self.db.execute(
            select(TryonHistoryModel).where(TryonHistoryModel.video_task_id == task_id)
        )
        return result.scalars().first()

    async def update_image_result(self, record_id: int, image_url: str, image_result_json: dict) -> None:
        await self.db.execute(
            update(TryonHistoryModel)
            .where(TryonHistoryModel.id == record_id)
            .values(
                image_result_url=image_url,
                image_result_json=image_result_json,
                updated_time=datetime.now(),
            )
        )
        await self.db.flush()

    async def update_video_task(self, record_id: int, task_id: str) -> None:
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

    async def get_grouped_history(self, user_id: int, page: int = 1, page_size: int = 10) -> tuple[list[dict], int]:
        """按批次分组获取历史记录"""
        # 1. 先查询总的批次数量
        count_stmt = select(func.count(func.distinct(TryonHistoryModel.batch_id))).where(TryonHistoryModel.user_id == user_id)
        total_result = await self.db.execute(count_stmt)
        total_batches = total_result.scalar() or 0

        if total_batches == 0:
            return [], 0

        # 2. 查询当前页的 batch_id (按创建时间倒序)
        batch_stmt = (
            select(TryonHistoryModel.batch_id)
            .where(TryonHistoryModel.user_id == user_id)
            .group_by(TryonHistoryModel.batch_id)
            .order_by(func.max(TryonHistoryModel.created_time).desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        batch_result = await self.db.execute(batch_stmt)
        batch_ids = batch_result.scalars().all()

        if not batch_ids:
            return [], total_batches

        # 3. 查询这些批次下的所有记录
        records_stmt = (
            select(TryonHistoryModel)
            .where(TryonHistoryModel.user_id == user_id, TryonHistoryModel.batch_id.in_(batch_ids))
            .order_by(TryonHistoryModel.created_time.desc())
        )
        records_result = await self.db.execute(records_stmt)
        records = records_result.scalars().all()

        # 4. 在内存中进行分组
        grouped_data = {}
        for record in records:
            batch_id = record.batch_id
            if batch_id not in grouped_data:
                grouped_data[batch_id] = {
                    "batch_id": batch_id,
                    "created_time": record.created_time,
                    "records": []
                }
            grouped_data[batch_id]["records"].append(record)

        # 5. 按照 batch_ids 的顺序组装结果
        result_list = [grouped_data[b_id] for b_id in batch_ids if b_id in grouped_data]
        
        return result_list, total_batches
        values: dict = {
            "video_status": status,
            "video_result_json": result_json,
            "updated_time": datetime.now(),
        }
        if video_url:
            values["video_result_url"] = video_url
        await self.db.execute(
            update(TryonHistoryModel)
            .where(TryonHistoryModel.video_task_id == task_id)
            .values(**values)
        )
        await self.db.flush()

    async def get_grouped_history_with_scene(
        self, user_id: int, page: int = 1, page_size: int = 10
    ) -> tuple[list[dict], int]:
        """按批次分组获取历史记录（包含场景信息）"""
        count_stmt = select(func.count(func.distinct(TryonHistoryModel.batch_id))).where(TryonHistoryModel.user_id == user_id)
        total_result = await self.db.execute(count_stmt)
        total_batches = total_result.scalar() or 0

        if total_batches == 0:
            return [], 0

        batch_stmt = (
            select(TryonHistoryModel.batch_id)
            .where(TryonHistoryModel.user_id == user_id)
            .group_by(TryonHistoryModel.batch_id)
            .order_by(func.max(TryonHistoryModel.created_time).desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        batch_result = await self.db.execute(batch_stmt)
        batch_ids = batch_result.scalars().all()

        if not batch_ids:
            return [], total_batches

        scene = aliased(AiTryonSceneModel)
        stmt = (
            select(
                TryonHistoryModel,
                scene.name.label("scene_name"),
                scene.cover_url.label("scene_cover_url")
            )
            .outerjoin(scene, scene.id == TryonHistoryModel.scene_id)
            .where(TryonHistoryModel.user_id == user_id, TryonHistoryModel.batch_id.in_(batch_ids))
            .order_by(TryonHistoryModel.created_time.desc())
        )
        result = await self.db.execute(stmt)
        rows = result.all()

        grouped_data: dict[int, dict] = {}
        for record, scene_name, scene_cover_url in rows:
            batch_id = record.batch_id
            if batch_id not in grouped_data:
                grouped_data[batch_id] = {
                    "batch_id": batch_id,
                    "created_time": record.created_time,
                    "records": [],
                }

            grouped_data[batch_id]["records"].append(
                {
                    "record": record,
                    "scene_name": scene_name,
                    "scene_cover_url": scene_cover_url
                }
            )

        result_list = [grouped_data[b_id] for b_id in batch_ids if b_id in grouped_data]
        return result_list, total_batches
