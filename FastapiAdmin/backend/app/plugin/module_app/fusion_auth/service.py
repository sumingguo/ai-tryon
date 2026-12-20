"""融合认证业务逻辑"""
from alibabacloud_dypnsapi20170525.client import Client as DypnsapiClient
from alibabacloud_dypnsapi20170525 import models as dypnsapi_models
from alibabacloud_tea_openapi import models as open_api_models
from alibabacloud_tea_util import models as util_models
from fastapi import Request
from redis.asyncio.client import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.setting import settings
from app.core.exceptions import CustomException
from app.core.logger import log
from app.plugin.module_app.auth.service import OpenAuthService
from app.plugin.module_app.user.crud import AiUserCRUD

from .schema import FusionAuthTokenSchema, FusionVerifySchema


def _create_client() -> DypnsapiClient:
    """
    使用 settings 中的 ALIBABA_CLOUD_ACCESS_KEY_ID / SECRET 初始化阿里云 Dypnsapi Client。
    注意：不要使用默认的 CredentialClient()，因为它直接读 os.environ，
    而 .env.dev 通过 pydantic-settings 加载，不会自动同步到 os.environ。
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
    config.endpoint = "dypnsapi.aliyuncs.com"
    return DypnsapiClient(config)


async def get_fusion_auth_token(data: FusionAuthTokenSchema, device_os: str = "", bundle_id: str = "") -> dict:
    """
    调用阿里云融合认证接口，获取认证 Token

    Args:
        data: 请求参数，包含 platform 和 duration_seconds
        device_os: 设备操作系统，来自请求头 Device-Os（Android/iOS）
        bundle_id: iOS 应用的 BundleId，仅 iOS 时使用

    Returns:
        {
            "model": str,       # 认证 Token
            "message": str,     # 返回信息
            "request_id": str,  # 请求 ID
            "success": bool,    # 请求是否成功
        }
    """
    is_ios = device_os.lower() == "ios"
    
    if is_ios:
        scheme_code = getattr(settings, "FUSION_AUTH_SCHEME_CODE_IOS", "")
        bundle_id = bundle_id or getattr(settings, "FUSION_AUTH_BUNDLE_ID", "")
        if not scheme_code or not bundle_id:
            raise CustomException(
                msg="iOS 融合认证配置不完整，请检查 setting.py 中的 FUSION_AUTH_SCHEME_CODE_IOS、"
                "FUSION_AUTH_BUNDLE_ID",
                code=500,
            )
    else:
        scheme_code = getattr(settings, "FUSION_AUTH_SCHEME_CODE", "")
        package_name = getattr(settings, "FUSION_AUTH_PACKAGE_NAME", "")
        package_sign = getattr(settings, "FUSION_AUTH_PACKAGE_SIGN", "")
        if not all([scheme_code, package_name, package_sign]):
            raise CustomException(
                msg="Android 融合认证配置不完整，请检查 setting.py 中的 FUSION_AUTH_SCHEME_CODE、"
                "FUSION_AUTH_PACKAGE_NAME、FUSION_AUTH_PACKAGE_SIGN",
                code=500,
            )
        
    client = _create_client()
    
    if is_ios:
        request = dypnsapi_models.GetFusionAuthTokenRequest(
            scheme_code=scheme_code,
            bundle_id=bundle_id,
            platform="iOS",
            duration_seconds=data.duration_seconds,
        )
    else:
        request = dypnsapi_models.GetFusionAuthTokenRequest(
            scheme_code=scheme_code,
            package_name=package_name,
            package_sign=package_sign,
            platform=data.platform,
            duration_seconds=data.duration_seconds,
        )
    runtime = util_models.RuntimeOptions()

    try:
        resp = await client.get_fusion_auth_token_with_options_async(request, runtime)
        body = resp.body
        log.info(f"融合认证 Token 获取成功: {body}")

        # API 层返回 success=false 时主动抛出错误
        if not body.success:
            raise CustomException(
                msg=f"融合认证 Token 获取失败: [{body.code or 'N/A'}] {body.message or '未知错误'}",
                code=500,
            )

        return {
            "token": body.model or "",
            "message": body.message or "",
            "request_id": body.request_id or "",
            "success": body.success,
            "scheme_code": scheme_code,
        }
    except CustomException:
        raise
    except Exception as e:
        log.error(f"融合认证 Token 获取失败: {e}")
        raise CustomException(
            msg=f"融合认证 Token 获取失败: {getattr(e, 'message', str(e))}",
            code=500,
        )


async def verify_fusion_auth(data: FusionVerifySchema) -> dict:
    """
    调用阿里云融合认证接口，验证认证 Token

    Returns:
        {
            "Message": str,
            "RequestId": str,
            "Model": { ... },
            "Code": str,
            "Success": bool,
        }
    """
    client = _create_client()
    request = dypnsapi_models.VerifyWithFusionAuthTokenRequest(
        verify_token=data.verify_token,
    )
    runtime = util_models.RuntimeOptions()

    try:
        resp = await client.verify_with_fusion_auth_token_with_options_async(request, runtime)
        body = resp.body
        log.info(f"融合认证验证响应: {body}")

        # API 层返回 success=false 时主动抛出错误
        if not body.success:
            raise CustomException(
                msg=f"融合认证验证失败: [{body.code or 'N/A'}] {body.message or '未知错误'}",
                code=500,
            )

        model_data = body.model
        model = None
        if model_data:
            # 兼容多种可能的字段命名格式
            phone_number = (
                getattr(model_data, "phone_number", None)
                or getattr(model_data, "PhoneNumber", None)
                or getattr(model_data, "phoneNumber", None)
            )
            verify_result = (
                getattr(model_data, "verify_result", None)
                or getattr(model_data, "VerifyResult", None)
                or getattr(model_data, "verifyResult", None)
            )
            phone_score = (
                getattr(model_data, "phone_score", None)
                or getattr(model_data, "PhoneScore", None)
                or getattr(model_data, "phoneScore", None)
            )
            model = {
                "PhoneNumber": phone_number,
                "VerifyResult": verify_result,
                "PhoneScore": phone_score,
            }
            log.info(f"融合认证 Model 解析结果: phone_number={phone_number}, verify_result={verify_result}, phone_score={phone_score}")

        return {
            "Message": body.message or "",
            "RequestId": body.request_id or "",
            "Model": model,
            "Code": body.code or "",
            "Success": body.success,
        }
    except CustomException:
        raise
    except Exception as e:
        log.error(f"融合认证验证失败: {e}")
        raise CustomException(
            msg=f"融合认证验证失败: {getattr(e, 'message', str(e))}",
            code=500,
        )


async def phone_login(
    request: Request,
    verify_token: str,
    device_info: dict,
    redis: Redis,
    db: AsyncSession,
) -> dict:
    """
    一键登录：先通过 verify_token 调用阿里云融合认证获取手机号，
    若该手机号对应的账号不存在则自动注册到 ai_user 表，然后返回 App JWT Token。

    Returns:
        dict，包含标准 JWT 字段及 is_new_user 标志
    """
    verify_result = await verify_fusion_auth(
        FusionVerifySchema(verify_token=verify_token)
    )

    model_data = verify_result.get("Model")
    if not model_data:
        raise CustomException(msg="融合认证结果为空", code=400)

    phone_number = model_data.get("PhoneNumber")
    verify_res = model_data.get("VerifyResult")

    log.info(f"融合认证结果: phone_number={phone_number}, verify_result={verify_res}")

    # UNKNOWN 表示认证流程未完成（如用户取消、网络超时、Token失效等）
    if verify_res == "UNKNOWN":
        log.error("融合认证状态未知（UNKNOWN），请检查：1) verify_token是否有效 2) 认证流程是否完成 3) Token是否已过期")
        raise CustomException(
            msg="认证状态异常，请重新尝试一键登录",
            code=400,
        )

    if not phone_number:
        log.error(f"融合认证未返回手机号，完整 Model 数据: {model_data}")
        raise CustomException(msg="融合认证未返回手机号", code=400)

    if verify_res != "PASS":
        raise CustomException(msg=f"手机号认证未通过（{verify_res}），请稍后重试", code=400)

    # 使用 AiUserCRUD 操作 ai_user 表
    crud = AiUserCRUD(db)
    user = await crud.get_by_phone(phone_number)
    is_new_user = False

    if not user:
        # 创建新用户（ai_user 表）
        user = await crud.create(phone=phone_number, device_info=device_info)
        is_new_user = True
        log.info(f"一键登录自动注册新用户: id={user.id}, 手机号: {phone_number}")
    else:
        # 更新用户的最后活跃信息和登录IP等
        from datetime import datetime
        from app.plugin.module_app.user.schema import AiUserUpdateSchema
        
        update_data = {
            "last_active_time": datetime.now(),
        }
        
        if device_info.get("last_login_ip"):
            update_data["last_login_ip"] = device_info.get("last_login_ip")
        
        # 如果是已有用户，也可以选择性地更新其设备信息（如果发生了变化且不为空）
        if device_info.get("app_version"):
            update_data["app_version"] = device_info.get("app_version")
        if device_info.get("device_id"):
            update_data["device_id"] = device_info.get("device_id")
        if device_info.get("device_os"):
            update_data["device_os"] = device_info.get("device_os")
        if device_info.get("device_model"):
            update_data["device_model"] = device_info.get("device_model")
            
        # 注意：这里我们使用了一个字典来更新，因为 AiUserUpdateSchema 可能不包含所有字段
        # 直接使用 SQLAlchemy 的 update 来执行
        from sqlalchemy import update
        from app.plugin.module_app.user.model import AiUserModel
        await db.execute(
            update(AiUserModel).where(AiUserModel.id == user.id).values(**update_data)
        )
        await db.commit()
        
        log.info(f"一键登录已有用户: id={user.id}, 手机号: {phone_number}")

    # 检查用户状态
    if user.status == 0:
        raise CustomException(msg="账号已被禁用，请联系管理员", code=403)

    # 使用 OpenAuthService 生成 App 端 JWT Token
    jwt_token = await OpenAuthService._build_tokens(user_id=user.id, redis=redis)

    result = jwt_token
    result["is_new_user"] = is_new_user
    result["user_id"] = user.id
    return result
