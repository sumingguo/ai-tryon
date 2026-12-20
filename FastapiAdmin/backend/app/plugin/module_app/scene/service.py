from app.api.v1.module_system.auth.schema import AuthSchema
from app.core.base_schema import BatchSetAvailable
from app.core.exceptions import CustomException

from .crud import TryonSceneCRUD
from .schema import TryonSceneAppSchema, TryonSceneCreateSchema, TryonSceneOutSchema, TryonSceneQueryParam, TryonSceneUpdateSchema


class TryonSceneService:
    """试衣场景业务逻辑层"""

    @classmethod
    async def detail_service(cls, auth: AuthSchema, id: int) -> dict:
        obj = await TryonSceneCRUD(auth).get_by_id_crud(id=id)
        if not obj:
            raise CustomException(msg="该场景不存在")
        return TryonSceneOutSchema.model_validate(obj).model_dump()

    @classmethod
    async def page_service(cls, auth: AuthSchema, page_no: int, page_size: int, search: TryonSceneQueryParam | None = None, order_by: list[dict] | None = None) -> dict:
        return await TryonSceneCRUD(auth).page_crud(
            offset=(page_no - 1) * page_size,
            limit=page_size,
            order_by=order_by,
            search=search.__dict__ if search else {},
        )

    @classmethod
    async def app_list_service(cls, auth: AuthSchema) -> list[dict]:
        """App端：获取所有启用的场景列表"""
        objs = await TryonSceneCRUD(auth).get_enabled_list_crud()
        return [obj.model_dump() for obj in objs]

    @classmethod
    async def create_service(cls, auth: AuthSchema, data: TryonSceneCreateSchema) -> dict:
        obj = await TryonSceneCRUD(auth).create_crud(data=data)
        return TryonSceneOutSchema.model_validate(obj).model_dump()

    @classmethod
    async def update_service(cls, auth: AuthSchema, id: int, data: TryonSceneUpdateSchema) -> dict:
        obj = await TryonSceneCRUD(auth).get_by_id_crud(id=id)
        if not obj:
            raise CustomException(msg="更新失败，该场景不存在")
        obj = await TryonSceneCRUD(auth).update_crud(id=id, data=data)
        return TryonSceneOutSchema.model_validate(obj).model_dump()

    @classmethod
    async def delete_service(cls, auth: AuthSchema, ids: list[int]) -> None:
        if not ids:
            raise CustomException(msg="删除失败，删除对象不能为空")
        await TryonSceneCRUD(auth).delete_crud(ids=ids)

    @classmethod
    async def set_available_service(cls, auth: AuthSchema, data: BatchSetAvailable) -> None:
        await TryonSceneCRUD(auth).set_available_crud(ids=data.ids, status=data.status)
