"""外部 API 认证业务逻辑"""
import json
import random
import uuid
from datetime import datetime, timedelta

from alibabacloud_dysmsapi20170525.client import Client as DysmsapiClient
from alibabacloud_dysmsapi20170525 import models as dysmsapi_models
from alibabacloud_tea_openapi import models as open_api_models
from alibabacloud_tea_util import models as util_models
from redis.asyncio.client import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.setting import settings
from app.core.exceptions import CustomException
from app.core.logger import log
from app.core.open_security import create_open_token
from app.core.redis_crud import RedisCURD
from app.open.schema import OpenJWTOutSchema, OpenJWTPayloadSchema
from app.plugin.module_app.user.crud import AiUserCRUD

from .schema import RefreshTokenSchema, SmsLoginSchema, SmsSendSchema


def _create_dysms_client() -> DysmsapiClient:
    """
    使用 settings 中的 AccessKey 初始化阿里云短信 Client
    """
    access_key_id = getattr(settings, "ALIBABA_CLOUD_ACCESS_KEY_ID", "")
    access_key_secret = getattr(settings, "ALIBABA_CLOUD_ACCESS_KEY_SECRET", "")
    if not access_key_id or not access_key_secret:
        raise CustomException(
            msg="阿里云凭据未配置，请检查 .env.dev 中的 ALIBABA_CLOUD_ACCESS_KEY_ID 和 "
            "ALIBABA_CLOUD_ACCESS_KEY_SECRET",
            code=500,
        )
    config = open_api_models.Config(
        access_key_id=access_key_id,
        access_key_secret=access_key_secret,
    )
    config.endpoint = "dysmsapi.aliyuncs.com"
    return DysmsapiClient(config)

# Redis key 前缀（与 open_dependencies 保持一致）
OPEN_ACCESS_TOKEN_PREFIX = "open:access_token:"
OPEN_REFRESH_TOKEN_PREFIX = "open:refresh_token:"


