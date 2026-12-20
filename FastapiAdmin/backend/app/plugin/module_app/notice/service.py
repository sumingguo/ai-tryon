"""文字内容业务逻辑"""
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import CustomException

from .crud import NoticeCRUD
from .schema import NoticeOutSchema


class NoticeService:

    @classmethod
    async def get_notice_service(cls, db: AsyncSession, notice_type: str) -> dict:
        notice = await NoticeCRUD(db).get_by_type(notice_type)
        if not notice:
            raise CustomException(msg="内容不存在或已下架")
        return NoticeOutSchema.model_validate(notice).model_dump()

    @classmethod
    async def list_notice_service(cls, db: AsyncSession) -> list[dict]:
        notice_list = await NoticeCRUD(db).get_all_enabled()
        return [NoticeOutSchema.model_validate(n).model_dump() for n in notice_list]
