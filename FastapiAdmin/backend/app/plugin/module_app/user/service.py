"""用户业务逻辑"""
import asyncio
import json

from app.config.setting import settings
from app.core.exceptions import CustomException
from app.open.schema import OpenAuthSchema

from .crud import AiImageProcessCRUD, AiUserCRUD
from .schema import AiUserOutSchema, AiUserUpdateSchema
from .tasks import process_user_body_image


class AiUserService:

    @classmethod
    async def get_profile_service(cls, auth: OpenAuthSchema) -> dict:
        user = await AiUserCRUD(auth.db).get_by_id(auth.user_id)
        if not user:
            raise CustomException(msg="用户不存在")
        return AiUserOutSchema.model_validate(user).model_dump()

    @classmethod
    async def update_profile_service(cls, auth: OpenAuthSchema, data: AiUserUpdateSchema) -> dict:
        user = await AiUserCRUD(auth.db).get_by_id(auth.user_id)
        if not user:
            raise CustomException(msg="用户不存在")

        # 检查是否传入了体型图片
        body_image_url = data.body_image_url
        update_data = data.model_dump(exclude_unset=True)
        has_new_body_image = body_image_url is not None and body_image_url != ""

        if has_new_body_image:
            # 1. 创建图像处理记录
            crud = AiImageProcessCRUD(auth.db)
            process_record = await crud.create(
                user_id=auth.user_id,
                original_image_url=body_image_url,
                target_id=auth.user_id,
                target_type="user",
                process_type=1,  # 美化
                process_params={"type": "beautify"},
            )

            # 2. 更新用户信息（使用原始图片 URL）
            user = await AiUserCRUD(auth.db).update(auth.user_id, data)

            # 3. 提交异步任务处理图片
            asyncio.create_task(
                process_user_body_image(
                    user_id=auth.user_id,
                    original_image_url=body_image_url,
                    process_record_id=process_record.id,
                    db_url=settings.ASYNC_DB_URI,
                )
            )

            # 4. 返回当前用户信息（图片URL仍为原始值）
            result = AiUserOutSchema.model_validate(user).model_dump()
            result["_image_processing"] = True
            result["_process_record_id"] = process_record.id
            return result
        else:
            # 普通更新，无需处理图片
            user = await AiUserCRUD(auth.db).update(auth.user_id, data)
            return AiUserOutSchema.model_validate(user).model_dump()

    @classmethod
    async def delete_account_service(cls, auth: OpenAuthSchema) -> None:
        """注销用户账号（软删除）：禁用账号 + 手机号加 # 号以便重新注册"""
        from datetime import datetime
        from sqlalchemy import update

        from .model import AiUserModel

        # 先查询用户当前手机号，加 # 后更新
        user = await AiUserCRUD(auth.db).get_by_id(auth.user_id)
        if not user:
            return

        new_phone = f"{user.phone}#" if user.phone else None

        await auth.db.execute(
            update(AiUserModel)
            .where(AiUserModel.id == auth.user_id)
            .values(
                phone=new_phone,
                status=0,  # 禁用账号
                updated_time=datetime.now(),
            )
        )
        await auth.db.flush()
