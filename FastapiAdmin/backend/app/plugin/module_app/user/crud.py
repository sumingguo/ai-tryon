"""用户 CRUD"""
import json

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from .model import AiImageProcessModel, AiUserModel
from .schema import AiUserUpdateSchema


class AiUserCRUD:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, user_id: int) -> AiUserModel | None:
        result = await self.db.execute(select(AiUserModel).where(AiUserModel.id == user_id))
        return result.scalars().first()

    async def get_by_phone(self, phone: str) -> AiUserModel | None:
        result = await self.db.execute(select(AiUserModel).where(AiUserModel.phone == phone))
        return result.scalars().first()

    async def create(self, phone: str, device_info: dict | None = None) -> AiUserModel:
        from datetime import datetime
        
        user_data = {
            "phone": phone,
            "nickname": f"用户{phone[-4:]}",
            "gender": 0,  # 0: 未知
            "status": 1,  # 1: 启用
            "created_time": datetime.now(),
            "updated_time": datetime.now(),
        }
        
        if device_info:
            user_data.update({
                "app_version": device_info.get("app_version"),
                "device_id": device_info.get("device_id"),
                "device_os": device_info.get("device_os"),
                "device_model": device_info.get("device_model"),
                "register_source": device_info.get("source"),
                "last_login_ip": device_info.get("last_login_ip"),
                "last_active_time": datetime.now(),
            })
            
        user = AiUserModel(**user_data)
        self.db.add(user)
        await self.db.flush()
        await self.db.refresh(user)
        return user

    async def update(self, user_id: int, data: AiUserUpdateSchema) -> AiUserModel | None:
        from datetime import datetime
        update_data = {k: v for k, v in data.model_dump(exclude_unset=True).items() if v not in (None, "")}
        if not update_data:
            return await self.get_by_id(user_id)
        update_data["updated_time"] = datetime.now()
        await self.db.execute(
            update(AiUserModel).where(AiUserModel.id == user_id).values(**update_data)
        )
        return await self.get_by_id(user_id)


class AiImageProcessCRUD:
    """图像处理 CRUD"""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(
        self,
        user_id: int,
        original_image_url: str,
        target_id: int | None = None,
        target_type: str | None = None,
        process_type: int = 1,
        process_params: dict | None = None,
    ) -> AiImageProcessModel:
        """创建图像处理记录"""
        from datetime import datetime
        record = AiImageProcessModel(
            uuid=__import__("uuid").uuid4().hex,
            user_id=user_id,
            target_id=target_id,
            target_type=target_type,
            original_image_url=original_image_url,
            process_type=process_type,
            process_status=0,  # 待处理
            process_params=json.dumps(process_params, ensure_ascii=False) if process_params else None,
            created_time=datetime.now(),
            updated_time=datetime.now(),
        )
        self.db.add(record)
        await self.db.flush()
        await self.db.refresh(record)
        return record

    async def get_by_id(self, record_id: int) -> AiImageProcessModel | None:
        """根据 ID 获取记录"""
        result = await self.db.execute(
            select(AiImageProcessModel).where(AiImageProcessModel.id == record_id)
        )
        return result.scalars().first()

    async def get_by_id_and_user(
        self, record_id: int, user_id: int
    ) -> AiImageProcessModel | None:
        """根据 ID 和用户 ID 获取记录"""
        result = await self.db.execute(
            select(AiImageProcessModel)
            .where(AiImageProcessModel.id == record_id)
            .where(AiImageProcessModel.user_id == user_id)
        )
        return result.scalars().first()

    async def update_status(
        self,
        record_id: int,
        process_status: int,
        processed_image_url: str | None = None,
        result_json: dict | None = None,
        error_msg: str | None = None,
    ) -> AiImageProcessModel | None:
        """更新处理状态"""
        from datetime import datetime
        update_values = {
            "process_status": process_status,
            "updated_time": datetime.now(),
        }
        if processed_image_url is not None:
            update_values["processed_image_url"] = processed_image_url
        if result_json is not None:
            update_values["result_json"] = json.dumps(result_json, ensure_ascii=False)
        if error_msg is not None:
            update_values["error_msg"] = error_msg

        await self.db.execute(
            update(AiImageProcessModel)
            .where(AiImageProcessModel.id == record_id)
            .values(**update_values)
        )
        await self.db.flush()

        return await self.get_by_id(record_id)

    async def get_by_user_id(self, user_id: int, limit: int = 10) -> list[AiImageProcessModel]:
        """获取用户的处理记录列表"""
        result = await self.db.execute(
            select(AiImageProcessModel)
            .where(AiImageProcessModel.user_id == user_id)
            .order_by(AiImageProcessModel.created_time.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
