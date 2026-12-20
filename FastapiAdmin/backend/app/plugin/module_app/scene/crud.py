from sqlalchemy import select

from app.api.v1.module_system.auth.schema import AuthSchema
from app.core.base_crud import CRUDBase

from .model import TryonSceneModel
from .schema import TryonSceneAppSchema, TryonSceneCreateSchema, TryonSceneOutSchema, TryonSceneUpdateSchema


class TryonSceneCRUD(CRUDBase[TryonSceneModel, TryonSceneCreateSchema, TryonSceneUpdateSchema]):
    """试衣场景数据层"""

    def __init__(self, auth: AuthSchema) -> None:
        super().__init__(model=TryonSceneModel, auth=auth)

    async def get_by_id_crud(self, id: int) -> TryonSceneModel | None:
        return await self.get(id=id)

    async def page_crud(self, offset: int, limit: int, order_by: list[dict] | None = None, search: dict | None = None) -> dict:
        return await self.page(
            offset=offset, limit=limit,
            order_by=order_by or [{"weight": "asc"}],
            search=search or {},
            out_schema=TryonSceneOutSchema,
        )

    async def get_enabled_list_crud(self) -> list[TryonSceneAppSchema]:
        """获取所有启用的场景列表，按 weight 升序"""
        sql = (
            select(self.model)
            .where(self.model.status == "1")
            .order_by(self.model.weight.asc())
        )
        result = await self.auth.db.execute(sql)
        objs = result.scalars().all()
        return [TryonSceneAppSchema.model_validate(obj) for obj in objs]

    async def create_crud(self, data: TryonSceneCreateSchema) -> TryonSceneModel | None:
        return await self.create(data=data)

    async def update_crud(self, id: int, data: TryonSceneUpdateSchema) -> TryonSceneModel | None:
        return await self.update(id=id, data=data)

    async def delete_crud(self, ids: list[int]) -> None:
        return await self.delete(ids=ids)

    async def set_available_crud(self, ids: list[int], status: str) -> None:
        return await self.set(ids=ids, status=status)
