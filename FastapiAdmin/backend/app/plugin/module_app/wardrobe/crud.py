"""衣橱 CRUD"""
from datetime import datetime

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from .model import WardrobeModel
from .schema import WardrobeCreateSchema, WardrobeUpdateSchema


class WardrobeCRUD:
    """按 user_id 严格隔离数据"""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, item_id: int, user_id: int) -> WardrobeModel | None:
        result = await self.db.execute(
            select(WardrobeModel).where(
                WardrobeModel.id == item_id,
                WardrobeModel.user_id == user_id,
            )
        )
        return result.scalars().first()

    async def list_by_user(self, user_id: int) -> list[WardrobeModel]:
        result = await self.db.execute(
            select(WardrobeModel)
            .where(WardrobeModel.user_id == user_id, WardrobeModel.status == 2)
            .order_by(WardrobeModel.weight.asc(), WardrobeModel.id.desc())
        )
        return list(result.scalars().all())

    async def list_by_ids_for_user_ordered(self, user_id: int, ordered_ids: list[int]) -> list[WardrobeModel]:
        """按给定 ID 顺序返回该用户衣橱记录（仅启用 status=0），用于 Milvus 召回后回表补全字段。"""
        if not ordered_ids:
            return []
        result = await self.db.execute(
            select(WardrobeModel).where(
                WardrobeModel.user_id == user_id,
                WardrobeModel.status == 0,
                WardrobeModel.id.in_(ordered_ids),
            )
        )
        by_id = {m.id: m for m in result.scalars().all()}
        return [by_id[i] for i in ordered_ids if i in by_id]

    async def list_by_user_page(
        self,
        user_id: int,
        page: int,
        page_size: int,
        category: str | None = None,
        status: int | None = None,
    ) -> tuple[list[WardrobeModel], int]:
        """分页查询，可按 category 和 status 过滤，返回 (items, total)"""
        from sqlalchemy import func
        conditions = [WardrobeModel.user_id == user_id]
        if status == 2:
            conditions.append(WardrobeModel.status == 2)
        if category:
            conditions.append(WardrobeModel.category == category)

        total_result = await self.db.execute(
            select(func.count()).select_from(WardrobeModel).where(*conditions)
        )
        total = total_result.scalar() or 0

        items_result = await self.db.execute(
            select(WardrobeModel)
            .where(*conditions)
            .order_by(WardrobeModel.weight.asc(), WardrobeModel.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(items_result.scalars().all()), total

    async def list_categories(self, user_id: int) -> list[dict]:
        """查询用户衣橱中所有分类及数量，按数量倒序"""
        from sqlalchemy import func
        result = await self.db.execute(
            select(WardrobeModel.category, func.count().label("count"))
            .where(
                WardrobeModel.user_id == user_id,
                WardrobeModel.status == 2,
                WardrobeModel.category.isnot(None),
            )
            .group_by(WardrobeModel.category)
            .order_by(func.count().desc())
        )
        return [{"category": row.category, "count": row.count} for row in result.all()]

    async def create(self, user_id: int, data: WardrobeCreateSchema) -> WardrobeModel:
        now = datetime.now()
        obj = WardrobeModel(
            user_id=user_id,
            created_id=user_id,
            updated_id=user_id,
            created_time=now,
            updated_time=now,
            **data.model_dump(),
        )
        self.db.add(obj)
        await self.db.flush()
        await self.db.refresh(obj)
        return obj

    async def update(self, item_id: int, user_id: int, data: WardrobeUpdateSchema) -> WardrobeModel | None:
        values = {k: v for k, v in data.model_dump(exclude_unset=True).items()}
        values["updated_time"] = datetime.now()
        values["updated_id"] = user_id
        await self.db.execute(
            update(WardrobeModel)
            .where(WardrobeModel.id == item_id, WardrobeModel.user_id == user_id)
            .values(**values)
        )
        await self.db.flush()
        return await self.get_by_id(item_id, user_id)

    async def update_recognize_result(self, item_id: int, **kwargs) -> None:
        """更新识别结果（status / description / 各识别字段），不校验 user_id（后台任务调用）"""
        kwargs["updated_time"] = datetime.now()
        await self.db.execute(
            update(WardrobeModel)
            .where(WardrobeModel.id == item_id)
            .values(**kwargs)
        )
        await self.db.flush()
        await self.db.commit()

    async def delete(self, item_id: int, user_id: int) -> None:
        await self.db.execute(
            delete(WardrobeModel).where(
                WardrobeModel.id == item_id,
                WardrobeModel.user_id == user_id,
            )
        )
        await self.db.flush()