class OpenAuthService:

    @classmethod
    async def send_sms_service(cls, data: SmsSendSchema, redis: Redis) -> dict:
        """发送短信验证码"""
        redis_crud = RedisCURD(redis)

        lock_key = f"{settings.SMS_CODE_REDIS_PREFIX}lock:{data.phone}"
        locked = await redis_crud.exists(lock_key)
        if locked:
            raise CustomException(msg="发送过于频繁，请稍后再试")

        code = str(random.randint(100000, 999999))

        sign_name = settings.SMS_SIGN_NAME
        template_code = settings.SMS_TEMPLATE_CODE
        if not sign_name or not template_code:
            raise CustomException(msg="短信配置不完整，请检查 SMS_SIGN_NAME 和 SMS_TEMPLATE_CODE")

        client = _create_dysms_client()
        send_sms_request = dysmsapi_models.SendSmsRequest(
            phone_numbers=data.phone,
            template_code=template_code,
            sign_name=sign_name,
            template_param=json.dumps({"code": code}),
        )
        runtime = util_models.RuntimeOptions()

        try:
            resp = await client.send_sms_with_options_async(send_sms_request, runtime)
            log.info(f"短信发送响应: {resp}")
            if resp.body.code != "OK":
                raise CustomException(
                    msg=f"短信发送失败: [{resp.body.code}] {resp.body.message}",
                    code=500,
                )
        except CustomException:
            raise
        except Exception as e:
            log.error(f"短信发送异常: {e}")
            raise CustomException(
                msg=f"短信发送失败: {getattr(e, 'message', str(e))}",
                code=500,
            )

        await redis_crud.set(
            key=f"{settings.SMS_CODE_REDIS_PREFIX}{data.phone}",
            value=code,
            expire=settings.SMS_CODE_EXPIRE_SECONDS,
        )
        await redis_crud.set(key=lock_key, value="1", expire=60)

        return {"msg": "验证码已发送"}

    @classmethod
    async def login_service(cls, data: SmsLoginSchema, device_info: dict, db: AsyncSession, redis: Redis) -> dict:
        """手机号 + 验证码登录"""
        redis_crud = RedisCURD(redis)
        code_key = f"{settings.SMS_CODE_REDIS_PREFIX}{data.phone}"

        special_code = getattr(settings, "SMS_SPECIAL_CODE", "")
        if special_code and data.code == special_code:
            log.info(f"特殊验证码绕过校验，手机号: {data.phone}")
        else:
            stored_code = await redis_crud.get(code_key)
            if not stored_code:
                raise CustomException(msg="验证码错误或已过期，请重新获取")
            if stored_code != data.code:
                raise CustomException(msg="验证码错误")
            await redis_crud.delete(code_key)

        crud = AiUserCRUD(db)
        user = await crud.get_by_phone(data.phone)
        is_new_user = False

        if not user:
            user = await crud.create(phone=data.phone, device_info=device_info)
            is_new_user = True
            log.info(f"短信登录自动注册新用户: id={user.id}, 手机号: {data.phone}")
        else:
            from datetime import datetime
            from sqlalchemy import update
            from app.plugin.module_app.user.model import AiUserModel

            update_data = {"last_active_time": datetime.now()}

            if device_info.get("last_login_ip"):
                update_data["last_login_ip"] = device_info.get("last_login_ip")
            if device_info.get("app_version"):
                update_data["app_version"] = device_info.get("app_version")
            if device_info.get("device_id"):
                update_data["device_id"] = device_info.get("device_id")
            if device_info.get("device_os"):
                update_data["device_os"] = device_info.get("device_os")
            if device_info.get("device_model"):
                update_data["device_model"] = device_info.get("device_model")

            await db.execute(
                update(AiUserModel).where(AiUserModel.id == user.id).values(**update_data)
            )
            await db.commit()
            log.info(f"短信登录已有用户: id={user.id}, 手机号: {data.phone}")

        if user.status == 0:
            raise CustomException(msg="账号已被禁用，请联系管理员", code=403)

        jwt_token = await cls._build_tokens(user_id=user.id, redis=redis)
        jwt_token["is_new_user"] = is_new_user
        jwt_token["user_id"] = user.id
        return jwt_token

    @classmethod
    async def refresh_token_service(cls, data: RefreshTokenSchema, redis: Redis) -> dict:
        """刷新 access_token"""
        from app.core.open_security import decode_open_token

        payload = decode_open_token(data.refresh_token)
        if not payload.is_refresh:
            raise CustomException(msg="非法的刷新token", code=10401, status_code=401)

        user_info = json.loads(payload.sub)
        user_id = user_info.get("user_id")
        session_id = user_info.get("session_id")

        redis_crud = RedisCURD(redis)
        refresh_key = f"{OPEN_REFRESH_TOKEN_PREFIX}{session_id}"
        if not await redis_crud.exists(refresh_key):
            raise CustomException(msg="刷新token已失效，请重新登录", code=10401, status_code=401)

        # 删除旧 session，颁发新 token
        await redis_crud.delete(f"{OPEN_ACCESS_TOKEN_PREFIX}{session_id}", refresh_key)
        return await cls._build_tokens(user_id=int(user_id), redis=redis)

    @classmethod
    async def logout_service(cls, user_id: int, session_id: str, redis: Redis) -> None:
        """退出登录"""
        redis_crud = RedisCURD(redis)
        await redis_crud.delete(
            f"{OPEN_ACCESS_TOKEN_PREFIX}{session_id}",
            f"{OPEN_REFRESH_TOKEN_PREFIX}{session_id}",
        )

    @classmethod
    async def _build_tokens(cls, user_id: int, redis: Redis) -> dict:
        """生成 access_token + refresh_token 并写入 Redis"""
        session_id = str(uuid.uuid4())
        sub_payload = json.dumps({"user_id": str(user_id), "session_id": session_id})

        now = datetime.utcnow()
        access_exp = now + timedelta(minutes=settings.OPEN_ACCESS_TOKEN_EXPIRE_MINUTES)
        refresh_exp = now + timedelta(minutes=settings.OPEN_REFRESH_TOKEN_EXPIRE_MINUTES)

        access_token = create_open_token(
            OpenJWTPayloadSchema(sub=sub_payload, is_refresh=False, exp=access_exp)
        )
        refresh_token = create_open_token(
            OpenJWTPayloadSchema(sub=sub_payload, is_refresh=True, exp=refresh_exp)
        )

        redis_crud = RedisCURD(redis)
        await redis_crud.set(
            key=f"{OPEN_ACCESS_TOKEN_PREFIX}{session_id}",
            value=sub_payload,
            expire=settings.OPEN_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )
        await redis_crud.set(
            key=f"{OPEN_REFRESH_TOKEN_PREFIX}{session_id}",
            value=sub_payload,
            expire=settings.OPEN_REFRESH_TOKEN_EXPIRE_MINUTES * 60,
        )

        return OpenJWTOutSchema(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="Bearer",
            expires_in=settings.OPEN_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        ).model_dump()
