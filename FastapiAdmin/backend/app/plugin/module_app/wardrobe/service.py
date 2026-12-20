"""衣橱业务逻辑"""
import asyncio

from app.config.setting import settings
from app.core.database import async_db_session
from app.core.exceptions import CustomException
from app.core.logger import log
from app.open.schema import OpenAuthSchema

from .crud import WardrobeCRUD
from .milvus_crud import insert_wardrobe_vector, upsert_wardrobe_vector, delete_wardrobe_vector
from .recognize import recognize_clothing
from .schema import (
    WardrobeCreateSchema,
    WardrobeOutSchema,
    WardrobeRecognizeOutSchema,
    WardrobeUpdateSchema,
    WardrobeUploadSchema,
)


async def _recognize_background(item_id: int, user_id: int, image_url: str, frontend_category: str) -> None:
    """后台异步执行 AI 识别，更新数据库记录"""
    async with async_db_session() as db:
        crud = WardrobeCRUD(db)
        try:
            await crud.update_recognize_result(item_id, status=1)

            result = await recognize_clothing(image_url)

            if not result:
                await crud.update_recognize_result(
                    item_id,
                    status=3,
                    description=f"AI识别失败：图片未涉及任何衣物元素",
                )
                return

            for field in ("min_temperature", "max_temperature"):
                val = result.get(field)
                if val is not None:
                    try:
                        result[field] = float(val)
                    except (ValueError, TypeError):
                        result[field] = None

            recognized = WardrobeRecognizeOutSchema(
                **{k: result.get(k) for k in WardrobeRecognizeOutSchema.model_fields}
            )

            if recognized.clothing_name in ("无", "无服装", "无衣物"):
                await crud.update_recognize_result(
                    item_id,
                    status=3,
                    description=f"AI识别失败：图片未涉及任何衣物元素",
                )
                return

            final_category = recognized.category or frontend_category

            update_data = {
                "status": 2,
                "clothing_name": recognized.clothing_name or "未知衣物",
                "category": final_category,
                "color": recognized.color,
                "style": recognized.style,
                "scene": recognized.scene,
                "season": recognized.season,
                "min_temperature": recognized.min_temperature,
                "max_temperature": recognized.max_temperature,
                "tags": recognized.tags,
                "description": recognized.description,
            }
            await crud.update_recognize_result(item_id, **update_data)

            obj = await crud.get_by_id(item_id, user_id)
            if obj:
                out = WardrobeOutSchema.model_validate(obj).model_dump(mode="json")
                asyncio.create_task(insert_wardrobe_vector(out))

            log.info(f"衣物识别成功: item_id={item_id}, category={final_category}")

        except Exception as e:
            log.error(f"衣物识别后台任务异常: item_id={item_id}, error={e}")
            try:
                await crud.update_recognize_result(
                    item_id,
                    status=3,
                    description=f"识别异常：{str(e)}",
                )
            except Exception:
                pass


