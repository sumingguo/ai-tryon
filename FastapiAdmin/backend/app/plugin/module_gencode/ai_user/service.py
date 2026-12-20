# -*- coding: utf-8 -*-

import io

import pandas as pd
from fastapi import UploadFile

from app.api.v1.module_system.auth.schema import AuthSchema
from app.core.base_schema import BatchSetAvailable
from app.core.exceptions import CustomException
from app.core.logger import log
from app.utils.excel_util import ExcelUtil

from .crud import AiUserCRUD
from .schema import (
    AiUserCreateSchema,
    AiUserUpdateSchema,
    AiUserOutSchema,
    AiUserQueryParam
)


class AiUserService:
    """用户列表服务层"""

    @classmethod
    async def detail_ai_user_service(cls, auth: AuthSchema, id: int) -> dict:
        obj = await AiUserCRUD(auth).get_by_id_ai_user_crud(id=id)
        if not obj:
            raise CustomException(msg="该数据不存在")
        return AiUserOutSchema.model_validate(obj).model_dump()

    @classmethod
    async def list_ai_user_service(
        cls,
        auth: AuthSchema,
        search: AiUserQueryParam | None = None,
        order_by: list[dict] | None = None,
    ) -> list[dict]:
        search_dict = search.__dict__ if search else None
        obj_list = await AiUserCRUD(auth).list_ai_user_crud(search=search_dict, order_by=order_by)
        return [AiUserOutSchema.model_validate(obj).model_dump() for obj in obj_list]

    @classmethod
    async def page_ai_user_service(
        cls,
        auth: AuthSchema,
        page_no: int,
        page_size: int,
        search: AiUserQueryParam | None = None,
        order_by: list[dict] | None = None,
    ) -> dict:
        search_dict = search.__dict__ if search else {}
        order_by_list = order_by or [{"id": "asc"}]
        offset = (page_no - 1) * page_size
        return await AiUserCRUD(auth).page_ai_user_crud(
            offset=offset,
            limit=page_size,
            order_by=order_by_list,
            search=search_dict,
        )

    @classmethod
    async def create_ai_user_service(cls, auth: AuthSchema, data: AiUserCreateSchema) -> dict:
        create_data = data.model_dump()
        if "status" in create_data and create_data["status"] is not None:
            create_data["status"] = int(create_data["status"])
        obj = await AiUserCRUD(auth).create_ai_user_crud(data=data)
        return AiUserOutSchema.model_validate(obj).model_dump()

    @classmethod
    async def update_ai_user_service(cls, auth: AuthSchema, id: int, data: AiUserUpdateSchema) -> dict:
        obj = await AiUserCRUD(auth).get_by_id_ai_user_crud(id=id)
        if not obj:
            raise CustomException(msg="更新失败，该数据不存在")
        obj = await AiUserCRUD(auth).update_ai_user_crud(id=id, data=data)
        return AiUserOutSchema.model_validate(obj).model_dump()

    @classmethod
    async def delete_ai_user_service(cls, auth: AuthSchema, ids: list[int]) -> None:
        if len(ids) < 1:
            raise CustomException(msg="删除失败，删除对象不能为空")
        for id in ids:
            obj = await AiUserCRUD(auth).get_by_id_ai_user_crud(id=id)
            if not obj:
                raise CustomException(msg=f"删除失败，ID为{id}的数据不存在")
        await AiUserCRUD(auth).delete_ai_user_crud(ids=ids)

    @classmethod
    async def set_available_ai_user_service(cls, auth: AuthSchema, data: BatchSetAvailable) -> None:
        ids_status = [(uid, int(data.status)) for uid in data.ids]
        for uid, status in ids_status:
            await AiUserCRUD(auth).set_available_ai_user_crud(ids=[uid], status=str(status))

    @classmethod
    async def batch_export_ai_user_service(cls, obj_list: list[dict]) -> bytes:
        mapping_dict = {
            "id": "主键ID",
            "nickname": "昵称",
            "phone": "手机号",
            "email": "邮箱",
            "avatar_url": "头像URL",
            "birthday": "生日",
            "gender": "性别(0:未知 1:男 2:女)",
            "height": "身高(cm)",
            "weight": "体重(kg)",
            "body_image_url": "体型图片URL",
            "status": "是否启用(1:启用 0:禁用)",
            "description": "备注/描述",
            "device_os": "设备系统",
            "device_model": "设备型号",
            "device_id": "设备唯一标识ID",
            "app_version": "App版本号",
            "register_source": "注册来源",
            "last_active_time": "最后活跃时间",
            "last_login_ip": "最后登录IP",
            "created_time": "创建时间",
            "updated_time": "更新时间",
            "created_id": "创建人ID",
            "updated_id": "更新人ID",
        }
        data = obj_list.copy()
        for item in data:
            item["status"] = "启用" if item.get("status") in (1, "1", "0") else "停用"
            creator_info = item.get("created_id")
            item["created_id"] = creator_info.get("name", "未知") if isinstance(creator_info, dict) else "未知"

        return ExcelUtil.export_list2excel(list_data=data, mapping_dict=mapping_dict)

    @classmethod
    async def batch_import_ai_user_service(
        cls, auth: AuthSchema, file: UploadFile, update_support: bool = False
    ) -> str:
        header_dict = {
            "主键ID": "id",
            "昵称": "nickname",
            "手机号": "phone",
            "邮箱": "email",
            "头像URL": "avatar_url",
            "生日": "birthday",
            "性别(0:未知 1:男 2:女)": "gender",
            "身高(cm)": "height",
            "体重(kg)": "weight",
            "体型图片URL": "body_image_url",
            "是否启用(1:启用 0:禁用)": "status",
            "备注/描述": "description",
            "设备系统": "device_os",
            "设备型号": "device_model",
            "设备唯一标识ID": "device_id",
            "App版本号": "app_version",
            "注册来源": "register_source",
            "最后活跃时间": "last_active_time",
            "最后登录IP": "last_login_ip",
            "创建时间": "created_time",
            "更新时间": "updated_time",
            "创建人ID": "created_id",
            "更新人ID": "updated_id",
        }

        try:
            contents = await file.read()
            df = pd.read_excel(io.BytesIO(contents))
            await file.close()

            if df.empty:
                raise CustomException(msg="导入文件为空")

            missing_headers = [header for header in header_dict.keys() if header not in df.columns]
            if missing_headers:
                raise CustomException(msg=f"导入文件缺少必要的列: {', '.join(missing_headers)}")

            df.rename(columns=header_dict, inplace=True)

            error_msgs = []
            success_count = 0
            count = 0

            for _index, row in df.iterrows():
                count += 1
                try:
                    row_data = row.to_dict()
                    import_data = {
                        k: v
                        for k, v in {
                            "nickname": row_data.get("nickname"),
                            "phone": row_data.get("phone"),
                            "email": row_data.get("email"),
                            "avatar_url": row_data.get("avatar_url"),
                            "birthday": row_data.get("birthday"),
                            "gender": row_data.get("gender"),
                            "height": row_data.get("height"),
                            "weight": row_data.get("weight"),
                            "body_image_url": row_data.get("body_image_url"),
                            "status": row_data.get("status"),
                            "description": row_data.get("description"),
                            "device_os": row_data.get("device_os"),
                            "device_model": row_data.get("device_model"),
                            "device_id": row_data.get("device_id"),
                            "app_version": row_data.get("app_version"),
                            "register_source": row_data.get("register_source"),
                            "last_active_time": row_data.get("last_active_time"),
                            "last_login_ip": row_data.get("last_login_ip"),
                            "created_time": row_data.get("created_time"),
                            "updated_time": row_data.get("updated_time"),
                            "created_id": row_data.get("created_id"),
                            "updated_id": row_data.get("updated_id"),
                        }.items()
                        if v is not None and str(v).strip() != ""
                    }
                    create_schema = AiUserCreateSchema.model_validate(import_data)
                    await AiUserService.create_ai_user_service(auth=auth, data=create_schema)
                    success_count += 1
                except Exception as e:
                    error_msgs.append(f"第{count}行: {str(e)}")
                    continue

            result = f"成功导入 {success_count} 条数据"
            if error_msgs:
                result += "\n错误信息:\n" + "\n".join(error_msgs)
            return result

        except CustomException:
            raise
        except Exception as e:
            log.error(f"批量导入失败: {str(e)}")
            raise CustomException(msg=f"导入失败: {str(e)}")

    @classmethod
    async def import_template_download_ai_user_service(cls) -> bytes:
        header_list = [
            "昵称",
            "手机号",
            "邮箱",
            "头像URL",
            "生日",
            "性别(0:未知 1:男 2:女)",
            "身高(cm)",
            "体重(kg)",
            "体型图片URL",
            "是否启用(1:启用 0:禁用)",
            "备注/描述",
            "设备系统",
            "设备型号",
            "设备唯一标识ID",
            "App版本号",
            "注册来源",
            "最后活跃时间",
            "最后登录IP",
        ]
        return ExcelUtil.get_excel_template(header_list=header_list, selector_header_list=[], option_list=[])
