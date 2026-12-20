"""外部开放 API 专用 JWT 工具"""
import jwt
from fastapi import Request
from fastapi.security import OAuth2PasswordBearer
from fastapi.security.utils import get_authorization_scheme_param

from app.config.setting import settings
from app.core.exceptions import CustomException
from app.open.schema import OpenJWTPayloadSchema


class OpenOAuth2Bearer(OAuth2PasswordBearer):
    """外部 API OAuth2 认证类"""

    def __init__(self) -> None:
        super().__init__(tokenUrl="open/v1/auth/login", description="外部API认证")

    async def __call__(self, request: Request) -> str | None:
        authorization = request.headers.get("Authorization")
        scheme, token = get_authorization_scheme_param(authorization)
        if not authorization or scheme.lower() != settings.TOKEN_TYPE:
            if self.auto_error:
                raise CustomException(msg="认证失败，请登录后再试", code=10401, status_code=401)
            return None
        return token


OpenOAuth2Schema = OpenOAuth2Bearer()


class OpenOAuth2BearerOptional(OAuth2PasswordBearer):
    """外部 API OAuth2 可选认证类（不强制登录）"""

    def __init__(self) -> None:
        super().__init__(tokenUrl="open/v1/auth/login", description="外部API可选认证", auto_error=False)

    async def __call__(self, request: Request) -> str | None:
        authorization = request.headers.get("Authorization")
        scheme, token = get_authorization_scheme_param(authorization)
        if not authorization or scheme.lower() != settings.TOKEN_TYPE:
            return None
        return token


OpenOAuth2SchemaOptional = OpenOAuth2BearerOptional()


def create_open_token(payload: OpenJWTPayloadSchema) -> str:
    """生成外部 API JWT"""
    return jwt.encode(
        payload=payload.model_dump(),
        key=settings.OPEN_SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )


def decode_open_token(token: str) -> OpenJWTPayloadSchema:
    """解析外部 API JWT"""
    if not token:
        raise CustomException(msg="认证不存在，请重新登录", code=10401, status_code=401)
    try:
        payload = jwt.decode(jwt=token, key=settings.OPEN_SECRET_KEY, algorithms=[settings.ALGORITHM])
        if not payload.get("sub"):
            raise CustomException(msg="无效认证，请重新登录", code=10401, status_code=401)
        return OpenJWTPayloadSchema(**payload)
    except (jwt.InvalidSignatureError, jwt.DecodeError):
        raise CustomException(msg="无效认证，请重新登录", code=10401, status_code=401)
    except jwt.ExpiredSignatureError:
        raise CustomException(msg="认证已过期，请重新登录", code=10401, status_code=401)
    except jwt.InvalidTokenError:
        raise CustomException(msg="token 已失效，请重新登录", code=10401, status_code=401)