class WardrobeService:

    @classmethod
    async def recognize_service(cls, auth: OpenAuthSchema, data: WardrobeUploadSchema) -> dict:
        """AI 异步识别衣物图片：先入库返回 record_id，后台执行 AI 识别"""
        create_data = WardrobeCreateSchema(
            image_url=data.image_url,
            clothing_name="待识别",
            category=data.category,
            status=1,
        )
        obj = await WardrobeCRUD(auth.db).create(auth.user_id, create_data)

        asyncio.create_task(_recognize_background(
            item_id=obj.id,
            user_id=auth.user_id,
            image_url=data.image_url,
            frontend_category=data.category,
        ))

        out = WardrobeOutSchema.model_validate(obj).model_dump(mode="json")
        return out

    @classmethod
    async def categories_service(cls, auth: OpenAuthSchema) -> list[dict]:
        """获取衣橱分类列表：已登录返回系统分类+用户分类并集，未登录仅返回系统分类"""
        # 配置分类（保持字典配置顺序）
        config_category_list: list[str] = []

        async with async_db_session() as db:
            from app.api.v1.module_system.auth.schema import AuthSchema
            from app.api.v1.module_system.dict.crud import DictDataCRUD
            dict_auth = AuthSchema(db=db, user_id=auth.user_id, token="")
            dict_crud = DictDataCRUD(dict_auth)
            dict_list = await dict_crud.get_obj_list_by_dict_type_crud(
                dict_type="ai_clothing_category", status="0"
            )
            for row in dict_list:
                label = getattr(row, "dict_label", None)
                if label:
                    config_category_list.append(label)

        config_category_set = set(config_category_list)

        # 未登录时仅返回系统配置分类（count 均为 0）
        if not auth.user_id:
            return [{"category": label, "count": 0} for label in config_category_list]

        user_categories = await WardrobeCRUD(auth.db).list_categories(auth.user_id)
        user_category_map = {item["category"]: item["count"] for item in user_categories}

        result: list[dict] = []
        seen: set[str] = set()

        # 1. 配置分类在前（保持字典配置顺序）
        for label in config_category_list:
            seen.add(label)
            result.append({"category": label, "count": user_category_map.get(label, 0)})

        # 2. 用户独有分类在后（数据库查询顺序）
        for cat in user_categories:
            if cat["category"] and cat["category"] not in seen:
                seen.add(cat["category"])
                result.append({"category": cat["category"], "count": cat["count"]})

        return result

    @classmethod
    async def list_service(cls, auth: OpenAuthSchema, page: int, page_size: int, category: str | None, status: int | None) -> dict:
        # 未登录时返回空列表
        if not auth.user_id:
            return {
                "items": [],
                "total": 0,
                "page": page,
                "page_size": page_size,
            }

        items, total = await WardrobeCRUD(auth.db).list_by_user_page(
            user_id=auth.user_id,
            page=page,
            page_size=page_size,
            category=category or None,
            status=status,
        )
        return {
            "items": [WardrobeOutSchema.model_validate(obj).model_dump(mode="json") for obj in items],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    @classmethod
    async def detail_service(cls, auth: OpenAuthSchema, item_id: int) -> dict:
        obj = await WardrobeCRUD(auth.db).get_by_id(item_id, auth.user_id)
        if not obj:
            raise CustomException(msg="衣物不存在或无权访问")
        return WardrobeOutSchema.model_validate(obj).model_dump(mode="json")

    @classmethod
    async def create_service(cls, auth: OpenAuthSchema, data: WardrobeCreateSchema) -> dict:
        obj = await WardrobeCRUD(auth.db).create(auth.user_id, data)
        out = WardrobeOutSchema.model_validate(obj).model_dump(mode="json")
        
        # 异步写入 Milvus，不阻塞响应
        asyncio.create_task(insert_wardrobe_vector(out))
        
        return out

    @classmethod
    async def update_service(cls, auth: OpenAuthSchema, item_id: int, data: WardrobeUpdateSchema) -> dict:
        obj = await WardrobeCRUD(auth.db).get_by_id(item_id, auth.user_id)
        if not obj:
            raise CustomException(msg="衣物不存在或无权访问")

        # 记录本次修改的字段（用于 Milvus 智能更新）
        changed_fields = set(data.model_dump(exclude_unset=True).keys())

        obj = await WardrobeCRUD(auth.db).update(item_id, auth.user_id, data)
        out = WardrobeOutSchema.model_validate(obj).model_dump(mode="json")

        # 同步更新 Milvus 向量数据
        asyncio.create_task(upsert_wardrobe_vector(out, changed_fields))

        return out

    @classmethod
    async def delete_service(cls, auth: OpenAuthSchema, item_id: int) -> None:
        print(item_id, auth.user_id)
        obj = await WardrobeCRUD(auth.db).get_by_id(item_id, auth.user_id)
        if not obj:
            raise CustomException(msg="衣物不存在或无权访问")
        await WardrobeCRUD(auth.db).delete(item_id, auth.user_id)

        # 异步从 Milvus 中删除对应的向量数据
        asyncio.create_task(delete_wardrobe_vector(wardrobe_id=item_id, user_id=auth.user_id))
