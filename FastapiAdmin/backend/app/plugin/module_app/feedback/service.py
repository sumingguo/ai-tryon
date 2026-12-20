"""问题反馈业务逻辑"""
from app.core.exceptions import CustomException
from app.open.schema import OpenAuthSchema
from app.utils.email_util import EmailUtil

from .schema import FeedbackCreateSchema


class FeedbackService:

    @classmethod
    async def submit_feedback_service(cls, auth: OpenAuthSchema, data: FeedbackCreateSchema) -> dict:
        """
        提交问题反馈

        参数:
        - auth: 认证信息
        - data: 反馈数据

        返回:
        - dict: 提交结果
        """
        # 获取用户信息
        from app.plugin.module_app.user.crud import AiUserCRUD

        user = await AiUserCRUD(auth.db).get_by_id(auth.user_id)
        if not user:
            raise CustomException(msg="用户不存在")

        # 获取用户名和手机号
        username = user.nickname or user.phone or "未知用户"
        phone = user.phone or "未绑定手机号"

        # 发送邮件给管理员
        success = EmailUtil.send_feedback_email(
            category=data.category.value,
            content=data.content,
            username=username,
            phone=phone,
            image_urls=data.image_urls,
        )

        if not success:
            raise CustomException(msg="反馈提交失败，请稍后重试")

        return {"message": "提交成功"}
